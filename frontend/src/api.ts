import { loadSession } from './session'

export const API = `http://${window.location.hostname}:8000`

export type Allergen = { id: number; name: string }

export type Ingredient = { id: number; name: string; allergens: Allergen[] }

export type DishIngredientRow = {
  is_removable: boolean
  ingredient: Ingredient
  substitute: Ingredient | null
}

export type Dish = {
  id: number
  name: string
  description: string | null
  image_url: string | null
  price: number
  is_available: boolean
  ingredients: DishIngredientRow[]
}

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const session = loadSession()
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (session) headers.Authorization = `Bearer ${session.token}`

  const res = await fetch(`${API}${path}`, { ...options, headers })
  if (!res.ok) {
    if (res.status === 401 && session) {
      window.dispatchEvent(new Event('dishflow:unauthorized'))
    }
    let message = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') message = body.detail
    } catch {
      // the response had no JSON body
    }
    throw new Error(message)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}