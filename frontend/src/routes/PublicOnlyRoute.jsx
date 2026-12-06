import { Navigate, Outlet } from 'react-router-dom'

import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'

export function PublicOnlyRoute() {
  const { isAuthenticated, isBootstrapping, user } = useAuth()

  if (isBootstrapping) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-canvas">
        <Spinner label="Restoring session" className="h-5 w-5" />
      </div>
    )
  }

  if (isAuthenticated) {
    if (user?.must_change_password) {
      return <Navigate to="/account" replace />
    }
    const destination = user?.role?.code === 'teacher' ? '/teacher' : '/overview'
    return <Navigate to={destination} replace />
  }

  return <Outlet />
}
