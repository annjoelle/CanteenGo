import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import {
  errorCode,
  errorDetails,
  errorMessage,
  useGetMeQuery,
  useGetPickupSlotsQuery,
  usePlaceOrderMutation,
} from '../api/apiSlice'
import {
  applyPrices,
  cartTotal,
  clearCart,
  removeItems,
  selectSlot,
  setQuantity,
  startSubmission,
} from '../app/cartSlice'
import { useAppDispatch, useAppSelector } from '../app/store'
import { CartIcon, ClockIcon } from '../components/Icons'
import { QuantityStepper } from '../components/QuantityStepper'
import { ErrorState, Loading } from '../components/States'
import { formatPeso } from '../lib'

function newKey() {
  return crypto.randomUUID().replaceAll('-', '')
}

export function CartPage() {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const location = useLocation()
  const cart = useAppSelector((s) => s.cart)
  const { data: session } = useGetMeQuery()
  const slots = useGetPickupSlotsQuery(cart.stallId ?? 0, { skip: !cart.stallId })
  const [placeOrder, { isLoading: placing, error, reset }] = usePlaceOrderMutation()
  const [notice, setNotice] = useState<string | null>(null)
  const total = cartTotal(cart.lines)
  const slot = slots.data?.find((s) => s.id === cart.slotId)

  // Forget a chosen slot that is no longer offered (passed or filled).
  useEffect(() => {
    if (cart.slotId && slots.data && !slots.data.some((s) => s.id === cart.slotId && s.available)) {
      dispatch(selectSlot(null))
    }
  }, [cart.slotId, slots.data, dispatch])

  if (!cart.stallId || cart.lines.length === 0) {
    return (
      <div className="page">
        <h1 className="title">Your cart</h1>
        <p className="subtitle">A good break starts here.</p>
        <div className="state state--empty">
          <CartIcon width={40} height={40} />
          <p className="state__title">Your cart is empty.</p>
          <Link to="/menu" className="btn btn--primary">
            Browse the menu
          </Link>
        </div>
      </div>
    )
  }

  const submit = async () => {
    if (!cart.slotId) return
    setNotice(null)
    // Reuse the key on a retry so a lost response can't create a second order.
    const key = cart.submissionKey ?? newKey()
    if (!cart.submissionKey) dispatch(startSubmission(key))
    try {
      const order = await placeOrder({
        stall_id: cart.stallId!,
        slot_id: cart.slotId,
        items: cart.lines.map((l) => ({ menu_item_id: l.itemId, quantity: l.quantity, unit_price: l.unitPrice })),
        submission_key: key,
      }).unwrap()
      dispatch(clearCart())
      navigate(`/orders/${order.id}`, { replace: true, state: { justPlaced: true } })
    } catch (err) {
      const code = errorCode(err)
      if (code === 'price_changed') {
        dispatch(applyPrices(errorDetails<{ menu_item_id: number; price: string }[]>(err) ?? []))
        setNotice('Some prices changed. Check the new total, then place your order again.')
      } else if (code === 'item_unavailable') {
        dispatch(removeItems((errorDetails<{ menu_item_id: number }[]>(err) ?? []).map((d) => d.menu_item_id)))
        setNotice(`${errorMessage(err)} We've removed it from your cart.`)
      } else if (code === 'slot_full' || code === 'slot_too_soon' || code === 'invalid_slot') {
        dispatch(selectSlot(null))
        slots.refetch()
      }
    }
  }

  const errorText = error && !notice ? errorMessage(error) : null

  return (
    <div className="page">
      <h1 className="title">Your cart</h1>
      <p className="subtitle">A good break starts here.</p>

      <div className="cart-stall">
        <span className="eyebrow">Ordering from</span>
        <Link to={`/stalls/${cart.stallId}`} className="cart-stall__name">
          {cart.stallName}
        </Link>
      </div>

      <ul className="stack" role="list" aria-label="Items">
        {cart.lines.map((l) => (
          <li key={l.itemId} className="cart-line">
            <div className="cart-line__body">
              <span className="cart-line__name">{l.name}</span>
              <span className="muted">{formatPeso(l.unitPrice)} each</span>
            </div>
            <QuantityStepper
              value={l.quantity}
              label={l.name}
              onChange={(q) => {
                reset()
                setNotice(null)
                dispatch(setQuantity({ itemId: l.itemId, quantity: q }))
              }}
            />
            <strong className="cart-line__total">{formatPeso(Number(l.unitPrice) * l.quantity)}</strong>
          </li>
        ))}
      </ul>

      <section className="card" aria-labelledby="slot-title">
        <h2 id="slot-title" className="card__title">
          <ClockIcon width={18} height={18} /> Pick up today at
        </h2>
        {slots.isLoading && <Loading label="Loading pickup times…" />}
        {slots.error && <ErrorState message={errorMessage(slots.error)} onRetry={slots.refetch} />}
        {slots.data && slots.data.length === 0 && (
          <p className="muted">No pickup times are left today at this stall.</p>
        )}
        {slots.data && slots.data.length > 0 && (
          <label className="select">
            <span className="visually-hidden">Pickup time</span>
            <select
              value={cart.slotId ?? ''}
              onChange={(e) => {
                reset()
                dispatch(selectSlot(e.target.value ? Number(e.target.value) : null))
              }}
            >
              <option value="">Choose a pickup time</option>
              {slots.data.map((s) => (
                <option key={s.id} value={s.id} disabled={!s.available}>
                  {s.label}
                  {s.available ? (s.remaining <= 3 ? ` · ${s.remaining} left` : '') : ' · Full'}
                </option>
              ))}
            </select>
          </label>
        )}
      </section>

      <div className="totals">
        <div>
          <span>Subtotal</span>
          <span>{formatPeso(total)}</span>
        </div>
        <div className="totals__grand">
          <span>Pay at pickup</span>
          <strong>{formatPeso(total)}</strong>
        </div>
        <p className="fine-print">Pay {cart.stallName} directly when you collect.</p>
      </div>

      {notice && (
        <p className="note note--warn" role="alert">
          {notice}
        </p>
      )}
      {errorText && (
        <p className="form__error" role="alert">
          {errorText}
        </p>
      )}

      {session?.user.role === 'customer' ? (
        <button type="button" className="btn btn--primary btn--block" disabled={!slot || placing} onClick={submit}>
          {placing ? 'Placing your order…' : slot ? `Place preorder · ${slot.label}` : 'Choose a pickup time'}
        </button>
      ) : session ? (
        <p className="note">Staff accounts can't place orders. Log in with a student account to order.</p>
      ) : (
        <div className="stack">
          <Link to="/login" state={{ from: location.pathname }} className="btn btn--primary btn--block">
            Log in to order
          </Link>
          <Link to="/signup" state={{ from: location.pathname }} className="link center">
            New here? Create an account
          </Link>
        </div>
      )}
    </div>
  )
}
