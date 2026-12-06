import { useNavigate } from 'react-router'
import { errorMessage, useLogoutMutation } from '../api/apiSlice'
import { RequireAuth } from '../components/RequireAuth'

export function AccountPage() {
  const navigate = useNavigate()
  const [logout, { isLoading, error }] = useLogoutMutation()
  return (
    <RequireAuth>
      {(user) => (
        <div className="page page--narrow">
          <h1 className="title">Account</h1>
          <div className="card">
            <p className="card__title">{user.display_name}</p>
            <p>{user.email}</p>
            <p className="muted">{user.role === 'staff' ? `Staff · ${user.stalls.map((s) => s.name).join(', ')}` : 'Customer'}</p>
          </div>
          {error && <p className="form__error" role="alert">{errorMessage(error)}</p>}
          <button
            type="button"
            className="btn btn--secondary btn--block"
            disabled={isLoading}
            onClick={async () => {
              try {
                await logout().unwrap()
                navigate('/', { replace: true })
              } catch {
                /* shown above */
              }
            }}
          >
            {isLoading ? 'Signing out…' : 'Sign out'}
          </button>
        </div>
      )}
    </RequireAuth>
  )
}
