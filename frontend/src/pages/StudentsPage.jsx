import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  GraduationCap,
  Link as LinkIcon,
  Plus,
  RefreshCw,
  Shield,
  Unlink,
  Upload,
  UserPlus,
  Users,
} from 'lucide-react'
import { Link } from 'react-router-dom'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { fetchClassArms, fetchClassLevels, fetchSessions } from '../services/academicService'
import {
  bulkIssueStudentPortalAccess,
  bulkReprintStudentPortalAccess,
  createEnrollment,
  createGuardian,
  createStudent,
  fetchEnrollments,
  fetchGuardians,
  fetchStudentGuardians,
  fetchStudentPortalAccess,
  fetchStudents,
  issueStudentPortalAccess,
  linkStudentGuardian,
  reprintStudentPortalAccess,
  unlinkStudentGuardian,
  updateEnrollment,
  updateGuardian,
  updateStudent,
  updateStudentGuardian,
} from '../services/studentService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'
import { printAccessSlips } from '../utils/printAccessSlips'

const genders = [
  { value: 'male', label: 'Male' },
  { value: 'female', label: 'Female' },
  { value: 'other', label: 'Other' },
]
const studentStatuses = ['active', 'graduated', 'transferred', 'withdrawn', 'suspended']
const enrollmentStatuses = ['active', 'promoted', 'repeated', 'transferred', 'graduated', 'withdrawn']

