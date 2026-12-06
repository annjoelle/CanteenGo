import { createApi, fetchBaseQuery, type FetchBaseQueryError } from '@reduxjs/toolkit/query/react'
import type {
  ApiErrorBody,
  Category,
  CheckoutRequest,
  MenuItem,
  MenuQuery,
  OrderDetail,
  OrderStatus,
  OrderSummary,
  PickupScanResult,
  PickupSlot,
  SessionResponse,
  SignupRequest,
  Stall,
  StallDetail,
  StaffOrder,
} from './types'

function readCookie(name: string): string | null {
  const match = document.cookie.split('; ').find((c) => c.startsWith(`${name}=`))
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null
}

export const api = createApi({
  reducerPath: 'api',
  baseQuery: fetchBaseQuery({
    baseUrl: '/api/v1',
    credentials: 'same-origin',
    prepareHeaders: (headers) => {
      // Double-submit CSRF token for writes (the server ignores it on reads).
      const csrf = readCookie('cg_csrf')
      if (csrf) headers.set('X-CSRF-Token', csrf)
      return headers
    },
  }),
  tagTypes: ['Session', 'Stall', 'Menu', 'Slots', 'Order', 'StaffQueue'],
  endpoints: (build) => ({
    getStalls: build.query<Stall[], void>({ query: () => '/stalls', providesTags: ['Stall'] }),
    getStall: build.query<StallDetail, number>({
      query: (id) => `/stalls/${id}`,
      providesTags: (_r, _e, id) => [{ type: 'Stall', id }, 'Menu'],
    }),
    getCategories: build.query<Category[], void>({ query: () => '/categories' }),
    getMenu: build.query<MenuItem[], MenuQuery>({
      query: (params) => ({ url: '/menu', params: Object.fromEntries(Object.entries(params).filter(([, v]) => v !== undefined && v !== '')) }),
      providesTags: ['Menu'],
    }),
    getMe: build.query<SessionResponse | null, void>({
      // A 401 just means "signed out", so map it to null instead of an error.
      queryFn: async (_arg, _api, _extra, baseQuery) => {
        const result = await baseQuery('/auth/me')
        if (result.error?.status === 401) return { data: null }
        if (result.error) return { error: result.error }
        return { data: result.data as SessionResponse }
      },
      providesTags: ['Session'],
    }),
    login: build.mutation<SessionResponse, { email: string; password: string }>({
      query: (body) => ({ url: '/auth/login', method: 'POST', body }),
      invalidatesTags: ['Session'],
    }),
    logout: build.mutation<void, void>({
      query: () => ({ url: '/auth/logout', method: 'POST' }),
      invalidatesTags: ['Session', 'Order', 'StaffQueue'],
    }),
    signup: build.mutation<SessionResponse, SignupRequest>({
      query: (body) => ({ url: '/auth/signup', method: 'POST', body }),
      invalidatesTags: ['Session'],
    }),

    // Ordering
    getPickupSlots: build.query<PickupSlot[], number>({
      query: (stallId) => `/stalls/${stallId}/pickup-slots`,
      providesTags: (_r, _e, id) => [{ type: 'Slots', id }],
    }),
    placeOrder: build.mutation<OrderDetail, CheckoutRequest>({
      query: (body) => ({ url: '/orders', method: 'POST', body }),
      invalidatesTags: (_r, _e, body) => ['Order', { type: 'Slots', id: body.stall_id }],
    }),
    getMyOrders: build.query<OrderSummary[], void>({ query: () => '/orders', providesTags: ['Order'] }),
    getMyOrder: build.query<OrderDetail, number>({
      query: (id) => `/orders/${id}`,
      providesTags: (_r, _e, id) => [{ type: 'Order', id }],
    }),
    cancelMyOrder: build.mutation<OrderDetail, number>({
      query: (id) => ({ url: `/orders/${id}/cancel`, method: 'POST' }),
      invalidatesTags: ['Order', 'Slots'],
    }),

    // Staff
    getStaffOrders: build.query<StaffOrder[], { stallId: number; scope?: 'active' | 'today' }>({
      query: ({ stallId, scope = 'active' }) => ({ url: `/staff/stalls/${stallId}/orders`, params: { scope } }),
      providesTags: ['StaffQueue'],
    }),
    changeOrderStatus: build.mutation<
      StaffOrder,
      { orderId: number; expected_status: OrderStatus; status: OrderStatus; reason?: string }
    >({
      query: ({ orderId, ...body }) => ({ url: `/staff/orders/${orderId}/status`, method: 'PATCH', body }),
      invalidatesTags: ['StaffQueue', 'Slots'],
    }),
    pickupScan: build.mutation<PickupScanResult, { stallId: number; token?: string; code?: string }>({
      query: ({ stallId, ...body }) => ({ url: `/staff/stalls/${stallId}/pickup-scan`, method: 'POST', body }),
      invalidatesTags: ['StaffQueue'],
    }),
  }),
})

export const {
  useGetStallsQuery,
  useGetStallQuery,
  useGetCategoriesQuery,
  useGetMenuQuery,
  useGetMeQuery,
  useLoginMutation,
  useLogoutMutation,
  useSignupMutation,
  useGetPickupSlotsQuery,
  usePlaceOrderMutation,
  useGetMyOrdersQuery,
  useGetMyOrderQuery,
  useCancelMyOrderMutation,
  useGetStaffOrdersQuery,
  useChangeOrderStatusMutation,
  usePickupScanMutation,
} = api

/** The API's error code (e.g. "price_changed"), if any. */
export function errorCode(error: unknown): string | undefined {
  return ((error as { data?: ApiErrorBody } | undefined)?.data)?.error?.code
}

/** Field-level messages from a 422/409 error, keyed by field name. */
export function fieldErrors(error: unknown): Record<string, string> {
  const details = ((error as { data?: ApiErrorBody } | undefined)?.data)?.error?.details
  if (!Array.isArray(details)) return {}
  return Object.fromEntries(
    (details as { field?: string; message?: string }[])
      .filter((d) => d && typeof d.field === 'string')
      .map((d) => [d.field as string, d.message ?? '']),
  )
}

/** The `details` payload of an API error, typed by the caller. */
export function errorDetails<T>(error: unknown): T | undefined {
  return ((error as { data?: ApiErrorBody } | undefined)?.data)?.error?.details as T | undefined
}

/** Human-readable message from an RTK Query error. */
export function errorMessage(error: unknown, fallback = 'Something went wrong. Please try again.'): string {
  const e = error as FetchBaseQueryError | undefined
  if (!e) return fallback
  if (e.status === 'FETCH_ERROR') return "We couldn't reach CanteenGo. Check your connection and try again."
  const body = (e as { data?: ApiErrorBody }).data
  return body?.error?.message ?? fallback
}
