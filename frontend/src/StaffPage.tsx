import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { useAuth } from './auth'
import Layout from './Layout'
import LogoutButton from './LogoutButton'
import OrderCard from './OrderCard'
import type { OrderOut } from './orderTypes'

const messageOf = (e: unknown) =>
  e instanceof TypeError
    ? 'Cannot reach the server. Is the backend running?'
    : e instanceof Error
      ? e.message
      : 'Something went wrong'

export default function StaffPage() {
  const { session } = useAuth()
  const [orders, setOrders] = useState<OrderOut[]>([])
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<OrderOut[]>('/orders')
      .then((data) => {
        setOrders(data)
        setError('')
      })
      .catch((e) => setError(messageOf(e)))
  }, [])

  useEffect(() => {
    load()
    const id = setInterval(load, 5000)
    return () => clearInterval(id)
  }, [load])

  const act = async (id: number, action: 'accept' | 'reject') => {
    if (action === 'reject' && !window.confirm('Decline this order?')) return
    try {
      await api(`/orders/${id}/${action}`, { method: 'POST' })
      load()
    } catch (e) {
      setError(messageOf(e))
      load()
    }
  }

  const waiting = orders.filter((o) => o.status === 'pending_approval')
  const confirmed = orders.filter((o) => o.status !== 'pending_approval')
  const tables = [...new Set(confirmed.map((o) => o.table_label))].sort()

  return (
    <Layout
      badge="👩‍🍳 Staff"
      title="Kitchen and tables"
      subtitle={`Welcome, ${session?.name ?? ''} (staff)`}
      actions={<LogoutButton />}
    >
      {error && <p className="error">{error}</p>}

      <section className="panel">
        <h2>Waiting for confirmation ({waiting.length})</h2>
        <p className="panel-sub">
          Check that the table really placed this order, then accept it.
        </p>
        {waiting.length === 0 && <p className="hint">Nothing waiting.</p>}
        <div className="order-list">
          {waiting.map((o) => (
            <OrderCard
              key={o.id}
              order={o}
              actions={
                <span className="row">
                  <button type="button" className="primary" onClick={() => act(o.id, 'accept')}>
                    Accept
                  </button>
                  <button type="button" onClick={() => act(o.id, 'reject')}>
                    Decline
                  </button>
                </span>
              }
            />
          ))}
        </div>
      </section>

      <section className="panel">
        <h2>Confirmed orders by table</h2>
        {tables.length === 0 && <p className="hint">No confirmed orders yet.</p>}
        {tables.map((label) => (
          <div key={label} className="table-group">
            <h3>{label}</h3>
            <div className="order-list">
              {confirmed
                .filter((o) => o.table_label === label)
                .map((o) => (
                  <OrderCard
                    key={o.id}
                    order={o}
                    actions={<span className={`order-status status-${o.status}`}>{o.status}</span>}
                  />
                ))}
            </div>
          </div>
        ))}
      </section>
    </Layout>
  )
}