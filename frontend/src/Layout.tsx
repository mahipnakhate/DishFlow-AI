import type { ReactNode } from 'react'

type Props = {
  badge?: string
  title?: string
  subtitle?: string
  actions?: ReactNode
  narrow?: boolean
  children: ReactNode
}

export default function Layout({
  badge,
  title = 'DishFlow',
  subtitle,
  actions,
  narrow,
  children,
}: Props) {
  return (
    <div className="page">
      <header className="hero">
        <div className="hero-inner">
          {badge && <p className="hero-badge">{badge}</p>}
          <h1>{title}</h1>
          {subtitle && <p className="hero-text">{subtitle}</p>}
          {actions}
        </div>
      </header>
      <main className={narrow ? 'container narrow' : 'container'}>
        {children}
      </main>
    </div>
  )
}