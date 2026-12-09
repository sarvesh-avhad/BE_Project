from collections import defaultdict

from fastapi import APIRouter
from sqlalchemy import select

from .auth import Actor, Owner
from .db import Session
from .models import Attempt, Lecture, Participant, Quiz, Subject, User

router = APIRouter(prefix="/api")


def average(values):
    return round(sum(values) / len(values), 1) if values else None


def reports(db, lectures, student_id=None):
    titles = {lecture.id: lecture.title for lecture in lectures}
    ids = list(titles)
    members = (
        select(Participant, User.name, User.email).join(User).where(Participant.lecture_id.in_(ids))
    )
    attempts = (
        select(Attempt)
        .join(Quiz)
        .where(Quiz.lecture_id.in_(ids), Attempt.submitted.is_not(None))
        .order_by(Attempt.submitted)
    )
    if student_id:
        members = members.where(Participant.user_id == student_id)
        attempts = attempts.where(Attempt.user_id == student_id)
    roster = defaultdict(list)
    for record, name, email in db.execute(members):
        roster[record.lecture_id].append(
            dict(
                id=record.user_id,
                name=name,
                email=email,
                seconds=round(record.seconds),
                joined=record.created_at,
                history=[],
            )
        )
    by_quiz = defaultdict(list)
    for attempt in db.scalars(attempts):
        by_quiz[attempt.quiz_id].append(attempt)
    quizzes = defaultdict(list)
    for q in db.scalars(select(Quiz).where(Quiz.lecture_id.in_(ids), Quiz.published).order_by(Quiz.id)):
        quizzes[q.lecture_id].append(q)
    result = []
    for lid, title in titles.items():
        students = roster[lid]
        people = {s["id"]: s for s in students}
        details = []
        marks = []
        for q in quizzes[lid]:
            scores = []
            attempts = by_quiz[q.id]
            for attempt in attempts:
                pct = round(100 * attempt.score / len(q.questions), 1)
                scores.append(pct)
                people[attempt.user_id]["history"].append(
                    dict(title=q.title, percent=pct, at=attempt.submitted)
                )
            marks.extend(scores)
            questions = []
            if not student_id:
                for i, item in enumerate(q.questions):
                    correct = sum(a.answers[i] == item["correct"] for a in attempts)
                    questions.append(
                        dict(text=item["text"], correct=correct, incorrect=len(scores) - correct)
                    )
            details.append(
                dict(
                    id=q.id,
                    title=q.title,
                    average=average(scores),
                    highest=max(scores, default=None),
                    lowest=min(scores, default=None),
                    submitted=len(scores),
                    questions=questions,
                )
            )
        for person in students:
            history = person["history"]
            history.sort(key=lambda item: item["at"])
            person["average"] = average([r["percent"] for r in history])
        submitted = sum(bool(p["history"]) for p in students)
        possible = len(details) * len(students)
        result.append(
            dict(
                id=lid,
                title=title,
                students=students,
                quizzes=details,
                enrolled=len(students),
                joined=len(students),
                submitted=submitted,
                average=average(marks),
                highest=max(marks, default=None),
                lowest=min(marks, default=None),
                participation=round(100 * submitted / len(students), 1) if possible else None,
                completion=round(100 * len(marks) / possible, 1) if possible else None,
            )
        )
    return result


@router.get("/analytics")
def overview(user: Actor):
    with Session() as db:
        student = user.role == "student"
        query = select(Lecture).order_by(Lecture.id.desc())
        if student:
            query = query.join(Participant).where(Participant.user_id == user.id)
        else:
            query = query.join(Subject).where(Subject.owner_id == user.id)
        result = reports(db, list(db.scalars(query)), user.id if student else None)
        people = [p for room in result for p in room["students"]]
        marks = [item["percent"] for p in people for item in p["history"]]
        return dict(
            rooms=result,
            students=len({p["id"] for p in people}),
            quizzes=sum(len(r["quizzes"]) for r in result),
            average=average(marks),
            submissions=len(marks),
        )


@router.get("/lectures/{lid}/analytics")
def classroom(lid: int, user: Owner):
    with Session() as db:
        return reports(db, [db.get(Lecture, lid)])[0]
