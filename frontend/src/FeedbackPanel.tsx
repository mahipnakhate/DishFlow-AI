import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { TOPIC_LABEL } from './FeedbackForm'

type Item = {
  id: number
  table_label: string
  rating: number
  good_topics: string[]
  bad_topics: string[]
  comment: string | null
  created_at: string
}

type Summary = {
  count: number
  average: number | null
  stars: Record<string, number>
  good_topics: Record<string, number>
  bad_topics: Record<string, number>
  items: Item[]
}

const when = (iso: string) => {
  const fixed = /Z|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`
  return new Date(fixed).toLocaleString([], {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function FeedbackPanel() {
  const [data, setData] = useState<Summary | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<Summary>('/feedback')
      .then((d) => {
        setData(d)
        setError('')
      })
      .catch((e) => setError(e instanceof Error ? e.message : 'Something went wrong'))
  }, [])

  useEffect(() => {
    load()
  }, [load])

  return (
    <section className="panel">
      <h2>Customer feedback</h2>
      {error && <p className="error">{error}</p>}
      {data && data.count === 0 && (
        <p className="hint">
          No feedback yet. It appears after a customer's payment is confirmed.
        </p>
      )}
      {data && data.count > 0 && (
        <>
          <div className="fb-top">
            <div className="fb-score">
              <strong>{data.average?.toFixed(1)}</strong>
              <span>★ from {data.count} review{data.count > 1 ? 's' : ''}</span>
            </div>
            <div className="fb-bars">
              {[5, 4, 3, 2, 1].map((n) => (
                <div className="fb-bar" key={n}>
                  <span>{n}★</span>
                  <div>
                    <i style={{ width: `${(data.stars[n] / data.count) * 100}%` }} />
                  </div>
                  <span>{data.stars[n]}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="fb-topics">
            <div>
              <h3>Praised most</h3>
              {Object.entries(data.good_topics)
                .sort((a, b) => b[1] - a[1])
                .filter(([, n]) => n > 0)
                .map(([t, n]) => (
                  <span className="stat stat-safe" key={t}>
                    {TOPIC_LABEL[t]} · {n}
                  </span>
                ))}
            </div>
            <div>
              <h3>Needs work</h3>
              {Object.entries(data.bad_topics)
                .sort((a, b) => b[1] - a[1])
                .filter(([, n]) => n > 0)
                .map(([t, n]) => (
                  <span className="stat stat-not_suitable" key={t}>
                    {TOPIC_LABEL[t]} · {n}
                  </span>
                ))}
            </div>
          </div>

          <ul className="list">
            {data.items.map((i) => (
              <li key={i.id}>
                <span>
                  <strong>
                    {'★'.repeat(i.rating)}
                    {'☆'.repeat(5 - i.rating)}
                  </strong>{' '}
                  <em>
                    {i.table_label} · {when(i.created_at)}
                  </em>
                  {i.comment && (
                    <>
                      <br />
                      {i.comment}
                    </>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      <button type="button" onClick={load}>
        Refresh
      </button>
    </section>
  )
}