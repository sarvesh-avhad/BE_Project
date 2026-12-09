import uuid

import pytest
from app import auth
from app.db import Session
from app.main import app
from app.models import Subject, User
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

URL = "http://127.0.0.1:8000"
ORIGIN = {"origin": URL}
WS = URL.replace("http", "ws")


def account(role):
    http = TestClient(app, base_url=URL, headers={"x-classmind": "1"})
    data = dict(name=role, email=f"{uuid.uuid4()}@test.local", password="synthetic-only-123", role=role)
    res = http.post("/api/auth/register", json=data)
    assert res.status_code == 201, res.text
    http.uid = res.json()["id"]
    http.signup = data
    return http


@pytest.fixture
def group():
    users = [account(r) for r in ("teacher", "student", "student", "teacher")]
    yield users
    for user in users:
        user.close()


def create(t, **kwargs):
    subject = t.post("/api/subjects", json={"name": str(uuid.uuid4())}).json()
    res = t.post(f"/api/subjects/{subject['id']}/lectures", json={"name": "Keys", **kwargs})
    assert res.status_code == 201, res.text
    return "/api/lectures/" + str(res.json()["id"]), res.json()


def test_identity_and_ownership(group):
    t, s, other, rival = group
    path, lec = create(t)
    with Session() as db:
        assert db.get(User, t.uid).password_hash.startswith("$argon2id$")
    assert "httponly" in str(t.cookies.jar.__iter__().__next__()._rest).lower()
    assert s.post("/api/subjects", json={"name": "Fake"}).status_code == 403
    assert rival.get("/api/library").json()["lectures"] == []
    for u in (s, rival):
        assert u.get(path).status_code == 403
        assert u.get(path + "/audio").status_code == 403
        assert u.post(path + "/finish").status_code == 403
        assert u.delete(path).status_code == 403
        with (
            pytest.raises(WebSocketDisconnect),
            u.websocket_connect(WS + path + "/capture", headers=ORIGIN),
        ):
            pass
    token = t.cookies.get(auth.COOKIE)
    t.post("/api/auth/logout")
    t.cookies.set(auth.COOKIE, token)
    assert t.get("/api/library").status_code == 401
    t.cookies.clear()
    assert (
        t.post("/api/auth/login", json={**t.signup, "password": "incorrect-password"}).status_code == 401
    )
    assert t.post("/api/auth/login", json=t.signup).status_code == 200
    assert t.get(path).status_code == 200
    assert t.post("/api/auth/register", json=t.signup).status_code == 409


def test_legacy_claim(group, monkeypatch):
    t, s, other, rival = group
    with Session.begin() as db:
        db.add(Subject(name="Original library"))
    monkeypatch.setattr(auth, "secret_file", lambda name: "a" * 40)
    assert t.get("/api/library").json()["subjects"] == []
    assert s.post("/api/auth/claim", json={"code": "a" * 40}).status_code == 403
    assert t.post("/api/auth/claim", json={"code": "invalid"}).status_code == 403
    assert t.post("/api/auth/claim", json={"code": "a" * 40}).status_code == 200
    assert rival.post("/api/auth/claim", json={"code": "a" * 40}).status_code == 409
    assert t.get("/api/library").json()["subjects"][0]["name"] == "Original library"


def enroll(http, lec):
    response = http.post("/api/join", json={"code": lec["code"]})
    assert response.status_code == 200, response.text
    assert response.json()["id"] == lec["id"]


def test_room_lifecycle(group):
    t, s, b, rival = group
    path, lec = create(t, scheduled=True)
    assert lec["status"] == "scheduled" and not lec["code"]
    assert rival.post(path + "/start").status_code == 403
    assert s.post("/api/join", json={"code": "invalid"}).status_code == 404
    lec.update(t.post(path + "/start").json())
    assert len(lec["code"]) == 12
    enroll(s, lec)
    enroll(s, lec)
    assert len(s.get("/api/library").json()["lectures"]) == 1
    assert not s.get(path).json()["code"]
    assert s.post(path + "/finish").status_code == 403
    assert s.post(path + "/end").status_code == 403
    assert b.get(path).status_code == 403
    assert t.post(path + "/finish").status_code == 200
    assert t.get(path).json()["status"] == "live"
    assert t.post(path + "/end").status_code == 200
    assert b.post("/api/join", json={"code": lec["code"]}).status_code == 409
    assert t.post(path + "/archive").status_code == 200
    assert s.get(path).json()["status"] == "archived"


