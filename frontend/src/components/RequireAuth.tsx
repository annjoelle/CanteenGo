import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'
import { errorMessage, useGetMeQuery } from '../api/apiSlice'
import type { User } from '../api/types'
import { ErrorState, Loading } from './States'

export function RequireAuth({ role, children }: { role?: User['role']; children: (user: User) => ReactNode }) {
  const { data, isLoading, error, refetch } = useGetMeQuery()
  const location = useLocation()
  if (isLoading) return <Loading />
  if (error) return <ErrorState message={errorMessage(error)} onRetry={refetch} />
  if (!data) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (role && data.user.role !== role)
    return <ErrorState message="This page is for stall staff. You're signed in with a customer account." />
  return <>{children(data.user)}</>
}
