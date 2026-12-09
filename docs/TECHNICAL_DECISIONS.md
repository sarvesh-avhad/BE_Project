# ClassMind technical decisions

The Stage-I report defines the academic scope (printed pp. 5–7, 14–16, 19–27). The paper specifies proposed methods (§§III–V) and an unevaluated protocol (§VI). The master prompt controls implementation order.

| Decision | Academic proposal and rationale for the MVP choice | Consequence |
|---|---|---|
| React, Vite, TypeScript, Tailwind | The proposed Next.js dashboard needs neither server rendering nor server actions for a local microphone workflow. | One browser client and one FastAPI origin via a dev proxy or a built client. |
| Local English ASR | Preserve Faster-Whisper and bundled Silero VAD. Short PCM windows use sample offsets. The NVIDIA RTX 2050 has 4 GiB VRAM. CPU int8 avoids CUDA driver and library coupling. | Small model accuracy and window boundaries require classroom evaluation. |
| AICredits.in and the official OpenAI SDK | The references suggest Gemini or GPT plus a framework. The owner selects the exact provider URL and model. Structured validation and evidence IDs need no orchestration framework. | Provider configuration gates live verification. No alternate provider or invented model. |
| PostgreSQL as a single durable store | Relational audio frames and per-lecture cursors support replay, receipt acknowledgement, deletion and transactional progress. | Database growth is about 115 MB per recorded hour before overhead. Consider object storage at higher volume. |
| One application process with independent workers | Redis and Celery are proposed for multi-classroom scale. Two independent workers can replay committed work from PostgreSQL in the single-recorder MVP. | Run one backend worker. Multi-instance coordination is later work. |
| Consent and replay | The paper processes raw audio in memory unless retention is enabled. The MVP requires seeking to original audio. Recording is an explicit action with notice of local storage and external transcript processing. | Keep audio until lecture deletion. Restrict MVP to loopback. Shared deployment needs authenticated enrollment and teacher control first. |
| Incremental audio-only notes first | Stage-I includes slides/OCR, RAG and quizzes in its first prototype. Embedding boundaries and slide fusion in the paper require data outside this MVP. | Use bounded transcript batches with recent context and a configurable interval. Evaluate semantic boundary, grounding flags and cross-lecture retrieval later. |
| Deferred stacks | Defer pyannote, OpenCV, OCR, vision models, Sentence Transformers, LangChain, vector databases and AWS until the respective academic requirements enter implementation. | The traceability matrix preserves requirements and evaluation gates. Any future vision provider must respect the Gemini prohibition. |
