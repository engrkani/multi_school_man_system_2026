import { useState } from 'react'
import { KeyRound, ShieldAlert, ShieldCheck, UserCircle } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { useAuth } from '../hooks/useAuth'
import { changePassword } from '../services/authService'
import { getApiErrorMessage } from '../utils/apiError'

function Field({ label, htmlFor, children, hint }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-700">{label}</label>
      {children}
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  )
}

function Input(props) {
  return (
    <input
      {...props}
      className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-200 disabled:bg-slate-50"
    />
  )
}

function getChangePasswordErrorMessage(error) {
  const status = error?.response?.status
  if (!error?.response || status >= 500) {
    return 'Password change could not be confirmed. Check your connection and try again before using the new password.'
  }
  return getApiErrorMessage(error, 'Unable to change password. Please try again.')
}

export function AccountPage() {
  const { user, tenantContext, completePasswordChange } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ current_password: '', new_password: '', confirm_password: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const schoolName = tenantContext?.school?.name || user?.school?.name || null
  const roleLabel = user?.role?.name || user?.role?.code?.replaceAll('_', ' ') || 'User'
  const mustChange = Boolean(user?.must_change_password)

  function validate() {
    if (!form.current_password) {
      return 'Enter your current password.'
    }
    if (!form.new_password) {
      return 'Enter a new password.'
    }
    if (form.new_password.length < 12) {
      return 'New password must be at least 12 characters.'
    }
    if (form.new_password.length > 128) {
      return 'New password must be at most 128 characters.'
    }
    if (form.new_password === form.current_password) {
      return 'New password must be different from the current password.'
    }
    if (!form.confirm_password) {
      return 'Confirm your new password.'
    }
    if (form.new_password !== form.confirm_password) {
      return 'New password and confirmation do not match.'
    }
    return ''
  }

  async function onSubmit(e) {
    e.preventDefault()
    const validationError = validate()
    setError(validationError)
    setMessage('')
    if (validationError) {
      return
    }
    setBusy(true)
    try {
      const result = await changePassword({
        current_password: form.current_password,
        new_password: form.new_password,
      })
      await completePasswordChange?.(result)
      setForm({ current_password: '', new_password: '', confirm_password: '' })
      if (mustChange) {
        const role = (result?.user || user)?.role?.code
        navigate(role === 'teacher' ? '/teacher' : '/overview', {
          replace: true,
          state: { passwordChanged: true },
        })
        return
      }
      setMessage('Password changed successfully. Other active sessions were signed out.')
    } catch (err) {
      setError(getChangePasswordErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Account"
        title={mustChange ? 'Change your password' : 'Account management'}
        description={
          mustChange
            ? 'A temporary password was set for your account. Choose a new password to continue.'
            : 'View your account details and manage your sign-in password.'
        }
      />

      {mustChange ? (
        <div className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <p className="font-medium">Password change required</p>
            <p className="mt-0.5 text-amber-800">
              Enter the temporary password as your current password, then choose a new password. You can sign out if you need to stop now.
            </p>
          </div>
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[1fr_1.1fr]">
        <Card className="p-5">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100">
              <UserCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <h2 className="text-sm font-semibold text-slate-900">Profile</h2>
              <p className="mt-0.5 text-sm text-slate-600">Information from your authenticated account.</p>
            </div>
          </div>
          <dl className="mt-5 grid gap-4 text-sm sm:grid-cols-2">
            <div>
              <dt className="font-medium text-slate-500">Name</dt>
              <dd className="mt-0.5 text-slate-900">{user?.full_name || '-'}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-500">Email</dt>
              <dd className="mt-0.5 break-all text-slate-900">{user?.email || '-'}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-500">Role</dt>
              <dd className="mt-0.5 text-slate-900 capitalize">{roleLabel}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-500">School</dt>
              <dd className="mt-0.5 text-slate-900">{schoolName || 'Platform context'}</dd>
            </div>
            <div>
              <dt className="font-medium text-slate-500">Account status</dt>
              <dd className="mt-0.5 text-slate-900">{user?.is_active ? 'Active' : 'Inactive'}</dd>
            </div>
          </dl>
          <div className="mt-5 flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs leading-5 text-slate-600">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
            <p>Access, tenant scope, and permissions are enforced by the server for every request.</p>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-100">
              <KeyRound className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Change password</h2>
              <p className="mt-0.5 text-sm text-slate-600">
                {mustChange
                  ? 'Use the temporary password as your current password.'
                  : 'Use your current password to set a new one.'}
              </p>
            </div>
          </div>

          <form className="mt-5 space-y-4" onSubmit={onSubmit} noValidate>
            <Field
              label={mustChange ? 'Temporary (current) password' : 'Current password'}
              htmlFor="current-password"
            >
              <Input
                id="current-password"
                type="password"
                autoComplete="current-password"
                required
                value={form.current_password}
                onChange={(e) => setForm((f) => ({ ...f, current_password: e.target.value }))}
              />
            </Field>
            <Field
              label="New password"
              htmlFor="new-password"
              hint={mustChange ? 'At least 12 characters and different from the temporary password.' : 'At least 12 characters.'}
            >
              <Input
                id="new-password"
                type="password"
                autoComplete="new-password"
                required
                minLength={12}
                value={form.new_password}
                onChange={(e) => setForm((f) => ({ ...f, new_password: e.target.value }))}
              />
            </Field>
            <Field label="Confirm new password" htmlFor="confirm-password">
              <Input
                id="confirm-password"
                type="password"
                autoComplete="new-password"
                required
                minLength={12}
                value={form.confirm_password}
                onChange={(e) => setForm((f) => ({ ...f, confirm_password: e.target.value }))}
              />
            </Field>

            {error ? (
              <div role="alert">
                <ErrorState title="Password change failed" description={error} />
              </div>
            ) : null}
            {message ? (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800" role="status">
                {message}
              </div>
            ) : null}

            <Button type="submit" disabled={busy}>
              {busy ? 'Changing password…' : mustChange ? 'Set new password' : 'Update password'}
            </Button>
          </form>
        </Card>
      </div>
    </div>
  )
}
