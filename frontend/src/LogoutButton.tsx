import { useAuth } from './auth'

export default function LogoutButton() {
  const { logout } = useAuth()

  return (
    <div className="tabs">
      <button
        type="button"
        className="tab tab-on"
        onClick={() => {
          logout()
          window.location.assign('/login')
        }}
      >
        Log out
      </button>
    </div>
  )
}