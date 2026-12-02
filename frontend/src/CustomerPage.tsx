import { useEffect, useState } from 'react'
import { api } from './api'
import type { Allergen } from './api'

type DishCheck = {
  dish_id: number
  name: string
  price: number
  status: 'safe' | 'modifiable' | 'not_suitable' | 'unknown'
  modifications: string[]
  blocked_by: string[]
}

type MenuCheck = { dishes: DishCheck[]; unverified_items: string[] }

const STATUS_LABEL: Record<DishCheck['status'], string> = {
  safe: 'Safe for you',
  modifiable: 'Can be modified',
  not_suitable: 'Not suitable',
  unknown: 'Ask staff',
}

export default function CustomerPage() {
  const [allergens, setAllergens] = useState<Allergen[]>([])
  const [selected, setSelected] = useState<number[]>([])
  const [customText, setCustomText] = useState('')
  const [result, setResult] = useState<MenuCheck | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api<Allergen[]>('/allergens')
      .then(setAllergens)
      .catch(() => setError('Cannot reach the server. Is the backend running?'))
  }, [])

  useEffect(() => {
    const items = customText
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
    const timer = setTimeout(() => {
      api<MenuCheck>('/menu/check', {
        method: 'POST',
        body: JSON.stringify({ allergen_ids: selected, custom_items: items }),
      })
        .then((data) => {
          setResult(data)
          setError('')
        })
        .catch(() => setError('Cannot reach the server. Is the backend running?'))
    }, 300)
    return () => clearTimeout(timer)
  }, [selected, customText])

  const toggle = (id: number) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )

  return (
    <>
      <p className="subtitle">
        Tell us your allergies and we will check every dish.
      </p>

      <section className="panel">
        <h2>Your allergies</h2>
        <div className="chips">
          {allergens.map((a) => (
            <button
              key={a.id}
              className={selected.includes(a.id) ? 'chip chip-on' : 'chip'}
              onClick={() => toggle(a.id)}
            >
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

      {error && <p className="error">{error}</p>}

      {result && result.unverified_items.length > 0 && (
        <p className="warning">
          We cannot verify: {result.unverified_items.join(', ')}. Please ask
          the staff.
        </p>
      )}

      <section className="menu">
        {result?.dishes.map((d) => (
          <article key={d.dish_id} className={`dish dish-${d.status}`}>
            <div className="dish-head">
              <h3>{d.name}</h3>
              <span>₹{d.price}</span>
            </div>
            <p className="status">{STATUS_LABEL[d.status]}</p>
            {d.modifications.length > 0 && (
              <ul>
                {d.modifications.map((m) => (
                  <li key={m}>{m}</li>
                ))}
              </ul>
            )}
            {d.blocked_by.length > 0 && (
              <p className="blocked">Contains: {d.blocked_by.join(', ')}</p>
            )}
          </article>
        ))}
      </section>
    </>
  )
}