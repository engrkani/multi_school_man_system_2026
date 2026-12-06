import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'

export function ProtectedRoute() {
  const { isAuthenticated, isBootstrapping, user } = useAuth()
  const location = useLocation()

  if (isBootstrapping) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-canvas">
        <Spinner label="Restoring session" className="h-5 w-5" />
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />
  }

  if (user?.must_change_password && location.pathname !== '/account') {
    return <Navigate to="/account" replace />
  }

  return <Outlet />
}
