import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { Allergen, Dish, Ingredient } from './api'
import DishManager from './DishManager'
import IngredientManager from './IngredientManager'

export default function OwnerPage() {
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
    } catch {
      setError('Cannot reach the server. Is the backend running?')
    }
  }, [])

  useEffect(() => {
    reload()
  }, [reload])

  return (
    <>
      {error && <p className="error">{error}</p>}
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
    </>
  )
}