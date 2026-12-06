import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AcademicsPage } from './AcademicsPage'
import { useAuth } from '../hooks/useAuth'
import {
  fetchClassArms,
  fetchClassLevels,
  fetchSessions,
  fetchSubjects,
  fetchTerms,
} from '../services/academicService'

vi.mock('../hooks/useAuth', () => ({
  useAuth: vi.fn(),
}))

vi.mock('../services/academicService', () => ({
  fetchSessions: vi.fn(),
  createSession: vi.fn(),
  updateSession: vi.fn(),
  activateSession: vi.fn(),
  fetchTerms: vi.fn(),
  createTerm: vi.fn(),
  updateTerm: vi.fn(),
  activateTerm: vi.fn(),
  fetchClassLevels: vi.fn(),
  createClassLevel: vi.fn(),
  updateClassLevel: vi.fn(),
  fetchClassArms: vi.fn(),
  createClassArm: vi.fn(),
  updateClassArm: vi.fn(),
  fetchSubjects: vi.fn(),
  createSubject: vi.fn(),
  updateSubject: vi.fn(),
}))

const session = {
  id: 'ses1',
  name: '2025/2026',
  start_date: '2025-09-01',
  end_date: '2026-07-31',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const term = {
  id: 't1',
  session_id: 'ses1',
  name: 'first',
  start_date: '2025-09-01',
  end_date: '2025-12-20',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const level = {
  id: 'lvl1',
  name: 'JSS 1',
  code: 'JSS1',
  section: 'junior_secondary',
  level_order: 1,
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const arm = {
  id: 'arm1',
  class_level_id: 'lvl1',
  name: 'A',
  capacity: 40,
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const subject = {
  id: 'sub1',
  name: 'Mathematics',
  code: 'MTH',
  description: null,
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

describe('AcademicsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchSessions.mockResolvedValue([session])
    fetchTerms.mockResolvedValue([term])
    fetchClassLevels.mockResolvedValue([level])
    fetchClassArms.mockResolvedValue([arm])
    fetchSubjects.mockResolvedValue([subject])
  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })

    render(<MemoryRouter><AcademicsPage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('renders academic data read-only for non-admin school users', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 's1', name: 'Alpha' } },
      tenantContext: { school: { id: 's1', name: 'Alpha' } },
    })

    render(<MemoryRouter><AcademicsPage /></MemoryRouter>)

    expect(await screen.findByText('2025/2026')).toBeInTheDocument()
    expect(screen.getByText(/First term/i)).toBeInTheDocument()
    expect(screen.getByText('JSS 1')).toBeInTheDocument()
    expect(screen.getByText('Mathematics')).toBeInTheDocument()
    expect(screen.getByText(/read-only view/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create session/i })).not.toBeInTheDocument()
  })

  it('shows create controls for school administrators', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 's1', name: 'Alpha' } },
      tenantContext: { school: { id: 's1', name: 'Alpha' } },
    })

    render(<MemoryRouter><AcademicsPage /></MemoryRouter>)

    expect(await screen.findByText('2025/2026')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create session/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create term/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create level/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create arm/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create subject/i })).toBeInTheDocument()
    const sectionSelect = screen.getByLabelText(/^section$/i)
    expect(sectionSelect).toBeInTheDocument()
    expect(screen.getAllByRole('option', { name: 'Nursery' }).length).toBeGreaterThan(0)
    expect(screen.getAllByRole('option', { name: 'Primary' }).length).toBeGreaterThan(0)
  })
})
