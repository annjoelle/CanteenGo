import { Link, useParams } from 'react-router'
import { errorMessage, useGetStallQuery } from '../api/apiSlice'
import type { MenuItem } from '../api/types'
import { ChevronLeft, ClockIcon, PinIcon } from '../components/Icons'
import { CartBar } from '../components/CartBar'
import { MenuItemCard } from '../components/MenuItemCard'
import { StallGlyph } from '../components/StallGlyph'
import { EmptyState, ErrorState, Loading } from '../components/States'
import { StatusBadge } from '../components/StatusBadge'
import { formatClock } from '../lib'

function groupByCategory(items: MenuItem[]) {
  const groups = new Map<string, MenuItem[]>()
  for (const item of items) groups.set(item.category.name, [...(groups.get(item.category.name) ?? []), item])
  return [...groups.entries()]
}

export function StallPage() {
  const id = Number(useParams().stallId)
  const { data: stall, isLoading, error, refetch } = useGetStallQuery(id, { skip: !Number.isFinite(id) })

  if (isLoading) return <Loading label="Loading stall…" />
  if (error || !stall)
    return (
      <div className="page">
        <ErrorState message={errorMessage(error, "We couldn't find that stall.")} onRetry={refetch} />
      </div>
    )

  return (
    <div className="page">
      <Link to="/" className="back-link">
        <ChevronLeft /> All stalls
      </Link>
      <header className="stall-head">
        <StallGlyph slug={stall.slug} size="lg" />
        <div>
          <h1 className="title">{stall.name}</h1>
          {stall.tagline && <p className="subtitle">{stall.tagline}</p>}
        </div>
      </header>

      <div className="info-card">
        <p>
          <PinIcon /> <strong>{stall.counter_label}</strong> · {stall.landmark}
        </p>
        <p>
          <ClockIcon /> {formatClock(stall.opens_at)} – {formatClock(stall.closes_at)}
          <StatusBadge status={stall.status} />
        </p>
        {!stall.accepting_orders && <p className="info-card__note">This stall has paused new orders for now.</p>}
      </div>

      {stall.menu.length === 0 && <EmptyState title="This stall hasn't added any items yet." />}
      {groupByCategory(stall.menu).map(([name, items]) => (
        <section key={name} aria-labelledby={`cat-${name}`}>
          <h2 id={`cat-${name}`} className="section-title">
            {name}
          </h2>
          <div className="grid">
            {items.map((item) => (
              <MenuItemCard key={item.id} item={item} canOrder={stall.accepting_orders} />
            ))}
          </div>
        </section>
      ))}
      <CartBar />
    </div>
  )
}
