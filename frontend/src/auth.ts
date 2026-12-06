import { createContext, useContext } from 'react'
import type { Session } from './session'

export type AuthValue = {
  session: Session | null
  login: (email: string, password: string) => Promise<void>
  setupOwner: (name: string, email: string, password: string) => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthValue | null>(null)

export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}