# ClassMind

ClassMind connects a teacher and students in one live classroom. The teacher records once. Enrolled students receive the same timestamped transcript and study notes, can replay cited audio, keep private notes, take quizzes, discuss the lecture and ask a transcript-grounded tutor. The host's AICredits account powers shared notes, quizzes and tutor answers.

## First classroom

1. Register a teacher account. To bring in the original single-user notebook, open **Profile → Import my original local lectures** and paste the contents of the host's private `.local/legacy-code.txt`. Only the intended teacher should do this. It assigns all unclaimed subjects in one transaction. A pre-upgrade open lecture can continue privately or use **Enable joining**.
2. Create a subject, select **Start new session**, set a title and choose whether to go live now or start manually later. Copy the 12-character code from the live workspace.
3. In a separate browser profile, register a student and enter that code on the dashboard. Each account needs its own cookie store. Joining enrolls a student once. A second tab for the same student shares attendance.
4. Start recording after obtaining consent. Switch classroom tabs to review shared notes, create a quiz or follow discussion while capture continues. **Stop & save** flushes audio. **End session** closes joining and discussion posting. **Archive** closes new attempts and grades saved work. Participants retain access to their own history.
5. Teachers can edit the generated questions before publication and set a time limit in seconds. Zero means untimed. A student starts once. Each answer is saved to the server. Teachers can release explanations immediately after submission or later. Students use **My notes** for personal bookmarks and **Ask AI** to check a lecture answer against its audio.

## This workstation

The configured application runs at [Open ClassMind](http://127.0.0.1:8174). Register or sign in first. Allow microphone access when recording. The local configuration uses PostgreSQL on port 55438 and a downloaded English Faster-Whisper model. Port 8174 avoids another service already using 8000.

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

The browser suite uses Chrome, a synthetic speech file, local ASR, a disposable PostgreSQL schema and real billable AICredits calls. Build the frontend first, then run from the project root.

```powershell
powershell.exe -File scripts/test-speech.ps1
.venv/Scripts/python.exe scripts/browser-tests.py
```

The runner starts its own loopback server on 18174 and removes its isolated schema at teardown. On other platforms supply a synthetic spoken-English WAV at `.local/test-speech.wav`.  Academic targets and remaining evaluation requirements are in [requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md).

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

## Hosting and privacy

The supplied launcher binds to 127.0.0.1. Multiple isolated browser profiles can use it on this computer. For other devices, provide a trusted HTTPS reverse proxy on the host with HTTP and WebSocket forwarding, preserve Host and Origin, and set `CLASSMIND_ORIGIN` to the exact HTTPS origin. Restart the app and use that origin. Public mode requires Secure cookies. Keep the app and database ports private. Use one Uvicorn worker so capture ownership and room presence stay consistent. No external site has been published.

A random JWT secret persists in `.local/jwt.secret`, unless `CLASSMIND_JWT_SECRET` is configured. Protect that file, the recovery code, database and .env. Sign-out revokes the account’s existing tokens across devices. Registration is open to both roles. A new teacher has access only to their own subjects. Restrict deployment to a trusted class or institutional access gateway. Quizzes and discussion are shared with classroom members. Personal notes and tutor histories are private to each student. Deleting a lecture also removes dependent student work, so prefer archiving to preserve history.
