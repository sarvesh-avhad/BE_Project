import { useEffect, useState } from 'react'
import { api } from './api'
import { useResource } from './panels'

type Question = {
  text: string
  kind: 'mcq' | 'boolean'
  options: string[]
  correct?: number
  difficulty: string
  explanation?: string
  sources: number[]
}
type Attempt = {
  answers: (number | null)[]
  version: number
  score: number | null
  submitted: string | null
  deadline: string | null
  server_time: string
  solutions?: { correct: number; explanation: string }[]
}
type Quiz = {
  question_count?: number
  attempt?: Attempt
  id: number
  title: string
  questions: Question[]
  duration: number
  reveal: boolean
  published: boolean
}
type Seek = (ids: number[]) => void

function Review({
  quiz,
  submit,
  busy,
  seek,
}: {
  quiz: Quiz
  submit: (q: Quiz) => void
  busy: boolean
  seek: Seek
}) {
  const [draft, set] = useState(quiz)
  function change(i: number, change: Partial<Question>) {
    set({ ...draft, questions: draft.questions.map((q, j) => (i === j ? { ...q, ...change } : q)) })
  }
  return (
    <form
      className="review"
      onSubmit={(e) => {
        e.preventDefault()
        if (confirm('Publish these questions to all participants?')) submit(draft)
      }}
    >
      <label>
        Quiz title
        <input required value={draft.title} onChange={(e) => set({ ...draft, title: e.target.value })} />
      </label>
      {draft.questions.map((q, i) => (
        <fieldset key={i}>
          <legend>
            Question {i + 1} · {q.kind === 'mcq' ? 'Multiple choice' : 'True or false'}
          </legend>
          <textarea
            aria-label="Question text"
            required
            value={q.text}
            onChange={(e) => change(i, { text: e.target.value })}
          />
          <label>
            Difficulty
            <select value={q.difficulty} onChange={(e) => change(i, { difficulty: e.target.value })}>
              {['easy', 'medium', 'hard'].map((d) => (
                <option key={d}>{d}</option>
              ))}
            </select>
          </label>
          <p>Mark the correct option</p>
          {q.options.map((v, k) => (
            <div className="option" key={k}>
              <input
                aria-label={'Correct option ' + (k + 1)}
                type="radio"
                name={'correct' + i}
                checked={k === q.correct}
                onChange={() => change(i, { correct: k })}
              />
              <input
                aria-label={'Option ' + (k + 1)}
                required
                disabled={q.kind === 'boolean'}
                value={v}
                onChange={(e) =>
                  change(i, { options: q.options.map((o, j) => (j === k ? e.target.value : o)) })
                }
              />
            </div>
          ))}
          <label>
            Explanation
            <textarea
              required
              value={q.explanation}
              onChange={(e) => change(i, { explanation: e.target.value })}
            />
          </label>
          <button type="button" onClick={() => seek(q.sources)}>
            Check source
          </button>
          <button
            type="button"
            className="danger"
            disabled={draft.questions.length === 1}
            onClick={() => set({ ...draft, questions: draft.questions.filter((_, j) => j !== i) })}
          >
            Remove question
          </button>
        </fieldset>
      ))}
      <label>
        Time limit in seconds (0 for unlimited)
        <input
          type="number"
          min={0}
          max={7200}
          required
          value={draft.duration}
          onChange={(e) => set({ ...draft, duration: +e.target.value })}
        />
      </label>
      <label className="option">
        <input
          type="checkbox"
          checked={draft.reveal}
          onChange={(e) => set({ ...draft, reveal: e.target.checked })}
        />
        Show answers after submission
      </label>
      <button className="primary" disabled={busy}>
        Publish quiz
      </button>
    </form>
  )
}

