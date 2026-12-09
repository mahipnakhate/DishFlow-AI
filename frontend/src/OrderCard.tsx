import type { ReactNode } from 'react'
import type { OrderOut } from './orderTypes'
import { orderTime } from './orderTypes'

type Props = { order: OrderOut; actions?: ReactNode }

export default function OrderCard({ order, actions }: Props) {
  return (
    <article className="order-card">
      <div className="order-head">
        <strong>
          {order.table_label} · Order #{order.id}
        </strong>
        <span className="order-meta">
          {orderTime(order.created_at)} ·{' '}
          {order.source === 'staff' ? 'taken by staff' : 'from the table QR'}
        </span>
      </div>

      {order.allergy_note && (
        <p className="allergy-banner">⚠ {order.allergy_note}</p>
      )}

      <ul className="order-items">
        {order.items.map((it, i) => (
          <li key={i}>
            <span>
              {it.quantity} × {it.dish_name}
              {it.modifications.map((m) => (
                <span className="mod-tag" key={m}>
                  {m.toUpperCase()}
                </span>
              ))}
            </span>
            <span>₹{it.unit_price * it.quantity}</span>
          </li>
        ))}
      </ul>

      <div className="order-foot">
        <strong>Total ₹{order.total}</strong>
        {actions}
      </div>
    </article>
  )
}