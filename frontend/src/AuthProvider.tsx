import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { api } from './api'
import { AuthContext } from './auth'
import { loadSession, saveSession } from './session'
import type { Session } from './session'

type TokenOut = { access_token: string; role: string; name: string }

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(loadSession)

  const finish = useCallback((data: TokenOut) => {
    const next: Session = {
      token: data.access_token,
      role: data.role as Session['role'],
      name: data.name,
    }
    saveSession(next)
    setSession(next)
  }, [])

  const login = useCallback(
    async (email: string, password: string) => {
      const data = await api<TokenOut>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      finish(data)
    },
    [finish],
  )

  const setupOwner = useCallback(
    async (name: string, email: string, password: string) => {
      const data = await api<TokenOut>('/auth/setup', {
        method: 'POST',
        body: JSON.stringify({ name, email, password }),
      })
      finish(data)
    },
    [finish],
  )

  const logout = useCallback(() => {
    saveSession(null)
    setSession(null)
  }, [])

  useEffect(() => {
    window.addEventListener('dishflow:unauthorized', logout)
    return () => window.removeEventListener('dishflow:unauthorized', logout)
  }, [logout])

  const value = useMemo(
    () => ({ session, login, setupOwner, logout }),
    [session, login, setupOwner, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}