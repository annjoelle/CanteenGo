import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { errorMessage, useGetMeQuery, useLoginMutation } from '../api/apiSlice'
import { Wordmark } from '../components/Logo'

const DEMO_ACCOUNTS = [
  ['student@canteengo.test', 'Student'],
  ['sweettooth@canteengo.test', 'Sweet Tooth staff'],
  ['snackcorner@canteengo.test', 'Snack Corner staff'],
  ['brewgo@canteengo.test', 'Brew & Go staff'],
]

export function LoginPage() {
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from
  const { data: session } = useGetMeQuery()
  const [login, { isLoading, error }] = useLoginMutation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  if (session) return <Navigate to={session.user.role === 'staff' ? '/staff' : (from ?? '/')} replace />

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    try {
      const res = await login({ email, password }).unwrap()
      navigate(res.user.role === 'staff' ? '/staff' : (from ?? '/'), { replace: true })
    } catch {
      // Error is shown from the mutation state below.
    }
  }

  return (
    <div className="page page--narrow">
      <section className="brand-hero">
        <Wordmark size="lg" />
        <p className="brand-hero__tag">Good food. Ready when you are.</p>
        <h1 className="brand-hero__title">
          A little less queue.
          <br />A lot more recess.
        </h1>
      </section>

      <form className="card form" onSubmit={onSubmit} noValidate>
        <h2>Log in</h2>
        <label className="field">
          <span>Email</span>
          <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="field">
          <span>Password</span>
          <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && (
          <p className="form__error" role="alert">
            {errorMessage(error)}
          </p>
        )}
        <button type="submit" className="btn btn--primary btn--block" disabled={isLoading || !email || !password}>
          {isLoading ? 'Logging in…' : 'Log in'}
        </button>
      </form>

      <p className="center">
        New to CanteenGo?{' '}
        <Link to="/signup" state={{ from }} className="link">
          Create an account
        </Link>
      </p>

      <details className="demo-accounts">
        <summary>Demo accounts</summary>
        <p>These fictional accounts use the demo password set when the database was seeded.</p>
        <ul>
          {DEMO_ACCOUNTS.map(([addr, label]) => (
            <li key={addr}>
              <button type="button" className="link" onClick={() => setEmail(addr)}>
                {addr}
              </button>{' '}
              <span>{label}</span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  )
}
