import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { SchoolsPage } from './SchoolsPage'
import { useAuth } from '../hooks/useAuth'
import {
  activateSchool,
  activateSchoolSubscription,
  createInitialSchoolAdmin,
  createSchool,
  fetchPlatformUsers,
  fetchSchools,
  getSchoolSubscription,
  reactivateSchool,
  renewSchoolSubscription,
  resetUserPassword,
  suspendSchool,
  updateSchool,
  updateSchoolSubscription,
} from '../services/platformService'

vi.mock('../hooks/useAuth', () => ({
  useAuth: vi.fn(),
}))

vi.mock('../services/platformService', () => ({
  fetchSchools: vi.fn(),
  createSchool: vi.fn(),
  getSchool: vi.fn(),
  updateSchool: vi.fn(),
  activateSchool: vi.fn(),
  suspendSchool: vi.fn(),
  reactivateSchool: vi.fn(),
  createInitialSchoolAdmin: vi.fn(),
  fetchPlatformUsers: vi.fn(),
  resetUserPassword: vi.fn(),
  getSchoolSubscription: vi.fn(),
  activateSchoolSubscription: vi.fn(),
  updateSchoolSubscription: vi.fn(),
  renewSchoolSubscription: vi.fn(),
}))

const platformUser = {
  id: 'u1',
  email: 'platform@edusphere.dev',
  full_name: 'Platform Admin',
  role: { code: 'platform_super_admin', scope: 'platform' },
}

