import { useState } from 'react'
import { api } from './api'

type Pick = {
  dish_id: number
  name: string
  price: number
  status: string
  modifications: string[]
}

type Msg = { from: 'you' | 'bot'; text: string; dishes?: Pick[] }

type Props = { allergenIds: number[]; customItems: string[] }

const EXAMPLES = [
  "What's safe for me?",
  'What is in Pani Puri?',
  'Cheapest dishes',
  "What's good without onion?",
]

export default function AssistantChat({ allergenIds, customItems }: Props) {
  const [messages, setMessages] = useState<Msg[]>([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)

  const ask = async (question: string) => {
    const q = question.trim()
    if (!q || busy) return
    setMessages((prev) => [...prev, { from: 'you' as const, text: q }].slice(-12))
    setText('')
    setBusy(true)
    try {
      const r = await api<{ text: string; dishes: Pick[] }>('/public/assistant', {
        method: 'POST',
        body: JSON.stringify({
          question: q,
          allergen_ids: allergenIds,
          custom_items: customItems.slice(0, 10),
        }),
      })
      setMessages((prev) =>
        [...prev, { from: 'bot' as const, text: r.text, dishes: r.dishes }].slice(-12),
      )
    } catch (e) {
      const fail =
        e instanceof TypeError
          ? 'Cannot reach the server. Please try again.'
          : 'Sorry, something went wrong. Please ask a member of staff.'
      setMessages((prev) => [...prev, { from: 'bot' as const, text: fail }].slice(-12))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel assistant">
      <h2>Ask the menu assistant</h2>
      <p className="panel-sub">
        It answers only from this restaurant's own ingredient list. It does not
        guess, and it uses the allergies you picked above.
      </p>

      <div className="chips">
        {EXAMPLES.map((ex) => (
          <button type="button" key={ex} className="chip" onClick={() => ask(ex)}>
            {ex}
          </button>
        ))}
      </div>

      {messages.length > 0 && (
        <div className="chat-log">
          {messages.map((m, i) => (
            <div key={i} className={m.from === 'you' ? 'msg msg-you' : 'msg msg-bot'}>
              <p>{m.text}</p>
              {m.dishes && m.dishes.length > 0 && (
                <div className="tags">
                  {m.dishes.map((d) => (
                    <span className="tag tag-mod" key={d.dish_id}>
                      {d.name} · ₹{d.price}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="chat-row">
        <input
          value={text}
          maxLength={200}
          placeholder="e.g. Does Paneer Butter Masala contain cashew?"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') ask(text)
          }}
        />
        <button
          type="button"
          className="primary"
          disabled={busy || !text.trim()}
          onClick={() => ask(text)}
        >
          {busy ? '…' : 'Ask'}
        </button>
      </div>
    </section>
  )
}