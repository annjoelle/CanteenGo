import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import { errorMessage, useGetCategoriesQuery, useGetMenuQuery, useGetStallsQuery } from '../api/apiSlice'
import { SearchIcon } from '../components/Icons'
import { CartBar } from '../components/CartBar'
import { MenuItemCard } from '../components/MenuItemCard'
import { EmptyState, ErrorState, Loading } from '../components/States'

/** R01: one catalogue across every stall, with search and category/stall filters. */
export function MenuPage() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const category = params.get('category') ?? ''
  const stall = params.get('stall') ?? ''
  const [draft, setDraft] = useState(q)
  // Keep the input in step when the URL changes from outside (back button, links).
  const [syncedQ, setSyncedQ] = useState(q)
  if (q !== syncedQ) {
    setSyncedQ(q)
    if (draft.trim() !== q) setDraft(q)
  }

  const update = useCallback(
    (key: string, value: string) =>
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev)
          if (value) next.set(key, value)
          else next.delete(key)
          return next
        },
        { replace: true },
      ),
    [setParams],
  )

  // Debounce typing into the URL so the query only runs once the user pauses.
  useEffect(() => {
    if (draft.trim() === q) return
    const t = setTimeout(() => update('q', draft.trim()), 250)
    return () => clearTimeout(t)
  }, [draft, q, update])

  const categories = useGetCategoriesQuery()
  const stalls = useGetStallsQuery()
  const menu = useGetMenuQuery({ q: q || undefined, category: category || undefined, stall: stall ? Number(stall) : undefined })
  const hasFilters = Boolean(q || category || stall)
  const accepting = new Set(stalls.data?.filter((s) => s.accepting_orders).map((s) => s.id))

  return (
    <div className="page">
      <h1 className="title">Menu</h1>
      <p className="subtitle">Compare food and drinks from every stall.</p>

      <div className="search" role="search">
        <label htmlFor="menu-search" className="visually-hidden">
          Search food or stalls
        </label>
        <SearchIcon />
        <input
          id="menu-search"
          type="search"
          placeholder="Search food or stalls"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
      </div>

      <div className="filters">
        <div className="chips" role="group" aria-label="Category">
          <button type="button" className={`chip${category ? '' : ' chip--active'}`} aria-pressed={!category} onClick={() => update('category', '')}>
            All
          </button>
          {categories.data?.map((c) => (
            <button
              key={c.id}
              type="button"
              className={`chip${category === c.slug ? ' chip--active' : ''}`}
              aria-pressed={category === c.slug}
              onClick={() => update('category', category === c.slug ? '' : c.slug)}
            >
              {c.name}
            </button>
          ))}
        </div>
        <label className="select">
          <span className="visually-hidden">Stall</span>
          <select value={stall} onChange={(e) => update('stall', e.target.value)}>
            <option value="">All stalls</option>
            {stalls.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      <p className="visually-hidden" role="status" aria-live="polite">
        {menu.data ? `${menu.data.length} items found` : ''}
      </p>

      {menu.isLoading && <Loading label="Loading menu…" />}
      {menu.error && <ErrorState message={errorMessage(menu.error)} onRetry={menu.refetch} />}
      {menu.data && menu.data.length === 0 && (
        <EmptyState title="No items match your search.">
          {hasFilters && (
            <button type="button" className="btn btn--secondary" onClick={() => { setDraft(''); setParams({}, { replace: true }) }}>
              Clear search and filters
            </button>
          )}
        </EmptyState>
      )}
      <div className={`grid${menu.isFetching ? ' is-fetching' : ''}`}>
        {menu.data?.map((item) => (
          <MenuItemCard key={item.id} item={item} showStall canOrder={accepting.has(item.stall.id)} />
        ))}
      </div>
      <CartBar />
    </div>
  )
}
