import type { ReactNode } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from './auth'

type Props = { role: 'owner' | 'staff'; children: ReactNode }

export default function RequireRole({ role, children }: Props) {
  const { session } = useAuth()
  if (!session) return <Navigate to="/login" replace />
  if (session.role !== role) {
    return (
      <Navigate to={session.role === 'owner' ? '/owner' : '/staff'} replace />
    )
  }
  return <>{children}</>
}