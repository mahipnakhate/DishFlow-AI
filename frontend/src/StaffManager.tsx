import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import PasswordInput from './PasswordInput'

type Staff = { id: number; name: string; email: string; is_active: boolean }

const messageOf = (e: unknown) =>
  e instanceof Error ? e.message : 'Something went wrong'

export default function StaffManager() {
  const [staff, setStaff] = useState<Staff[]>([])
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [resetId, setResetId] = useState<number | null>(null)
  const [newPassword, setNewPassword] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(() => {
    api<Staff[]>('/staff')
      .then(setStaff)
      .catch((e) => setError(messageOf(e)))
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const create = async () => {
    try {
      await api('/staff', {
        method: 'POST',
        body: JSON.stringify({ name, email, password }),
      })
      setName('')
      setEmail('')
      setPassword('')
      setError('')
      setNotice('')
      load()
    } catch (e) {
      setError(messageOf(e))
    }
  }

  const remove = async (id: number) => {
    if (!window.confirm('Remove this staff account?')) return
    try {
      await api(`/staff/${id}`, { method: 'DELETE' })
      setError('')
      setNotice('')
      load()
    } catch (e) {
      setError(messageOf(e))
    }
  }

  const resetPassword = async (id: number) => {
    try {
      await api(`/staff/${id}/password`, {
        method: 'PUT',
        body: JSON.stringify({ password: newPassword }),
      })
      setResetId(null)
      setNewPassword('')
      setError('')
      setNotice('Password updated. Tell the staff member their new password.')
    } catch (e) {
      setError(messageOf(e))
    }
  }

  return (
    <section className="panel">
      <h2>Staff accounts</h2>
      <p className="panel-sub">
        Staff log in at /login with these details. Passwords need at least 8
        characters.
      </p>
      <label className="custom">
        Name
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label className="custom">
        Email
        <input
          type="email"
          autoComplete="off"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </label>
      <label className="custom">
        Password
        <PasswordInput
          value={password}
          onChange={setPassword}
          autoComplete="new-password"
        />
      </label>
      {error && <p className="error">{error}</p>}
      {notice && <p className="success">{notice}</p>}
      <button type="button" className="primary" onClick={create}>
        Add staff member
      </button>
      <ul className="list">
        {staff.map((s) => (
          <li key={s.id}>
            <span>
              <strong>{s.name}</strong> <em>{s.email}</em>
            </span>
            <span className="row">
              <button
                type="button"
                onClick={() => {
                  setResetId(resetId === s.id ? null : s.id)
                  setNewPassword('')
                }}
              >
                Reset password
              </button>
              <button type="button" onClick={() => remove(s.id)}>
                Remove
              </button>
            </span>
            {resetId === s.id && (
              <div className="reset-box">
                <PasswordInput
                  value={newPassword}
                  onChange={setNewPassword}
                  autoComplete="new-password"
                  onEnter={() => resetPassword(s.id)}
                />
                <button
                  type="button"
                  className="primary"
                  onClick={() => resetPassword(s.id)}
                >
                  Save
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}