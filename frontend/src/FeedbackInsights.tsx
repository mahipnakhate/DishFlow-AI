import { useCallback, useEffect, useState } from 'react'
import { api } from './api'

type Topic = {
  topic: string
  label: string
  trend: 'rising' | 'falling' | 'steady'
  complaints_this: number
  complaints_prev: number
  praise_this: number
  praise_prev: number
  complaints_total: number
  praise_total: number
  examples: string[]
}

type Analysis = {
  reviews: number
  commented: number
  window_days: number
  has_demo: boolean
  rating_split: Record<string, number>
  text_split: Record<string, number>
  topics: Topic[]
  insights: string[]
}

const TREND_LABEL = {
  rising: 'Rising ↑',
  falling: 'Improving ↓',
  steady: 'Steady',
} as const

export default function FeedbackInsights() {
  const [demo, setDemo] = useState(true)
  const [data, setData] = useState<Analysis | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<Analysis>(`/feedback/analysis?demo=${demo}`)
      .then((d) => {
        setData(d)
        setError('')
      })
      .catch((e) =>
        setError(e instanceof Error ? e.message : 'Something went wrong'),
      )
  }, [demo])

  useEffect(() => {
    load()
  }, [load])

  const rising = data?.topics.filter((t) => t.trend === 'rising' && t.examples.length > 0) ?? []

  return (
    <section className="panel">
      <h2>Feedback insights</h2>
      <p className="panel-sub">
        What customers praise and complain about, and what changed in the last{' '}
        {data?.window_days ?? 7} days. It reads the topics customers tick and
        the words in their comments.
      </p>
      <div className="row">
        <label className="toggle">
          <input
            type="checkbox"
            checked={demo}
            onChange={(e) => setDemo(e.target.checked)}
          />
          Include demo feedback
        </label>
        <button type="button" onClick={load}>
          Refresh
        </button>
      </div>
      {data?.has_demo && demo && (
        <p className="warning">
          This page includes <strong>demo feedback</strong> (made-up comments
          from seed_demo_feedback.py).
        </p>
      )}
      {error && <p className="error">{error}</p>}
      {data && data.reviews === 0 && (
        <p className="hint">No feedback to analyse yet.</p>
      )}

      {data && data.reviews > 0 && (
        <>
          <div className="summary-stats">
            <span className="stat stat-safe">
              {data.rating_split.positive} happy (4-5 stars)
            </span>
            <span className="stat stat-unknown">
              {data.rating_split.neutral} neutral (3)
            </span>
            <span className="stat stat-not_suitable">
              {data.rating_split.negative} unhappy (1-2)
            </span>
          </div>
          <p className="hint">
            {data.reviews} reviews, {data.commented} with a comment. Tone of the
            comments: {data.text_split.positive} positive,{' '}
            {data.text_split.negative} negative, {data.text_split.mixed} mixed,{' '}
            {data.text_split.neutral} neutral.
          </p>

          {data.insights.length > 0 && (
            <ul className="insight-list">
              {data.insights.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          )}

          <div style={{ overflowX: 'auto' }}>
            <table className="insight-table">
              <thead>
                <tr>
                  <th>Topic</th>
                  <th>Complaints: this week / before</th>
                  <th>Praise: this week / before</th>
                  <th>Trend</th>
                </tr>
              </thead>
              <tbody>
                {data.topics.map((t) => (
                  <tr key={t.topic}>
                    <td>{t.label}</td>
                    <td>
                      {t.complaints_this} / {t.complaints_prev}
                    </td>
                    <td>
                      {t.praise_this} / {t.praise_prev}
                    </td>
                    <td>
                      <span className={`trend trend-${t.trend}`}>
                        {TREND_LABEL[t.trend]}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {rising.map((t) => (
            <div key={t.topic} className="evidence">
              <h3>Recent {t.label.toLowerCase()} comments</h3>
              <ul className="list">
                {t.examples.map((ex) => (
                  <li key={ex}>{ex}</li>
                ))}
              </ul>
            </div>
          ))}

          <p className="hint">
            How this works: word lists in English and Hinglish, not an AI model,
            so it can miss or misread a comment. A trend needs at least 3
            complaints that are 1.5 times the week before. With few reviews,
            read the comments themselves.
          </p>
        </>
      )}
    </section>
  )
}