import React, { useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { api, clock, type Lecture, type Subject } from './api'
import {
  BookOpen,
  LayoutDashboard,
  School,
  ChartColumn,
  ClipboardList,
  UserRound,
  Plus,
} from 'lucide-react'
import { Overview } from './Analytics'
import { Workspace } from './Workspace'
import { Auth, type User } from './Auth'
import './style.css'

type Library = { subjects: Subject[]; lectures: Lecture[] }
type Dialog = 'subject' | 'lecture' | 'rename' | null
function Entry() {
  const [user, setUser] = useState<User | null>(),
    [failure, setFailure] = useState('')
  useEffect(() => {
    api<User>('/auth/me')
      .then(setUser)
      .catch((e) => {
        if (e.message === 'Sign in to continue') setUser(null)
        else setFailure(e.message)
      })
    function expired() {
      setUser(null)
    }
    window.addEventListener('expired', expired)
    return () => window.removeEventListener('expired', expired)
  }, [])
  if (failure)
    return (
      <main role="alert">
        {failure} <button onClick={() => location.reload()}>Retry</button>
      </main>
    )
  if (user === undefined) return <main>Opening ClassMind…</main>
  if (!user) return <Auth signedIn={setUser} />
  return (
    <App
      user={user}
      logout={async () => {
        await api('/auth/logout', 'POST')
        history.replaceState(null, '', '/')
        setUser(null)
      }}
    />
  )
}
function App({ user, logout }: { user: User; logout: () => Promise<void> }) {
  const teacher = user.role === 'teacher'
  const [view, setView] = useState('Dashboard'),
    [code, setCode] = useState(''),
    [scheduled, setScheduled] = useState(false),
    [notice, setNotice] = useState('')
  const [library, setLibrary] = useState<Library>({ subjects: [], lectures: [] }),
    [subject, setSubject] = useState<number | null>(null)
  const [lecture, setLecture] = useState<number | null>(
    () => Number(location.hash.match(/^#lecture\/(\d+)$/)?.[1]) || null,
  )
  const [dialog, setDialog] = useState<Dialog>(null),
    [value, setValue] = useState(''),
    [dest, setDest] = useState(0)
  const [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [locked, setLocked] = useState(false),
    [loaded, setLoaded] = useState(false)
  const reload = useCallback(async () => {
    setLibrary(await api<Library>('/library'))
    setLoaded(true)
  }, [])
  useEffect(() => {
    void reload().catch((e) => setError(e.message))
  }, [reload])
  const activeSubject = library.subjects.find((s) => s.id === subject)
  const modal = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (dialog && !modal.current?.open) modal.current?.showModal()
  }, [dialog])
  function showLecture(id: number) {
    history.replaceState(null, '', '#lecture/' + id)
    setLecture(id)
  }
  function navigate(s: number | null) {
    if (locked) return
    history.replaceState(null, '', location.pathname)
    setView(s ? (teacher ? 'My Subjects' : 'Subjects') : 'Dashboard')
    setLecture(null)
    setSubject(s)
    setError('')
    void reload().catch((e) => setError(e.message))
  }
  function open(d: Dialog) {
    setScheduled(false)
    setError('')
    setDialog(d)
    setDest(subject || library.subjects[0]?.id || 0)
    setValue(d === 'rename' ? activeSubject?.name || '' : '')
  }
  async function save(e: React.FormEvent) {
    e.preventDefault()
    if (!value.trim()) return
    setBusy(true)
    setError('')
    try {
      if (dialog === 'lecture') {
        const l = await api<Lecture>('/subjects/' + dest + '/lectures', 'POST', {
          name: value,
          scheduled,
        })
        setSubject(dest)
        showLecture(l.id)
      } else if (dialog === 'subject') {
        const s = await api<Subject>('/subjects', 'POST', { name: value })
        setSubject(s.id)
      } else await api('/subjects/' + subject, 'PATCH', { name: value })
      await reload()
      setDialog(null)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  async function join(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const result = await api<{ id: number }>('/join', 'POST', { code })
      setCode('')
      await reload()
      showLecture(result.id)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const menu = [
    ['Dashboard', LayoutDashboard],
    [teacher ? 'My Subjects' : 'Subjects', BookOpen],
    [teacher ? 'My Sessions' : 'History', School],
    ['Quizzes', ClipboardList],
    [teacher ? 'Analytics' : 'Performance', ChartColumn],
    ['Profile', UserRound],
  ] as const
  const lectures = library.lectures.filter((l) => subject === null || subject === l.subject_id)
  return (
    <>
      <div className="mast">
        <button className="brand" disabled={locked} onClick={() => navigate(null)}>
          <b aria-hidden="true">≋</b>ClassMind
        </button>
        <span className="account">
          <span>
            {user.name} · {user.role}
          </span>{' '}
          <button disabled={locked} onClick={logout}>
            Sign out
          </button>
        </span>
      </div>
      <div className="shell">
        <aside>
          {menu.map(([label, Icon]) => (
            <button
              key={label}
              className={'nav ' + (view === label && !lecture ? 'active' : '')}
              disabled={locked}
              onClick={() => {
                navigate(null)
                setView(label)
              }}
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
          <div className="sidehead">
            <h2>Subjects</h2>
            {teacher && (
              <button disabled={locked} aria-label="Add subject" onClick={() => open('subject')}>
                <Plus size={18} />
              </button>
            )}
          </div>
          {library.subjects.map((s) => (
            <button
              key={s.id}
              disabled={locked}
              className={'nav ' + (s.id === subject ? 'active' : '')}
              onClick={() => navigate(s.id)}
            >
              {s.name}
            </button>
          ))}
        </aside>
        {lecture ? (
          <Workspace
            initialTab={view === 'Quizzes' ? 'Quizzes' : 'Lecture'}
            user={user}
            key={lecture}
            id={lecture}
            locked={setLocked}
            back={() => navigate(library.lectures.find((l) => l.id === lecture)?.subject_id ?? subject)}
          />
        ) : (
          <main>
            <header className="pagehead">
              <div>
                <p className="eyebrow">{teacher ? 'Teacher' : 'Student'} workspace</p>
                <h1>{activeSubject?.name || view}</h1>
              </div>
              {teacher && view !== 'Profile' && (
                <button
                  className="primary"
                  onClick={() => open(library.subjects.length ? 'lecture' : 'subject')}
                >
                  ＋ {library.subjects.length ? 'Start new session' : 'Create subject'}
                </button>
              )}
            </header>
            {view === 'Profile' ? (
              <section className="panel">
                <h2>{user.name}</h2>
                <p>
                  {user.email} · {user.role}
                </p>
                {teacher && (
                  <details>
                    <summary>Import my original local lectures</summary>
                    <form
                      onSubmit={async (e) => {
                        e.preventDefault()
                        try {
                          const result = await api<{ imported: number }>('/auth/claim', 'POST', { code })
                          setNotice('Imported ' + result.imported + ' subjects')
                          setCode('')
                          await reload()
                        } catch (err) {
                          setNotice((err as Error).message)
                        }
                      }}
                    >
                      <label>
                        Local recovery code
                        <input type="password" value={code} onChange={(e) => setCode(e.target.value)} />
                      </label>
                      <p>
                        Use the code in .local/legacy-code.txt on the original computer. Import assigns
                        all unclaimed subjects to this teacher.
                      </p>
                      <button>Import lectures</button>
                    </form>
                    <p role="status">{notice}</p>
                  </details>
                )}
              </section>
            ) : (
              <>
                {!teacher && view === 'Dashboard' && (
                  <form className="panel join" onSubmit={join}>
                    <label>
                      Session code
                      <input
                        value={code}
                        required
                        placeholder="Enter your teacher’s code"
                        onChange={(e) => setCode(e.target.value)}
                      />
                    </label>
                    <button className="primary" disabled={busy}>
                      Join session
                    </button>
                  </form>
                )}
                {(view === 'My Subjects' || view === 'Subjects') && !subject && (
                  <div className="cards">
                    {library.subjects.map((s) => (
                      <button key={s.id} onClick={() => navigate(s.id)}>
                        {s.name}
                        <small>
                          {library.lectures.filter((l) => l.subject_id === s.id).length} sessions
                        </small>
                      </button>
                    ))}
                  </div>
                )}
                {!subject && ['Dashboard', 'Analytics', 'Performance', 'Quizzes'].includes(view) && (
                  <Overview
                    key={view}
                    teacher={teacher}
                    view={view}
                    lectures={lectures}
                    open={showLecture}
                  />
                )}
                {!['Analytics', 'Performance', 'Quizzes'].includes(view) && (
                  <>
                    <div className="sectionhead">
                      <h2>
                        {subject
                          ? 'Subject lectures'
                          : view === 'Dashboard'
                            ? 'Recent sessions'
                            : 'All lectures'}{' '}
                        <span>{lectures.length}</span>
                      </h2>
                      {teacher && subject && (
                        <div>
                          <button className="link" onClick={() => open('rename')}>
                            Rename subject
                          </button>
                          {!lectures.length && (
                            <button
                              className="link danger"
                              onClick={async () => {
                                if (confirm('Delete this empty subject?'))
                                  try {
                                    await api('/subjects/' + subject, 'DELETE')
                                    navigate(null)
                                  } catch (e) {
                                    setError((e as Error).message)
                                  }
                              }}
                            >
                              Delete subject
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                    {!loaded && !error && <p>Opening notebook…</p>}
                    {loaded && !lectures.length && (
                      <div className="blank">
                        <div className="paper" aria-hidden="true">
                          ≋
                        </div>
                        <h2>{teacher ? 'Ready for your first session' : 'No sessions yet'}</h2>
                        <p>
                          {!teacher
                            ? 'Join a session using the code from your teacher.'
                            : library.subjects.length
                              ? 'Start a session to record and share your lecture.'
                              : 'Create a subject to organize your sessions.'}
                        </p>
                      </div>
                    )}
                    {lectures.slice(0, view === 'Dashboard' ? 6 : undefined).map((l) => (
                      <button className="row" key={l.id} onClick={() => showLecture(l.id)}>
                        <div>
                          <small>{library.subjects.find((s) => s.id === l.subject_id)?.name}</small>
                          <strong>{l.title}</strong>
                        </div>
                        <span>
                          {new Date(l.created_at).toLocaleDateString()} · {clock(l.samples / 16000)}
                          <br />
                          {l.status} →
                        </span>
                      </button>
                    ))}
                  </>
                )}
              </>
            )}
            {error && !dialog && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
          </main>
        )}
      </div>
      {dialog && (
        <dialog
          ref={modal}
          aria-label={dialog === 'lecture' ? 'New lecture' : 'Subject settings'}
          onCancel={(e) => {
            e.preventDefault()
            if (!busy) setDialog(null)
          }}
        >
          <form onSubmit={save}>
            <h2>
              {dialog === 'subject'
                ? 'Create subject'
                : dialog === 'lecture'
                  ? 'New session'
                  : 'Rename subject'}
            </h2>
            {dialog === 'lecture' && (
              <label>
                Start
                <select
                  value={scheduled ? 'later' : 'now'}
                  onChange={(e) => setScheduled(e.target.value === 'later')}
                >
                  <option value="now">Go live now</option>
                  <option value="later">Schedule for later</option>
                </select>
              </label>
            )}
            {dialog === 'lecture' && (
              <label>
                Subject
                <select value={dest} onChange={(e) => setDest(+e.target.value)}>
                  {library.subjects.map((s) => (
                    <option value={s.id} key={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label>
              {dialog === 'lecture' ? 'Lecture title' : 'Subject name'}
              <input
                autoFocus
                maxLength={120}
                required
                value={value}
                onChange={(e) => setValue(e.target.value)}
              />
            </label>
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
            <div className="buttons">
              <button type="button" onClick={() => setDialog(null)}>
                Cancel
              </button>
              <button className="primary" disabled={busy || !value.trim()}>
                Save
              </button>
            </div>
          </form>
        </dialog>
      )}
    </>
  )
}
createRoot(document.getElementById('root')!).render(<Entry />)
