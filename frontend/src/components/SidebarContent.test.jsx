import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import { SidebarContent } from './SidebarContent'
import { useAuth } from '../hooks/useAuth'

vi.mock('../hooks/useAuth', () => ({ useAuth: vi.fn() }))

describe('SidebarContent', () => {
  it('shows Results and Reports to teachers', () => {
    useAuth.mockReturnValue({
      user: {
        role: { code: 'teacher', scope: 'school' },
        school: { id: 'sc1' },
        must_change_password: false,
      },
    })

    render(<MemoryRouter><SidebarContent /></MemoryRouter>)

    expect(screen.getByRole('link', { name: /teacher home/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /results/i })).toHaveAttribute('href', '/modules/results')
    expect(screen.getByRole('link', { name: /reports/i })).toHaveAttribute('href', '/modules/reports')
  })
})
