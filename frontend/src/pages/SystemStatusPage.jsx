import { Activity, BookOpen, Database, RefreshCw, Server } from 'lucide-react'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { useSystemHealth } from '../hooks/useSystemHealth'
import { apiBaseUrl, apiDocsUrl } from '../services/apiClient'
import { cn } from '../utils/cn'
import { formatDateTime, getOverallHealth, overallHealthMeta } from '../utils/health'

const bannerStyles = {
  checking: 'border-slate-200 bg-slate-50',
  operational: 'border-emerald-200 bg-emerald-50',
  degraded: 'border-amber-200 bg-amber-50',
  offline: 'border-red-200 bg-red-50',
}

const dotStyles = {
  checking: 'bg-slate-400',
  operational: 'bg-emerald-500',
  degraded: 'bg-amber-500',
  offline: 'bg-red-500',
}

function DetailRow({ label, value }) {
  return (
    <div className="flex flex-col gap-1 border-b border-slate-100 py-3 last:border-b-0 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
      <dt className="text-sm text-slate-500">{label}</dt>
      <dd className="break-all text-sm font-medium text-slate-900 sm:text-right">{value}</dd>
    </div>
  )
}

function CheckCard({ icon: Icon, title, description, result, isRefreshing }) {
  const isOnline = result?.status === 'online'
  const isOffline = result?.status === 'offline'

  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-4">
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
            <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
            <p className="mt-0.5 text-xs text-slate-500">{description}</p>
          </div>
        </div>
        <Badge variant={isOnline ? 'success' : isOffline ? 'danger' : 'neutral'}>
          {isOnline ? 'Online' : isOffline ? 'Offline' : isRefreshing ? 'Checking' : 'Unknown'}
        </Badge>
      </div>

      <div className="mt-4 rounded-lg bg-slate-50 px-3.5 py-3 text-xs leading-5 text-slate-600">
        {isOnline
          ? 'Connection verified successfully.'
          : isOffline
            ? result?.error
            : 'Waiting for the first health check.'}
      </div>

      {result?.data ? (
        <dl className="mt-3">
          {Object.entries(result.data)
            .filter(([key]) => key !== 'timestamp' && key !== 'checked_at')
            .map(([key, value]) => (
              <div
                key={key}
                className="flex items-center justify-between gap-4 border-b border-slate-100 py-2 last:border-b-0"
              >
                <dt className="text-xs capitalize text-slate-500">{key.replaceAll('_', ' ')}</dt>
                <dd className="text-right text-xs font-medium text-slate-800">{String(value)}</dd>
              </div>
            ))}
        </dl>
      ) : null}
    </Card>
  )
}

export function SystemStatusPage() {
  const { api, database, isRefreshing, lastCheckedAt, refresh } = useSystemHealth()
  const overall = getOverallHealth(api, database)
  const overallMeta = overallHealthMeta[overall]

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Platform diagnostics"
        title="System status"
        description="Verify that the React application, FastAPI service, and database are connected and operational."
        actions={
          <Button variant="secondary" size="sm" onClick={refresh} disabled={isRefreshing}>
            <RefreshCw
              className={cn('h-3.5 w-3.5', isRefreshing && 'animate-spin')}
              aria-hidden="true"
            />
            {isRefreshing ? 'Checking' : 'Refresh'}
          </Button>
        }
      />

      <section
        className={cn(
          'flex flex-col gap-3 rounded-xl border p-5 sm:flex-row sm:items-center sm:justify-between',
          bannerStyles[overall],
        )}
        aria-live="polite"
      >
        <div className="flex items-center gap-3">
          <span className={cn('h-2.5 w-2.5 rounded-full', dotStyles[overall])} aria-hidden="true" />
          <div>
            <p className="text-sm font-semibold text-slate-900">{overallMeta.label}</p>
            <p className="mt-0.5 text-xs text-slate-600">
              Last checked {formatDateTime(lastCheckedAt)}
            </p>
          </div>
        </div>
        <p className="text-xs text-slate-500">
          Health checks run automatically every 60 seconds while this page is open.
        </p>
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <CheckCard
          icon={Server}
          title="FastAPI application"
          description="GET /api/v1/health"
          result={api}
          isRefreshing={isRefreshing}
        />
        <CheckCard
          icon={Database}
          title="Database connection"
          description="GET /api/v1/health/database"
          result={database}
          isRefreshing={isRefreshing}
        />
      </section>

      {api?.status === 'offline' || database?.status === 'offline' ? (
        <Card className="border-amber-200 bg-amber-50 p-5">
          <div className="flex items-start gap-3">
            <Activity className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" aria-hidden="true" />
            <div>
              <h2 className="text-sm font-semibold text-amber-900">Connection troubleshooting</h2>
              <p className="mt-1 text-sm leading-6 text-amber-800">
                Confirm the backend is running on port 8000, the configured{' '}
                <code className="rounded bg-amber-100 px-1 py-0.5 text-xs">VITE_API_URL</code>{' '}
                matches the API prefix, and the database URL in{' '}
                <code className="rounded bg-amber-100 px-1 py-0.5 text-xs">backend/.env</code> is
                reachable.
              </p>
              <code className="mt-3 block rounded-lg bg-slate-900 px-3 py-2 text-xs text-slate-100">
                cd backend
                <br />
                .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
              </code>
            </div>
          </div>
        </Card>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[1fr_0.8fr]">
        <Card className="p-6">
          <h2 className="font-display text-lg font-semibold text-slate-900">
            Configuration details
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Values reported by the running application. Secrets are never exposed.
          </p>
          <dl className="mt-4">
            <DetailRow label="API base URL" value={apiBaseUrl} />
            <DetailRow label="Environment" value={api?.data?.environment ?? 'Unavailable'} />
            <DetailRow label="API version" value={api?.data?.version ?? 'Unavailable'} />
            <DetailRow
              label="Database status"
              value={database?.data?.database ?? 'Unavailable'}
            />
            <DetailRow
              label="Database checked at"
              value={formatDateTime(database?.data?.checked_at)}
            />
          </dl>
        </Card>

        <Card className="p-6">
          <h2 className="font-display text-lg font-semibold text-slate-900">Developer links</h2>
          <p className="mt-1 text-sm leading-6 text-slate-600">
            Interactive API documentation is generated from the FastAPI schema.
          </p>
          <div className="mt-5 space-y-2">
            <a
              href={apiDocsUrl}
              target="_blank"
              rel="noreferrer"
              className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 px-3.5 py-3 text-sm font-medium text-slate-700 transition-colors hover:border-brand-200 hover:bg-brand-50/50 hover:text-brand-800"
            >
              <span className="inline-flex items-center gap-2">
                <BookOpen className="h-4 w-4" aria-hidden="true" />
                Swagger API documentation
              </span>
              <span aria-hidden="true">↗</span>
            </a>
            <div className="rounded-lg border border-slate-200 px-3.5 py-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Health endpoints
              </p>
              <code className="mt-2 block text-xs text-slate-700">/api/v1/health</code>
              <code className="mt-1 block text-xs text-slate-700">/api/v1/health/database</code>
            </div>
          </div>
        </Card>
      </div>
    </div>
  )
}
