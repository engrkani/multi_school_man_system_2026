import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { StudentsPage } from './StudentsPage'
import { useAuth } from '../hooks/useAuth'
import { fetchClassArms, fetchClassLevels, fetchSessions } from '../services/academicService'
import {
  fetchEnrollments,
  fetchGuardians,
  fetchStudentGuardians,
  fetchStudents,
} from '../services/studentService'

vi.mock('../hooks/useAuth', () => ({
  useAuth: vi.fn(),
}))

vi.mock('../services/academicService', () => ({
  fetchSessions: vi.fn(),
  fetchClassLevels: vi.fn(),
  fetchClassArms: vi.fn(),
}))

vi.mock('../services/studentService', () => ({
  fetchStudents: vi.fn(),
  createStudent: vi.fn(),
  updateStudent: vi.fn(),
  fetchGuardians: vi.fn(),
  createGuardian: vi.fn(),
  updateGuardian: vi.fn(),
  fetchStudentGuardians: vi.fn(),
  linkStudentGuardian: vi.fn(),
  updateStudentGuardian: vi.fn(),
  unlinkStudentGuardian: vi.fn(),
  fetchEnrollments: vi.fn(),
  createEnrollment: vi.fn(),
  updateEnrollment: vi.fn(),
}))

const student = {
  id: 'stu1',
  admission_number: 'ADM001',
  first_name: 'Ada',
  middle_name: null,
  last_name: 'Lovelace',
  gender: 'female',
  date_of_birth: null,
  email: 'ada@example.com',
  phone: null,
  address: null,
  photo_path: null,
  admission_date: null,
  status: 'active',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const guardian = {
  id: 'g1',
  first_name: 'Ann',
  last_name: 'Byron',
  relationship_type: 'Parent',
  phone: null,
  email: null,
  address: null,
  occupation: null,
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}
const session = { id: 'ses1', name: '2025/2026', is_active: true }
const level = { id: 'lvl1', name: 'JSS 1' }
const arm = { id: 'arm1', class_level_id: 'lvl1', name: 'A', is_active: true }
const enrollment = {
  id: 'en1',
  student_id: 'stu1',
  session_id: 'ses1',
  class_arm_id: 'arm1',
  status: 'active',
  enrolled_on: '2025-09-10',
  completed_on: null,
  remarks: null,
  session: { id: 'ses1', name: '2025/2026' },
  class_arm: { id: 'arm1', name: 'A', class_level: { name: 'JSS 1' } },
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

describe('StudentsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchStudents.mockResolvedValue([student])
    fetchGuardians.mockResolvedValue([guardian])
    fetchEnrollments.mockResolvedValue([enrollment])
    fetchStudentGuardians.mockResolvedValue([{ id: 'link1', student_id: 'stu1', guardian_id: 'g1', is_primary: true, guardian }])
    fetchSessions.mockResolvedValue([session])
    fetchClassLevels.mockResolvedValue([level])
    fetchClassArms.mockResolvedValue([arm])
  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><StudentsPage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('renders student data read-only for non-admin school users', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 's1', name: 'Alpha' } },
      tenantContext: { school: { id: 's1', name: 'Alpha' } },
    })
    render(<MemoryRouter><StudentsPage /></MemoryRouter>)

    expect((await screen.findAllByText('Ada Lovelace')).length).toBeGreaterThan(0)
    expect(screen.getByText(/read-only view/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create student/i })).not.toBeInTheDocument()
    expect(await screen.findByText(/2025\/2026 · JSS 1 A/)).toBeInTheDocument()
    expect(screen.getAllByText(/Ann Byron/).length).toBeGreaterThan(0)
  })

  it('shows create controls for school administrators', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 's1', name: 'Alpha' } },
      tenantContext: { school: { id: 's1', name: 'Alpha' } },
    })
    render(<MemoryRouter><StudentsPage /></MemoryRouter>)

    expect((await screen.findAllByText('Ada Lovelace')).length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: /create student/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create guardian/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create enrollment/i })).toBeInTheDocument()
  })
})
