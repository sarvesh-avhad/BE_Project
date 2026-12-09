import { useState } from 'react'
import { api, clock } from './api'
import { useResource } from './panels'
type Exchange = {
  id: number
  question: string
  answer: string
  explanation: string
  sources: { id: number; start: number }[]
}
export function Tutor({ lid, seek }: { lid: number; seek: (ids: number[]) => void }) {
  const path = '/lectures/' + lid + '/tutor'
  const { data, act, busy, status } = useResource<Exchange[]>(path)
  const [question, setQuestion] = useState('')
  return (
    <section className="panel">
      <h2>Ask about this lecture</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void act(async () => {
            await api(path, 'POST', { question })
            setQuestion('')
          })
        }}
      >
        <label>
          Your question
          <textarea
            value={question}
            required
            disabled={busy}
            maxLength={600}
            placeholder="What did the teacher explain in the last topic?"
            onChange={(e) => setQuestion(e.target.value)}
          />
        </label>
        <button disabled={busy || question.trim().length < 2} className="primary">
          {busy ? 'Checking the transcript…' : 'Ask ClassMind'}
        </button>
        <p className="hint">
          Your question and relevant transcript excerpts go to AICredits. This conversation is private to
          you.
        </p>
      </form>
      {status}
      {data
        ?.slice()
        .reverse()
        .map((x) => (
          <article key={x.id} className="entry">
            <h3>{x.question}</h3>
            <small>From the lecture</small>
            <p>{x.answer}</p>
            {x.explanation && (
              <>
                <small>AI explanation</small>
                <p>{x.explanation}</p>
              </>
            )}
            {x.sources.map((s) => (
              <button key={s.id} onClick={() => seek([s.id])}>
                Replay {clock(s.start)}
              </button>
            ))}
          </article>
        ))}
    </section>
  )
}
