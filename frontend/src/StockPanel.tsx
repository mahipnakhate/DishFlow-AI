import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { Dish } from './api'

type Status = 'out' | 'soon' | 'low' | 'ok' | 'unknown' | 'untracked'

type Row = {
  ingredient_id: number
  name: string
  unit: string | null
  counted_quantity: number | null
  counted_at: string | null
  remaining: number | null
  status: Status
  daily_avg: number | null
  days_until: number | null
  runout_date: string | null
  note: string | null
  recipe_dishes: number
}

type Stock = { rows: Row[]; has_demo: boolean }

type RecipeRow = {
  ingredient_id: number
  name: string
  unit: string | null
  quantity: number | null
}

type Recipe = { dish_name: string; rows: RecipeRow[] }

const UNITS = ['g', 'kg', 'ml', 'l', 'pcs']

const LABEL: Record<Status, string> = {
  out: 'Used up',
  soon: 'Running out soon',
  low: 'Low',
  ok: 'OK',
  unknown: 'Not enough data',
  untracked: 'Not tracked',
}

const messageOf = (e: unknown) =>
  e instanceof Error ? e.message : 'Something went wrong'

const dayText = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString([], {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  })

const num = (n: number) => String(Math.round(n * 10) / 10)

export default function StockPanel() {
  const [demo, setDemo] = useState(true)
  const [stock, setStock] = useState<Stock | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [ingId, setIngId] = useState<number | ''>('')
  const [qty, setQty] = useState('')
  const [unit, setUnit] = useState('g')

  const [dishes, setDishes] = useState<Dish[]>([])
  const [dishId, setDishId] = useState<number | ''>('')
  const [recipe, setRecipe] = useState<Recipe | null>(null)
  const [amounts, setAmounts] = useState<Record<number, string>>({})

  const load = useCallback(() => {
    api<Stock>(`/stock?demo=${demo}`)
      .then((s) => {
        setStock(s)
        setError('')
      })
      .catch((e) => setError(messageOf(e)))
  }, [demo])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    api<Dish[]>('/dishes')
      .then(setDishes)
      .catch(() => {
        // the dish list is only needed for the recipe form
      })
  }, [])

  const loadRecipe = (id: number) => {
    api<Recipe>(`/recipes/${id}`)
      .then((r) => {
        setRecipe(r)
        setAmounts(
          Object.fromEntries(
            r.rows.map((x) => [x.ingredient_id, x.quantity === null ? '' : String(x.quantity)]),
          ),
        )
        setError('')
      })
      .catch((e) => setError(messageOf(e)))
  }

  const pickIngredient = (value: string) => {
    const id = value === '' ? '' : Number(value)
    setIngId(id)
    const row = stock?.rows.find((r) => r.ingredient_id === id)
    setUnit(row?.unit ?? 'g')
    setQty(row?.counted_quantity != null ? String(row.counted_quantity) : '')
    setNotice('')
  }

  const saveCount = async () => {
    const value = Number(qty)
    if (ingId === '') {
      setError('Choose an ingredient')
      return
    }
    if (qty.trim() === '' || !Number.isFinite(value) || value < 0) {
      setError('Enter the amount you counted (0 or more)')
      return
    }
    try {
      await api(`/stock/${ingId}`, {
        method: 'PUT',
        body: JSON.stringify({ quantity: value, unit }),
      })
      setError('')
      setNotice('Stock count saved.')
      load()
      if (dishId !== '') loadRecipe(dishId)
    } catch (e) {
      setNotice('')
      setError(messageOf(e))
    }
  }

  const pickDish = (value: string) => {
    setNotice('')
    if (value === '') {
      setDishId('')
      setRecipe(null)
      return
    }
    const id = Number(value)
    setDishId(id)
    loadRecipe(id)
  }

  const saveRecipe = async () => {
    if (!recipe || dishId === '') return
    const items: { ingredient_id: number; quantity: number }[] = []
    for (const row of recipe.rows) {
      const text = (amounts[row.ingredient_id] ?? '').trim()
      if (text === '') continue
      const value = Number(text)
      if (!Number.isFinite(value) || value < 0) {
        setError(`Enter a valid amount for ${row.name}`)
        return
      }
      items.push({ ingredient_id: row.ingredient_id, quantity: value })
    }
    try {
      const saved = await api<Recipe>(`/recipes/${dishId}`, {
        method: 'PUT',
        body: JSON.stringify({ items }),
      })
      setRecipe(saved)
      setError('')
      setNotice('Recipe amounts saved.')
      load()
    } catch (e) {
      setNotice('')
      setError(messageOf(e))
    }
  }

  const rows = stock?.rows ?? []
  const tracked = rows.filter((r) => r.status !== 'untracked')
  const untracked = rows.filter((r) => r.status === 'untracked')
  const count = (s: Status) => tracked.filter((r) => r.status === s).length

  return (
    <section className="panel">
      <h2>Stock and low-stock alerts</h2>
      <p className="panel-sub">
        Count an ingredient, tell us how much one serving of each dish uses, and
        the page estimates when it will run out. These are estimates from your
        orders, not a live scale, so count again now and then.
      </p>
      <label className="toggle">
        <input
          type="checkbox"
          checked={demo}
          onChange={(e) => setDemo(e.target.checked)}
        />
        Include demo orders in the history
      </label>
      {stock?.has_demo && demo && (
        <p className="warning">
          The usage history includes <strong>demo orders</strong>. Your stock
          counts are never reduced by demo orders.
        </p>
      )}
      {error && <p className="error">{error}</p>}
      {notice && <p className="success">{notice}</p>}

      {tracked.length > 0 && (
        <div className="summary-stats">
          <span className="stat stat-not_suitable">
            {count('out') + count('soon')} out or running out soon
          </span>
          <span className="stat stat-modifiable">{count('low')} low</span>
          <span className="stat stat-safe">{count('ok')} ok</span>
          {count('unknown') > 0 && (
            <span className="stat stat-unknown">{count('unknown')} need data</span>
          )}
        </div>
      )}

      <ul className="stock-list">
        {tracked.map((r) => (
          <li key={r.ingredient_id} className={`stock-row stock-${r.status}`}>
            <span>
              <strong>{r.name}</strong>
              <br />
              <small>
                {r.remaining !== null && r.unit
                  ? `${num(r.remaining)} ${r.unit} left (estimate)`
                  : ''}
                {r.daily_avg !== null && r.unit
                  ? ` · about ${num(r.daily_avg)} ${r.unit} a day`
                  : ''}
                {r.runout_date && ['out', 'soon', 'low'].includes(r.status)
                  ? ` · runs out ${dayText(r.runout_date)}`
                  : ''}
              </small>
              {r.note && <small className="stock-note">{r.note}</small>}
            </span>
            <span className={`stock-badge badge-${r.status}`}>{LABEL[r.status]}</span>
          </li>
        ))}
      </ul>
      {stock && tracked.length === 0 && (
        <p className="hint">
          Nothing is tracked yet. Count an ingredient below to start.
        </p>
      )}
      {untracked.length > 0 && (
        <details className="inside">
          <summary>Not tracked yet ({untracked.length})</summary>
          <p className="hint">{untracked.map((r) => r.name).join(', ')}</p>
        </details>
      )}

      <h3>1. Count an ingredient</h3>
      <p className="hint">
        Weigh or count what is in the kitchen now. Saving a new count replaces
        the old one, and the estimate starts again from it.
      </p>
      <div className="form-row">
        <label className="custom">
          Ingredient
          <select
            className="plain-select"
            value={ingId}
            onChange={(e) => pickIngredient(e.target.value)}
          >
            <option value="">Choose…</option>
            {rows.map((r) => (
              <option key={r.ingredient_id} value={r.ingredient_id}>
                {r.name}
              </option>
            ))}
          </select>
        </label>
        <label className="custom">
          Amount
          <input
            value={qty}
            inputMode="decimal"
            onChange={(e) => setQty(e.target.value)}
          />
        </label>
        <label className="custom">
          Unit
          <select
            className="plain-select"
            value={unit}
            onChange={(e) => setUnit(e.target.value)}
          >
            {UNITS.map((u) => (
              <option key={u} value={u}>
                {u}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className="primary" onClick={saveCount}>
          Save count
        </button>
      </div>

      <h3>2. Amount used per serving</h3>
      <p className="hint">
        Choose a dish, then enter how much of each ingredient one serving uses,
        in the unit you counted it in. Leave a box empty if you do not track it.
      </p>
      <label className="custom">
        Dish
        <select
          className="plain-select"
          value={dishId}
          onChange={(e) => pickDish(e.target.value)}
        >
          <option value="">Choose…</option>
          {dishes.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
      </label>
      {recipe && (
        <>
          {recipe.rows.length === 0 && (
            <p className="hint">This dish has no ingredients yet.</p>
          )}
          {recipe.rows.map((row) => (
            <div className="recipe-row" key={row.ingredient_id}>
              <span>{row.name}</span>
              <input
                value={amounts[row.ingredient_id] ?? ''}
                inputMode="decimal"
                disabled={row.unit === null}
                placeholder={row.unit === null ? 'count it first' : 'per serving'}
                onChange={(e) =>
                  setAmounts((prev) => ({
                    ...prev,
                    [row.ingredient_id]: e.target.value,
                  }))
                }
              />
              <span>{row.unit ?? ''}</span>
            </div>
          ))}
          {recipe.rows.length > 0 && (
            <button type="button" className="primary" onClick={saveRecipe}>
              Save amounts for {recipe.dish_name}
            </button>
          )}
        </>
      )}
    </section>
  )
}