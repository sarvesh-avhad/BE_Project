# ClassMind project context

## Collaborative platform · Integration · 9 December 2026

The current release extends each lecture into a classroom. A teacher owns the subject and capture stream. Students join by code, receive persisted transcript and note revisions, and retain access to their lecture history. Personal notes and tutor conversations belong to individual students. Teachers review quizzes, control answer release, moderate discussions and see attendance and scores. See the [workflow](README.md), [architecture](docs/ARCHITECTURE.md) and [verification matrix](docs/REQUIREMENTS_TRACEABILITY.md).

Migration to Alembic 0008 preserved the original column hashes for two subjects, two lectures, 84 audio frames (669,440 samples), nine segments, four notes and nine source links. The original library remains unassigned until the intended teacher uses Profile to import it with the private local code. Never put this code in project documentation.

The local release uses a single server worker and separate browser profiles for simultaneous accounts. On a classroom socket closure the client checks lecture access before reconnecting. A denied request clears the lecture, and an expired login returns to sign-in. Temporary transport failures still permit retry.

The next evaluation is a consented classroom pilot with physical microphones and separate devices over trusted HTTPS. Measure transcript error, display latency, citation quality, attendance continuity and quiz quality. Browser tests use synthetic speech and do not establish these classroom outcomes.

## Collaborative platform · Phase 0 audit · 9 December 2026

Baseline commit 85c2d81 uses six PostgreSQL tables, one capture writer per lecture and one events connection per viewer. The browser reconciles durable sample offsets and reloads snapshots when revision changes. ASR and notes workers share only persisted state. Host and origin checks provide no identity boundary. Extend the existing lecture ID, preserve PCM and source rows, gate reads and writes on identity, and multiplex classroom notifications separately from AI processing.

After starting the stopped local database and server, 12 backend, 2 frontend and 3 original Chrome checks passed. The synthetic browser run recorded 31.056 s, saw 6 final segments and 3 notes, and replayed a source at 10 s. Before migration the database contained two subjects, two lectures (one open) and 669,440 samples. Existing content requires explicit, local proof of ownership before it becomes visible to a new account.

## Historical single-user baseline · 8 December 2026

The repository started with only the two academic references. The working application is a single-user English lecture notebook with a local PostgreSQL database. Its primary workflow is microphone capture → local speech recognition → AICredits notes → cited transcript → original-audio replay. The student can reopen the saved lecture. The project is running on [127.0.0.1:8174](http://127.0.0.1:8174) on this workstation.

| Area | Implementation |
|---|---|
| Library and workspace | React/Vite/TypeScript/Tailwind. Subject management, lecture creation, capture controls, live transcript, search, notes, source replay, reopen and deletion. |
| Capture and audio | Same-origin FastAPI WebSockets, sample-indexed PCM16 frames, commit acknowledgements, resume offsets and ranged WAV playback. |
| Transcription | Faster-Whisper 1.2.1 with integrated Silero VAD, tiny.en, CPU int8, four ASR threads. Preliminary text is separate from stored final text. |
| Notes | Independent worker with transcript/previous note context, application-validated structured output and a relational source table. Retry progress is derived from the database. |
| Database | PostgreSQL 18.3, SQLAlchemy 2 and Alembic revision 0001. A dedicated native cluster under ignored .local binds only to 127.0.0.1:55438. |
| Runtime | Python 3.11.16, Node 24.11.1. Host reports 16 logical processors, about 15.7 GiB RAM and an RTX 2050 with 4 GiB VRAM. CPU inference was exercised. |

## Measured verification

- **Backend:** 12 pytest cases passed with a real temporary PostgreSQL schema. Coverage includes frame validation/idempotence, WAV byte ranges, origin guards, source constraints, partial replacement, malformed provider output, outage recovery, and continuing to record and transcribe while notes are blocked. A fresh-process regression reopened queued audio twice and verified the original bytes and note-source identities. The failure and restart tests use controlled external-service adapters.
- **Frontend:** TypeScript and Vite production build passed; two Vitest component/formatting checks passed.
- **Browser:** Playwright and installed Chrome completed the real microphone-to-ASR-to-AICredits-to-playback flow with synthesized speech through Chrome’s test microphone. After pausing/resuming it displayed the first final transcript in 6.495 s measured from resume. It saved 30.856 s of audio, reopened 6 finalized segments and 3 notes in the sampled snapshot, highlighted a source and played from 5.0 s. A second browser test verified denied microphone permission, retry controls and 390 px viewport width. Both tests remove their generated subjects and lectures.
- **Reconnect:** A third Chrome test interrupted transmission after the first committed packet. The browser reconnected and retransmitted the dropped frame. Its bytes matched the same sample range in the saved WAV. All three browser cases passed individually.
- **Processing observations:** On the successful synthetic run six full five-second windows took 453–516 ms each to decode; the first partial decode took 1.312 s. The first five-segment note batch took 4.781 s. Timing includes different parts of the pipeline. The paper's median speech-end/display, WER and faithfulness targets still require a classroom dataset.
- **Configuration:** `pip check` and `docker compose config --quiet` passed. The live application and DB checks used native PostgreSQL. The Docker engine was inaccessible from the initial environment check.
- **Resolved defect:** Browser acceptance initially exposed a source-replay issue with unloaded audio metadata. Explicitly loading the selected audio snapshot fixed it. The passing check asserts actual playback and seek position after reopening.

## AICredits decision

The owner supplied the key and base URL. The model identifier was selected from the provider catalogue. The ignored .env holds the exact local settings. No provider credential is needed by the frontend. The following was a one-passage synthetic comparison, using the same two definitions and segment ID. Times are single observations.

| Model | Valid notes | Request time | Listed context | Catalogue input / output INR per million tokens, observed 8 Dec |
|---|---:|---:|---:|---:|
| openai/gpt-4o-mini | 2 | 3.30 s | 128,000 | 14.62 / 58.47 |
| openai/gpt-4.1-mini | 2 | 2.44 s | 1,047,576 | 38.98 / 155.93 |

Both models cited the supplied segment. The selected 4.1-mini reproduced both definitions directly. The 4o-mini response added a relational explanation. The MVP favors direct grounding on this smoke case. The lower-priced model remains a candidate for a larger blinded evaluation. Catalogue prices describe the observation date; account billing was not measured. The production path uses the configured identifier and endpoint, with no fallback model.

## Operational limits and next task

One backend process runs both workers. Use one trusted workstation and obtain recording consent. Original audio remains until the lecture is deleted. An abrupt tab close can lose unacknowledged frames. A process restart can repeat an in-flight provider request. Resuming relies on the durable offsets. Exact-content deduplication cannot catch all paraphrases. Short ASR windows can split words. Generated notes need human review for factual support.

The next task is a consented physical-microphone pilot with reference transcripts, human timing marks and teacher notes. A noisy-room benchmark, long outage/soak tests, GPU comparison, multi-classroom load and all academic metrics are outstanding. Shared-user roles, slide understanding, diarization, embeddings/RAG, quizzes and other advanced requirements remain in the [traceability matrix](docs/REQUIREMENTS_TRACEABILITY.md) and [roadmap](DEVELOPMENT_ROADMAP.md).
