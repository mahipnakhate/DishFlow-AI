import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { useAuth } from './auth'
import Layout from './Layout'
import LogoutButton from './LogoutButton'
import OrderCard from './OrderCard'
import type { OrderOut } from './orderTypes'
import StaffOrderForm from './StaffOrderForm'
import PaymentBoard from './PaymentBoard'

const messageOf = (e: unknown) =>
  e instanceof TypeError
    ? 'Cannot reach the server. Is the backend running?'
    : e instanceof Error
      ? e.message
      : 'Something went wrong'

const needsAck = (o: OrderOut) =>
  Boolean(o.allergy_note) || o.items.some((i) => i.has_allergy)

type Step = 'preparing' | 'ready' | 'served'

export default function StaffPage() {
  const { session } = useAuth()
  const [orders, setOrders] = useState<OrderOut[]>([])
  const [error, setError] = useState('')
  const [showForm, setShowForm] = useState(false)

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

  const call = async (path: string, body?: object) => {
    try {
      await api(path, {
        method: 'POST',
        body: body ? JSON.stringify(body) : undefined,
      })
      setError('')
    } catch (e) {
      setError(messageOf(e))
    }
    load()
  }

  const decide = (id: number, action: 'accept' | 'reject') => {
    if (action === 'reject' && !window.confirm('Decline this order?')) return
    call(`/orders/${id}/${action}`)
  }

  const move = (id: number, status: Step) =>
    call(`/orders/${id}/status`, { status })

  const by = (status: OrderOut['status']) =>
    orders.filter((o) => o.status === status)

  const waiting = by('pending_approval')

  const allergyBox = (o: OrderOut) => {
    if (!needsAck(o)) return null
    if (o.allergy_acknowledged_by) {
      return (
        <span className="ack-done">
          ✓ Allergy note read by {o.allergy_acknowledged_by}
        </span>
      )
    }
    return (
      <button
        type="button"
        className="ack-btn"
        onClick={() => call(`/orders/${o.id}/acknowledge-allergy`)}
      >
        ⚠ I have read the allergy note
      </button>
    )
  }

  const board: {
    title: string
    status: OrderOut['status']
    next?: { step: Step; label: string }
  }[] = [
    { title: 'New', status: 'new', next: { step: 'preparing', label: 'Start preparing' } },
    { title: 'Preparing', status: 'preparing', next: { step: 'ready', label: 'Mark ready' } },
    { title: 'Ready to serve', status: 'ready', next: { step: 'served', label: 'Mark served' } },
  ]

  const served = by('served')

  return (
    <Layout
      badge="👩‍🍳 Staff"
      title="Kitchen and tables"
      subtitle={`Welcome, ${session?.name ?? ''} (staff)`}
      actions={<LogoutButton />}
    >
      {error && <p className="error">{error}</p>}
      <div className="row" style={{ marginBottom: 16 }}>
        <button
          type="button"
          className="primary"
          onClick={() => setShowForm((v) => !v)}
        >
          {showForm ? 'Close' : '+ Take an order for a table'}
        </button>
      </div>
      {showForm && <StaffOrderForm onPlaced={load} />}
      <PaymentBoard onChange={load} />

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
                  <button type="button" className="primary" onClick={() => decide(o.id, 'accept')}>
                    Accept
                  </button>
                  <button type="button" onClick={() => decide(o.id, 'reject')}>
                    Decline
                  </button>
                </span>
              }
            />
          ))}
        </div>
      </section>

      {board.map((col) => {
        const list = by(col.status)
        return (
          <section className="panel" key={col.status}>
            <h2>
              {col.title} ({list.length})
            </h2>
            {list.length === 0 && <p className="hint">Nothing here.</p>}
            <div className="order-list">
              {list.map((o) => {
                const blocked =
                  col.status === 'new' && needsAck(o) && !o.allergy_acknowledged_by
                return (
                  <OrderCard
                    key={o.id}
                    order={o}
                    actions={
                      <span className="stack">
                        {col.status === 'new' && allergyBox(o)}
                        {col.status !== 'new' && needsAck(o) && o.allergy_acknowledged_by && (
                          <span className="ack-done">
                            ✓ Allergy note read by {o.allergy_acknowledged_by}
                          </span>
                        )}
                        {col.next && (
                          <button
                            type="button"
                            className="primary"
                            disabled={blocked}
                            onClick={() => move(o.id, col.next!.step)}
                          >
                            {col.next.label}
                          </button>
                        )}
                      </span>
                    }
                  />
                )
              })}
            </div>
          </section>
        )
      })}

      <section className="panel">
        <h2>Served, waiting for the bill ({served.length})</h2>
        {served.length === 0 && <p className="hint">Nothing here.</p>}
        <div className="order-list">
          {served.map((o) => (
            <OrderCard key={o.id} order={o} />
          ))}
        </div>
      </section>
    </Layout>
  )
}