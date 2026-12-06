import { useState } from 'react'
import { Link } from 'react-router'
import { errorMessage, useGetMyOrdersQuery } from '../api/apiSlice'
import type { OrderSummary } from '../api/types'
import { ChevronRight } from '../components/Icons'
import { OrderStatusBadge } from '../components/OrderStatus'
import { RequireAuth } from '../components/RequireAuth'
import { ErrorState, Loading } from '../components/States'
import { formatPeso } from '../lib'

const ACTIVE = new Set(['placed', 'preparing', 'ready'])

function OrderCard({ order }: { order: OrderSummary }) {
  return (
    <Link to={`/orders/${order.id}`} className={`order-card order-card--${order.status}`}>
      <span className="order-card__body">
        <span className="order-card__top">
          <strong>{order.stall.name}</strong>
          <span className="muted">{order.reference}</span>
        </span>
        <span className="muted">
          {order.item_count} {order.item_count === 1 ? 'item' : 'items'} · {formatPeso(order.total)} · Pickup{' '}
          {order.pickup_label}
        </span>
        <OrderStatusBadge status={order.status} />
      </span>
      <ChevronRight className="stall-card__chev" />
    </Link>
  )
}

function OrdersList() {
  const [tab, setTab] = useState<'active' | 'past'>('active')
  // Poll while there's something active, so status updates appear without a refresh.
  const [poll, setPoll] = useState(0)
  const { data, isLoading, error, refetch } = useGetMyOrdersQuery(undefined, { pollingInterval: poll })
  const active = data?.filter((o) => ACTIVE.has(o.status)) ?? []
  const past = data?.filter((o) => !ACTIVE.has(o.status)) ?? []
  const wantPoll = active.length ? 15000 : 0
  if (wantPoll !== poll) setPoll(wantPoll)
  const shown = tab === 'active' ? active : past

  return (
    <div className="page">
      <h1 className="title">My orders</h1>
      <p className="subtitle">Your break, right on time.</p>
      <div className="segmented" role="tablist" aria-label="Orders">
        {(['active', 'past'] as const).map((t) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t} className={tab === t ? 'is-active' : ''} onClick={() => setTab(t)}>
            {t === 'active' ? `Active${active.length ? ` (${active.length})` : ''}` : 'Past orders'}
          </button>
        ))}
      </div>
      <div role="tabpanel">
        {isLoading && <Loading label="Loading your orders…" />}
        {error && <ErrorState message={errorMessage(error)} onRetry={refetch} />}
        {data && shown.length === 0 && (
          <div className="state state--empty">
            <p className="state__title">{tab === 'active' ? 'No active orders.' : 'No past orders yet.'}</p>
            <Link to="/menu" className="btn btn--secondary">
              Browse the menu
            </Link>
          </div>
        )}
        <ul className="stack" role="list">
          {shown.map((o) => (
            <li key={o.id}>
              <OrderCard order={o} />
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}

export function OrdersPage() {
  return <RequireAuth>{() => <OrdersList />}</RequireAuth>
}
