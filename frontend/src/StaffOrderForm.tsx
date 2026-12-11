import { useEffect, useMemo, useState } from 'react'
import { api } from './api'
import type { Allergen } from './api'

type Table = { id: number; label: string }

type Dish = {
  dish_id: number
  name: string
  price: number
  status: 'safe' | 'modifiable' | 'not_suitable' | 'unknown'
  modifications: string[]
  blocked_by: string[]
}

type MenuCheck = { dishes: Dish[]; unverified_items: string[] }

const STATUS_LABEL: Record<Dish['status'], string> = {
  safe: 'Safe',
  modifiable: 'Can be modified',
  not_suitable: 'Not suitable',
  unknown: 'No ingredient data',
}

const messageOf = (e: unknown) =>
  e instanceof TypeError
    ? 'Cannot reach the server. Is the backend running?'
    : e instanceof Error
      ? e.message
      : 'Something went wrong'

export default function StaffOrderForm({ onPlaced }: { onPlaced: () => void }) {
  const [tables, setTables] = useState<Table[]>([])
  const [allergens, setAllergens] = useState<Allergen[]>([])
  const [tableId, setTableId] = useState<number | ''>('')
  const [selected, setSelected] = useState<number[]>([])
  const [customText, setCustomText] = useState('')
  const [result, setResult] = useState<MenuCheck | null>(null)
  const [cart, setCart] = useState<Record<number, number>>({})
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  const customItems = useMemo(
    () =>
      customText
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    [customText],
  )
  const hasProfile = selected.length > 0 || customItems.length > 0

  useEffect(() => {
    Promise.all([
      api<Table[]>('/order-tables'),
      api<Allergen[]>('/allergens'),
    ])
      .then(([t, a]) => {
        setTables(t)
        setAllergens(a)
      })
      .catch((e) => setError(messageOf(e)))
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => {
      api<MenuCheck>('/menu/check', {
        method: 'POST',
        body: JSON.stringify({ allergen_ids: selected, custom_items: customItems }),
      })
        .then(setResult)
        .catch((e) => setError(messageOf(e)))
    }, 300)
    return () => clearTimeout(timer)
  }, [selected, customItems])

  const dishes = result?.dishes ?? []

  const canAdd = (d: Dish) =>
    d.status === 'safe' ||
    d.status === 'modifiable' ||
    (d.status === 'unknown' && !hasProfile)

  const lines = Object.entries(cart)
    .map(([id, qty]) => ({
      dish: dishes.find((d) => d.dish_id === Number(id)),
      qty,
    }))
    .filter((l): l is { dish: Dish; qty: number } => l.dish !== undefined)
  const problems = lines.filter((l) => !canAdd(l.dish))
  const total = lines.reduce((s, l) => s + l.dish.price * l.qty, 0)

  const toggle = (id: number) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )

  const change = (id: number, delta: number) => {
    setNotice('')
    setCart((prev) => {
      const next = { ...prev }
      const qty = (next[id] ?? 0) + delta
      if (qty <= 0) delete next[id]
      else next[id] = Math.min(qty, 20)
      return next
    })
  }

  const place = async () => {
    if (tableId === '') {
      setError('Choose a table first')
      return
    }
    if (lines.length === 0) {
      setError('Add at least one dish')
      return
    }
    setBusy(true)
    try {
      await api(`/orders/for-table/${tableId}`, {
        method: 'POST',
        body: JSON.stringify({
          items: lines.map((l) => ({ dish_id: l.dish.dish_id, quantity: l.qty })),
          allergen_ids: selected,
          custom_items: customItems,
        }),
      })
      setCart({})
      setSelected([])
      setCustomText('')
      setError('')
      setNotice('Order placed. It is now in the New list.')
      onPlaced()
    } catch (e) {
      setError(messageOf(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel">
      <h2>Take an order for a table</h2>
      <p className="panel-sub">
        Ask the guest about allergies first. Orders you place here go straight
        to the kitchen.
      </p>

      <label className="custom">
        Table
        <select
          className="plain-select"
          value={tableId}
          onChange={(e) =>
            setTableId(e.target.value === '' ? '' : Number(e.target.value))
          }
        >
          <option value="">Choose a table…</option>
          {tables.map((t) => (
            <option key={t.id} value={t.id}>
              {t.label}
            </option>
          ))}
        </select>
      </label>

      <h3>Guest allergies</h3>
      <div className="chips">
        {allergens.map((a) => (
          <button
            type="button"
            key={a.id}
            className={selected.includes(a.id) ? 'chip chip-on' : 'chip'}
            onClick={() => toggle(a.id)}
          >
            {selected.includes(a.id) ? '✓ ' : ''}
            {a.name}
          </button>
        ))}
      </div>
      <label className="custom">
        Anything else? (separate with commas)
        <input
          value={customText}
          onChange={(e) => setCustomText(e.target.value)}
          placeholder="e.g. brinjal"
        />
      </label>
      {result && result.unverified_items.length > 0 && (
        <p className="warning">
          Cannot verify: {result.unverified_items.join(', ')}. Tell the guest
          and check with the kitchen.
        </p>
      )}

      <h3>Dishes</h3>
      <ul className="dish-rows">
        {dishes.map((d) => {
          const qty = cart[d.dish_id] ?? 0
          return (
            <li key={d.dish_id} className={`dish-row row-${d.status}`}>
              <span>
                <strong>{d.name}</strong> ₹{d.price}
                <br />
                <small>
                  {STATUS_LABEL[d.status]}
                  {d.modifications.length > 0 && ` · ${d.modifications.join(', ')}`}
                  {d.blocked_by.length > 0 && ` · contains ${d.blocked_by.join(', ')}`}
                </small>
              </span>
              {canAdd(d) ? (
                <span className="stepper small">
                  <button type="button" onClick={() => change(d.dish_id, -1)}>
                    −
                  </button>
                  <span>{qty}</span>
                  <button type="button" onClick={() => change(d.dish_id, 1)}>
                    +
                  </button>
                </span>
              ) : (
                <small>Cannot be ordered</small>
              )}
            </li>
          )
        })}
      </ul>

      {problems.length > 0 && (
        <p className="error">
          These dishes no longer fit the allergies, remove them:{' '}
          {problems.map((p) => p.dish.name).join(', ')}.
        </p>
      )}
      {error && <p className="error">{error}</p>}
      {notice && <p className="success">{notice}</p>}

      <div className="order-foot">
        <strong>Total ₹{total}</strong>
        <button
          type="button"
          className="primary"
          disabled={busy || problems.length > 0}
          onClick={place}
        >
          {busy ? 'Placing…' : 'Place order'}
        </button>
      </div>
    </section>
  )
}