export type OrderItemOut = {
  dish_id: number
  dish_name: string
  unit_price: number
  quantity: number
  modifications: string[]
  has_allergy: boolean
}

export type OrderOut = {
  id: number
  table_label: string
  status: 'pending_approval' | 'new' | 'preparing' | 'ready' | 'served' | 'cancelled'
  source: 'customer' | 'staff'
  allergy_note: string | null
  allergy_acknowledged_by: string | null
  created_at: string
  items: OrderItemOut[]
  total: number
}

export const CUSTOMER_STATUS_LABEL: Record<OrderOut['status'], string> = {
  pending_approval: 'Waiting for staff to confirm',
  new: 'Confirmed',
  preparing: 'Being prepared',
  ready: 'Ready',
  served: 'Served',
  cancelled: 'Declined by staff',
}

// The server stores times in UTC but SQLite returns them without a "Z",
// so we add it. Otherwise the browser would show the wrong time.
export function orderTime(iso: string): string {
  const fixed = /Z|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`
  return new Date(fixed).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  })
}