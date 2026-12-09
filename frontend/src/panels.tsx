import { useEffect, useState, useRef } from 'react'
import { api, type Detail, type Note } from './api'

export function useResource<T>(path: string, version = 0) {
  const [data, setData] = useState<T>(),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false)
  const seq = useRef(0)
  async function refresh() {
    const ticket = ++seq.current
    try {
      const result = await api<T>(path)
      if (ticket === seq.current) {
        setData(result)
        setError('')
      }
    } catch (e) {
      if (ticket === seq.current) setError((e as Error).message)
    }
  }
  useEffect(() => {
    void refresh()
    return () => {
      seq.current++
    }
  }, [path, version])
  async function act(fn: () => Promise<unknown>) {
    setError('')
    setBusy(true)
    try {
      await fn()
      await refresh()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const status = error ? (
    <p role="alert" className="error">
      {error} <button onClick={refresh}>Retry</button>
    </p>
  ) : data === undefined ? (
    <p role="status">Loading…</p>
  ) : null
  return { data, act, busy, status, refresh }
}

type Entry = { id: number; content: string; note_id: number | null; segment_id: number | null }
export function Notebook({
  lec,
  seek,
  version,
}: {
  lec: Detail
  seek: (ids: number[]) => void
  version: number
}) {
  const path = '/lectures/' + lec.id + '/personal'
  const { data, act, status, busy } = useResource<Entry[]>(path, version)
  const [text, setText] = useState(''),
    [editing, setEditing] = useState<number>()
  return (
    <section className="panel">
      <h2>My private notebook</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void act(async () => {
            await api(path + (editing ? '/' + editing : ''), editing ? 'PATCH' : 'POST', {
              content: text,
            })
            setText('')
            setEditing(undefined)
          })
        }}
      >
        <label>
          Personal note
          <textarea required maxLength={8000} value={text} onChange={(e) => setText(e.target.value)} />
        </label>
        <button className="primary" disabled={busy}>
          {editing ? 'Save changes' : 'Add note'}
        </button>
        {editing && (
          <button
            type="button"
            onClick={() => {
              setEditing(undefined)
              setText('')
            }}
          >
            Cancel
          </button>
        )}
      </form>
      {status}
      {data?.map((n) => {
        const ids = n.segment_id
          ? [n.segment_id]
          : lec.notes.find((note) => note.id === n.note_id)?.sources
        return (
          <article className="entry" key={n.id}>
            <p>{n.content}</p>
            {ids && <button onClick={() => seek(ids)}>Replay bookmark</button>}
            <button
              onClick={() => {
                setText(n.content)
                setEditing(n.id)
              }}
            >
              Edit
            </button>
            <button
              disabled={busy}
              onClick={() => {
                if (confirm('Delete this private note?'))
                  void act(async () => {
                    await api(path + '/' + n.id, 'DELETE')
                    if (editing === n.id) {
                      setEditing(undefined)
                      setText('')
                    }
                  })
              }}
            >
              Delete
            </button>
          </article>
        )
      })}
    </section>
  )
}

export function EditNote({ note, lid }: { note: Note; lid: number }) {
  const [editing, setEditing] = useState(false),
    [text, setText] = useState(note.content)
  const [history, setHistory] = useState<{ at: string; content: string }[]>([]),
    [err, setErr] = useState('')
  const path = '/lectures/' + lid + '/notes/' + note.id
  async function save() {
    try {
      await api(path, 'PATCH', { content: text })
      setEditing(false)
      setHistory([])
      setErr('')
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  return (
    <div className="note-tools">
      {editing ? (
        <>
          <textarea aria-label="Shared note" value={text} onChange={(e) => setText(e.target.value)} />
          <button onClick={save}>Save edit</button>
          <button onClick={() => setEditing(false)}>Cancel</button>
        </>
      ) : (
        <button
          className="link"
          onClick={() => {
            setText(note.content)
            setEditing(true)
          }}
        >
          Edit shared note
        </button>
      )}
      <button
        className="link"
        onClick={() =>
          history.length
            ? setHistory([])
            : api<typeof history>(path + '/history')
                .then(setHistory)
                .catch((e) => setErr(e.message))
        }
      >
        Edit history
      </button>
      {history.map((h, i) => (
        <p key={i}>
          <small>
            {i ? 'Teacher edit' : 'Original AI note'} · {new Date(h.at).toLocaleString()}
          </small>{' '}
          {h.content}
        </p>
      ))}
      {err && <p role="alert">{err}</p>}
    </div>
  )
}
