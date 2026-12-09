import { useState, type FormEvent } from 'react'
import { api } from './api'

export type User = { id: number; name: string; role: 'teacher' | 'student'; email: string }

export function Auth({ signedIn }: { signedIn: (u: User) => void }) {
  const [register, setRegister] = useState(false),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const data = Object.fromEntries(new FormData(e.currentTarget))
    setBusy(true)
    setError('')
    try {
      signedIn(await api<User>('/auth/' + (register ? 'register' : 'login'), 'POST', data))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="auth">
      <section>
        <div className="brand">
          <b>≋</b>ClassMind
        </div>
        <h1>
          One classroom.
          <br />
          Every explanation
          <br />
          within reach.
        </h1>
        <p>Follow a live lecture, revisit the teacher’s words and test what you’ve learned.</p>
      </section>
      <form onSubmit={submit}>
        <h2>{register ? 'Create your account' : 'Welcome back'}</h2>
        {register && (
          <>
            <label>
              Full name
              <input name="name" required maxLength={100} autoComplete="name" />
            </label>
            <label>
              Account type
              <select name="role">
                <option value="student">Student</option>
                <option value="teacher">Teacher</option>
              </select>
            </label>
          </>
        )}
        <label>
          Email
          <input name="email" type="email" required autoComplete="email" />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            minLength={10}
            required
            autoComplete={register ? 'new-password' : 'current-password'}
          />
        </label>
        {register && <small>Use at least 10 characters.</small>}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button disabled={busy} className="primary">
          {busy ? 'Please wait…' : register ? 'Register' : 'Sign in'}
        </button>
        <button
          type="button"
          className="link"
          onClick={() => {
            setRegister(!register)
            setError('')
          }}
        >
          {register ? 'Already registered? Sign in' : 'Create account'}
        </button>
      </form>
    </div>
  )
}