def test_live_permissions_and_recovery(group):
    t, s, b, r = group
    path, lec = create(t)
    with pytest.raises(WebSocketDisconnect), b.websocket_connect(WS + path + "/events", headers=ORIGIN):
        pass
    enroll(s, lec)
    with s.websocket_connect(WS + path + "/events", headers=ORIGIN) as socket:
        first = socket.receive_json()
        assert first["connected"] == 1
        assert t.post(path + "/end").status_code == 200
        final = socket.receive_json()
        assert final["status"] == "ended" and "session_ended" in final["events"]
    with s.websocket_connect(WS + path + "/events", headers=ORIGIN) as socket:
        assert socket.receive_json()["revision"] == final["revision"]


def evidence(lec):
    from app.models import Note, Segment, Source

    with Session.begin() as db:
        lid = lec["id"]
        seg = Segment(
            lecture_id=lid,
            start=16000,
            end=32000,
            text="A primary key uniquely identifies one row in a database table.",
        )
        note = Note(
            lecture_id=lid,
            topic="Keys",
            subtopic="",
            kind="definition",
            content="A primary key identifies a row.",
            fingerprint="test",
        )
        db.add_all([seg, note])
        db.flush()
        db.add(Source(lecture_id=lid, note_id=note.id, segment_id=seg.id))
        return seg.id, note.id


def test_shared_edits_and_private_bookmarks(group):
    t, s, b, r = group
    path, lec = create(t)
    enroll(s, lec)
    enroll(b, lec)
    sid, nid = evidence(lec)
    shared = f"{path}/notes/{nid}"
    assert s.patch(shared, json={"content": "forged"}).status_code == 403
    assert t.patch(shared, json={"content": "Teacher edit"}).status_code == 200
    note = b.get(path).json()["notes"][0]
    assert note["sources"] == [sid] and note["content"] == "Teacher edit"
    assert len(t.get(shared + "/history").json()) == 2
    personal = path + "/personal"
    pid = s.post(personal, json={"content": "My note", "segment_id": sid}).json()["id"]
    assert b.get(personal).json() == []
    assert t.get(personal).status_code == 403
    item = personal + "/" + str(pid)
    assert b.patch(item, json={"content": "hack"}).status_code == 404
    assert b.delete(item).status_code == 404
    assert s.patch(item, json={"content": "New"}).status_code == 200
    assert s.get(personal).json()[0]["content"] == "New"
    assert s.delete(item).status_code == 204


def draft(t, path, lec, monkeypatch):
    from app import ai

    sid, _ = evidence(lec)
    question = dict(
        kind="boolean",
        text="A key identifies a row.",
        options=["True", "False"],
        correct=0,
        explanation="A primary key identifies a row.",
        difficulty="easy",
        sources=[sid],
    )
    monkeypatch.setattr(
        ai, "structured", lambda schema, *args: schema(title="Keys", questions=[question])
    )
    res = t.post(path + "/quizzes/generate")
    assert res.status_code == 201, res.text
    quiz = res.json()
    return path + "/quizzes/" + str(quiz["id"]), {
        k: v for k, v in quiz.items() if k not in ("id", "published")
    }


def test_quiz_review(group, monkeypatch):
    t, s, b, r = group
    path, lec = create(t)
    enroll(s, lec)
    assert t.post(path + "/quizzes/generate").status_code == 409
    assert s.post(path + "/quizzes/generate").status_code == 403
    q, data = draft(t, path, lec, monkeypatch)
    assert s.get(path + "/quizzes").json() == []
    for change in [dict(correct=2), dict(options=["True"]), dict(sources=[-1]), dict(kind="mcq")]:
        invalid = {**data, "questions": [{**data["questions"][0], **change}]}
        assert t.post(q + "/publish", json=invalid).status_code == 422
    assert s.post(q + "/publish", json=data).status_code == 403
    data["title"] = "Reviewed"
    assert t.post(q + "/publish", json=data).status_code == 200
    assert t.post(q + "/publish", json=data).status_code == 409
    student = s.get(path + "/quizzes").json()[0]
    assert student["title"] == "Reviewed"
    assert "correct" not in student["questions"][0] and "explanation" not in student["questions"][0]


