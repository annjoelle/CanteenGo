import { Link } from 'react-router'
import type { Stall } from '../api/types'
import { ChevronRight } from './Icons'
import { StatusBadge } from './StatusBadge'
import { StallGlyph } from './StallGlyph'

export function StallCard({ stall }: { stall: Stall }) {
  return (
    <Link to={`/stalls/${stall.id}`} className="stall-card">
      <StallGlyph slug={stall.slug} />
      <span className="stall-card__body">
        <span className="stall-card__name">{stall.name}</span>
        <span className="stall-card__meta">
          {stall.counter_label} · {stall.item_count} items
        </span>
      </span>
      <StatusBadge status={stall.status} />
      <ChevronRight className="stall-card__chev" />
    </Link>
  )
}
