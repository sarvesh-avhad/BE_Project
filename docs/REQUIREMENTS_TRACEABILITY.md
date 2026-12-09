# Academic requirements and verification

The primary reference is the [Stage-I report](../IT_BE_IT_Project_Stage_1.pdf), especially printed pp. 5–7 (scope and project plan), 14–16 (requirements), 19–22 (roles, workflow and entities), 23–27 (methods and expected outcomes) and 29–35 (extensions and submission). The [research paper](../ClassMind_Research_Paper.docx) contributes proposed algorithms in §V and an evaluation protocol in §VI. Its experiment tables contain no measured results. Stage-I numbers and paper FR numbers refer to different lists.

The MVP supports one English-speaking lecturer, one recorder and one microphone. “Tested” below refers to the indicated software check. Classroom effectiveness requires separate academic evidence. The test register links each case to executable code or a future acceptance procedure.

| Stage-I requirement and objective | Paper requirement | Module, delivery scope and implementation | Test case | Evaluation measure |
|---|---|---|---|---|
| 1. Capture a lecture while the student listens | FR1 | Browser microphone, 16 kHz mono PCM, half-second packets, original audio in PostgreSQL | T1, T2, T3 | Received samples, replay duration, end-to-end loss |
| 2. Display speech promptly and in order | FR2 | Local Silero VAD and Faster-Whisper, preliminary 3 s decode and committed 5 s windows. Stop flushes the tail. | T1, T2, T4 | E1 WER and end-of-chunk to display delay |
| 3. Timestamp speech and identify speakers | FR2–3 | Sample-based start/end and source highlighting in MVP. Speaker labels and enrollment deferred. | T1–T3; F1 | Seek error in seconds; E1 DER |
| 4. Detect changing slides | FR4 | Later video capture and stable frame-difference threshold. Add timestamped Slide entity. | F2 | E2 event precision, recall, F1 |
| 5. Read text, equations and diagrams | FR5 | Later OCR plus evaluated visual interpretation using a permitted provider. | F2 | Character error rate, teacher diagram ratings |
| 6. Combine speech, slide and prior concepts | FR6 | Recent transcript and note context in MVP. Slide-time alignment and earlier-topic retrieval deferred. | T1; F2, F3 | E3 coverage gain versus audio-only baseline |
| 7. Generate useful study notes incrementally | FR7 | OpenAI SDK via AICredits, validated typed notes and same-lecture source links. Preserve earlier notes. Important questions and question banks follow the quiz module. | T1–T3, T5 | E3 correctness, supported claims, ROUGE-L, BERTScore |
| 8. Detect topic boundaries and limit calls | FR7 | Configurable 25 s content interval, simple transition phrases, bounded batches and final flush. Embedding cosine/slide-change method and thresholds deferred. | T2; F3 | Calls per lecture versus fixed interval, seconds after annotated boundary |
| 9. Store searchable knowledge with metadata | FR8 | Relational segments, notes, subjects and recording offsets; substring search in an open transcript. EmbeddingChunk and semantic search deferred. | T1–T3; F4 | Source integrity, index growth, retrieval recall |
| 10. Answer questions using lecture evidence | FR9 | tutor.py ranks current lecture text in PostgreSQL, includes adjacent or recent evidence, validates citations, supports replay, abstention and private history. Arbitrary time filters remain open. | T7, T8, F4 | E4 Recall@5, MRR, groundedness and relevance |
| 11. Produce valid quizzes | FR10 | quizzes.py generates transcript-based MCQ and true/false drafts, validates options and references, supports teacher review, timed attempts, server scoring and controlled answer release. | T7, T8, F5 | E5 teacher acceptance, correctness and difficulty |
| 12. Present live material to students | FR11 | rooms.py and live.py authorize lecture access and distribute updates. Workspace supports source replay, shared edits, private bookmarks, quizzes and moderated discussions. | T1, T6–T9 | Display delay, task completion, accessibility checks |
| 13. Help teachers find knowledge gaps | FR11 | analytics.py and Analytics.tsx report attendance, scores and question accuracy from session records. Independent course rosters and administration remain open. | T7, T8, F6 | Role isolation, completion rate, teacher insight ratings |
| 14. Connect lectures within a course | FR9 | Subject groups lectures now. Cross-lecture semantic memory, related concepts and prerequisite links are later work. | T1; F4 | E4 cross-lecture relevance and access boundaries |

## Operational and academic evidence

| Objective | Implementation or future acceptance | Evidence and outstanding measure |
|---|---|---|
| Performance, reliability and failure isolation | Separate ASR/notes workers, persisted sample and segment cursors, transaction-before-ack, retry with backoff. | T2–T5. Collect capture, transfer, DB write, recognition and display distributions; track memory, CPU, throughput and API failures under sustained load (E6). |
| Accuracy and traceability | Per-note source IDs constrained within the lecture, original recordings retained for playback. | T1–T3 and T5. Source existence does not establish that every generated claim follows from it. Evaluate human faithfulness and the proposed low-grounding flag. |
| Privacy, access and retention | Argon2id, revocable JWT cookie, role, owner and membership checks, private notebooks and tutor history, origin checks and explicit library import. | T2, T4, T7–T9. Define consent, institutional enrollment, retention and redaction policy before wider use. |
| Maintainability, portability and extensibility | Separate speech, provider, audio and persistence modules, migration, native PostgreSQL or Compose database. | Build, contract tests and restart test. Multi-classroom workers, load testing, full deployment packaging, local embeddings and extra languages are future work. |
| Usability and educational benefit | Visible timestamps, keyboard controls, paired panels, search and replay. | T1 and T6. Teacher/student usability sessions must evaluate listening effort, note completeness and revision usefulness. |
| Cost efficiency | Bounded batches, context window and exact-model configuration. | Provider smoke checks and E3 cost/call baseline. Track real billed costs and repeat runs to quantify variability. |

