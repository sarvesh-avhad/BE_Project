# Local API

Interactive API documentation is available at `/docs`. Use loopback. HTTP writes require `X-ClassMind: 1`. Local mode accepts the configured loopback origin and local Vite on port 5173. A configured CLASSMIND_ORIGIN restricts browser requests to one HTTPS origin. Authenticated calls use the HttpOnly JWT cookie. Browser clients send it automatically. All classroom endpoints verify teacher ownership or student membership.

| Endpoint | Behavior |
|---|---|
| GET /api/health | Database connectivity and boolean AI configuration status |
| GET /api/library | Current teacher’s subjects or joined student sessions, newest lectures first |
| POST /api/subjects | Create with JSON `{"name":"Database Systems"}`, 201 |
| PATCH or DELETE /api/subjects/{id} | Rename or delete an empty subject |
| POST /api/subjects/{id}/lectures | Owner only. Supply name and optional scheduled boolean. A live lecture returns a join code, 201 |
| GET /api/lectures/{id} | Metadata, ordered finalized transcript, notes and cited segment IDs |
| POST /api/lectures/{id}/finish | Close audio input and flush pending processing |
| GET /api/lectures/{id}/audio | WAV snapshot, single byte range supported (206 or 416) |
| DELETE /api/lectures/{id} | Remove lecture and dependent data, 204 |

## Account and classroom API

The paths below share the `/api` prefix. A classroom suffix starts at `/api/lectures/{lid}`. See the local OpenAPI schema at `/docs` for request fields, bounds and response codes.

| Route | Permission and behavior |
|---|---|
| POST /auth/register, POST /auth/login | Name, email, password and role for registration. Login uses email and password. Sets a 12-hour session. |
| GET /auth/me, POST /auth/logout | Current profile; sign out and invalidate tokens on all devices. |
| POST /auth/claim | Teacher with local recovery code. Atomically claim every unassigned legacy subject. |
| POST /join | Student with live code. Repeat joins reuse the participant record. |
| POST classroom /start, /finish, /end, /archive | Owner only. Start scheduled or allow legacy joining, close input, end the room, archive. |
| PATCH classroom /notes/{nid}, GET /notes/{nid}/history | Teacher edits with content and reads AI original plus revisions. |
| GET, POST classroom /personal; PATCH, DELETE /personal/{pid} | Member student only, scoped by account. Supply content and optional segment_id or note_id. |
| GET classroom /quizzes; POST /quizzes/generate | Teacher sees drafts. Students see published items. Generation is teacher-only. |
| POST classroom /quizzes/{qid}/publish or /reveal | Teacher submits reviewed questions, title, duration (seconds) and reveal flag. Release is one way. |
| POST classroom /quizzes/{qid}/attempt | Member student starts or loads one attempt. Timed questions appear after starting. |
| POST classroom /quizzes/{qid}/attempt/save or /submit | Supply current version and ordered zero-based indices or null. Conflicting versions return 409. Scores come from stored keys. |
| GET /analytics, GET classroom /analytics | Personal scope for student overview. Session reports and roster require teacher ownership. |
| GET, POST classroom /discussion | Room history and live posting. Supply body, kind, client nonce and optional reply_id. The same nonce is idempotent per author and room. |
| POST classroom /discussion/{mid}/{action} | Teacher actions are pin, unpin, remove and resolve. |
| GET, POST classroom /tutor | Current student’s history or a question. Only enrolled students can access it. |

## Capture protocol

The authenticated teacher alone can connect to `/api/lectures/{id}/capture` by WebSocket. The server sends `{"offset":0}` or the committed sample count. Send a 4-byte unsigned little-endian start sample followed by 1–16,000 signed 16-bit little-endian mono samples. After commit the server returns the next absolute sample offset. A byte-identical duplicate frame receives the current offset; conflicts, malformed data, disallowed origins and closed sessions are rejected. The browser normally sends half-second packets and waits for an acknowledgement before sending the next.

Subscribe to `/api/lectures/{id}/events` for revision, total samples, partial transcript, closed flag and ASR/notes worker status. Reconnect and refetch the detail snapshot to recover missed updates. A closed recording can still have pending transcript or notes.


The events socket is read-only. A single room task sends changed progress with `event_id`, `connected`, `status`, `revision` and `events`. The event list contains change categories, so multiple posts in one tick can cause a single refresh. Membership and presence events include student_joined, student_connected and student_left. Transcript and note changes send transcript_updated and notes_updated. Other events include session_started, session_ended, session_archived, quiz_published, quiz_submitted (teacher only), answers_released, announcement_posted, discussion_message and discussion_updated. The authoritative snapshot is fetched again on reconnect. Discussion text, answers, private notes and tutor exchanges are fetched through authorized HTTP routes.
