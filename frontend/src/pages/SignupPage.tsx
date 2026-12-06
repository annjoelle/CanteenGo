import { lazy, Suspense, useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { errorMessage, fieldErrors, useGetMeQuery, useSignupMutation } from '../api/apiSlice'
import { Dialog } from '../components/Dialog'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { Loading } from '../components/States'
import { parseIdCardQr } from '../idCard'

const QrScanner = lazy(() => import('../components/QrScanner'))

export function SignupPage() {
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from
  const { data: session } = useGetMeQuery()
  const [signup, { isLoading, error }] = useSignupMutation()
  const [form, setForm] = useState({ display_name: '', student_number: '', course: '', email: '', password: '' })
  const [scanning, setScanning] = useState(false)
  const [scanNote, setScanNote] = useState<string | null>(null)
  const errors = fieldErrors(error)

  if (session) return <Navigate to={from ?? '/'} replace />

  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((f) => ({ ...f, [key]: e.target.value }))

  const onScan = (text: string) => {
    setScanning(false)
    const details = parseIdCardQr(text)
    if (!details) {
      setScanNote("We couldn't read details from that QR code. Please type them below.")
      return
    }
    setForm((f) => ({
      ...f,
      display_name: details.name ?? f.display_name,
      student_number: details.studentNumber ?? f.student_number,
      course: details.course ?? f.course,
    }))
    setScanNote('Details filled in from your ID. Check them before you continue.')
  }

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await signup({ ...form, course: form.course || null }).unwrap()
      navigate(from ?? '/', { replace: true })
    } catch {
      /* shown below */
    }
  }

  const general = error && !Object.keys(errors).length ? errorMessage(error) : null

  return (
    <div className="page page--narrow">
      <h1 className="title">Create your account</h1>
      <p className="subtitle">For USTP students. Scan the QR code on your ID to fill in your details.</p>

      <button type="button" className="btn btn--secondary btn--block" onClick={() => setScanning(true)}>
        Scan my USTP ID
      </button>
      {scanNote && (
        <p className="note" role="status">
          {scanNote}
        </p>
      )}

      <form className="card form" onSubmit={onSubmit} noValidate>
        <Field label="Full name" error={errors.display_name}>
          <input autoComplete="name" required value={form.display_name} onChange={set('display_name')} />
        </Field>
        <Field label="Student ID number" error={errors.student_number}>
          <input
            inputMode="numeric"
            autoComplete="off"
            required
            value={form.student_number}
            onChange={set('student_number')}
          />
        </Field>
        <Field label="Course (optional)" error={errors.course}>
          <input autoComplete="off" value={form.course} onChange={set('course')} />
        </Field>
        <Field label="Email" error={errors.email}>
          <input type="email" autoComplete="email" required value={form.email} onChange={set('email')} />
        </Field>
        <Field label="Password" hint="At least 8 characters." error={errors.password}>
          <input
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            value={form.password}
            onChange={set('password')}
          />
        </Field>
        {general && (
          <p className="form__error" role="alert">
            {general}
          </p>
        )}
        <p className="fine-print">
          Your student ID number stays on your account. It isn't shown to stalls or included in your orders.
        </p>
        <button type="submit" className="btn btn--primary btn--block" disabled={isLoading}>
          {isLoading ? 'Creating account…' : 'Create account'}
        </button>
      </form>
      <p className="center">
        Already have an account?{' '}
        <Link to="/login" state={{ from }} className="link">
          Log in
        </Link>
      </p>

      <Dialog open={scanning} title="Scan your USTP ID" onClose={() => setScanning(false)}>
        <ErrorBoundary message="The camera scanner failed to load. Type the code instead.">
          <Suspense fallback={<Loading label="Starting camera…" />}>
            <QrScanner onResult={onScan} />
          </Suspense>
        </ErrorBoundary>
        <div className="dialog__actions">
          <button type="button" className="btn btn--secondary" onClick={() => setScanning(false)}>
            Type my details instead
          </button>
        </div>
      </Dialog>
    </div>
  )
}

function Field({
  label,
  hint,
  error,
  children,
}: {
  label: string
  hint?: string
  error?: string
  children: React.ReactElement
}) {
  return (
    <label className={`field${error ? ' field--error' : ''}`}>
      <span>{label}</span>
      {children}
      {hint && !error && <small className="field__hint">{hint}</small>}
      {error && <small className="field__error">{error}</small>}
    </label>
  )
}
