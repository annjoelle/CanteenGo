import { Link } from 'react-router'

export function NotFoundPage() {
  return (
    <div className="page">
      <div className="state state--empty">
        <p className="state__title">We couldn't find that page.</p>
        <Link to="/" className="btn btn--primary">Back to Explore</Link>
      </div>
    </div>
  )
}
