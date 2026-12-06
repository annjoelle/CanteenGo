import { Link } from 'react-router'
import { cartCount, cartTotal } from '../app/cartSlice'
import { useAppSelector } from '../app/store'
import { formatPeso } from '../lib'

/** Sticky "View cart" bar above the bottom navigation. */
export function CartBar() {
  const cart = useAppSelector((s) => s.cart)
  const count = cartCount(cart.lines)
  if (!count) return null
  return (
    <div className="cart-bar">
      <Link to="/cart" className="cart-bar__link">
        <span className="cart-bar__count">{count}</span>
        <span>View cart · {cart.stallName}</span>
        <strong>{formatPeso(cartTotal(cart.lines))}</strong>
      </Link>
    </div>
  )
}
