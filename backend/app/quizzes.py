import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import select

from . import ai
from .auth import Owner, Viewer, limit
from .config import RATE
from .db import Session
from .models import Attempt, Lecture, Quiz, Segment
from .rooms import locked, notify

router = APIRouter(prefix="/api/lectures/{lid}/quizzes")
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["mcq", "boolean"]
    text: Short
    options: list[Short]
    correct: int
    explanation: ai.Line
    difficulty: Literal["easy", "medium", "hard"]
    sources: list[int] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def check(self):
        values = [v.casefold() for v in self.options]
        if self.kind == "boolean" and values != ["true", "false"]:
            raise ValueError("True/False requires True then False")
        if self.kind == "mcq" and len(values) != 4:
            raise ValueError("Supply exactly four options")
        if (
            len(set(values)) != len(values)
            or self.text.casefold() in values
            or not 0 <= self.correct < len(values)
        ):
            raise ValueError("Choose a valid answer and distinct options")
        return self


class DraftQuiz(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=140)]
    questions: list[Question] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def unique(self):
        if len({" ".join(q.text.casefold().split()) for q in self.questions}) != len(self.questions):
            raise ValueError("Remove duplicate questions")
        return self


class Settings(DraftQuiz):
    duration: int = Field(ge=0, le=7200)
    reveal: bool = False


def quiz_item(db, lid, qid, lock=False):
    quiz = db.get(Quiz, qid, with_for_update=lock)
    if not quiz or quiz.lecture_id != lid:
        raise HTTPException(404, "Quiz unavailable")
    return quiz


def public(quiz, teacher):
    questions = (
        quiz.questions
        if teacher
        else [
            {k: v for k, v in q.items() if k not in ("correct", "explanation")} for q in quiz.questions
        ]
    )
    return dict(
        id=quiz.id,
        title=quiz.title,
        questions=questions,
        duration=quiz.duration,
        published=quiz.published,
        reveal=quiz.reveal,
    )


def check_sources(data, valid):
    if any(not set(q.sources) <= valid for q in data.questions):
        raise HTTPException(422, "Question cites an unavailable transcript segment")


@router.get("")
def quizzes(lid: int, user: Viewer):
    with Session() as db:
        teacher = user.role == "teacher"
        query = select(Quiz).where(Quiz.lecture_id == lid).order_by(Quiz.id.desc())
        if not teacher:
            query = query.where(Quiz.published)
        items = list(db.scalars(query))
        if teacher:
            return [public(q, True) for q in items]
        attempts = {
            a.quiz_id: a
            for a in db.scalars(
                select(Attempt).join(Quiz).where(Quiz.lecture_id == lid, Attempt.user_id == user.id)
            )
        }
        visible = []
        for q in items:
            attempt = attempts.get(q.id)
            info = public(q, False)
            info["question_count"] = len(q.questions)
            if q.duration and not attempt:
                info["questions"] = []
            visible.append(dict(**info, attempt=result(q, attempt)))
        return visible


@router.post("/generate", status_code=201)
def generate(lid: int, user: Owner):
    limit(("generate", user.id), 5, 60)
    with Session() as db:
        if db.get(Lecture, lid).status not in ("live", "ended"):
            raise HTTPException(409, "Classroom unavailable")
        rows = list(
            db.scalars(
                select(Segment).where(Segment.lecture_id == lid).order_by(Segment.id.desc()).limit(60)
            )
        )
        if not rows:
            raise HTTPException(409, "Wait for finalized speech before generating a quiz")
        payload = [dict(id=s.id, text=s.text, start=s.start / RATE) for s in reversed(rows)]
    data = ai.structured(
        DraftQuiz,
        "Write up to four different, directly supported classroom questions, including both mcq and boolean if possible. "
        "Use four distinct choices for mcq or exactly [True,False] as strings for boolean. correct is a zero-based index. "
        "Use a concise title and explain answers. Avoid outside facts. Use fewer questions if evidence is limited.",
        payload,
    )
    check_sources(data, {s.id for s in rows})
    with Session.begin() as db:
        lecture = locked(db, lid)
        if lecture.status not in ("live", "ended"):
            raise HTTPException(409, "Classroom unavailable")
        quiz = Quiz(lecture_id=lid, **data.model_dump())
        db.add(quiz)
        db.flush()
        return public(quiz, True)


