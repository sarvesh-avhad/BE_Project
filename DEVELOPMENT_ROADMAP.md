# Development roadmap

The first table captures the original single-user release. See the collaborative release section below for the current implementation.

Status as of 8 December 2026. A software acceptance check and a classroom evaluation answer different questions. Test IDs refer to [the academic traceability matrix](docs/REQUIREMENTS_TRACEABILITY.md).

| Phase | Delivered work | Acceptance gate and status |
|---|---|---|
| 1. Foundation | Git project, React/Vite/TypeScript/Tailwind, FastAPI, SQLAlchemy, PostgreSQL, Alembic, private settings and Compose database definition | Built client, live backend and migrated native PG18 exercised by the browser. Compose configuration validated; container execution unverified. |
| 2. Capture | AudioWorklet PCM16, microphone permission workflow, start/pause/resume/stop, reconnect buffer and durable offsets | Synthetic Chrome microphone to PostgreSQL verified (T1); malformed data and offset replay tested (T2). Physical classroom microphone and extended outage testing pending. |
| 3. Transcription | English tiny.en on CPU, Silero VAD, preview/final windows, sample-based timestamps | Real speech synthesis transcribed in Chrome (T1); partial replacement and recovery tested (T2–T4). Classroom WER and display-delay distribution pending. |
| 4. Provider | Official SDK, exact base URL, account catalogue, OpenAI model comparison, JSON and source validation | Live synthetic calls and validated notes passed (T1, T5). Long-run cost, reliability and human quality comparison pending. |
| 5. Continuous notes | Separate worker, bounded context, configurable triggers, incremental writes, retries, identical-content merging | Live note before stop (T1), outage isolation and recovery (T2). Semantic duplication and annotated-boundary comparison require classroom review. |
| 6. Traceability | Same-lecture foreign keys, timestamped transcript, source highlighting, WAV range seeking | Verified note click, highlighted text and actual playback position in Chrome (T1). Human timestamp alignment on noisy speech pending. |
| 7. Persistence | Durable frames, segments, notes and cursors, saved lecture library, deletion | Browser reopen, byte-for-byte range checks and two fresh backend processes tested (T1–T3). |
| 8. Integration and evaluation | API, WebSocket, DB, client and live browser tests; private loopback review; latency observations | Automated single-user path verified. Physical class pilot, annotated dataset, long-session load and educational evaluation remain open. |
| 9. Academic extensions | Requirements and evaluation procedures mapped | Deferred. Start with consent/enrollment/teacher control for shared access, then collect labeled slide/speaker data, validate multimodal fusion, and add grounded retrieval and quizzes. |

## Academic evaluation gate

Use a consented English lecture on the intended classroom microphone. Record room, device, model and interval, mark recording times manually, and collect reference text and teacher notes. Compare transcript WER, source-seek alignment, median end-of-chunk display delay, supported claims, note delay and call count. Tune on development recordings before applying the held-out protocol. Continue to preserve original recordings only for the consented retention period.

The later backlog includes syllabus mapping, subject-level memory, flashcards, flowcharts, mind maps, infographics, revision suggestions, teacher insights, LMS integration, multilingual and accessible study workflows. Each future module has a data and evaluation dependency in the academic matrix.

## Collaborative classroom release · 9 December 2026

- **0 · Audit** — 12 backend, 2 client and 3 browser checks passed on commit 85c2d81. Preserve the recording, ASR and note pipelines.
- **1 · Identity** — Argon2id, JWT cookie, server-side roles, subject ownership, original library import and logout revocation. 14 backend cases passed.
- **2 · Sessions** — Scheduled, live, ended and archived states, per-teacher ownership, protected joining, persistent membership and separate recording stop. 15 backend cases passed.
- **3 · Distribution** — A shared per-lecture task publishes revisions and presence. Membership, end notification and reconnect tests passed with all 16 backend checks.
- **4 · Notes** — Append-only shared edits, history and owner-only personal notes and bookmarks. 17 backend cases and the TypeScript check passed.
- **5 · Quiz generation** — Reused AICredits, added draft validation, teacher editing, publication and answer redaction. 18 backend tests passed. Live provider verification follows in integration.
- **6 · Attempts** — Versioned autosave, unique attempts, backend deadlines, grading, delayed answer release and archive handling. 19 backend cases passed.
- **7 · Analytics** — Stored attendance, submissions, individual histories, quiz distributions, completion, leaderboard and Recharts views. 20 backend cases passed, including tenant isolation and known 0/100 scores.
- **8 · Discussion** — Session messages, replies, announcements, idempotency keys, rate limits, pinning, resolution and removal. 21 backend cases and TypeScript passed.
- **9 · Tutor** — Per-student history, PostgreSQL text ranking with adjacent and recent segments, server-selected source offsets and abstention for missing or invalid evidence. 22 backend cases passed.
- **10 · Integration and quality** — Production build, 22 backend tests, two frontend tests and five Chrome workflows passed. The isolated classroom run used one teacher, two students, real ASR and AICredits with synthetic speech. Logout revoked the open classroom without a reconnect loop. The recording regression produced six final segments and four notes from 30.784 seconds, replayed a source at 10 seconds and reopened the lecture. Separate checks covered microphone denial and byte-identical capture recovery. Migration 0008 preserved the original data. Signed-out library and audio checks returned HTTP 401.

Next, pilot on separate devices with a physical microphone and consent. Collect E1–E6 evidence from the [evaluation plan](docs/REQUIREMENTS_TRACEABILITY.md) before making classroom quality or scale claims.
