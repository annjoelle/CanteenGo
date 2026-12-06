import { QRCodeSVG } from 'qrcode.react'
import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { errorMessage, useCancelMyOrderMutation, useGetMyOrderQuery } from '../api/apiSlice'
import { ChevronLeft, PinIcon } from '../components/Icons'
import { Dialog } from '../components/Dialog'
import { OrderStatusBadge, StatusTimeline } from '../components/OrderStatus'
import { RequireAuth } from '../components/RequireAuth'
import { ErrorState, Loading } from '../components/States'
import { formatPeso } from '../lib'

const FINAL = new Set(['collected', 'cancelled'])

function OrderDetail({ id }: { id: number }) {
  const justPlaced = (useLocation().state as { justPlaced?: boolean } | null)?.justPlaced
  const [poll, setPoll] = useState(10000)
  const { data: order, isLoading, error, refetch } = useGetMyOrderQuery(id, { pollingInterval: poll })
  const [cancel, cancelState] = useCancelMyOrderMutation()
  const [confirming, setConfirming] = useState(false)

  // Stop polling once the order reaches a final status (PRD §10).
  if (order && FINAL.has(order.status) && poll !== 0) setPoll(0)

  if (isLoading) return <Loading label="Loading your order…" />
  if (error || !order)
    return (
      <div className="page">
        <ErrorState message={errorMessage(error, "We couldn't find that order.")} onRetry={refetch} />
      </div>
    )

  const ready = order.status === 'ready'
  return (
    <div className="page page--narrow">
      <Link to="/orders" className="back-link">
        <ChevronLeft /> My orders
      </Link>
      {justPlaced && order.status === 'placed' && (
        <p className="note note--success" role="status">
          Order placed. {order.stall.name} will start preparing it soon.
        </p>
      )}
      <header className="order-head">
        <div>
          <p className="eyebrow">Order</p>
          <h1 className="title">{order.reference}</h1>
        </div>
        <OrderStatusBadge status={order.status} />
      </header>

      {order.pickup_token && (
        <section className={`pickup-pass${ready ? ' pickup-pass--ready' : ''}`} aria-labelledby="pass-title">
          <h2 id="pass-title" className="pickup-pass__title">
            {ready ? 'Ready! Show this at the counter' : 'Your pickup pass'}
          </h2>
          <div className="pickup-pass__qr">
            <QRCodeSVG value={order.pickup_token} size={196} level="M" marginSize={2} title={`Pickup QR for ${order.reference}`} />
          </div>
          <p className="pickup-pass__code">
            Pickup code <strong>{order.pickup_code}</strong>
          </p>
          <p className="fine-print">Staff scan this when you collect. It works once and holds no personal details.</p>
        </section>
      )}

      <section className="card">
        <p className="card__title">Pick up at {order.pickup_label}</p>
        <p>
          <PinIcon width={16} height={16} /> <strong>{order.stall.name}</strong> · {order.stall.counter_label}
        </p>
        <p className="muted">{order.stall.landmark}</p>
        <Link to={`/map?stall=${order.stall.id}`} className="link">
          Find pickup counter →
        </Link>
      </section>

      <section aria-labelledby="status-title">
        <h2 id="status-title" className="section-title">
          Status
        </h2>
        <StatusTimeline status={order.status} events={order.events} />
        {order.status === 'cancelled' && order.cancel_reason && (
          <p className="note">Reason: {order.cancel_reason}</p>
        )}
      </section>

      <section className="card" aria-labelledby="items-title">
        <h2 id="items-title" className="card__title">
          Items
        </h2>
        <ul className="receipt" role="list">
          {order.lines.map((l, i) => (
            <li key={i}>
              <span>
                {l.quantity} × {l.item_name}
              </span>
              <span>{formatPeso(l.line_total)}</span>
            </li>
          ))}
          <li className="receipt__total">
            <span>Pay at pickup</span>
            <strong>{formatPeso(order.total)}</strong>
          </li>
        </ul>
      </section>

      {order.status === 'placed' && (
        <button type="button" className="btn btn--secondary btn--block" onClick={() => setConfirming(true)}>
          Cancel order
        </button>
      )}
      {cancelState.error && (
        <p className="form__error" role="alert">
          {errorMessage(cancelState.error)}
        </p>
      )}
      <Dialog open={confirming} title="Cancel this order?" onClose={() => setConfirming(false)}>
        <p>You can cancel until the stall starts preparing it.</p>
        <div className="dialog__actions">
          <button type="button" className="btn btn--secondary" onClick={() => setConfirming(false)}>
            Keep order
          </button>
          <button
            type="button"
            className="btn btn--primary"
            disabled={cancelState.isLoading}
            onClick={async () => {
              setConfirming(false)
              try {
                await cancel(order.id).unwrap()
              } catch {
                refetch() // someone else changed it first: show the current state
              }
            }}
          >
            Cancel order
          </button>
        </div>
      </Dialog>
    </div>
  )
}

export function OrderDetailPage() {
  const id = Number(useParams().orderId)
  return <RequireAuth>{() => <OrderDetail id={id} />}</RequireAuth>
}
