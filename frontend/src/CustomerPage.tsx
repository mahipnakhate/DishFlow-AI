import { useEffect, useMemo, useState } from 'react'
import { api } from './api'
import type { Allergen } from './api'
import { CUSTOMER_STATUS_LABEL, orderTime } from './orderTypes'
import type { OrderOut } from './orderTypes'
import SafetyNotice from './SafetyNotice'
import BillCard from './BillCard'
import NoteParser from './NoteParser'
import AssistantChat from './AssistantChat'

type IngredientInfo = {
  name: string
  allergens: string[]
  flagged: boolean
  removable: boolean
}

type DishCheck = {
  dish_id: number
  name: string
  description: string | null
  image_url: string | null
  price: number
  status: 'safe' | 'modifiable' | 'not_suitable' | 'unknown'
  modifications: string[]
  blocked_by: string[]
  ingredients: IngredientInfo[]
}

type MenuCheck = { dishes: DishCheck[]; unverified_items: string[] }

const STATUS_LABEL: Record<DishCheck['status'], string> = {
  safe: '✓ Safe for you',
  modifiable: 'Can be modified',
  not_suitable: 'Not suitable',
  unknown: 'Ask staff',
}

const ORDER: Record<DishCheck['status'], number> = {
  safe: 0,
  modifiable: 1,
  unknown: 2,
  not_suitable: 3,
}

const messageOf = (e: unknown) =>
  e instanceof TypeError
    ? 'Cannot reach the server. Please try again.'
    : e instanceof Error
      ? e.message
      : 'Something went wrong'

type CardProps = {
  dish: DishCheck
  ordering: boolean
  canAdd: boolean
  qty: number
  onAdd: () => void
  onRemove: () => void
}

