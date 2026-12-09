import re
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, literal_column, select

from . import ai
from .auth import Viewer, limit
from .config import RATE
from .db import Session
from .models import Exchange, Segment

router = APIRouter(prefix="/api/lectures/{lid}/tutor")
INSUFFICIENT = "The lecture transcript does not contain sufficient information to answer this question."
IGNORE = set(
    "what which who where how is were did do does about explain please give difference between and or in of was this that teacher me a an the to lecture from are tell can could would mean topic professor example discussed earlier last recent previous summarize said".split()
)


class Ask(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=600)]


class Answer(BaseModel):
    supported: bool
    answer: str = Field(max_length=2400)
    explanation: str = Field(max_length=1800)
    sources: list[int] = Field(max_length=12)


def retrieve(db, lid, question):
    terms = [
        term
        for term in re.findall("[a-z0-9]+", question.lower())
        if term not in IGNORE and len(term) > 1
    ][:20]
    query = select(Segment).where(Segment.lecture_id == lid)
    if not terms:
        if not re.search(
            r"\b(last|recent|previous|earlier|topic|summarize|example)\b", question.lower()
        ):
            return []
        return list(reversed(list(db.scalars(query.order_by(Segment.id.desc()).limit(10)))))
    english = literal_column("'english'::regconfig")
    document = func.to_tsvector(english, Segment.text)
    phrase = func.websearch_to_tsquery(english, " OR ".join(terms))
    matches = (
        query.where(document.op("@@")(phrase))
        .order_by(func.ts_rank(document, phrase).desc(), Segment.id.desc())
        .limit(8)
    )
    found = list(db.scalars(matches))
    if not found:
        return []
    # Include nearby speech to recover clauses split by five-second ASR boundaries.
    nearby = query.where(
        Segment.start >= max(0, found[0].start - 5 * RATE), Segment.start <= found[0].end + 5 * RATE
    ).limit(4)
    return sorted({s.id: s for s in [*found, *db.scalars(nearby)]}.values(), key=lambda s: s.start)


def private(user):
    if user.role != "student":
        raise HTTPException(403, "Personal tutor is for students")


@router.get("")
def history(lid: int, user: Viewer):
    private(user)
    with Session() as db:
        rows = db.scalars(
            select(Exchange)
            .where(Exchange.user_id == user.id, Exchange.lecture_id == lid)
            .order_by(Exchange.id)
        )
        return [
            dict(
                id=r.id,
                question=r.question,
                answer=r.answer,
                explanation=r.explanation,
                sources=r.sources,
            )
            for r in rows
        ]


@router.post("", status_code=201)
def ask(lid: int, user: Viewer, data: Ask):
    private(user)
    limit(("tutor", user.id), 8, 60)
    with Session() as db:
        evidence = {
            s.id: dict(id=s.id, start=s.start / RATE, text=s.text)
            for s in retrieve(db, lid, data.question)
        }
    answer, explanation, sources = INSUFFICIENT, "", []
    if evidence:
        reply = ai.structured(
            Answer,
            "Answer the student's question only if explicitly supported by the retrieved lecture. "
            "Put the teacher's lecture content in answer, optional simplifying paraphrase in explanation. "
            "Do not add outside facts, references, timestamps or URLs in the prose. For missing evidence set supported false, "
            "use empty strings and no sources. If supported cite all relevant segment IDs.",
            dict(question=data.question, segments=list(evidence.values())),
        )
        if (
            reply.supported
            and reply.answer.strip()
            and reply.sources
            and set(reply.sources) <= evidence.keys()
        ):
            answer, explanation = reply.answer, reply.explanation
            sources = [
                dict(id=sid, start=evidence[sid]["start"]) for sid in dict.fromkeys(reply.sources)
            ]
    with Session.begin() as db:
        item = Exchange(
            lecture_id=lid,
            user_id=user.id,
            question=data.question,
            answer=answer,
            explanation=explanation,
            sources=sources,
        )
        db.add(item)
        db.flush()
        return {"id": item.id, "answer": answer, "sources": sources}
