import os
from functools import lru_cache

from .config import RATE


@lru_cache
def recognizer():
    from faster_whisper import WhisperModel
    return WhisperModel(os.getenv("WHISPER_MODEL", "tiny.en"), device=os.getenv("WHISPER_DEVICE", "cpu"),
                        compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"), cpu_threads=4)


def transcribe(pcm, previous=""):
    import numpy as np
    audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    segments, _ = recognizer().transcribe(audio, language="en", beam_size=3, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 350, "min_speech_duration_ms": 150},
        initial_prompt=previous[-240:] or None, condition_on_previous_text=False)
    result = []
    for s in segments:
        start = max(0, round(s.start * RATE))
        end = min(len(audio), round(s.end * RATE))
        if start < end and s.text.strip():
            result.append((start, end, s.text.strip()))
    return result
