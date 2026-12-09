import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from app import config
from app.audio import append_frame, wav_header
from app.db import Session
from app.models import Lecture, Subject


def test_fresh_process_recovers_pending_audio_and_source_links():
    with Session.begin() as db:
        subject = Subject(name="Restart proof")
        db.add(subject)
        db.flush()
        lecture = Lecture(subject_id=subject.id, title="Restart")
        db.add(lecture)
        db.flush()
        lid = lecture.id
    pcm = b"\x01\x03" * 6400
    append_frame(lid, 0, pcm)
    with Session.begin() as db:
        db.get(Lecture, lid).closed = True

    # New process sees pending audio. Deterministic adapters isolate crash recovery from provider quality.
    script = """
import hashlib,json,sys
from app import ai, speech
from app.pipeline import Pipeline
from app.audio import wav_stream
from app.main import snapshot
lid = int(sys.argv[1])
speech.transcribe = lambda pcm, prev: [(0, len(pcm)//2, "A key identifies a row.")]
ai.generate = lambda prev, rows: [ai.Draft(topic="Keys", subtopic="", kind="definition",
    content=rows[0]["text"], sources=[rows[0]["id"]])]
worker = Pipeline()
worker.recognize(lid)
worker.write_notes(lid)
data = snapshot(lid)
raw = b"".join(wav_stream(lid, data["samples"], 0, 43+data["samples"]*2))
print(json.dumps([data["samples"],data["segments"][0]["id"],data["notes"][0]["sources"],
                  hashlib.sha256(raw).hexdigest(),len(data["notes"])]))
"""
    env = {**os.environ, "DATABASE_URL": config.DATABASE_URL,
           "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    def restart():
        return json.loads(subprocess.check_output([sys.executable, "-c", script, str(lid)], env=env))
    first = restart()
    assert first == restart()
    assert first == [6400, first[1], [first[1]], hashlib.sha256(wav_header(6400)+pcm).hexdigest(), 1]
