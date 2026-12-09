import re
import struct

from sqlalchemy import select
from .config import RATE
from .db import Session
from .models import Frame, Lecture


def append_frame(lecture_id, start, pcm):
    if not pcm or len(pcm) % 2 or len(pcm) > RATE * 2:
        raise ValueError("Expected up to one second of 16-bit mono PCM")
    with Session.begin() as db:
        lecture = db.get(Lecture, lecture_id, with_for_update=True)
        if lecture is None or lecture.closed or lecture.status!='live':
            raise ValueError("This lecture is closed")
        if start != lecture.samples:
            previous = db.get(Frame, (lecture_id, start))
            if previous and previous.pcm == pcm:
                return lecture.samples
            raise ValueError("Audio position conflicts with the saved recording")
        end = start + len(pcm) // 2
        if end * 2 > 0xffffffff - 36:
            raise ValueError("WAV recording length limit reached")
        db.add(Frame(lecture_id=lecture_id, start=start, end=end, pcm=pcm))
        lecture.samples = end
        return end


def audio_bytes(db, lecture_id, first, last):
    frames = select(Frame).where(Frame.lecture_id == lecture_id, Frame.end > first,
                                Frame.start < last).order_by(Frame.start)
    for frame in db.scalars(frames.execution_options(yield_per=32)):
        yield frame.pcm[max(0, first-frame.start)*2:(last-frame.start)*2]


def wav_header(samples):
    size = samples * 2
    return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36+size, b"WAVE", b"fmt ", 16, 1, 1,
                       RATE, RATE*2, 2, 16, b"data", size)


def byte_range(header, size):
    if not header:
        return 0, size - 1
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
    if not match or not any(match.groups()):
        raise ValueError
    left, right = match.groups()
    start = int(left) if left else max(0, size-int(right))
    end = min(size-1, int(right)) if left and right else size-1
    if start > end:
        raise ValueError
    return start, end


def wav_stream(lecture_id, samples, start, end):
    header = wav_header(samples)
    if start < 44:
        yield header[start:end+1]
    if end < 44:
        return
    first_byte, last_byte = max(0, start-44), end-44
    pos = first_byte // 2 * 2
    with Session() as db:
        for part in audio_bytes(db, lecture_id, pos//2, last_byte//2+1):
            yield part[max(0, first_byte-pos):last_byte-pos+1]
            pos += len(part)
