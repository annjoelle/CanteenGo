import { Link } from 'react-router'
import { useGetMeQuery } from '../api/apiSlice'
import { CartIcon } from '../components/Icons'

export function CartPage() {
  const { data: session } = useGetMeQuery()
  return (
    <div className="page">
      <h1 className="title">Your cart</h1>
      <p className="subtitle">A good break starts here.</p>
      <div className="state state--empty">
        <CartIcon width={40} height={40} />
        <p className="state__title">Your cart is empty.</p>
        <p>Preordering is being built next. For now, browse the menu and compare stalls.</p>
        <Link to="/menu" className="btn btn--primary">
          Browse the menu
        </Link>
        {!session && (
          <Link to="/login" className="link">
            Log in to order
          </Link>
        )}
      </div>
    </div>
  )
}
