import { useEffect, useMemo, useState } from 'react'
import { BookOpenCheck, CalendarDays, ClipboardCheck, LogOut, UserCircle, Users } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { buttonStyles } from '../components/ui/buttonStyles'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { fetchSessions, fetchTerms } from '../services/academicService'
import { fetchClassTeacherAssignments } from '../services/classTeacherAssignmentService'
import { fetchEnrollments } from '../services/studentService'
import { fetchResults } from '../services/resultService'
import { fetchSubjectAssignments } from '../services/subjectAssignmentService'
import { fetchMyTeacherProfile } from '../services/teacherService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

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

function armLabel(arm) {
  const level = arm?.class_level?.name ? `${arm.class_level.name} ` : ''
  return `${level}${arm?.name || ''}`.trim()
}

function pairKey(sessionId, classArmId) {
  return `${sessionId}|${classArmId}`
}

export function TeacherHomePage() {
  const { user, tenantContext, signOut } = useAuth()
  const [profile, setProfile] = useState(null)
  const [assignments, setAssignments] = useState([])
  const [formAssignments, setFormAssignments] = useState([])
  const [sessions, setSessions] = useState([])
  const [terms, setTerms] = useState([])
  const [enrollments, setEnrollments] = useState([])
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')
  const [classFilter, setClassFilter] = useState('')
  const [subjectFilter, setSubjectFilter] = useState('')
  const [sort, setSort] = useState('class_asc')

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError(null)
      try {
        const [profileData, assignmentData, formAssignmentData, sessionData, enrollmentData, resultData] =
          await Promise.all([
            fetchMyTeacherProfile(),
            fetchSubjectAssignments(),
            fetchClassTeacherAssignments(),
            fetchSessions(),
            fetchEnrollments(),
            fetchResults(),
          ])
        const activeSession = sessionData.find((s) => s.is_active)
        const termData = activeSession ? await fetchTerms(activeSession.id) : []
        if (cancelled) return
        setProfile(profileData)
        setAssignments(
          Array.isArray(assignmentData)
            ? assignmentData.filter((a) => a.teacher_id === profileData.id)
            : [],
        )
        setFormAssignments(
          Array.isArray(formAssignmentData)
            ? formAssignmentData.filter((a) => a.teacher_id === profileData.id)
            : [],
        )
        setSessions(sessionData)
        setTerms(termData)
        setEnrollments(enrollmentData)
        setResults(resultData)
      } catch (err) {
        if (!cancelled) setError(getApiErrorMessage(err, 'Unable to load teacher workspace.'))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [])

  const activeSession = useMemo(() => sessions.find((s) => s.is_active) || null, [sessions])
  const activeTerm = useMemo(
    () => terms.find((t) => t.session_id === activeSession?.id && t.is_active) || null,
    [terms, activeSession],
  )
  const hasActivePeriod = Boolean(activeSession && activeTerm)
  const activeAssignments = useMemo(
    () => (activeSession ? assignments.filter((a) => a.session_id === activeSession.id) : []),
    [assignments, activeSession],
  )
  const activeFormAssignments = useMemo(
    () => (activeSession ? formAssignments.filter((a) => a.session_id === activeSession.id) : []),
    [formAssignments, activeSession],
  )
  const subjectPairs = useMemo(
    () => new Set(activeAssignments.map((a) => pairKey(a.session_id, a.class_arm_id))),
    [activeAssignments],
  )
  const visiblePairs = useMemo(
    () =>
      new Set([
        ...subjectPairs,
        ...activeFormAssignments.map((a) => pairKey(a.session_id, a.class_arm_id)),
      ]),
    [subjectPairs, activeFormAssignments],
  )
  const activeEnrollments = useMemo(
    () =>
      enrollments.filter(
        (e) =>
          e.status === 'active' &&
          e.session_id === activeSession?.id &&
          visiblePairs.has(pairKey(e.session_id, e.class_arm_id)),
      ),
    [enrollments, activeSession, visiblePairs],
  )
  const progress = useMemo(() => {
    if (!hasActivePeriod) return { recorded: 0, expected: 0, percent: 0 }
    const expected = activeAssignments.reduce((total, a) => {
      const count = activeEnrollments.filter(
        (e) => pairKey(e.session_id, e.class_arm_id) === pairKey(a.session_id, a.class_arm_id),
      ).length
      return total + count
    }, 0)
    const recorded = results.filter((r) => {
      if (r.term_id !== activeTerm.id) return false
      return activeAssignments.some(
        (a) =>
          pairKey(r.enrollment?.session_id, r.enrollment?.class_arm_id) ===
            pairKey(a.session_id, a.class_arm_id) && a.subject_id === r.subject_id,
      )
    }).length
    return { recorded, expected, percent: expected ? Math.round((recorded / expected) * 100) : 0 }
  }, [hasActivePeriod, activeAssignments, activeEnrollments, results, activeTerm])

  const summary = useMemo(() => {
    const classes = new Set(assignments.map((a) => a.class_arm_id))
    const subjects = new Set(assignments.map((a) => a.subject_id))
    return {
      count: assignments.length,
      classes: classes.size,
      subjects: subjects.size,
      students: activeEnrollments.length,
    }
  }, [assignments, activeEnrollments])

  const classOptions = useMemo(() => {
    const map = new Map()
    for (const a of assignments) {
      const id = a.class_arm_id
      if (!id || map.has(id)) continue
      map.set(id, armLabel(a.class_arm))
    }
    return [...map.entries()].map(([id, name]) => ({ id, name })).sort((a, b) => a.name.localeCompare(b.name))
  }, [assignments])
  const subjectOptions = useMemo(() => {
    const map = new Map()
    for (const a of assignments) {
      const id = a.subject_id
      if (!id || map.has(id)) continue
      map.set(id, a.subject?.name || a.subject_id)
    }
    return [...map.entries()].map(([id, name]) => ({ id, name })).sort((a, b) => a.name.localeCompare(b.name))
  }, [assignments])
  const filteredAssignments = useMemo(() => {
    const q = search.trim().toLowerCase()
    const filtered = assignments.filter((a) => {
      const name = `${a.session?.name || ''} ${armLabel(a.class_arm)} ${a.subject?.name || ''}`.toLowerCase()
      return (
        (!q || name.includes(q)) &&
        (!classFilter || a.class_arm_id === classFilter) &&
        (!subjectFilter || a.subject_id === subjectFilter)
      )
    })
    return [...filtered].sort((a, b) => {
      const byClass = armLabel(a.class_arm).localeCompare(armLabel(b.class_arm))
      if (sort === 'subject_asc') return (a.subject?.name || '').localeCompare(b.subject?.name || '')
      if (sort === 'session_desc') return (b.session?.name || '').localeCompare(a.session?.name || '')
      return byClass || (a.subject?.name || '').localeCompare(b.subject?.name || '')
    })
  }, [assignments, search, classFilter, subjectFilter, sort])

  const schoolName = tenantContext?.school?.name || user?.school?.name || 'Your school'
  const periodLabel = activeSession && activeTerm ? `${activeSession.name} · ${activeTerm.name}` : ''

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Teacher"
        title="Teacher home"
        description="Your account, assigned classes, and result-entry access for this school."
        actions={(
          <div className="flex flex-wrap gap-2">
            <Link to="/modules/results" className={cn(buttonStyles({ variant: 'primary', size: 'sm' }))}>
              <ClipboardCheck className="h-4 w-4" aria-hidden="true" /> Record Scores
            </Link>
            <Button variant="secondary" onClick={() => void signOut()}>
              <LogOut className="h-4 w-4" aria-hidden="true" /> Sign out
            </Button>
          </div>
        )}
      />

      {loading ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600">
          <Spinner /> Loading teacher workspace.
        </Card>
      ) : error ? (
        <ErrorState title="Unable to access teacher workspace" description={error} />
      ) : (
        <>
          {hasActivePeriod ? (
            <div className="rounded-lg border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-800" role="status">
              Active academic period: <span className="font-semibold">{periodLabel}</span>. This period is managed by your school and is read-only.
            </div>
          ) : (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="alert">
              No active academic session or term is configured. Score entry is unavailable until your school activates one.
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-5">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100">
                  <UserCircle className="h-5 w-5" aria-hidden="true" />
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Signed in as</p>
                  <p className="mt-1 text-sm font-semibold text-slate-900">
                    {profile ? `${profile.first_name} ${profile.last_name}` : user?.full_name || user?.email}
                  </p>
                  <p className="mt-1 text-xs text-slate-600">{schoolName}</p>
                  <p className="mt-1 text-xs text-slate-500">{profile?.linked_account?.email || user?.email}</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    <Badge variant={profile?.is_active ? 'success' : 'neutral'}>{profile?.is_active ? 'Active profile' : 'Inactive profile'}</Badge>
                    <Badge variant="neutral">Staff {profile?.staff_number || '-'}</Badge>
                  </div>
                </div>
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-100">
                  <BookOpenCheck className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Assignments</p>
                  <p className="mt-1 text-2xl font-semibold text-slate-900">{summary.count}</p>
                  <p className="mt-1 text-xs text-slate-600">
                    {summary.classes} class arm{summary.classes === 1 ? '' : 's'} · {summary.subjects} subject{summary.subjects === 1 ? '' : 's'}
                  </p>
                </div>
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-sky-50 text-sky-700 ring-1 ring-inset ring-sky-100">
                  <Users className="h-5 w-5" aria-hidden="true" />
                </div>
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Assigned students</p>
                  <p className="mt-1 text-2xl font-semibold text-slate-900">{summary.students}</p>
                  <p className="mt-1 text-xs text-slate-600">Active enrollments in your assigned classes.</p>
                </div>
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-100">
                  <CalendarDays className="h-5 w-5" aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Score-entry progress</p>
                  <p className="mt-1 text-2xl font-semibold text-slate-900">{progress.percent}%</p>
                  <p className="mt-1 text-xs text-slate-600">{progress.recorded} of {progress.expected} subject/class records</p>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-brand-500" style={{ width: `${progress.percent}%` }} />
                  </div>
                </div>
              </div>
            </Card>
          </div>

          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Subject assignments</h2>
                <p className="mt-0.5 text-sm text-slate-600">
                  Search, filter, and sort the classes and subjects you are assigned to enter scores for.
                </p>
              </div>
              <Link to="/modules/results" className={cn(buttonStyles({ variant: 'secondary', size: 'sm' }))}>
                Record Scores
              </Link>
            </div>
            <div className="mt-4 grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label htmlFor="teacher-home-search" className="block text-xs font-medium text-slate-600">Search</label>
                <Input
                  id="teacher-home-search"
                  className="mt-1"
                  placeholder="Session, class, or subject"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="teacher-home-class" className="block text-xs font-medium text-slate-600">Class arm</label>
                <Select
                  id="teacher-home-class"
                  className="mt-1"
                  value={classFilter}
                  onChange={(e) => setClassFilter(e.target.value)}
                >
                  <option value="">All classes</option>
                  {classOptions.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                </Select>
              </div>
              <div>
                <label htmlFor="teacher-home-subject" className="block text-xs font-medium text-slate-600">Subject</label>
                <Select
                  id="teacher-home-subject"
                  className="mt-1"
                  value={subjectFilter}
                  onChange={(e) => setSubjectFilter(e.target.value)}
                >
                  <option value="">All subjects</option>
                  {subjectOptions.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </Select>
              </div>
              <div>
                <label htmlFor="teacher-home-sort" className="block text-xs font-medium text-slate-600">Sort by</label>
                <Select
                  id="teacher-home-sort"
                  className="mt-1"
                  value={sort}
                  onChange={(e) => setSort(e.target.value)}
                >
                  <option value="class_asc">Class (A-Z)</option>
                  <option value="subject_asc">Subject (A-Z)</option>
                  <option value="session_desc">Session (newest)</option>
                </Select>
              </div>
            </div>
            <div className="mt-4">
              {assignments.length === 0 ? (
                <EmptyState
                  icon={BookOpenCheck}
                  title="No assignments yet"
                  description="You do not have any subject assignments. Contact your school administrator if this is unexpected."
                />
              ) : filteredAssignments.length === 0 ? (
                <EmptyState
                  icon={BookOpenCheck}
                  title="No matching assignments"
                  description="Try adjusting or clearing your search and filters."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-left text-sm">
                    <thead className="text-xs uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Session</th>
                        <th className="px-3 py-2">Class arm</th>
                        <th className="px-3 py-2">Subject</th>
                        <th className="px-3 py-2">Period</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredAssignments.map((a) => (
                        <tr key={a.id}>
                          <td className="px-3 py-3 text-slate-700">{a.session?.name || a.session_id}</td>
                          <td className="px-3 py-3 text-slate-700">{armLabel(a.class_arm) || a.class_arm_id}</td>
                          <td className="px-3 py-3 text-slate-700">
                            {a.subject?.name || a.subject_id}{a.subject?.code ? ` (${a.subject.code})` : ''}
                          </td>
                          <td className="px-3 py-3">
                            <Badge variant={a.session_id === activeSession?.id ? 'success' : 'neutral'}>
                              {a.session_id === activeSession?.id ? 'Active session' : 'Historical'}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </Card>

          <Card className="p-5">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Result entry</p>
            <p className="mt-2 text-sm leading-6 text-slate-700">
              You can create, edit draft scores, and submit results for assigned subjects and classes in the active period only. Calculation, verification, approval, and publishing remain restricted to authorized roles.
            </p>
            <Link to="/modules/results" className={cn('mt-3 inline-flex', buttonStyles({ variant: 'secondary', size: 'sm' }))}>
              Record Scores
            </Link>
          </Card>
        </>
      )}
    </div>
  )
}
