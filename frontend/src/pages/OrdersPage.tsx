import { useState } from 'react'
import { Link } from 'react-router'
import { RequireAuth } from '../components/RequireAuth'

export function OrdersPage() {
  const [tab, setTab] = useState<'active' | 'past'>('active')
  return (
    <RequireAuth>
      {() => (
        <div className="page">
          <h1 className="title">My orders</h1>
          <p className="subtitle">Your break, right on time.</p>
          <div className="segmented" role="tablist" aria-label="Orders">
            {(['active', 'past'] as const).map((t) => (
              <button key={t} type="button" role="tab" aria-selected={tab === t} className={tab === t ? 'is-active' : ''} onClick={() => setTab(t)}>
                {t === 'active' ? 'Active' : 'Past orders'}
              </button>
            ))}
          </div>
          <div className="state state--empty" role="tabpanel">
            <p className="state__title">{tab === 'active' ? 'No active orders.' : 'No past orders yet.'}</p>
            <p>Your preorders will show up here once ordering opens.</p>
            <Link to="/menu" className="btn btn--secondary">
              Browse the menu
            </Link>
          </div>
        </div>
      )}
    </RequireAuth>
  )
}
