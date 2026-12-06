import { useEffect, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { api } from './api'
import { useAuth } from './auth'
import Layout from './Layout'
import PasswordInput from './PasswordInput'

export default function LoginPage() {
  const { session, login, setupOwner, logout } = useAuth()
  const navigate = useNavigate()
  const [setupNeeded, setSetupNeeded] = useState<boolean | null>(null)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [justLoggedIn, setJustLoggedIn] = useState(false)

  useEffect(() => {
    api<{ setup_needed: boolean }>('/auth/setup-needed')
      .then((d) => setSetupNeeded(d.setup_needed))
      .catch(() => setError('Cannot reach the server. Is the backend running?'))
  }, [])

  if (session) {
    const home = session.role === 'owner' ? '/owner' : '/staff'
    if (justLoggedIn) return <Navigate to={home} replace />
    return (
      <Layout
        badge="🔐 Already logged in"
        subtitle={`You are logged in as ${session.name} (${session.role}).`}
        narrow
      >
        <section className="panel">
          <h2>Want to use a different account?</h2>
          <p className="panel-sub">
            Log out first, then log in with the other email.
          </p>
          <div className="row">
            <button
              type="button"
              className="primary"
              onClick={() => navigate(home)}
            >
              Go to my page
            </button>
            <button type="button" onClick={logout}>
              Log out and switch account
            </button>
          </div>
        </section>
      </Layout>
    )
  }

  const submit = async () => {
    setBusy(true)
    setJustLoggedIn(true)
    try {
      if (setupNeeded) await setupOwner(name, email, password)
      else await login(email, password)
      setError('')
    } catch (e) {
      setJustLoggedIn(false)
      setError(e instanceof Error ? e.message : 'Something went wrong')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Layout
      badge="🔐 Staff and owner"
      subtitle="Log in to manage orders and your restaurant."
      narrow
    >
      <section className="panel">
        <h2>{setupNeeded ? 'Set up your restaurant' : 'Login'}</h2>
        <p className="panel-sub">
          {setupNeeded
            ? 'Create the owner account. This only happens once.'
            : 'Use the email and password your owner gave you.'}
        </p>
        {setupNeeded && (
          <label className="custom">
            Your name
            <input value={name} onChange={(e) => setName(e.target.value)} />
          </label>
        )}
        <label className="custom">
          Email
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label className="custom">
          Password
          <PasswordInput
            value={password}
            onChange={setPassword}
            autoComplete={setupNeeded ? 'new-password' : 'current-password'}
            onEnter={submit}
          />
        </label>
        {error && <p className="error">{error}</p>}
        <button
          type="button"
          className="primary"
          disabled={busy || setupNeeded === null}
          onClick={submit}
        >
          {setupNeeded ? 'Create owner account' : 'Log in'}
        </button>
        <p className="hint">
          <Link to="/">← Back to the menu</Link>
        </p>
        {!setupNeeded && (
          <p className="hint">
            Forgot your password? Staff: ask the owner to reset it. Owner: use
            the recovery script on the server computer.
          </p>
        )}
      </section>
    </Layout>
  )
}