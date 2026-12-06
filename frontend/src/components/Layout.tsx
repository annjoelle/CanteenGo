import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { useGetMeQuery } from '../api/apiSlice'
import { cartCount } from '../app/cartSlice'
import { useAppSelector } from '../app/store'
import { CartIcon, HomeIcon, MapIcon, ReceiptIcon, UserIcon } from './Icons'
import { Wordmark } from './Logo'

const TABS = [
  { to: '/', label: 'Explore', icon: HomeIcon, end: true },
  { to: '/map', label: 'Map', icon: MapIcon, end: false },
  { to: '/cart', label: 'Cart', icon: CartIcon, end: false },
  { to: '/orders', label: 'Orders', icon: ReceiptIcon, end: false },
]

function Tabs({ className }: { className: string }) {
  const count = useAppSelector((s) => cartCount(s.cart.lines))
  return (
    <nav className={className} aria-label="Main">
      {TABS.map(({ to, label, icon: Icon, end }) => (
        <NavLink key={to} to={to} end={end} className="tab">
          <span className="tab__icon">
            <Icon />
            {to === '/cart' && count > 0 && <span className="tab__badge">{count}</span>}
          </span>
          <span>
            {label}
            {to === '/cart' && count > 0 && <span className="visually-hidden"> ({count} items)</span>}
          </span>
        </NavLink>
      ))}
    </nav>
  )
}

export function Layout() {
  const { data: session } = useGetMeQuery()
  const location = useLocation()
  const user = session?.user
  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="topbar">
        <Link to="/" className="topbar__brand" aria-label="CanteenGo home">
          <Wordmark />
        </Link>
        <Tabs className="tabs tabs--top" />
        <div className="topbar__actions">
          {user?.role === 'staff' && (
            <Link to="/staff" className="btn btn--ghost btn--sm">
              Stall dashboard
            </Link>
          )}
          {user ? (
            <Link to="/account" className="icon-btn" aria-label={`Account: ${user.display_name}`}>
              <UserIcon />
            </Link>
          ) : (
            <Link to="/login" state={{ from: location.pathname }} className="btn btn--ghost btn--sm">
              Log in
            </Link>
          )}
        </div>
      </header>
      <main id="main" className="main" tabIndex={-1}>
        <Outlet />
      </main>
      <Tabs className="tabs tabs--bottom" />
    </div>
  )
}
