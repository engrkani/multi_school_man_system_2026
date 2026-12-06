import {
  ArrowRight,
  CheckCircle2,
  Database,
  LayoutTemplate,
  RefreshCw,
  Server,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { Link } from 'react-router-dom'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { buttonStyles } from '../components/ui/buttonStyles'
import { useSystemHealth } from '../hooks/useSystemHealth'
import { formatDateTime, getOverallHealth, overallHealthMeta } from '../utils/health'
import {
  CURRENT_BACKEND_PHASE,
  moduleIcons,
  moduleNavigation,
} from '../utils/navigation'
import { cn } from '../utils/cn'

const availableItems = [
  {
    title: 'Professional application shell',
    description:
      'Responsive navigation, consistent layout, reusable UI components, and route structure.',
  },
  {
    title: 'Live platform health checks',
    description:
      'The interface verifies the API and database connections instead of displaying invented data.',
  },
  {
    title: 'Security-first foundation',
    description:
      'Environment validation, restricted CORS, tenant-ready database metadata, and no hard-coded secrets.',
  },
]

function StatusCard({ icon: Icon, title, subtitle, state, detail }) {
  const status = state?.status ?? 'checking'
  const isOnline = status === 'online'
  const isOffline = status === 'offline'

  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div
            className={cn(
              'flex h-10 w-10 items-center justify-center rounded-lg ring-1 ring-inset',
              isOnline
                ? 'bg-emerald-50 text-emerald-700 ring-emerald-100'
                : isOffline
                  ? 'bg-red-50 text-red-600 ring-red-100'
                  : 'bg-slate-50 text-slate-500 ring-slate-200',
            )}
          >
            <Icon className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">{title}</p>
            <p className="text-xs text-slate-500">{subtitle}</p>
          </div>
        </div>
        <span
          className={cn(
            'mt-1 h-2.5 w-2.5 shrink-0 rounded-full',
            isOnline ? 'bg-emerald-500' : isOffline ? 'bg-red-500' : 'bg-slate-300',
          )}
          aria-hidden="true"
        />
      </div>
      <div className="mt-4 border-t border-slate-100 pt-4">
        <p
          className={cn(
            'text-sm font-semibold',
            isOnline ? 'text-emerald-700' : isOffline ? 'text-red-600' : 'text-slate-600',
          )}
        >
          {isOnline ? 'Operational' : isOffline ? 'Unavailable' : 'Checking connection'}
        </p>
        <p className="mt-1 line-clamp-2 text-xs leading-5 text-slate-500">{detail}</p>
      </div>
    </Card>
  )
}

