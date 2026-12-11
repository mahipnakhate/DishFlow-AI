export type Bill = {
  table_label: string
  total: number
  lines: { dish_name: string; quantity: number; amount: number }[]
  can_pay: boolean
  wait_reason: string | null
  upi: { upi_id: string; payee_name: string; uri: string } | null
  payment: {
    status: 'claimed' | 'confirmed' | 'rejected'
    amount: number
    method: string
  } | null
}

export type BoardTable = {
  table_id: number
  label: string
  state: 'free' | 'unpaid' | 'claimed' | 'paid'
  total: number
  order_count: number
  payment_id: number | null
  claimed_amount: number | null
  txn_last4: string | null
  claimed_at: string | null
}

export type Board = {
  tables: BoardTable[]
  unpaid_count: number
  claimed_count: number
  paid_count: number
  outstanding: number
  collected_upi_today: number
  collected_cash_today: number
}