import { useCallback, useEffect, useMemo, useState } from 'react'
import { Download, Eye, FileText, Printer, RefreshCw, Users } from 'lucide-react'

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
import { fetchClassTeacherAssignments } from '../services/classTeacherAssignmentService'
import {
  fetchRemarkOptions,
  saveFormMasterRemark,
  savePrincipalRemark,
  savePromotionDecision,
} from '../services/resultService'
import { fetchEnrollments } from '../services/studentService'
import { fetchMyTeacherProfile } from '../services/teacherService'
import {
  downloadReport,
  fetchReportHistory,
  generateClassReport,
  generateStudentReport,
  previewReport,
} from '../services/reportService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const promotionStatuses = [
  { value: 'promoted', label: 'Promoted' },
  { value: 'repeated', label: 'Repeated' },
  { value: 'graduated', label: 'Graduated' },
  { value: 'retained', label: 'Retained' },
]

const emptyRemarkOptions = { form_master: [], principal: {}, head_teacher: {} }

function resolvedRemark(state) {
  return state.custom.trim() || state.option.trim()
}

function Field({ label, htmlFor, children, hint }) {

  return (
    <div>
      <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-700">
        {label}
      </label>
      {children}
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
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

function Textarea(props) {
  return (
    <textarea
      {...props}
      className={cn(
        'mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-200 disabled:bg-slate-50',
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

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename || 'report.pdf'
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

function openBlob(blob) {
  const url = URL.createObjectURL(blob)
  window.open(url, '_blank', 'noopener,noreferrer')
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}

export function ReportsPage() {
  const { user, tenantContext } = useAuth()
  const role = user?.role?.code
  const isPlatformUser = user?.role?.scope === 'platform'
  const hasSchoolContext = Boolean(tenantContext?.school?.id)
  const canAccess = !isPlatformUser || hasSchoolContext
  const isTeacher = role === 'teacher'
  const isPrincipal = role === 'principal' || role === 'school_admin'

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')

  const [sessions, setSessions] = useState([])
  const [terms, setTerms] = useState([])
  const [classArms, setClassArms] = useState([])
  const [enrollments, setEnrollments] = useState([])
  const [history, setHistory] = useState([])
  const [myFormClassArmIds, setMyFormClassArmIds] = useState([])
  const [remarkOptions, setRemarkOptions] = useState(emptyRemarkOptions)

  const [studentForm, setStudentForm] = useState({ enrollment_id: '', term_id: '' })
  const [classForm, setClassForm] = useState({ term_id: '', class_arm_id: '' })
  const [historyFilter, setHistoryFilter] = useState({ report_type: '', term_id: '' })
  const [remarkTarget, setRemarkTarget] = useState('student')
  const [formMasterRemark, setFormMasterRemark] = useState({ option: '', custom: '', reviewed: false })
  const [principalRemark, setPrincipalRemark] = useState({ option: '', custom: '', promotion_status: '' })


  const termLabel = useMemo(() => {
    const sessionById = new Map(sessions.map((s) => [s.id, s]))
    return (t) => {
      const session = sessionById.get(t.session_id)
      return `${session?.name ? `${session.name} · ` : ''}${t.name}`
    }
  }, [sessions])

  const enrollmentLabel = useCallback(
    (e) =>
      `${e.student?.first_name || ''} ${e.student?.last_name || ''} — ${e.session?.name || ''} ${e.class_arm?.class_level?.name || ''} ${e.class_arm?.name || ''}`.trim(),
    [],
  )

  const formMasterOptions = useMemo(
    () => (Array.isArray(remarkOptions.form_master) ? remarkOptions.form_master : []),
    [remarkOptions],
  )

  const principalOptions = useMemo(() => {
    const merged = { ...(remarkOptions.head_teacher || {}), ...(remarkOptions.principal || {}) }
    return Object.entries(merged).map(([grade, text]) => ({ grade, text }))
  }, [remarkOptions])

  const targetEnrollmentIds = useMemo(() => {
    if (remarkTarget === 'class') {
      return enrollments
        .filter((item) => item.class_arm_id === classForm.class_arm_id)
        .map((item) => item.id)
    }
    return studentForm.enrollment_id ? [studentForm.enrollment_id] : []
  }, [classForm.class_arm_id, enrollments, remarkTarget, studentForm.enrollment_id])

  const load = useCallback(
    async (opts = {}) => {
      if (!canAccess) {
        setLoading(false)
        return
      }
      setLoading(true)
      setError(null)
      try {
        const [ses, lvls, enr, hist, options, myProfile, ctas] = await Promise.all([
          fetchSessions(),
          fetchClassLevels(),
          fetchEnrollments(),
          fetchReportHistory(opts.historyParams ?? {}),
          fetchRemarkOptions().catch(() => emptyRemarkOptions),
          isTeacher ? fetchMyTeacherProfile().catch(() => null) : Promise.resolve(null),
          isTeacher ? fetchClassTeacherAssignments().catch(() => []) : Promise.resolve([]),
        ])
        const [termLists, armLists] = await Promise.all([
          Promise.all(ses.map((s) => fetchTerms(s.id))),
          Promise.all(lvls.map((l) => fetchClassArms(l.id))),
        ])
        const allTerms = termLists.flat()
        const flatArms = armLists.flat().map((a) => ({
          ...a,
          levelName: lvls.find((l) => l.id === a.class_level_id)?.name || '',
        }))
        const formClassIds =
          isTeacher && myProfile
            ? ctas.filter((a) => a.teacher_id === myProfile.id).map((a) => a.class_arm_id)
            : []
        const visibleEnrollments =
          isTeacher && formClassIds.length
            ? enr.filter((e) => formClassIds.includes(e.class_arm_id))
            : isTeacher
              ? []
              : enr
        const visibleArms =
          isTeacher && formClassIds.length
            ? flatArms.filter((a) => formClassIds.includes(a.id))
            : isTeacher
              ? []
              : flatArms

        setSessions(ses)
        setTerms(allTerms)
        setClassArms(visibleArms)
        setEnrollments(visibleEnrollments)
        setHistory(hist)
        setRemarkOptions(options && typeof options === 'object' ? options : emptyRemarkOptions)
        setMyFormClassArmIds(formClassIds)
        setStudentForm((f) => ({
          enrollment_id:
            f.enrollment_id && visibleEnrollments.some((e) => e.id === f.enrollment_id)
              ? f.enrollment_id
              : visibleEnrollments[0]?.id || '',
          term_id: f.term_id && allTerms.some((t) => t.id === f.term_id) ? f.term_id : allTerms[0]?.id || '',
        }))
        setClassForm((f) => ({
          term_id: f.term_id && allTerms.some((t) => t.id === f.term_id) ? f.term_id : allTerms[0]?.id || '',
          class_arm_id:
            f.class_arm_id && visibleArms.some((a) => a.id === f.class_arm_id)
              ? f.class_arm_id
              : visibleArms[0]?.id || '',
        }))
      } catch (err) {
        setError(getApiErrorMessage(err, 'Unable to load reports data.'))
      } finally {
        setLoading(false)
      }
    },
    [canAccess, isTeacher],
  )

  useEffect(() => {
    queueMicrotask(() => {
      void load()
    })
  }, [load])

  async function refreshHistory() {
    try {
      const params = {}
      if (historyFilter.report_type) params.report_type = historyFilter.report_type
      if (historyFilter.term_id) params.term_id = historyFilter.term_id
      const hist = await fetchReportHistory(params)
      setHistory(hist)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to refresh report history.'))
    }
  }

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

  async function onGenerateStudent(e) {
    e.preventDefault()
    await run('gen-student', async () => {
      const doc = await generateStudentReport(studentForm)
      saveBlob(doc.blob, doc.filename)
      setMessage('Student report generated and downloaded.')
      await refreshHistory()
    })
  }

  async function onGenerateClass(e) {
    e.preventDefault()
    await run('gen-class', async () => {
      const doc = await generateClassReport(classForm)
      saveBlob(doc.blob, doc.filename)
      setMessage('Class report generated and downloaded.')
      await refreshHistory()
    })
  }

  async function onPreview(id) {
    await run(`preview-${id}`, async () => {
      const doc = await previewReport(id)
      openBlob(doc.blob)
    })
  }

  async function onDownload(id) {
    await run(`download-${id}`, async () => {
      const doc = await downloadReport(id)
      saveBlob(doc.blob, doc.filename)
    })
  }

  async function onSaveFormMasterRemark(event) {
    event.preventDefault()
    const remark = resolvedRemark(formMasterRemark)
    if (!remark) {
      setError('Select or enter a Form Master remark.')
      return
    }
    if (!formMasterRemark.reviewed) {
      setError('Confirm review before saving a Form Master remark.')
      return
    }
    if (!targetEnrollmentIds.length) {
      setError('Select at least one student.')
      return
    }
    await run('save-form-master-remark', async () => {
      const outcomes = await saveFormMasterRemark({
        remark,
        reviewed: true,
        enrollment_ids: targetEnrollmentIds,
      })
      const count = Array.isArray(outcomes) ? outcomes.length : targetEnrollmentIds.length
      setMessage(`Form Master remark saved for ${count} student(s).`)
    })
  }

  async function onSavePrincipalRemark(event) {
    event.preventDefault()
    const remark = resolvedRemark(principalRemark)
    if (!remark) {
      setError('Select or enter a principal remark.')
      return
    }
    if (!targetEnrollmentIds.length) {
      setError('Select at least one student.')
      return
    }
    await run('save-principal-remark', async () => {
      const outcomes = await savePrincipalRemark({
        remark,
        promotion_status: principalRemark.promotion_status || undefined,
        enrollment_ids: targetEnrollmentIds,
      })
      const count = Array.isArray(outcomes) ? outcomes.length : targetEnrollmentIds.length
      setMessage(`Principal remark saved for ${count} student(s).`)
    })
  }

  async function onSavePromotionDecision(event) {
    event.preventDefault()
    if (!principalRemark.promotion_status) {
      setError('Select a promotion status before saving.')
      return
    }
    if (!targetEnrollmentIds.length) {
      setError('Select at least one student.')
      return
    }
    await run('save-promotion-decision', async () => {
      const outcomes = await savePromotionDecision({
        promotion_status: principalRemark.promotion_status,
        enrollment_ids: targetEnrollmentIds,
      })
      const count = Array.isArray(outcomes) ? outcomes.length : targetEnrollmentIds.length
      setMessage(`Promotion decision saved for ${count} student(s).`)
    })
  }

  if (isPlatformUser && !hasSchoolContext) {

    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Reports"
          title="Student & class reports"
          description="Generate, preview, and download school-scoped PDF reports."
        />
        <Card className="p-6">
          <p className="text-sm text-slate-700">
            Select a school context from the top bar to work with reports for a specific school.
          </p>
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Reports"
        title="Student & class reports"
        description="Generate, preview, and download PDF reports for the selected school context."
        actions={
          <Button variant="secondary" onClick={() => load()} disabled={loading || !!busy}>
            <RefreshCw className={cn('h-4 w-4', loading ? 'animate-spin' : '')} aria-hidden="true" />
            Refresh
          </Button>
        }
      />

      {message ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {message}
        </div>
      ) : null}
      {error ? <ErrorState title="Reports error" description={error} onRetry={() => load()} /> : null}

      {loading ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600">
          <Spinner /> Loading reports…
        </Card>
      ) : (
        <>
          {isTeacher && myFormClassArmIds.length === 0 ? (
            <Card className="p-5 text-sm text-slate-700">
              No class-teacher assignment found. Form master report access requires a class teacher assignment for the session/class. Subject-teacher assignments alone do not grant class report access.
            </Card>
          ) : null}
          <div className="grid gap-6 lg:grid-cols-2">
            <Section icon={FileText} title="Student report" description="Generate a PDF report for one enrolled student and term.">
              <form onSubmit={onGenerateStudent} className="space-y-3">
                <Field label="Enrollment" htmlFor="student-enrollment">
                  <Select
                    id="student-enrollment"
                    value={studentForm.enrollment_id}
                    onChange={(e) => setStudentForm((f) => ({ ...f, enrollment_id: e.target.value }))}
                    required
                    disabled={!enrollments.length}
                  >
                    <option value="">Select enrollment</option>
                    {enrollments.map((en) => (
                      <option key={en.id} value={en.id}>
                        {enrollmentLabel(en)}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field label="Term" htmlFor="student-term">
                  <Select
                    id="student-term"
                    value={studentForm.term_id}
                    onChange={(e) => setStudentForm((f) => ({ ...f, term_id: e.target.value }))}
                    required
                    disabled={!terms.length}
                  >
                    <option value="">Select term</option>
                    {terms.map((t) => (
                      <option key={t.id} value={t.id}>
                        {termLabel(t)}
                      </option>
                    ))}
                  </Select>
                </Field>
                <div className="flex flex-wrap gap-2 pt-1">
                  <Button type="submit" disabled={!!busy || !studentForm.enrollment_id || !studentForm.term_id}>
                    <Download className="h-4 w-4" aria-hidden="true" />
                    {busy === 'gen-student' ? 'Generating…' : 'Generate & download'}
                  </Button>
                </div>
                {!enrollments.length || !terms.length ? (
                  <p className="text-xs text-slate-500">Enrollments and terms are required to generate a student report.</p>
                ) : null}
              </form>
            </Section>

            <Section icon={Users} title="Class report" description="Generate a PDF report for a class arm and term.">
              <form onSubmit={onGenerateClass} className="space-y-3">
                <Field label="Term" htmlFor="class-term">
                  <Select
                    id="class-term"
                    value={classForm.term_id}
                    onChange={(e) => setClassForm((f) => ({ ...f, term_id: e.target.value }))}
                    required
                    disabled={!terms.length}
                  >
                    <option value="">Select term</option>
                    {terms.map((t) => (
                      <option key={t.id} value={t.id}>
                        {termLabel(t)}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field label="Class arm" htmlFor="class-arm">
                  <Select
                    id="class-arm"
                    value={classForm.class_arm_id}
                    onChange={(e) => setClassForm((f) => ({ ...f, class_arm_id: e.target.value }))}
                    required
                    disabled={!classArms.length}
                  >
                    <option value="">Select class arm</option>
                    {classArms.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.levelName ? `${a.levelName} � ${a.name}` : a.name}
                      </option>
                    ))}
                  </Select>
                </Field>
                <div className="flex flex-wrap gap-2 pt-1">
                  <Button type="submit" disabled={!!busy || !classForm.term_id || !classForm.class_arm_id}>
                    <Download className="h-4 w-4" aria-hidden="true" />
                    {busy === 'gen-class' ? 'Generating.' : 'Generate class reports'}
                  </Button>
                </div>
                {!terms.length || !classArms.length ? (
                  <p className="text-xs text-slate-500">Terms and class arms are required to generate a class report.</p>
                ) : null}
              </form>
            </Section>
          </div>

          {(isTeacher && myFormClassArmIds.length > 0) || isPrincipal ? (
            <Section
              icon={FileText}
              title="Remarks and promotion"
              description="Save Form Master and principal remarks for the selected student or class arm."
            >
              <div className="mb-5 max-w-sm">
                <Field label="Apply remarks to" htmlFor="remark-target">
                  <Select
                    id="remark-target"
                    value={remarkTarget}
                    onChange={(event) => setRemarkTarget(event.target.value)}
                  >
                    <option value="student">Selected student report enrollment</option>
                    <option value="class">All enrollments in selected class arm</option>
                  </Select>
                </Field>
                <p className="mt-1 text-xs text-slate-500">
                  {targetEnrollmentIds.length
                    ? `${targetEnrollmentIds.length} enrollment(s) selected.`
                    : 'No enrollment selected for remarks.'}
                </p>
              </div>
              <div className="grid gap-6 lg:grid-cols-2">
                {isTeacher && myFormClassArmIds.length > 0 ? (
                  <form className="space-y-3 rounded-lg border border-slate-200 p-4" onSubmit={onSaveFormMasterRemark}>
                    <h3 className="text-sm font-semibold text-slate-900">Form Master remark</h3>
                    <Field label="Predefined remark" htmlFor="form-master-option">
                      <Select
                        id="form-master-option"
                        value={formMasterRemark.option}
                        onChange={(event) => setFormMasterRemark((state) => ({ ...state, option: event.target.value }))}
                      >
                        <option value="">Select a predefined remark</option>
                        {formMasterOptions.map((remark) => (
                          <option key={remark} value={remark}>
                            {remark}
                          </option>
                        ))}
                      </Select>
                    </Field>
                    <Field label="Custom Form Master remark" htmlFor="form-master-custom">
                      <Textarea
                        id="form-master-custom"
                        rows={3}
                        maxLength={1000}
                        value={formMasterRemark.custom}
                        placeholder="Overrides the predefined remark when entered."
                        onChange={(event) => setFormMasterRemark((state) => ({ ...state, custom: event.target.value }))}
                      />
                    </Field>
                    <label className="flex items-start gap-2 text-sm text-slate-700">
                      <input
                        type="checkbox"
                        className="mt-1"
                        checked={formMasterRemark.reviewed}
                        onChange={(event) => setFormMasterRemark((state) => ({ ...state, reviewed: event.target.checked }))}
                      />
                      I have reviewed the results for the selected students
                    </label>
                    <Button
                      type="submit"
                      size="sm"
                      disabled={
                        !!busy ||
                        !targetEnrollmentIds.length ||
                        !formMasterRemark.reviewed ||
                        !resolvedRemark(formMasterRemark)
                      }
                    >
                      Save Form Master remark
                    </Button>
                  </form>
                ) : null}

                {isPrincipal ? (
                  <form className="space-y-3 rounded-lg border border-slate-200 p-4" onSubmit={onSavePrincipalRemark}>
                    <h3 className="text-sm font-semibold text-slate-900">Principal remark and promotion</h3>
                    <Field label="Predefined principal remark" htmlFor="principal-option">
                      <Select
                        id="principal-option"
                        value={principalRemark.option}
                        onChange={(event) => setPrincipalRemark((state) => ({ ...state, option: event.target.value }))}
                      >
                        <option value="">Select a grade-based remark</option>
                        {principalOptions.map((item) => (
                          <option key={item.grade} value={item.text}>
                            {item.grade} — {item.text}
                          </option>
                        ))}
                      </Select>
                    </Field>
                    <Field label="Custom principal remark" htmlFor="principal-custom">
                      <Textarea
                        id="principal-custom"
                        rows={3}
                        maxLength={1000}
                        value={principalRemark.custom}
                        placeholder="Overrides the predefined remark when entered."
                        onChange={(event) => setPrincipalRemark((state) => ({ ...state, custom: event.target.value }))}
                      />
                    </Field>
                    <Field label="Promotion status" htmlFor="promotion-status">
                      <Select
                        id="promotion-status"
                        value={principalRemark.promotion_status}
                        onChange={(event) => setPrincipalRemark((state) => ({ ...state, promotion_status: event.target.value }))}
                      >
                        <option value="">No promotion decision</option>
                        {promotionStatuses.map((item) => (
                          <option key={item.value} value={item.value}>
                            {item.label}
                          </option>
                        ))}
                      </Select>
                    </Field>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="submit"
                        size="sm"
                        disabled={!!busy || !targetEnrollmentIds.length || !resolvedRemark(principalRemark)}
                      >
                        Save principal remark
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={onSavePromotionDecision}
                        disabled={!!busy || !targetEnrollmentIds.length || !principalRemark.promotion_status}
                      >
                        Save promotion decision
                      </Button>
                    </div>
                  </form>
                ) : null}
              </div>
            </Section>
          ) : null}

          <Section
            icon={Printer}

            title="Generated report history"
            description="Preview or download previously generated PDF reports."
          >
            <div className="mb-4 flex flex-wrap items-end gap-3">
              <div className="w-48">
                <Field label="Type" htmlFor="history-type">
                  <Select
                    id="history-type"
                    value={historyFilter.report_type}
                    onChange={(e) => setHistoryFilter((f) => ({ ...f, report_type: e.target.value }))}
                  >
                    <option value="">All types</option>
                    <option value="student">Student</option>
                    <option value="class">Class</option>
                  </Select>
                </Field>
              </div>
              <div className="w-64">
                <Field label="Term" htmlFor="history-term">
                  <Select
                    id="history-term"
                    value={historyFilter.term_id}
                    onChange={(e) => setHistoryFilter((f) => ({ ...f, term_id: e.target.value }))}
                  >
                    <option value="">All terms</option>
                    {terms.map((t) => (
                      <option key={t.id} value={t.id}>
                        {termLabel(t)}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
              <Button variant="secondary" type="button" onClick={refreshHistory} disabled={!!busy}>
                Apply filters
              </Button>
            </div>

            {history.length === 0 ? (
              <EmptyState title="No reports yet" description="Generated student and class reports will appear here." />
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Type</th>
                      <th className="px-3 py-2">Filename</th>
                      <th className="px-3 py-2">Students</th>
                      <th className="px-3 py-2">Generated</th>
                      <th className="px-3 py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {history.map((r) => (
                      <tr key={r.id} className="align-top">
                        <td className="px-3 py-3">
                          <Badge variant={r.report_type === 'class' ? 'brand' : 'neutral'}>
                            {r.report_type}
                          </Badge>
                        </td>
                        <td className="px-3 py-3 font-medium text-slate-900">{r.filename}</td>
                        <td className="px-3 py-3 text-slate-700">{r.student_count}</td>
                        <td className="px-3 py-3 text-slate-600">
                          {r.created_at ? new Date(r.created_at).toLocaleString() : '—'}
                        </td>
                        <td className="px-3 py-3">
                          <div className="flex flex-wrap gap-2">
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => onPreview(r.id)}
                              disabled={!!busy}
                            >
                              <Eye className="h-4 w-4" aria-hidden="true" />
                              {busy === `preview-${r.id}` ? 'Opening…' : 'Preview'}
                            </Button>
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => onDownload(r.id)}
                              disabled={!!busy}
                            >
                              <Download className="h-4 w-4" aria-hidden="true" />
                              {busy === `download-${r.id}` ? 'Saving…' : 'Download'}
                            </Button>
                          </div>
                        </td>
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
