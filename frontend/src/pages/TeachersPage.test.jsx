import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { TeachersPage } from './TeachersPage'
import { useAuth } from '../hooks/useAuth'
import { fetchClassArms, fetchClassLevels, fetchSessions, fetchSubjects } from '../services/academicService'
import { fetchClassTeacherAssignments } from '../services/classTeacherAssignmentService'
import {
  deleteSubjectAssignment,
  fetchSubjectAssignments,
  updateSubjectAssignment,
} from '../services/subjectAssignmentService'
import { fetchTeachers } from '../services/teacherService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/academicService', () => ({
  fetchSessions: vi.fn(),
  fetchClassLevels: vi.fn(),
  fetchClassArms: vi.fn(),
  fetchSubjects: vi.fn(),
}))
vi.mock('../services/classTeacherAssignmentService', () => ({
  fetchClassTeacherAssignments: vi.fn(),
  createClassTeacherAssignment: vi.fn(),
  updateClassTeacherAssignment: vi.fn(),
  deleteClassTeacherAssignment: vi.fn(),
}))
vi.mock('../services/subjectAssignmentService', () => ({
  fetchSubjectAssignments: vi.fn(),
  createSubjectAssignment: vi.fn(),
  updateSubjectAssignment: vi.fn(),
  deleteSubjectAssignment: vi.fn(),
}))
vi.mock('../services/teacherService', () => ({
  fetchTeachers: vi.fn(),
  createTeacher: vi.fn(),
  updateTeacher: vi.fn(),
  provisionTeacherAccount: vi.fn(),
}))

const session = { id: 'ses1', name: '2025/2026', is_active: true }
const level = { id: 'lvl1', name: 'JSS 1', code: 'JSS1', section: 'junior_secondary', level_order: 1, is_active: true }
const arm = { id: 'arm1', class_level_id: 'lvl1', name: 'A', capacity: 40, is_active: true, class_level: level }
const subject = { id: 'sub1', name: 'Mathematics', code: 'MTH', is_active: true }
const teacher = {
  id: 't1',
  user_id: null,
  staff_number: 'T-001',
  first_name: 'John',
  last_name: 'Doe',
  email: 'john@example.com',
  phone: null,
  gender: 'male',
  date_of_birth: null,
  address: null,
  qualification: null,
  employment_date: null,
  is_active: true,
}
const assignment = {
  id: 'a1',
  session_id: 'ses1',
  class_arm_id: 'arm1',
  subject_id: 'sub1',
  teacher_id: 't1',
  session,
  class_arm: arm,
  subject,
  teacher: { id: 't1', staff_number: 'T-001', first_name: 'John', last_name: 'Doe', email: 'john@example.com', is_active: true },
}

