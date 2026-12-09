import asyncio
import os
import struct
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import analytics, auth, discussion, live, notebooks, quizzes, rooms, tutor
from .audio import append_frame, byte_range, wav_stream
from .auth import Actor, Owner, Teacher, Viewer
from .config import RATE, ROOT
from .db import Session
from .models import Lecture, Note, NoteEdit, Participant, Segment, Source, Subject
from .pipeline import Pipeline
from .rooms import writers

pipeline = Pipeline()


@asynccontextmanager
async def lifespan(app):
    auth.secret_file("legacy-code.txt")
    tasks = [asyncio.create_task(pipeline.run(k)) for k in ("asr", "notes")]
    tasks.append(asyncio.create_task(quizzes.timer()))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="ClassMind", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(notebooks.router)
app.include_router(quizzes.router)
app.include_router(analytics.router)
app.include_router(discussion.router)
app.include_router(tutor.router)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Validation errors must never echo passwords, codes or other request bodies.
    first = exc.errors()[0]
    return JSONResponse({"detail": str(first["loc"][-1]) + " · " + first["msg"]}, status_code=422)


public_origin = os.getenv("CLASSMIND_ORIGIN", "").rstrip("/")
hosts = ["127.0.0.1", "localhost"]
if public_origin:
    origin_url = urlsplit(public_origin)
    if (
        origin_url.scheme != "https"
        or not origin_url.hostname
        or origin_url.path
        or origin_url.username
        or origin_url.query
        or origin_url.fragment
    ):
        raise RuntimeError("CLASSMIND_ORIGIN requires one HTTPS origin")
    hosts.append(origin_url.hostname)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)


def local_origin(origin):
    if public_origin:
        return origin == public_origin
    ports = (int(os.getenv("CLASSMIND_PORT", "8000")), 5173)
    return origin in {f"http://{h}:{port}" for h in ("127.0.0.1", "localhost") for port in ports}


