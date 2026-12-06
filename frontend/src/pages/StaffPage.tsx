import { errorMessage, useGetStallQuery } from '../api/apiSlice'
import { MenuItemCard } from '../components/MenuItemCard'
import { RequireAuth } from '../components/RequireAuth'
import { StallGlyph } from '../components/StallGlyph'
import { ErrorState, Loading } from '../components/States'
import { StatusBadge } from '../components/StatusBadge'
import { formatClock } from '../lib'

function StallPanel({ stallId }: { stallId: number }) {
  const { data: stall, isLoading, error, refetch } = useGetStallQuery(stallId)
  if (isLoading) return <Loading />
  if (error || !stall) return <ErrorState message={errorMessage(error)} onRetry={refetch} />
  const available = stall.menu.filter((i) => i.is_available).length
  return (
    <section className="staff-panel" aria-labelledby={`stall-${stall.id}`}>
      <header className="stall-head">
        <StallGlyph slug={stall.slug} size="lg" />
        <div>
          <h2 id={`stall-${stall.id}`} className="title title--sm">{stall.name}</h2>
          <p className="subtitle">
            {stall.counter_label} · {formatClock(stall.opens_at)} – {formatClock(stall.closes_at)}
          </p>
        </div>
        <StatusBadge status={stall.status} />
      </header>
      <div className="stats">
        <div className="stat"><span className="stat__value">0</span><span className="stat__label">Orders today</span></div>
        <div className="stat"><span className="stat__value">{available}</span><span className="stat__label">Items available</span></div>
        <div className="stat"><span className="stat__value">{stall.menu.length - available}</span><span className="stat__label">Unavailable</span></div>
      </div>
      <div className="card card--note">
        <p className="card__title">Order queue</p>
        <p>No orders yet. Incoming preorders will appear here, sorted by pickup time.</p>
      </div>
      <h3 className="section-title">Menu</h3>
      <div className="grid grid--wide">
        {stall.menu.map((item) => <MenuItemCard key={item.id} item={item} />)}
      </div>
    </section>
  )
}

export function StaffPage() {
  return (
    <RequireAuth role="staff">
      {(user) => (
        <div className="page page--wide">
          <p className="eyebrow">Stall dashboard</p>
          <h1 className="title">Hi, {user.display_name}</h1>
          {user.stalls.length === 0 && <ErrorState message="Your account isn't assigned to a stall yet." />}
          {user.stalls.map((s) => <StallPanel key={s.id} stallId={s.id} />)}
        </div>
      )}
    </RequireAuth>
  )
}
