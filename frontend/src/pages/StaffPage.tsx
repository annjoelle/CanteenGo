import { lazy, Suspense, useState, type FormEvent } from 'react'
import {
  errorMessage,
  useChangeOrderStatusMutation,
  useGetStaffOrdersQuery,
  useGetStallQuery,
  usePickupScanMutation,
} from '../api/apiSlice'
import type { OrderStatus, PickupScanResult, StaffOrder } from '../api/types'
import { Dialog } from '../components/Dialog'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { MenuItemCard } from '../components/MenuItemCard'
import { OrderStatusBadge } from '../components/OrderStatus'
import { RequireAuth } from '../components/RequireAuth'
import { StallGlyph } from '../components/StallGlyph'
import { ErrorState, Loading } from '../components/States'
import { StatusBadge } from '../components/StatusBadge'
import { formatClock, formatPeso } from '../lib'

const QrScanner = lazy(() => import('../components/QrScanner'))

const NEXT: Partial<Record<OrderStatus, { status: OrderStatus; label: string }>> = {
  placed: { status: 'preparing', label: 'Start preparing' },
  preparing: { status: 'ready', label: 'Mark ready' },
}

function QueueCard({ order, onConflict }: { order: StaffOrder; onConflict: (msg: string) => void }) {
  const [change, { isLoading }] = useChangeOrderStatusMutation()
  const [cancelling, setCancelling] = useState(false)
  const [reason, setReason] = useState('')
  const next = NEXT[order.status]

  const run = async (status: OrderStatus, why?: string) => {
    try {
      await change({ orderId: order.id, expected_status: order.status, status, reason: why }).unwrap()
    } catch (err) {
      onConflict(errorMessage(err))
    }
  }

  return (
    <article className={`queue-card queue-card--${order.status}`} aria-labelledby={`q-${order.id}`}>
      <header className="queue-card__head">
        <div>
          <h3 id={`q-${order.id}`} className="queue-card__time">
            {order.pickup_label}
          </h3>
          <p className="muted">
            {order.reference} · {order.customer_name}
          </p>
        </div>
        <OrderStatusBadge status={order.status} />
      </header>
      <ul className="receipt" role="list">
        {order.lines.map((l, i) => (
          <li key={i}>
            <span>
              <strong>{l.quantity} ×</strong> {l.item_name}
            </span>
          </li>
        ))}
        <li className="receipt__total">
          <span>Collect at pickup</span>
          <strong>{formatPeso(order.total)}</strong>
        </li>
      </ul>
      <div className="queue-card__actions">
        {next && (
          <button type="button" className="btn btn--primary" disabled={isLoading} onClick={() => run(next.status)}>
            {next.label}
          </button>
        )}
        {order.status === 'ready' && <p className="muted">Waiting for the customer. Scan their QR to hand over.</p>}
        {(order.status === 'placed' || order.status === 'preparing') && (
          <button type="button" className="btn btn--secondary" disabled={isLoading} onClick={() => setCancelling(true)}>
            Cancel
          </button>
        )}
      </div>
      <Dialog open={cancelling} title={`Cancel ${order.reference}?`} onClose={() => setCancelling(false)}>
        <form
          className="form"
          onSubmit={(e) => {
            e.preventDefault()
            setCancelling(false)
            run('cancelled', reason.trim())
          }}
        >
          <label className="field">
            <span>Reason the customer will see</span>
            <input
              required
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g. Sold out of halo-halo"
            />
          </label>
          <div className="dialog__actions">
            <button type="button" className="btn btn--secondary" onClick={() => setCancelling(false)}>
              Keep order
            </button>
            <button type="submit" className="btn btn--primary" disabled={!reason.trim()}>
              Cancel order
            </button>
          </div>
        </form>
      </Dialog>
    </article>
  )
}

