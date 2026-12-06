import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'

import { beforeEach, describe, expect, it, vi } from 'vitest'

import { SchoolSettingsPage } from './SchoolSettingsPage'
import { useAuth } from '../hooks/useAuth'
import {
  fetchSchoolLogo,
  fetchSchoolSettings,
  uploadSchoolLogo,
} from '../services/schoolSettingsService'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))
vi.mock('../services/schoolSettingsService', () => ({
  fetchSchoolLogo: vi.fn(),
  fetchSchoolSettings: vi.fn(),
  updateSchoolSettings: vi.fn(),
  uploadSchoolLogo: vi.fn(),
}))


const settings = {
  result_pass_mark: '40.00',
  show_class_position: true,
  show_subject_position: false,
  show_attendance: true,
  principal_signature_path: null,
  school_stamp_path: '/stamp.png',
  logo_path: 'logos/school-a.png',
  logo_url: '/api/v1/school/logo',
  report_card_footer_note: 'Keep up the good work',

}

describe('SchoolSettingsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchSchoolSettings.mockResolvedValue(settings)
    fetchSchoolLogo.mockResolvedValue('blob:school-logo')
    uploadSchoolLogo.mockResolvedValue(settings)

  })

  it('prompts platform users to select a school context', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'platform_super_admin', scope: 'platform' } },
      tenantContext: null,
    })
    render(<MemoryRouter><SchoolSettingsPage /></MemoryRouter>)
    expect(screen.getByText(/select a school context/i)).toBeInTheDocument()
  })

  it('blocks non-admin school users', () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'teacher', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><SchoolSettingsPage /></MemoryRouter>)
    expect(screen.getByText(/only school administrators/i)).toBeInTheDocument()
  })

  it('loads and displays settings for school admin', async () => {
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><SchoolSettingsPage /></MemoryRouter>)

    expect(await screen.findByLabelText(/result pass mark/i)).toHaveValue(40)
    expect(screen.getByLabelText(/show class position/i)).toBeChecked()
    expect(screen.getByLabelText(/show subject position/i)).not.toBeChecked()
    expect(screen.getByLabelText(/report card footer note/i)).toHaveValue('Keep up the good work')
    expect(screen.getByText('/stamp.png')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /save settings/i })).toBeInTheDocument()
    expect(await screen.findByAltText(/school logo preview/i)).toBeInTheDocument()
  })

  it('uploads a replacement school logo', async () => {
    const user = userEvent.setup()
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    render(<MemoryRouter><SchoolSettingsPage /></MemoryRouter>)

    const file = new File(['logo-bytes'], 'logo.png', { type: 'image/png' })
    await user.upload(await screen.findByLabelText(/school logo/i), file)
    await user.click(screen.getByRole('button', { name: /upload logo/i }))

    await waitFor(() => {
      expect(uploadSchoolLogo).toHaveBeenCalledWith(file)
    })
    expect(await screen.findByText(/school logo uploaded/i)).toBeInTheDocument()
  })

  it('keeps the saved logo preview when a replacement upload fails', async () => {
    const user = userEvent.setup()
    useAuth.mockReturnValue({
      user: { role: { code: 'school_admin', scope: 'school' }, school: { id: 'sc1' } },
      tenantContext: { school: { id: 'sc1', name: 'Alpha' } },
    })
    uploadSchoolLogo.mockRejectedValueOnce({
      response: { data: { detail: 'Please upload a PNG or JPEG image.' } },
    })
    render(<MemoryRouter><SchoolSettingsPage /></MemoryRouter>)

    const preview = await screen.findByAltText(/school logo preview/i)
    const file = new File(['not-a-valid-image'], 'logo.png', { type: 'image/png' })
    await user.upload(await screen.findByLabelText(/school logo/i), file)
    await user.click(screen.getByRole('button', { name: /upload logo/i }))

    expect(await screen.findByText(/please upload a png or jpeg image/i)).toBeInTheDocument()
    expect(screen.getByAltText(/school logo preview/i)).toBe(preview)
    expect(fetchSchoolLogo).toHaveBeenCalledTimes(1)
  })
})

