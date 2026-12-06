import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { WelcomePage } from './WelcomePage'

function renderWelcome() {
  return render(
    <MemoryRouter>
      <WelcomePage />
    </MemoryRouter>,
  )
}

describe('WelcomePage', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders public portal links and the registration call to action', () => {
    renderWelcome()

    expect(screen.getByRole('link', { name: /edusphere home/i })).toHaveAttribute('href', '/')
    expect(screen.getAllByRole('link', { name: /register your school/i })[0]).toHaveAttribute('href', '/modules/schools')

    expect(screen.getAllByRole('link', { name: /staff sign in/i })[0]).toHaveAttribute('href', '/login')
    expect(screen.getAllByRole('link', { name: /student results/i })[0]).toHaveAttribute('href', '/student-portal/login')
    expect(screen.getByRole('link', { name: /check my results/i })).toHaveAttribute('href', '/student-portal/login')
  })

  it('sets landing page metadata', () => {
    renderWelcome()

    expect(document.title).toMatch(/manage your school from enrolment to report cards/i)
    expect(document.querySelector('meta[name="description"]')?.content).toMatch(/register students, assign teachers/i)
  })

  it('uses semantic landmark structure', () => {
    renderWelcome()

    expect(screen.getByRole('banner')).toBeInTheDocument()
    expect(screen.getByRole('main')).toBeInTheDocument()
    expect(screen.getByRole('contentinfo')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: /from enrolment to report cards/i })).toBeInTheDocument()
  })

  it('keeps content visible without reveal animations when reduced motion is requested', () => {
    vi.stubGlobal('matchMedia', (query) => ({
      matches: query === '(prefers-reduced-motion: reduce)',
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    }))

    renderWelcome()

    const revealRoot = document.querySelector('.landing-motion-ready')
    expect(revealRoot).toBeNull()
    expect(screen.getAllByText(/Register students individually or prepare records in bulk/i)).toHaveLength(1)
  })
})
