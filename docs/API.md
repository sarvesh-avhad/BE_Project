# Local API

Interactive API documentation is available at `/docs`. Use loopback. HTTP writes require `X-ClassMind: 1`. Browser origins are limited to the configured local server and local Vite on port 5173. Bindings and guards assume a trusted single-user workstation.

| Endpoint | Behavior |
|---|---|
| GET /api/health | Database connectivity and boolean AI configuration status |
| GET /api/library | Subjects and newest-first lecture summaries |
| POST /api/subjects | Create with JSON `{"name":"Database Systems"}`, 201 |
| PATCH or DELETE /api/subjects/{id} | Rename or delete an empty subject |
| POST /api/subjects/{id}/lectures | Create using a lecture title in the name field, 201 |
| GET /api/lectures/{id} | Metadata, ordered finalized transcript, notes and cited segment IDs |
| POST /api/lectures/{id}/finish | Close audio input and flush pending processing |
| GET /api/lectures/{id}/audio | WAV snapshot, single byte range supported (206 or 416) |
| DELETE /api/lectures/{id} | Remove lecture and dependent data, 204 |

## Capture protocol

Connect to `/api/lectures/{id}/capture` by WebSocket. The server sends `{"offset":0}` or the committed sample count. Send a 4-byte unsigned little-endian start sample followed by 1–16,000 signed 16-bit little-endian mono samples. After commit the server returns the next absolute sample offset. A byte-identical duplicate frame receives the current offset; conflicts, malformed data, disallowed origins and closed sessions are rejected. The browser normally sends half-second packets and waits for an acknowledgement before sending the next.

Subscribe to `/api/lectures/{id}/events` for revision, total samples, partial transcript, closed flag and ASR/notes worker status. Reconnect and refetch the detail snapshot to recover missed updates. A closed recording can still have pending transcript or notes.