@app.middleware("http")
async def local_requests(request: Request, call_next):
    origin = request.headers.get("origin")
    if (origin and not local_origin(origin)) or (
        request.method in {"POST", "DELETE", "PATCH"} and request.headers.get("x-classmind") != "1"
    ):
        return JSONResponse({"detail": "Open the local ClassMind application"}, status_code=403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


class Name(BaseModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value


def required(db, model, key):
    obj = db.get(model, key)
    if obj is None:
        raise HTTPException(404, "Item does not exist")
    return obj


class NewLecture(Name):
    scheduled: bool = False


def summary(lec, teacher=False):
    return dict(
        id=lec.id,
        status=lec.status,
        code=lec.code if teacher and lec.status == "live" else None,
        subject_id=lec.subject_id,
        title=lec.title,
        closed=lec.closed,
        samples=lec.samples,
        created_at=lec.created_at,
        asr_cursor=lec.asr_cursor,
    )


@app.get("/api/health")
def health():
    with Session() as db:
        db.execute(text("select 1"))
    return {
        "database": "ready",
        "ai_configured": all(
            os.getenv(k) for k in ("AICREDITS_API_KEY", "AICREDITS_BASE_URL", "AICREDITS_MODEL")
        ),
    }


@app.get("/api/library")
def library(user: Actor):
    with Session() as db:
        subjects = select(Subject).where(Subject.owner_id == user.id)
        lectures = select(Lecture).join(Subject).where(Subject.owner_id == user.id)
        if user.role == "student":
            lectures = select(Lecture).join(Participant).where(Participant.user_id == user.id)
            subjects = select(Subject).where(
                Subject.id.in_(lectures.with_only_columns(Lecture.subject_id))
            )
        return {
            "subjects": [
                dict(id=s.id, name=s.name) for s in db.scalars(subjects.order_by(Subject.name))
            ],
            "lectures": [
                summary(l, user.role == "teacher")
                for l in db.scalars(lectures.order_by(Lecture.id.desc()))
            ],
        }


@app.post("/api/subjects", status_code=201)
def create_subject(data: Name, user: Teacher):
    try:
        with Session.begin() as db:
            obj = Subject(name=data.name, owner_id=user.id)
            db.add(obj)
            db.flush()
            return {"id": obj.id, "name": obj.name}
    except IntegrityError:
        raise HTTPException(409, "A subject with that name already exists")


@app.patch("/api/subjects/{sid}")
def rename_subject(sid: int, data: Name, user=Depends(auth.check_subject)):
    try:
        with Session.begin() as db:
            required(db, Subject, sid).name = data.name
    except IntegrityError:
        raise HTTPException(409, "A subject with that name already exists")
    return {"ok": True}


@app.delete("/api/subjects/{sid}", status_code=204)
def remove_subject(sid: int, user=Depends(auth.check_subject)):
    try:
        with Session.begin() as db:
            db.delete(required(db, Subject, sid))
    except IntegrityError:
        raise HTTPException(409, "Remove the lectures in this subject first")


@app.post("/api/subjects/{sid}/lectures", status_code=201)
def create_lecture(sid: int, data: NewLecture, user=Depends(auth.check_subject)):
    with Session.begin() as db:
        required(db, Subject, sid)
        obj = Lecture(
            subject_id=sid,
            title=data.name,
            state="scheduled" if data.scheduled else "live",
            code=None if data.scheduled else rooms.new_code(),
        )
        db.add(obj)
        db.flush()
        return summary(obj, True)


@app.get("/api/lectures/{lid}")
def detail(lid: int, user: Viewer):
    return snapshot(lid, user.role == "teacher")


def snapshot(lid, teacher=False):
    with Session() as db:
        obj = required(db, Lecture, lid)
        edits = {
            e.note_id: e.content
            for e in db.scalars(
                select(NoteEdit).join(Note).where(Note.lecture_id == lid).order_by(NoteEdit.id)
            )
        }
        sources = {}
        for row in db.scalars(
            select(Source).where(Source.lecture_id == lid).order_by(Source.segment_id)
        ):
            sources.setdefault(row.note_id, []).append(row.segment_id)
        return dict(
            **summary(obj, teacher),
            subject=db.get(Subject, obj.subject_id).name,
            segments=[
                dict(id=s.id, start=s.start / RATE, end=s.end / RATE, text=s.text, status="final")
                for s in db.scalars(
                    select(Segment).where(Segment.lecture_id == lid).order_by(Segment.start, Segment.id)
                )
            ],
            notes=[
                dict(
                    id=n.id,
                    topic=n.topic,
                    subtopic=n.subtopic,
                    kind=n.kind,
                    content=edits.get(n.id, n.content),
                    edited=n.id in edits,
                    sources=sources[n.id],
                )
                for n in db.scalars(select(Note).where(Note.lecture_id == lid).order_by(Note.id))
            ],
        )


@app.post("/api/lectures/{lid}/finish")
def finish(lid: int, user: Owner):
    with Session.begin() as db:
        obj = db.get(Lecture, lid, with_for_update=True)
        if obj is None:
            raise HTTPException(404)
        if obj.status != "live":
            raise HTTPException(409, "Session is not live")
        obj.state = "live"
        obj.closed = True
        obj.revision += 1
    return {"ok": True}


@app.delete("/api/lectures/{lid}", status_code=204)
def remove_lecture(lid: int, user: Owner):
    with Session.begin() as db:
        db.delete(required(db, Lecture, lid))


@app.get("/api/lectures/{lid}/audio")
def audio(lid: int, request: Request, user: Viewer):
    with Session() as db:
        samples = required(db, Lecture, lid).samples
    size = 44 + samples * 2
    requested = request.headers.get("range")
    try:
        start, end = byte_range(requested, size)
    except ValueError:
        raise HTTPException(416, headers={"Content-Range": f"bytes */{size}"})
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(end - start + 1)}
    if requested:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(
        wav_stream(lid, samples, start, end),
        media_type="audio/wav",
        status_code=206 if requested else 200,
        headers=headers,
    )


def progress(lid):
    with Session() as db:
        lec = db.get(Lecture, lid)
        if not lec:
            return None
        return dict(
            asr_cursor=lec.asr_cursor,
            note_cursor=lec.note_cursor,
            status=lec.status,
            revision=lec.revision,
            samples=lec.samples,
            closed=lec.closed,
            partial=pipeline.preview.get(lid, ""),
            asr=pipeline.status.get((lid, "asr"), "Ready"),
            notes=pipeline.status.get((lid, "notes"), "Waiting for speech"),
        )


def socket_user(ws, lid, write=False):
    if not local_origin(ws.headers.get("origin")):
        raise HTTPException(403)
    return auth.access(lid, auth.identify(ws.cookies.get(auth.COOKIE)), write)


async def allow_ws(ws, lid, write=False):
    try:
        return await asyncio.to_thread(socket_user, ws, lid, write)
    except HTTPException:
        await ws.close(1008)
        return None


@app.websocket("/api/lectures/{lid}/events")
async def events(ws: WebSocket, lid: int):
    user = await allow_ws(ws, lid)
    if user:
        await live.stream(ws, lid, user, progress, socket_user)


@app.websocket("/api/lectures/{lid}/capture")
async def capture(ws: WebSocket, lid: int):
    if not await allow_ws(ws, lid, True):
        return
    if lid in writers:
        await ws.close(1008)
        return
    writers.add(lid)
    try:
        await ws.accept()
        state = await asyncio.to_thread(progress, lid)
        if state is None or state["closed"] or state["status"] != "live":
            await ws.close(1008)
            return
        await ws.send_json({"offset": state["samples"]})
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                return
            if not await allow_ws(ws, lid, True):
                return
            packet = message.get("bytes") or b""
            if len(packet) < 6:
                raise ValueError("Incomplete PCM packet")
            start = struct.unpack_from("<I", packet)[0]
            offset = await asyncio.to_thread(append_frame, lid, start, packet[4:])
            await ws.send_json({"offset": offset})
    except ValueError as exc:
        await ws.close(1008, reason=str(exc))
    except (WebSocketDisconnect, OSError):
        pass
    finally:
        writers.discard(lid)


dist = ROOT / "frontend/dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="client")
