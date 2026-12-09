"""One polling task per active lecture. Only invalidations and public status travel on the socket."""

import asyncio
import time
from collections import Counter

from fastapi import HTTPException
from sqlalchemy import select, update

from .db import Session
from .models import Event, Participant

rooms = {}


def changes(lid, since):
    with Session() as db:
        query = select(Event).where(Event.lecture_id == lid)
        if since is None:
            return db.scalar(
                query.with_only_columns(Event.id).order_by(Event.id.desc()).limit(1)
            ) or 0, []
        events = list(db.scalars(query.where(Event.id > since).order_by(Event.id)))
        return (events[-1].id if events else since), [e.kind for e in events]


def credit(lid, elapsed):
    with Session.begin() as db:
        for uid, seconds in elapsed.items():
            db.execute(
                update(Participant)
                .where(Participant.lecture_id == lid, Participant.user_id == uid)
                .values(seconds=Participant.seconds + seconds)
            )


class Room:
    def __init__(self, lid, progress):
        self.lid = lid
        self.progress = progress
        self.sinks = set()
        self.students = Counter()
        self.since = {}
        self.pending = []
        self.is_live = False
        self.task = asyncio.create_task(self.poll())

    def join(self, user):
        queue = asyncio.Queue(maxsize=40)
        self.sinks.add(queue)
        if user.role == "student":
            self.students[user.id] += 1
            if self.students[user.id] == 1:
                self.since[user.id] = time.monotonic()
                self.pending.append("student_connected")
        return queue

    async def leave(self, user, queue):
        self.sinks.discard(queue)
        seconds = 0
        if user.role == "student":
            self.students[user.id] -= 1
            if not self.students[user.id]:
                del self.students[user.id]
                self.pending.append("student_left")
                if user.id in self.since:
                    started = self.since.pop(user.id)
                    if self.is_live:
                        seconds = time.monotonic() - started
        if not self.sinks:
            self.task.cancel()
            rooms.pop(self.lid, None)
        if seconds:
            await asyncio.to_thread(credit, self.lid, {user.id: seconds})

    async def poll(self):
        last = None
        cursor = None
        stamp = time.monotonic()
        try:
            while True:
                state = await asyncio.to_thread(self.progress, self.lid)
                if state is None:
                    return
                self.is_live = state["status"] == "live"
                cursor, kinds = await asyncio.to_thread(changes, self.lid, cursor)
                now = time.monotonic()
                if now - stamp >= 5 or state["status"] != "live":
                    elapsed = {uid: now - start for uid, start in self.since.items()}
                    self.since = {uid: now for uid in self.students} if state["status"] == "live" else {}
                    stamp = now
                    if elapsed and (state["status"] == "live" or last and last["status"] == "live"):
                        await asyncio.to_thread(credit, self.lid, elapsed)
                state.update(connected=len(self.students), event_id=cursor)
                if last and last["asr_cursor"] != state["asr_cursor"]:
                    kinds.append("transcript_updated")
                if last and last["note_cursor"] != state["note_cursor"]:
                    kinds.append("notes_updated")
                kinds.extend(self.pending)
                self.pending.clear()
                # A newly connected viewer always gets the current snapshot.
                for q in self.sinks:
                    if q.full():
                        while not q.empty():
                            q.get_nowait()
                        q.put_nowait(None)
                    elif state != last or kinds or not getattr(q, "initialized", False):
                        q.put_nowait(dict(**state, events=list(dict.fromkeys(kinds))))
                        q.initialized = True
                last = state
                await asyncio.sleep(0.5)
        finally:
            for q in self.sinks:
                if not q.full():
                    q.put_nowait(None)


async def stream(ws, lid, user, progress, verify):
    await ws.accept()
    if lid not in rooms:
        rooms[lid] = Room(lid, progress)
    room = rooms[lid]
    queue = room.join(user)
    receive = asyncio.create_task(ws.receive())
    ticket = None
    checked = time.monotonic()
    try:
        while True:
            if ticket is None:
                ticket = asyncio.create_task(queue.get())
            done, _ = await asyncio.wait(
                [ticket, receive], timeout=3, return_when=asyncio.FIRST_COMPLETED
            )
            if receive in done:
                return
            if time.monotonic() - checked >= 3:
                await asyncio.to_thread(verify, ws, lid)
                checked = time.monotonic()
            if ticket in done:
                state = ticket.result()
                ticket = None
                if state is None:
                    await ws.close(1012)
                    return
                if user.role == "student":
                    state["events"] = [kind for kind in state["events"] if kind != "quiz_submitted"]
                await ws.send_json(state)
    except HTTPException:
        await ws.close(1008)
    except OSError:
        pass
    finally:
        receive.cancel()
        if ticket:
            ticket.cancel()
        await room.leave(user, queue)
