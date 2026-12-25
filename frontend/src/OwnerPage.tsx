import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { Allergen, Dish, Ingredient } from './api'
import { useAuth } from './auth'
import DishManager from './DishManager'
import IngredientManager from './IngredientManager'
import Layout from './Layout'
import LogoutButton from './LogoutButton'
import StaffManager from './StaffManager'
import TableManager from './TableManager'
import PaymentSettings from './PaymentSettings'
import FeedbackPanel from './FeedbackPanel'
import AnalyticsPanel from './AnalyticsPanel'
import ForecastPanel from './ForecastPanel'
import StockPanel from './StockPanel'
import FeedbackInsights from './FeedbackInsights'

export default function OwnerPage() {
  const { session } = useAuth()
  const [allergens, setAllergens] = useState<Allergen[]>([])
  const [ingredients, setIngredients] = useState<Ingredient[]>([])
  const [dishes, setDishes] = useState<Dish[]>([])
  const [error, setError] = useState('')

  const reload = useCallback(async () => {
    try {
      const [a, i, d] = await Promise.all([
        api<Allergen[]>('/allergens'),
        api<Ingredient[]>('/ingredients'),
        api<Dish[]>('/dishes'),
      ])
      setAllergens(a)
      setIngredients(i)
      setDishes(d)
      setError('')
    } catch (e) {
      setError(
        e instanceof TypeError
          ? 'Cannot reach the server. Is the backend running?'
          : e instanceof Error
            ? e.message
            : 'Something went wrong',
      )
    }
  }, [])

  useEffect(() => {
    reload()
  }, [reload])

  return (
    <Layout
      badge="📊 Owner"
      title="Owner dashboard"
      subtitle={`Welcome, ${session?.name ?? ''} (owner). Manage your menu and your team.`}
      actions={<LogoutButton />}
    >
      {error && <p className="error">{error}</p>}
      <AnalyticsPanel />
      <ForecastPanel />
      <IngredientManager
        allergens={allergens}
        ingredients={ingredients}
        onChange={reload}
      />
      <DishManager
        ingredients={ingredients}
        dishes={dishes}
        onChange={reload}
      />
      <PaymentSettings />
      <TableManager />
      <FeedbackInsights />
      <FeedbackPanel />
      <StockPanel />
      <StaffManager />
    </Layout>
  )
}