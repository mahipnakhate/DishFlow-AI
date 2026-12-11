import { useEffect, useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { api } from './api'

type Settings = { upi_id: string | null; payee_name: string | null }

const messageOf = (e: unknown) =>
  e instanceof Error ? e.message : 'Something went wrong'

export default function PaymentSettings() {
  const [upiId, setUpiId] = useState('')
  const [name, setName] = useState('')
  const [saved, setSaved] = useState<Settings | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    api<Settings>('/settings/payment')
      .then((s) => {
        setSaved(s)
        setUpiId(s.upi_id ?? '')
        setName(s.payee_name ?? '')
      })
      .catch((e) => setError(messageOf(e)))
  }, [])

  const save = async () => {
    try {
      const s = await api<Settings>('/settings/payment', {
        method: 'PUT',
        body: JSON.stringify({ upi_id: upiId, payee_name: name }),
      })
      setSaved(s)
      setError('')
      setNotice('Saved. Now scan the test QR below with your own phone.')
    } catch (e) {
      setNotice('')
      setError(messageOf(e))
    }
  }

  const testUri =
    saved?.upi_id && saved.payee_name
      ? `upi://pay?pa=${encodeURIComponent(saved.upi_id).replace('%40', '@')}&pn=${encodeURIComponent(saved.payee_name)}&cu=INR`
      : null

  return (
    <section className="panel">
      <h2>Payment settings</h2>
      <p className="panel-sub">
        Customers pay straight to this UPI ID from their own UPI app. DishFlow
        never touches the money. Only the owner can change this.
      </p>
      <label className="custom">
        UPI ID
        <input
          value={upiId}
          onChange={(e) => setUpiId(e.target.value)}
          placeholder="e.g. myshop@okbank"
        />
      </label>
      <label className="custom">
        Shop name (shown to customers in their UPI app)
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      {error && <p className="error">{error}</p>}
      {notice && <p className="success">{notice}</p>}
      <button type="button" className="primary" onClick={save}>
        Save payment settings
      </button>

      {testUri && (
        <div className="test-qr">
          <div className="qr-box">
            <QRCodeSVG value={testUri} size={140} />
          </div>
          <p className="hint">
            <strong>Check before real use:</strong> scan this with your phone's
            UPI app. It must show your shop's name. If the name is wrong, the
            money would go to someone else, so fix the UPI ID first. Do not pay
            anything while testing.
          </p>
        </div>
      )}
    </section>
  )
}