describe('TeachersPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchTeachers.mockResolvedValue([teacher])
    fetchSubjectAssignments.mockResolvedValue([assignment])
    fetchClassTeacherAssignments.mockResolvedValue([])
    fetchSessions.mockResolvedValue([session])
    fetchSubjects.mockResolvedValue([subject])
    fetchClassLevels.mockResolvedValue([level])
    fetchClassArms.mockResolvedValue([arm])
  })

  it('shows school-staff notice for platform users', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><TeachersPage /></MemoryRouter>)
    expect(screen.getByText(/available to school staff accounts/i)).toBeInTheDocument()
  })

  it('renders teachers and assignments read-only for non-admin school staff', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'principal', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><TeachersPage /></MemoryRouter>)

    expect(await screen.findByText('T-001')).toBeInTheDocument()
    expect(screen.getAllByText(/John Doe/).length).toBeGreaterThan(0)
    expect(screen.getByText(/Mathematics \(MTH\)/)).toBeInTheDocument()
    expect(screen.getAllByText(/read-only view/i).length).toBeGreaterThan(0)
    expect(screen.queryByRole('button', { name: /create teacher/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /create assignment/i })).not.toBeInTheDocument()
  })

  it('shows management controls for school admin', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><TeachersPage /></MemoryRouter>)

    expect(await screen.findByText('T-001')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /add teacher/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create assignment/i })).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: /reassign/i }).length).toBeGreaterThan(0)
    expect(screen.getByRole('button', { name: /create login account/i })).toBeInTheDocument()
    expect(screen.getByText(/no account/i)).toBeInTheDocument()
  })

  it('explains dynamic class rosters and limits assignment selectors to active records', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchSessions.mockResolvedValue([session, { id: 'ses0', name: '2024/2025', is_active: false }])
    fetchClassArms.mockResolvedValue([arm, { id: 'arm0', class_level_id: 'lvl1', name: 'B', is_active: false, class_level: level }])
    fetchSubjects.mockResolvedValue([subject, { id: 'sub0', name: 'Archived', code: 'ARC', is_active: false }])

    render(<MemoryRouter><TeachersPage /></MemoryRouter>)

    expect(await screen.findByText(/appear automatically/i)).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: '2024/2025' })).not.toBeInTheDocument()
    expect(screen.queryByRole('option', { name: /JSS 1 - B/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('option', { name: /Archived \(ARC\)/ })).not.toBeInTheDocument()
  })

  it('leaves the assignment in place when removal is cancelled', async () => {
    const user = userEvent.setup({ delay: null })
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(false)

    render(<MemoryRouter><TeachersPage /></MemoryRouter>)

    await user.click(await screen.findByRole('button', { name: 'Remove Assignment' }))
    expect(confirmSpy).toHaveBeenCalledTimes(1)
    expect(deleteSubjectAssignment).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Remove Assignment' })).toBeInTheDocument()
  })

  it('confirms removal details, refreshes, and reports success', async () => {
    const user = userEvent.setup({ delay: null })
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
    fetchSubjectAssignments
      .mockResolvedValueOnce([assignment])
      .mockResolvedValueOnce([])

    render(<MemoryRouter><TeachersPage /></MemoryRouter>)

    await user.click(await screen.findByRole('button', { name: 'Remove Assignment' }))

    await waitFor(() => expect(deleteSubjectAssignment).toHaveBeenCalledWith('a1'))
    const confirmation = confirmSpy.mock.calls[0][0]
    expect(confirmation).toContain('John Doe (T-001)')
    expect(confirmation).toContain('JSS 1 - A')
    expect(confirmation).toContain('Mathematics (MTH)')
    expect(confirmation).toContain('lose score-entry access')
    expect(await screen.findByText('Assignment removed successfully.')).toBeInTheDocument()
    await waitFor(() => expect(fetchSubjectAssignments).toHaveBeenCalledTimes(2))
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Remove Assignment' })).not.toBeInTheDocument()
    })
  })

  it('shows removal errors and allows the admin to retry', async () => {
    const user = userEvent.setup({ delay: null })
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    deleteSubjectAssignment
      .mockRejectedValueOnce(new Error('Service unavailable'))
      .mockResolvedValueOnce(undefined)

    render(<MemoryRouter><TeachersPage /></MemoryRouter>)

    await user.click(await screen.findByRole('button', { name: 'Remove Assignment' }))
    expect(await screen.findByText('Service unavailable')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Remove Assignment' }))
    await waitFor(() => expect(deleteSubjectAssignment).toHaveBeenCalledTimes(2))
    expect(await screen.findByText('Assignment removed successfully.')).toBeInTheDocument()
  })

  it('keeps the reassign workflow working', async () => {
    const user = userEvent.setup({ delay: null })
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchTeachers.mockResolvedValue([
      teacher,
      { ...teacher, id: 't2', staff_number: 'T-002', first_name: 'Ada', last_name: 'Okafor' },
    ])

    render(<MemoryRouter><TeachersPage /></MemoryRouter>)

    const reassignButton = await screen.findByRole('button', { name: 'Reassign' })
    const row = reassignButton.closest('tr')
    await user.click(reassignButton)
    await user.selectOptions(within(row).getByRole('combobox'), 't2')
    await user.click(within(row).getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(updateSubjectAssignment).toHaveBeenCalledWith('a1', { teacher_id: 't2' })
    })
  })
})
