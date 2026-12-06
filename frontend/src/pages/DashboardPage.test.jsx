import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { DashboardPage } from './DashboardPage'
import { useAuth } from '../hooks/useAuth'
import { fetchDashboard } from '../services/dashboardService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/dashboardService', () => ({ fetchDashboard: vi.fn() }))

class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
vi.stubGlobal('ResizeObserver', ResizeObserver)

const dashboard = {
  generated_at: '2026-11-20T10:00:00Z',
  trend_months: 6,
  overview: {
    students: 50, active_students: 48, enrollments: 60, active_enrollments: 55,
    teachers: 10, active_teachers: 9, subjects: 12, active_subjects: 12,
    class_arms: 6, active_class_arms: 6, fee_structures: 4, student_fees: 120,
    payments: 30, published_results: 40, generated_reports: 5,
  },
  attendance: {
    total_records: 200, present: 170, absent: 20, late: 5, excused: 5, attendance_rate: '87.50',
    trend: [{ period: '2026-06', total: 30, present: 25, absent: 3, late: 1, excused: 1, attendance_rate: '86.67' }],
  },
  finance: {
    student_fee_count: 120, total_due: '600000.00', total_paid: '300000.00', total_balance: '300000.00',
    collection_rate: '50.00', pending: 60, partial: 30, paid: 20, waived: 10,
    payment_trend: [{ period: '2026-06', payment_count: 5, total_amount: '50000.00' }],
    payments_by_method: [{ method: 'cash', payment_count: 5, total_amount: '50000.00' }],
  },
  results: {
    pass_mark: '50.00', published_results: 40, passed_results: 30, pass_rate: '75.00',
    results_by_status: [{ status: 'published', count: 40 }],
    grade_distribution: [{ grade: 'A', count: 10 }],
    subject_performance: [{ id: 's1', label: 'Maths', result_count: 20, average_score: '70.00' }],
    class_performance: [{ id: 'c1', label: 'JSS 1', result_count: 20, average_score: '68.00' }],
  },
  reports: {
    total_reports: 5, student_reports: 3, class_reports: 2, total_students_printed: 80,
    reports_by_type: [{ report_type: 'student', count: 3 }],
  },
}

describe('DashboardPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchDashboard.mockResolvedValue(dashboard)
  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><DashboardPage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('renders dashboard aggregates for school users', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><DashboardPage /></MemoryRouter>)

    expect(await screen.findByText(/school-scoped overview/i)).toBeInTheDocument()
    expect(screen.getByText('87.50%')).toBeInTheDocument()
    expect(screen.getByText('50.00%')).toBeInTheDocument()
    expect(screen.getByText('75.00%')).toBeInTheDocument()
    expect(screen.getAllByText('Maths').length).toBeGreaterThan(0)
    expect(screen.getByLabelText(/trend months/i)).toBeInTheDocument()
  })

  it('shows error state when loading fails', async () => {
    fetchDashboard.mockRejectedValue(new Error('boom'))
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><DashboardPage /></MemoryRouter>)
    expect(await screen.findByText(/dashboard error/i)).toBeInTheDocument()
  })
})
