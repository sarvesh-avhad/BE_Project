# ClassMind

ClassMind is a local lecture notebook. Create a subject and a lecture, start recording, and follow the transcript alongside study notes. Select a note to highlight its cited speech and replay the original audio. Completed lectures reopen from PostgreSQL. The live notes service uses the owner's AICredits account.

## This workstation

The configured application runs at [Open ClassMind](http://127.0.0.1:8174). Create a subject to start. Allow microphone access when recording. The local configuration uses PostgreSQL on port 55438 and a downloaded English Faster-Whisper model. Port 8174 avoids another service already using 8000.

To start it again from the project root on Windows:

```powershell
./scripts/local-db.ps1
.venv/Scripts/python.exe scripts/serve.py
```

A running copy already owns its port. After changing backend settings, restart the ClassMind process. The app reads credentials from the ignored project-root `.env`.

## Installation on a fresh machine

Use Python 3.11, Node 22.12+ or 24, npm, PostgreSQL 18 binaries or Docker Compose, and a Chromium browser with microphone access. Internet access is needed for dependency/model downloads and AICredits. The tested configuration used Python 3.11.16, Node 24.11.1, PostgreSQL 18.3, Chrome and CPU int8 ASR.

1. Create a virtual environment and install dependencies.

   ```powershell
   py -3.11 -m venv .venv
   .venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
   npm.cmd --prefix frontend ci
   ```

2. On a fresh checkout, copy `.env.example` to `.env`. Keep an existing configured file. Set `AICREDITS_API_KEY`, `AICREDITS_BASE_URL` and `AICREDITS_MODEL` to the exact account values. The tested base URL was `https://aicredits.in/v1` and the selected listed model was `openai/gpt-4.1-mini`. AICredits may bill requests. The browser never receives the key.

3. Choose a database. On Windows with PostgreSQL tools on PATH, `./scripts/local-db.ps1` initializes a dedicated password-protected cluster under `.local/pgdata`, creates the database, and stores its connection string in ignored `.local/db.env`. Leave `DATABASE_URL` empty to use it. Alternatively set a unique URL-safe `POSTGRES_PASSWORD` and the matching `DATABASE_URL=postgresql+psycopg://classmind:<password>@127.0.0.1:5432/classmind` in `.env`, then run `docker compose up -d db`. An existing PostgreSQL database may also be selected by URL.

4. Set `WHISPER_MODEL=tiny.en` for a first-use download, or set it to the absolute directory of a downloaded Faster-Whisper model. `WHISPER_DEVICE=cpu` and `WHISPER_COMPUTE_TYPE=int8` are the tested defaults. `NOTE_INTERVAL_SECONDS` defaults to 25. `CLASSMIND_PORT` defaults to 8000.

5. Apply the migration, build the frontend and start one backend process.

   ```powershell
   .venv/Scripts/alembic.exe -c backend/alembic.ini upgrade head
   npm.cmd --prefix frontend run build
   .venv/Scripts/python.exe scripts/serve.py
   ```

   Open the loopback URL printed at startup. Use `npm.cmd --prefix frontend run dev` for frontend development on port 5173 with the backend running. The Vite proxy reads the root configuration's server port. On Unix use `.venv/bin/python`, `.venv/bin/alembic` and `npm`.

## Verification

```powershell
.venv/Scripts/python.exe -m pytest backend/tests -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

The backend suite creates a uniquely named test schema, applies the migration, and removes that schema at teardown. The database user needs schema creation permission. Provider and ASR adapters are substituted in the deterministic regression suite.

The live browser test uses Chrome, a synthetic speech file, real local ASR and real AICredits requests. Start the built application, then run the following from the project root:

```powershell
powershell.exe -File scripts/test-speech.ps1
$env:CLASSMIND_TEST_URL='http://127.0.0.1:8174'
npm.cmd --prefix frontend run e2e
```

Set the test URL to your configured port. On other platforms supply a synthetic spoken-English WAV at `.local/test-speech.wav`. The tests create and clean up their own lecture and subject. Academic targets and remaining evaluation requirements are in [requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md).

## Troubleshooting

| Symptom | Check |
|---|---|
| Cannot open the notebook | Run the dedicated database, then the server; open its printed loopback URL. An occupied port can be changed through CLASSMIND_PORT. |
| Database connection or missing-table error | Check DATABASE_URL or the native cluster and apply Alembic from the root. `/api/health` checks connectivity. |
| Browser denies recording | Open localhost or 127.0.0.1, allow the microphone in the browser and OS, and check the selected device. |
| Transcript retry or slow first decode | Check the model directory and CPU/device configuration. Initial model loading takes time. Backend logs identify the worker and failure class. |
| Transcript visible, notes delayed | Wait for enough recorded content or finish the lecture. Check credentials, model access, credit balance and provider availability. Pending work retries automatically; restart after changing .env. |
| Connection drops | Keep the tab open. Capture retries from the committed offset. A full client buffer pauses recording. Reconnect and resume or retry saving. |
| Need to remove a recording | Open a completed lecture and choose Delete lecture. Its audio, transcript, notes and source links are removed together. A previously interrupted lecture can be reopened and finished. |
| Need to stop the native database | After stopping the application, run `pg_ctl stop -D .local/pgdata -m fast`. Restart with the local database script. |

## Project records

- [Project context and measured results](PROJECT_CONTEXT.md)
- [Phases, status and acceptance gates](DEVELOPMENT_ROADMAP.md)
- [Academic requirements and evaluation matrix](docs/REQUIREMENTS_TRACEABILITY.md)
- [Technical decisions and academic differences](docs/TECHNICAL_DECISIONS.md)
- [Architecture](docs/ARCHITECTURE.md), [schema](docs/DATABASE.md) and [API protocol](docs/API.md)

This configuration is for one trusted local user. Obtain classroom consent before recording. The application retains audio locally for source replay and sends selected transcript context and prior notes to AICredits. Shared access, roles, slides, semantic retrieval, quizzes and analytics belong to later phases.
