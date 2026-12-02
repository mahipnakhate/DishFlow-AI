import { useState } from 'react'
import { api } from './api'
import type { Allergen, Ingredient } from './api'

type Props = {
  allergens: Allergen[]
  ingredients: Ingredient[]
  onChange: () => void
}

export default function IngredientManager({
  allergens,
  ingredients,
  onChange,
}: Props) {
  const [name, setName] = useState('')
  const [allergenIds, setAllergenIds] = useState<number[]>([])
  const [editingId, setEditingId] = useState<number | null>(null)
  const [error, setError] = useState('')

  const reset = () => {
    setName('')
    setAllergenIds([])
    setEditingId(null)
  }

  const toggle = (id: number) =>
    setAllergenIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )

  const save = async () => {
    try {
      const body = JSON.stringify({ name, allergen_ids: allergenIds })
      if (editingId === null) {
        await api('/ingredients', { method: 'POST', body })
      } else {
        await api(`/ingredients/${editingId}`, { method: 'PUT', body })
      }
      reset()
      setError('')
      onChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong')
    }
  }

  const startEdit = (ing: Ingredient) => {
    setEditingId(ing.id)
    setName(ing.name)
    setAllergenIds(ing.allergens.map((a) => a.id))
  }

  const remove = async (id: number) => {
    if (!window.confirm('Delete this ingredient?')) return
    try {
      await api(`/ingredients/${id}`, { method: 'DELETE' })
      setError('')
      onChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong')
    }
  }

  return (
    <section className="panel">
      <h2>Ingredients</h2>
      <label className="custom">
        Ingredient name
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Paneer"
        />
      </label>
      <p className="hint">
        Tick every allergen this ingredient contains. Leave all unticked only
        if it contains none of them.
      </p>
      <div className="chips">
        {allergens.map((a) => (
          <button
            type="button"
            key={a.id}
            className={allergenIds.includes(a.id) ? 'chip chip-on' : 'chip'}
            onClick={() => toggle(a.id)}
          >
            {a.name}
          </button>
        ))}
      </div>
      {error && <p className="error">{error}</p>}
      <div className="row">
        <button type="button" className="primary" onClick={save}>
          {editingId === null ? 'Add ingredient' : 'Save changes'}
        </button>
        {editingId !== null && (
          <button type="button" onClick={reset}>
            Cancel
          </button>
        )}
      </div>
      <ul className="list">
        {ingredients.map((ing) => (
          <li key={ing.id}>
            <span>
              <strong>{ing.name}</strong>{' '}
              <em>
                {ing.allergens.length
                  ? ing.allergens.map((a) => a.name).join(', ')
                  : 'no allergens'}
              </em>
            </span>
            <span className="row">
              <button type="button" onClick={() => startEdit(ing)}>
                Edit
              </button>
              <button type="button" onClick={() => remove(ing.id)}>
                Delete
              </button>
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}