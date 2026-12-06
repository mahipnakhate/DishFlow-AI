import { useState } from 'react'
import './App.css'
import CustomerPage from './CustomerPage'
import OwnerPage from './OwnerPage'

export default function App() {
  const [view, setView] = useState<'customer' | 'owner'>('customer')

  return (
    <div className="page">
      <header className="hero">
        <div className="hero-inner">
          <p className="hero-badge">🌿 Allergy-aware menu</p>
          <h1>DishFlow</h1>
          <p className="hero-text">
            Eat with confidence. See exactly what is in every dish.
          </p>
          <nav className="tabs">
            <button
              type="button"
              className={view === 'customer' ? 'tab tab-on' : 'tab'}
              onClick={() => setView('customer')}
            >
              Customer view
            </button>
            <button
              type="button"
              className={view === 'owner' ? 'tab tab-on' : 'tab'}
              onClick={() => setView('owner')}
            >
              Owner view
            </button>
          </nav>
        </div>
      </header>
      <main className="container">
        {view === 'customer' ? <CustomerPage /> : <OwnerPage />}
      </main>
    </div>
  )
}