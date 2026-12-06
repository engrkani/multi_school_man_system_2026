import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AppLayout } from '../layouts/AppLayout'
import { AccountPage } from './AccountPage'

const { useAuthMock, changePasswordMock } = vi.hoisted(() => ({
  useAuthMock: vi.fn(),
  changePasswordMock: vi.fn(),
}))

vi.mock('../hooks/useAuth', () => ({ useAuth: useAuthMock }))
vi.mock('../services/authService', () => ({ changePassword: changePasswordMock }))
vi.mock('../components/SidebarContent', () => ({ SidebarContent: () => null }))
vi.mock('../components/Topbar', () => ({ Topbar: () => null }))

const baseUser = {
  id: 'user-1',
  email: 'teacher@example.com',
  full_name: 'Demo Teacher',
  is_active: true,
  must_change_password: false,
  role: { id: 'role-1', code: 'teacher', name: 'Teacher', scope: 'school' },
  school: { id: 'school-1', name: 'Alpha School' },
}

const changedUser = { ...baseUser, must_change_password: false }
const successResult = {
  access_token: 'new-access-token',
  refresh_token: 'new-refresh-token',
  user: changedUser,
}

function deferred() {
  let resolve
  const promise = new Promise((done) => {
    resolve = done
  })
  return { promise, resolve }
}

function LocationProbe() {
  const location = useLocation()
  return <div>Dashboard flag: {String(Boolean(location.state?.passwordChanged))}</div>
}

function renderAccount(overrides = {}) {
  const user = { ...baseUser, ...overrides }
  const completePasswordChange = vi.fn().mockResolvedValue(undefined)
  useAuthMock.mockReturnValue({
    user,
    tenantContext: null,
    completePasswordChange,
    refresh: vi.fn(),
  })

  render(
    <MemoryRouter initialEntries={['/account']}>
      <Routes>
        <Route path="/account" element={<AccountPage />} />
        <Route path="/overview" element={<LocationProbe />} />
        <Route path="/teacher" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>,
  )

  return { completePasswordChange, user }
}

async function fillForm(user, { current = 'Current123!', next = 'NextPassword123!', confirm = next } = {}) {
  await user.type(screen.getByLabelText(/current/i), current)
  await user.type(screen.getByLabelText('New password'), next)
  await user.type(screen.getByLabelText('Confirm new password'), confirm)
}

describe('AccountPage change password workflow', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    changePasswordMock.mockResolvedValue(successResult)
  })

  it('shows progress, disables duplicate clicks, and confirms only after the server responds', async () => {
    const user = userEvent.setup()
    const pending = deferred()
    changePasswordMock.mockReturnValue(pending.promise)
    renderAccount()

    await fillForm(user)
    const button = screen.getByRole('button', { name: 'Update password' })
    fireEvent.click(button)
    fireEvent.click(button)

    expect(changePasswordMock).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('button', { name: 'Changing password…' })).toBeDisabled()
    expect(screen.queryByText('Password changed successfully')).not.toBeInTheDocument()

    pending.resolve(successResult)
    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent('Password changed successfully')
    })
    expect(screen.getByRole('button', { name: 'Update password' })).toBeEnabled()
    expect(screen.getByLabelText(/current password/i)).toHaveValue('')
  })

  it('shows actionable validation feedback and preserves the current password', async () => {
    const user = userEvent.setup()
    renderAccount()
    await fillForm(user, { next: 'NextPassword123!', confirm: 'Different123!' })

    await user.click(screen.getByRole('button', { name: 'Update password' }))

    expect(await screen.findByText('New password and confirmation do not match.')).toBeInTheDocument()
    expect(screen.getByLabelText(/current password/i)).toHaveValue('Current123!')
    expect(changePasswordMock).not.toHaveBeenCalled()
  })

  it('shows the server reason for an incorrect current password and restores the button', async () => {
    const user = userEvent.setup()
    changePasswordMock.mockRejectedValue({
      response: { status: 400, data: { detail: 'Current password is incorrect.' } },
    })
    renderAccount()
    await fillForm(user)

    await user.click(screen.getByRole('button', { name: 'Update password' }))

    expect(await screen.findByText('Current password is incorrect.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Update password' })).toBeEnabled()
    expect(screen.getByLabelText(/current password/i)).toHaveValue('Current123!')
  })

  it('reports an uncertain outcome for a network failure', async () => {
    const user = userEvent.setup()
    changePasswordMock.mockRejectedValue(new Error('Network Error'))
    renderAccount()
    await fillForm(user)

    await user.click(screen.getByRole('button', { name: 'Update password' }))

    expect(await screen.findByText(/could not be confirmed/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Update password' })).toBeEnabled()
  })

  it('navigates with confirmation state after a required password change', async () => {
    const user = userEvent.setup()
    const { completePasswordChange } = renderAccount({ must_change_password: true })
    await fillForm(user, { current: 'Temporary123!', next: 'FreshPassword123!' })

    await user.click(screen.getByRole('button', { name: 'Set new password' }))

    await waitFor(() => {
      expect(screen.getByText('Dashboard flag: true')).toBeInTheDocument()
    })
    expect(completePasswordChange).toHaveBeenCalledWith(successResult)
  })
})

describe('AppLayout password-change confirmation', () => {
  it('shows the confirmation banner on the redirected page', () => {
    render(
      <MemoryRouter initialEntries={[{ pathname: '/overview', state: { passwordChanged: true } }]}>
        <AppLayout />
      </MemoryRouter>,
    )

    const status = screen.getByRole('status')
    expect(within(status).getByText('Password changed successfully')).toBeInTheDocument()
  })
})
