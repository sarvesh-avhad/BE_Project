from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .auth import Owner, Viewer
from .db import Session
from .models import Note, NoteEdit, Personal, Segment
from .rooms import locked, notify

router = APIRouter(prefix="/api/lectures/{lid}")


class Body(BaseModel):
    content: str = Field(max_length=8000)


class Entry(Body):
    segment_id: int | None = None
    note_id: int | None = None


def validate(text):
    if not text.strip():
        raise HTTPException(422, "Enter a note")
    return text.strip()


@router.patch("/notes/{nid}")
def edit(lid: int, nid: int, data: Body, user: Owner):
    with Session.begin() as db:
        lec = locked(db, lid)
        note = db.get(Note, nid)
        if not note or note.lecture_id != lid:
            raise HTTPException(404)
        db.add(NoteEdit(note_id=nid, editor_id=user.id, content=validate(data.content)))
        lec.revision += 1
        notify(db, lid, "notes_updated")
    return {"ok": True}


@router.get("/notes/{nid}/history")
def history(lid: int, nid: int, user: Owner):
    with Session() as db:
        note = db.get(Note, nid)
        if not note or note.lecture_id != lid:
            raise HTTPException(404)
        edits = db.scalars(select(NoteEdit).where(NoteEdit.note_id == nid).order_by(NoteEdit.id))
        return [dict(content=item.content, at=item.created_at) for item in [note, *edits]]


def personal(lid, user):
    if user.role != "student":
        raise HTTPException(403)
    return select(Personal).where(Personal.lecture_id == lid, Personal.user_id == user.id)


@router.get("/personal")
def private_list(lid: int, user: Viewer):
    with Session() as db:
        return [
            dict(id=n.id, content=n.content, note_id=n.note_id, segment_id=n.segment_id)
            for n in db.scalars(personal(lid, user).order_by(Personal.id.desc()))
        ]


@router.post("/personal", status_code=201)
def add(lid: int, user: Viewer, data: Entry):
    personal(lid, user)
    if data.segment_id is not None and data.note_id is not None:
        raise HTTPException(422, "Choose one bookmark")
    try:
        with Session.begin() as db:
            for model, key in [(Segment, data.segment_id), (Note, data.note_id)]:
                if key is not None:
                    target = db.get(model, key)
                    if not target or target.lecture_id != lid:
                        raise HTTPException(404, "Source unavailable")
            entry = Personal(
                lecture_id=lid,
                user_id=user.id,
                content=validate(data.content),
                segment_id=data.segment_id,
                note_id=data.note_id,
            )
            db.add(entry)
            db.flush()
            return {"id": entry.id}
    except IntegrityError:
        raise HTTPException(409, "Already bookmarked")


@router.patch("/personal/{pid}")
def update(lid: int, pid: int, user: Viewer, data: Body):
    with Session.begin() as db:
        note = db.scalar(personal(lid, user).where(Personal.id == pid).with_for_update())
        if not note:
            raise HTTPException(404)
        note.content = validate(data.content)
    return {"ok": True}


@router.delete("/personal/{pid}", status_code=204)
def remove(lid: int, pid: int, user: Viewer):
    with Session.begin() as db:
        note = db.scalar(personal(lid, user).where(Personal.id == pid).with_for_update())
        if not note:
            raise HTTPException(404)
        db.delete(note)
