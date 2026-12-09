import os
import secrets
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Annotated, Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr, StringConstraints
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from .config import ROOT
from .db import Session
from .models import Lecture, Participant, Subject, User

router = APIRouter(prefix="/api/auth")
COOKIE = "classmind_session"
TTL = 12 * 3600
hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_hex(32))
limits = defaultdict(deque)
limit_lock = Lock()


def secret_file(name):
    path = ROOT / ".local" / name
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        try:
            with path.open("x", encoding="ascii") as f:
                f.write(secrets.token_urlsafe(48))
        except FileExistsError:
            pass
    value = path.read_text(encoding="ascii").strip()
    if len(value) < 32:
        raise RuntimeError("Invalid local secret")
    return value


KEY = os.getenv("CLASSMIND_JWT_SECRET") or secret_file("jwt.secret")
if len(KEY) < 32:
    raise RuntimeError("Use a JWT secret of at least 32 characters")


def limit(key, count, seconds):
    now = time.monotonic()
    with limit_lock:
        times = limits[key]
        while times and times[0] <= now - seconds:
            times.popleft()
        if len(times) >= count:
            raise HTTPException(429, "Too many requests. Try again shortly.")
        times.append(now)


class Login(BaseModel):
    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
        ),
    ]
    password: SecretStr = Field(min_length=10, max_length=256)


class Registration(Login):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    role: Literal["teacher", "student"]


def profile(user):
    return dict(id=user.id, name=user.name, email=user.email, role=user.role)


def issue(user, response):
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(user.id),
            "ver": user.version,
            "iat": now,
            "exp": now + TTL,
            "iss": "classmind",
            "jti": secrets.token_hex(16),
        },
        KEY,
        algorithm="HS256",
    )
    response.set_cookie(
        COOKIE,
        token,
        max_age=TTL,
        httponly=True,
        samesite="strict",
        secure=bool(os.getenv("CLASSMIND_ORIGIN")),
    )
    return profile(user)


def identify(token):
    try:
        claims = jwt.decode(
            token or "",
            KEY,
            algorithms=["HS256"],
            issuer="classmind",
            options={"require": ["sub", "exp", "ver", "iat"]},
        )
        with Session() as db:
            user = db.get(User, int(claims["sub"]))
            if user and user.version == claims["ver"]:
                return user
    except (jwt.InvalidTokenError, ValueError, TypeError):
        pass
    raise HTTPException(401, "Sign in to continue")


def current(request: Request):
    return identify(request.cookies.get(COOKIE))


Actor = Annotated[User, Depends(current)]


def teacher(user: Actor):
    if user.role != "teacher":
        raise HTTPException(403, "Teacher access required")
    return user


def student(user: Actor):
    if user.role != "student":
        raise HTTPException(403, "Student access required")
    return user


Teacher = Annotated[User, Depends(teacher)]
Student = Annotated[User, Depends(student)]


def check_subject(sid: int, user: Teacher):
    with Session() as db:
        obj = db.get(Subject, sid)
        if not obj or obj.owner_id != user.id:
            raise HTTPException(404, "Subject unavailable")
    return user


def access(lid, user, write=False):
    with Session() as db:
        lec = db.get(Lecture, lid)
        if lec and not write and user.role == "student" and db.get(Participant, (lid, user.id)):
            return user
        if lec and user.role == "teacher" and db.get(Subject, lec.subject_id).owner_id == user.id:
            return user
    raise HTTPException(403, "This classroom is unavailable to your account")


def viewer(lid: int, user: Actor):
    return access(lid, user)


def owner(lid: int, user: Teacher):
    return access(lid, user, True)


Viewer = Annotated[User, Depends(viewer)]
Owner = Annotated[User, Depends(owner)]


@router.post("/register", status_code=201)
def register(data: Registration, request: Request, response: Response):
    limit(("register", request.client.host), 40, 60)
    user = User(
        email=data.email.casefold(),
        role=data.role,
        name=data.name,
        password_hash=hasher.hash(data.password.get_secret_value()),
    )
    try:
        with Session.begin() as db:
            db.add(user)
            db.flush()
    except IntegrityError:
        raise HTTPException(409, "This email is already registered")
    return issue(user, response)


@router.post("/login")
def login(data: Login, request: Request, response: Response):
    email = data.email.casefold()
    limit(("login", request.client.host, email), 8, 60)
    limit(("ip", request.client.host), 80, 60)
    with Session() as db:
        user = db.scalar(select(User).where(User.email == email))
    try:
        hasher.verify(user.password_hash if user else dummy_hash, data.password.get_secret_value())
    except VerificationError:
        raise HTTPException(401, "Incorrect email or password")
    if not user:
        raise HTTPException(401, "Incorrect email or password")
    return issue(user, response)


@router.get("/me")
def me(user: Actor):
    return profile(user)


@router.post("/logout")
def logout(response: Response, user: Actor):
    with Session.begin() as db:
        db.execute(update(User).where(User.id == user.id).values(version=User.version + 1))
    response.delete_cookie(COOKIE)
    return {"ok": True}


class Claim(BaseModel):
    code: SecretStr


@router.post("/claim")
def claim(data: Claim, user: Teacher):
    limit(("claim", user.id), 5, 300)
    if not secrets.compare_digest(
        data.code.get_secret_value().strip().encode(), secret_file("legacy-code.txt").encode()
    ):
        raise HTTPException(403, "Check the local recovery code")
    try:
        with Session.begin() as db:
            count = db.execute(
                update(Subject).where(Subject.owner_id.is_(None)).values(owner_id=user.id)
            ).rowcount
            if not count:
                raise HTTPException(409, "No unclaimed subjects remain")
    except IntegrityError:
        raise HTTPException(409, "Rename your matching subjects before importing")
    return {"imported": count}