const defaultStudentForm = {
  admission_number: '', first_name: '', middle_name: '', last_name: '',
  gender: 'male', date_of_birth: '', email: '', phone: '', address: '',
  admission_date: '', status: 'active',
}
const defaultGuardianForm = {
  first_name: '', last_name: '', relationship_type: '', phone: '', email: '',
  address: '', occupation: '', is_active: true,
}
const defaultEnrollmentForm = {
  session_id: '', class_arm_id: '', status: 'active', enrolled_on: '', remarks: '',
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
        'mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition focus:border-brand-500 focus:ring-2 focus:ring-brand-200',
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

export function StudentsPage() {
  const { user, tenantContext } = useAuth()
  const isPlatformUser = user?.role?.scope === 'platform'
  const isSchoolAdmin = user?.role?.code === 'school_admin'
  const canWrite = isSchoolAdmin
  const hasSchoolContext = Boolean(tenantContext?.school || user?.school)
  const canLoad = hasSchoolContext && user?.role?.scope === 'school'

  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')

  const [students, setStudents] = useState([])
  const [guardians, setGuardians] = useState([])
  const [enrollments, setEnrollments] = useState([])
  const [sessions, setSessions] = useState([])
  const [classArms, setClassArms] = useState([])
  const [selectedStudentId, setSelectedStudentId] = useState(null)
  const [studentLinks, setStudentLinks] = useState([])
  const [portalAccess, setPortalAccess] = useState({ has_active_access: false, issued_at: null })
  const [issuedAccessId, setIssuedAccessId] = useState('')
  const [bulkSessionId, setBulkSessionId] = useState('')
  const [bulkClassArmId, setBulkClassArmId] = useState('')
  const [bulkClassSearch, setBulkClassSearch] = useState('')
  const [bulkResult, setBulkResult] = useState(null)
  const [reprintUnavailable, setReprintUnavailable] = useState([])
  const [printSlips, setPrintSlips] = useState([])
  const [printError, setPrintError] = useState("")

  const [studentForm, setStudentForm] = useState(defaultStudentForm)
  const [editingStudentId, setEditingStudentId] = useState(null)
  const [studentEdit, setStudentEdit] = useState(defaultStudentForm)
  const [guardianForm, setGuardianForm] = useState(defaultGuardianForm)
  const [editingGuardianId, setEditingGuardianId] = useState(null)
  const [guardianEdit, setGuardianEdit] = useState(defaultGuardianForm)
  const [linkGuardianId, setLinkGuardianId] = useState('')
  const [enrollmentForm, setEnrollmentForm] = useState(defaultEnrollmentForm)
  const [editingEnrollmentId, setEditingEnrollmentId] = useState(null)
  const [enrollmentEdit, setEnrollmentEdit] = useState({ session_id: '', class_arm_id: '', status: 'active', enrolled_on: '', completed_on: '', remarks: '' })
  const [studentSearch, setStudentSearch] = useState('')
  const [studentSectionFilter, setStudentSectionFilter] = useState('')
  const [studentClassFilter, setStudentClassFilter] = useState('')
  const [studentSessionFilter, setStudentSessionFilter] = useState('')
  const [studentStatusFilter, setStudentStatusFilter] = useState('')
  const [studentSort, setStudentSort] = useState('name_asc')

  const selectedStudent = useMemo(
    () => students.find((s) => s.id === selectedStudentId) || null,
    [students, selectedStudentId],
  )
  const selectedEnrollments = useMemo(
    () => enrollments.filter((e) => e.student_id === selectedStudentId),
    [enrollments, selectedStudentId],
  )
  const latestEnrollmentByStudent = useMemo(() => {
    const map = new Map()
    for (const e of enrollments) {
      const cur = map.get(e.student_id)
      if (!cur) { map.set(e.student_id, e); continue }
      const curDate = cur.enrolled_on || ''
      const nextDate = e.enrolled_on || ''
      if (nextDate > curDate) map.set(e.student_id, e)
    }
    return map
  }, [enrollments])
  const filteredStudents = useMemo(() => {
    const q = studentSearch.trim().toLowerCase()
    const filtered = students.filter((st) => {
      const enrollment = latestEnrollmentByStudent.get(st.id)
      const name = `${st.first_name} ${st.middle_name || ''} ${st.last_name}`.toLowerCase()
      const admission = String(st.admission_number || '').toLowerCase()
      const matchesSearch = !q || name.includes(q) || admission.includes(q)
      const matchesStatus = !studentStatusFilter || st.status === studentStatusFilter
      const matchesSession = !studentSessionFilter || enrollment?.session_id === studentSessionFilter
      const matchesClass = !studentClassFilter || enrollment?.class_arm_id === studentClassFilter
      const section = enrollment?.class_arm?.class_level?.section || ''
      const matchesSection = !studentSectionFilter || section === studentSectionFilter
      return matchesSearch && matchesStatus && matchesSession && matchesClass && matchesSection
    })
    const sorted = [...filtered].sort((a, b) => {
      if (studentSort === 'admission_asc') return String(a.admission_number).localeCompare(String(b.admission_number), undefined, { numeric: true, sensitivity: 'base' })
      if (studentSort === 'admission_desc') return String(b.admission_number).localeCompare(String(a.admission_number), undefined, { numeric: true, sensitivity: 'base' })
      const an = `${a.last_name} ${a.first_name} ${a.middle_name || ''}`.toLowerCase()
      const bn = `${b.last_name} ${b.first_name} ${b.middle_name || ''}`.toLowerCase()
      return studentSort === 'name_desc' ? bn.localeCompare(an) : an.localeCompare(bn)
    })
    return sorted
  }, [students, studentSearch, studentStatusFilter, studentSessionFilter, studentClassFilter, studentSectionFilter, studentSort, latestEnrollmentByStudent])
  const hasStudentListControls = Boolean(studentSearch.trim() || studentSectionFilter || studentClassFilter || studentSessionFilter || studentStatusFilter || studentSort !== 'name_asc')

  const activeSessions = useMemo(
    () => sessions.filter((s) => s.is_active),
    [sessions],
  )
  const activeClassArms = useMemo(
    () => classArms.filter((a) => a.is_active && a.levelIsActive),
    [classArms],
  )
  const filteredBulkClassArms = useMemo(() => {
    const q = bulkClassSearch.trim().toLowerCase()
    if (!q) return classArms
    return classArms.filter((a) => String(a.label || '').toLowerCase().includes(q))
  }, [classArms, bulkClassSearch])
  const canCreateEnrollment = Boolean(
    selectedStudentId && activeSessions.length > 0 && activeClassArms.length > 0,
  )
  const editSessionOptions = useMemo(() => {
    if (!enrollmentEdit.session_id) return activeSessions
    return sessions.some((s) => s.id === enrollmentEdit.session_id)
      ? sessions.filter((s) => s.is_active || s.id === enrollmentEdit.session_id)
      : activeSessions
  }, [sessions, activeSessions, enrollmentEdit.session_id])
  const editClassArmOptions = useMemo(() => {
    if (!enrollmentEdit.class_arm_id) return activeClassArms
    return classArms.some((a) => a.id === enrollmentEdit.class_arm_id)
      ? classArms.filter(
          (a) =>
            (a.is_active && a.levelIsActive) || a.id === enrollmentEdit.class_arm_id,
        )
      : activeClassArms
  }, [classArms, activeClassArms, enrollmentEdit.class_arm_id])

  const loadLinks = useCallback(async (studentId) => {
    if (!studentId) { setStudentLinks([]); return }
    try {
      const data = await fetchStudentGuardians(studentId)
      setStudentLinks(data)
    } catch {
      setStudentLinks([])
    }
  }, [])

  const loadPortalAccess = useCallback(async (studentId) => {
    if (!studentId || !canWrite) {
      setPortalAccess({ has_active_access: false, issued_at: null })
      return
    }
    try {
      const data = await fetchStudentPortalAccess(studentId)
      setPortalAccess(data)
    } catch {
      setPortalAccess({ has_active_access: false, issued_at: null })
    }
  }, [canWrite])

  const loadAll = useCallback(async (opts = {}) => {
    if (!canLoad) return
    setIsLoading(true)
    setLoadError('')
    try {
      const [st, gd, en, ses, levels] = await Promise.all([
        fetchStudents(),
        fetchGuardians(),
        fetchEnrollments(),
        fetchSessions(),
        fetchClassLevels(),
      ])
      const armsNested = await Promise.all(levels.map((l) => fetchClassArms(l.id).catch(() => [])))
      const flatArms = armsNested.flat().map((a) => {
        const lvl = levels.find((l) => l.id === a.class_level_id)
        return {
          ...a,
          label: `${lvl?.name || 'Level'} - ${a.name}`,
          levelIsActive: Boolean(lvl?.is_active),
        }
      })
      setStudents(st)
      setGuardians(gd)
      setEnrollments(en)
      setSessions(ses)
      setClassArms(flatArms)
      const nextId = opts.studentId && st.some((s) => s.id === opts.studentId)
        ? opts.studentId
        : st.some((s) => s.id === selectedStudentId) ? selectedStudentId : st[0]?.id || null
      setSelectedStudentId(nextId)
      if (nextId) {
        await loadLinks(nextId)
        await loadPortalAccess(nextId)
      } else {
        setStudentLinks([])
        setPortalAccess({ has_active_access: false, issued_at: null })
      }
    } catch (error) {
      setLoadError(getApiErrorMessage(error, 'Unable to load student data.'))
    } finally {
      setIsLoading(false)
    }
  }, [canLoad, loadLinks, loadPortalAccess, selectedStudentId])

  useEffect(() => {
    if (!canLoad) return undefined
    const t = setTimeout(() => { void loadAll() }, 0)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canLoad, tenantContext?.school?.id])

  async function selectStudent(studentId) {
    setSelectedStudentId(studentId)
    setActionError('')
    setMessage('')
    setIssuedAccessId('')
    setReprintUnavailable([])
    setPrintError('')
    await loadLinks(studentId)
    await loadPortalAccess(studentId)
  }

  async function handlePrintSlips() {
    setPrintError('')
    const result = await printAccessSlips(printSlips)
    if (!result?.ok) {
      setPrintError(result?.error || 'Unable to open the print dialog. Please allow printing and try again.')
    }
  }

  function run(key, fn) {
    return async (e) => {
      e?.preventDefault?.()
      setBusy(key); setActionError(''); setMessage('')
      try { await fn() } catch (error) { setActionError(getApiErrorMessage(error, 'Action failed.')) }
      finally { setBusy('') }
    }
  }

  const onCreateStudent = run('create-student', async () => {
    const created = await createStudent({
      admission_number: studentForm.admission_number.trim(),
      first_name: studentForm.first_name.trim(),
      middle_name: toOptional(studentForm.middle_name),
      last_name: studentForm.last_name.trim(),
      gender: studentForm.gender,
      date_of_birth: toOptional(studentForm.date_of_birth),
      email: toOptional(studentForm.email),
      phone: toOptional(studentForm.phone),
      address: toOptional(studentForm.address),
      admission_date: toOptional(studentForm.admission_date),
      status: studentForm.status,
    })
    setStudentForm(defaultStudentForm)
    setMessage(`Student "${created.first_name} ${created.last_name}" created.`)
    await loadAll({ studentId: created.id })
  })

  const onUpdateStudent = run('update-student', async () => {
    const updated = await updateStudent(editingStudentId, {
      admission_number: studentEdit.admission_number.trim(),
      first_name: studentEdit.first_name.trim(),
      middle_name: toOptional(studentEdit.middle_name),
      last_name: studentEdit.last_name.trim(),
      gender: studentEdit.gender,
      date_of_birth: toOptional(studentEdit.date_of_birth),
      email: toOptional(studentEdit.email),
      phone: toOptional(studentEdit.phone),
      address: toOptional(studentEdit.address),
      admission_date: toOptional(studentEdit.admission_date),
      status: studentEdit.status,
    })
    setEditingStudentId(null)
    setMessage(`Student "${updated.first_name} ${updated.last_name}" updated.`)
    await loadAll({ studentId: updated.id })
  })

  const onCreateGuardian = run('create-guardian', async () => {
    const created = await createGuardian({
      first_name: guardianForm.first_name.trim(),
      last_name: guardianForm.last_name.trim(),
      relationship_type: guardianForm.relationship_type.trim(),
      phone: toOptional(guardianForm.phone),
      email: toOptional(guardianForm.email),
      address: toOptional(guardianForm.address),
      occupation: toOptional(guardianForm.occupation),
      is_active: guardianForm.is_active,
    })
    setGuardianForm(defaultGuardianForm)
    setMessage(`Guardian "${created.first_name} ${created.last_name}" created.`)
    await loadAll()
  })

  const onUpdateGuardian = run('update-guardian', async () => {
    const updated = await updateGuardian(editingGuardianId, {
      first_name: guardianEdit.first_name.trim(),
      last_name: guardianEdit.last_name.trim(),
      relationship_type: guardianEdit.relationship_type.trim(),
      phone: toOptional(guardianEdit.phone),
      email: toOptional(guardianEdit.email),
      address: toOptional(guardianEdit.address),
      occupation: toOptional(guardianEdit.occupation),
      is_active: guardianEdit.is_active,
    })
    setEditingGuardianId(null)
    setMessage(`Guardian "${updated.first_name} ${updated.last_name}" updated.`)
    await loadAll()
  })

  const onLinkGuardian = run('link-guardian', async () => {
    if (!selectedStudentId || !linkGuardianId) return
    await linkStudentGuardian(selectedStudentId, { guardian_id: linkGuardianId, is_primary: false })
    setLinkGuardianId('')
    setMessage('Guardian linked to student.')
    await loadLinks(selectedStudentId)
  })

  const onTogglePrimary = (link) => run(`primary-${link.id}`, async () => {
    await updateStudentGuardian(selectedStudentId, link.id, { is_primary: !link.is_primary })
    await loadLinks(selectedStudentId)
  })()

  const onUnlink = (link) => run(`unlink-${link.id}`, async () => {
    await unlinkStudentGuardian(selectedStudentId, link.id)
    setMessage('Guardian unlinked.')
    await loadLinks(selectedStudentId)
  })()

  const onCreateEnrollment = run('create-enrollment', async () => {
    if (!selectedStudentId) return
    const created = await createEnrollment({
      student_id: selectedStudentId,
      session_id: enrollmentForm.session_id,
      class_arm_id: enrollmentForm.class_arm_id,
      status: enrollmentForm.status,
      enrolled_on: toOptional(enrollmentForm.enrolled_on),
      remarks: toOptional(enrollmentForm.remarks),
    })
    setEnrollmentForm(defaultEnrollmentForm)
    if (created.issued_portal_access_id) {
      setIssuedAccessId(created.issued_portal_access_id)
      setMessage(`Enrollment created (${created.status}). Student Access ID issued - copy it now; it will not be shown again.`)
    } else {
      setMessage(`Enrollment created (${created.status}).`)
    }
    await loadAll({ studentId: selectedStudentId })
  })

  async function issueForStudent(studentId) {
    const st = students.find((s) => s.id === studentId)
    if (!st) return
    const status = await fetchStudentPortalAccess(studentId)
    if (status.has_active_access) {
      const ok = window.confirm(`Reissue access code for ${st.first_name} ${st.last_name}? The old code will stop working immediately.`)
      if (!ok) {
        await selectStudent(studentId)
        return
      }
    }
    const issued = await issueStudentPortalAccess(studentId)
    await selectStudent(studentId)
    setIssuedAccessId(issued.access_id)
    setPortalAccess({ has_active_access: true, issued_at: issued.issued_at })
    setPrintSlips([{
      student_id: issued.student_id,
      student_name: `${st.first_name} ${st.last_name}`,
      admission_number: st.admission_number || '',
      class_name: selectedEnrollments.find((e)=>e.student_id===studentId) ? (()=>{const e=selectedEnrollments.find((x)=>x.student_id===studentId); return `${e.class_arm?.class_level?.name || ''} ${e.class_arm?.name || ''}`.trim() || '-'})() : '-',
      access_id: issued.access_id,
      school_name: tenantContext?.school?.name || user?.school?.name || 'School',
      school_code: tenantContext?.school?.code || user?.school?.code || '',
      portal_url: `${window.location.origin}/student-portal/login`,
      issued_at: issued.issued_at,
    }])
    setMessage(`Student Access ID ${status.has_active_access ? 'reissued' : 'issued'} for ${st.first_name} ${st.last_name}. Print/save the slip before leaving this preview.`)
  }

  const onIssuePortalAccess = run('issue-portal-access', async () => {
    if (!selectedStudentId) return
    await issueForStudent(selectedStudentId)
  })

  const onBulkIssuePortalAccess = run('bulk-issue-portal-access', async () => {
    if (!bulkSessionId || !bulkClassArmId) return
    const ok = window.confirm('Generate class access codes for students without active codes? Existing active codes will be preserved.')
    if (!ok) return
    const result = await bulkIssueStudentPortalAccess({ session_id: bulkSessionId, class_arm_id: bulkClassArmId })
    setBulkResult(result)
    setReprintUnavailable([])
    setPrintSlips(result.slips || [])
    setMessage(`Bulk issuance complete: ${result.issued_count} issued, ${result.skipped_active_count} skipped, ${result.failed_count} failed.`)
    if (selectedStudentId) await loadPortalAccess(selectedStudentId)
  })

  const onBulkReprintPortalAccess = run('bulk-reprint-portal-access', async () => {
    if (!bulkSessionId || !bulkClassArmId) return
    const result = await bulkReprintStudentPortalAccess({ session_id: bulkSessionId, class_arm_id: bulkClassArmId })
    setBulkResult(null)
    setReprintUnavailable(result.unavailable || [])
    setPrintSlips(result.slips || [])
    setMessage(`Reprint ready: ${result.slips?.length || 0} slip(s). ${result.unavailable?.length || 0} unavailable.`)
  })

  const onReprintStudentAccess = run('reprint-portal-access', async () => {
    if (!selectedStudentId) return
    const slip = await reprintStudentPortalAccess(selectedStudentId)
    setReprintUnavailable([])
    setPrintSlips([slip])
    setMessage(`Reprint ready for ${selectedStudent?.first_name || 'student'} ${selectedStudent?.last_name || ''}.`.trim())
  })

  const onUpdateEnrollment = run('update-enrollment', async () => {
    const updated = await updateEnrollment(editingEnrollmentId, {
      session_id: enrollmentEdit.session_id,
      class_arm_id: enrollmentEdit.class_arm_id,
      status: enrollmentEdit.status,
      enrolled_on: enrollmentEdit.enrolled_on || undefined,
      completed_on: toOptional(enrollmentEdit.completed_on),
      remarks: toOptional(enrollmentEdit.remarks),
    })
    setEditingEnrollmentId(null)
    setMessage(`Enrollment updated (${updated.status}).`)
    await loadAll({ studentId: selectedStudentId })
  })

  if (isPlatformUser && !hasSchoolContext) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="School module · Phase 10" title="Students" description="Manage student profiles, guardians, and enrollment history." />
        <Card className="p-6"><EmptyState icon={Shield} title="Select a school context" description="Platform users must select a school tenant context before managing students. Use Schools to choose a tenant context." /></Card>
      </div>
    )
  }

  if (!canLoad) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="School module · Phase 10" title="Students" description="Manage student profiles, guardians, and enrollment history." />
        <Card className="p-6"><EmptyState icon={Shield} title="School access required" description="Student records are available to authorized school-scoped roles (administrator, principal, teacher, accountant)." /></Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="School module · Phase 10"
        title="Students"
        description="Manage student profiles, guardians, links, and enrollment history for the selected school."
        actions={
          <Button variant="secondary" size="sm" onClick={() => loadAll()} disabled={isLoading}>
            <RefreshCw className={cn('h-3.5 w-3.5', isLoading && 'animate-spin')} aria-hidden="true" /> Refresh
          </Button>
        }
      />

      {!canWrite ? <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">Read-only view. Only school administrators can create or modify student, guardian, and enrollment records.</div> : null}
      {actionError ? <ErrorState title="Action failed" description={actionError} /> : null}
      {message ? <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">{message}</div> : null}

      {printSlips.length ? (
        <Card className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Access slip preview</h2>
              <p className="text-xs text-slate-500">Print or save this preview now. Plaintext access codes are shown only here and are not stored.</p>
            </div>
            <Button size="sm" onClick={handlePrintSlips} disabled={!printSlips.length}>Print Access Slips</Button>
          </div>
          {printError ? <div className="mt-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{printError}</div> : null}
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {printSlips.map((slip, idx) => (
              <div key={`${slip.student_id}-${idx}`} className="rounded-lg border border-slate-300 p-4 text-sm">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{slip.school_name}</p>
                <p className="mt-1 font-semibold text-slate-900">{slip.student_name}</p>
                <p className="text-slate-700">Admission No: {slip.admission_number}</p>
                <p className="text-slate-700">Class: {slip.class_name}</p>
                <p className="text-slate-700">School Code: {slip.school_code}</p>
                <p className="mt-2 font-medium text-slate-900">Student Access ID: <span className="font-mono">{slip.access_id}</span></p>
                <p className="mt-1 text-xs text-slate-600">Portal: {slip.portal_url}</p>
              </div>
            ))}
          </div>
        </Card>
      ) : null}

      {isLoading ? (
        <div className="flex justify-center py-12"><Spinner label="Loading students" /></div>
      ) : loadError ? (
        <ErrorState title="Unable to load student data" description={loadError} onRetry={() => loadAll()} />
      ) : (
        <div className="space-y-6">
          <Section icon={Users} title="Students" description="Student profiles and admission records.">
            <div className="grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
              <div className="space-y-3">
                {canWrite ? (
                  <form className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2" onSubmit={onCreateStudent}>
                    <div className="sm:col-span-2 flex flex-wrap items-center justify-between gap-2"><div className="text-sm font-medium text-slate-800">Add Student</div><span className="text-xs text-slate-500">Use Bulk Add Students for CSV import.</span></div>
                    <Field label="Admission number" htmlFor="st-adm"><Input id="st-adm" required value={studentForm.admission_number} onChange={(e) => setStudentForm((f) => ({ ...f, admission_number: e.target.value }))} /></Field>
                    <Field label="Status" htmlFor="st-status"><Select id="st-status" value={studentForm.status} onChange={(e) => setStudentForm((f) => ({ ...f, status: e.target.value }))}>{studentStatuses.map((s) => <option key={s} value={s}>{s}</option>)}</Select></Field>
                    <Field label="First name" htmlFor="st-first"><Input id="st-first" required value={studentForm.first_name} onChange={(e) => setStudentForm((f) => ({ ...f, first_name: e.target.value }))} /></Field>
                    <Field label="Last name" htmlFor="st-last"><Input id="st-last" required value={studentForm.last_name} onChange={(e) => setStudentForm((f) => ({ ...f, last_name: e.target.value }))} /></Field>
                    <Field label="Middle name" htmlFor="st-mid"><Input id="st-mid" value={studentForm.middle_name} onChange={(e) => setStudentForm((f) => ({ ...f, middle_name: e.target.value }))} /></Field>
                    <Field label="Gender" htmlFor="st-gender"><Select id="st-gender" value={studentForm.gender} onChange={(e) => setStudentForm((f) => ({ ...f, gender: e.target.value }))}>{genders.map((g) => <option key={g.value} value={g.value}>{g.label}</option>)}</Select></Field>
                    <Field label="Date of birth" htmlFor="st-dob"><Input id="st-dob" type="date" value={studentForm.date_of_birth} onChange={(e) => setStudentForm((f) => ({ ...f, date_of_birth: e.target.value }))} /></Field>
                    <Field label="Admission date" htmlFor="st-adm-date"><Input id="st-adm-date" type="date" value={studentForm.admission_date} onChange={(e) => setStudentForm((f) => ({ ...f, admission_date: e.target.value }))} /></Field>
                    <Field label="Email" htmlFor="st-email"><Input id="st-email" type="email" value={studentForm.email} onChange={(e) => setStudentForm((f) => ({ ...f, email: e.target.value }))} /></Field>
                    <Field label="Phone" htmlFor="st-phone"><Input id="st-phone" value={studentForm.phone} onChange={(e) => setStudentForm((f) => ({ ...f, phone: e.target.value }))} /></Field>
                    <div className="sm:col-span-2"><Button type="submit" size="sm" disabled={busy === 'create-student'}><Plus className="h-3.5 w-3.5" />Create student</Button></div>
                  </form>
                ) : null}
                <div className="rounded-lg border border-slate-200 p-4 space-y-3">
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    <Field label="Search students" htmlFor="st-search" hint="Name or admission number"><Input id="st-search" value={studentSearch} onChange={(e) => setStudentSearch(e.target.value)} placeholder="Search name or admission number" /></Field>
                    <Field label="Section" htmlFor="st-filter-section"><Select id="st-filter-section" value={studentSectionFilter} onChange={(e)=>setStudentSectionFilter(e.target.value)}><option value="">All sections</option><option value="nursery">Nursery</option><option value="primary">Primary</option><option value="junior_secondary">Junior secondary</option><option value="senior_secondary">Senior secondary</option></Select></Field>
                    <Field label="Class" htmlFor="st-filter-class"><Select id="st-filter-class" value={studentClassFilter} onChange={(e)=>setStudentClassFilter(e.target.value)}><option value="">All classes</option>{classArms.map((a)=><option key={a.id} value={a.id}>{a.label}</option>)}</Select></Field>
                    <Field label="Academic session" htmlFor="st-filter-session"><Select id="st-filter-session" value={studentSessionFilter} onChange={(e)=>setStudentSessionFilter(e.target.value)}><option value="">All sessions</option>{sessions.map((s)=><option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
                    <Field label="Enrolment/status" htmlFor="st-filter-status"><Select id="st-filter-status" value={studentStatusFilter} onChange={(e)=>setStudentStatusFilter(e.target.value)}><option value="">All statuses</option>{studentStatuses.map((s)=><option key={s} value={s}>{s}</option>)}</Select></Field>
                    <Field label="Sort by" htmlFor="st-sort"><Select id="st-sort" value={studentSort} onChange={(e)=>setStudentSort(e.target.value)}><option value="name_asc">Name (A-Z)</option><option value="name_desc">Name (Z-A)</option><option value="admission_asc">Admission number (asc)</option><option value="admission_desc">Admission number (desc)</option></Select></Field>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                    <span>Showing {filteredStudents.length} of {students.length} students</span>
                    {hasStudentListControls ? <Button size="sm" variant="ghost" onClick={()=>{ setStudentSearch(''); setStudentSectionFilter(''); setStudentClassFilter(''); setStudentSessionFilter(''); setStudentStatusFilter(''); setStudentSort('name_asc') }}>Clear all</Button> : null}
                  </div>
                </div>
                <div className="space-y-2 max-h-[28rem] overflow-auto pr-1">
                  {filteredStudents.length === 0 ? <EmptyState icon={Users} title={students.length === 0 ? 'No students' : 'No matching students'} description={students.length === 0 ? 'Create a student profile to begin.' : 'Try adjusting or clearing your search and filters.'} /> : filteredStudents.map((st) => (
                    <div key={st.id} className={cn('rounded-lg border p-3', selectedStudentId === st.id ? 'border-brand-300 bg-brand-50/40' : 'border-slate-200')}>
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <button type="button" className="text-left" onClick={() => selectStudent(st.id)}>
                          <p className="text-sm font-semibold text-slate-900">{st.first_name} {st.last_name}</p>
                          <p className="text-xs text-slate-500">{st.admission_number} · {st.gender}</p>
                        </button>
                        <div className="flex items-center gap-2">
                          <Badge variant={st.status === 'active' ? 'success' : 'neutral'}>{st.status}</Badge>
                          {canWrite ? <Button size="sm" variant="ghost" onClick={() => run(`issue-${st.id}`, () => issueForStudent(st.id))()} disabled={busy !== ''}>Generate/Reissue code</Button> : null}
                          {canWrite ? <Button size="sm" variant="ghost" onClick={() => { setEditingStudentId(st.id); setStudentEdit({ admission_number: st.admission_number, first_name: st.first_name, middle_name: st.middle_name || '', last_name: st.last_name, gender: st.gender, date_of_birth: st.date_of_birth || '', email: st.email || '', phone: st.phone || '', address: st.address || '', admission_date: st.admission_date || '', status: st.status }) }}>Edit</Button> : null}
                        </div>
                      </div>
                      {editingStudentId === st.id ? (
                        <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={onUpdateStudent}>
                          <Input aria-label="Admission number" required value={studentEdit.admission_number} onChange={(e) => setStudentEdit((f) => ({ ...f, admission_number: e.target.value }))} />
                          <Select aria-label="Student status" value={studentEdit.status} onChange={(e) => setStudentEdit((f) => ({ ...f, status: e.target.value }))}>{studentStatuses.map((s) => <option key={s} value={s}>{s}</option>)}</Select>
                          <Input aria-label="First name" required value={studentEdit.first_name} onChange={(e) => setStudentEdit((f) => ({ ...f, first_name: e.target.value }))} />
                          <Input aria-label="Last name" required value={studentEdit.last_name} onChange={(e) => setStudentEdit((f) => ({ ...f, last_name: e.target.value }))} />
                          <div className="sm:col-span-2 flex gap-2"><Button type="submit" size="sm" disabled={busy === 'update-student'}>Save</Button><Button type="button" size="sm" variant="secondary" onClick={() => setEditingStudentId(null)}>Cancel</Button></div>
                        </form>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>

              <div className="space-y-4">
                <div className="rounded-lg border border-slate-200 p-4">
                  <h3 className="text-sm font-semibold text-slate-900">Selected student</h3>
                  {!selectedStudent ? <p className="mt-2 text-sm text-slate-500">Select a student to view guardians and enrollment history.</p> : (
                    <>
                      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                        <div><dt className="text-slate-500">Name</dt><dd className="font-medium text-slate-900">{selectedStudent.first_name} {selectedStudent.last_name}</dd></div>
                        <div><dt className="text-slate-500">Admission</dt><dd className="font-medium text-slate-900">{selectedStudent.admission_number}</dd></div>
                        <div><dt className="text-slate-500">Email</dt><dd className="font-medium text-slate-900">{selectedStudent.email || '-'}</dd></div>
                        <div><dt className="text-slate-500">Phone</dt><dd className="font-medium text-slate-900">{selectedStudent.phone || '-'}</dd></div>
                      </dl>
                      {canWrite ? (
                        <div className="mt-4 rounded-md border border-slate-200 bg-slate-50 p-3">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <p className="text-sm font-medium text-slate-900">Student Portal Access</p>
                              <p className="text-xs text-slate-500">
                                {portalAccess.has_active_access
                                  ? `Active ID issued ${portalAccess.issued_at ? new Date(portalAccess.issued_at).toLocaleString() : ''}`.trim()
                                  : 'No active Student Access ID.'}
                                {portalAccess.has_active_access && !portalAccess.can_reprint ? ' Original code unavailable for reprint.' : ''}
                              </p>
                            </div>
                            <div className="flex flex-wrap gap-2">
                              <Button size="sm" variant="secondary" onClick={onIssuePortalAccess} disabled={busy === 'issue-portal-access'}>
                                {portalAccess.has_active_access ? 'Reissue Access ID' : 'Issue Access ID'}
                              </Button>
                              <Button size="sm" variant="secondary" onClick={onReprintStudentAccess} disabled={busy === 'reprint-portal-access' || !portalAccess.has_active_access || !portalAccess.can_reprint}>
                                Reprint Access Slip
                              </Button>
                            </div>
                          </div>
                          {issuedAccessId ? (
                            <div className="mt-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
                              <p className="font-medium">New Student Access ID (shown once)</p>
                              <p className="mt-1 font-mono tracking-wide">{issuedAccessId}</p>
                              <p className="mt-1 text-xs text-amber-800">Share securely. Reissuing invalidates the previous ID and active student sessions.</p>
                            </div>
                          ) : null}
                        </div>
                      ) : null}
                    </>
                  )}
                </div>

                {canWrite ? (
                  <div className="rounded-lg border border-slate-200 p-4 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-900">Class access code issuance</h3>
                      <Button size="sm" variant="secondary" onClick={handlePrintSlips} disabled={!printSlips.length}>Print Access Slips</Button>
                    </div>
                    {printError ? <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{printError}</div> : null}
                    <p className="text-xs text-slate-500">Generate codes only for students without active codes. Reprint uses saved active codes and never rotates older codes. Plaintext codes are not stored in browser storage or logs. Bulk actions apply to the selected class/session, not visible search results.</p>
                    <div className="grid gap-2 sm:grid-cols-2">
                      <Field label="Session" htmlFor="bulk-session"><Select id="bulk-session" value={bulkSessionId} onChange={(e)=>setBulkSessionId(e.target.value)}><option value="">Select session</option>{sessions.map((s)=><option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
                      <Field label="Class arm" htmlFor="bulk-arm"><Select id="bulk-arm" value={bulkClassArmId} onChange={(e)=>setBulkClassArmId(e.target.value)}><option value="">Select class arm</option>{filteredBulkClassArms.map((a)=><option key={a.id} value={a.id}>{a.label}</option>)}</Select></Field>
                      <Field label="Find class" htmlFor="bulk-class-search"><Input id="bulk-class-search" placeholder="Search class" value={bulkClassSearch} onChange={(e)=>setBulkClassSearch(e.target.value)} /></Field>
                      <Field label="Find student in list" htmlFor="bulk-student-search"><Input id="bulk-student-search" placeholder="Name or admission no." value={studentSearch} onChange={(e)=>setStudentSearch(e.target.value)} /></Field>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" onClick={onBulkIssuePortalAccess} disabled={!bulkSessionId || !bulkClassArmId || busy === 'bulk-issue-portal-access'}>Generate Class Access Codes</Button>
                      <Button size="sm" variant="secondary" onClick={onBulkReprintPortalAccess} disabled={!bulkSessionId || !bulkClassArmId || busy === 'bulk-reprint-portal-access'}>Reprint Class Access Codes</Button>
                    </div>
                    <p className="text-xs text-slate-500">Use the student list search/filters above to locate students; access codes are never shown in lists.</p>
                    {bulkResult ? (
                      <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
                        Issued: {bulkResult.issued_count} · Skipped active: {bulkResult.skipped_active_count} · Failed: {bulkResult.failed_count}
                        {bulkResult.failures?.length ? <div className="mt-1 text-red-700">{bulkResult.failures.join('; ')}</div> : null}
                      </div>
                    ) : null}
                    {reprintUnavailable.length ? (
                      <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                        <p className="font-medium">Unavailable for reprint (credentials unchanged):</p>
                        <ul className="mt-1 list-disc pl-4">
                          {reprintUnavailable.map((u) => <li key={`${u.admission_number}-${u.reason}`}>{u.admission_number}: {u.reason}</li>)}
                        </ul>
                      </div>
                    ) : null}
                  </div>
                ) : null}

                <div className="rounded-lg border border-slate-200 p-4 space-y-3">
                  <div className="flex items-center gap-2"><LinkIcon className="h-4 w-4 text-brand-700" /><h3 className="text-sm font-semibold text-slate-900">Guardian links</h3></div>
                  {!selectedStudent ? <p className="text-sm text-slate-500">Select a student first.</p> : (
                    <>
                      {canWrite ? (
                        <form className="flex flex-wrap items-end gap-2" onSubmit={onLinkGuardian}>
                          <div className="min-w-[12rem] flex-1">
                            <Field label="Link guardian" htmlFor="link-g">
                              <Select id="link-g" value={linkGuardianId} onChange={(e) => setLinkGuardianId(e.target.value)}>
                                <option value="">Select guardian</option>
                                {guardians.map((g) => <option key={g.id} value={g.id}>{g.first_name} {g.last_name} ({g.relationship_type})</option>)}
                              </Select>
                            </Field>
                          </div>
                          <Button type="submit" size="sm" disabled={!linkGuardianId || busy === 'link-guardian'}>Link</Button>
                        </form>
                      ) : null}
                      {studentLinks.length === 0 ? <p className="text-sm text-slate-500">No guardians linked.</p> : (
                        <ul className="space-y-2">
                          {studentLinks.map((link) => (
                            <li key={link.id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 px-3 py-2 text-sm">
                              <span><span className="font-medium">{link.guardian.first_name} {link.guardian.last_name}</span> <span className="text-slate-500">({link.guardian.relationship_type})</span> {link.is_primary ? <Badge variant="brand">Primary</Badge> : null}</span>
                              {canWrite ? (
                                <span className="flex gap-1">
                                  <Button size="sm" variant="ghost" onClick={() => onTogglePrimary(link)} disabled={busy !== ''}>{link.is_primary ? 'Unset primary' : 'Set primary'}</Button>
                                  <Button size="sm" variant="ghost" onClick={() => onUnlink(link)} disabled={busy !== ''}><Unlink className="h-3.5 w-3.5" />Unlink</Button>
                                </span>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      )}
                    </>
                  )}
                </div>
              </div>
            </div>
          </Section>

          <Section icon={UserPlus} title="Guardians" description="Guardian records for this school.">
            <div className="grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
              {canWrite ? (
                <form className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2" onSubmit={onCreateGuardian}>
                  <div className="sm:col-span-2 text-sm font-medium text-slate-800">Create guardian</div>
                  <Field label="First name" htmlFor="g-first"><Input id="g-first" required value={guardianForm.first_name} onChange={(e) => setGuardianForm((f) => ({ ...f, first_name: e.target.value }))} /></Field>
                  <Field label="Last name" htmlFor="g-last"><Input id="g-last" required value={guardianForm.last_name} onChange={(e) => setGuardianForm((f) => ({ ...f, last_name: e.target.value }))} /></Field>
                  <Field label="Relationship" htmlFor="g-rel"><Input id="g-rel" required value={guardianForm.relationship_type} onChange={(e) => setGuardianForm((f) => ({ ...f, relationship_type: e.target.value }))} placeholder="Parent" /></Field>
                  <Field label="Phone" htmlFor="g-phone"><Input id="g-phone" value={guardianForm.phone} onChange={(e) => setGuardianForm((f) => ({ ...f, phone: e.target.value }))} /></Field>
                  <Field label="Email" htmlFor="g-email"><Input id="g-email" type="email" value={guardianForm.email} onChange={(e) => setGuardianForm((f) => ({ ...f, email: e.target.value }))} /></Field>
                  <label className="flex items-center gap-2 text-sm text-slate-700 mt-6"><input type="checkbox" checked={guardianForm.is_active} onChange={(e) => setGuardianForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                  <div className="sm:col-span-2"><Button type="submit" size="sm" disabled={busy === 'create-guardian'}><Plus className="h-3.5 w-3.5" />Create guardian</Button></div>
                </form>
              ) : <div />}
              <div className="space-y-2 max-h-[24rem] overflow-auto pr-1">
                {guardians.length === 0 ? <EmptyState icon={UserPlus} title="No guardians" description="Create guardian records to link to students." /> : guardians.map((g) => (
                  <div key={g.id} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-900">{g.first_name} {g.last_name}</p>
                        <p className="text-xs text-slate-500">{g.relationship_type}{g.phone ? ` · ${g.phone}` : ''}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={g.is_active ? 'success' : 'neutral'}>{g.is_active ? 'Active' : 'Inactive'}</Badge>
                        {canWrite ? <Button size="sm" variant="ghost" onClick={() => { setEditingGuardianId(g.id); setGuardianEdit({ first_name: g.first_name, last_name: g.last_name, relationship_type: g.relationship_type, phone: g.phone || '', email: g.email || '', address: g.address || '', occupation: g.occupation || '', is_active: g.is_active }) }}>Edit</Button> : null}
                      </div>
                    </div>
                    {editingGuardianId === g.id ? (
                      <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={onUpdateGuardian}>
                        <Input aria-label="Guardian first name" required value={guardianEdit.first_name} onChange={(e) => setGuardianEdit((f) => ({ ...f, first_name: e.target.value }))} />
                        <Input aria-label="Guardian last name" required value={guardianEdit.last_name} onChange={(e) => setGuardianEdit((f) => ({ ...f, last_name: e.target.value }))} />
                        <Input aria-label="Relationship type" required value={guardianEdit.relationship_type} onChange={(e) => setGuardianEdit((f) => ({ ...f, relationship_type: e.target.value }))} />
                        <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={guardianEdit.is_active} onChange={(e) => setGuardianEdit((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                        <div className="sm:col-span-2 flex gap-2"><Button type="submit" size="sm" disabled={busy === 'update-guardian'}>Save</Button><Button type="button" size="sm" variant="secondary" onClick={() => setEditingGuardianId(null)}>Cancel</Button></div>
                      </form>
                    ) : null}
                  </div>
                ))}
              </div>
            </div>
          </Section>

          <Section icon={GraduationCap} title="Enrollment history" description="Enroll students into sessions/classes and track promotions, transfers, and status changes.">
            <div className="space-y-4">
              {canWrite ? (
                <form className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2 lg:grid-cols-5" onSubmit={onCreateEnrollment}>
                  <div className="sm:col-span-2 lg:col-span-5 text-sm font-medium text-slate-800">Create enrollment {selectedStudent ? <span className="font-normal text-slate-500">for {selectedStudent.first_name} {selectedStudent.last_name}</span> : <span className="font-normal text-amber-700">(select a student first)</span>}</div>
                  {!selectedStudent ? null : (activeSessions.length === 0 || activeClassArms.length === 0) ? (
                    <div className="sm:col-span-2 lg:col-span-5 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
                      {activeSessions.length === 0
                        ? 'No active academic session is available. Activate a session in Academic setup before enrolling students.'
                        : 'No active class arm is available. Activate a class level and class arm in Academic setup before enrolling students.'}
                    </div>
                  ) : null}
                  <Field label="Session" htmlFor="en-ses" hint={activeSessions.length === 0 ? 'Requires an active academic session.' : undefined}><Select id="en-ses" required disabled={activeSessions.length === 0} value={enrollmentForm.session_id} onChange={(e) => setEnrollmentForm((f) => ({ ...f, session_id: e.target.value }))}><option value="">Select session</option>{activeSessions.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
                  <Field label="Class arm" htmlFor="en-arm" hint={activeClassArms.length === 0 ? 'Requires an active class arm and level.' : undefined}><Select id="en-arm" required disabled={activeClassArms.length === 0} value={enrollmentForm.class_arm_id} onChange={(e) => setEnrollmentForm((f) => ({ ...f, class_arm_id: e.target.value }))}><option value="">Select class arm</option>{activeClassArms.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}</Select></Field>
                  <Field label="Status" htmlFor="en-status"><Select id="en-status" value={enrollmentForm.status} onChange={(e) => setEnrollmentForm((f) => ({ ...f, status: e.target.value }))}>{enrollmentStatuses.map((s) => <option key={s} value={s}>{s}</option>)}</Select></Field>
                  <Field label="Enrolled on" htmlFor="en-date"><Input id="en-date" type="date" value={enrollmentForm.enrolled_on} onChange={(e) => setEnrollmentForm((f) => ({ ...f, enrolled_on: e.target.value }))} /></Field>
                  <Field label="Remarks" htmlFor="en-rem"><Input id="en-rem" value={enrollmentForm.remarks} onChange={(e) => setEnrollmentForm((f) => ({ ...f, remarks: e.target.value }))} /></Field>
                  <div className="sm:col-span-2 lg:col-span-5"><Button type="submit" size="sm" disabled={!canCreateEnrollment || busy === 'create-enrollment'}><Plus className="h-3.5 w-3.5" />Create enrollment</Button></div>
                </form>
              ) : null}

              <div className="space-y-2">
                {!selectedStudent ? <EmptyState icon={GraduationCap} title="Select a student" description="Choose a student to view and manage enrollment history." /> : selectedEnrollments.length === 0 ? <EmptyState icon={GraduationCap} title="No enrollments" description="No enrollment history for this student yet." /> : selectedEnrollments.map((en) => (
                  <div key={en.id} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-900">{en.session?.name} · {en.class_arm?.class_level?.name} {en.class_arm?.name}</p>
                        <p className="text-xs text-slate-500">Enrolled {en.enrolled_on}{en.completed_on ? ` · Completed ${en.completed_on}` : ''}{en.remarks ? ` · ${en.remarks}` : ''}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={en.status === 'active' ? 'success' : 'neutral'}>{en.status}</Badge>
                        {canWrite ? <Button size="sm" variant="ghost" onClick={() => { setEditingEnrollmentId(en.id); setEnrollmentEdit({ session_id: en.session_id, class_arm_id: en.class_arm_id, status: en.status, enrolled_on: en.enrolled_on || '', completed_on: en.completed_on || '', remarks: en.remarks || '' }) }}>Edit</Button> : null}
                      </div>
                    </div>
                    {editingEnrollmentId === en.id ? (
                      <form className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3" onSubmit={onUpdateEnrollment}>
                        <Select aria-label="Enrollment session" required value={enrollmentEdit.session_id} onChange={(e) => setEnrollmentEdit((f) => ({ ...f, session_id: e.target.value }))}>{editSessionOptions.map((s) => <option key={s.id} value={s.id}>{s.name}{s.is_active ? '' : ' (inactive)'}</option>)}</Select>
                        <Select aria-label="Enrollment class arm" required value={enrollmentEdit.class_arm_id} onChange={(e) => setEnrollmentEdit((f) => ({ ...f, class_arm_id: e.target.value }))}>{editClassArmOptions.map((a) => <option key={a.id} value={a.id}>{a.label}{a.is_active && a.levelIsActive ? '' : ' (inactive)'}</option>)}</Select>
                        <Select aria-label="Enrollment status" value={enrollmentEdit.status} onChange={(e) => setEnrollmentEdit((f) => ({ ...f, status: e.target.value }))}>{enrollmentStatuses.map((s) => <option key={s} value={s}>{s}</option>)}</Select>
                        <Input aria-label="Enrolled on" type="date" required value={enrollmentEdit.enrolled_on} onChange={(e) => setEnrollmentEdit((f) => ({ ...f, enrolled_on: e.target.value }))} />
                        <Input aria-label="Completed on" type="date" value={enrollmentEdit.completed_on} onChange={(e) => setEnrollmentEdit((f) => ({ ...f, completed_on: e.target.value }))} />
                        <Input aria-label="Remarks" value={enrollmentEdit.remarks} onChange={(e) => setEnrollmentEdit((f) => ({ ...f, remarks: e.target.value }))} />
                        <div className="sm:col-span-2 lg:col-span-3 flex gap-2"><Button type="submit" size="sm" disabled={busy === 'update-enrollment'}>Save</Button><Button type="button" size="sm" variant="secondary" onClick={() => setEditingEnrollmentId(null)}>Cancel</Button></div>
                      </form>
                    ) : null}
                  </div>
                ))}
              </div>
            </div>
          </Section>
        </div>
      )}
    </div>
  )
}
