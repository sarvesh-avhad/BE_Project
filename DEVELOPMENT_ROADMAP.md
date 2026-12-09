# Development roadmap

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

## Next acceptance gate

Use a consented English lecture on the intended classroom microphone. Record room, device, model and interval, mark recording times manually, and collect reference text and teacher notes. Compare transcript WER, source-seek alignment, median end-of-chunk display delay, supported claims, note delay and call count. Tune on development recordings before applying the held-out protocol. Continue to preserve original recordings only for the consented retention period.

The later backlog includes syllabus mapping, subject-level memory, flashcards, flowcharts, mind maps, infographics, revision suggestions, teacher insights, LMS integration, multilingual and accessible study workflows. Each future module has a data and evaluation dependency in the academic matrix.