const pendingSchool = {
  id: 's1',
  name: 'Alpha School',
  code: 'ALPHA',
  motto: null,
  address: null,
  state: null,
  lga: null,
  email: null,
  phone: null,
  logo_path: null,
  principal_name: null,
  school_type: 'combined_secondary',
  status: 'pending',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

const pendingSubscription = {
  school_id: 's1',
  plan_name: null,
  duration_days: null,
  max_active_students: null,
  max_active_teachers: null,
  max_active_form_master_assignments: null,
  starts_at: null,
  expires_at: null,
  provisioning_state: 'pending_activation',
  status: 'pending_activation',
  days_remaining: null,
  timezone: 'Africa/Lagos',
  starts_at_local: null,
  expires_at_local: null,
  usage: {
    active_students: 0,
    active_teachers: 0,
    active_form_master_assignments: 0,
  },
  renewal_notice: false,
}

const activeSubscription = {
  ...pendingSubscription,
  plan_name: 'QA Activation Plan',
  duration_days: 30,
  max_active_students: 100,
  max_active_teachers: 20,
  max_active_form_master_assignments: 10,
  starts_at: '2026-11-23T10:35:51',
  expires_at: '2026-12-23T10:35:51',
  starts_at_local: '2026-11-23T11:35:51+01:00',
  expires_at_local: '2026-12-23T11:35:51+01:00',
  provisioning_state: 'configured',
  status: 'active',
  days_remaining: 30,
}

const updatedSubscription = {
  ...activeSubscription,
  plan_name: 'Updated Plan',
  max_active_students: 250,
  starts_at: '2026-11-23T10:35:51',
  expires_at: '2026-12-23T10:35:51',
}

const renewedSubscription = {
  ...activeSubscription,
  plan_name: 'Renewed Plan',
  expires_at: '2027-01-22T10:35:51',
  expires_at_local: '2027-01-22T11:35:51+01:00',
  days_remaining: 60,
}

const expiredSubscription = {
  ...activeSubscription,
  status: 'expired',
  expires_at: '2026-11-20T10:35:51',
  expires_at_local: '2026-11-20T11:35:51+01:00',
  days_remaining: 0,
}

const managedUser = {
  id: 'u2',
  email: 'admin-a@alpha.example.com',
  first_name: 'Ada',
  last_name: 'Alpha',
  full_name: 'Ada Alpha',
  is_active: true,
  must_change_password: false,
  last_login_at: null,
  role: { id: 'r1', code: 'school_admin', name: 'School Administrator', scope: 'school' },
  school: { id: 's1', name: 'Alpha School', code: 'ALPHA' },
}

describe('SchoolsPage', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    fetchSchools.mockResolvedValue([pendingSchool])
    fetchPlatformUsers.mockResolvedValue([managedUser])
    createSchool.mockResolvedValue({ ...pendingSchool, id: 's2', name: 'Beta School', code: 'BETA' })
    updateSchool.mockResolvedValue({ ...pendingSchool, name: 'Alpha Updated' })
    activateSchool.mockResolvedValue({ ...pendingSchool, status: 'active' })
    suspendSchool.mockResolvedValue({ ...pendingSchool, status: 'suspended' })
    reactivateSchool.mockResolvedValue({ ...pendingSchool, status: 'active' })
    createInitialSchoolAdmin.mockResolvedValue({ email: 'admin@alpha.example.com' })
    resetUserPassword.mockResolvedValue({ ...managedUser, must_change_password: true })
    getSchoolSubscription.mockResolvedValue(pendingSubscription)
    activateSchoolSubscription.mockResolvedValue(activeSubscription)
    updateSchoolSubscription.mockResolvedValue(updatedSubscription)
    renewSchoolSubscription.mockResolvedValue(renewedSubscription)
  })

  function renderAsPlatformAdmin() {
    const selectSchool = vi.fn()
    const reloadSchools = vi.fn()
    useAuth.mockReturnValue({
      user: platformUser,
      tenantContext: { scope: 'platform', school: null, selected_by_platform: false },
      selectedSchoolId: null,
      selectSchool,
      clearSchoolSelection: vi.fn(),
      reloadSchools,
    })
    render(<SchoolsPage />)
    return { selectSchool, reloadSchools }
  }

  async function openSubscriptionForm() {
    const schoolButton = await screen.findByRole('button', { name: /Alpha School/i }, { timeout: 5000 })
    await userEvent.setup({ delay: null }).click(schoolButton)
    await waitFor(() => expect(screen.queryByText('Loading subscription...')).not.toBeInTheDocument(), { timeout: 5000 })
    return screen.findByLabelText('Plan name', undefined, { timeout: 5000 })
  }

  it('confirms activation only after the server responds and refreshes the saved subscription', async () => {
    let resolveActivation
    activateSchoolSubscription.mockImplementationOnce(() => new Promise((resolve) => {
      resolveActivation = resolve
    }))
    getSchoolSubscription.mockResolvedValueOnce(pendingSubscription).mockResolvedValueOnce(activeSubscription)
    renderAsPlatformAdmin()

    const planInput = await openSubscriptionForm()
    fireEvent.change(planInput, { target: { value: 'QA Activation Plan' } })
    const activateButton = screen.getByRole('button', { name: /activate plan/i })
    fireEvent.click(activateButton)
    fireEvent.click(activateButton)

    expect(await screen.findByRole('button', { name: /activating/i })).toBeDisabled()
    expect(screen.queryByText('Subscription activated successfully')).not.toBeInTheDocument()
    expect(activateSchoolSubscription).toHaveBeenCalledTimes(1)
    expect(activateSchoolSubscription).toHaveBeenCalledWith('s1', {
      plan_name: 'QA Activation Plan',
      duration_days: 365,
      max_active_students: 0,
      max_active_teachers: 0,
      max_active_form_master_assignments: 0,
    }, expect.objectContaining({
      headers: expect.objectContaining({ 'Idempotency-Key': expect.any(String) }),
    }))

    await act(async () => {
      resolveActivation(activeSubscription)
    })

    expect(await screen.findByText('Subscription activated successfully')).toBeInTheDocument()
    expect(screen.getByText('active')).toBeInTheDocument()
    expect(screen.getByText('QA Activation Plan')).toBeInTheDocument()
    expect(screen.getByText('Days remaining:').parentElement).toHaveTextContent('30')
    expect(getSchoolSubscription).toHaveBeenCalledTimes(2)
    expect(await screen.findByRole('button', { name: /update\/activate/i })).toBeEnabled()
  }, 15000)

  it('shows a clear error and restores the button when activation fails', async () => {
    activateSchoolSubscription.mockRejectedValueOnce({
      response: { data: { detail: 'Activation service unavailable.' } },
    })
    renderAsPlatformAdmin()

    const planInput = await openSubscriptionForm()
    fireEvent.change(planInput, { target: { value: 'QA Activation Plan' } })
    fireEvent.click(screen.getByRole('button', { name: /activate plan/i }))

    expect(await screen.findByRole('alert', undefined, { timeout: 5000 })).toHaveTextContent('Activation service unavailable.')
    expect(screen.queryByText('Subscription activated successfully')).not.toBeInTheDocument()
    expect(await screen.findByRole('button', { name: /activate plan/i })).toBeEnabled()
  }, 15000)

  it('loads saved activation details when a retry reports that activation already succeeded', async () => {
    activateSchoolSubscription.mockRejectedValueOnce({
      response: { status: 409, data: { detail: 'Subscription is already activated. Use renew.' } },
    })
    getSchoolSubscription.mockResolvedValueOnce(pendingSubscription).mockResolvedValueOnce(activeSubscription)
    renderAsPlatformAdmin()

    const planInput = await openSubscriptionForm()
    fireEvent.change(planInput, { target: { value: 'QA Activation Plan' } })
    fireEvent.click(screen.getByRole('button', { name: /activate plan/i }))

    expect(await screen.findByText('Subscription activated successfully', undefined, { timeout: 5000 })).toBeInTheDocument()
    expect(screen.getByText('QA Activation Plan')).toBeInTheDocument()
    expect(screen.getByText('Starts:').parentElement).toHaveTextContent('23/11/2026, 11:35:51')
    expect(screen.getByText('Expires:').parentElement).toHaveTextContent('23/12/2026, 11:35:51')
    expect(renewSchoolSubscription).not.toHaveBeenCalled()
  }, 15000)

  it('updates an active plan through Update/Activate without calling activate', async () => {
    let resolveUpdate
    updateSchoolSubscription.mockImplementationOnce(() => new Promise((resolve) => {
      resolveUpdate = resolve
    }))
    getSchoolSubscription.mockResolvedValueOnce(activeSubscription).mockResolvedValueOnce(updatedSubscription)
    const { reloadSchools } = renderAsPlatformAdmin()

    const planInput = await openSubscriptionForm()
    expect(screen.getByRole('button', { name: /update\/activate/i })).toBeInTheDocument()
    fireEvent.change(planInput, { target: { value: 'Updated Plan' } })
    fireEvent.click(screen.getByRole('button', { name: /update\/activate/i }))

    expect(await screen.findByRole('button', { name: /updating/i })).toBeDisabled()
    expect(screen.queryByText('Subscription updated successfully')).not.toBeInTheDocument()
    await act(async () => {
      resolveUpdate(updatedSubscription)
    })
    expect(await screen.findByText('Subscription updated successfully')).toBeInTheDocument()
    expect(updateSchoolSubscription).toHaveBeenCalledTimes(1)
    expect(activateSchoolSubscription).not.toHaveBeenCalled()
    expect(renewSchoolSubscription).not.toHaveBeenCalled()
    expect(getSchoolSubscription).toHaveBeenCalledTimes(2)
    expect(screen.getByText('Plan:').parentElement).toHaveTextContent('Updated Plan')
    expect(screen.getByText('Students:').parentElement).toHaveTextContent('250')
    expect(screen.getByText('Days remaining:').parentElement).toHaveTextContent('30')
    expect(reloadSchools).toHaveBeenCalled()
  }, 15000)

  it('renews an active plan before expiry and refreshes the saved countdown', async () => {
    let resolveRenewal
    renewSchoolSubscription.mockImplementationOnce(() => new Promise((resolve) => {
      resolveRenewal = resolve
    }))
    getSchoolSubscription.mockResolvedValueOnce(activeSubscription).mockResolvedValueOnce(renewedSubscription)
    renderAsPlatformAdmin()

    await openSubscriptionForm()
    const renewButton = screen.getByRole('button', { name: /renew plan/i })
    fireEvent.click(renewButton)
    fireEvent.click(renewButton)

    expect(await screen.findByRole('button', { name: /renewing/i })).toBeDisabled()
    expect(renewSchoolSubscription).toHaveBeenCalledTimes(1)
    await act(async () => {
      resolveRenewal(renewedSubscription)
    })
    expect(await screen.findByText('Subscription renewed successfully.')).toBeInTheDocument()
    expect(screen.getByText('Plan:').parentElement).toHaveTextContent('Renewed Plan')
    expect(screen.getByText('Expires:').parentElement).toHaveTextContent('22/01/2027, 11:35:51')
    expect(screen.getByText('Days remaining:').parentElement).toHaveTextContent('60')
  }, 15000)

  it('reuses the same idempotency key when a failed renewal is retried', async () => {
    renewSchoolSubscription
      .mockRejectedValueOnce(new Error('Network Error'))
      .mockResolvedValueOnce(renewedSubscription)
    getSchoolSubscription.mockResolvedValueOnce(activeSubscription).mockResolvedValueOnce(renewedSubscription)
    renderAsPlatformAdmin()

    await openSubscriptionForm()
    await userEvent.setup({ delay: null }).click(screen.getByRole('button', { name: /renew plan/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/could not be reached/i)
    await userEvent.setup({ delay: null }).click(screen.getByRole('button', { name: /renew plan/i }))

    expect(await screen.findByText('Subscription renewed successfully.')).toBeInTheDocument()
    expect(renewSchoolSubscription).toHaveBeenCalledTimes(2)
    const firstConfig = renewSchoolSubscription.mock.calls[0][2]
    const secondConfig = renewSchoolSubscription.mock.calls[1][2]
    expect(firstConfig.headers['Idempotency-Key']).toBeTruthy()
    expect(secondConfig.headers['Idempotency-Key']).toBe(firstConfig.headers['Idempotency-Key'])
  }, 15000)

  it('renews an expired plan and shows the renewed status', async () => {
    getSchoolSubscription.mockResolvedValueOnce(expiredSubscription).mockResolvedValueOnce(renewedSubscription)
    renderAsPlatformAdmin()

    await openSubscriptionForm()
    await userEvent.setup({ delay: null }).click(screen.getByRole('button', { name: /renew plan/i }))

    expect(await screen.findByText('Subscription renewed successfully.')).toBeInTheDocument()
    expect(renewSchoolSubscription).toHaveBeenCalledTimes(1)
    expect(screen.getByText('active')).toBeInTheDocument()
    expect(screen.getByText('Days remaining:').parentElement).toHaveTextContent('60')
  }, 15000)

  it('rejects invalid subscription input before calling the server', async () => {
    getSchoolSubscription.mockResolvedValueOnce(activeSubscription)
    renderAsPlatformAdmin()

    const planInput = await openSubscriptionForm()
    fireEvent.change(planInput, { target: { value: 'Updated Plan' } })
    fireEvent.change(screen.getByLabelText('Duration (days)'), { target: { value: '0' } })
    await userEvent.setup({ delay: null }).click(screen.getByRole('button', { name: /update\/activate/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Duration must be between 1 and 3650 days.')
    expect(screen.getByLabelText('Duration (days)')).toHaveValue(0)
    expect(updateSchoolSubscription).not.toHaveBeenCalled()
    expect(renewSchoolSubscription).not.toHaveBeenCalled()
  }, 15000)

  it('syncs the tenant selection with the school whose subscription is managed', async () => {
    const { selectSchool } = renderAsPlatformAdmin()

    await openSubscriptionForm()

    expect(selectSchool).toHaveBeenCalledWith('s1')
  }, 15000)

  it('shows platform access required for non-platform users', () => {
    useAuth.mockReturnValue({
      user: { full_name: 'Teacher', role: { code: 'teacher', scope: 'school' }, school: { name: 'X' } },
      tenantContext: { school: { name: 'X' } },
      selectedSchoolId: null,
      selectSchool: vi.fn(),
      clearSchoolSelection: vi.fn(),
      reloadSchools: vi.fn(),
    })

    render(<SchoolsPage />)
    expect(screen.getByText(/platform access required/i)).toBeInTheDocument()
  })

  it('loads and manages schools for platform users', async () => {
    const user = userEvent.setup({ delay: null })
    const selectSchool = vi.fn().mockResolvedValue({})
    const clearSchoolSelection = vi.fn().mockResolvedValue({})
    const reloadSchools = vi.fn().mockResolvedValue([])

    useAuth.mockReturnValue({
      user: platformUser,
      tenantContext: { scope: 'platform', school: null, selected_by_platform: false },
      selectedSchoolId: null,
      selectSchool,
      clearSchoolSelection,
      reloadSchools,
    })

    render(<SchoolsPage />)

    expect((await screen.findAllByText('Alpha School')).length).toBeGreaterThan(0)
    expect(await screen.findByText('admin-a@alpha.example.com')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /^Activate$/i }))
    await waitFor(() => expect(activateSchool).toHaveBeenCalledWith('s1'))
    expect(await screen.findByText(/school status changed to active/i)).toBeInTheDocument()

    await user.type(screen.getByLabelText('School name', { selector: '#create-name' }), 'Beta School')
    await user.type(screen.getByLabelText('Code', { selector: '#create-code' }), 'beta')
    await user.click(screen.getByRole('button', { name: /create school/i }))
    await waitFor(() => expect(createSchool).toHaveBeenCalled())

    await user.type(screen.getByLabelText('First name', { selector: '#admin-first' }), 'Ada')
    await user.type(screen.getByLabelText('Last name', { selector: '#admin-last' }), 'Admin')
    await user.type(screen.getByLabelText('Email', { selector: '#admin-email' }), 'admin@alpha.example.com')
    await user.type(screen.getByLabelText('Password', { selector: '#admin-password' }), 'StrongPass123!')
    await user.click(screen.getByRole('button', { name: /create initial administrator/i }))
    await waitFor(() => expect(createInitialSchoolAdmin).toHaveBeenCalledWith('s1', expect.any(Object)))
  }, 15000)

  it('resets another user password for platform admin', async () => {
    const user = userEvent.setup({ delay: null })
    useAuth.mockReturnValue({
      user: platformUser,
      tenantContext: { scope: 'platform', school: null, selected_by_platform: false },
      selectedSchoolId: null,
      selectSchool: vi.fn(),
      clearSchoolSelection: vi.fn(),
      reloadSchools: vi.fn(),
    })

    render(<SchoolsPage />)
    expect(await screen.findByText('admin-a@alpha.example.com')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /reset password/i }))
    await user.type(screen.getByLabelText(/temporary password/i, { selector: '#reset-temp-u2' }), 'TempPassword123!')
    await user.type(screen.getByLabelText(/confirm temporary password/i), 'TempPassword123!')
    await user.click(screen.getByRole('button', { name: /save temporary password/i }))

    await waitFor(() =>
      expect(resetUserPassword).toHaveBeenCalledWith('u2', {
        temporary_password: 'TempPassword123!',
        confirm_temporary_password: 'TempPassword123!',
      }),
    )
    expect(await screen.findByText(/must change it at next sign-in/i)).toBeInTheDocument()
  })

  it('searches users across the full list and keeps reset targeted to the selected account', { timeout: 15000 }, async () => {
    const user = userEvent.setup({ delay: null })
    fetchPlatformUsers.mockResolvedValue([
      managedUser,
      {
        id: 'u3',
        email: 'ada.beta@example.com',
        full_name: 'Ada Alpha',
        is_active: true,
        must_change_password: false,
        role: { id: 'r1', code: 'school_admin', name: 'School Administrator', scope: 'school' },
        school: { id: 's2', name: 'Beta School', code: 'BETA' },
      },
      {
        id: 'u9',
        email: 'late.page@example.com',
        full_name: 'Zara Late',
        is_active: true,
        must_change_password: false,
        role: { id: 'r1', code: 'school_admin', name: 'School Administrator', scope: 'school' },
        school: { id: 's1', name: 'Alpha School', code: 'ALPHA' },
      },
    ])
    useAuth.mockReturnValue({
      user: platformUser,
      tenantContext: { scope: 'platform', school: null, selected_by_platform: false },
      selectedSchoolId: null,
      selectSchool: vi.fn(),
      clearSchoolSelection: vi.fn(),
      reloadSchools: vi.fn(),
    })

    render(<SchoolsPage />)
    expect(await screen.findByText('late.page@example.com')).toBeInTheDocument()

    const search = screen.getByLabelText(/search users/i)
    fireEvent.change(search, { target: { value: '  LATE ' } })
    expect(screen.getByText('late.page@example.com')).toBeInTheDocument()
    expect(screen.queryByText('admin-a@alpha.example.com')).not.toBeInTheDocument()

    await user.clear(search)
    expect(await screen.findByText('admin-a@alpha.example.com')).toBeInTheDocument()
    expect(screen.getByText('late.page@example.com')).toBeInTheDocument()

    await user.type(search, 'ada alpha')
    expect(screen.getByText('admin-a@alpha.example.com')).toBeInTheDocument()
    expect(screen.getByText('ada.beta@example.com')).toBeInTheDocument()
    expect(screen.getAllByText('Beta School').length).toBeGreaterThan(0)

    const rows = screen.getAllByRole('row').filter((row) => row.textContent?.includes('Ada Alpha'))
    expect(rows).toHaveLength(2)

    const betaRow = screen.getByText('ada.beta@example.com').closest('tr')
    await user.click(within(betaRow).getByRole('button', { name: /reset password/i }))
    await user.type(screen.getByLabelText(/temporary password/i, { selector: '#reset-temp-u3' }), 'TempPassword123!')
    await user.type(screen.getByLabelText(/confirm temporary password/i), 'TempPassword123!')
    await user.click(screen.getByRole('button', { name: /save temporary password/i }))

    await waitFor(() => expect(resetUserPassword).toHaveBeenCalledWith('u3', expect.any(Object)))

    await user.clear(search)
    await user.type(search, 'nobody')
    expect(await screen.findByText('No users match your search and filters.')).toBeInTheDocument()
  })

})
