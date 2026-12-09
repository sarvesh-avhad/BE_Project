# ClassMind technical decisions

The Stage-I report defines the academic scope (printed pp. 5–7, 14–16, 19–27). The paper specifies proposed methods (§§III–V) and an unevaluated protocol (§VI). The original master prompt set the MVP order. The collaborative classroom request advances identity, shared learning, quizzes, analytics and the single-lecture tutor. The table records the original MVP decisions.

| Decision | Academic proposal and rationale for the MVP choice | Consequence |
|---|---|---|
| React, Vite, TypeScript, Tailwind | The proposed Next.js dashboard needs neither server rendering nor server actions for a local microphone workflow. | One browser client and one FastAPI origin via a dev proxy or a built client. |
| Local English ASR | Preserve Faster-Whisper and bundled Silero VAD. Short PCM windows use sample offsets. The NVIDIA RTX 2050 has 4 GiB VRAM. CPU int8 avoids CUDA driver and library coupling. | Small model accuracy and window boundaries require classroom evaluation. |
| AICredits.in and the official OpenAI SDK | The references suggest Gemini or GPT plus a framework. The owner supplies the provider URL and key. The selected OpenAI model is verified against the account catalogue. Structured validation and evidence IDs need no orchestration framework. | Provider configuration gates live verification. No alternate provider or invented model. |
| PostgreSQL as a single durable store | Relational audio frames and per-lecture cursors support replay, receipt acknowledgement, deletion and transactional progress. | Database growth is about 115 MB per recorded hour before overhead. Consider object storage at higher volume. |
| One application process with independent workers | Redis and Celery are proposed for multi-classroom scale. Two independent workers can replay committed work from PostgreSQL in the single-recorder MVP. | Run one backend worker. Multi-instance coordination is later work. |
| Consent and replay | The paper processes raw audio in memory unless retention is enabled. The MVP requires seeking to original audio. Recording is an explicit action with notice of local storage and external transcript processing. | Keep audio until lecture deletion. Restrict MVP to loopback. Shared deployment needs authenticated enrollment and teacher control first. |
| Incremental audio-only notes first | Stage-I includes slides/OCR, RAG and quizzes in its first prototype. Embedding boundaries and slide fusion in the paper require data outside this MVP. | Use bounded transcript batches with recent context and a configurable interval. Evaluate semantic boundary, grounding flags and cross-lecture retrieval later. |
| Deferred stacks | Defer pyannote, OpenCV, OCR, vision models, Sentence Transformers, LangChain, vector databases and AWS until the respective academic requirements enter implementation. | The traceability matrix preserves requirements and evaluation gates. Any future vision provider must respect the Gemini prohibition. |


## Collaborative classroom decisions · 9 December 2026

| Decision | Rationale and limits |
|---|---|
| Keep the existing lecture and worker cursors | Adding session state, membership and one room task preserves the original audio, transcript and note identities. Student count does not multiply model requests. Use a single Uvicorn process. Multiple instances would require shared presence, worker leases and event routing. |
| Teacher-owned subjects and student membership | Registration establishes a new identity. Teachers have no default access to legacy subjects. A local recovery code controls an explicit import. It is appropriate only for the original single-owner installation. |
| Signed cookie and Argon2id | JWTs expire after 12 hours. Each HTTP action and socket handshake resolves current roles from the database. Logout increments the account version. Existing event connections recheck it at least every three seconds while the server is responsive. The browser cannot read the cookie through JavaScript. |
| Stop input separately from ending the class | A teacher can finish dictation and continue discussion or assessment. After ending, enrolled students retain access and may finish quizzes. Archiving grades open attempts. |
| Store short, immutable quizzes as validated JSONB | Explicit relational lecture, quiz and attempt keys enforce ownership. Up to 12 questions and their options are reviewed and published together. Versioned answer arrays use that fixed order. Draft changes are local until publication. |
| Recharts over persisted aggregates | Enrollment occurs on first code join. Participation is the percentage of enrolled students with a submission. Completion divides submitted attempts by published quizzes times enrolled students. Averages weight submitted attempts equally. With no denominator the UI shows an em dash. |
| WebSocket presence for attendance | Multiple tabs for the same student count once. Attendance accrues only while live. Periodic five-second checkpoints reduce loss on failure. Connection time cannot verify attention. |
| PostgreSQL full-text tutor | Limit retrieval to the authorized lecture, rank up to eight matches and supplement adjacent speech. Relative questions can use recent segments. PostgreSQL is sufficient for this scope. Evaluate synonyms, citations and retrieval recall before adding vector infrastructure. |
| One trusted HTTPS origin for optional multi-device use | Default launch stays on loopback. External deployment needs HTTPS termination with WebSocket forwarding and restricted registration access. No public deployment or paid infrastructure was introduced. |