def test_attempt_score_release_and_timeout(group, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from app.quizzes import attempt_query, expire

    t, s, b, r = group
    path, lec = create(t)
    for member in [s, b]:
        enroll(member, lec)
    q, data = draft(t, path, lec, monkeypatch)
    assert t.post(q + "/publish", json={**data, "duration": 60}).status_code == 200
    assert s.get(path + "/quizzes").json()[0]["questions"] == []
    assert t.post(q + "/attempt").status_code == 403
    assert s.post(q + "/attempt").json()["version"] == 0
    body = {"version": 0, "answers": [0]}
    assert s.post(q + "/attempt/save", json=body).status_code == 200
    assert s.post(q + "/attempt/submit", json=body).status_code == 409
    body["version"] = 1
    assert s.post(q + "/attempt/submit", json={**body, "score": 99}).status_code == 422
    assert s.post(q + "/attempt/submit", json={**body, "answers": [9]}).status_code == 422
    result = s.post(q + "/attempt/submit", json=body).json()
    assert result["score"] == 1 and "solutions" not in result
    assert s.post(q + "/attempt/submit", json=body).status_code == 409
    assert t.post(q + "/reveal").status_code == 200
    assert s.get(path + "/quizzes").json()[0]["attempt"]["solutions"][0]["correct"] == 0
    assert b.get(path + "/quizzes").json()[0]["attempt"] is None
    assert b.post(q + "/attempt").status_code == 200
    with Session.begin() as db:
        a = db.scalar(attempt_query(int(q.split("/")[-1]), b.uid))
        a.deadline = datetime.now(timezone.utc) - timedelta(seconds=5)
    expire()
    assert b.get(path + "/quizzes").json()[0]["attempt"]["score"] == 0


def test_analytics_isolation(group, monkeypatch):
    t, s, b, r = group
    path, lec = create(t)
    for student in (s, b):
        enroll(student, lec)
    q, data = draft(t, path, lec, monkeypatch)
    t.post(q + "/publish", json=data)
    for i, student in enumerate((s, b)):
        student.post(q + "/attempt")
        student.post(q + "/attempt/submit", json={"answers": [i], "version": 0})
    stats = t.get(path + "/analytics").json()
    assert stats["highest"] == 100 and stats["lowest"] == 0 and stats["average"] == 50
    assert stats["completion"] == 100 and stats["submitted"] == 2
    assert stats["quizzes"][0]["questions"][0]["incorrect"] == 1
    assert r.get(path + "/analytics").status_code == 403
    assert s.get(path + "/analytics").status_code == 403
    mine = s.get("/api/analytics").json()
    assert (
        mine["students"] == 1
        and mine["average"] == 100
        and not mine["rooms"][0]["quizzes"][0]["questions"]
    )


def test_discussion_permissions_history_and_retries(group):
    t, s, b, r = group
    path, lec = create(t)
    enroll(s, lec)
    url = path + "/discussion"
    data = dict(kind="doubt", body="Which key?", nonce=uuid.uuid4().hex)
    assert s.post(url, json={**data, "kind": "announcement"}).status_code == 403
    assert b.get(url).status_code == 403
    mid = s.post(url, json=data).json()["id"]
    assert s.post(url, json=data).json()["id"] == mid
    assert len(t.get(url).json()) == 1
    assert t.post(url, json={**data, "reply_id": mid, "kind": "message"}).status_code == 200
    assert s.post(f"{url}/{mid}/pin").status_code == 403
    assert t.post(f"{url}/{mid}/pin").status_code == 200
    assert t.post(f"{url}/{mid}/resolve").status_code == 200
    assert s.get(url).json()[0]["resolved"]
    assert t.post(f"{url}/{mid}/remove").status_code == 200
    assert len(s.get(url).json()) == 1
    for _ in range(14):
        res = s.post(url, json={**data, "nonce": uuid.uuid4().hex})
    assert res.status_code == 429


def test_tutor_grounding_and_privacy(group, monkeypatch):
    from app import ai
    from app.tutor import INSUFFICIENT

    t, s, b, r = group
    path, lec = create(t)
    enroll(s, lec)
    enroll(b, lec)
    sid, _ = evidence(lec)
    url = path + "/tutor"
    question = {"question": "What is a primary key?"}
    assert r.get(url).status_code == 403 and t.get(url).status_code == 403
    assert s.post(url, json={"question": "Explain photosynthesis"}).json()["answer"] == INSUFFICIENT

    def reply(schema, instruction, payload):
        assert payload["segments"][0]["id"] == sid
        return schema(supported=True, answer="Identifies one row", explanation="", sources=[sid])

    monkeypatch.setattr(ai, "structured", reply)
    assert s.post(url, json=question).json()["sources"] == [{"id": sid, "start": 1}]
    assert b.get(url).json() == []
    monkeypatch.setattr(
        ai,
        "structured",
        lambda schema, *args: schema(supported=True, answer="Fake", explanation="", sources=[-1]),
    )
    assert s.post(url, json=question).json()["answer"] == INSUFFICIENT
    assert len(s.get(url).json()) == 3
