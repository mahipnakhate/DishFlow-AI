import { useState } from 'react'
import { api } from './api'

type Parsed = {
  allergens: { id: number; name: string; heard: string[] }[]
  not_allergic: string[]
  custom_items: string[]
}

type Props = { onApply: (allergenIds: number[], customItems: string[]) => void }

function flip<T>(list: T[], setList: (v: T[]) => void, value: T) {
  setList(list.includes(value) ? list.filter((x) => x !== value) : [...list, value])
}

export default function NoteParser({ onApply }: Props) {
  const [text, setText] = useState('')
  const [parsed, setParsed] = useState<Parsed | null>(null)
  const [ids, setIds] = useState<number[]>([])
  const [items, setItems] = useState<string[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const understand = async () => {
    if (!text.trim()) return
    setBusy(true)
    try {
      const p = await api<Parsed>('/public/parse-allergy-note', {
        method: 'POST',
        body: JSON.stringify({ text }),
      })
      setParsed(p)
      setIds(p.allergens.map((a) => a.id))
      setItems(p.custom_items)
      setError('')
    } catch (e) {
      setError(
        e instanceof TypeError
          ? 'Cannot reach the server. Please try again.'
          : 'Something went wrong. Please use the buttons below instead.',
      )
    } finally {
      setBusy(false)
    }
  }

  const apply = () => {
    onApply(ids, items)
    setParsed(null)
    setText('')
  }

  const found =
    parsed !== null &&
    (parsed.allergens.length > 0 || parsed.custom_items.length > 0)

  return (
    <div className="note-box">
      <label className="custom">
        Or write it in your own words
        <textarea
          value={text}
          maxLength={300}
          rows={2}
          onChange={(e) => setText(e.target.value)}
          placeholder="e.g. no mustard, I get a rash from cashews"
        />
      </label>
      <button type="button" disabled={busy || !text.trim()} onClick={understand}>
        {busy ? 'Reading…' : 'Understand my note'}
      </button>
      {error && <p className="error">{error}</p>}

      {parsed && (
        <div className="note-result">
          {found ? (
            <>
              <p className="hint">
                Please check this. Nothing is added until you press the green
                button. Tap anything that is wrong to remove it.
              </p>
              <div className="chips">
                {parsed.allergens.map((a) => (
                  <button
                    type="button"
                    key={a.id}
                    className={ids.includes(a.id) ? 'chip chip-on' : 'chip'}
                    onClick={() => flip(ids, setIds, a.id)}
                  >
                    {ids.includes(a.id) ? '✓ ' : ''}
                    {a.name} <small>(you wrote: {a.heard.join(', ')})</small>
                  </button>
                ))}
                {parsed.custom_items.map((c) => (
                  <button
                    type="button"
                    key={c}
                    className={items.includes(c) ? 'chip chip-on' : 'chip'}
                    onClick={() => flip(items, setItems, c)}
                  >
                    {items.includes(c) ? '✓ ' : ''}
                    Also avoid: {c}
                  </button>
                ))}
              </div>
              <button
                type="button"
                className="primary"
                disabled={ids.length === 0 && items.length === 0}
                onClick={apply}
              >
                Add to my allergies
              </button>
            </>
          ) : (
            <p className="hint">
              We could not find an allergy in that note. Please use the buttons
              below, or tell your server.
            </p>
          )}
          {parsed.not_allergic.length > 0 && (
            <p className="hint">
              You said you are not allergic to {parsed.not_allergic.join(', ')},
              so we did not add it. If that is wrong, tap it in the list below.
            </p>
          )}
        </div>
      )}
    </div>
  )
}