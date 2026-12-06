import type { OrderStatus, StatusEvent } from '../api/types'

const STATUS_LABEL: Record<OrderStatus, string> = {
  placed: 'Placed',
  preparing: 'Preparing',
  ready: 'Ready for pickup',
  collected: 'Collected',
  cancelled: 'Cancelled',
}

export function OrderStatusBadge({ status }: { status: OrderStatus }) {
  return (
    <span className={`badge badge--order-${status}`}>
      <span className="badge__dot" aria-hidden="true" />
      {STATUS_LABEL[status]}
    </span>
  )
}

const STEPS: OrderStatus[] = ['placed', 'preparing', 'ready', 'collected']

function time(iso: string) {
  return new Date(iso).toLocaleTimeString('en-PH', { hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Manila' })
}

/** Text timeline (status is never shown by colour alone). */
export function StatusTimeline({ status, events }: { status: OrderStatus; events: StatusEvent[] }) {
  const at = Object.fromEntries(events.map((e) => [e.to_status, e.at]))
  if (status === 'cancelled') {
    const ev = events.find((e) => e.to_status === 'cancelled')
    return (
      <ol className="timeline">
        <li className="timeline__step is-done">Placed {at.placed && <time>{time(at.placed)}</time>}</li>
        <li className="timeline__step is-cancelled">
          Cancelled {ev && <time>{time(ev.at)}</time>}
          {ev?.reason && <span className="timeline__reason">{ev.reason}</span>}
        </li>
      </ol>
    )
  }
  const current = STEPS.indexOf(status)
  return (
    <ol className="timeline">
      {STEPS.map((s, i) => (
        <li
          key={s}
          className={`timeline__step${i < current ? ' is-done' : ''}${i === current ? ' is-current' : ''}`}
          aria-current={i === current ? 'step' : undefined}
        >
          {STATUS_LABEL[s]} {at[s] && <time>{time(at[s])}</time>}
        </li>
      ))}
    </ol>
  )
}
