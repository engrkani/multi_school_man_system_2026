import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { PaymentsPage } from './PaymentsPage'
import { useAuth } from '../hooks/useAuth'
import { fetchStudentFees } from '../services/feeService'
import { fetchPayments } from '../services/paymentService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/feeService', () => ({ fetchStudentFees: vi.fn() }))
vi.mock('../services/paymentService', () => ({
  fetchPayments: vi.fn(),
  createPayment: vi.fn(),
  downloadPaymentReceipt: vi.fn(),
}))

const fee = {
  id: 'f1',
  balance: '5000.00',
  status: 'pending',
  enrollment: { student: { first_name: 'Ada', last_name: 'Lovelace' } },
  fee_structure: { category: { name: 'Tuition' }, class_level: { name: 'JSS 1' }, term: { name: 'first' } },
}
const payment = {
  id: 'p1',
  student_fee_id: 'f1',
  amount: '2000.00',
  method: 'cash',
  reference: 'REF-1',
  receipt_number: 'RCPT-1',
  paid_on: '2026-01-10',
}

describe('PaymentsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchStudentFees.mockResolvedValue([fee])
    fetchPayments.mockResolvedValue([payment])
  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><PaymentsPage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('renders payments read-only for users without record access', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><PaymentsPage /></MemoryRouter>)

    expect(await screen.findByText(/RCPT-1/)).toBeInTheDocument()
    expect(screen.getAllByText(/Ada Lovelace/).length).toBeGreaterThan(0)
    expect(screen.getByText(/read-only view/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /record payment/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /receipt/i })).toBeInTheDocument()
  })

  it('shows record controls for accountant', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'accountant', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><PaymentsPage /></MemoryRouter>)

    expect(await screen.findByText(/RCPT-1/)).toBeInTheDocument()
    expect(screen.getByLabelText(/student fee/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/reference/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /record payment/i })).toBeInTheDocument()
  })
})
