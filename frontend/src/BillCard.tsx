import { useCallback, useEffect, useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { api } from './api'
import type { Bill } from './paymentTypes'
import FeedbackForm from './FeedbackForm'

const messageOf = (e: unknown) =>
  e instanceof TypeError
    ? 'Cannot reach the server. Please try again.'
    : e instanceof Error
      ? e.message
      : 'Something went wrong'

export default function BillCard({ tableToken }: { tableToken: string }) {
  const [bill, setBill] = useState<Bill | null>(null)
  const [last4, setLast4] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const base = `/public/table/${encodeURIComponent(tableToken)}`

  const load = useCallback(() => {
    api<Bill>(`${base}/bill`)
      .then(setBill)
      .catch(() => {
        // keep the last bill, the next refresh will try again
      })
  }, [base])

  useEffect(() => {
    load()
    const id = setInterval(load, 5000)
    return () => clearInterval(id)
  }, [load])

  const claim = async () => {
    setBusy(true)
    try {
      await api(`${base}/pay-claim`, {
        method: 'POST',
        body: JSON.stringify({ txn_last4: last4.trim() || null }),
      })
      setError('')
      setLast4('')
      load()
    } catch (e) {
      setError(messageOf(e))
    } finally {
      setBusy(false)
    }
  }

  if (!bill) return null

  if (bill.total <= 0 && bill.payment?.status === 'confirmed') {
    return (
      <section className="panel bill-card">
        <h2>Payment confirmed ✅</h2>
        <p className="panel-sub">
          Thank you! ₹{bill.payment.amount} was received at {bill.table_label}.
        </p>
        <FeedbackForm tableToken={tableToken} />
      </section>
    )
  }

  if (bill.total <= 0) return null

  const claimed = bill.payment?.status === 'claimed'
  const rejected = bill.payment?.status === 'rejected'

  return (
    <section className="panel bill-card">
      <h2>Your bill · {bill.table_label}</h2>
      <ul className="order-items">
        {bill.lines.map((l) => (
          <li key={`${l.dish_name}-${l.amount}`}>
            <span>
              {l.quantity} × {l.dish_name}
            </span>
            <span>₹{l.amount}</span>
          </li>
        ))}
      </ul>
      <div className="order-foot">
        <strong>Total ₹{bill.total}</strong>
      </div>

      {!bill.can_pay && bill.wait_reason && (
        <p className="warning">{bill.wait_reason} You can pay once everything is served.</p>
      )}

      {bill.can_pay && claimed && (
        <p className="warning">
          ⏳ Waiting for staff to confirm your payment of ₹{bill.payment?.amount}.
          Please stay at your table.
        </p>
      )}

      {bill.can_pay && rejected && (
        <p className="error">
          We could not find your payment. Please speak to a member of staff.
        </p>
      )}

      {bill.can_pay && !claimed && (
        <>
          {bill.upi ? (
            <div className="pay-box">
              <div className="qr-box">
                <QRCodeSVG value={bill.upi.uri} size={170} />
              </div>
              <div>
                <p className="panel-sub">
                  Scan with any UPI app. Check that it shows{' '}
                  <strong>{bill.upi.payee_name}</strong> and ₹{bill.total}
                  before you pay.
                </p>
                <a className="pay-link" href={bill.upi.uri}>
                  Open my UPI app
                </a>
              </div>
            </div>
          ) : (
            <p className="hint">
              Online payment is not set up here. Please pay a member of staff.
            </p>
          )}

          {bill.upi && (
            <>
              <label className="custom">
                Last 4 digits of your UPI transaction ID (optional, helps staff)
                <input
                  value={last4}
                  inputMode="numeric"
                  maxLength={4}
                  onChange={(e) => setLast4(e.target.value.replace(/\D/g, ''))}
                />
              </label>
              {error && <p className="error">{error}</p>}
              <button
                type="button"
                className="primary"
                disabled={busy}
                onClick={claim}
              >
                {busy ? 'Sending…' : 'I have paid'}
              </button>
              <p className="hint">
                Your payment counts only after staff confirm it. Prefer cash?
                Tell your server.
              </p>
            </>
          )}
        </>
      )}
    </section>
  )
}