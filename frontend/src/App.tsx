import { useState } from 'react'
import './App.css'
import CustomerPage from './CustomerPage'
import OwnerPage from './OwnerPage'

export default function App() {
  const [view, setView] = useState<'customer' | 'owner'>('customer')

  return (
    <main className="app">
      <h1>DishFlow</h1>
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
      {view === 'customer' ? <CustomerPage /> : <OwnerPage />}
    </main>
  )
}