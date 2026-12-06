import { useCallback, useEffect, useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { api } from './api'

type Table = { id: number; label: string; token: string; is_active: boolean }

const messageOf = (e: unknown) =>
  e instanceof Error ? e.message : 'Something went wrong'

const linkFor = (t: Table) => `${window.location.origin}/t/${t.token}`

export default function TableManager() {
  const [tables, setTables] = useState<Table[]>([])
  const [label, setLabel] = useState('')
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<Table[]>('/tables')
      .then(setTables)
      .catch((e) => setError(messageOf(e)))
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const add = async () => {
    try {
      await api('/tables', { method: 'POST', body: JSON.stringify({ label }) })
      setLabel('')
      setError('')
      load()
    } catch (e) {
      setError(messageOf(e))
    }
  }

  const newCode = async (id: number) => {
    if (
      !window.confirm(
        'Create a new QR code? The old printed code will stop working.',
      )
    )
      return
    try {
      await api(`/tables/${id}/new-code`, { method: 'POST' })
      setError('')
      load()
    } catch (e) {
      setError(messageOf(e))
    }
  }

  const remove = async (id: number) => {
    if (!window.confirm('Delete this table and its QR code?')) return
    try {
      await api(`/tables/${id}`, { method: 'DELETE' })
      setError('')
      load()
    } catch (e) {
      setError(messageOf(e))
    }
  }

  return (
    <section className="panel">
      <h2>Tables and QR codes</h2>
      <p className="panel-sub">
        Add a table, print its QR code and stick it on the table. Customers
        scan it to open the menu for that table.
      </p>
      <label className="custom no-print">
        Table name
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') add()
          }}
          placeholder="e.g. Table 1"
        />
      </label>
      {error && <p className="error no-print">{error}</p>}
      <div className="row no-print">
        <button type="button" className="primary" onClick={add}>
          Add table
        </button>
        {tables.length > 0 && (
          <button type="button" onClick={() => window.print()}>
            Print all QR codes
          </button>
        )}
      </div>
      {tables.length === 0 && (
        <p className="hint no-print">No tables yet. Add your first one above.</p>
      )}
      <div className="qr-sheet">
        {tables.map((t) => (
          <div className="qr-card" key={t.id}>
            <p className="qr-brand">DishFlow</p>
            <h3>{t.label}</h3>
            <div className="qr-box">
              <QRCodeSVG value={linkFor(t)} size={150} />
            </div>
            <p className="qr-note">Scan to see the menu</p>
            <a
              className="qr-link no-print"
              href={linkFor(t)}
              target="_blank"
              rel="noreferrer"
            >
              Open link
            </a>
            <div className="row no-print">
              <button type="button" onClick={() => newCode(t.id)}>
                New QR code
              </button>
              <button type="button" onClick={() => remove(t.id)}>
                Delete
              </button>
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}