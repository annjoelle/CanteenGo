import { createApi, fetchBaseQuery, type FetchBaseQueryError } from '@reduxjs/toolkit/query/react'
import type { Category, MenuItem, MenuQuery, SessionResponse, Stall, StallDetail, ApiErrorBody } from './types'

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
  tagTypes: ['Session', 'Stall', 'Menu'],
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
      invalidatesTags: ['Session'],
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
} = api

/** Human-readable message from an RTK Query error. */
export function errorMessage(error: unknown, fallback = 'Something went wrong. Please try again.'): string {
  const e = error as FetchBaseQueryError | undefined
  if (!e) return fallback
  if (e.status === 'FETCH_ERROR') return "We couldn't reach CanteenGo. Check your connection and try again."
  const body = (e as { data?: ApiErrorBody }).data
  return body?.error?.message ?? fallback
}