## Test register

- **T7** — [Classroom API tests](../backend/tests/test_classroom.py) cover identity, permissions, lifecycle, live updates, private data, quiz validation and scoring, analytics, moderation and tutor grounding.
- **T8** — [Classroom browser workflow](../frontend/e2e/classroom.spec.ts) connects a teacher and two students, including a late joiner, through recording, shared and personal notes, quizzes, discussion, tutor replay and archive.
- **T9** — [Session revocation](../frontend/e2e/access.spec.ts) checks that logout elsewhere clears the classroom and stops reconnects.

- **T1** — [Browser acceptance test](../frontend/e2e/lecture.spec.ts). Create subject and lecture, start, pause, resume, observe live transcript and notes, stop, reopen, select a note, highlight source and verify playback position. Uses synthetic microphone audio, real PostgreSQL, ASR and AICredits.
- **T2** — [Backend integration tests](../backend/tests/test_lecture.py). PostgreSQL migration, original byte ranges, idempotent replay, source constraints, final timestamps, merge and recovery after simulated provider failure.
- **T3** — [Fresh-process recovery](../backend/tests/test_restart.py). Two fresh Python processes reopen persisted audio, transcript, notes and source IDs. Deterministic adapters isolate the persistence check.
- **T4** — Backend partial-to-final, malformed packet, duplicate subject, invalid origin and range tests in the T2 suite.
- **T5** — Provider schema and citation rejection tests in T2 plus real catalogue and synthetic-generation checks documented in project context.
- **T6** — [Client component and timestamp checks](../frontend/src/Workspace.test.tsx) and the live controls exercised by T1.
- **Capture recovery** — [Interrupted transport](../frontend/e2e/reconnect.spec.ts) verifies byte-identical retransmission at the original sample position. [Denied microphone permission](../frontend/e2e/permissions.spec.ts) verifies retry controls, zero stored samples and mobile viewport width.
- **F1–F6** are planned tests: F1 labelled-speaker ASR, F2 manually marked slide events and OCR, F3 topic and grounding ablations, F4 current/time-range/cross-lecture retrieval, F5 teacher-reviewed quizzes, F6 enrollment and instructor workflows.

## Evaluation protocol

| Paper Table II target | Required evaluation |
|---|---|
| Median live transcript delay ≤5 s after chunk end; classroom WER ≤15% | E1 compares offline Whisper, 5 s and 10 s chunking with/without VAD. Report WER, DER when available, warm/cold latency and hardware. |
| Slide-change F1 ≥0.95 | E2 compares detections to annotated transitions, includes diagrams, equations, text and code. |
| Notes within 60 s of a boundary; ≥90% supported claims; ≥70% fewer calls than fixed intervals | E3 compares fixed audio-only, boundary audio-only, and boundary plus slides. Include two-rater coverage/correctness, unsupported fraction, ROUGE-L, BERTScore, grounding-flag ablation and calls. |
| Retrieval Recall@5 ≥0.85 | E4 also measures MRR, answer relevance and groundedness with and without slides or lecture memory. |
| ≥80% quizzes accepted without editing | E5 requires teacher review of answer keys, distractors and difficulty. |
| No numerical E6 throughput target specified | Report latency and throughput as simultaneous lecture count grows. |

Collect consented classroom recordings across subjects, speakers and acoustic conditions. Two annotators transcribe a subset. Teachers supply reference notes and teachers/students supply questions. Record dataset size and provenance. Tune thresholds and prompts on development lectures, then evaluate once on held-out lectures. Repeat model runs, record exact identifiers, use paired Wilcoxon tests and bootstrap confidence intervals. The synthetic engineering checks do not yield these academic scores.

## University deliverables and remaining scope

Stage-I covers problem definition, literature survey, feasibility, planning, requirements, architecture, data design and expected outcomes. The implementation adds a demonstrable microphone-to-notes workflow. The final presentation still needs measured classroom results, a demonstration of the approved project scope, limitations and the institute-prescribed similarity report/certificate. The Stage-I publication section records no formally published paper. Publication details and participation certificates belong in the final submission only when applicable.

Retain the academic extensions on printed p. 30: speaker enrollment, Hindi/regional languages, lecture memory, knowledge gaps, revision materials, teacher analytics, personalization, edge processing, LMS integration and voice interaction. The master backlog also includes transcript/note editing, syllabus-to-topic coverage, cross-lecture graphs, flashcards, diagrams and revision recommendations. Coverage means detected in recorded material. Missing evidence cannot establish that a topic was never taught.
