import asyncio
import os
import struct
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .audio import append_frame, byte_range, wav_stream
from .config import RATE, ROOT
from .db import Session
from .models import Lecture, Note, Segment, Source, Subject
from .pipeline import Pipeline

pipeline = Pipeline()
writers = set()


@asynccontextmanager
async def lifespan(app):
    tasks = [asyncio.create_task(pipeline.run(k)) for k in ("asr", "notes")]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="ClassMind", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])


def local_origin(origin):
    ports = (int(os.getenv("CLASSMIND_PORT", "8000")), 5173)
    return origin in {f"http://{h}:{port}" for h in ("127.0.0.1", "localhost") for port in ports}


@app.middleware("http")
async def local_requests(request: Request, call_next):
    origin = request.headers.get("origin")
    if (origin and not local_origin(origin)) or (request.method in {"POST", "DELETE", "PATCH"}
                                                and request.headers.get("x-classmind") != "1"):
        return JSONResponse({"detail": "Open the local ClassMind application"}, status_code=403)
    response = await call_next(request)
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


def summary(lec):
    return dict(id=lec.id, subject_id=lec.subject_id, title=lec.title, closed=lec.closed,
                samples=lec.samples, created_at=lec.created_at, asr_cursor=lec.asr_cursor)


@app.get("/api/health")
def health():
    with Session() as db:
        db.execute(text("select 1"))
    return {"database": "ready", "ai_configured": all(os.getenv(k) for k in
            ("AICREDITS_API_KEY", "AICREDITS_BASE_URL", "AICREDITS_MODEL"))}


@app.get("/api/library")
def library():
    with Session() as db:
        return {"subjects": [dict(id=s.id, name=s.name) for s in db.scalars(select(Subject).order_by(Subject.name))],
                "lectures": [summary(l) for l in db.scalars(select(Lecture).order_by(Lecture.id.desc()))]}


@app.post("/api/subjects", status_code=201)
def create_subject(data: Name):
    try:
        with Session.begin() as db:
            obj = Subject(name=data.name)
            db.add(obj)
            db.flush()
            return {"id": obj.id, "name": obj.name}
    except IntegrityError:
        raise HTTPException(409, "A subject with that name already exists")


@app.patch("/api/subjects/{sid}")
def rename_subject(sid: int, data: Name):
    try:
        with Session.begin() as db:
            required(db, Subject, sid).name = data.name
    except IntegrityError:
        raise HTTPException(409, "A subject with that name already exists")
    return {"ok": True}


@app.delete("/api/subjects/{sid}", status_code=204)
def remove_subject(sid: int):
    try:
        with Session.begin() as db:
            db.delete(required(db, Subject, sid))
    except IntegrityError:
        raise HTTPException(409, "Remove the lectures in this subject first")


@app.post("/api/subjects/{sid}/lectures", status_code=201)
def create_lecture(sid: int, data: Name):
    with Session.begin() as db:
        required(db, Subject, sid)
        obj = Lecture(subject_id=sid, title=data.name)
        db.add(obj)
        db.flush()
        return summary(obj)


@app.get("/api/lectures/{lid}")
def detail(lid: int):
    with Session() as db:
        obj = required(db, Lecture, lid)
        sources = {}
        for row in db.scalars(select(Source).where(Source.lecture_id == lid).order_by(Source.segment_id)):
            sources.setdefault(row.note_id, []).append(row.segment_id)
        return dict(**summary(obj), subject=db.get(Subject, obj.subject_id).name,
            segments=[dict(id=s.id, start=s.start/RATE, end=s.end/RATE, text=s.text, status="final")
                      for s in db.scalars(select(Segment).where(Segment.lecture_id == lid).order_by(Segment.start, Segment.id))],
            notes=[dict(id=n.id, topic=n.topic, subtopic=n.subtopic, kind=n.kind, content=n.content,
                        sources=sources[n.id]) for n in db.scalars(select(Note).where(Note.lecture_id == lid).order_by(Note.id))])


@app.post("/api/lectures/{lid}/finish")
def finish(lid: int):
    with Session.begin() as db:
        obj = db.get(Lecture, lid, with_for_update=True)
        if obj is None:
            raise HTTPException(404)
        obj.closed = True
        obj.revision += 1
    return {"ok": True}


@app.delete("/api/lectures/{lid}", status_code=204)
def remove_lecture(lid: int):
    with Session.begin() as db:
        db.delete(required(db, Lecture, lid))


@app.get("/api/lectures/{lid}/audio")
def audio(lid: int, request: Request):
    with Session() as db:
        samples = required(db, Lecture, lid).samples
    size = 44 + samples*2
    requested = request.headers.get("range")
    try:
        start, end = byte_range(requested, size)
    except ValueError:
        raise HTTPException(416, headers={"Content-Range": f"bytes */{size}"})
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(end-start+1)}
    if requested:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(wav_stream(lid, samples, start, end), media_type="audio/wav",
                             status_code=206 if requested else 200, headers=headers)


def progress(lid):
    with Session() as db:
        lec = db.get(Lecture, lid)
        if not lec:
            return None
        return dict(revision=lec.revision, samples=lec.samples, closed=lec.closed,
                    partial=pipeline.preview.get(lid, ""), asr=pipeline.status.get((lid, "asr"), "Ready"),
                    notes=pipeline.status.get((lid, "notes"), "Waiting for speech"))


async def allow_ws(ws, lid):
    if not local_origin(ws.headers.get("origin")) or await asyncio.to_thread(progress, lid) is None:
        await ws.close(1008)
        return False
    return True


@app.websocket("/api/lectures/{lid}/events")
async def events(ws: WebSocket, lid: int):
    if not await allow_ws(ws, lid):
        return
    await ws.accept()
    try:
        while True:
            state = await asyncio.to_thread(progress, lid)
            if state is None:
                await ws.close(1000)
                break
            await ws.send_json(state)
            await asyncio.sleep(0.6)
    except (WebSocketDisconnect, OSError):
        pass


@app.websocket("/api/lectures/{lid}/capture")
async def capture(ws: WebSocket, lid: int):
    if not await allow_ws(ws, lid):
        return
    if lid in writers:
        await ws.close(1008)
        return
    writers.add(lid)
    try:
        await ws.accept()
        state = await asyncio.to_thread(progress, lid)
        if state is None or state["closed"]:
            await ws.close(1008)
            return
        await ws.send_json({"offset": state["samples"]})
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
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
