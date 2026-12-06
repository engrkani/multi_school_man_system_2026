import { useCallback, useEffect, useMemo, useState } from 'react'
import { ClipboardCheck, Pencil, Plus, RefreshCw, X } from 'lucide-react'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import {
  fetchClassArms,
  fetchClassLevels,
  fetchSessions,
  fetchTerms,
} from '../services/academicService'
import { fetchEnrollments } from '../services/studentService'
import {
  createAttendanceRecord,
  fetchAttendanceRecords,
  fetchAttendanceSummary,
  updateAttendanceRecord,
} from '../services/attendanceService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const statuses = [
  { value: 'present', label: 'Present' },
  { value: 'absent', label: 'Absent' },
  { value: 'late', label: 'Late' },
  { value: 'excused', label: 'Excused' },
]
const statusVariant = { present: 'success', absent: 'danger', late: 'warning', excused: 'brand' }

function todayStr() {
  return new Date().toISOString().slice(0, 10)
}

function Field({ label, htmlFor, children }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-700">
        {label}
      </label>
      {children}
    </div>
  )
}
function Input(props) {
  return (
    <input
      {...props}
      className={cn(
        'mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-200 disabled:bg-slate-50',
        props.className,
      )}
    />
  )
}
function Select(props) {
  return (
    <select
      {...props}
      className={cn(
        'mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition focus:border-brand-500 focus:ring-2 focus:ring-brand-200 disabled:bg-slate-50',
        props.className,
      )}
    />
  )
}

