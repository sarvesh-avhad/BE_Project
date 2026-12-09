import { useEffect, useState } from 'react'
import { lazy, Suspense } from 'react'
const Graphs = lazy(() => import('./Graphs'))
import { useResource } from './panels'
import { clock, type Lecture } from './api'
type Person = {
  name: string
  email: string
  id: number
  seconds: number
  joined: string
  average: number | null
  history: { title: string; percent: number; at: string }[]
}
export type Room = {
  id: number
  title: string
  students: Person[]
  enrolled: number
  joined: number
  submitted: number
  participation: number | null
  completion: number | null
  highest: number | null
  lowest: number | null
  average: number | null
  quizzes: {
    id: number
    title: string
    average: number | null
    highest: number | null
    lowest: number | null
    submitted: number
    questions: { text: string; correct: number; incorrect: number }[]
  }[]
}
type Stats = {
  students: number
  quizzes: number
  average: number | null
  rooms: Room[]
  submissions: number
}
function pct(value: number | null) {
  return value === null ? '—' : value + '%'
}
function Cards({ items }: { items: Record<string, string | number> }) {
  return (
    <div className="cards">
      {Object.entries(items).map(([key, val]) => (
        <div key={key}>
          <small>{key}</small>
          <strong>{val}</strong>
        </div>
      ))}
    </div>
  )
}
export function Report({ room, teacher }: { room: Room; teacher: boolean }) {
  const scores = room.students.filter((p) => p.average !== null).sort((a, b) => b.average! - a.average!)
  const history = room.students
    .flatMap((p) => p.history)
    .sort((a, b) => a.at.localeCompare(b.at))
    .map((h, i) => ({ ...h, number: i + 1 }))
  const completed = room.quizzes.reduce((n, q) => n + q.submitted, 0)
  const possible = room.enrolled * room.quizzes.length
  return (
    <>
      {teacher && (
        <Cards
          items={{
            Enrolled: room.enrolled,
            Joined: room.joined,
            'Submitted a quiz': room.submitted,
            Participation: pct(room.participation),
          }}
        />
      )}
      <Cards
        items={{
          Quizzes: room.quizzes.length,
          Average: pct(room.average),
          Highest: pct(room.highest),
          Lowest: pct(room.lowest),
          Completion: pct(room.completion),
        }}
      />
      {history.length > 0 ? (
        <Suspense fallback={<p>Loading charts…</p>}>
          <Graphs room={room} history={history} completed={completed} possible={possible} />
        </Suspense>
      ) : (
        <p className="empty">No submissions yet.</p>
      )}
      {teacher && (
        <>
          <h3>Attendance and performance</h3>
          <p className="hint">Joining enrolls a student. Attendance counts time connected while live.</p>
        </>
      )}
      <div className="tablewrap">
        <table>
          <thead>
            <tr>
              <th>{teacher ? 'Student' : 'My history'}</th>
              <th>Joined</th>
              <th>Connected</th>
              <th>Submissions</th>
              <th>Average</th>
            </tr>
          </thead>
          <tbody>
            {room.students.map((p) => (
              <tr key={p.id}>
                <td>
                  {p.name}
                  <br />
                  <small>{p.email}</small>
                </td>
                <td>{new Date(p.joined).toLocaleString()}</td>
                <td>{clock(p.seconds)}</td>
                <td>
                  <details>
                    <summary>{p.history.length} attempts</summary>
                    {p.history.map((h, i) => (
                      <p key={i}>
                        {h.title} · {h.percent}% · {new Date(h.at).toLocaleString()}
                      </p>
                    ))}
                  </details>
                </td>
                <td>{pct(p.average)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {teacher && scores.length > 0 && (
        <div className="entry">
          <h3>Leaderboard</h3>
          <ol>
            {scores.map((p, i) => (
              <li key={p.id}>
                {i + 1}. {p.name} · {pct(p.average)}
              </li>
            ))}
          </ol>
        </div>
      )}
      {teacher &&
        room.quizzes.map((q) => (
          <details className="entry" key={q.id}>
            <summary>
              {q.title} · {q.submitted} submissions · {pct(q.average)} average
            </summary>
            <p>
              Highest {pct(q.highest)} · Lowest {pct(q.lowest)}
            </p>
            {q.questions.map((x, i) => (
              <p key={i}>
                {x.text} · {x.correct} correct · {x.incorrect} incorrect
              </p>
            ))}
          </details>
        ))}
    </>
  )
}

export function LiveReport({ lid, version }: { lid: number; version: number }) {
  const { data, status, refresh } = useResource<Room>('/lectures/' + lid + '/analytics', version)
  useEffect(() => {
    const t = setInterval(refresh, 10000)
    return () => clearInterval(t)
  }, [lid])
  return (
    <section className="panel">
      {status}
      {data && <Report teacher room={data} />}
    </section>
  )
}

export function Overview({
  teacher,
  view,
  lectures,
  open,
}: {
  teacher: boolean
  view: string
  lectures: Lecture[]
  open: (id: number) => void
}) {
  const { data, status } = useResource<Stats>('/analytics')
  const [selected, set] = useState(0)
  const active = lectures.filter((l) => l.status === 'live')
  const room = data?.rooms.find((r) => r.id === selected) ?? data?.rooms[0]
  if (!data) return status
  if (view === 'Quizzes')
    return (
      <section>
        {!data.quizzes && <p className="empty">No published quizzes yet.</p>}
        {data.rooms.flatMap((r) =>
          r.quizzes.map((q) => (
            <button key={q.id} className="row" onClick={() => open(r.id)}>
              <div>
                <small>{r.title}</small>
                <strong>{q.title}</strong>
              </div>
              <span>
                {teacher ? q.submitted + ' submissions' : q.submitted ? 'Submitted' : 'Open quiz'} →
              </span>
            </button>
          )),
        )}
      </section>
    )
  if (view !== 'Dashboard')
    return room ? (
      <section className="panel">
        <label>
          Session
          <select onChange={(e) => set(+e.target.value)} value={room.id}>
            {data.rooms.map((r) => (
              <option key={r.id} value={r.id}>
                {r.title}
              </option>
            ))}
          </select>
        </label>
        <Report room={room} teacher={teacher} />
      </section>
    ) : (
      <p className="empty">Analytics will appear once you have a session.</p>
    )
  return (
    <>
      <Cards
        items={
          teacher
            ? {
                'Total sessions': lectures.length,
                Students: data.students,
                'Published quizzes': data.quizzes,
                'Average score': pct(data.average),
              }
            : {
                Sessions: lectures.length,
                Quizzes: data.quizzes,
                Attempts: data.submissions,
                'My average': pct(data.average),
              }
        }
      />
      {active.length > 0 && (
        <section className="activeRooms">
          <h2>Live sessions</h2>
          {active.map((l) => (
            <button key={l.id} onClick={() => open(l.id)}>
              {l.title} ·{' '}
              {teacher ? (data.rooms.find((r) => r.id === l.id)?.joined ?? 0) + ' joined' : 'Open class'}{' '}
              →
            </button>
          ))}
        </section>
      )}
    </>
  )
}
