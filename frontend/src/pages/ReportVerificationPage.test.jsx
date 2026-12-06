import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ReportVerificationPage } from './ReportVerificationPage'
import { fetchReportVerification } from '../services/reportVerificationService'

vi.mock('../services/reportVerificationService', () => ({
  fetchReportVerification: vi.fn(),
}))

const verification = {
  school_name: 'Alpha Secondary School',
  class_name: 'JSS 1 A',
  term_name: 'First Term',
  session_name: '2025/2026',
  report_type: 'student',
  generated_at: '2026-01-02T10:00:00Z',
  approvals: [
    {
      label: "Form Master's signature",
      status: 'recorded',
      detail: 'Recorded',
      image_url: '/api/v1/report-verification/opaque-ref/assets/form_master_signature',
    },
    {
      label: "Head Teacher's signature",
      status: 'recorded',
      detail: 'Recorded',
      image_url: '/api/v1/report-verification/opaque-ref/assets/principal_signature',
    },
    {
      label: 'School stamp',
      status: 'recorded',
      detail: 'Recorded',
      image_url: '/api/v1/report-verification/opaque-ref/assets/school_stamp',
    },
  ],
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/verify/opaque-ref']}>
      <Routes>
        <Route path="/verify/:reference" element={<ReportVerificationPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('ReportVerificationPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders report context and approval items for a valid reference', async () => {
    fetchReportVerification.mockResolvedValue(verification)

    renderPage()

    expect(await screen.findByText('Alpha Secondary School')).toBeInTheDocument()
    expect(fetchReportVerification).toHaveBeenCalledWith('opaque-ref')
    expect(screen.getByText('JSS 1 A')).toBeInTheDocument()
    expect(screen.getByText('First Term')).toBeInTheDocument()
    expect(screen.getByText('2025/2026')).toBeInTheDocument()
    expect(screen.getByText("Form Master's signature")).toBeInTheDocument()
    const images = screen.getAllByRole('img')
    expect(images).toHaveLength(3)
    expect(images[0]).toHaveAttribute(
      'src',
      '/api/v1/report-verification/opaque-ref/assets/form_master_signature',
    )
    expect(images[1]).toHaveAttribute(
      'src',
      '/api/v1/report-verification/opaque-ref/assets/principal_signature',
    )
    expect(images[2]).toHaveAttribute(
      'src',
      '/api/v1/report-verification/opaque-ref/assets/school_stamp',
    )
  })

  it('shows an invalid-link message for a missing verification record', async () => {
    fetchReportVerification.mockRejectedValueOnce({
      response: { status: 404, data: { detail: 'Verification link not found.' } },
    })

    renderPage()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'This verification link is not valid.',
    )
  })
})
