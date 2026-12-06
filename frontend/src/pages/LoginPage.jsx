import { useState } from 'react'
import { Home } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { BrandLogo } from '../components/BrandLogo'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { buttonStyles } from '../components/ui/buttonStyles'
import { useAuth } from '../hooks/useAuth'
import { getApiErrorMessage } from '../utils/apiError'

export function LoginPage() {
  const { signIn, isAuthenticating } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')

  const from = location.state?.from?.pathname || '/overview'

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    try {
      const result = await signIn({ email: email.trim(), password })
      if (result?.user?.must_change_password) {
        navigate('/account', { replace: true })
        return
      }
      const role = result?.user?.role?.code
      const destination = role === 'teacher' ? '/teacher' : from
      navigate(destination, { replace: true })
    } catch (submitError) {
      setError(getApiErrorMessage(submitError, 'Unable to sign in.'))
    }
  }

  return (
    <div className="flex min-h-dvh items-center justify-center bg-canvas px-4 py-12">
      <div className="w-full max-w-md">
        <div className="mb-6 flex justify-center">
          <BrandLogo />
        </div>
        <Card className="p-6 sm:p-8">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">
              Secure access
            </p>
            <h1 className="mt-2 font-display text-2xl font-semibold tracking-tight text-slate-900">
              Sign in to EduSphere
            </h1>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Use your platform or school account. Access and tenant context are enforced by the server.
            </p>
          </div>

          <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
            <div>
              <label htmlFor="email" className="block text-sm font-medium text-slate-700">
                Email
              </label>
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-200"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-sm font-medium text-slate-700">
                Password
              </label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-200"
              />
            </div>

            {error ? (
              <div
                className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                role="alert"
              >
                {error}
              </div>
            ) : null}

            <Button type="submit" className="w-full" disabled={isAuthenticating}>
              {isAuthenticating ? 'Signing in...' : 'Sign in'}
            </Button>
          </form>

          <div className="mt-6 flex justify-center border-t border-slate-200 pt-5">
            <Link to="/" className={buttonStyles({ variant: 'secondary', size: 'sm' })}>
              <Home size={15} aria-hidden="true" />
              Back to home
            </Link>
          </div>
        </Card>
      </div>
    </div>
  )
}
