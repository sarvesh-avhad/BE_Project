from datetime import datetime
from sqlalchemy import (BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
                        LargeBinary, String, UniqueConstraint, func)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Created:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Subject(Created, Base):
    __tablename__ = "subjects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)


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


class Frame(Base):
    __tablename__ = "audio_frames"
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id", ondelete="CASCADE"), primary_key=True)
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
    __table_args__ = (UniqueConstraint("lecture_id", "id"), CheckConstraint('"end" > start AND start >= 0'))


class Note(Created, Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id", ondelete="CASCADE"), index=True)
    topic: Mapped[str]
    subtopic: Mapped[str]
    kind: Mapped[str]
    content: Mapped[str]
    fingerprint: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    __table_args__ = (UniqueConstraint("lecture_id", "id"), UniqueConstraint("lecture_id", "fingerprint"))


class Source(Base):
    __tablename__ = "note_sources"
    lecture_id: Mapped[int] = mapped_column(primary_key=True)
    note_id: Mapped[int] = mapped_column(primary_key=True)
    segment_id: Mapped[int] = mapped_column(primary_key=True)
    __table_args__ = (
        ForeignKeyConstraint(["lecture_id", "note_id"], ["notes.lecture_id", "notes.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["lecture_id", "segment_id"], ["segments.lecture_id", "segments.id"], ondelete="CASCADE"),
    )
