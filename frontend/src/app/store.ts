import { configureStore } from '@reduxjs/toolkit'
import { setupListeners } from '@reduxjs/toolkit/query'
import { useDispatch, useSelector } from 'react-redux'
import { api } from '../api/apiSlice'
import { cartReducer, persistCart } from './cartSlice'

export const store = configureStore({
  reducer: { [api.reducerPath]: api.reducer, cart: cartReducer },
  middleware: (getDefault) => getDefault().concat(api.middleware),
})

setupListeners(store.dispatch)

// Keep the cart across reloads (Q02: preserve cart inputs).
let lastCart = store.getState().cart
store.subscribe(() => {
  const cart = store.getState().cart
  if (cart !== lastCart) {
    lastCart = cart
    persistCart(cart)
  }
})

export type RootState = ReturnType<typeof store.getState>
export type AppDispatch = typeof store.dispatch
export const useAppDispatch = useDispatch.withTypes<AppDispatch>()
export const useAppSelector = useSelector.withTypes<RootState>()