export function AttendancePage() {
  const { user, tenantContext } = useAuth()
  const role = user?.role?.code
  const isPlatformUser = user?.role?.scope === 'platform'
  const hasSchoolContext = Boolean(tenantContext?.school?.id)
  const canAccess = !isPlatformUser || hasSchoolContext
  const canWrite = role === 'school_admin' || role === 'teacher'

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')

  const [sessions, setSessions] = useState([])
  const [terms, setTerms] = useState([])
  const [classArms, setClassArms] = useState([])
  const [enrollments, setEnrollments] = useState([])
  const [records, setRecords] = useState([])
  const [summary, setSummary] = useState(null)

  const [filters, setFilters] = useState({ term_id: '', class_arm_id: '', attendance_date: '' })
  const [createForm, setCreateForm] = useState({
    enrollment_id: '',
    term_id: '',
    attendance_date: todayStr(),
    status: 'present',
    notes: '',
  })
  const [editing, setEditing] = useState(null)
  const [editForm, setEditForm] = useState({ status: 'present', notes: '' })

  const termLabel = useMemo(() => {
    const sessionById = new Map(sessions.map((s) => [s.id, s]))
    return (t) => `${sessionById.get(t.session_id)?.name ? `${sessionById.get(t.session_id).name} · ` : ''}${t.name}`
  }, [sessions])

  const classArmLabel = useCallback((id) => {
    const a = classArms.find((x) => x.id === id)
    return a ? `${a.levelName ? `${a.levelName} · ` : ''}${a.name}` : id
  }, [classArms])

  const enrollmentLabel = useCallback(
    (e) =>
      `${e.student?.first_name || ''} ${e.student?.last_name || ''} (${e.student?.admission_number || e.id}) — ${e.session?.name || ''} ${e.class_arm?.class_level?.name || ''} ${e.class_arm?.name || ''}`.trim(),
    [],
  )

  const recordStudent = (r) => {
    const s = r.enrollment?.student
    return s ? `${s.first_name} ${s.last_name}` : r.enrollment_id
  }

  const load = useCallback(async () => {
    if (!canAccess) {
      setLoading(false)
      return
    }
    setLoading(true)
    setError(null)
    try {
      const [ses, lvls, enr] = await Promise.all([fetchSessions(), fetchClassLevels(), fetchEnrollments()])
      const [termLists, armLists] = await Promise.all([
        Promise.all(ses.map((s) => fetchTerms(s.id))),
        Promise.all(lvls.map((l) => fetchClassArms(l.id))),
      ])
      const allTerms = termLists.flat()
      const flatArms = armLists.flat().map((a) => ({
        ...a,
        levelName: lvls.find((l) => l.id === a.class_level_id)?.name || '',
      }))
      setSessions(ses)
      setTerms(allTerms)
      setClassArms(flatArms)
      setEnrollments(enr)
      setCreateForm((f) => ({
        ...f,
        enrollment_id: f.enrollment_id && enr.some((e) => e.id === f.enrollment_id) ? f.enrollment_id : enr[0]?.id || '',
        term_id: f.term_id && allTerms.some((t) => t.id === f.term_id) ? f.term_id : allTerms[0]?.id || '',
      }))
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load attendance setup data.'))
    } finally {
      setLoading(false)
    }
  }, [canAccess])

  const loadRecords = useCallback(async () => {
    if (!canAccess) return
    setError(null)
    try {
      const params = {}
      if (filters.term_id) params.term_id = filters.term_id
      if (filters.class_arm_id) params.class_arm_id = filters.class_arm_id
      if (filters.attendance_date) params.attendance_date = filters.attendance_date
      const [recs, sum] = await Promise.all([fetchAttendanceRecords(params), fetchAttendanceSummary(params)])
      setRecords(recs)
      setSummary(sum)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load attendance records.'))
    }
  }, [canAccess, filters])

  useEffect(() => {
    queueMicrotask(() => {
      void load()
    })
  }, [load])

  useEffect(() => {
    if (!loading) {
      queueMicrotask(() => {
        void loadRecords()
      })
    }
  }, [loading, loadRecords])

  async function run(key, fn) {
    setBusy(key)
    setMessage('')
    setError(null)
    try {
      await fn()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Action failed.'))
    } finally {
      setBusy('')
    }
  }

  async function onCreate(e) {
    e.preventDefault()
    await run('create', async () => {
      await createAttendanceRecord({
        enrollment_id: createForm.enrollment_id,
        term_id: createForm.term_id,
        attendance_date: createForm.attendance_date,
        status: createForm.status,
        notes: createForm.notes || null,
      })
      setMessage('Attendance record created.')
      setCreateForm((f) => ({ ...f, notes: '' }))
      await loadRecords()
    })
  }

  function startEdit(record) {
    setEditing(record.id)
    setEditForm({ status: record.status, notes: record.notes || '' })
  }

  async function onSaveEdit(recordId) {
    await run(`edit-${recordId}`, async () => {
      await updateAttendanceRecord(recordId, {
        status: editForm.status,
        notes: editForm.notes || null,
      })
      setMessage('Attendance record updated.')
      setEditing(null)
      await loadRecords()
    })
  }

  if (isPlatformUser && !hasSchoolContext) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Attendance" title="Attendance tracking" description="Record and review attendance for a school." />
        <Card className="p-6">
          <p className="text-sm text-slate-700">Select a school context from the top bar to work with attendance for a specific school.</p>
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Attendance"
        title="Attendance tracking"
        description={canWrite ? 'Record daily attendance, review summaries, and update records.' : 'Review attendance records and summaries (read-only).'}
        actions={
          <Button variant="secondary" onClick={() => { void load(); void loadRecords() }} disabled={loading || !!busy}>
            <RefreshCw className={cn('h-4 w-4', loading ? 'animate-spin' : '')} aria-hidden="true" />
            Refresh
          </Button>
        }
      />

      {message ? <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{message}</div> : null}
      {error ? <ErrorState title="Attendance error" description={error} onRetry={() => { void load(); void loadRecords() }} /> : null}

      {loading ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600"><Spinner /> Loading attendance…</Card>
      ) : (
        <>
          <Card className="p-5">
            <div className="flex items-start gap-3">
              <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100">
                <ClipboardCheck className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Filters & summary</h2>
                <p className="mt-0.5 text-sm text-slate-600">Filter records and view attendance totals for the selected scope.</p>
              </div>
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-4">
              <Field label="Term" htmlFor="f-term">
                <Select id="f-term" value={filters.term_id} onChange={(e) => setFilters((f) => ({ ...f, term_id: e.target.value }))}>
                  <option value="">All terms</option>
                  {terms.map((t) => <option key={t.id} value={t.id}>{termLabel(t)}</option>)}
                </Select>
              </Field>
              <Field label="Class arm" htmlFor="f-arm">
                <Select id="f-arm" value={filters.class_arm_id} onChange={(e) => setFilters((f) => ({ ...f, class_arm_id: e.target.value }))}>
                  <option value="">All class arms</option>
                  {classArms.map((a) => <option key={a.id} value={a.id}>{a.levelName ? `${a.levelName} · ${a.name}` : a.name}</option>)}
                </Select>
              </Field>
              <Field label="Date" htmlFor="f-date">
                <Input id="f-date" type="date" value={filters.attendance_date} onChange={(e) => setFilters((f) => ({ ...f, attendance_date: e.target.value }))} />
              </Field>
              <div className="flex items-end">
                <Button variant="secondary" onClick={() => void loadRecords()} disabled={!!busy}>Apply</Button>
              </div>
            </div>
            {summary ? (
              <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                {[
                  ['Total', summary.total_records],
                  ['Present', summary.present],
                  ['Absent', summary.absent],
                  ['Late', summary.late],
                  ['Excused', summary.excused],
                  ['Rate', `${summary.attendance_rate}%`],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
                    <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
                    <div className="mt-1 text-lg font-semibold text-slate-900">{value}</div>
                  </div>
                ))}
              </div>
            ) : null}
          </Card>

          {canWrite ? (
            <Card className="p-5">
              <div className="flex items-start gap-3">
                <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100">
                  <Plus className="h-4 w-4" aria-hidden="true" />
                </div>
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">Record attendance</h2>
                  <p className="mt-0.5 text-sm text-slate-600">Create a daily attendance record for an active enrollment. Teachers must be assigned as class teacher.</p>
                </div>
              </div>
              <form onSubmit={onCreate} className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Enrollment" htmlFor="c-enrollment">
                  <Select id="c-enrollment" value={createForm.enrollment_id} onChange={(e) => setCreateForm((f) => ({ ...f, enrollment_id: e.target.value }))} required disabled={!enrollments.length}>
                    <option value="">Select enrollment</option>
                    {enrollments.map((en) => <option key={en.id} value={en.id}>{enrollmentLabel(en)}</option>)}
                  </Select>
                </Field>
                <Field label="Term" htmlFor="c-term">
                  <Select id="c-term" value={createForm.term_id} onChange={(e) => setCreateForm((f) => ({ ...f, term_id: e.target.value }))} required disabled={!terms.length}>
                    <option value="">Select term</option>
                    {terms.map((t) => <option key={t.id} value={t.id}>{termLabel(t)}</option>)}
                  </Select>
                </Field>
                <Field label="Date" htmlFor="c-date">
                  <Input id="c-date" type="date" value={createForm.attendance_date} onChange={(e) => setCreateForm((f) => ({ ...f, attendance_date: e.target.value }))} required />
                </Field>
                <Field label="Status" htmlFor="c-status">
                  <Select id="c-status" value={createForm.status} onChange={(e) => setCreateForm((f) => ({ ...f, status: e.target.value }))}>
                    {statuses.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                  </Select>
                </Field>
                <div className="sm:col-span-2 lg:col-span-2">
                  <Field label="Notes (optional)" htmlFor="c-notes">
                    <Input id="c-notes" value={createForm.notes} onChange={(e) => setCreateForm((f) => ({ ...f, notes: e.target.value }))} placeholder="Optional notes" />
                  </Field>
                </div>
                <div className="flex items-end">
                  <Button type="submit" disabled={!!busy || !createForm.enrollment_id || !createForm.term_id}>
                    <Plus className="h-4 w-4" aria-hidden="true" />
                    {busy === 'create' ? 'Saving…' : 'Record'}
                  </Button>
                </div>
              </form>
            </Card>
          ) : null}

          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-900">Attendance records</h2>
            <div className="mt-4">
              {records.length === 0 ? (
                <EmptyState title="No attendance records" description="Adjust filters or record attendance to see entries here." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-left text-sm">
                    <thead className="text-xs uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Date</th>
                        <th className="px-3 py-2">Student</th>
                        <th className="px-3 py-2">Term</th>
                        <th className="px-3 py-2">Class</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2">Notes</th>
                        {canWrite ? <th className="px-3 py-2">Actions</th> : null}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {records.map((r) => (
                        <tr key={r.id} className="align-top">
                          <td className="px-3 py-3 text-slate-700">{r.attendance_date}</td>
                          <td className="px-3 py-3 font-medium text-slate-900">{recordStudent(r)}</td>
                          <td className="px-3 py-3 text-slate-700">{r.term?.name}</td>
                          <td className="px-3 py-3 text-slate-700">{classArmLabel(r.enrollment?.class_arm_id)}</td>
                          <td className="px-3 py-3">
                            {editing === r.id ? (
                              <Select value={editForm.status} onChange={(e) => setEditForm((f) => ({ ...f, status: e.target.value }))}>
                                {statuses.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                              </Select>
                            ) : (
                              <Badge variant={statusVariant[r.status] || 'neutral'}>{r.status}</Badge>
                            )}
                          </td>
                          <td className="px-3 py-3 text-slate-600">
                            {editing === r.id ? (
                              <Input value={editForm.notes} onChange={(e) => setEditForm((f) => ({ ...f, notes: e.target.value }))} placeholder="Notes" />
                            ) : (
                              r.notes || '—'
                            )}
                          </td>
                          {canWrite ? (
                            <td className="px-3 py-3">
                              {editing === r.id ? (
                                <div className="flex gap-2">
                                  <Button size="sm" onClick={() => void onSaveEdit(r.id)} disabled={!!busy}>
                                    {busy === `edit-${r.id}` ? 'Saving…' : 'Save'}
                                  </Button>
                                  <Button size="sm" variant="secondary" onClick={() => setEditing(null)} disabled={!!busy}>
                                    <X className="h-4 w-4" aria-hidden="true" /> Cancel
                                  </Button>
                                </div>
                              ) : (
                                <Button size="sm" variant="secondary" onClick={() => startEdit(r)}>
                                  <Pencil className="h-4 w-4" aria-hidden="true" /> Edit
                                </Button>
                              )}
                            </td>
                          ) : null}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
