import { Link } from 'react-router'
import type { MenuItem } from '../api/types'
import { categoryGlyph, formatPeso } from '../lib'

export function MenuItemCard({ item, showStall = false }: { item: MenuItem; showStall?: boolean }) {
  return (
    <article className={`item-card${item.is_available ? '' : ' item-card--unavailable'}`}>
      <div className="item-card__img" aria-hidden="true">
        {item.image_url ? <img src={item.image_url} alt="" /> : categoryGlyph(item.category.slug)}
      </div>
      <div className="item-card__body">
        <h3 className="item-card__name">{item.name}</h3>
        {showStall && (
          <Link className="item-card__stall" to={`/stalls/${item.stall.id}`}>
            {item.stall.name} · {item.stall.counter_label}
          </Link>
        )}
        {item.description && <p className="item-card__desc">{item.description}</p>}
        <div className="item-card__foot">
          <span className="item-card__price">{formatPeso(item.price)}</span>
          <span className="chip chip--static">{item.category.name}</span>
          {!item.is_available && <span className="tag tag--muted">Unavailable</span>}
        </div>
      </div>
    </article>
  )
}
