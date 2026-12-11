import { useCallback, useEffect, useState } from 'react'
import { api } from './api'

type Analytics = {
  days: number
  has_demo: boolean
  today_sales: number
  today_orders: number
  period_sales: number
  period_orders: number
  average_bill: number | null
  daily: { date: string; sales: number; orders: number }[]
  top_dishes: { name: string; quantity: number; sales: number }[]
  hours: number[]
  payments: { method: string; amount: number; count: number }[]
  claimed_waiting: number
  rejected_count: number
}

const rupees = (n: number) => `₹${Math.round(n).toLocaleString('en-IN')}`

const hourLabel = (h: number) =>
  h === 0 ? '12a' : h < 12 ? `${h}a` : h === 12 ? '12p' : `${h - 12}p`

export default function AnalyticsPanel() {
  const [days, setDays] = useState(7)
  const [demo, setDemo] = useState(true)
  const [data, setData] = useState<Analytics | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api<Analytics>(`/analytics?days=${days}&demo=${demo}`)
      .then((d) => {
        setData(d)
        setError('')
      })
      .catch((e) =>
        setError(e instanceof Error ? e.message : 'Something went wrong'),
      )
  }, [days, demo])

  useEffect(() => {
    load()
  }, [load])

  const maxSales = Math.max(1, ...(data?.daily.map((d) => d.sales) ?? [0]))
  const maxHour = Math.max(1, ...(data?.hours ?? [0]))
  const maxDish = Math.max(1, ...(data?.top_dishes.map((d) => d.quantity) ?? [0]))
  const peak = data ? data.hours.indexOf(Math.max(...data.hours)) : -1
  const paidTotal = data?.payments.reduce((s, p) => s + p.amount, 0) ?? 0

  return (
    <section className="panel">
      <h2>Business overview</h2>
      <div className="row">
        <select
          className="plain-select"
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
        >
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
        </select>
        <label className="toggle">
          <input
            type="checkbox"
            checked={demo}
            onChange={(e) => setDemo(e.target.checked)}
          />
          Include demo data
        </label>
        <button type="button" onClick={load}>
          Refresh
        </button>
      </div>

      {data?.has_demo && demo && (
        <p className="warning">
          This page includes <strong>demo data</strong> (fake orders made by
          seed_demo.py). Untick “Include demo data” to see only real orders.
        </p>
      )}
      {error && <p className="error">{error}</p>}

      {data && (
        <>
          <div className="kpis">
            <div className="kpi">
              <span>Today's sales</span>
              <strong>{rupees(data.today_sales)}</strong>
              <small>{data.today_orders} orders</small>
            </div>
            <div className="kpi">
              <span>Last {data.days} days</span>
              <strong>{rupees(data.period_sales)}</strong>
              <small>{data.period_orders} orders</small>
            </div>
            <div className="kpi">
              <span>Average bill</span>
              <strong>
                {data.average_bill === null ? '–' : rupees(data.average_bill)}
              </strong>
              <small>from confirmed payments</small>
            </div>
            <div className="kpi">
              <span>Payments to check</span>
              <strong>{data.claimed_waiting}</strong>
              <small>{data.rejected_count} marked not received</small>
            </div>
          </div>

          <h3>Sales per day</h3>
          <div className="bars" style={{ overflowX: 'auto' }}>
            {data.daily.map((d) => (
              <div
                className="bar"
                key={d.date}
                title={`${d.date}: ${rupees(d.sales)} · ${d.orders} orders`}
              >
                <i style={{ height: `${(d.sales / maxSales) * 100}%` }} />
                <span>{d.date.slice(8)}</span>
              </div>
            ))}
          </div>

          <div className="two-col">
            <div>
              <h3>Top dishes</h3>
              {data.top_dishes.length === 0 && (
                <p className="hint">No orders in this period.</p>
              )}
              {data.top_dishes.map((d) => (
                <div className="hbar" key={d.name}>
                  <span>{d.name}</span>
                  <div>
                    <i style={{ width: `${(d.quantity / maxDish) * 100}%` }} />
                  </div>
                  <small>
                    {d.quantity} sold · {rupees(d.sales)}
                  </small>
                </div>
              ))}
            </div>

            <div>
              <h3>Payments received</h3>
              {data.payments.map((p) => (
                <div className="hbar" key={p.method}>
                  <span>{p.method === 'upi' ? 'UPI' : 'Cash'}</span>
                  <div>
                    <i
                      style={{
                        width: `${paidTotal ? (p.amount / paidTotal) * 100 : 0}%`,
                      }}
                    />
                  </div>
                  <small>
                    {rupees(p.amount)} · {p.count} bills
                  </small>
                </div>
              ))}
            </div>
          </div>

          <h3>
            Busiest hours
            {peak >= 0 && data.hours[peak] > 0 && (
              <small className="peak"> · peak around {hourLabel(peak)}</small>
            )}
          </h3>
          <div className="bars hours">
            {data.hours.map((n, h) => (
              <div className="bar" key={h} title={`${hourLabel(h)}: ${n} orders`}>
                <i style={{ height: `${(n / maxHour) * 100}%` }} />
                <span>{h % 3 === 0 ? hourLabel(h) : ''}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  )
}