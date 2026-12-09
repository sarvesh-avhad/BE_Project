import asyncio
import hashlib
import logging
import time

from sqlalchemy import exists, select
from . import ai, speech
from .audio import audio_bytes
from .config import NOTE_INTERVAL, RATE, WINDOW
from .db import Session
from .models import Lecture, Note, Segment, Source

log = logging.getLogger("uvicorn.error")


class Pipeline:
    def __init__(self):
        self.status = {}
        self.preview = {}
        self.preview_cursor = {}
        self.failures = {}

    def recognize(self, lid):
        with Session() as db:
            lec = db.get(Lecture, lid)
            if not lec:
                return False
            offset = lec.asr_cursor
            available = lec.samples - offset
            partial = not lec.closed and available < WINDOW
            if available <= 0 or (partial and (available < RATE*3 or self.preview_cursor.get(lid) == offset)):
                return False
            count = min(WINDOW, available)
            pcm = b"".join(audio_bytes(db, lid, offset, offset+count))
            previous = db.scalar(select(Segment.text).where(Segment.lecture_id == lid)
                                 .order_by(Segment.id.desc()).limit(1))
        self.status[lid, "asr"] = "Transcribing"
        began = time.monotonic()
        segments = speech.transcribe(pcm, previous or "")
        if partial:
            self.preview_cursor[lid] = offset
            self.preview[lid] = " ".join(s[2] for s in segments)
        else:
            with Session.begin() as db:
                lec = db.get(Lecture, lid, with_for_update=True)
                if not lec or lec.asr_cursor != offset:
                    return False
                for start, end, text in segments:
                    db.add(Segment(lecture_id=lid, start=offset+start, end=offset+end, text=text))
                lec.asr_cursor += count
                lec.revision += 1
            self.preview.pop(lid, None)
        self.status[lid, "asr"] = "Up to date"
        log.info("ASR lecture=%d samples=%d partial=%s processing_ms=%.0f", lid, count, partial,
                 1000*(time.monotonic()-began))
        return True

    def write_notes(self, lid):
        with Session() as db:
            lec = db.get(Lecture, lid)
            if not lec:
                return False
            cursor = lec.note_cursor
            if lec.closed and lec.asr_cursor < lec.samples:
                return False
            segments = list(db.scalars(select(Segment).where(Segment.lecture_id == lid, Segment.id > cursor)
                                       .order_by(Segment.id).limit(24)))
            if not segments:
                return False
            span = lec.asr_cursor - segments[0].start
            cue = any(s.text.lower().startswith(("next topic", "moving on", "let's turn to"))
                      for s in segments[1:])
            if not lec.closed and span < NOTE_INTERVAL*RATE and not (cue and span >= 8*RATE):
                return False
            prior_text = list(db.scalars(select(Segment.text).where(Segment.lecture_id == lid,
                Segment.id <= cursor).order_by(Segment.id.desc()).limit(2)))
            prior_notes = list(db.scalars(select(Note.content).where(Note.lecture_id == lid)
                                           .order_by(Note.id.desc()).limit(6)))
            earlier = {"recent_transcript": prior_text[::-1], "existing_notes": prior_notes[::-1]}
            payload = [dict(id=s.id, text=s.text, start_seconds=s.start/RATE) for s in segments]
        self.status[lid, "notes"] = "Generating notes"
        began = time.monotonic()
        drafts = ai.generate(earlier, payload)
        with Session.begin() as db:
            lec = db.get(Lecture, lid, with_for_update=True)
            if not lec or lec.note_cursor != cursor:
                return False
            for draft in drafts:
                fingerprint = hashlib.sha256(" ".join(draft.content.casefold().split()).encode()).hexdigest()
                note = db.scalar(select(Note).where(Note.lecture_id == lid, Note.fingerprint == fingerprint))
                if not note:
                    note = Note(lecture_id=lid, fingerprint=fingerprint, **draft.model_dump(exclude={"sources"}))
                    db.add(note)
                    db.flush()
                for sid in set(draft.sources):
                    if not db.get(Source, (lid, note.id, sid)):
                        db.add(Source(lecture_id=lid, note_id=note.id, segment_id=sid))
            lec.note_cursor = segments[-1].id
            lec.revision += 1
        self.status[lid, "notes"] = "Up to date"
        log.info("Notes lecture=%d segments=%d processing_ms=%.0f", lid, len(payload),
                 1000*(time.monotonic()-began))
        return True

    def tick(self, kind):
        pending = Lecture.samples > Lecture.asr_cursor if kind == "asr" else exists().where(
            Segment.lecture_id == Lecture.id, Segment.id > Lecture.note_cursor)
        with Session() as db:
            ids = list(db.scalars(select(Lecture.id).where(pending).order_by(Lecture.id)))
        did_work = False
        for lid in ids:
            key = (lid, kind)
            attempts, after = self.failures.get(key, (0, 0))
            if time.monotonic() < after:
                continue
            try:
                worked = self.recognize(lid) if kind == "asr" else self.write_notes(lid)
                did_work |= worked
                self.failures.pop(key, None)
            except Exception as exc:
                attempts += 1
                delay = min(300, 5 * 2**min(attempts-1, 6))
                self.failures[key] = (attempts, time.monotonic()+delay)
                self.status[key] = f"Retry in {delay}s ({type(exc).__name__})"
                log.warning("%s lecture=%d failed: %s", kind, lid, type(exc).__name__)
        return did_work

    async def run(self, kind):
        while True:
            try:
                worked = await asyncio.to_thread(self.tick, kind)
            except Exception as exc:
                log.warning("Worker database unavailable: %s", type(exc).__name__)
                worked = False
            await asyncio.sleep(0.05 if worked else 0.5)
