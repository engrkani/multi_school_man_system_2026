import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { FeesPage } from './FeesPage'
import { useAuth } from '../hooks/useAuth'
import { fetchClassLevels, fetchSessions, fetchTerms } from '../services/academicService'
import { fetchEnrollments } from '../services/studentService'
import {
  fetchFeeCategories,
  fetchFeeStructures,
  fetchFeeSummary,
  fetchStudentFees,
} from '../services/feeService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/academicService', () => ({
  fetchSessions: vi.fn(),
  fetchTerms: vi.fn(),
  fetchClassLevels: vi.fn(),
}))
vi.mock('../services/studentService', () => ({ fetchEnrollments: vi.fn() }))
vi.mock('../services/feeService', () => ({
  fetchFeeCategories: vi.fn(),
  createFeeCategory: vi.fn(),
  updateFeeCategory: vi.fn(),
  fetchFeeStructures: vi.fn(),
  createFeeStructure: vi.fn(),
  updateFeeStructure: vi.fn(),
  allocateFeeStructure: vi.fn(),
  fetchStudentFees: vi.fn(),
  createStudentFee: vi.fn(),
  updateStudentFee: vi.fn(),
  fetchFeeSummary: vi.fn(),
}))

const session = { id: 'ses1', name: '2025/2026' }
const term = { id: 't1', session_id: 'ses1', name: 'first' }
const level = { id: 'lvl1', name: 'JSS 1' }
const enrollment = {
  id: 'en1',
  student: { first_name: 'Ada', last_name: 'Lovelace' },
  session: { id: 'ses1', name: '2025/2026' },
  class_arm: { id: 'arm1', name: 'A', class_level: { name: 'JSS 1' } },
}
const category = { id: 'cat1', name: 'Tuition', code: 'TUI', description: null, is_active: true }
const structure = {
  id: 'st1',
  session_id: 'ses1',
  term_id: 't1',
  class_level_id: 'lvl1',
  category_id: 'cat1',
  amount: '5000.00',
  is_mandatory: true,
  due_date: null,
  category: { name: 'Tuition' },
  class_level: { name: 'JSS 1' },
  term: { name: 'first' },
  session: { name: '2025/2026' },
}
const fee = {
  id: 'f1',
  enrollment_id: 'en1',
  fee_structure_id: 'st1',
  amount_due: '5000.00',
  amount_paid: '0.00',
  balance: '5000.00',
  status: 'pending',
  enrollment: { student: { first_name: 'Ada', last_name: 'Lovelace' } },
  fee_structure: { category: { name: 'Tuition' }, class_level: { name: 'JSS 1' }, term: { name: 'first' } },
}
const summary = {
  student_fee_count: 1,
  total_due: '5000.00',
  total_paid: '0.00',
  total_balance: '5000.00',
  pending: 1,
  partial: 0,
  paid: 0,
  waived: 0,
}

describe('FeesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchSessions.mockResolvedValue([session])
    fetchTerms.mockResolvedValue([term])
    fetchClassLevels.mockResolvedValue([level])
    fetchEnrollments.mockResolvedValue([enrollment])
    fetchFeeCategories.mockResolvedValue([category])
    fetchFeeStructures.mockResolvedValue([structure])
    fetchStudentFees.mockResolvedValue([fee])
    fetchFeeSummary.mockResolvedValue(summary)
  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><FeesPage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('renders fees read-only for users without manage access', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'accountant', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><FeesPage /></MemoryRouter>)

    expect((await screen.findAllByText(/Tuition/)).length).toBeGreaterThan(0)
    expect((await screen.findAllByText(/Ada Lovelace/)).length).toBeGreaterThan(0)
    expect(screen.getByText(/read-only/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create category/i })).not.toBeInTheDocument()
  })

  it('shows management controls for school admin', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><FeesPage /></MemoryRouter>)

    expect((await screen.findAllByText(/Tuition/)).length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: /create category/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create structure/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /allocate/i })).toBeInTheDocument()
  })
})