export function OverviewPage() {
  const { api, database, isRefreshing, lastCheckedAt, refresh } = useSystemHealth()
  const overall = getOverallHealth(api, database)
  const overallMeta = overallHealthMeta[overall]

  const apiDetail = api?.data
    ? `${api.data.environment} environment · API v${api.data.version}`
    : api?.error || 'Waiting for the backend health check.'

  const databaseDetail = database?.data
    ? 'SQLAlchemy connection verified with a live query.'
    : database?.error || 'Waiting for the database health check.'

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-2xl bg-ink px-6 py-8 shadow-xl shadow-slate-900/10 sm:px-8 sm:py-10">
        <div
          className="pointer-events-none absolute -right-24 -top-28 h-80 w-80 rounded-full bg-brand-500/20 blur-3xl"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -bottom-36 right-24 h-72 w-72 rounded-full border border-white/5"
          aria-hidden="true"
        />
        <div className="relative max-w-3xl">
          <Badge variant="inverse">
            <Sparkles className="h-3 w-3" aria-hidden="true" />
            Phase {CURRENT_BACKEND_PHASE} — Backend APIs complete
          </Badge>
          <h1 className="mt-5 font-display text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            A secure operating system for multi-school secondary education.
          </h1>
          <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-300 sm:text-base">
            EduSphere gives every school an isolated workspace for academics, staff, students,
            results, attendance, fees, and school-branded reporting. Backend workflows are
            implemented and verified through Phase {CURRENT_BACKEND_PHASE}, and the authenticated
            frontend now includes module screens for core school operations, including teachers, payments, receipts, and school settings.
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Link to="/system-status" className={buttonStyles({ variant: 'inverse', size: 'lg' })}>
              View system status
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link to="/roadmap" className={buttonStyles({ variant: 'inverseGhost', size: 'lg' })}>
              Review the roadmap
            </Link>
          </div>
          <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-slate-400">
            <span className="inline-flex items-center gap-1.5">
              <span className={cn('h-2 w-2 rounded-full', overallMeta.dotClassName)} />
              {overallMeta.label}
            </span>
            <span>Last checked: {formatDateTime(lastCheckedAt)}</span>
          </div>
        </div>
      </section>

      <section aria-labelledby="foundation-checks-heading">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">
              Live verification
            </p>
            <h2
              id="foundation-checks-heading"
              className="mt-2 font-display text-xl font-semibold tracking-tight text-slate-900"
            >
              Foundation checks
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              These cards reflect real connection checks from the running application.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={refresh} disabled={isRefreshing}>
            <RefreshCw
              className={cn('h-3.5 w-3.5', isRefreshing && 'animate-spin')}
              aria-hidden="true"
            />
            {isRefreshing ? 'Checking' : 'Refresh checks'}
          </Button>
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <StatusCard
            icon={LayoutTemplate}
            title="React frontend"
            subtitle="Vite · Tailwind CSS"
            state={{ status: 'online' }}
            detail="The application shell and implemented module screens are rendering."
          />
          <StatusCard
            icon={Server}
            title="FastAPI backend"
            subtitle="Python · SQLAlchemy"
            state={api}
            detail={apiDetail}
          />
          <StatusCard
            icon={Database}
            title="Database"
            subtitle="SQLite locally · PostgreSQL ready"
            state={database}
            detail={databaseDetail}
          />
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-[1.1fr_0.9fr]">
        <Card className="p-6">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-5 w-5 text-brand-700" aria-hidden="true" />
            <h2 className="font-display text-lg font-semibold text-slate-900">
              Available in this build
            </h2>
          </div>
          <ul className="mt-5 space-y-4">
            {availableItems.map((item) => (
              <li key={item.title} className="flex gap-3">
                <CheckCircle2
                  className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                  aria-hidden="true"
                />
                <div>
                  <p className="text-sm font-semibold text-slate-900">{item.title}</p>
                  <p className="mt-0.5 text-sm leading-6 text-slate-600">{item.description}</p>
                </div>
              </li>
            ))}
          </ul>
        </Card>

        <Card className="border-brand-100 bg-brand-50/60 p-6">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-brand-800" aria-hidden="true" />
            <h2 className="font-display text-lg font-semibold text-slate-900">
              Data boundary notice
            </h2>
          </div>
          <p className="mt-3 text-sm leading-6 text-slate-700">
            Backend workflows for schools, academics, students, results, reports, attendance, and
            fees are available through Phase {CURRENT_BACKEND_PHASE}. The frontend exposes
            school-scoped module screens for these areas while enforcing server-side authorization
            and tenant context.
          </p>
          <p className="mt-4 text-sm leading-6 text-slate-600">
            Every school-owned query resolves the user&apos;s school context on the server and
            enforces tenant isolation. Frontend filtering is never treated as a security control.
          </p>
        </Card>
      </section>

      <section aria-labelledby="modules-heading">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">
              Delivery plan
            </p>
            <h2
              id="modules-heading"
              className="mt-2 font-display text-xl font-semibold tracking-tight text-slate-900"
            >
              School modules
            </h2>
          </div>
          <Link
            to="/roadmap"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:text-brand-800"
          >
            See all 21 phases
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {moduleNavigation.map((module) => {
            const Icon = moduleIcons[module.id] ?? LayoutTemplate

            return (
              <Link
                key={module.id}
                to={`/modules/${module.id}`}
                className="group rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition-colors hover:border-brand-200 hover:bg-brand-50/30"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 text-slate-500 transition-colors group-hover:bg-brand-100 group-hover:text-brand-800">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <Badge variant={module.available ? 'success' : 'neutral'}>
                    {module.available ? 'Available' : `Phase ${module.phase}`}
                  </Badge>
                </div>
                <h3 className="mt-4 text-sm font-semibold text-slate-900">{module.name}</h3>
                <p className="mt-1.5 text-sm leading-6 text-slate-600">{module.description}</p>
              </Link>
            )
          })}
        </div>
      </section>
    </div>
  )
}
