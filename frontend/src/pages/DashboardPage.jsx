import { useCallback, useEffect, useState } from 'react'
import {
  BarChart3,
  CalendarCheck,
  ClipboardCheck,
  FileBarChart2,
  RefreshCw,
  Users,
  Wallet,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { fetchDashboard } from '../services/dashboardService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

function Stat({ label, value, hint }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-lg font-semibold text-slate-900">{value}</div>
      {hint ? <div className="mt-0.5 text-xs text-slate-500">{hint}</div> : null}
    </div>
  )
}

function Section({ icon: Icon, title, description, children }) {
  return (
    <Card className="p-5">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100">
          <Icon className="h-4 w-4" aria-hidden="true" />
        </div>
        <div>
          <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
          {description ? <p className="mt-0.5 text-sm text-slate-600">{description}</p> : null}
        </div>
      </div>
      <div className="mt-5">{children}</div>
    </Card>
  )
}

function MiniTable({ columns, rows, empty }) {
  if (!rows?.length) return <p className="text-sm text-slate-500">{empty}</p>
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-left text-sm">
        <thead className="text-xs uppercase tracking-wide text-slate-500">
          <tr>{columns.map((c) => <th key={c.key} className="px-3 py-2">{c.label}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((row, i) => (
            <tr key={row.id || row.period || row.grade || row.status || row.label || i}>
              {columns.map((c) => <td key={c.key} className="px-3 py-2 text-slate-700">{c.render ? c.render(row) : row[c.key]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function DashboardPage() {
  const { user, tenantContext } = useAuth()
  const isPlatformUser = user?.role?.scope === 'platform'
  const hasSchoolContext = Boolean(tenantContext?.school?.id)
  const canAccess = !isPlatformUser || hasSchoolContext

  const [months, setMonths] = useState(6)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [data, setData] = useState(null)

  const load = useCallback(async (m = months) => {
    if (!canAccess) { setLoading(false); return }
    setLoading(true)
    setError(null)
    try {
      const result = await fetchDashboard({ months: m })
      setData(result)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load dashboard data.'))
    } finally {
      setLoading(false)
    }
  }, [canAccess, months])

  useEffect(() => {
    queueMicrotask(() => { void load(months) })
  }, [load, months])

  if (isPlatformUser && !hasSchoolContext) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Dashboard" title="School dashboard" description="School-scoped statistics and trends." />
        <Card className="p-6">
          <p className="text-sm text-slate-700">Select a school context from the top bar to view dashboard data for a specific school.</p>
        </Card>
      </div>
    )
  }

  const o = data?.overview
  const a = data?.attendance
  const f = data?.finance
  const r = data?.results
  const rep = data?.reports
  const sub = data?.subscription

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Dashboard"
        title="School dashboard"
        description="School-scoped overview of enrollment, attendance, finance, results, and reports."
        actions={
          <div className="flex items-center gap-2">
            <label className="text-sm text-slate-600">
              Months{' '}
              <select
                className="ml-1 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
                value={months}
                onChange={(e) => setMonths(Number(e.target.value))}
                aria-label="Trend months"
              >
                {[1, 3, 6, 9, 12].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
            <Button variant="secondary" onClick={() => load(months)} disabled={loading}>
              <RefreshCw className={cn('h-4 w-4', loading ? 'animate-spin' : '')} aria-hidden="true" />
              Refresh
            </Button>
          </div>
        }
      />

      {error ? <ErrorState title="Dashboard error" description={error} onRetry={() => load(months)} /> : null}

      {loading && !data ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600"><Spinner /> Loading dashboard…</Card>
      ) : !data ? (
        <EmptyState title="No dashboard data" description="Dashboard data is not available." />
      ) : (
        <>
          <Section icon={Users} title="Overview" description={`Aggregates generated ${data.generated_at ? new Date(data.generated_at).toLocaleString() : ''}`}>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
              <Stat label="Students" value={o.students} hint={`${o.active_students} active`} />
              <Stat label="Enrollments" value={o.enrollments} hint={`${o.active_enrollments} active`} />
              <Stat label="Teachers" value={o.teachers} hint={`${o.active_teachers} active`} />
              <Stat label="Subjects" value={o.subjects} hint={`${o.active_subjects} active`} />
              <Stat label="Class arms" value={o.class_arms} hint={`${o.active_class_arms} active`} />
              <Stat label="Fee structures" value={o.fee_structures} />
              <Stat label="Student fees" value={o.student_fees} />
              <Stat label="Payments" value={o.payments} />
              <Stat label="Published results" value={o.published_results} />
              <Stat label="Generated reports" value={o.generated_reports} />
            </div>
          </Section>

          <Section icon={BarChart3} title="Subscription" description="Manual school plan, limits, and usage.">
            {sub ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant={sub.status === 'expired' ? 'danger' : sub.status === 'active' ? 'success' : 'warning'}>{(sub.status || 'unknown').replaceAll('_', ' ')}</Badge>
                  <span className="text-sm text-slate-600">{sub.plan_name || 'Plan not configured'}</span>
                  {sub.renewal_notice ? <span className="text-xs font-medium text-amber-700">Renewal due within 7 days</span> : null}
                </div>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
                  <Stat label="Starts" value={sub.starts_at_local ? new Date(sub.starts_at_local).toLocaleDateString() : '—'} />
                  <Stat label="Expires" value={sub.expires_at_local ? new Date(sub.expires_at_local).toLocaleDateString() : '—'} />
                  <Stat label="Days left" value={sub.days_remaining ?? '—'} />
                  <Stat label="Students" value={`${sub.usage?.active_students ?? 0} / ${sub.max_active_students ?? '—'}`} />
                  <Stat label="Teachers" value={`${sub.usage?.active_teachers ?? 0} / ${sub.max_active_teachers ?? '—'}`} />
                  <Stat label="Form masters" value={`${sub.usage?.active_form_master_assignments ?? 0} / ${sub.max_active_form_master_assignments ?? '—'}`} />
                </div>
                {sub.status === 'expired' ? <p className="text-sm text-amber-700">Plan expired: academic writes are blocked; existing records remain readable.</p> : null}
                {sub.status === 'pending_activation' ? <p className="text-sm text-amber-700">Pending activation: quota-consuming actions are blocked until Super Admin activates a plan.</p> : null}
              </div>
            ) : <p className="text-sm text-slate-500">Subscription information unavailable.</p>}
          </Section>

          <div className="grid gap-6 lg:grid-cols-2">
            <Section icon={CalendarCheck} title="Attendance" description="Attendance totals and trend.">
              <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                <Stat label="Records" value={a.total_records} />
                <Stat label="Present" value={a.present} />
                <Stat label="Absent" value={a.absent} />
                <Stat label="Late" value={a.late} />
                <Stat label="Excused" value={a.excused} />
                <Stat label="Rate" value={`${a.attendance_rate}%`} />
              </div>
              {a.trend?.length ? (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={a.trend}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="period" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="attendance_rate" name="Rate %" stroke="#2563eb" />
                      <Line type="monotone" dataKey="total" name="Total" stroke="#64748b" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : <p className="text-sm text-slate-500">No attendance trend data.</p>}
            </Section>

            <Section icon={Wallet} title="Finance" description="Fees, balances, and payment trends.">
              <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                <Stat label="Total due" value={f.total_due} />
                <Stat label="Total paid" value={f.total_paid} />
                <Stat label="Balance" value={f.total_balance} />
                <Stat label="Collection rate" value={`${f.collection_rate}%`} />
                <Stat label="Pending" value={f.pending} />
                <Stat label="Partial" value={f.partial} />
                <Stat label="Paid" value={f.paid} />
                <Stat label="Waived" value={f.waived} />
              </div>
              {f.payment_trend?.length ? (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={f.payment_trend}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="period" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="total_amount" name="Amount" fill="#2563eb" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : <p className="text-sm text-slate-500">No payment trend data.</p>}
              {f.payments_by_method?.some((m) => m.payment_count > 0) ? (
                <div className="mt-4">
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">By method</h3>
                  <MiniTable
                    columns={[
                      { key: 'method', label: 'Method' },
                      { key: 'payment_count', label: 'Count' },
                      { key: 'total_amount', label: 'Amount' },
                    ]}
                    rows={f.payments_by_method.filter((m) => m.payment_count > 0)}
                    empty="No payments."
                  />
                </div>
              ) : null}
            </Section>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Section icon={ClipboardCheck} title="Results & performance" description="Published result outcomes and performance.">
              <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Stat label="Pass mark" value={r.pass_mark} />
                <Stat label="Published" value={r.published_results} />
                <Stat label="Passed" value={r.passed_results} />
                <Stat label="Pass rate" value={`${r.pass_rate}%`} />
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">By status</h3>
                  <MiniTable columns={[{ key: 'status', label: 'Status' }, { key: 'count', label: 'Count' }]} rows={r.results_by_status} empty="No results." />
                </div>
                <div>
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Grade distribution</h3>
                  <MiniTable columns={[{ key: 'grade', label: 'Grade' }, { key: 'count', label: 'Count' }]} rows={r.grade_distribution} empty="No grades." />
                </div>
              </div>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div>
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Subject performance</h3>
                  <MiniTable columns={[{ key: 'label', label: 'Subject' }, { key: 'average_score', label: 'Avg' }, { key: 'result_count', label: 'Results' }]} rows={r.subject_performance} empty="No subject data." />
                </div>
                <div>
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Class performance</h3>
                  <MiniTable columns={[{ key: 'label', label: 'Class level' }, { key: 'average_score', label: 'Avg' }, { key: 'result_count', label: 'Results' }]} rows={r.class_performance} empty="No class data." />
                </div>
              </div>
            </Section>

            <Section icon={FileBarChart2} title="Reports" description="Generated report activity.">
              <div className="mb-4 grid grid-cols-2 gap-3">
                <Stat label="Total reports" value={rep.total_reports} />
                <Stat label="Students printed" value={rep.total_students_printed} />
                <Stat label="Student reports" value={rep.student_reports} />
                <Stat label="Class reports" value={rep.class_reports} />
              </div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">By type</h3>
              <MiniTable columns={[{ key: 'report_type', label: 'Type' }, { key: 'count', label: 'Count' }]} rows={rep.reports_by_type} empty="No reports." />
            </Section>
          </div>
        </>
      )}
    </div>
  )
}
