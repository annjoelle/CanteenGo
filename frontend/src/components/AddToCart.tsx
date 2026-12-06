import { useState } from 'react'
import { addItem, setQuantity } from '../app/cartSlice'
import { useAppDispatch, useAppSelector } from '../app/store'
import type { MenuItem } from '../api/types'
import { Dialog } from './Dialog'
import { QuantityStepper } from './QuantityStepper'

/** "Add" button that becomes a stepper; asks before replacing another stall's cart (PRD §10). */
export function AddToCart({ item, stallName }: { item: MenuItem; stallName: string }) {
  const dispatch = useAppDispatch()
  const cart = useAppSelector((s) => s.cart)
  const [confirming, setConfirming] = useState(false)
  const line = cart.stallId === item.stall.id ? cart.lines.find((l) => l.itemId === item.id) : undefined
  const add = () =>
    dispatch(addItem({ stallId: item.stall.id, stallName, itemId: item.id, name: item.name, unitPrice: item.price }))

  if (line) {
    return (
      <QuantityStepper
        value={line.quantity}
        label={item.name}
        onChange={(q) => dispatch(setQuantity({ itemId: item.id, quantity: q }))}
      />
    )
  }
  return (
    <>
      <button
        type="button"
        className="btn btn--primary btn--sm"
        onClick={() => (cart.stallId && cart.stallId !== item.stall.id && cart.lines.length ? setConfirming(true) : add())}
      >
        Add<span className="visually-hidden"> {item.name}</span>
      </button>
      <Dialog open={confirming} title="Start a new cart?" onClose={() => setConfirming(false)}>
        <p>
          Your cart has items from {cart.stallName}. Each order is from one stall, so adding {item.name} will clear
          your current cart.
        </p>
        <div className="dialog__actions">
          <button type="button" className="btn btn--secondary" onClick={() => setConfirming(false)}>
            Keep my cart
          </button>
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => {
              add()
              setConfirming(false)
            }}
          >
            Clear and add
          </button>
        </div>
      </Dialog>
    </>
  )
}