function AttemptView({
  quiz,
  path,
  busy,
  act,
  archived,
  seek,
}: {
  quiz: Quiz
  path: string
  busy: boolean
  act: (fn: () => Promise<unknown>) => Promise<void>
  archived: boolean
  seek: Seek
}) {
  const a = quiz.attempt
  const [pending, setPending] = useState<(number | null)[]>()
  const [remaining, setRemaining] = useState<number>()
  useEffect(() => {
    if (!a?.deadline || a.submitted) return
    const until = Date.now() + Date.parse(a.deadline) - Date.parse(a.server_time)
    const tick = () => setRemaining(Math.max(0, Math.ceil((until - Date.now()) / 1000)))
    tick()
    const id = setInterval(tick, 500)
    return () => clearInterval(id)
  }, [a])
  if (!a)
    return archived ? (
      <p>Quiz closed</p>
    ) : (
      <button disabled={busy} onClick={() => act(() => api(path, 'POST'))}>
        Start quiz
      </button>
    )
  function send(op: string, answers: (number | null)[]) {
    setPending(answers)
    void act(() => api(path + '/' + op, 'POST', { answers, version: a!.version })).finally(() =>
      setPending(undefined),
    )
  }
  return (
    <div>
      {a.submitted ? (
        <p className="score">
          Score {a.score} / {quiz.questions.length} ·{' '}
          {Math.round((100 * a.score!) / quiz.questions.length)}%
        </p>
      ) : (
        a.deadline && <p role="timer">{remaining} seconds remaining</p>
      )}
      {quiz.questions.map((q, i) => {
        const key = a.solutions?.[i]
        return (
          <fieldset key={i} disabled={busy || !!a.submitted || remaining === 0}>
            <legend>
              {i + 1}. {q.text}
            </legend>
            {q.options.map((option, k) => (
              <label className="option" key={k}>
                <input
                  type="radio"
                  name={path + '-' + i}
                  checked={(pending ?? a.answers)[i] === k}
                  onChange={() =>
                    send(
                      'save',
                      a.answers.map((v, j) => (i === j ? k : v)),
                    )
                  }
                />
                {option}
              </label>
            ))}
            {key && (
              <p>
                <b>
                  {key.correct === a.answers[i] ? 'Correct' : 'Incorrect'} · {q.options[key.correct]}
                </b>{' '}
                {key.explanation}
              </p>
            )}
          </fieldset>
        )
      })}
      {!a.submitted ? (
        <button
          disabled={busy || remaining === 0}
          className="primary"
          onClick={() => {
            if (confirm('Submit your answers? You cannot change them afterwards.'))
              send('submit', a.answers)
          }}
        >
          Submit quiz
        </button>
      ) : a.solutions ? (
        <button onClick={() => seek(quiz.questions[0].sources)}>Review lecture source</button>
      ) : (
        <p>Answer key pending teacher release.</p>
      )}
    </div>
  )
}

export function Quizzes({
  lid,
  teacher,
  version,
  seek,
  archived,
}: {
  lid: number
  teacher: boolean
  version: number
  seek: Seek
  archived: boolean
}) {
  const path = '/lectures/' + lid + '/quizzes'
  const { data, act, busy, status, refresh } = useResource<Quiz[]>(path, version)
  useEffect(() => {
    const pending =
      data?.flatMap((q) =>
        q.attempt?.deadline && !q.attempt.submitted
          ? [Date.parse(q.attempt.deadline) - Date.parse(q.attempt.server_time)]
          : [],
      ) ?? []
    if (!pending.length) return
    const timer = setTimeout(refresh, Math.max(1500, Math.min(...pending) + 1200))
    return () => clearTimeout(timer)
  }, [data])
  return (
    <section className="panel">
      <div className="sectionhead">
        <h2>Class quizzes</h2>
        {teacher && !archived && (
          <button
            disabled={busy}
            className="primary"
            onClick={() => act(() => api(path + '/generate', 'POST'))}
          >
            {busy ? 'Working…' : 'Generate quiz'}
          </button>
        )}
      </div>
      {status}
      {data?.length === 0 && (
        <p className="empty">
          {teacher ? 'Generate a draft from the finalized transcript.' : 'No published quizzes yet.'}
        </p>
      )}
      {data?.map((q) => (
        <article className="entry" key={q.id}>
          <h3>{q.title}</h3>
          <small>
            {q.question_count ?? q.questions.length} questions ·{' '}
            {q.duration ? q.duration + ' s' : 'Untimed'} · {q.published ? 'Published' : 'Draft'}
          </small>
          {!teacher && (
            <AttemptView
              quiz={q}
              path={path + '/' + q.id + '/attempt'}
              busy={busy}
              act={act}
              archived={archived}
              seek={seek}
            />
          )}
          {teacher && !q.published && !archived && (
            <Review
              quiz={q}
              busy={busy}
              seek={seek}
              submit={({ title, questions, duration, reveal }) =>
                act(() =>
                  api(path + '/' + q.id + '/publish', 'POST', { title, questions, duration, reveal }),
                )
              }
            />
          )}
          {teacher && q.published && (
            <>
              <details>
                <summary>View questions and answers</summary>
                {q.questions.map((item, i) => (
                  <p key={i}>
                    {item.text} — {item.options[item.correct!]} · {item.explanation}
                  </p>
                ))}
              </details>
              {!q.reveal ? (
                <button
                  disabled={busy}
                  onClick={() => {
                    if (confirm('Release correct answers to students who submitted?'))
                      void act(() => api(path + '/' + q.id + '/reveal', 'POST'))
                  }}
                >
                  Release answers
                </button>
              ) : (
                <p>Answers available after submission</p>
              )}
            </>
          )}
        </article>
      ))}
    </section>
  )
}