function PickupDialog({ stallId, open, onClose }: { stallId: number; open: boolean; onClose: () => void }) {
  const [scan, { isLoading, error, reset }] = usePickupScanMutation()
  const [code, setCode] = useState('')
  const [result, setResult] = useState<PickupScanResult | null>(null)
  const [camera, setCamera] = useState(true)

  const submit = async (payload: { token?: string; code?: string }) => {
    setResult(null)
    reset()
    try {
      setResult(await scan({ stallId, ...payload }).unwrap())
      setCode('')
    } catch {
      /* shown below */
    }
  }
  const close = () => {
    setResult(null)
    reset()
    setCode('')
    setCamera(true)
    onClose()
  }

  return (
    <Dialog open={open} title="Hand over an order" onClose={close} wide>
      {result || error ? (
        <div className={`scan-result scan-result--${result?.result === 'collected' ? 'ok' : 'warn'}`} role="alert">
          <p className="scan-result__title">{result ? result.message : errorMessage(error)}</p>
          {result && (
            <p>
              {result.order.lines.map((l) => `${l.quantity} × ${l.item_name}`).join(', ')} ·{' '}
              {formatPeso(result.order.total)}
            </p>
          )}
          <div className="dialog__actions">
            <button type="button" className="btn btn--secondary" onClick={close}>
              Done
            </button>
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => {
                setResult(null)
                reset()
              }}
            >
              Scan another
            </button>
          </div>
        </div>
      ) : (
        <>
          {camera && (
            <ErrorBoundary message="The camera scanner failed to load. Type the code instead.">
              <Suspense fallback={<Loading label="Starting camera…" />}>
                <QrScanner onResult={(token) => submit({ token })} />
              </Suspense>
            </ErrorBoundary>
          )}
          <form
            className="code-form"
            onSubmit={(e: FormEvent) => {
              e.preventDefault()
              if (code.trim()) submit({ code: code.trim() })
            }}
          >
            <label className="field">
              <span>Or type the pickup code</span>
              <input
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
                maxLength={8}
                autoCapitalize="characters"
                autoComplete="off"
                placeholder="e.g. K7QD"
              />
            </label>
            <button type="submit" className="btn btn--primary" disabled={isLoading || !code.trim()}>
              Hand over
            </button>
          </form>
          <div className="dialog__actions">
            <button type="button" className="link" onClick={() => setCamera((c) => !c)}>
              {camera ? 'Turn camera off' : 'Use camera'}
            </button>
            <button type="button" className="btn btn--secondary" onClick={close}>
              Close
            </button>
          </div>
        </>
      )}
    </Dialog>
  )
}

function StallPanel({ stallId }: { stallId: number }) {
  const { data: stall, isLoading, error, refetch } = useGetStallQuery(stallId)
  const queue = useGetStaffOrdersQuery({ stallId }, { pollingInterval: 10000, skipPollingIfUnfocused: true })
  const today = useGetStaffOrdersQuery({ stallId, scope: 'today' }, { pollingInterval: 30000 })
  const [scanOpen, setScanOpen] = useState(false)
  const [conflict, setConflict] = useState<string | null>(null)

  if (isLoading) return <Loading />
  if (error || !stall) return <ErrorState message={errorMessage(error)} onRetry={refetch} />
  const orders = queue.data ?? []
  const count = (s: OrderStatus) => orders.filter((o) => o.status === s).length
  const collected = today.data?.filter((o) => o.status === 'collected').length ?? 0

  return (
    <section className="staff-panel" aria-labelledby={`stall-${stall.id}`}>
      <header className="stall-head">
        <StallGlyph slug={stall.slug} size="lg" />
        <div>
          <h2 id={`stall-${stall.id}`} className="title title--sm">
            {stall.name}
          </h2>
          <p className="subtitle">
            {stall.counter_label} · {formatClock(stall.opens_at)} – {formatClock(stall.closes_at)}
          </p>
        </div>
        <StatusBadge status={stall.status} />
      </header>

      <div className="stats">
        <div className="stat">
          <span className="stat__value">{count('placed')}</span>
          <span className="stat__label">New</span>
        </div>
        <div className="stat">
          <span className="stat__value">{count('preparing')}</span>
          <span className="stat__label">Preparing</span>
        </div>
        <div className="stat">
          <span className="stat__value">{count('ready')}</span>
          <span className="stat__label">Ready</span>
        </div>
        <div className="stat">
          <span className="stat__value">{collected}</span>
          <span className="stat__label">Collected today</span>
        </div>
      </div>

      <button type="button" className="btn btn--primary btn--block btn--lg" onClick={() => setScanOpen(true)}>
        Scan pickup QR
      </button>
      <PickupDialog stallId={stall.id} open={scanOpen} onClose={() => setScanOpen(false)} />

      <div className="section-head">
        <h3>Order queue</h3>
        <button type="button" className="link" onClick={() => queue.refetch()}>
          {queue.isFetching ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>
      {conflict && (
        <p className="note note--warn" role="alert">
          {conflict}{' '}
          <button type="button" className="link" onClick={() => setConflict(null)}>
            Dismiss
          </button>
        </p>
      )}
      {queue.isLoading && <Loading label="Loading orders…" />}
      {queue.error && <ErrorState message={errorMessage(queue.error)} onRetry={queue.refetch} />}
      {queue.data && orders.length === 0 && (
        <div className="card card--note">
          <p>No active orders. New preorders appear here, sorted by pickup time.</p>
        </div>
      )}
      <div className="grid grid--wide">
        {orders.map((o) => (
          <QueueCard
            key={o.id}
            order={o}
            onConflict={(msg) => {
              setConflict(msg)
              queue.refetch()
            }}
          />
        ))}
      </div>

      <details className="menu-details">
        <summary>Menu ({stall.menu.length} items)</summary>
        <div className="grid grid--wide">
          {stall.menu.map((item) => (
            <MenuItemCard key={item.id} item={item} />
          ))}
        </div>
      </details>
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
          {user.stalls.map((s) => (
            <StallPanel key={s.id} stallId={s.id} />
          ))}
        </div>
      )}
    </RequireAuth>
  )
}
