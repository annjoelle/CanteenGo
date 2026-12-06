import type { StallStatus } from '../api/types'

const LABEL: Record<StallStatus, string> = { open: 'Open', closed: 'Closed', paused: 'Paused' }

/** Text status (never colour alone), per Q01. */
export function StatusBadge({ status }: { status: StallStatus }) {
  return (
    <span className={`badge badge--${status}`}>
      <span className="badge__dot" aria-hidden="true" />
      {LABEL[status]}
    </span>
  )
}
