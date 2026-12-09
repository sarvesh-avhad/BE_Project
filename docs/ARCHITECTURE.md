# ClassMind architecture

A single FastAPI process serves the authenticated teacher and student interfaces. Subjects own lecture sessions, with access through teacher ownership or explicit student membership. Development uses Vite's API/WebSocket proxy. The built frontend is served at the backend origin.

```mermaid
flowchart LR
  Mic[Microphone] --> Worklet[AudioWorklet]
  Worklet -->|PCM and sample offset| Capture[FastAPI capture socket]
  Capture --> DB[(PostgreSQL)]
  DB --> ASR[Silero VAD and Faster-Whisper]
  ASR -->|Final segments and cursor| DB
  DB --> Batch[Notes worker and recent context]
  Batch --> AI[AICredits OpenAI model]
  AI --> Validate[Schema and source validation]
  Validate -->|Notes and source links| DB
  DB --> Events[Lecture revision events]
  Events --> UI[Transcript and notes]
  UI -->|Select cited segment| WAV[HTTP range playback]
  DB --> WAV
```

## Audio and transcription

Chrome supplies a mono microphone stream to a 16 kHz AudioContext. An AudioWorklet converts frames to little-endian signed PCM16 and emits a packet every 8,000 samples. Start positions count samples in the stored recording, including silence and excluding pauses. Stop flushes the short trailing packet. Silence removal operates only on the recognizer input. The full PCM stream stays available for playback.

FastAPI accepts one capture socket per lecture. A row lock checks the next contiguous offset, appends audio and updates the total in a transaction. It acknowledges after commit. On reconnect the client compares its queued offsets to the durable offset and retransmits outstanding packets. The browser pauses capture when its in-memory queue reaches about one minute. Closing the tab can lose unacknowledged audio. Committed audio can be resumed in a reopened lecture.

The ASR worker loads Faster-Whisper once. It reads a five-second recording range, applies built-in Silero VAD, supplies the previous transcript tail as context, and offsets segment times by the window origin. Disjoint committed windows and a transactional cursor prevent duplicate inserts from replay. A preliminary decode after three seconds can appear as partial text. The final window replaces that preview. A stopped lecture drains its remaining samples. Fixed window edges can split words or sentences.

## Continuous notes

A separate worker selects up to 24 unprocessed final segments. It triggers at the configured recording-time interval, on simple transition phrases after eight seconds, or after a stopped lecture has drained ASR. It includes the previous two transcript segments and up to six existing notes as context. Only new segment IDs can be cited. The official SDK calls the configured AICredits endpoint with a JSON schema in the instructions and JSON-object response format.

Pydantic validates structure, note type and nonempty source IDs. All source IDs must occur in the selected batch. Notes, source links and the progress cursor commit together. A normalized content hash deduplicates identical text and preserves additional source links. Paraphrases and contradictory claims still need review. Timeouts, rate limits, invalid responses and bad references leave pending data intact and retry with delay up to five minutes. A crash after external generation but before commit can repeat a billed request.

## Display, persistence and scope

The event socket delivers sample count, revision, provisional text and worker states. A changed revision triggers a fresh ordered lecture snapshot. Clicking a note highlights its segments and seeks the recording to the earliest source time. Byte-range WAV responses read frames in batches. Each playback request reads a fixed-length snapshot, including during an ongoing recording. Finalized data survives a process restart. One room task reads progress once per half-second per active classroom and sends changed state through bounded subscriber queues. Each subscriber is authenticated and checked for membership. A late join or reconnect triggers an authorized fresh snapshot. The number of students has no effect on ASR or note-generation requests.

## Collaborative services

Argon2id protects passwords. A signed, expiring JWT in an HttpOnly, SameSite Strict cookie carries the user ID and revocation version. Current database roles and membership govern each request. Teacher-only capture checks access on each packet. Event subscribers are periodically rechecked. Origin checks and the custom write header protect browser mutations. HTTPS hosting pins one origin and enables Secure cookies.

Recording closure and classroom lifecycle are independent. The final audio cursor and note worker can drain after the teacher stops. Classroom changes use a row lock and an ordered event ID. Sockets deliver public state and typed invalidations. Clients fetch discussion, quiz, history and note data from permission-checked endpoints. Private notes and tutor history stay outside the shared stream.

Quiz generation uses up to 60 recent finalized segments. A teacher reviews a draft before publishing an immutable question set. Attempt writes serialize, verify version and check the server deadline. A background task grades expired attempts from the last saved answers. The teacher can release answers after submission. Charts use persisted membership, attendance and grade rows.

The student tutor uses PostgreSQL English text ranking with adjacent context or recent speech for time-relative questions. Only validated IDs from the retrieval set become clickable sources. Questions and selected excerpts go to AICredits. Missing evidence and invalid references produce an explicit insufficient-evidence response. Factual entailment and broader classroom accuracy still require human evaluation.