function DishCard({ dish, ordering, canAdd, qty, onAdd, onRemove }: CardProps) {
  const [broken, setBroken] = useState(false)
  const showImage = dish.image_url && !broken

  return (
    <article className={`card card-${dish.status}`}>
      <div className="card-media">
        {showImage ? (
          <img
            src={dish.image_url ?? ''}
            alt={dish.name}
            loading="lazy"
            onError={() => setBroken(true)}
          />
        ) : (
          <div className="card-placeholder" aria-hidden="true">
            🍛
          </div>
        )}
        <span className={`pill pill-${dish.status}`}>
          {STATUS_LABEL[dish.status]}
        </span>
        <span className="price">₹{dish.price}</span>
      </div>

      <div className="card-body">
        <h3>{dish.name}</h3>
        {dish.description && <p className="desc">{dish.description}</p>}

        {dish.modifications.length > 0 && (
          <div className="tags">
            {dish.modifications.map((m) => (
              <span className="tag tag-mod" key={m}>
                {m}
              </span>
            ))}
          </div>
        )}

        {dish.blocked_by.length > 0 && (
          <p className="blocked">Contains: {dish.blocked_by.join(', ')}</p>
        )}

        {ordering && dish.status !== 'not_suitable' && (
          <div className="add-row">
            {!canAdd ? (
              <span className="hint">Ask staff to order this dish</span>
            ) : qty === 0 ? (
              <button type="button" className="add-btn" onClick={onAdd}>
                + Add
              </button>
            ) : (
              <div className="stepper">
                <button type="button" onClick={onRemove} aria-label="Remove one">
                  −
                </button>
                <span>{qty}</span>
                <button type="button" onClick={onAdd} aria-label="Add one">
                  +
                </button>
              </div>
            )}
          </div>
        )}

        {dish.ingredients.length > 0 && (
          <details className="inside">
            <summary>What&apos;s inside</summary>
            <ul>
              {dish.ingredients.map((ing) => (
                <li key={ing.name} className={ing.flagged ? 'flag' : ''}>
                  <span>
                    {ing.name}
                    {ing.removable ? ' (optional)' : ''}
                  </span>
                  {ing.allergens.length > 0 && (
                    <small>{ing.allergens.join(', ')}</small>
                  )}
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
    </article>
  )
}

export default function CustomerPage({ tableToken }: { tableToken?: string }) {
  const ordering = Boolean(tableToken)
  const [allergens, setAllergens] = useState<Allergen[]>([])
  const [selected, setSelected] = useState<number[]>([])
  const [customText, setCustomText] = useState('')
  const [hideBlocked, setHideBlocked] = useState(false)
  const [result, setResult] = useState<MenuCheck | null>(null)
  const [error, setError] = useState('')

  const [cart, setCart] = useState<Record<number, number>>({})
  const [placing, setPlacing] = useState(false)
  const [orderError, setOrderError] = useState('')
  const [notice, setNotice] = useState('')
  const [orders, setOrders] = useState<OrderOut[]>([])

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
    api<Allergen[]>('/allergens')
      .then(setAllergens)
      .catch(() => setError('Cannot reach the server. Is the backend running?'))
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => {
      api<MenuCheck>('/menu/check', {
        method: 'POST',
        body: JSON.stringify({ allergen_ids: selected, custom_items: customItems }),
      })
        .then((data) => {
          setResult(data)
          setError('')
        })
        .catch(() => setError('Cannot reach the server. Is the backend running?'))
    }, 300)
    return () => clearTimeout(timer)
  }, [selected, customItems])

  useEffect(() => {
    if (!tableToken) return
    const load = () =>
      api<OrderOut[]>(`/public/table/${encodeURIComponent(tableToken)}/orders`)
        .then(setOrders)
        .catch(() => {
          // keep showing the last orders, the next refresh will try again
        })
    load()
    const id = setInterval(load, 5000)
    return () => clearInterval(id)
  }, [tableToken])

  const toggle = (id: number) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )

  const applyNote = (ids: number[], items: string[]) => {
    setSelected((prev) => [...new Set([...prev, ...ids])])
    if (items.length > 0) {
      setCustomText((prev) => {
        const merged = prev.split(',').map((s) => s.trim()).filter(Boolean)
        for (const it of items) {
          if (!merged.some((m) => m.toLowerCase() === it.toLowerCase())) merged.push(it)
        }
        return merged.join(', ')
      })
    }
  }

  const dishes = result?.dishes ?? []
  const count = (s: DishCheck['status']) =>
    dishes.filter((d) => d.status === s).length
  const visible = (
    hideBlocked ? dishes.filter((d) => d.status !== 'not_suitable') : dishes
  )
    .slice()
    .sort((a, b) => ORDER[a.status] - ORDER[b.status])

  const canAdd = (d: DishCheck) =>
    d.status === 'safe' || d.status === 'modifiable'
      ? true
      : d.status === 'unknown' && !hasProfile

  const lines = Object.entries(cart)
    .map(([id, qty]) => ({
      dish: dishes.find((d) => d.dish_id === Number(id)),
      qty,
    }))
    .filter((l): l is { dish: DishCheck; qty: number } => l.dish !== undefined)
  const problems = lines.filter((l) => !canAdd(l.dish))
  const total = lines.reduce((sum, l) => sum + l.dish.price * l.qty, 0)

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
    if (!tableToken || lines.length === 0 || problems.length > 0) return
    setPlacing(true)
    try {
      await api(`/public/table/${encodeURIComponent(tableToken)}/orders`, {
        method: 'POST',
        body: JSON.stringify({
          items: lines.map((l) => ({ dish_id: l.dish.dish_id, quantity: l.qty })),
          allergen_ids: selected,
          custom_items: customItems,
        }),
      })
      setCart({})
      setOrderError('')
      setNotice('Order sent. A member of staff will confirm it shortly.')
      const fresh = await api<OrderOut[]>(
        `/public/table/${encodeURIComponent(tableToken)}/orders`,
      )
      setOrders(fresh)
    } catch (e) {
      setOrderError(messageOf(e))
    } finally {
      setPlacing(false)
    }
  }

  return (
    <>
      <SafetyNotice />
      <section className="panel">
        <h2>Your allergies</h2>
        <p className="panel-sub">
          Tap everything you cannot eat. We check every dish for you.
        </p>
        <NoteParser onApply={applyNote} />
        <div className="chips">
          {allergens.map((a) => (
            <button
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
            placeholder="e.g. brinjal, coriander"
          />
        </label>
      </section>
      <AssistantChat allergenIds={selected} customItems={customItems} />
      {error && <p className="error">{error}</p>}

      {result && result.unverified_items.length > 0 && (
        <p className="warning">
          We cannot verify: {result.unverified_items.join(', ')}. Please ask
          the staff.
        </p>
      )}

      {ordering && notice && <p className="success">{notice}</p>}

      {ordering && lines.length > 0 && (
        <section className="panel cart">
          <h2>Your order</h2>
          <ul className="order-items">
            {lines.map((l) => (
              <li key={l.dish.dish_id}>
                <span>
                  {l.qty} × {l.dish.name}
                  {l.dish.modifications.map((m) => (
                    <span className="mod-tag" key={m}>
                      {m.toUpperCase()}
                    </span>
                  ))}
                </span>
                <span className="row">
                  ₹{l.dish.price * l.qty}
                  <span className="stepper small">
                    <button type="button" onClick={() => change(l.dish.dish_id, -1)}>
                      −
                    </button>
                    <button type="button" onClick={() => change(l.dish.dish_id, 1)}>
                      +
                    </button>
                  </span>
                </span>
              </li>
            ))}
          </ul>
          {problems.length > 0 && (
            <p className="error">
              Your allergies changed, so these dishes can no longer be ordered:{' '}
              {problems.map((p) => p.dish.name).join(', ')}. Please remove them.
            </p>
          )}
          {orderError && <p className="error">{orderError}</p>}
          <div className="order-foot">
            <strong>Total ₹{total}</strong>
            <button
              type="button"
              className="primary"
              disabled={placing || problems.length > 0}
              onClick={place}
            >
              {placing ? 'Sending…' : 'Place order'}
            </button>
          </div>
          <p className="hint">
            Staff confirm your order before the kitchen starts. You pay at the
            end of your meal.
          </p>
        </section>
      )}

      {result && dishes.length > 0 && (
        <div className="summary">
          <div className="summary-stats">
            <span className="stat stat-safe">✓ {count('safe')} safe</span>
            <span className="stat stat-modifiable">
              {count('modifiable')} can be modified
            </span>
            <span className="stat stat-not_suitable">
              {count('not_suitable')} not suitable
            </span>
            {count('unknown') > 0 && (
              <span className="stat stat-unknown">
                {count('unknown')} ask staff
              </span>
            )}
          </div>
          <label className="toggle">
            <input
              type="checkbox"
              checked={hideBlocked}
              onChange={(e) => setHideBlocked(e.target.checked)}
            />
            Hide dishes that are not suitable
          </label>
        </div>
      )}

      {result && dishes.length === 0 && (
        <p className="empty">No dishes yet. Add some in the Owner view.</p>
      )}

      <section className="grid">
        {visible.map((d) => (
          <DishCard
            key={d.dish_id}
            dish={d}
            ordering={ordering}
            canAdd={canAdd(d)}
            qty={cart[d.dish_id] ?? 0}
            onAdd={() => change(d.dish_id, 1)}
            onRemove={() => change(d.dish_id, -1)}
          />
        ))}
      </section>

      {ordering && orders.length > 0 && (
        <section className="panel" style={{ marginTop: 22 }}>
          <h2>Your orders</h2>
          <ul className="list">
            {orders.map((o) => (
              <li key={o.id}>
                <span>
                  <strong>
                    Order #{o.id} · {orderTime(o.created_at)}
                  </strong>
                  <br />
                  <em>
                    {o.items.map((i) => `${i.quantity} × ${i.dish_name}`).join(', ')}
                  </em>
                </span>
                <span className={`order-status status-${o.status}`}>
                  {CUSTOMER_STATUS_LABEL[o.status]}
                </span>
              </li>
            ))}
          </ul>
          <p className="hint">This list updates by itself every few seconds.</p>
        </section>
      )}
      {ordering && tableToken && <BillCard tableToken={tableToken} />}
    </>
  )
}