import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { errorMessage, useGetStallsQuery } from '../api/apiSlice'
import { StallCard } from '../components/StallCard'
import { ErrorState, Loading } from '../components/States'
import { StatusBadge } from '../components/StatusBadge'

/**
 * Milestone 1 preview of the 2D plan: stall regions come from the API as normalized boxes.
 * Counter photos, landmarks on the plan and ?stall= deep links are Milestone 3 work.
 */
export function MapPage() {
  const { data: stalls, isLoading, error, refetch } = useGetStallsQuery()
  const [params, setParams] = useSearchParams()
  // /map?stall=<id> (from an order's "Find pickup counter") opens with that stall selected.
  const [selectedId, setSelected] = useState<number | null>(params.get('stall') ? Number(params.get('stall')) : null)
  const setSelectedId = (id: number) => {
    setSelected(id)
    setParams({ stall: String(id) }, { replace: true })
  }
  const selected = stalls?.find((s) => s.id === selectedId) ?? null

  return (
    <div className="page">
      <h1 className="title">Canteen map</h1>
      <p className="subtitle">Find your next favourite.</p>
      {isLoading && <Loading label="Loading map…" />}
      {error && <ErrorState message={errorMessage(error)} onRetry={refetch} />}
      {stalls && (
        <>
          <div className="plan" role="group" aria-label="Canteen floor plan">
            <span className="plan__entrance">Main entrance</span>
            {stalls.map((s) => (
              <button
                key={s.id}
                type="button"
                className={`plan__stall plan__stall--${s.status}${s.id === selectedId ? ' is-selected' : ''}`}
                style={{
                  left: `${s.region.x * 100}%`,
                  top: `${s.region.y * 100}%`,
                  width: `${s.region.w * 100}%`,
                  height: `${s.region.h * 100}%`,
                }}
                aria-pressed={s.id === selectedId}
                onClick={() => setSelectedId(s.id)}
              >
                <span>{s.name}</span>
                <small>{s.status === 'open' ? 'Open' : s.status === 'paused' ? 'Paused' : 'Closed'}</small>
              </button>
            ))}
          </div>
          <div className="legend" aria-hidden="true">
            <span><i className="legend__dot legend__dot--open" /> Open</span>
            <span><i className="legend__dot legend__dot--closed" /> Closed</span>
            <span className="legend__note">Illustrative layout</span>
          </div>
          {selected && (
            <div className="selected-card" aria-live="polite">
              <div>
                <h2>{selected.name}</h2>
                <p>{selected.counter_label} · {selected.landmark}</p>
                <StatusBadge status={selected.status} />
              </div>
              <Link to={`/stalls/${selected.id}`} className="btn btn--primary btn--block">
                View menu
              </Link>
            </div>
          )}
          <h2 className="section-title">All stalls</h2>
          <ul className="stack" role="list">
            {stalls.map((s) => (
              <li key={s.id}>
                <StallCard stall={s} />
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
