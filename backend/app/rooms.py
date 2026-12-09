import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from .auth import Owner, Student, limit
from .db import Session
from .models import Event, Lecture, Participant

router = APIRouter(prefix="/api")
writers = set()


def new_code():
    return "".join(secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(12))


def locked(db, lid, live=False):
    lecture = db.get(Lecture, lid, with_for_update=True)
    if not lecture:
        raise HTTPException(404, "Lecture unavailable")
    if live and lecture.status != "live":
        raise HTTPException(409, "This session is no longer live")
    return lecture


def notify(db, lid, kind):
    # Writers hold the lecture lock, so IDs within a room follow commit order.
    db.add(Event(lecture_id=lid, kind=kind))


class Join(BaseModel):
    code: str = Field(min_length=1, max_length=40)


@router.post("/join")
def join(data: Join, user: Student):
    limit(("join", user.id), 12, 60)
    code = data.code.strip().upper().replace("-", "").replace(" ", "")
    with Session.begin() as db:
        lec = db.scalar(select(Lecture).where(Lecture.code == code).with_for_update())
        if not lec:
            raise HTTPException(404, "Invalid or expired classroom code")
        if lec.status != "live":
            raise HTTPException(409, "This classroom is not live")
        if not db.get(Participant, (lec.id, user.id)):
            db.add(Participant(lecture_id=lec.id, user_id=user.id))
            notify(db, lec.id, "student_joined")
        return {"id": lec.id}


@router.post("/lectures/{lid}/start")
def start(lid: int, user: Owner):
    with Session.begin() as db:
        lec = locked(db, lid)
        if lec.status != "scheduled" and not (lec.status == "live" and not lec.code):
            raise HTTPException(409, "Session cannot be started")
        lec.state = "live"
        lec.code = new_code()
        lec.revision += 1
        notify(db, lid, "session_started")
        return {"code": lec.code}


@router.post("/lectures/{lid}/end")
def end(lid: int, user: Owner):
    with Session.begin() as db:
        lec = locked(db, lid, True)
        if lid in writers:
            raise HTTPException(409, "Stop and save the recording first")
        lec.closed = True
        lec.state = "ended"
        lec.ended_at = datetime.now(timezone.utc)
        lec.revision += 1
        notify(db, lid, "session_ended")
    return {"ok": True}


@router.post("/lectures/{lid}/archive")
def archive(lid: int, user: Owner):
    with Session.begin() as db:
        lec = locked(db, lid)
        if lec.status != "ended":
            raise HTTPException(409, "End the live session before archiving it")
        from .models import Attempt, Quiz
        from .quizzes import grade

        pending = db.scalars(
            select(Attempt).join(Quiz).where(Quiz.lecture_id == lid, Attempt.submitted.is_(None))
        )
        for attempt in pending:
            grade(db, db.get(Quiz, attempt.quiz_id), attempt, datetime.now(timezone.utc))
        lec.state = "archived"
        lec.revision += 1
        notify(db, lid, "session_archived")
    return {"ok": True}