@router.post("/{qid}/publish")
def publish(lid: int, qid: int, user: Owner, data: Settings):
    with Session.begin() as db:
        lec = locked(db, lid)
        if lec.status not in ("live", "ended"):
            raise HTTPException(409, "Classroom unavailable")
        quiz = quiz_item(db, lid, qid, True)
        if quiz.published:
            raise HTTPException(409, "Quiz already published")
        check_sources(data, set(db.scalars(select(Segment.id).where(Segment.lecture_id == lid))))
        quiz.title = data.title
        quiz.questions = data.model_dump()["questions"]
        quiz.duration = data.duration
        quiz.reveal = data.reveal
        quiz.published = True
        notify(db, lid, "quiz_published")
        return public(quiz, True)


@router.post("/{qid}/reveal")
def release(lid: int, qid: int, user: Owner):
    with Session.begin() as db:
        locked(db, lid)
        quiz = quiz_item(db, lid, qid, True)
        if not quiz.published:
            raise HTTPException(409, "Publish the quiz first")
        if not quiz.reveal:
            quiz.reveal = True
            notify(db, lid, "answers_released")
    return {"ok": True}


class Answers(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    answers: list[int | None] = Field(max_length=12)
    version: int


def grade(db, quiz, attempt, now):
    attempt.score = sum(a == q["correct"] for a, q in zip(attempt.answers, quiz.questions))
    attempt.submitted = now
    attempt.version += 1
    notify(db, quiz.lecture_id, "quiz_submitted")


def result(q, a):
    if not a:
        return None
    response = dict(
        answers=a.answers,
        version=a.version,
        deadline=a.deadline,
        submitted=a.submitted,
        score=a.score,
        server_time=datetime.now(timezone.utc),
    )
    if a.submitted and q.reveal:
        response["solutions"] = [
            dict(correct=p["correct"], explanation=p["explanation"]) for p in q.questions
        ]
    return response


def attempt_query(qid, uid):
    return select(Attempt).where(Attempt.quiz_id == qid, Attempt.user_id == uid)


@router.post("/{qid}/attempt")
def begin(lid: int, qid: int, user: Viewer):
    if user.role != "student":
        raise HTTPException(403)
    with Session.begin() as db:
        lec = locked(db, lid)
        q = quiz_item(db, lid, qid)
        if not q.published or lec.status == "archived":
            raise HTTPException(409, "Quiz is closed")
        attempt = db.scalar(attempt_query(qid, user.id))
        if not attempt:
            now = datetime.now(timezone.utc)
            attempt = Attempt(
                quiz_id=qid,
                user_id=user.id,
                answers=[None] * len(q.questions),
                deadline=now + timedelta(seconds=q.duration) if q.duration else None,
            )
            db.add(attempt)
            db.flush()
        return result(q, attempt)


@router.post("/{qid}/attempt/{action}")
def answer(lid: int, qid: int, user: Viewer, data: Answers, action: Literal["save", "submit"]):
    if user.role != "student":
        raise HTTPException(403)
    with Session.begin() as db:
        lec = locked(db, lid)
        q = quiz_item(db, lid, qid)
        a = db.scalar(attempt_query(qid, user.id).with_for_update())
        if not a or not q.published:
            raise HTTPException(404, "Start the quiz first")
        if a.submitted or a.version != data.version:
            raise HTTPException(409, "Attempt changed or submitted. Refresh the quiz.")
        now = datetime.now(timezone.utc)
        if lec.status == "archived" or a.deadline and now >= a.deadline:
            grade(db, q, a, now)
        else:
            if len(data.answers) != len(q.questions) or any(
                value is not None and not 0 <= value < len(item["options"])
                for value, item in zip(data.answers, q.questions)
            ):
                raise HTTPException(422, "Invalid option")
            a.answers = data.answers
            a.version += 1
            if action == "submit":
                grade(db, q, a, now)
        return result(q, a)


def expire():
    now = datetime.now(timezone.utc)
    with Session() as db:
        due = list(
            db.execute(
                select(Attempt.id, Quiz.lecture_id)
                .join(Quiz)
                .where(Attempt.submitted.is_(None), Attempt.deadline <= now)
                .limit(100)
            )
        )
    for aid, lid in due:
        with Session.begin() as db:
            if not db.get(Lecture, lid, with_for_update=True):
                continue
            a = db.get(Attempt, aid, with_for_update=True)
            if a and not a.submitted:
                grade(db, db.get(Quiz, a.quiz_id), a, now)


async def timer():
    while True:
        try:
            await asyncio.to_thread(expire)
        except Exception as exc:
            logging.getLogger("uvicorn.error").warning("Quiz expiry retry: %s", type(exc).__name__)
        await asyncio.sleep(1)
