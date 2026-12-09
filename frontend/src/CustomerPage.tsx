import { useEffect, useState } from 'react'
import { api } from './api'
import type { Allergen } from './api'
import SafetyNotice from './SafetyNotice'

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

function DishCard({ dish }: { dish: DishCheck }) {
  const [broken, setBroken] = useState(false)
  const showImage = dish.image_url && !broken

  return (
    <article className={`card card-${dish.status}`}>
      <SafetyNotice />
      <section className="panel">
        <h2>Your allergies</h2>
      </section>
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

export default function CustomerPage() {
  const [allergens, setAllergens] = useState<Allergen[]>([])
  const [selected, setSelected] = useState<number[]>([])
  const [customText, setCustomText] = useState('')
  const [hideBlocked, setHideBlocked] = useState(false)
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

  const dishes = result?.dishes ?? []
  const count = (s: DishCheck['status']) =>
    dishes.filter((d) => d.status === s).length
  const visible = (
    hideBlocked ? dishes.filter((d) => d.status !== 'not_suitable') : dishes
  )
    .slice()
    .sort((a, b) => ORDER[a.status] - ORDER[b.status])

  return (
    <>
      <section className="panel">
        <h2>Your allergies</h2>
        <p className="panel-sub">
          Tap everything you cannot eat. We check every dish for you.
        </p>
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

      {error && <p className="error">{error}</p>}

      {result && result.unverified_items.length > 0 && (
        <p className="warning">
          We cannot verify: {result.unverified_items.join(', ')}. Please ask
          the staff.
        </p>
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
          <DishCard key={d.dish_id} dish={d} />
        ))}
      </section>
    </>
  )
}