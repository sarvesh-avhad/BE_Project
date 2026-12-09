from datetime import datetime
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    LargeBinary,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Created:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Created, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(String(10))
    version: Mapped[int] = mapped_column(default=0)
    __table_args__ = (CheckConstraint("role in ('teacher','student')"),)


class Subject(Created, Base):
    __tablename__ = "subjects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    __table_args__ = (UniqueConstraint("owner_id", "name"),)


class Lecture(Created, Base):
    __tablename__ = "lectures"
    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    closed: Mapped[bool] = mapped_column(default=False)
    samples: Mapped[int] = mapped_column(BigInteger, default=0)
    asr_cursor: Mapped[int] = mapped_column(BigInteger, default=0)
    note_cursor: Mapped[int] = mapped_column(default=0)
    revision: Mapped[int] = mapped_column(default=0)
    state: Mapped[str | None] = mapped_column(String(12))
    code: Mapped[str | None] = mapped_column(String(16), unique=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def status(self):
        return self.state or ("ended" if self.closed else "live")


class Participant(Created, Base):
    __tablename__ = "participants"
    lecture_id: Mapped[int] = mapped_column(
        ForeignKey("lectures.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    seconds: Mapped[float] = mapped_column(default=0.0)


class Event(Base):
    __tablename__ = "class_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))


class Frame(Base):
    __tablename__ = "audio_frames"
    lecture_id: Mapped[int] = mapped_column(
        ForeignKey("lectures.id", ondelete="CASCADE"), primary_key=True
    )
    start: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    end: Mapped[int] = mapped_column(BigInteger)
    pcm: Mapped[bytes] = mapped_column(LargeBinary)
    __table_args__ = (CheckConstraint('"end" > start AND start >= 0'),)


class Segment(Created, Base):
    __tablename__ = "segments"
    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id", ondelete="CASCADE"), index=True)
    start: Mapped[int] = mapped_column(BigInteger)
    end: Mapped[int] = mapped_column(BigInteger)
    text: Mapped[str]
    __table_args__ = (
        UniqueConstraint("lecture_id", "id"),
        CheckConstraint('"end" > start AND start >= 0'),
    )


class Note(Created, Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id", ondelete="CASCADE"), index=True)
    topic: Mapped[str]
    subtopic: Mapped[str]
    kind: Mapped[str]
    content: Mapped[str]
    fingerprint: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        UniqueConstraint("lecture_id", "id"),
        UniqueConstraint("lecture_id", "fingerprint"),
    )


class Source(Base):
    __tablename__ = "note_sources"
    lecture_id: Mapped[int] = mapped_column(primary_key=True)
    note_id: Mapped[int] = mapped_column(primary_key=True)
    segment_id: Mapped[int] = mapped_column(primary_key=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["lecture_id", "note_id"], ["notes.lecture_id", "notes.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["lecture_id", "segment_id"], ["segments.lecture_id", "segments.id"], ondelete="CASCADE"
        ),
    )


class Quiz(Created, Base):
    __tablename__ = "quizzes"
    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(140))
    questions: Mapped[list] = mapped_column(JSONB)
    duration: Mapped[int] = mapped_column(default=0)
    published: Mapped[bool] = mapped_column(default=False)
    reveal: Mapped[bool] = mapped_column(default=False)


class NoteEdit(Created, Base):
    __tablename__ = "note_edits"
    id: Mapped[int] = mapped_column(primary_key=True)
    note_id: Mapped[int] = mapped_column(ForeignKey("notes.id", ondelete="CASCADE"), index=True)
    editor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    content: Mapped[str]


class Personal(Created, Base):
    __tablename__ = "personal_notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int]
    user_id: Mapped[int]
    content: Mapped[str]
    segment_id: Mapped[int | None] = mapped_column(ForeignKey("segments.id", ondelete="CASCADE"))
    note_id: Mapped[int | None] = mapped_column(ForeignKey("notes.id", ondelete="CASCADE"))
    __table_args__ = (
        ForeignKeyConstraint(
            ["lecture_id", "user_id"],
            ["participants.lecture_id", "participants.user_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("lecture_id", "user_id", "segment_id"),
        UniqueConstraint("lecture_id", "user_id", "note_id"),
    )


class Attempt(Created, Base):
    __tablename__ = "quiz_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    answers: Mapped[list] = mapped_column(JSONB)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    submitted: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[int | None]
    version: Mapped[int] = mapped_column(default=0)
    __table_args__ = (UniqueConstraint("quiz_id", "user_id"),)


class Message(Created, Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    nonce: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))
    body: Mapped[str]
    reply_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id", ondelete="SET NULL"))
    pinned: Mapped[bool] = mapped_column(default=False)
    resolved: Mapped[bool] = mapped_column(default=False)
    removed: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (UniqueConstraint("lecture_id", "author_id", "nonce"),)


class Exchange(Created, Base):
    __tablename__ = "tutor_exchanges"
    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int]
    user_id: Mapped[int]
    question: Mapped[str]
    answer: Mapped[str]
    explanation: Mapped[str]
    sources: Mapped[list] = mapped_column(JSONB)
    __table_args__ = (
        ForeignKeyConstraint(
            ["lecture_id", "user_id"],
            ["participants.lecture_id", "participants.user_id"],
            ondelete="CASCADE",
        ),
    )
