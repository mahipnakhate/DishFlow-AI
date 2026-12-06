import { useAuth } from './auth'
import Layout from './Layout'
import LogoutButton from './LogoutButton'

export default function StaffPage() {
  const { session } = useAuth()

  return (
    <Layout
      badge="👩‍🍳 Staff"
      title="Kitchen and tables"
      subtitle={`Welcome, ${session?.name ?? ''} (staff)`}
      actions={<LogoutButton />}
    >
      <section className="panel">
        <h2>Live orders</h2>
        <p className="panel-sub">
          Orders by table, the preparation board and payment confirmations
          will appear here. This is coming in the next steps.
        </p>
      </section>
    </Layout>
  )
}