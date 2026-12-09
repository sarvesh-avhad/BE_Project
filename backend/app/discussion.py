from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from .auth import Owner, Viewer, limit
from .db import Session
from .models import Message, User
from .rooms import locked, notify

router = APIRouter(prefix="/api/lectures/{lid}/discussion")


class Post(BaseModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    kind: Literal["message", "doubt", "announcement"]
    reply_id: int | None = None
    nonce: Annotated[str, StringConstraints(min_length=12, max_length=64, pattern="^[A-Za-z0-9_-]+$")]


@router.get("")
def messages(lid: int, user: Viewer):
    with Session() as db:
        query = (
            select(Message, User)
            .join(User)
            .where(Message.lecture_id == lid, Message.removed.is_(False))
            .order_by(Message.pinned.desc(), Message.id)
        )
        return [
            dict(
                id=m.id,
                author=u.name,
                role=u.role,
                body=m.body,
                kind=m.kind,
                at=m.created_at,
                reply_id=m.reply_id,
                pinned=m.pinned,
                resolved=m.resolved,
            )
            for m, u in db.execute(query)
        ]


@router.post("")
def post(lid: int, user: Viewer, data: Post):
    if data.kind == "announcement" and user.role != "teacher":
        raise HTTPException(403, "Only teachers can send announcements")
    limit(("discussion", user.id), 15, 10)
    with Session.begin() as db:
        locked(db, lid, True)
        existing = db.scalar(
            select(Message).where(
                Message.lecture_id == lid, Message.author_id == user.id, Message.nonce == data.nonce
            )
        )
        if existing:
            return {"id": existing.id}
        if data.reply_id is not None:
            parent = db.get(Message, data.reply_id)
            if not parent or parent.lecture_id != lid or parent.removed:
                raise HTTPException(404, "Reply target unavailable")
        m = Message(lecture_id=lid, author_id=user.id, **data.model_dump())
        db.add(m)
        db.flush()
        notify(db, lid, "announcement_posted" if m.kind == "announcement" else "discussion_message")
        return {"id": m.id}


@router.post("/{mid}/{action}")
def moderate(lid: int, mid: int, action: Literal["pin", "unpin", "resolve", "remove"], user: Owner):
    with Session.begin() as db:
        locked(db, lid)
        m = db.get(Message, mid)
        if not m or m.lecture_id != lid or m.removed:
            raise HTTPException(404, "Message unavailable")
        if action == "remove":
            m.body = ""
            m.removed = True
        elif action == "resolve":
            if m.kind != "doubt":
                raise HTTPException(422, "Choose a doubt")
            m.resolved = True
        else:
            m.pinned = action == "pin"
        notify(db, lid, "discussion_updated")
    return {"ok": True}
