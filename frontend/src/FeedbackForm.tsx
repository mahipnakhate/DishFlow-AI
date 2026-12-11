import { useEffect, useState } from 'react'
import { api } from './api'

export const TOPIC_LABEL: Record<string, string> = {
  taste: 'Taste',
  service: 'Service',
  wait_time: 'Waiting time',
  price: 'Price',
  hygiene: 'Cleanliness',
}

const TOPICS = Object.keys(TOPIC_LABEL)

const messageOf = (e: unknown) =>
  e instanceof TypeError
    ? 'Cannot reach the server. Please try again.'
    : e instanceof Error
      ? e.message
      : 'Something went wrong'

export default function FeedbackForm({ tableToken }: { tableToken: string }) {
  const base = `/public/table/${encodeURIComponent(tableToken)}`
  const [canGive, setCanGive] = useState(false)
  const [done, setDone] = useState(false)
  const [rating, setRating] = useState(0)
  const [good, setGood] = useState<string[]>([])
  const [bad, setBad] = useState<string[]>([])
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api<{ can_give: boolean }>(`${base}/feedback-status`)
      .then((s) => setCanGive(s.can_give))
      .catch(() => setCanGive(false))
  }, [base])

  const flip = (
    list: string[],
    setList: (v: string[]) => void,
    topic: string,
  ) =>
    setList(
      list.includes(topic) ? list.filter((t) => t !== topic) : [...list, topic],
    )

  const send = async () => {
    if (rating === 0) {
      setError('Please choose a star rating')
      return
    }
    setBusy(true)
    try {
      await api(`${base}/feedback`, {
        method: 'POST',
        body: JSON.stringify({
          rating,
          good_topics: good,
          bad_topics: bad,
          comment: comment.trim() || null,
        }),
      })
      setDone(true)
      setError('')
    } catch (e) {
      setError(messageOf(e))
    } finally {
      setBusy(false)
    }
  }

  if (done) {
    return <p className="success">Thank you for your feedback! 💚</p>
  }
  if (!canGive) return null

  return (
    <div className="feedback-form">
      <h3>How was your meal?</h3>
      <div className="stars" role="radiogroup" aria-label="Rating">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            type="button"
            key={n}
            className={n <= rating ? 'star star-on' : 'star'}
            onClick={() => setRating(n)}
            aria-label={`${n} star${n > 1 ? 's' : ''}`}
          >
            ★
          </button>
        ))}
      </div>

      <p className="hint">What went well? (optional)</p>
      <div className="chips">
        {TOPICS.map((t) => (
          <button
            type="button"
            key={t}
            className={good.includes(t) ? 'chip chip-on' : 'chip'}
            onClick={() => flip(good, setGood, t)}
          >
            {TOPIC_LABEL[t]}
          </button>
        ))}
      </div>

      <p className="hint">What could be better? (optional)</p>
      <div className="chips">
        {TOPICS.map((t) => (
          <button
            type="button"
            key={t}
            className={bad.includes(t) ? 'chip chip-bad' : 'chip'}
            onClick={() => flip(bad, setBad, t)}
          >
            {TOPIC_LABEL[t]}
          </button>
        ))}
      </div>

      <label className="custom">
        Anything else? (optional)
        <textarea
          value={comment}
          maxLength={500}
          rows={3}
          onChange={(e) => setComment(e.target.value)}
        />
      </label>
      {error && <p className="error">{error}</p>}
      <button type="button" className="primary" disabled={busy} onClick={send}>
        {busy ? 'Sending…' : 'Send feedback'}
      </button>
    </div>
  )
}