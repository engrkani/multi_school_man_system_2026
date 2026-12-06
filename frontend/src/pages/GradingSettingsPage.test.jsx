import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { GradingSettingsPage } from './GradingSettingsPage'
import { useAuth } from '../hooks/useAuth'
import { fetchClassLevels, fetchSessions, fetchTerms } from '../services/academicService'
import {
  createAssessmentConfig,
  fetchAssessmentConfigs,
  updateAssessmentConfig,
} from '../services/resultService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/academicService', () => ({
  fetchSessions: vi.fn(),
  fetchTerms: vi.fn(),
  fetchClassLevels: vi.fn(),
}))
vi.mock('../services/resultService', () => ({
  fetchAssessmentConfigs: vi.fn(),
  createAssessmentConfig: vi.fn(),
  updateAssessmentConfig: vi.fn(),
}))

const session = { id: 'ses1', name: '2026/2027', is_active: true }
const term = { id: 't1', session_id: 'ses1', name: 'First', is_active: true }
const level = { id: 'lvl1', name: 'Nursery 1', section: 'nursery' }

const config = {
  id: 'cfg1',
  school_id: 'sc1',
  name: 'Primary assessment settings',
  class_section: 'primary',
  session_id: 'ses1',
  term_id: 't1',
  class_level_id: null,
  grading_scale_id: 'gs1',
  grading_mode: 'numerical',
  minimum_passing_score: '40.00',
  max_obtainable_score: '100.00',
  show_class_position: true,
  is_active: true,
  next_resumption_date: null,
  principal_remark_title: "Head Teacher's Remark",
  components: [
    { id: 'c1', name: 'First Continuous Assessment', code: 'CA1', component_type: 'continuous_assessment', max_score: '10.00', sort_order: 1, is_active: true },
    { id: 'c2', name: 'Second Continuous Assessment', code: 'CA2', component_type: 'continuous_assessment', max_score: '10.00', sort_order: 2, is_active: true },
    { id: 'c3', name: 'Third Continuous Assessment', code: 'CA3', component_type: 'continuous_assessment', max_score: '10.00', sort_order: 3, is_active: true },
    { id: 'c4', name: 'Examination', code: 'EXAM', component_type: 'examination', max_score: '70.00', sort_order: 4, is_active: true },
  ],
  grade_bands: [
    { id: 'b1', grade: 'A', min_score: '75.00', max_score: '100.00', remark: 'Excellent', sort_order: 1 },
    { id: 'b2', grade: 'B', min_score: '65.00', max_score: '74.99', remark: 'Very Good', sort_order: 2 },
    { id: 'b3', grade: 'C', min_score: '55.00', max_score: '64.99', remark: 'Good', sort_order: 3 },
    { id: 'b4', grade: 'D', min_score: '45.00', max_score: '54.99', remark: 'Fair', sort_order: 4 },
    { id: 'b5', grade: 'E', min_score: '40.00', max_score: '44.99', remark: 'Pass', sort_order: 5 },
    { id: 'b6', grade: 'F', min_score: '0.00', max_score: '39.99', remark: 'Fail', sort_order: 6 },
  ],
  performance_remarks: [
    { id: 'p1', min_score: '95.00', max_score: '100.00', remark: 'Outstanding performance. Keep it up!', sort_order: 1, is_active: true },
    { id: 'p2', min_score: '0.00', max_score: '94.99', remark: 'Keep improving.', sort_order: 2, is_active: true },
  ],
}

describe('GradingSettingsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    fetchAssessmentConfigs.mockResolvedValue([])
    fetchSessions.mockResolvedValue([session])
    fetchTerms.mockResolvedValue([term])
    fetchClassLevels.mockResolvedValue([level])
    createAssessmentConfig.mockResolvedValue({ id: 'cfg-new', name: 'Nursery assessment settings' })
    updateAssessmentConfig.mockResolvedValue({ id: 'cfg1', name: config.name })
  })

  it('blocks non-admin users', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><GradingSettingsPage /></MemoryRouter>)
    expect(screen.getByText(/only school administrators/i)).toBeInTheDocument()
  })

  it('creates a configuration with default components, bands, and remarks', async () => {
    const user = userEvent.setup()
    render(<MemoryRouter><GradingSettingsPage /></MemoryRouter>)

    expect(await screen.findByDisplayValue('First Continuous Assessment')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText('Term')).toHaveValue('t1'))
    expect(screen.getByText(/active total: 100.00 \/ 100.00/i)).toBeInTheDocument()
    expect(screen.getAllByRole('columnheader', { name: /max score/i }).length).toBeGreaterThan(0)

    await user.click(screen.getByRole('button', { name: /save assessment configuration/i }))

    await waitFor(() => expect(createAssessmentConfig).toHaveBeenCalledTimes(1))
    const payload = createAssessmentConfig.mock.calls[0][0]
    expect(payload.class_section).toBe('nursery')
    expect(payload.session_id).toBe('ses1')
    expect(payload.term_id).toBe('t1')
    expect(payload.components.map((item) => item.code)).toEqual(['CA1', 'CA2', 'CA3', 'EXAM'])
    expect(payload.components.reduce((total, item) => total + item.max_score, 0)).toBe(100)
    expect(payload.grade_bands[0]).toMatchObject({
      grade: 'A',
      min_score: 75,
      max_score: 100,
      interpretation: 'Excellent',
    })
    expect(payload.performance_remarks[0]).toMatchObject({ min_score: 95, max_score: 100 })
    expect(updateAssessmentConfig).not.toHaveBeenCalled()
  })

  it('updates the configuration matching the selected section and period', async () => {
    fetchAssessmentConfigs.mockResolvedValue([config])
    const user = userEvent.setup()
    render(<MemoryRouter><GradingSettingsPage /></MemoryRouter>)

    expect(await screen.findByDisplayValue('First Continuous Assessment')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText('Term')).toHaveValue('t1'))
    await user.selectOptions(screen.getByLabelText('Section'), 'primary')
    expect(await screen.findByText(/editing the configuration matching this section/i)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /save assessment configuration/i }))

    await waitFor(() => expect(updateAssessmentConfig).toHaveBeenCalledTimes(1))
    expect(updateAssessmentConfig).toHaveBeenCalledWith(
      'cfg1',
      expect.objectContaining({ grading_scale_id: 'gs1', class_section: 'primary' }),
    )
    expect(createAssessmentConfig).not.toHaveBeenCalled()
  })

  it('prevents saving when the component total is not 100', async () => {
    const user = userEvent.setup()
    render(<MemoryRouter><GradingSettingsPage /></MemoryRouter>)

    const examScore = await screen.findByLabelText('Component 4 max score')
    await user.clear(examScore)
    await user.type(examScore, '60')

    expect(await screen.findByText(/active component maximum scores must add up to 100 before you can save/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /save assessment configuration/i })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: /save assessment configuration/i }))
    expect(createAssessmentConfig).not.toHaveBeenCalled()
  })

  it('saves nursery competency mode when selected', async () => {
    const user = userEvent.setup()
    render(<MemoryRouter><GradingSettingsPage /></MemoryRouter>)

    expect(await screen.findByDisplayValue('First Continuous Assessment')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText('Term')).toHaveValue('t1'))
    await user.click(screen.getByRole('checkbox', { name: /use competency grading mode/i }))
    await user.click(screen.getByRole('button', { name: /save assessment configuration/i }))

    await waitFor(() => expect(createAssessmentConfig).toHaveBeenCalledTimes(1))
    expect(createAssessmentConfig.mock.calls[0][0].grading_mode).toBe('competency')
  })
})
