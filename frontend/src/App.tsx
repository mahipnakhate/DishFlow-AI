import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom'
import './App.css'
import AuthProvider from './AuthProvider'
import CustomerPage from './CustomerPage'
import Layout from './Layout'
import LoginPage from './LoginPage'
import OwnerPage from './OwnerPage'
import RequireRole from './RequireRole'
import StaffPage from './StaffPage'
import TableMenu from './TableMenu'

function CustomerHome() {
  return (
    <Layout
      badge="🌿 Allergy-aware menu"
      subtitle="Eat with confidence. See exactly what is in every dish."
    >
      <CustomerPage />
      <p className="footer-link">
        <Link to="/login">Staff and owner login</Link>
      </p>
    </Layout>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<CustomerHome />} />
          <Route path="/t/:token" element={<TableMenu />} />
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/staff"
            element={
              <RequireRole role="staff">
                <StaffPage />
              </RequireRole>
            }
          />
          <Route
            path="/owner"
            element={
              <RequireRole role="owner">
                <OwnerPage />
              </RequireRole>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}