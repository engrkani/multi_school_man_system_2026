import { render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import App from './App'
import { logoutSession, refreshSession } from './services/authService'
import { fetchDatabaseHealth, fetchHealth } from './services/healthService'
import { fetchSchools } from './services/platformService'
import { fetchStudentPortalMe } from './services/studentPortalService'
import { fetchTenantContext } from './services/tenantService'
import { fetchReportVerification } from './services/reportVerificationService'


vi.mock('./services/healthService', () => ({
  fetchHealth: vi.fn(),
  fetchDatabaseHealth: vi.fn(),
}))

vi.mock('./services/authService', () => ({
  login: vi.fn(),
  logoutSession: vi.fn(),
  refreshSession: vi.fn(),
  fetchCurrentUser: vi.fn(),
}))

vi.mock('./services/tenantService', () => ({
  fetchTenantContext: vi.fn(),
}))

vi.mock('./services/platformService', () => ({
  fetchSchools: vi.fn(),
}))

vi.mock('./services/studentPortalService', () => ({
  fetchStudentPortalMe: vi.fn(),
  studentPortalLogin: vi.fn(),
}))

vi.mock('./services/reportVerificationService', () => ({
  fetchReportVerification: vi.fn(),
}))


const schoolUser = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@alpha.example.com',
  first_name: 'Ada',
  last_name: 'Admin',
  full_name: 'Ada Admin',
  is_active: true,
  last_login_at: null,
  role: {
    id: '22222222-2222-2222-2222-222222222222',
    code: 'school_admin',
    name: 'School Administrator',
    scope: 'school',
  },
  school: {
    id: '33333333-3333-3333-3333-333333333333',
    name: 'Alpha Secondary School',
    code: 'ALPHA',
    status: 'active',
  },
}

describe('App', () => {
  beforeEach(() => {
    window.history.pushState({}, '', '/')
    localStorage.clear()

    fetchHealth.mockResolvedValue({
      status: 'ok',
      service: 'EduSphere API',
      version: '0.1.0',
      environment: 'testing',
      timestamp: '2026-11-03T08:00:00Z',
    })
    fetchDatabaseHealth.mockResolvedValue({
      status: 'ok',
      database: 'connected',
      checked_at: '2026-11-03T08:00:00Z',
    })
    logoutSession.mockResolvedValue(undefined)
    fetchTenantContext.mockResolvedValue({
      scope: 'school',
      school: schoolUser.school,
      user: {
        id: schoolUser.id,
        email: schoolUser.email,
        full_name: schoolUser.full_name,
        role_code: schoolUser.role.code,
        role_scope: schoolUser.role.scope,
      },
      selected_by_platform: false,
    })
    fetchSchools.mockResolvedValue([])
    fetchStudentPortalMe.mockRejectedValue(new Error('No portal session'))
  })


  it('renders the public landing page at the root route', async () => {
    refreshSession.mockRejectedValue(new Error('No session'))

    render(<App />)

    expect(
      await screen.findByRole('heading', { name: /from enrolment to report cards/i }),
    ).toBeInTheDocument()
  })

  it('renders the public report verification page without a staff session', async () => {
    refreshSession.mockRejectedValue(new Error('No session'))
    fetchReportVerification.mockResolvedValue({
      school_name: 'Alpha Secondary School',
      class_name: 'JSS 1 A',
      term_name: 'First Term',
      session_name: '2025/2026',
      approvals: [],
    })
    window.history.pushState({}, '', '/verify/opaque-ref')

    render(<App />)

    expect(await screen.findByText('Alpha Secondary School')).toBeInTheDocument()
    expect(fetchReportVerification).toHaveBeenCalledWith('opaque-ref')
  })

  it('redirects unauthenticated users to the login page from protected routes', async () => {
    window.history.pushState({}, '', '/overview')
    refreshSession.mockRejectedValue(new Error('No session'))

    render(<App />)

    expect(await screen.findByRole('heading', { name: /sign in to edusphere/i })).toBeInTheDocument()
  })

  it('shows a home link on both login screens', async () => {
    refreshSession.mockRejectedValue(new Error('No session'))

    window.history.pushState({}, '', '/login')
    const staff = render(<App />)
    expect(await screen.findByRole('link', { name: /back to home/i })).toHaveAttribute('href', '/')
    staff.unmount()

    window.history.pushState({}, '', '/student-portal/login')
    render(<App />)
    expect(await screen.findByRole('link', { name: /back to home/i })).toHaveAttribute('href', '/')
  })

  it('restores an authenticated session and renders the overview', async () => {
    window.history.pushState({}, '', '/overview')
    refreshSession.mockResolvedValue({

      access_token: 'access-token',
      refresh_token: 'refresh-token',
      token_type: 'bearer',
      expires_in: 1800,
      user: schoolUser,
    })

    render(<App />)

    expect(
      await screen.findByRole('heading', {
        name: /a secure operating system for multi-school secondary education/i,
      }),
    ).toBeInTheDocument()
    expect(screen.getByText(/Phase 21 — Backend APIs complete/i)).toBeInTheDocument()
    expect(screen.getByText(/foundation checks/i)).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getAllByText('Operational')).toHaveLength(3)
    })
  })
})
