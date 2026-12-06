import { useState } from 'react'
import { api } from './api'
import type { Dish, Ingredient } from './api'

type Row = {
  ingredientId: number | ''
  isRemovable: boolean
  substituteId: number | ''
}

type Props = {
  ingredients: Ingredient[]
  dishes: Dish[]
  onChange: () => void
}

const emptyRow = (): Row => ({
  ingredientId: '',
  isRemovable: false,
  substituteId: '',
})

export default function DishManager({ ingredients, dishes, onChange }: Props) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [price, setPrice] = useState('')
  const [imageUrl, setImageUrl] = useState('')
  const [rows, setRows] = useState<Row[]>([emptyRow()])
  const [editingId, setEditingId] = useState<number | null>(null)
  const [error, setError] = useState('')

  const reset = () => {
    setName('')
    setDescription('')
    setPrice('')
    setImageUrl('')
    setRows([emptyRow()])
    setEditingId(null)
  }

  const updateRow = (index: number, change: Partial<Row>) =>
    setRows((prev) =>
      prev.map((r, i) => (i === index ? { ...r, ...change } : r)),
    )

  const save = async () => {
    const chosen = rows.filter((r) => r.ingredientId !== '')
    if (chosen.length !== rows.length) {
      setError('Choose an ingredient in every row, or remove the empty row')
      return
    }
    const numericPrice = Number(price)
    if (!name.trim()) {
      setError('Dish name is required')
      return
    }
    if (price.trim() === '' || Number.isNaN(numericPrice) || numericPrice < 0) {
      setError('Enter a valid price')
      return
    }
    if (chosen.length === 0) {
      setError('Add at least one ingredient')
      return
    }
    const ids = chosen.map((r) => r.ingredientId)
    if (new Set(ids).size !== ids.length) {
      setError('Each ingredient can be added only once')
      return
    }
    const image = imageUrl.trim()
    if (
      image &&
      !image.startsWith('/') &&
      !image.startsWith('http://') &&
      !image.startsWith('https://')
    ) {
      setError('Image must be a web link (https://...) or start with /images/')
      return
    }
    try {
      const body = JSON.stringify({
        name,
        description: description.trim() || null,
        image_url: image || null,
        price: numericPrice,
        ingredients: chosen.map((r) => ({
          ingredient_id: r.ingredientId,
          is_removable: r.isRemovable,
          substitute_id: r.substituteId === '' ? null : r.substituteId,
        })),
      })
      if (editingId === null) {
        await api('/dishes', { method: 'POST', body })
      } else {
        await api(`/dishes/${editingId}`, { method: 'PUT', body })
      }
      reset()
      setError('')
      onChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong')
    }
  }

  const startEdit = (dish: Dish) => {
    setEditingId(dish.id)
    setName(dish.name)
    setDescription(dish.description ?? '')
    setPrice(String(dish.price))
    setImageUrl(dish.image_url ?? '')
    setRows(
      dish.ingredients.map((di) => ({
        ingredientId: di.ingredient.id,
        isRemovable: di.is_removable,
        substituteId: di.substitute?.id ?? '',
      })),
    )
  }

  const remove = async (id: number) => {
    if (!window.confirm('Delete this dish?')) return
    try {
      await api(`/dishes/${id}`, { method: 'DELETE' })
      setError('')
      onChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong')
    }
  }

  return (
    <section className="panel">
      <h2>Dishes</h2>
      <label className="custom">
        Dish name
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label className="custom">
        Description (optional)
        <input
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </label>
      <label className="custom">
        Price (₹)
        <input
          value={price}
          onChange={(e) => setPrice(e.target.value)}
          inputMode="decimal"
        />
      </label>

      <label className="custom">
        Image (optional): a web link, or /images/filename.jpg
        <input
          value={imageUrl}
          onChange={(e) => setImageUrl(e.target.value)}
          placeholder="/images/paneer-butter-masala.jpg"
        />
      </label>

      <h3>Ingredients in this dish</h3>
      <p className="hint">
        Tick "Can be removed" only for things a customer can safely have left
        out, like onion or a garnish. Leave it off for main ingredients.
      </p>
      {rows.map((row, i) => (
        <div className="ing-row" key={i}>
          <select
            value={row.ingredientId}
            onChange={(e) =>
              updateRow(i, {
                ingredientId: e.target.value === '' ? '' : Number(e.target.value),
              })
            }
          >
            <option value="">Choose ingredient…</option>
            {ingredients.map((ing) => (
              <option key={ing.id} value={ing.id}>
                {ing.name}
              </option>
            ))}
          </select>
          <label className="inline">
            <input
              type="checkbox"
              checked={row.isRemovable}
              onChange={(e) => updateRow(i, { isRemovable: e.target.checked })}
            />
            Can be removed
          </label>
          <select
            value={row.substituteId}
            onChange={(e) =>
              updateRow(i, {
                substituteId: e.target.value === '' ? '' : Number(e.target.value),
              })
            }
          >
            <option value="">No substitute</option>
            {ingredients
              .filter((ing) => ing.id !== row.ingredientId)
              .map((ing) => (
                <option key={ing.id} value={ing.id}>
                  {ing.name}
                </option>
              ))}
          </select>
          <button
            type="button"
            onClick={() => setRows((prev) => prev.filter((_, idx) => idx !== i))}
          >
            Remove row
          </button>
        </div>
      ))}
      <button type="button" onClick={() => setRows((prev) => [...prev, emptyRow()])}>
        + Add ingredient
      </button>

      {error && <p className="error">{error}</p>}
      <div className="row" style={{ marginTop: 12 }}>
        <button type="button" className="primary" onClick={save}>
          {editingId === null ? 'Add dish' : 'Save changes'}
        </button>
        {editingId !== null && (
          <button type="button" onClick={reset}>
            Cancel
          </button>
        )}
      </div>

      <ul className="list">
        {dishes.map((d) => (
          <li key={d.id}>
            <span>
              <strong>{d.name}</strong> ₹{d.price}
              <br />
              <em>
                {d.ingredients
                  .map(
                    (di) =>
                      di.ingredient.name + (di.is_removable ? ' (removable)' : ''),
                  )
                  .join(', ')}
              </em>
            </span>
            <span className="row">
              <button type="button" onClick={() => startEdit(d)}>
                Edit
              </button>
              <button type="button" onClick={() => remove(d.id)}>
                Delete
              </button>
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}