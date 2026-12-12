import { useCallback, useEffect, useState } from 'react'
import { api } from './api'

type Forecast = {
  ready: boolean
  message: string | null
  history_days: number
  has_demo: boolean
  method: 'weekday' | 'recent' | null
  forecast: { date: string; predicted: number }[]
  backtest: {
    days: number
    weekday_wape: number | null
    recent_wape: number | null
    better: string | null
  } | null
  target: {
    target: number | null
    month_label: string
    month_sales: number
    percent: number | null
    days_left: number
    projected: number | null
    needed_per_day: number | null
  }
}

const rupees = (n: number) => `₹${Math.round(n).toLocaleString('en-IN')}`
const pct = (n: number | null) => (n === null ? '–' : `${n}%`)
const dayLabel = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString([], {
    weekday: 'short',
    day: 'numeric',
  })

export default function ForecastPanel() {
  const [demo, setDemo] = useState(true)
  const [data, setData] = useState<Forecast | null>(null)
  const [amount, setAmount] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(() => {
    api<Forecast>(`/forecast?demo=${demo}`)
      .then((d) => {
        setData(d)
        setError('')
        if (d.target.target !== null) {
          setAmount((prev) => prev || String(d.target.target))
        }
      })
      .catch((e) =>
        setError(e instanceof Error ? e.message : 'Something went wrong'),
      )
  }, [demo])

  useEffect(() => {
    load()
  }, [load])

  const saveTarget = async () => {
    const value = Number(amount)
    if (!Number.isFinite(value) || value <= 0) {
      setNotice('')
      setError('Enter a target above 0')
      return
    }
    try {
      await api('/settings/target', {
        method: 'PUT',
        body: JSON.stringify({ amount: value }),
      })
      setNotice('Target saved.')
      setError('')
      load()
    } catch (e) {
      setNotice('')
      setError(e instanceof Error ? e.message : 'Something went wrong')
    }
  }

  const t = data?.target
  const maxPred = Math.max(1, ...(data?.forecast.map((f) => f.predicted) ?? [0]))

  return (
    <section className="panel">
      <h2>Earnings target and forecast</h2>
      <label className="toggle">
        <input
          type="checkbox"
          checked={demo}
          onChange={(e) => setDemo(e.target.checked)}
        />
        Include demo data
      </label>
      {data?.has_demo && demo && (
        <p className="warning">
          This forecast uses <strong>demo data</strong>. It shows how the
          feature works, not how your real restaurant will do.
        </p>
      )}
      {error && <p className="error">{error}</p>}
      {notice && <p className="success">{notice}</p>}

      <h3>Monthly target{t ? ` · ${t.month_label}` : ''}</h3>
      <label className="custom">
        Target for this month (₹)
        <input
          value={amount}
          inputMode="decimal"
          onChange={(e) => setAmount(e.target.value)}
          placeholder="e.g. 300000"
        />
      </label>
      <button type="button" className="primary" onClick={saveTarget}>
        Save target
      </button>

      {t && t.target !== null && (
        <div className="target-box">
          <div className="progress">
            <i style={{ width: `${Math.min(100, t.percent ?? 0)}%` }} />
          </div>
          <p>
            <strong>{rupees(t.month_sales)}</strong> of {rupees(t.target)} (
            {pct(t.percent)}) · {t.days_left} days left
          </p>
          {t.needed_per_day !== null && (
            <p className="hint">
              To reach it you need about {rupees(t.needed_per_day)} per day for
              the rest of the month.
            </p>
          )}
          {t.projected !== null && (
            <p className="hint">
              Estimated month total at the current pace:{' '}
              <strong>{rupees(t.projected)}</strong>{' '}
              {t.projected >= t.target ? '(on track)' : '(below target)'}. This
              is an estimate, not a promise.
            </p>
          )}
        </div>
      )}

      <h3>Next 7 days</h3>
      {data && !data.ready && <p className="hint">{data.message}</p>}
      {data?.ready && (
        <>
          <div className="bars">
            {data.forecast.map((f) => (
              <div
                className="bar"
                key={f.date}
                title={`${f.date}: about ${rupees(f.predicted)}`}
              >
                <i style={{ height: `${(f.predicted / maxPred) * 100}%` }} />
                <span>{dayLabel(f.date)}</span>
              </div>
            ))}
          </div>
          <p className="hint">
            Method used:{' '}
            {data.method === 'weekday'
              ? 'average of the same weekday over the last 4 weeks'
              : 'flat average of the last 7 days'}
            . Based on {data.history_days} days of history.
          </p>

          {data.backtest && (
            <div className="backtest">
              <h3>How accurate is it?</h3>
              <p className="hint">
                Each of the last {data.backtest.days} days was predicted using
                only the days before it. Error is WAPE: total error divided by
                total sales, so lower is better.
              </p>
              <table className="bt-table">
                <tbody>
                  <tr>
                    <td>Same-weekday average</td>
                    <td>{pct(data.backtest.weekday_wape)} error</td>
                  </tr>
                  <tr>
                    <td>Last-7-days average (baseline)</td>
                    <td>{pct(data.backtest.recent_wape)} error</td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  )
}