import { useCallback, useEffect, useMemo, useState } from 'react'
import { BookCopy, Plus, RefreshCw, UserCog } from 'lucide-react'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { fetchClassArms, fetchClassLevels, fetchSessions, fetchSubjects } from '../services/academicService'
import {
  createClassTeacherAssignment,
  deleteClassTeacherAssignment,
  fetchClassTeacherAssignments,
  updateClassTeacherAssignment,
} from '../services/classTeacherAssignmentService'
import {
  createSubjectAssignment,
  deleteSubjectAssignment,
  fetchSubjectAssignments,
  updateSubjectAssignment,
} from '../services/subjectAssignmentService'
import { createTeacher, fetchTeachers, provisionTeacherAccount, updateTeacher } from '../services/teacherService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const genders = [
  { value: 'male', label: 'Male' },
  { value: 'female', label: 'Female' },
  { value: 'other', label: 'Other' },
]

const defaultTeacher = {
  staff_number: '', first_name: '', last_name: '', email: '', phone: '',
  gender: 'male', date_of_birth: '', address: '', qualification: '', employment_date: '', is_active: true,
}

function toOptional(v) {
  const t = typeof v === 'string' ? v.trim() : v
  return t ? t : null
}

function Field({ label, htmlFor, children, hint }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-700">{label}</label>
      {children}
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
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

function teacherName(t) {
  return `${t.first_name} ${t.last_name}`.trim()
}

export function TeachersPage() {
  const { user } = useAuth()
  const role = user?.role?.code
  const roleScope = user?.role?.scope
  const isPlatformUser = roleScope === 'platform'
  const canAccess = roleScope === 'school'
  const canManage = role === 'school_admin'

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')

  const [teachers, setTeachers] = useState([])
  const [assignments, setAssignments] = useState([])
  const [sessions, setSessions] = useState([])
  const [subjects, setSubjects] = useState([])
  const [arms, setArms] = useState([])

  const [teacherForm, setTeacherForm] = useState(defaultTeacher)
  const [editingTeacher, setEditingTeacher] = useState(null)
  const [teacherEdit, setTeacherEdit] = useState(defaultTeacher)
  const [accountTarget, setAccountTarget] = useState(null)
  const [accountForm, setAccountForm] = useState({ email: '', password: '' })

  const [assignForm, setAssignForm] = useState({ session_id: '', class_arm_id: '', subject_id: '', teacher_id: '' })
  const [editingAssign, setEditingAssign] = useState(null)
  const [assignTeacherId, setAssignTeacherId] = useState('')
  const [classTeacherAssignments, setClassTeacherAssignments] = useState([])
  const [classTeacherForm, setClassTeacherForm] = useState({ session_id: '', class_arm_id: '', teacher_id: '', signature_path: '' })
  const [editingClassTeacher, setEditingClassTeacher] = useState(null)
  const [classTeacherTeacherId, setClassTeacherTeacherId] = useState('')
  const [classTeacherSignaturePath, setClassTeacherSignaturePath] = useState('')
  const [teacherSearch, setTeacherSearch] = useState('')
  const [teacherClassFilter, setTeacherClassFilter] = useState('')
  const [teacherSubjectFilter, setTeacherSubjectFilter] = useState('')
  const [teacherStatusFilter, setTeacherStatusFilter] = useState('')
  const [teacherSort, setTeacherSort] = useState('name_asc')

  const activeTeachers = useMemo(() => teachers.filter((t) => t.is_active), [teachers])
  const activeSessions = useMemo(() => sessions.filter((s) => s.is_active), [sessions])
  const activeSubjects = useMemo(() => subjects.filter((s) => s.is_active), [subjects])
  const activeArms = useMemo(() => arms.filter((a) => a.is_active && a.class_level?.is_active !== false), [arms])
  const filteredTeachers = useMemo(() => {
    const q = teacherSearch.trim().toLowerCase()
    const filtered = teachers.filter((t) => {
      const name = `${t.first_name} ${t.last_name}`.toLowerCase()
      const staff = String(t.staff_number || '').toLowerCase()
      const matchesSearch = !q || name.includes(q) || staff.includes(q)
      const matchesStatus = !teacherStatusFilter || (teacherStatusFilter === 'active' ? t.is_active : !t.is_active)
      const matchesClass = !teacherClassFilter || assignments.some((a) => a.teacher_id === t.id && a.class_arm_id === teacherClassFilter) || classTeacherAssignments.some((a) => a.teacher_id === t.id && a.class_arm_id === teacherClassFilter)
      const matchesSubject = !teacherSubjectFilter || assignments.some((a) => a.teacher_id === t.id && a.subject_id === teacherSubjectFilter)
      return matchesSearch && matchesStatus && matchesClass && matchesSubject
    })
    return [...filtered].sort((a, b) => {
      const an = `${a.last_name} ${a.first_name}`.toLowerCase()
      const bn = `${b.last_name} ${b.first_name}`.toLowerCase()
      return teacherSort === 'name_desc' ? bn.localeCompare(an) : an.localeCompare(bn)
    })
  }, [teachers, teacherSearch, teacherStatusFilter, teacherClassFilter, teacherSubjectFilter, teacherSort, assignments, classTeacherAssignments])
  const hasTeacherControls = Boolean(teacherSearch.trim() || teacherClassFilter || teacherSubjectFilter || teacherStatusFilter || teacherSort !== 'name_asc')

  const armLabel = useCallback((a) => `${a.class_level?.name || 'Level'} - ${a.name}`, [])

  const load = useCallback(async () => {
    if (!canAccess) { setLoading(false); setError(null); return }
    setLoading(true)
    setError(null)
    try {
      const [tchs, asgs, classAsgs, ses, subs, levels] = await Promise.all([
        fetchTeachers(),
        fetchSubjectAssignments(),
        fetchClassTeacherAssignments(),
        fetchSessions(),
        fetchSubjects(),
        fetchClassLevels(),
      ])
      const armsNested = await Promise.all(levels.map((l) => fetchClassArms(l.id).catch(() => [])))
      const flatArms = armsNested.flat().map((a) => {
        const lvl = levels.find((l) => l.id === a.class_level_id)
        return { ...a, class_level: a.class_level || lvl }
      })
      setTeachers(tchs)
      setAssignments(asgs)
      setClassTeacherAssignments(classAsgs)
      setSessions(ses)
      setSubjects(subs)
      setArms(flatArms)
      setAssignForm((f) => ({
        session_id: f.session_id && ses.some((s) => s.id === f.session_id && s.is_active) ? f.session_id : (ses.find((s) => s.is_active)?.id || ''),
        class_arm_id: f.class_arm_id && flatArms.some((a) => a.id === f.class_arm_id && a.is_active) ? f.class_arm_id : (flatArms.find((a) => a.is_active)?.id || ''),
        subject_id: f.subject_id && subs.some((s) => s.id === f.subject_id && s.is_active) ? f.subject_id : (subs.find((s) => s.is_active)?.id || ''),
        teacher_id: f.teacher_id && tchs.some((t) => t.id === f.teacher_id) ? f.teacher_id : (tchs.find((t) => t.is_active)?.id || tchs[0]?.id || ''),
      }))
      setClassTeacherForm((f) => ({
        session_id: f.session_id && ses.some((s) => s.id === f.session_id && s.is_active) ? f.session_id : (ses.find((s) => s.is_active)?.id || ''),
        class_arm_id: f.class_arm_id && flatArms.some((a) => a.id === f.class_arm_id && a.is_active) ? f.class_arm_id : (flatArms.find((a) => a.is_active)?.id || ''),
        teacher_id: f.teacher_id && tchs.some((t) => t.id === f.teacher_id) ? f.teacher_id : (tchs.find((t) => t.is_active)?.id || tchs[0]?.id || ''),
      }))
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load teachers and assignments.'))
    } finally {
      setLoading(false)
    }
  }, [canAccess])

  useEffect(() => { queueMicrotask(() => { void load() }) }, [load])

  async function run(key, fn) {
    setBusy(key); setMessage(''); setError(null)
    try { await fn() } catch (err) { setError(getApiErrorMessage(err, 'Action failed.')) } finally { setBusy('') }
  }

  async function onCreateTeacher(e) {
    e.preventDefault()
    await run('create-teacher', async () => {
      await createTeacher({
        staff_number: teacherForm.staff_number.trim(),
        first_name: teacherForm.first_name.trim(),
        last_name: teacherForm.last_name.trim(),
        email: toOptional(teacherForm.email),
        phone: toOptional(teacherForm.phone),
        gender: teacherForm.gender,
        date_of_birth: toOptional(teacherForm.date_of_birth),
        address: toOptional(teacherForm.address),
        qualification: toOptional(teacherForm.qualification),
        employment_date: toOptional(teacherForm.employment_date),
        is_active: teacherForm.is_active,
      })
      setTeacherForm(defaultTeacher)
      setMessage('Teacher created.')
      await load()
    })
  }

  async function onSaveTeacher(id) {
    await run(`teacher-${id}`, async () => {
      await updateTeacher(id, {
        staff_number: teacherEdit.staff_number.trim(),
        first_name: teacherEdit.first_name.trim(),
        last_name: teacherEdit.last_name.trim(),
        email: toOptional(teacherEdit.email),
        phone: toOptional(teacherEdit.phone),
        gender: teacherEdit.gender,
        date_of_birth: toOptional(teacherEdit.date_of_birth),
        address: toOptional(teacherEdit.address),
        qualification: toOptional(teacherEdit.qualification),
        employment_date: toOptional(teacherEdit.employment_date),
        is_active: teacherEdit.is_active,
      })
      setEditingTeacher(null)
      setMessage('Teacher updated.')
      await load()
    })
  }

  async function onProvisionAccount(teacherId) {
    await run(`account-${teacherId}`, async () => {
      await provisionTeacherAccount(teacherId, {
        email: accountForm.email.trim(),
        password: accountForm.password,
      })
      setAccountTarget(null)
      setAccountForm({ email: '', password: '' })
      setMessage('Teacher login account created or linked.')
      await load()
    })
  }

  async function onCreateAssignment(e) {
    e.preventDefault()
    await run('create-assignment', async () => {
      await createSubjectAssignment({
        session_id: assignForm.session_id,
        class_arm_id: assignForm.class_arm_id,
        subject_id: assignForm.subject_id,
        teacher_id: assignForm.teacher_id,
      })
      setMessage('Subject assignment created.')
      await load()
    })
  }

  async function onSaveAssignment(id) {
    await run(`assign-${id}`, async () => {
      await updateSubjectAssignment(id, { teacher_id: assignTeacherId })
      setEditingAssign(null)
      setMessage('Subject assignment updated.')
      await load()
    })
  }

  async function onDeleteAssignment(assignment) {
    const className = assignment.class_arm?.class_level?.name
      ? `${assignment.class_arm.class_level.name} - ${assignment.class_arm.name}`
      : assignment.class_arm?.name || assignment.class_arm_id
    const subjectName = assignment.subject?.name
      ? `${assignment.subject.name}${assignment.subject.code ? ` (${assignment.subject.code})` : ''}`
      : assignment.subject_id
    const teacherLabel = assignment.teacher
      ? `${teacherName(assignment.teacher)}${assignment.teacher.staff_number ? ` (${assignment.teacher.staff_number})` : ''}`
      : assignment.teacher_id
    if (!window.confirm(
      `Remove Assignment?\nTeacher: ${teacherLabel}\nClass: ${className}\nSubject: ${subjectName}\n\nThe teacher will lose score-entry access for this class and subject.`,
    )) return
    await run(`assign-del-${assignment.id}`, async () => {
      await deleteSubjectAssignment(assignment.id)
      setMessage('Assignment removed successfully.')
      await load()
    })
  }

  async function onCreateClassTeacher(e) {
    e.preventDefault()
    await run('create-class-teacher', async () => {
      await createClassTeacherAssignment(classTeacherForm)
      setMessage('Form master assignment saved.')
      await load()
    })
  }

  async function onSaveClassTeacher(id) {
    await run(`class-teacher-${id}`, async () => {
      await updateClassTeacherAssignment(id, {
        teacher_id: classTeacherTeacherId,
        signature_path: classTeacherSignaturePath,
      })
      setEditingClassTeacher(null)
      setMessage('Form master assignment updated.')
      await load()
    })
  }

  async function onDeleteClassTeacher(id) {
    if (!window.confirm('Remove this form master assignment?')) return
    await run(`class-teacher-del-${id}`, async () => {
      await deleteClassTeacherAssignment(id)
      setMessage('Form master assignment removed.')
      await load()
    })
  }

  if (isPlatformUser) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Teachers" title="Teachers & subject assignments" description="Manage teacher profiles and subject assignments." />
        <Card className="p-6"><p className="text-sm text-slate-700">Teachers and subject assignments are available to school staff accounts. Sign in with a school account to access this module.</p></Card>
      </div>
    )
  }

  if (!canAccess) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Teachers" title="Teachers & subject assignments" description="Manage teacher profiles and subject assignments." />
        <Card className="p-6"><p className="text-sm text-slate-700">This module is available to school staff within a school context.</p></Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Teachers"
        title="Teachers & subject assignments"
        description={canManage ? 'Manage teacher profiles and assign teachers to subjects per class and session.' : 'Review teacher profiles and subject assignments (read-only).'}
        actions={<Button variant="secondary" onClick={() => load()} disabled={loading || !!busy}><RefreshCw className={cn('h-4 w-4', loading ? 'animate-spin' : '')} aria-hidden="true" /> Refresh</Button>}
      />

      {message ? <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{message}</div> : null}
      {error ? <ErrorState title="Teachers error" description={error} onRetry={() => load()} /> : null}

      {loading ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600"><Spinner /> Loading teachers and assignments…</Card>
      ) : (
        <>
            <Section icon={UserCog} title="Teachers" description="Teacher profiles for this school.">
              {!canManage ? <p className="mb-3 text-sm text-slate-600">Read-only view. Only school administrators can create or update teachers.</p> : null}
              {canManage ? (
                <form onSubmit={onCreateTeacher} className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <Field label="Staff number" htmlFor="t-staff"><Input id="t-staff" value={teacherForm.staff_number} onChange={(e) => setTeacherForm((f) => ({ ...f, staff_number: e.target.value }))} required /></Field>
                  <Field label="First name" htmlFor="t-first"><Input id="t-first" value={teacherForm.first_name} onChange={(e) => setTeacherForm((f) => ({ ...f, first_name: e.target.value }))} required /></Field>
                  <Field label="Last name" htmlFor="t-last"><Input id="t-last" value={teacherForm.last_name} onChange={(e) => setTeacherForm((f) => ({ ...f, last_name: e.target.value }))} required /></Field>
                  <Field label="Gender" htmlFor="t-gender"><Select id="t-gender" value={teacherForm.gender} onChange={(e) => setTeacherForm((f) => ({ ...f, gender: e.target.value }))}>{genders.map((g) => <option key={g.value} value={g.value}>{g.label}</option>)}</Select></Field>
                  <Field label="Email (optional)" htmlFor="t-email"><Input id="t-email" type="email" value={teacherForm.email} onChange={(e) => setTeacherForm((f) => ({ ...f, email: e.target.value }))} /></Field>
                  <Field label="Phone (optional)" htmlFor="t-phone"><Input id="t-phone" value={teacherForm.phone} onChange={(e) => setTeacherForm((f) => ({ ...f, phone: e.target.value }))} /></Field>
                  <Field label="Date of birth" htmlFor="t-dob"><Input id="t-dob" type="date" value={teacherForm.date_of_birth} onChange={(e) => setTeacherForm((f) => ({ ...f, date_of_birth: e.target.value }))} /></Field>
                  <Field label="Employment date" htmlFor="t-employ"><Input id="t-employ" type="date" value={teacherForm.employment_date} onChange={(e) => setTeacherForm((f) => ({ ...f, employment_date: e.target.value }))} /></Field>
                  <Field label="Qualification" htmlFor="t-qual"><Input id="t-qual" value={teacherForm.qualification} onChange={(e) => setTeacherForm((f) => ({ ...f, qualification: e.target.value }))} /></Field>
                  <div className="sm:col-span-2 lg:col-span-3"><Field label="Address" htmlFor="t-address"><Input id="t-address" value={teacherForm.address} onChange={(e) => setTeacherForm((f) => ({ ...f, address: e.target.value }))} /></Field></div>
                  <label className="inline-flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={teacherForm.is_active} onChange={(e) => setTeacherForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                  <div className="sm:col-span-2 lg:col-span-2 flex justify-end"><Button type="submit" disabled={busy === 'create-teacher'}><Plus className="h-4 w-4" aria-hidden="true" /> Add teacher</Button></div>
                </form>
              ) : null}
              <div className="mb-4 grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2 lg:grid-cols-5">
                <Field label="Search teachers" htmlFor="teacher-search" hint="Name or staff ID"><Input id="teacher-search" value={teacherSearch} onChange={(e)=>setTeacherSearch(e.target.value)} placeholder="Search name or staff ID" /></Field>
                <Field label="Assigned class" htmlFor="teacher-class-filter"><Select id="teacher-class-filter" value={teacherClassFilter} onChange={(e)=>setTeacherClassFilter(e.target.value)}><option value="">All classes</option>{activeArms.map((a)=><option key={a.id} value={a.id}>{armLabel(a)}</option>)}</Select></Field>
                <Field label="Subject" htmlFor="teacher-subject-filter"><Select id="teacher-subject-filter" value={teacherSubjectFilter} onChange={(e)=>setTeacherSubjectFilter(e.target.value)}><option value="">All subjects</option>{activeSubjects.map((s)=><option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
                <Field label="Account/profile status" htmlFor="teacher-status-filter"><Select id="teacher-status-filter" value={teacherStatusFilter} onChange={(e)=>setTeacherStatusFilter(e.target.value)}><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></Select></Field>
                <Field label="Sort by" htmlFor="teacher-sort"><Select id="teacher-sort" value={teacherSort} onChange={(e)=>setTeacherSort(e.target.value)}><option value="name_asc">Name (A-Z)</option><option value="name_desc">Name (Z-A)</option></Select></Field>
                <div className="sm:col-span-2 lg:col-span-5 flex items-center justify-between text-xs text-slate-500"><span>Showing {filteredTeachers.length} of {teachers.length} teachers</span>{hasTeacherControls ? <Button size="sm" variant="ghost" onClick={()=>{ setTeacherSearch(''); setTeacherClassFilter(''); setTeacherSubjectFilter(''); setTeacherStatusFilter(''); setTeacherSort('name_asc') }}>Clear all</Button> : null}</div>
              </div>
              {filteredTeachers.length === 0 ? <EmptyState title={teachers.length === 0 ? 'No teachers' : 'No matching teachers'} description={teachers.length === 0 ? 'No teacher profiles found.' : 'Try adjusting or clearing your search and filters.'} /> : (
              <div className="overflow-x-auto">
                <table className="min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-3 py-2">Staff #</th><th className="px-3 py-2">Name</th><th className="px-3 py-2">Gender</th><th className="px-3 py-2">Email</th><th className="px-3 py-2">Phone</th><th className="px-3 py-2">Profile</th><th className="px-3 py-2">Login account</th>{canManage ? <th className="px-3 py-2">Actions</th> : null}</tr></thead>
                  <tbody className="divide-y divide-slate-100">
                      {filteredTeachers.map((t) => (
                      <tr key={t.id} className="align-top">
                        <td className="px-3 py-3 text-slate-700">{t.staff_number}</td>
                        <td className="px-3 py-3 font-medium text-slate-900">{teacherName(t)}</td>
                        <td className="px-3 py-3 text-slate-700 capitalize">{t.gender}</td>
                        <td className="px-3 py-3 text-slate-700">{t.email || '-'}</td>
                        <td className="px-3 py-3 text-slate-700">{t.phone || '-'}</td>
                        <td className="px-3 py-3"><Badge variant={t.is_active ? 'success' : 'neutral'}>{t.is_active ? 'active' : 'inactive'}</Badge></td>
                        <td className="px-3 py-3">
                          {t.linked_account ? (
                            <div className="space-y-1">
                              <Badge variant={t.linked_account.is_active ? 'success' : 'neutral'}>{t.linked_account.is_active ? 'linked' : 'linked (inactive)'}</Badge>
                              <p className="text-xs text-slate-600">{t.linked_account.email}</p>
                            </div>
                          ) : (
                            <Badge variant="neutral">no account</Badge>
                          )}
                        </td>
                        {canManage ? (
                          <td className="px-3 py-3">
                            <div className="flex flex-wrap gap-2">
                              <Button size="sm" variant="secondary" onClick={() => { setEditingTeacher(t.id); setTeacherEdit({ staff_number: t.staff_number, first_name: t.first_name, last_name: t.last_name, email: t.email || '', phone: t.phone || '', gender: t.gender, date_of_birth: t.date_of_birth || '', address: t.address || '', qualification: t.qualification || '', employment_date: t.employment_date || '', is_active: t.is_active }) }}>Edit</Button>
                              {!t.linked_account ? (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  onClick={() => {
                                    setAccountTarget(t.id)
                                    setAccountForm({ email: t.email || '', password: '' })
                                  }}
                                >
                                  Create login account
                                </Button>
                              ) : null}
                            </div>
                          </td>
                        ) : null}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {editingTeacher ? (
              <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h3 className="text-sm font-semibold text-slate-900">Edit teacher</h3>
                <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <Field label="Staff number" htmlFor="e-staff"><Input id="e-staff" value={teacherEdit.staff_number} onChange={(e) => setTeacherEdit((f) => ({ ...f, staff_number: e.target.value }))} /></Field>
                  <Field label="First name" htmlFor="e-first"><Input id="e-first" value={teacherEdit.first_name} onChange={(e) => setTeacherEdit((f) => ({ ...f, first_name: e.target.value }))} /></Field>
                  <Field label="Last name" htmlFor="e-last"><Input id="e-last" value={teacherEdit.last_name} onChange={(e) => setTeacherEdit((f) => ({ ...f, last_name: e.target.value }))} /></Field>
                  <Field label="Gender" htmlFor="e-gender"><Select id="e-gender" value={teacherEdit.gender} onChange={(e) => setTeacherEdit((f) => ({ ...f, gender: e.target.value }))}>{genders.map((g) => <option key={g.value} value={g.value}>{g.label}</option>)}</Select></Field>
                  <Field label="Email" htmlFor="e-email"><Input id="e-email" type="email" value={teacherEdit.email} onChange={(e) => setTeacherEdit((f) => ({ ...f, email: e.target.value }))} /></Field>
                  <Field label="Phone" htmlFor="e-phone"><Input id="e-phone" value={teacherEdit.phone} onChange={(e) => setTeacherEdit((f) => ({ ...f, phone: e.target.value }))} /></Field>
                  <Field label="Date of birth" htmlFor="e-dob"><Input id="e-dob" type="date" value={teacherEdit.date_of_birth} onChange={(e) => setTeacherEdit((f) => ({ ...f, date_of_birth: e.target.value }))} /></Field>
                  <Field label="Employment date" htmlFor="e-emp"><Input id="e-emp" type="date" value={teacherEdit.employment_date} onChange={(e) => setTeacherEdit((f) => ({ ...f, employment_date: e.target.value }))} /></Field>
                  <Field label="Qualification" htmlFor="e-qual"><Input id="e-qual" value={teacherEdit.qualification} onChange={(e) => setTeacherEdit((f) => ({ ...f, qualification: e.target.value }))} /></Field>
                  <div className="sm:col-span-2 lg:col-span-3"><Field label="Address" htmlFor="e-addr"><Input id="e-addr" value={teacherEdit.address} onChange={(e) => setTeacherEdit((f) => ({ ...f, address: e.target.value }))} /></Field></div>
                  <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={teacherEdit.is_active} onChange={(e) => setTeacherEdit((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                  <div className="flex gap-2 sm:col-span-2 lg:col-span-3">
                    <Button size="sm" onClick={() => void onSaveTeacher(editingTeacher)} disabled={!!busy}>Save</Button>
                    <Button size="sm" variant="secondary" onClick={() => setEditingTeacher(null)}>Cancel</Button>
                  </div>
                </div>
              </div>
            ) : null}

            {accountTarget ? (
              <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h3 className="text-sm font-semibold text-slate-900">Create login account</h3>
                <p className="mt-1 text-sm text-slate-600">Set the login email and a password (min 12 characters). The account will be assigned the teacher role for this school. If a matching teacher account already exists in this school and is not linked, it will be linked.</p>
                <form
                  className="mt-3 grid gap-3 sm:grid-cols-2"
                  onSubmit={(e) => { e.preventDefault(); void onProvisionAccount(accountTarget) }}
                >
                  <Field label="Login email" htmlFor="acc-email"><Input id="acc-email" type="email" value={accountForm.email} onChange={(e) => setAccountForm((f) => ({ ...f, email: e.target.value }))} required /></Field>
                  <Field label="Password" htmlFor="acc-password" hint="At least 12 characters."><Input id="acc-password" type="password" minLength={12} value={accountForm.password} onChange={(e) => setAccountForm((f) => ({ ...f, password: e.target.value }))} required autoComplete="new-password" /></Field>
                  <div className="flex gap-2 sm:col-span-2">
                    <Button type="submit" size="sm" disabled={!!busy}>{busy === `account-${accountTarget}` ? 'Saving.' : 'Create/link account'}</Button>
                    <Button type="button" size="sm" variant="secondary" onClick={() => { setAccountTarget(null); setAccountForm({ email: '', password: '' }) }}>Cancel</Button>
                  </div>
                </form>
              </div>
            ) : null}
          </Section>

          <Section icon={UserCog} title="Form masters / class teachers" description="Assign one form master per class arm and session. Form masters can review class marks and generate class/student report PDFs for their assigned class.">
            {!canManage ? <p className="mb-3 text-sm text-slate-600">Read-only view. Only school administrators can manage form master assignments.</p> : null}
            {canManage ? (
              <form onSubmit={onCreateClassTeacher} className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Session" htmlFor="ct-session" hint="Only the active academic session can be assigned."><Select id="ct-session" value={classTeacherForm.session_id} onChange={(e) => setClassTeacherForm((f) => ({ ...f, session_id: e.target.value }))} required>{activeSessions.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
                <Field label="Class arm" htmlFor="ct-arm"><Select id="ct-arm" value={classTeacherForm.class_arm_id} onChange={(e) => setClassTeacherForm((f) => ({ ...f, class_arm_id: e.target.value }))} required>{activeArms.map((a) => <option key={a.id} value={a.id}>{armLabel(a)}</option>)}</Select></Field>
                <Field label="Teacher" htmlFor="ct-teacher"><Select id="ct-teacher" value={classTeacherForm.teacher_id} onChange={(e) => setClassTeacherForm((f) => ({ ...f, teacher_id: e.target.value }))} required>{(activeTeachers.length ? activeTeachers : teachers).map((t) => <option key={t.id} value={t.id}>{teacherName(t)} ({t.staff_number})</option>)}</Select></Field>
                <Field label="Signature path" htmlFor="ct-signature" hint="Relative report asset path shown on this class's verification page."><Input id="ct-signature" value={classTeacherForm.signature_path} onChange={(e) => setClassTeacherForm((f) => ({ ...f, signature_path: e.target.value }))} placeholder="form-masters/jss1-a.png" /></Field>
                <div className="sm:col-span-2 lg:col-span-3"><Button type="submit" disabled={!!busy || !classTeacherForm.session_id || !classTeacherForm.class_arm_id || !classTeacherForm.teacher_id}><Plus className="h-4 w-4" aria-hidden="true" /> {busy === 'create-class-teacher' ? 'Saving.' : 'Assign form master'}</Button></div>
              </form>
            ) : null}
            {classTeacherAssignments.length === 0 ? <EmptyState title="No form master assignments" description="No form master/class teacher assignments found." /> : (
              <div className="overflow-x-auto">
                <table className="min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-3 py-2">Session</th><th className="px-3 py-2">Class arm</th><th className="px-3 py-2">Teacher</th><th className="px-3 py-2">Signature path</th>{canManage ? <th className="px-3 py-2">Actions</th> : null}</tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {classTeacherAssignments.map((a) => (
                      <tr key={a.id} className="align-top">
                        <td className="px-3 py-3 text-slate-700">{a.session?.name || a.session_id}</td>
                        <td className="px-3 py-3 text-slate-700">{a.class_arm?.class_level?.name ? `${a.class_arm.class_level.name} - ` : ''}{a.class_arm?.name || a.class_arm_id}</td>
                        <td className="px-3 py-3 font-medium text-slate-900">{a.teacher ? `${teacherName(a.teacher)}${a.teacher.staff_number ? ` (${a.teacher.staff_number})` : ''}` : a.teacher_id}</td>
                        <td className="px-3 py-3 text-slate-700">{a.signature_path || 'Not recorded'}</td>
                        {canManage ? (
                          <td className="px-3 py-3">
                            {editingClassTeacher === a.id ? (
                              <div className="flex flex-wrap items-center gap-2">
                                <Select value={classTeacherTeacherId} onChange={(e) => setClassTeacherTeacherId(e.target.value)} className="mt-0 min-w-[12rem]">
                                  {(activeTeachers.length ? activeTeachers : teachers).map((t) => <option key={t.id} value={t.id}>{teacherName(t)} ({t.staff_number})</option>)}
                                </Select>
                                <Input value={classTeacherSignaturePath} onChange={(e) => setClassTeacherSignaturePath(e.target.value)} placeholder="form-masters/jss1-a.png" className="mt-0 min-w-[14rem]" />
                                <Button size="sm" onClick={() => void onSaveClassTeacher(a.id)} disabled={!!busy}>Save</Button>
                                <Button size="sm" variant="secondary" onClick={() => setEditingClassTeacher(null)}>Cancel</Button>
                              </div>
                            ) : (
                              <div className="flex flex-wrap gap-2">
                                <Button size="sm" variant="secondary" onClick={() => { setEditingClassTeacher(a.id); setClassTeacherTeacherId(a.teacher_id); setClassTeacherSignaturePath(a.signature_path || '') }}>Reassign</Button>
                                <Button size="sm" variant="secondary" onClick={() => void onDeleteClassTeacher(a.id)} disabled={!!busy}>Remove</Button>
                              </div>
                            )}
                          </td>
                        ) : null}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>

          <Section icon={BookCopy} title="Subject assignments" description="Assign teachers to subjects for a class arm within the active academic session.">
            <div className="mb-3 rounded-lg border border-brand-200 bg-brand-50 px-3 py-2 text-xs text-brand-800">
              Assignments are class-based, not per-student. Students enrolled in the selected class and session appear automatically in the teacher roster; newly enrolled students are included and transferred-out students are removed without any extra mapping.
            </div>
            {activeSessions.length === 0 ? <div className="mb-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800" role="alert">No active academic session is configured. Activate a session before assigning teachers.</div> : null}
            {!canManage ? <p className="mb-3 text-sm text-slate-600">Read-only view. Only school administrators can create or update assignments.</p> : null}
            {canManage ? (
              <form onSubmit={onCreateAssignment} className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Field label="Session" htmlFor="a-session" hint="Only the active academic session can be assigned."><Select id="a-session" value={assignForm.session_id} onChange={(e) => setAssignForm((f) => ({ ...f, session_id: e.target.value }))} required>{activeSessions.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
                <Field label="Class arm" htmlFor="a-arm"><Select id="a-arm" value={assignForm.class_arm_id} onChange={(e) => setAssignForm((f) => ({ ...f, class_arm_id: e.target.value }))} required>{activeArms.map((a) => <option key={a.id} value={a.id}>{armLabel(a)}</option>)}</Select></Field>
                <Field label="Subject" htmlFor="a-subject"><Select id="a-subject" value={assignForm.subject_id} onChange={(e) => setAssignForm((f) => ({ ...f, subject_id: e.target.value }))} required>{activeSubjects.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.code})</option>)}</Select></Field>
                <Field label="Teacher" htmlFor="a-teacher"><Select id="a-teacher" value={assignForm.teacher_id} onChange={(e) => setAssignForm((f) => ({ ...f, teacher_id: e.target.value }))} required>{(activeTeachers.length ? activeTeachers : teachers).map((t) => <option key={t.id} value={t.id}>{teacherName(t)} ({t.staff_number})</option>)}</Select></Field>
                <div className="sm:col-span-2 lg:col-span-4"><Button type="submit" disabled={!!busy || !assignForm.session_id || !assignForm.class_arm_id || !assignForm.subject_id || !assignForm.teacher_id}><Plus className="h-4 w-4" aria-hidden="true" /> {busy === 'create-assignment' ? 'Creating…' : 'Create assignment'}</Button></div>
              </form>
            ) : null}
            {assignments.length === 0 ? <EmptyState title="No subject assignments" description="No subject assignments found." /> : (
              <div className="overflow-x-auto">
                <table className="min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-3 py-2">Session</th><th className="px-3 py-2">Class arm</th><th className="px-3 py-2">Subject</th><th className="px-3 py-2">Teacher</th>{canManage ? <th className="px-3 py-2">Actions</th> : null}</tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {assignments.map((a) => (
                      <tr key={a.id} className="align-top">
                        <td className="px-3 py-3 text-slate-700">{a.session?.name || a.session_id}</td>
                        <td className="px-3 py-3 text-slate-700">{a.class_arm?.class_level?.name ? `${a.class_arm.class_level.name} - ` : ''}{a.class_arm?.name || a.class_arm_id}</td>
                        <td className="px-3 py-3 text-slate-700">{a.subject?.name || a.subject_id}{a.subject?.code ? ` (${a.subject.code})` : ''}</td>
                        <td className="px-3 py-3 font-medium text-slate-900">{a.teacher ? `${teacherName(a.teacher)}${a.teacher.staff_number ? ` (${a.teacher.staff_number})` : ''}` : a.teacher_id}</td>
                        {canManage ? (
                          <td className="px-3 py-3">
                            {editingAssign === a.id ? (
                              <div className="flex flex-wrap items-center gap-2">
                                <Select value={assignTeacherId} onChange={(e) => setAssignTeacherId(e.target.value)} className="mt-0 min-w-[12rem]">
                                  {(activeTeachers.length ? activeTeachers : teachers).map((t) => <option key={t.id} value={t.id}>{teacherName(t)} ({t.staff_number})</option>)}
                                </Select>
                                <Button size="sm" onClick={() => void onSaveAssignment(a.id)} disabled={!!busy}>Save</Button>
                                <Button size="sm" variant="secondary" onClick={() => setEditingAssign(null)}>Cancel</Button>
                              </div>
                            ) : (
                              <div className="flex flex-wrap gap-2">
                                <Button size="sm" variant="secondary" onClick={() => { setEditingAssign(a.id); setAssignTeacherId(a.teacher_id) }}>Reassign</Button>
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  className="text-red-600 hover:text-red-700"
                                  onClick={() => void onDeleteAssignment(a)}
                                  disabled={!!busy}
                                >
                                  Remove Assignment
                                </Button>
                              </div>
                            )}
                          </td>
                        ) : null}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>
        </>
      )}
    </div>
  )
}
