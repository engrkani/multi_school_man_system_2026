import { CheckCircle2, ChevronRight, Home, LockKeyhole, ShieldCheck } from 'lucide-react'
import { NavLink } from 'react-router-dom'

import { BrandLogo } from './BrandLogo'
import { useAuth } from '../hooks/useAuth'
import { cn } from '../utils/cn'
import {
  CURRENT_BACKEND_PHASE,
  moduleNavigation,
  primaryNavigation,
} from '../utils/navigation'

function NavigationLink({ item, onNavigate }) {
  const Icon = item.icon

  return (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          'group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
          isActive
            ? 'bg-brand-500/15 text-white ring-1 ring-inset ring-brand-400/25'
            : 'text-slate-400 hover:bg-white/5 hover:text-slate-100',
        )
      }
    >
      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
      <span className="min-w-0 flex-1 truncate">{item.name}</span>
    </NavLink>
  )
}

function ModuleLink({ item, onNavigate }) {
  const Icon = item.icon

  return (
    <NavLink
      to={`/modules/${item.id}`}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          'group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
          isActive
            ? 'bg-white/10 text-white'
            : 'text-slate-400 hover:bg-white/5 hover:text-slate-100',
        )
      }
    >
      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
      <span className="min-w-0 flex-1 truncate">{item.name}</span>
      {item.available ? (
        <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-300 ring-1 ring-inset ring-emerald-400/20">
          <CheckCircle2 className="h-2.5 w-2.5" aria-hidden="true" />
          Active
        </span>
      ) : (
        <span className="inline-flex items-center gap-1 rounded-md bg-white/5 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500 ring-1 ring-inset ring-white/10">
          <LockKeyhole className="h-2.5 w-2.5" aria-hidden="true" />
          Phase {item.phase}
        </span>
      )}
      <ChevronRight
        className="hidden h-3.5 w-3.5 text-slate-600 group-hover:block"
        aria-hidden="true"
      />
    </NavLink>
  )
}

export function SidebarContent({ onNavigate }) {
  const { user } = useAuth()
  const mustChange = Boolean(user?.must_change_password)
  const isTeacher = user?.role?.code === 'teacher'

  const navPrimary = isTeacher
    ? [{ name: 'Teacher home', to: '/teacher', icon: Home, end: true }]
    : primaryNavigation
  const navModules = isTeacher
    ? moduleNavigation.filter((item) => item.id === 'results' || item.id === 'reports')
    : moduleNavigation

  return (
    <div className="flex h-full flex-col overflow-y-auto bg-ink px-4 py-5">
      <div className="px-1">
        <BrandLogo />
      </div>

      <div className="mt-6 flex items-center gap-2 rounded-lg border border-emerald-400/15 bg-emerald-400/5 px-3 py-2.5">
        <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
        <p className="text-[11px] leading-4 text-emerald-100/80">
          Secure multi-tenant foundation
        </p>
      </div>

      {mustChange ? (
        <div className="mt-7 flex-1">
          <div className="rounded-lg border border-amber-400/20 bg-amber-400/10 p-3">
            <p className="text-xs font-semibold text-amber-100">Password change required</p>
            <p className="mt-1 text-xs leading-5 text-amber-100/80">
              Set a new password from the Account page to continue. Other pages and actions are unavailable until this is complete.
            </p>
          </div>
          <div className="mt-3 space-y-1">
            <NavLink
              to="/account"
              end
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  'group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-brand-500/15 text-white ring-1 ring-inset ring-brand-400/25'
                    : 'text-slate-400 hover:bg-white/5 hover:text-slate-100',
                )
              }
            >
              <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="min-w-0 flex-1 truncate">Account</span>
            </NavLink>
          </div>
        </div>
      ) : (
        <nav className="mt-7 flex flex-1 flex-col gap-7" aria-label="Primary navigation">
          <div>
            <p className="px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              {isTeacher ? 'Workspace' : 'Platform'}
            </p>
            <div className="mt-2 space-y-1">
              {navPrimary.map((item) => (
                <NavigationLink key={item.to} item={item} onNavigate={onNavigate} />
              ))}
            </div>
          </div>

          <div>
            <p className="px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              School modules
            </p>
            <div className="mt-2 space-y-1">
              {navModules.map((item) => (
                <ModuleLink key={item.id} item={item} onNavigate={onNavigate} />
              ))}
            </div>
          </div>
        </nav>
      )}

      <div className="mt-8 rounded-lg border border-white/10 bg-white/5 p-3">
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">
          Frontend aligned
        </p>
        <p className="mt-1.5 text-xs leading-5 text-slate-400">
          {mustChange
            ? 'Your session is limited until you set a new password. You can sign out from the top bar.'
            : isTeacher
              ? 'Teacher access is available for assigned result entry and workflow actions permitted for your role.'
              : <>Auth, tenant selection, and school modules (Schools, Academics, Students, Results, Reports, Attendance, Fees) are available. Backend APIs are complete through Phase {CURRENT_BACKEND_PHASE}.</>}
        </p>
      </div>
    </div>
  )
}
