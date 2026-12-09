import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from './api'
import CustomerPage from './CustomerPage'
import Layout from './Layout'

type State =
  | { kind: 'loading' }
  | { kind: 'ok'; label: string }
  | { kind: 'invalid' }
  | { kind: 'offline' }

export default function TableMenu() {
  const { token = '' } = useParams()
  const [state, setState] = useState<State>({ kind: 'loading' })

  useEffect(() => {
    api<{ label: string }>(`/public/table/${encodeURIComponent(token)}`)
      .then((t) => setState({ kind: 'ok', label: t.label }))
      .catch((e) => {
        if (e instanceof TypeError) setState({ kind: 'offline' })
        else setState({ kind: 'invalid' })
      })
  }, [token])

  if (state.kind === 'invalid' || state.kind === 'offline') {
    return (
      <Layout badge="🍽️ Menu" subtitle="We could not open this table.">
        <section className="panel">
          <h2>
            {state.kind === 'invalid'
              ? 'This QR code is not valid'
              : 'Cannot reach the server'}
          </h2>
          <p className="panel-sub">
            {state.kind === 'invalid'
              ? 'Please ask a member of staff for help.'
              : 'Please check your connection and try again.'}
          </p>
        </section>
      </Layout>
    )
  }

  if (state.kind === 'loading') {
    return (
      <Layout badge="🍽️ Menu" subtitle="Opening your table…">
        <p className="empty">Loading…</p>
      </Layout>
    )
  }

  return (
    <Layout
      badge={`🍽️ ${state.label}`}
      subtitle={`Welcome! You are at ${state.label}. Tell us your allergies and we check every dish.`}
    >
      <CustomerPage tableToken={token} />
    </Layout>
  )
}