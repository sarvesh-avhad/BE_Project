import asyncio
import uuid
import io
import struct
import wave
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from starlette.websockets import WebSocketDisconnect
from app import ai, speech
from app.audio import byte_range
from app.config import RATE, WINDOW
from app.db import Session
from app.main import app, pipeline
from app.models import Source

ORIGIN = {"origin": "http://127.0.0.1:8000"}


@pytest.fixture
def client(monkeypatch):
    async def idle(kind):
        await asyncio.sleep(3600)
    monkeypatch.setattr(pipeline, "run", idle)
    with TestClient(app, base_url="http://127.0.0.1:8000", headers={"x-classmind":"1"}) as http:
        response=http.post("/api/auth/register",json=dict(name="Test teacher",email=f"{uuid.uuid4()}@test.local",password="sample-password-123",role="teacher"))
        assert response.status_code==201
        yield http


def new_lecture(client, title):
    sid = client.post("/api/subjects", json={"name":title}).json()["id"]
    lid = client.post(f"/api/subjects/{sid}/lectures", json={"name":title}).json()["id"]
    return f"/api/lectures/{lid}", lid


def write_audio(client, path, seconds):
    with client.websocket_connect("ws://127.0.0.1:8000"+path+"/capture", headers=ORIGIN) as ws:
        start = ws.receive_json()["offset"]
        for i in range(seconds):
            offset = start+i*RATE
            packet = struct.pack("<I", offset) + b"\x20\x01"*RATE
            ws.send_bytes(packet)
            assert ws.receive_json()["offset"] == offset+RATE
        ws.send_bytes(packet)
        assert ws.receive_json()["offset"] == start+seconds*RATE


def test_capture_replay_and_recovery(client, monkeypatch):
    path, lid = new_lecture(client, "Recovery")
    write_audio(client, path, 5)
    monkeypatch.setattr(speech, "transcribe", lambda pcm, previous: [(800, 64000, "An index speeds up reads.")])
    assert pipeline.recognize(lid)
    data = client.get(path).json()
    assert len(data["segments"]) == 1 and data["segments"][0]["start"] == .05
    assert data["asr_cursor"] == WINDOW
    assert not pipeline.recognize(lid)
    assert not pipeline.write_notes(lid)
    write_audio(client, path, 5)
    assert pipeline.recognize(lid)
    client.post(path+"/finish")
    def unavailable(*args):
        raise TimeoutError
    monkeypatch.setattr(ai, "generate", unavailable)
    with pytest.raises(TimeoutError):
        pipeline.write_notes(lid)
    assert len(client.get(path).json()["segments"]) == 2
    def duplicate(previous, segments):
        return [ai.Draft(topic="Index", subtopic="Reads", kind="key point", content="Indexes speed reads.",
                        sources=[s["id"]]) for s in segments]
    monkeypatch.setattr(ai, "generate", duplicate)
    assert pipeline.write_notes(lid) and not pipeline.write_notes(lid)
    final = client.get(path).json()
    assert len(final["notes"]) == 1
    assert final["notes"][0]["sources"] == [s["id"] for s in final["segments"]]
    assert final["segments"][1]["start"] == 5.05
    full = client.get(path+"/audio").content
    with wave.open(io.BytesIO(full)) as sound:
        assert sound.getframerate() == RATE and sound.getnframes() == 10*RATE
    for start,end in [(0,43),(45,190),(32041,64047)]:
        r=client.get(path+"/audio",headers={"Range":f"bytes={start}-{end}"})
        assert r.status_code == 206 and r.content == full[start:end+1]
    assert client.get(path+"/audio",headers={"Range":"bytes=999999999-"}).status_code == 416
    with client.websocket_connect("ws://127.0.0.1:8000"+path+"/events", headers=ORIGIN) as ws:
        assert ws.receive_json()["closed"]
    other, oid = new_lecture(client, "Other course")
    with pytest.raises(IntegrityError), Session.begin() as db:
        db.add(Source(lecture_id=oid,note_id=final["notes"][0]["id"],segment_id=final["segments"][0]["id"]))
    assert client.delete(path).status_code == 204 and client.get(path).status_code == 403


def test_invalid_access_and_audio(client):
    path, lid = new_lecture(client, "Validation")
    assert client.post("/api/subjects", json={"name":" "}).status_code==422
    assert client.post("/api/subjects",json={"name":"Validation"}).status_code==409
    assert client.post(path+"/finish",headers={"origin":"https://unrelated.example"}).status_code==403
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("ws://127.0.0.1:8000"+path+"/capture", headers={"origin":"https://unrelated.example"}): pass
    for packet in [b"x",struct.pack("<I",3)+b"xx",struct.pack("<I",0)+b"xxx"]:
        with client.websocket_connect("ws://127.0.0.1:8000"+path+"/capture",headers=ORIGIN) as ws:
            ws.receive_json()
            ws.send_bytes(packet)
            with pytest.raises(WebSocketDisconnect):
                ws.receive_json()
    assert client.get(path).json()["samples"] == 0


def test_partial_is_replaced(client, monkeypatch):
    path, lid = new_lecture(client, "Partial")
    monkeypatch.setattr(speech,"transcribe",lambda pcm,prev:[(0,len(pcm)//2,"Lecture text")])
    write_audio(client,path,3)
    assert pipeline.recognize(lid) and pipeline.preview[lid] == "Lecture text"
    assert not client.get(path).json()["segments"]
    client.post(path+"/finish")
    assert pipeline.recognize(lid) and lid not in pipeline.preview
    assert len(client.get(path).json()["segments"]) == 1


def test_slow_notes_leave_capture_and_asr_available(client, monkeypatch):
    import app.pipeline as workers
    path, lid = new_lecture(client, "Slow notes")
    entered, release = Event(), Event()
    def slow_generation(previous, segments):
        entered.set()
        assert release.wait(8)
        return []
    monkeypatch.setattr(workers, "NOTE_INTERVAL", 5)
    monkeypatch.setattr(ai, "generate", slow_generation)
    monkeypatch.setattr(speech, "transcribe", lambda pcm, prior: [(0, WINDOW, "A local transcript.")])
    write_audio(client, path, 5)
    pipeline.recognize(lid)
    with ThreadPoolExecutor(max_workers=1) as pool:
        waiting = pool.submit(pipeline.write_notes, lid)
        try:
            assert entered.wait(3)
            write_audio(client, path, 5)
            assert pipeline.recognize(lid)
            assert len(client.get(path).json()["segments"]) == 2
            assert not waiting.done()
        finally:
            release.set()
        assert waiting.result()


@pytest.mark.parametrize("header,expected",[(None,(0,99)),("bytes=-4",(96,99)),("bytes=90-",(90,99)),("bytes=0-1000",(0,99))])
def test_range(header,expected):
    assert byte_range(header,100) == expected


@pytest.mark.parametrize("content",['not json','{"notes":[{"topic":"X"}]}',
    '{"notes":[{"topic":"X","subtopic":"","kind":"concept","content":"X","sources":[987]}]}'])
def test_provider_validation(monkeypatch,content):
    from types import SimpleNamespace as Box
    fake=Box(chat=Box(completions=Box(create=lambda **kw:Box(choices=[Box(message=Box(content=content))]))))
    monkeypatch.setattr(ai,"client",lambda:fake)
    monkeypatch.setenv("AICREDITS_MODEL","openai/test")
    with pytest.raises(ValueError):
        ai.generate([], [{"id":1,"text":"A lecture segment."}])
