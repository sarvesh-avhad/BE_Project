import { useEffect, useRef, useState } from 'react'
import { api, ApiError, clock, socket, type Detail, type Note, type Progress } from './api'
import { Recorder } from './recorder'

import { Tutor } from './Tutor'
import { Discussion } from './Discussion'
import { LiveReport } from './Analytics'
import { Quizzes } from './Quizzes'
import { Notebook, EditNote } from './panels'
import type { User } from './Auth'
export function Workspace({
  id,
  back,
  locked,
  user,
  initialTab = 'Lecture',
}: {
  initialTab?: string
  user: User
  id: number
  back: () => void
  locked: (v: boolean) => void
}) {
  const teacher = user.role === 'teacher'
  const [tab, setTab] = useState(initialTab),
    [personalVersion, bump] = useState(0),
    [toast, setToast] = useState('')
  useEffect(() => {
    if (toast) {
      const timer = setTimeout(() => setToast(''), 4000)
      return () => clearTimeout(timer)
    }
  }, [toast])
  const [quizVersion, setQuizVersion] = useState(0),
    [chatVersion, setChatVersion] = useState(0)
  const tabs = teacher
    ? ['Lecture', 'Quizzes', 'Discussion', 'Analytics']
    : ['Lecture', 'My notes', 'Quizzes', 'Discussion', 'Ask AI']
  async function bookmark(content: string, source: { segment_id?: number; note_id?: number }) {
    await api('/lectures/' + id + '/personal', 'POST', { content, ...source })
    bump((v) => v + 1)
    setToast('Saved to My notes')
  }
  const [lec, setLec] = useState<Detail>(),
    [state, setState] = useState('Ready'),
    [error, setError] = useState('')
  const [progress, setProgress] = useState<Progress>(),
    [connected, setConnected] = useState(false)
  const [captured, setCaptured] = useState(0),
    [selected, setSelected] = useState<number[]>([]),
    [search, setSearch] = useState('')
  const [busy, setBusy] = useState(false),
    [taking, setTaking] = useState(false)
  const recorder = useRef<Recorder | null>(null),
    player = useRef<HTMLAudioElement>(null)
  const [audioUrl, setAudioUrl] = useState('/api/lectures/' + id + '/audio')
  useEffect(() => {
    let alive = true,
      rev = -1,
      attempt = 0,
      lastEvent = 0
    let ws: WebSocket | undefined, timer: ReturnType<typeof setTimeout>
    const fetchLecture = async () => {
      const ticket = ++attempt
      const data = await api<Detail>('/lectures/' + id)
      if (alive && ticket === attempt) setLec(data)
    }
    const connect = () => {
      rev = -1
      ws = socket(id, 'events')
      ws.onmessage = async ({ data }) => {
        const p: Progress = JSON.parse(data)
        setConnected(true)
        setProgress(p)
        if (
          rev === -1 ||
          p.events.some((k) => ['answers_released', 'quiz_published', 'session_archived'].includes(k)) ||
          (p.event_id !== lastEvent && !p.events.length)
        )
          setQuizVersion((v) => v + 1)
        if (
          rev === -1 ||
          p.events.some((k) => k.startsWith('discussion') || k === 'announcement_posted')
        )
          setChatVersion((v) => v + 1)
        lastEvent = p.event_id
        if (p.events.includes('announcement_posted')) setToast('New announcement in Discussion')
        if (!teacher && p.events.includes('quiz_published'))
          setToast('A new quiz is available in Quizzes')
        if (p.revision !== rev) {
          const old = rev
          rev = p.revision
          try {
            await fetchLecture()
          } catch {
            rev = old
            if (alive) ws?.close()
          }
        }
      }
      ws.onclose = async () => {
        if (!alive) return
        setConnected(false)
        // A rejected handshake can look like an ordinary network drop in Chrome.
        try {
          await fetchLecture()
        } catch (err) {
          if (!alive) return
          if (err instanceof ApiError && [401, 403, 404].includes(err.status)) {
            recorder.current?.dispose()
            setTaking(false)
            setLec(undefined)
            setError(err.message)
            return
          }
        }
        if (alive) timer = setTimeout(connect, 1200)
      }
    }
    void fetchLecture().catch((e) => setError(e.message))
    connect()
    return () => {
      alive = false
      ws?.close()
      clearTimeout(timer)
      recorder.current?.dispose()
    }
  }, [id])
  useEffect(() => {
    locked(taking)
    function guard(e: BeforeUnloadEvent) {
      e.preventDefault()
      e.returnValue = ''
    }
    if (taking) window.addEventListener('beforeunload', guard)
    return () => {
      window.removeEventListener('beforeunload', guard)
      locked(false)
    }
  }, [taking, locked])
  async function action(fn: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await fn()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  async function change(op: string) {
    await api('/lectures/' + id + '/' + op, 'POST')
    setLec(await api<Detail>('/lectures/' + id))
  }
  async function start() {
    if (!lec) return
    const rec = new Recorder(id, lec.samples, setState, setCaptured)
    recorder.current = rec
    setTaking(true)
    try {
      await rec.start()
    } catch (e) {
      setTaking(false)
      setState('Ready')
      recorder.current = null
      throw e
    }
  }
  async function stop() {
    if (recorder.current) await recorder.current.finish()
    else await api('/lectures/' + id + '/finish', 'POST')
    recorder.current = null
    setTaking(false)
    setState('Completed')
    setLec(await api<Detail>('/lectures/' + id))
    setAudioUrl('/api/lectures/' + id + '/audio?finish=' + Date.now())
  }
  function seek(note: Pick<Note, 'sources'>) {
    setTab('Lecture')
    setSearch('')
    setSelected(note.sources)
    const source = lec?.segments.find((s) => note.sources.includes(s.id))
    const el = player.current
    if (!source || !el) return
    const jump = () => {
      el.currentTime = source.start
      void el.play().catch(() => setError('Press play to replay the selected source.'))
    }
    if (!lec?.closed || el.readyState < 1) {
      el.onloadedmetadata = () => {
        el.onloadedmetadata = null
        jump()
      }
      const url = '/api/lectures/' + id + '/audio?at=' + Date.now()
      el.preload = 'metadata'
      el.src = url
      el.load()
      setAudioUrl(url)
    } else jump()
    requestAnimationFrame(() =>
      document.getElementById('seg-' + source.id)?.scrollIntoView({ block: 'nearest' }),
    )
  }
  if (!lec)
    return (
      <main>
        <button onClick={back}>Back to notebook</button>
        <p role="status">{error || 'Opening lecture…'}</p>
      </main>
    )
  const samples = Math.max(lec.samples, progress?.samples ?? 0, captured)
  return (
    <main className="workspace">
      <button className="link" disabled={taking} onClick={back}>
        ← {lec.subject}
      </button>
      <header className="pagehead">
        <div>
          <p className="eyebrow">Lecture workspace</p>
          <h1>{lec.title}</h1>
        </div>
        <span className={'pill ' + (state === 'Recording' ? 'on' : '')} role="status">
          {lec.closed
            ? 'Recording saved'
            : lec.status === 'scheduled'
              ? 'Scheduled'
              : teacher
                ? state
                : 'Following lecture'}
        </span>
      </header>
      <div className="roomline">
        <strong>{lec.status.toUpperCase()}</strong>
        <span>{progress?.connected ?? 0} students connected</span>
        {teacher && lec.code && (
          <button
            title="Copy classroom code"
            onClick={() => action(() => navigator.clipboard.writeText(lec.code!))}
          >
            Join code <b>{lec.code}</b>
          </button>
        )}
        {teacher && (
          <div className="buttons">
            {(lec.status === 'scheduled' || (lec.status === 'live' && !lec.code)) && (
              <button onClick={() => action(() => change('start'))}>
                {lec.status === 'scheduled' ? 'Start session' : 'Enable joining'}
              </button>
            )}
            {lec.status === 'live' && (
              <button
                disabled={taking || busy}
                onClick={() => {
                  if (confirm('End this session and close joining?')) void action(() => change('end'))
                }}
              >
                End session
              </button>
            )}
            {lec.status === 'ended' && (
              <button onClick={() => action(() => change('archive'))}>Archive</button>
            )}
          </div>
        )}
      </div>
      <section className="controls">
        <div>
          <small>Recording time</small>
          <strong className="timer">{clock(samples / 16000)}</strong>
        </div>
        {teacher && lec.status === 'live' && (
          <div className="buttons">
            {!lec.closed && !taking && (
              <button className="primary" disabled={busy} onClick={() => action(start)}>
                ● {samples ? 'Continue recording' : 'Start recording'}
              </button>
            )}
            {taking && state === 'Recording' && (
              <button disabled={busy} onClick={() => action(() => recorder.current!.pause())}>
                Pause
              </button>
            )}
            {taking && state.startsWith('Paused') && (
              <button disabled={busy} onClick={() => action(() => recorder.current!.resume())}>
                Resume
              </button>
            )}
            {!lec.closed && (taking || samples > 0) && (
              <button
                disabled={busy || state === 'Requesting microphone permission'}
                onClick={() => action(stop)}
              >
                Stop &amp; save
              </button>
            )}
          </div>
        )}
      </section>
      {teacher && lec.status === 'live' && !lec.closed && !taking && (
        <p className="hint">
          Record with everyone’s consent. Participants can replay saved audio. Transcript excerpts go to
          AICredits for notes, quizzes and questions.
        </p>
      )}
      {!connected && <p role="status">Reconnecting to lecture updates…</p>}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <nav className="tabs">
        {tabs.map((t) => (
          <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </nav>
      {toast && (
        <div role="status" className="toast">
          {toast}
        </div>
      )}
      {!teacher && (
        <div hidden={tab !== 'My notes'}>
          <Notebook lec={lec} version={personalVersion} seek={(sources) => seek({ sources })} />
        </div>
      )}
      {teacher && tab === 'Analytics' && <LiveReport lid={id} version={progress?.event_id ?? 0} />}
      {!teacher && (
        <div hidden={tab !== 'Ask AI'}>
          <Tutor lid={id} seek={(sources) => seek({ sources })} />
        </div>
      )}
      <div hidden={tab !== 'Discussion'}>
        <Discussion lid={id} teacher={teacher} version={chatVersion} live={lec.status === 'live'} />
      </div>
      <div hidden={tab !== 'Quizzes'}>
        <Quizzes
          lid={id}
          teacher={teacher}
          version={quizVersion}
          seek={(sources) => seek({ sources })}
          archived={lec.status === 'archived'}
        />
      </div>
      <div hidden={tab !== 'Lecture'}>
        <div className="dual">
          <section className="panel">
            <div className="panelhead">
              <h2>Transcript</h2>
              <span>{progress?.asr || 'Ready'}</span>
            </div>
            <label className="sr-only" htmlFor="find">
              Search transcript
            </label>
            <input
              id="find"
              placeholder="Search transcript…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <div className="scroll">
              {lec.segments
                .filter((s) => s.text.toLowerCase().includes(search.toLowerCase()))
                .map((s) => (
                  <article
                    key={s.id}
                    id={'seg-' + s.id}
                    className={'segment ' + (selected.includes(s.id) ? 'selected' : '')}
                  >
                    <time>{clock(s.start)}</time>
                    <p>{s.text}</p>
                    {!teacher && (
                      <button
                        className="link"
                        onClick={() => action(() => bookmark(s.text, { segment_id: s.id }))}
                      >
                        Bookmark transcript
                      </button>
                    )}
                  </article>
                ))}
              {!lec.segments.length && (
                <p className="empty">Finalized speech will appear here with its recording time.</p>
              )}
              {progress?.partial && (
                <p className="partial">
                  <small>Partial transcript</small>
                  {progress.partial}
                </p>
              )}
            </div>
          </section>
          <section className="panel">
            <div className="panelhead">
              <h2>Lecture notes</h2>
              <span>{progress?.notes || 'Waiting for speech'}</span>
            </div>
            <div className="scroll">
              {lec.notes.map((n) => (
                <div key={n.id}>
                  <button className="note" data-note-id={n.id} key={n.id} onClick={() => seek(n)}>
                    <small>
                      {n.kind} · {n.topic}
                    </small>
                    {n.subtopic && <strong>{n.subtopic}</strong>}
                    <p>{n.content}</p>
                    <span>
                      ↳ Replay source ·{' '}
                      {clock(lec.segments.find((s) => n.sources.includes(s.id))?.start || 0)}
                    </span>
                  </button>
                  {teacher ? (
                    <EditNote note={n} lid={id} />
                  ) : (
                    <button
                      className="link"
                      onClick={() => action(() => bookmark(n.content, { note_id: n.id }))}
                    >
                      Bookmark note
                    </button>
                  )}
                </div>
              ))}
              {!lec.notes.length && (
                <p className="empty">
                  Notes appear as the lecture develops. Select a note to replay its source.
                </p>
              )}
            </div>
          </section>
        </div>
      </div>
      <section className="playback">
        <div>
          <small>Original recording</small>
          <strong>Lecture playback</strong>
        </div>
        <audio
          ref={player}
          controls
          preload="none"
          src={samples ? audioUrl : undefined}
          aria-label="Original lecture audio"
        />
      </section>
      {teacher && lec.closed && lec.status !== 'live' && (
        <button
          className="link danger"
          onClick={() =>
            action(async () => {
              if (
                confirm(
                  'Delete this lecture, recording, transcript and all participants’ notes, quizzes and discussions?',
                )
              ) {
                await api('/lectures/' + id, 'DELETE')
                back()
              }
            })
          }
        >
          Delete lecture
        </button>
      )}
    </main>
  )
}
