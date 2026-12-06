import { createSlice, type PayloadAction } from '@reduxjs/toolkit'

/** The cross-screen cart (PRD §8): one stall per order, kept in Redux and localStorage. */
export interface CartLine {
  itemId: number
  name: string
  unitPrice: string // the price the customer last saw, sent back for the server to recheck
  quantity: number
}

export interface CartState {
  stallId: number | null
  stallName: string | null
  lines: CartLine[]
  slotId: number | null
  /** Reused on retries of the same checkout so it creates one order; cleared when the cart changes. */
  submissionKey: string | null
}

const STORAGE_KEY = 'canteengo.cart.v1'
export const MAX_QTY = 20

const empty: CartState = { stallId: null, stallName: null, lines: [], slotId: null, submissionKey: null }

function load(): CartState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? { ...empty, ...JSON.parse(raw) } : empty
  } catch {
    return empty
  }
}

export function persistCart(state: CartState) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state))
  } catch {
    /* storage full or blocked: the cart still works for this visit */
  }
}

interface AddPayload {
  stallId: number
  stallName: string
  itemId: number
  name: string
  unitPrice: string
}

const cartSlice = createSlice({
  name: 'cart',
  initialState: load,
  reducers: {
    /** Add one. Callers confirm with the user first when this would replace another stall's cart. */
    addItem(state, { payload }: PayloadAction<AddPayload>) {
      if (state.stallId !== payload.stallId) {
        Object.assign(state, { ...empty, stallId: payload.stallId, stallName: payload.stallName })
      }
      const line = state.lines.find((l) => l.itemId === payload.itemId)
      if (line) line.quantity = Math.min(line.quantity + 1, MAX_QTY)
      else state.lines.push({ itemId: payload.itemId, name: payload.name, unitPrice: payload.unitPrice, quantity: 1 })
      state.submissionKey = null
    },
    setQuantity(state, { payload }: PayloadAction<{ itemId: number; quantity: number }>) {
      const q = Math.max(0, Math.min(MAX_QTY, Math.floor(payload.quantity)))
      state.lines = state.lines
        .map((l) => (l.itemId === payload.itemId ? { ...l, quantity: q } : l))
        .filter((l) => l.quantity > 0)
      if (state.lines.length === 0) Object.assign(state, empty)
      state.submissionKey = null
    },
    /** After a price_changed conflict: take the server's prices, so the user reviews the new total. */
    applyPrices(state, { payload }: PayloadAction<{ menu_item_id: number; price: string }[]>) {
      for (const p of payload) {
        const line = state.lines.find((l) => l.itemId === p.menu_item_id)
        if (line) line.unitPrice = p.price
      }
      state.submissionKey = null
    },
    removeItems(state, { payload }: PayloadAction<number[]>) {
      state.lines = state.lines.filter((l) => !payload.includes(l.itemId))
      if (state.lines.length === 0) Object.assign(state, empty)
      state.submissionKey = null
    },
    selectSlot(state, { payload }: PayloadAction<number | null>) {
      state.slotId = payload
      state.submissionKey = null
    },
    startSubmission(state, { payload }: PayloadAction<string>) {
      state.submissionKey = payload
    },
    clearCart() {
      return empty
    },
  },
})

export const { addItem, setQuantity, applyPrices, removeItems, selectSlot, startSubmission, clearCart } =
  cartSlice.actions
export const cartReducer = cartSlice.reducer

export function cartTotal(lines: CartLine[]): number {
  return lines.reduce((sum, l) => sum + Number(l.unitPrice) * l.quantity, 0)
}
export function cartCount(lines: CartLine[]): number {
  return lines.reduce((n, l) => n + l.quantity, 0)
}
