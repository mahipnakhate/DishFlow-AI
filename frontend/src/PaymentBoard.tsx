import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { orderTime } from './orderTypes'
import type { Board } from './paymentTypes'

const messageOf = (e: unknown) =>
  e instanceof TypeError
    ? 'Cannot reach the server. Is the backend running?'
    : e instanceof Error
      ? e.message
      : 'Something went wrong'

const STATE_LABEL = {
  free: 'Free',
  unpaid: 'Unpaid',
  claimed: 'Payment claimed',
  paid: 'Paid',
} as const

export default function PaymentBoard({ onChange }: { onChange: () => void }) {
  const [board, setBoard] = useState<Board | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<Board>('/payments/board')
      .then((b) => {
        setBoard(b)
        setError('')
      })
      .catch((e) => setError(messageOf(e)))
  }, [])

  useEffect(() => {
    load()
    const id = setInterval(load, 5000)
    return () => clearInterval(id)
  }, [load])

  const act = async (path: string, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return
    try {
      await api(path, { method: 'POST' })
      setError('')
    } catch (e) {
      setError(messageOf(e))
    }
    load()
    onChange()
  }

  if (!board) return error ? <p className="error">{error}</p> : null

  const claims = board.tables.filter((t) => t.state === 'claimed')

  return (
    <>
      {claims.length > 0 && (
        <div className="pay-popup" role="alert">
          {claims.map((t) => (
            <div className="pay-popup-card" key={t.table_id}>
              <strong>
                {t.label}: ₹{t.claimed_amount} claimed
              </strong>
              <p>
                Opened {t.claimed_at ? orderTime(t.claimed_at) : ''}
                {t.txn_last4 && ` · transaction ends ${t.txn_last4}`}
                <br />
                Check your phone or bank alert before you accept.
              </p>
              <div className="row">
                <button
                  type="button"
                  className="primary"
                  onClick={() =>
                    act(
                      `/payments/${t.payment_id}/confirm`,
                      `Did ₹${t.claimed_amount} reach your account for ${t.label}?`,
                    )
                  }
                >
                  Money received
                </button>
                <button
                  type="button"
                  onClick={() => act(`/payments/${t.payment_id}/reject`)}
                >
                  Not received
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <section className="panel">
        <h2>Table payments</h2>
        {error && <p className="error">{error}</p>}
        <div className="summary-stats">
          <span className="stat stat-not_suitable">{board.unpaid_count} unpaid</span>
          <span className="stat stat-modifiable">{board.claimed_count} claimed</span>
          <span className="stat stat-safe">{board.paid_count} paid</span>
        </div>
        <p className="hint">
          Still to collect: ₹{board.outstanding} · Collected today: ₹
          {board.collected_upi_today} by UPI, ₹{board.collected_cash_today} cash
        </p>
        <div className="pay-grid">
          {board.tables.map((t) => (
            <div className={`pay-table pay-${t.state}`} key={t.table_id}>
              <strong>{t.label}</strong>
              <span>{STATE_LABEL[t.state]}</span>
              {t.state === 'unpaid' && (
                <>
                  <span>₹{t.total}</span>
                  <button
                    type="button"
                    onClick={() =>
                      act(
                        `/payments/cash/${t.table_id}`,
                        `Mark ${t.label} as paid by cash (₹${t.total})?`,
                      )
                    }
                  >
                    Paid by cash
                  </button>
                </>
              )}
            </div>
          ))}
        </div>
      </section>
    </>
  )
}