import { BookOpen, LogOut, Menu, UserCircle } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'

import { BrandLogo } from './BrandLogo'
import { HealthStatusPill } from './HealthStatusPill'
import { Button } from './ui/Button'
import { useAuth } from '../hooks/useAuth'
import { useSystemHealth } from '../hooks/useSystemHealth'
import { CURRENT_BACKEND_PHASE, getPageLabel } from '../utils/navigation'
import { apiDocsUrl } from '../services/apiClient'

export function Topbar({ onOpenMenu }) {
  const location = useLocation()
  const { api, database } = useSystemHealth()
  const {
    user,
    tenantContext,
    schools,
    selectedSchoolId,
    selectSchool,
    clearSchoolSelection,
    signOut,
  } = useAuth()
  const pageLabel = getPageLabel(location.pathname)
  const isPlatformUser = user?.role?.scope === 'platform'
  const mustChange = Boolean(user?.must_change_password)
  const schoolLabel =
    tenantContext?.school?.name ||
    user?.school?.name ||
    (isPlatformUser ? 'Platform context' : 'No school context')

  async function handleSchoolChange(event) {
    const value = event.target.value
    try {
      if (!value) {
        await clearSchoolSelection()
      } else {
        await selectSchool(value)
      }
    } catch {
      // Keep current selection if the server rejects the change.
    }
  }

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur">
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
        {!mustChange ? (
          <button
            type="button"
            onClick={onOpenMenu}
            className="inline-flex h-10 w-10 items-center justify-center rounded-lg text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-500 lg:hidden"
            aria-label="Open navigation menu"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </button>
        ) : null}

        <BrandLogo compact className="lg:hidden" />
        <span className="text-sm font-semibold tracking-tight text-slate-900 lg:hidden">
          EduSphere
        </span>

        <div className="hidden min-w-0 items-center gap-2 text-sm lg:flex">
          <span className="text-slate-500">Platform</span>
          <span className="text-slate-300">/</span>
          <span className="truncate font-semibold text-slate-900">{pageLabel}</span>
        </div>

        <div className="ml-auto flex items-center gap-2 sm:gap-3">
          <span className="hidden rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500 xl:inline-flex">
            Phase {CURRENT_BACKEND_PHASE} • Backend APIs
          </span>
          <HealthStatusPill api={api} database={database} className="hidden lg:inline-flex" />

          {!mustChange && isPlatformUser ? (
            <select
              value={selectedSchoolId || ''}
              onChange={handleSchoolChange}
              className="hidden h-9 max-w-48 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 shadow-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-200 md:block"
              aria-label="Select school context"
              title="Select school context"
            >
              <option value="">Platform context</option>
              {schools.map((school) => (
                <option key={school.id} value={school.id}>
                  {school.code} — {school.name}
                </option>
              ))}
            </select>
          ) : !mustChange ? (
            <span className="hidden max-w-40 truncate rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 md:inline-flex">
              {schoolLabel}
            </span>
          ) : null}

          <div className="hidden min-w-0 flex-col items-end leading-tight sm:flex">
            <span className="max-w-36 truncate text-xs font-semibold text-slate-900">
              {user?.full_name || user?.email}
            </span>
            <span className="max-w-36 truncate text-[11px] text-slate-500">
              {user?.role?.code?.replaceAll('_', ' ')}
            </span>
          </div>

          {!mustChange ? (
            <a
              href={apiDocsUrl}
              target="_blank"
              rel="noreferrer"
              className="hidden h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 shadow-sm transition-colors hover:border-slate-300 hover:text-slate-900 sm:inline-flex"
              aria-label="Open API documentation"
              title="Open API documentation"
            >
              <BookOpen className="h-4 w-4" aria-hidden="true" />
            </a>
          ) : null}

          <Link
            to="/account"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 shadow-sm transition-colors hover:border-slate-300 hover:text-slate-900"
            aria-label="Account"
            title="Account"
          >
            <UserCircle className="h-4 w-4" aria-hidden="true" />
          </Link>

          <Button
            variant="secondary"
            size="sm"
            onClick={signOut}
            className="h-9 px-2.5 sm:px-3"
            title="Sign out"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            <span className="hidden sm:inline">Sign out</span>
          </Button>
        </div>
      </div>

      {!mustChange && isPlatformUser ? (
        <div className="border-t border-slate-100 px-4 py-2 md:hidden">
          <select
            value={selectedSchoolId || ''}
            onChange={handleSchoolChange}
            className="block h-9 w-full rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 shadow-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-200"
            aria-label="Select school context"
          >
            <option value="">Platform context</option>
            {schools.map((school) => (
              <option key={school.id} value={school.id}>
                {school.code} — {school.name}
              </option>
            ))}
          </select>
        </div>
      ) : null}
    </header>
  )
}
