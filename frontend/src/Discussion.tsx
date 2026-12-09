import { useState, useRef } from 'react'
import { api } from './api'
import { useResource } from './panels'
type Message = {
  id: number
  author: string
  role: string
  body: string
  kind: string
  at: string
  reply_id?: number
  pinned: boolean
  resolved: boolean
}
export function Discussion({
  lid,
  teacher,
  version,
  live,
}: {
  lid: number
  teacher: boolean
  version: number
  live: boolean
}) {
  const path = '/lectures/' + lid + '/discussion'
  const { data, status, busy, act } = useResource<Message[]>(path, version)
  const [body, setBody] = useState(''),
    [reply, setReply] = useState<Message>(),
    [kind, setKind] = useState('message')
  const nonce = useRef(crypto.randomUUID())
  const input = useRef<HTMLTextAreaElement>(null)
  function moderate(id: number, action: string) {
    void act(() => api(path + '/' + id + '/' + action, 'POST'))
  }
  return (
    <section className="panel">
      <h2>Class discussion</h2>
      {live && (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            void act(async () => {
              await api(path, 'POST', { body, kind, reply_id: reply?.id, nonce: nonce.current })
              setBody('')
              setReply(undefined)
              setKind('message')
              nonce.current = crypto.randomUUID()
            })
          }}
        >
          {reply && (
            <div>
              Replying to {reply.author}{' '}
              <button type="button" onClick={() => setReply(undefined)}>
                Cancel reply
              </button>
            </div>
          )}
          <label>
            Message type
            <select value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="message">Message</option>
              <option value="doubt">Ask a doubt</option>
              {teacher && <option value="announcement">Announcement</option>}
            </select>
          </label>
          <label>
            Message
            <textarea
              ref={input}
              value={body}
              required
              disabled={busy}
              maxLength={2000}
              onChange={(e) => setBody(e.target.value)}
            />
          </label>
          <button className="primary" disabled={busy || !body.trim()}>
            Send
          </button>
        </form>
      )}
      {status}
      {data?.length === 0 && <p className="empty">No messages yet.</p>}
      {data?.map((m) => (
        <article key={m.id} className={'entry ' + m.kind}>
          <small>
            {m.pinned ? 'Pinned · ' : ''}
            {m.author} · {m.role} · {new Date(m.at).toLocaleTimeString()}
          </small>
          {m.reply_id && (
            <blockquote>{data.find((p) => p.id === m.reply_id)?.body ?? 'Message removed'}</blockquote>
          )}
          {m.kind !== 'message' && (
            <strong>
              {m.kind === 'announcement' ? 'Announcement' : m.resolved ? 'Resolved doubt' : 'Open doubt'}
            </strong>
          )}
          <p>{m.body}</p>
          {live && (
            <button
              className="link"
              onClick={() => {
                setReply(m)
                input.current?.focus()
              }}
            >
              Reply
            </button>
          )}
          {teacher && (
            <>
              <button className="link" onClick={() => moderate(m.id, m.pinned ? 'unpin' : 'pin')}>
                {m.pinned ? 'Unpin' : 'Pin'}
              </button>
              {m.kind === 'doubt' && !m.resolved && (
                <button className="link" onClick={() => moderate(m.id, 'resolve')}>
                  Mark resolved
                </button>
              )}
              <button
                className="link danger"
                onClick={() => {
                  if (confirm('Remove this message?')) moderate(m.id, 'remove')
                }}
              >
                Remove
              </button>
            </>
          )}
        </article>
      ))}
    </section>
  )
}
