import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Calculator,
  CheckCircle2,
  ClipboardCheck,
  FileCheck2,
  GraduationCap,
  Plus,
  RefreshCw,
  Send,
  Shield,
  Stamp,
} from 'lucide-react'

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
  fetchSubjects,
  fetchTerms,
} from '../services/academicService'
import { fetchEnrollments } from '../services/studentService'
import {
  approveResult,
  calculateResults,
  createAssessmentComponent,
  createGradeBand,
  createGradingScale,
  createResult,
  fetchAssessmentComponents,
  fetchGradingScales,
  fetchResults,
  publishResult,
  submitResult,
  updateAssessmentComponent,
  updateResult,
  verifyResult,
} from '../services/resultService'
import { fetchSubjectAssignments } from '../services/subjectAssignmentService'
import { fetchClassTeacherAssignments } from '../services/classTeacherAssignmentService'
import { fetchMyTeacherProfile } from '../services/teacherService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const componentTypes = [
  { value: 'continuous_assessment', label: 'Continuous assessment' },
  { value: 'examination', label: 'Examination' },
]
const defaultGradingScaleForm = { name: 'Default grading scale', description: '', is_default: true }
const defaultGradeBandForm = { grade: '', min_score: '', max_score: '', remark: '', sort_order: '1' }
const statusVariant = {
  draft: 'neutral',
  submitted: 'warning',
  verified: 'brand',
  approved: 'success',
  published: 'success',
}

const defaultComponentForm = {
  name: '',
  code: '',
  component_type: 'continuous_assessment',
  max_score: '40',
  sort_order: 1,
  is_active: true,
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

function buildScoreMap(scores = []) {
  const map = {}
  for (const s of scores) map[s.component_id] = String(s.score ?? '')
  return map
}

function scoresPayload(components, scoreMap) {
  return components
    .filter((c) => scoreMap[c.id] !== undefined && scoreMap[c.id] !== '')
    .map((c) => ({ component_id: c.id, score: Number(scoreMap[c.id]) }))
}

function armLabel(arm) {
  const level = arm.class_level?.name ? `${arm.class_level.name} ` : ''
  return `${level}${arm.name}`.trim() || arm.id
}

function enrollmentSessionId(enrollment) {
  return enrollment?.session_id || enrollment?.session?.id || ''
}

function enrollmentClassArmId(enrollment) {
  return enrollment?.class_arm_id || enrollment?.class_arm?.id || ''
}

function enrollmentPair(enrollment) {
  return `${enrollmentSessionId(enrollment)}|${enrollmentClassArmId(enrollment)}`
}

export function ResultsPage() {
  const { user, tenantContext } = useAuth()
  const role = user?.role?.code
  const scope = user?.role?.scope
  const isPlatformUser = scope === 'platform'
  const hasSchoolContext = Boolean(tenantContext?.school || user?.school)
  const isTeacher = role === 'teacher'
  const canLoad = hasSchoolContext && (isPlatformUser || scope === 'school')

  const canManageComponents = role === 'school_admin'
  const canWriteScores = role === 'teacher'
  const canSubmit = role === 'teacher'
  const canVerify = role === 'school_admin'
  const canApprove = role === 'principal' || (role === 'school_admin' && !tenantContext?.has_principal)
  const canPublish = role === 'school_admin'

  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')

  const [components, setComponents] = useState([])
  const [results, setResults] = useState([])
  const [enrollments, setEnrollments] = useState([])
  const [subjects, setSubjects] = useState([])
  const [sessions, setSessions] = useState([])
  const [terms, setTerms] = useState([])
  const [classArms, setClassArms] = useState([])
  const [myAssignments, setMyAssignments] = useState([])
  const [myFormAssignments, setMyFormAssignments] = useState([])

  const [componentForm, setComponentForm] = useState(defaultComponentForm)
  const [editingComponentId, setEditingComponentId] = useState(null)
  const [componentEdit, setComponentEdit] = useState(defaultComponentForm)
  const [gradingScales, setGradingScales] = useState([])
  const [gradingScaleForm, setGradingScaleForm] = useState(defaultGradingScaleForm)
  const [gradeBandForm, setGradeBandForm] = useState(defaultGradeBandForm)
  const [selectedGradingScaleId, setSelectedGradingScaleId] = useState('')

  const [selectedResultId, setSelectedResultId] = useState(null)
  const [createForm, setCreateForm] = useState({ enrollment_id: '', term_id: '', subject_id: '' })
  const [createScores, setCreateScores] = useState({})
  const [editScores, setEditScores] = useState({})
  const [calcForm, setCalcForm] = useState({ term_id: '', class_arm_id: '', subject_id: '' })
  const [resultSearch, setResultSearch] = useState('')
  const [resultTermFilter, setResultTermFilter] = useState('')
  const [resultClassFilter, setResultClassFilter] = useState('')
  const [resultSubjectFilter, setResultSubjectFilter] = useState('')
  const [resultStatusFilter, setResultStatusFilter] = useState('')
  const [resultSort, setResultSort] = useState('name_asc')

  const selectedResult = useMemo(
    () => results.find((r) => r.id === selectedResultId) || null,
    [results, selectedResultId],
  )
  const filteredResults = useMemo(() => {
    const q = resultSearch.trim().toLowerCase()
    const filtered = results.filter((r) => {
      const student = r.enrollment?.student || r.student
      const name = `${student?.first_name || ''} ${student?.last_name || ''}`.toLowerCase()
      const admission = String(student?.admission_number || '').toLowerCase()
      const classArmId = enrollmentClassArmId(r.enrollment) || r.class_arm_id
      const matchesSearch = !q || name.includes(q) || admission.includes(q)
      const matchesTerm = !resultTermFilter || r.term_id === resultTermFilter
      const matchesClass = !resultClassFilter || classArmId === resultClassFilter
      const matchesSubject = !resultSubjectFilter || r.subject_id === resultSubjectFilter
      const matchesStatus = !resultStatusFilter || r.status === resultStatusFilter
      return matchesSearch && matchesTerm && matchesClass && matchesSubject && matchesStatus
    })
    return [...filtered].sort((a, b) => {
      const as = a.enrollment?.student || a.student
      const bs = b.enrollment?.student || b.student
      const an = `${as?.last_name || ''} ${as?.first_name || ''}`.toLowerCase()
      const bn = `${bs?.last_name || ''} ${bs?.first_name || ''}`.toLowerCase()
      const admissionCmp = String(as?.admission_number || '').localeCompare(String(bs?.admission_number || ''), undefined, { numeric: true, sensitivity: 'base' })
      if (resultSort === 'admission_asc') return admissionCmp
      if (resultSort === 'admission_desc') return -admissionCmp
      if (resultSort === 'name_desc') return bn.localeCompare(an)
      return an.localeCompare(bn)
    })
  }, [results, resultSearch, resultTermFilter, resultClassFilter, resultSubjectFilter, resultStatusFilter, resultSort])
  const hasResultControls = Boolean(resultSearch.trim() || resultTermFilter || resultClassFilter || resultSubjectFilter || resultStatusFilter || resultSort !== 'name_asc')
  const activeComponents = useMemo(() => components.filter((c) => c.is_active), [components])
  const defaultGradingScale = useMemo(
    () => gradingScales.find((s) => s.is_default) || null,
    [gradingScales],
  )
  const gradingReady = Boolean(defaultGradingScale?.bands?.length)
  const activeSession = useMemo(() => sessions.find((s) => s.is_active) || null, [sessions])
  const activeTerm = useMemo(
    () =>
      terms.find((term) => term.session_id === activeSession?.id && term.is_active) || null,
    [terms, activeSession],
  )
  const hasActivePeriod = Boolean(activeSession && activeTerm)
  const activePeriodLabel = activeSession && activeTerm
    ? `${activeSession.name} · ${activeTerm.name}`
    : ''
  const isFormMaster = isTeacher && myFormAssignments.length > 0
  const canCalculate = isFormMaster
  const canDoAnyWrite =
    canManageComponents || canWriteScores || canCalculate || canSubmit || canVerify || canApprove || canPublish
  const calcArms = useMemo(() => {
    if (!isFormMaster) return []
    const allowedIds = new Set(myFormAssignments.map((a) => a.class_arm_id))
    return classArms.filter((arm) => allowedIds.has(arm.id))
  }, [classArms, isFormMaster, myFormAssignments])
  const scoreEntryEnabled = canWriteScores && hasActivePeriod
  const canEditSelectedResult = useMemo(() => {
    if (!scoreEntryEnabled || !selectedResult || selectedResult.status !== 'draft') return false
    if (!isTeacher) return true
    return myAssignments.some(
      (a) =>
        a.session_id === enrollmentSessionId(selectedResult.enrollment) &&
        a.class_arm_id === enrollmentClassArmId(selectedResult.enrollment) &&
        a.subject_id === selectedResult.subject_id,
    )
  }, [scoreEntryEnabled, selectedResult, isTeacher, myAssignments])
  const selectedEnrollment = useMemo(
    () => enrollments.find((e) => e.id === createForm.enrollment_id) || null,
    [enrollments, createForm.enrollment_id],
  )
  const termsForCreate = useMemo(() => {
    if (!isTeacher) {
      if (!selectedEnrollment) return terms
      return terms.filter((t) => t.session_id === enrollmentSessionId(selectedEnrollment))
    }
    if (!selectedEnrollment || !activeTerm || enrollmentSessionId(selectedEnrollment) !== activeTerm.session_id) {
      return []
    }
    return [activeTerm]
  }, [isTeacher, terms, selectedEnrollment, activeTerm])

  const subjectsForCreate = useMemo(() => {
    if (!isTeacher) return subjects
    if (!selectedEnrollment || (activeSession && enrollmentSessionId(selectedEnrollment) !== activeSession.id)) {
      return []
    }
    const allowed = new Set(
      myAssignments
        .filter(
          (a) =>
            a.session_id === enrollmentSessionId(selectedEnrollment) &&
            a.class_arm_id === enrollmentClassArmId(selectedEnrollment),
        )
        .map((a) => a.subject_id),
    )
    return subjects.filter((s) => allowed.has(s.id))
  }, [isTeacher, subjects, selectedEnrollment, myAssignments, activeSession])

  const loadAll = useCallback(
    async (opts = {}) => {
      if (!canLoad) return
      setIsLoading(true)
      setLoadError('')
      try {
        const [comp, scales, res, enr, subs, sess, levels, myProfile, assigns, ctas] = await Promise.all([
          fetchAssessmentComponents(),
          fetchGradingScales(),
          fetchResults(),
          fetchEnrollments(),
          fetchSubjects(),
          fetchSessions(),
          fetchClassLevels(),
          isTeacher ? fetchMyTeacherProfile().catch(() => null) : Promise.resolve(null),
          isTeacher ? fetchSubjectAssignments().catch(() => []) : Promise.resolve([]),
          isTeacher ? fetchClassTeacherAssignments().catch(() => []) : Promise.resolve([]),
        ])
        const termGroups = await Promise.all(sess.map((s) => fetchTerms(s.id).catch(() => [])))
        const allTerms = termGroups.flat().map((t) => {
          const s = sess.find((x) => x.id === t.session_id)
          return { ...t, session_name: s?.name || '' }
        })
        const armsNested = await Promise.all(levels.map((l) => fetchClassArms(l.id).catch(() => [])))
        const flatArms = armsNested.flat().map((a) => {
          const lvl = levels.find((l) => l.id === a.class_level_id)
          return { ...a, label: `${lvl?.name || 'Level'} - ${a.name}` }
        })

        let filteredEnr = enr
        let filteredSubs = subs
        let filteredResults = Array.isArray(res) ? res : []
        let mine = []
        let formAssignments = []
        const activeSessionId = sess.find((s) => s.is_active)?.id || ''
        const activeTermId = allTerms.find(
          (term) => term.session_id === activeSessionId && term.is_active,
        )?.id || ''
        if (isTeacher) {
          mine = Array.isArray(assigns) && myProfile
            ? assigns.filter((a) => a.teacher_id === myProfile.id)
            : []
          formAssignments = Array.isArray(ctas) && myProfile
            ? ctas.filter((a) => a.teacher_id === myProfile.id && a.is_active !== false)
            : []
          const allowedPairs = new Set(mine.map((a) => `${a.session_id}|${a.class_arm_id}`))
          const formPairs = new Set(formAssignments.map((a) => `${a.session_id}|${a.class_arm_id}`))
          const visiblePairs = new Set([...allowedPairs, ...formPairs])
          const allowedSubjectIds = new Set(mine.map((a) => a.subject_id))
          filteredEnr = Array.isArray(enr)
            ? enr.filter((e) =>
                e.status === 'active' &&
                enrollmentSessionId(e) === activeSessionId &&
                visiblePairs.has(enrollmentPair(e)),
              )
            : []
          filteredSubs = Array.isArray(subs)
            ? subs.filter((s) => allowedSubjectIds.has(s.id))
            : []
          filteredResults = filteredResults.filter((r) => {
            const pair = enrollmentPair(r.enrollment)
            return formPairs.has(pair) || allowedPairs.has(pair)
          })
          setCreateForm((f) => ({ ...f, term_id: activeTermId }))
        }

        const scaleList = Array.isArray(scales) ? scales : []
        setGradingScales(scaleList)
        setSelectedGradingScaleId((current) =>
          scaleList.some((s) => s.id === current)
            ? current
            : scaleList.find((s) => s.is_default)?.id || scaleList[0]?.id || '',
        )
        setComponents(Array.isArray(comp) ? comp : [])
        setResults(filteredResults)
        setEnrollments(filteredEnr)
        setSubjects(filteredSubs)
        setSessions(sess)
        setTerms(allTerms)
        setClassArms(flatArms)
        setMyAssignments(mine)
        setMyFormAssignments(formAssignments)

        const resultList = filteredResults
        const nextId =
          opts.resultId && resultList.some((r) => r.id === opts.resultId)
            ? opts.resultId
            : resultList.some((r) => r.id === selectedResultId)
              ? selectedResultId
              : resultList[0]?.id || null
        setSelectedResultId(nextId)
        const next = resultList.find((r) => r.id === nextId)
        setEditScores(next ? buildScoreMap(next.scores) : {})
      } catch (error) {
        setLoadError(getApiErrorMessage(error, 'Unable to load results data.'))
      } finally {
        setIsLoading(false)
      }
    },
    [canLoad, isTeacher, selectedResultId],
  )

  useEffect(() => {
    if (!canLoad) return undefined
    const t = setTimeout(() => {
      void loadAll()
    }, 0)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canLoad, tenantContext?.school?.id])

  function hasUnsavedScoreChanges() {
    if (!canEditSelectedResult) return false
    const baseline = buildScoreMap(selectedResult.scores || [])
    const keys = new Set([...Object.keys(baseline), ...Object.keys(editScores)])
    for (const k of keys) {
      if (String(editScores[k] ?? '') !== String(baseline[k] ?? '')) return true
    }
    return false
  }

  function confirmDiscardUnsavedScores() {
    if (!hasUnsavedScoreChanges()) return true
    return window.confirm('You have unsaved score changes. Discard them?')
  }

  function selectResult(result) {
    if (result.id === selectedResultId) return
    if (!confirmDiscardUnsavedScores()) return
    setSelectedResultId(result.id)
    setEditScores(buildScoreMap(result.scores))
  }

  function run(key, fn) {
    return async (e) => {
      e?.preventDefault?.()
      setBusy(key)
      setActionError('')
      setMessage('')
      try {
        await fn()
      } catch (error) {
        setActionError(getApiErrorMessage(error, 'Action failed.'))
      } finally {
        setBusy('')
      }
    }
  }

  const onCreateComponent = run('create-component', async () => {
    const created = await createAssessmentComponent({
      name: componentForm.name.trim(),
      code: componentForm.code.trim().toUpperCase(),
      component_type: componentForm.component_type,
      max_score: Number(componentForm.max_score),
      sort_order: Number(componentForm.sort_order),
      is_active: componentForm.is_active,
    })
    setComponentForm(defaultComponentForm)
    setMessage(`Component "${created.name}" created.`)
    await loadAll()
  })

  const onUpdateComponent = run('update-component', async () => {
    const updated = await updateAssessmentComponent(editingComponentId, {
      name: componentEdit.name.trim(),
      code: componentEdit.code.trim().toUpperCase(),
      component_type: componentEdit.component_type,
      max_score: Number(componentEdit.max_score),
      sort_order: Number(componentEdit.sort_order),
      is_active: componentEdit.is_active,
    })
    setEditingComponentId(null)
    setMessage(`Component "${updated.name}" updated.`)
    await loadAll()
  })

  const onCreateGradingScale = run('create-grading-scale', async () => {
    const created = await createGradingScale({
      name: gradingScaleForm.name.trim(),
      description: gradingScaleForm.description.trim() || null,
      is_default: gradingScaleForm.is_default,
    })
    setGradingScaleForm(defaultGradingScaleForm)
    setSelectedGradingScaleId(created.id)
    setMessage(`Grading scale "${created.name}" created.`)
    await loadAll()
  })

  const onCreateGradeBand = run('create-grade-band', async () => {
    if (!selectedGradingScaleId) throw new Error('Select a grading scale first.')
    const minScore = Number(gradeBandForm.min_score)
    const maxScore = Number(gradeBandForm.max_score)
    if (maxScore < minScore) throw new Error('Maximum score cannot be lower than minimum score.')
    const created = await createGradeBand(selectedGradingScaleId, {
      grade: gradeBandForm.grade.trim().toUpperCase(),
      min_score: minScore,
      max_score: maxScore,
      remark: gradeBandForm.remark.trim() || null,
      sort_order: Number(gradeBandForm.sort_order),
    })
    setGradeBandForm(defaultGradeBandForm)
    setMessage(`Grade band "${created.grade}" added.`)
    await loadAll()
  })

  const onCreateResult = run('create-result', async () => {
    const scores = scoresPayload(activeComponents, createScores)
    const payload = isTeacher ? { ...createForm, term_id: activeTerm?.id || '', scores } : { ...createForm, scores }
    const created = await createResult(payload)
    setCreateForm({ enrollment_id: '', term_id: '', subject_id: '' })
    setCreateScores({})
    setMessage('Result record created.')
    await loadAll({ resultId: created.id })
  })

  const onUpdateScores = run('update-scores', async () => {
    if (!selectedResult) return
    const scores = scoresPayload(components, editScores)
    const updated = await updateResult(selectedResult.id, { scores })
    setMessage('Scores updated.')
    await loadAll({ resultId: updated.id })
  })

  const onCalculate = run('calculate', async () => {
    const updated = await calculateResults(calcForm)
    setMessage(`Calculated ${updated.length} result(s).`)
    await loadAll({ resultId: updated[0]?.id || selectedResultId })
  })

  const onTransition = (action, label, fn) =>
    run(action, async () => {
      if (!selectedResult) return
      const updated = await fn(selectedResult.id)
      setMessage(`Result ${label}.`)
      await loadAll({ resultId: updated.id })
    })()

  if (isPlatformUser && !hasSchoolContext) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="School module · Phase 12"
          title="Results"
          description="Enter assessment scores, run calculations, and manage result approval."
        />
        <Card className="p-6">
          <EmptyState
            icon={Shield}
            title="Select a school context"
            description="Platform users must select a school tenant context before managing results. Use Schools to choose a tenant context."
          />
        </Card>
      </div>
    )
  }

  if (!canLoad) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="School module · Phase 12"
          title="Results"
          description="Enter assessment scores, run calculations, and manage result approval."
        />
        <Card className="p-6">
          <EmptyState
            icon={Shield}
            title="School access required"
            description="Results are available to authorized school-scoped roles."
          />
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="School module · Phase 12"
        title="Results"
        description="Manage assessment components and grading scales, enter scores, calculate totals/grades, and run the submit → verify → approve → publish workflow."
        actions={
          <Button variant="secondary" size="sm" onClick={() => loadAll()} disabled={isLoading}>
            <RefreshCw className={cn('h-3.5 w-3.5', isLoading && 'animate-spin')} aria-hidden="true" />{' '}
            Refresh
          </Button>
        }
      />

      {!canDoAnyWrite ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          Read-only view. Score entry, calculations, and workflow actions are limited by your role.
        </div>
      ) : null}
      {actionError ? <ErrorState title="Action failed" description={actionError} /> : null}
      {message ? (
        <div
          className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
          role="status"
        >
          {message}
        </div>
      ) : null}

      {isLoading ? (
        <div className="flex justify-center py-12">
          <Spinner label="Loading results" />
        </div>
      ) : loadError ? (
        <ErrorState title="Unable to load results" description={loadError} onRetry={() => loadAll()} />
      ) : (
        <div className="space-y-6">
          <Section
            icon={ClipboardCheck}
            title="Assessment components"
            description="Define score components (e.g. CA, exam) used when entering results."
          >
            <div className="grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
              {canManageComponents ? (
                <form
                  className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2"
                  onSubmit={onCreateComponent}
                >
                  <div className="sm:col-span-2 text-sm font-medium text-slate-800">Create component</div>
                  <Field label="Name" htmlFor="comp-name">
                    <Input
                      id="comp-name"
                      required
                      value={componentForm.name}
                      onChange={(e) => setComponentForm((f) => ({ ...f, name: e.target.value }))}
                    />
                  </Field>
                  <Field label="Code" htmlFor="comp-code">
                    <Input
                      id="comp-code"
                      required
                      value={componentForm.code}
                      onChange={(e) => setComponentForm((f) => ({ ...f, code: e.target.value }))}
                      placeholder="CA1"
                    />
                  </Field>
                  <Field label="Type" htmlFor="comp-type">
                    <Select
                      id="comp-type"
                      value={componentForm.component_type}
                      onChange={(e) => setComponentForm((f) => ({ ...f, component_type: e.target.value }))}
                    >
                      {componentTypes.map((t) => (
                        <option key={t.value} value={t.value}>
                          {t.label}
                        </option>
                      ))}
                    </Select>
                  </Field>
                  <Field label="Max score" htmlFor="comp-max">
                    <Input
                      id="comp-max"
                      type="number"
                      min="0.01"
                      max="100"
                      step="0.01"
                      required
                      value={componentForm.max_score}
                      onChange={(e) => setComponentForm((f) => ({ ...f, max_score: e.target.value }))}
                    />
                  </Field>
                  <Field label="Sort order" htmlFor="comp-sort">
                    <Input
                      id="comp-sort"
                      type="number"
                      min="1"
                      required
                      value={componentForm.sort_order}
                      onChange={(e) => setComponentForm((f) => ({ ...f, sort_order: e.target.value }))}
                    />
                  </Field>
                  <label className="mt-7 flex items-center gap-2 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={componentForm.is_active}
                      onChange={(e) => setComponentForm((f) => ({ ...f, is_active: e.target.checked }))}
                    />{' '}
                    Active
                  </label>
                  <div className="sm:col-span-2">
                    <Button type="submit" size="sm" disabled={busy === 'create-component'}>
                      <Plus className="h-3.5 w-3.5" />
                      Create component
                    </Button>
                  </div>
                </form>
              ) : (
                <div />
              )}
              <div className="space-y-2 max-h-[22rem] overflow-auto pr-1">
                {components.length === 0 ? (
                  <EmptyState
                    icon={ClipboardCheck}
                    title="No assessment components"
                    description="Create assessment components before entering scores."
                  />
                ) : (
                  components.map((c) => (
                    <div key={c.id} className="rounded-lg border border-slate-200 p-3">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-semibold text-slate-900">
                            {c.name} <span className="font-normal text-slate-500">({c.code})</span>
                          </p>
                          <p className="text-xs text-slate-500">
                            {c.component_type.replaceAll('_', ' ')} · Max {c.max_score} · Order {c.sort_order}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant={c.is_active ? 'success' : 'neutral'}>
                            {c.is_active ? 'Active' : 'Inactive'}
                          </Badge>
                          {canManageComponents ? (
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => {
                                setEditingComponentId(c.id)
                                setComponentEdit({
                                  name: c.name,
                                  code: c.code,
                                  component_type: c.component_type,
                                  max_score: String(c.max_score),
                                  sort_order: c.sort_order,
                                  is_active: c.is_active,
                                })
                              }}
                            >
                              Edit
                            </Button>
                          ) : null}
                        </div>
                      </div>
                      {editingComponentId === c.id ? (
                        <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={onUpdateComponent}>
                          <Input
                            aria-label="Component name"
                            required
                            value={componentEdit.name}
                            onChange={(e) => setComponentEdit((f) => ({ ...f, name: e.target.value }))}
                          />
                          <Input
                            aria-label="Component code"
                            required
                            value={componentEdit.code}
                            onChange={(e) => setComponentEdit((f) => ({ ...f, code: e.target.value }))}
                          />
                          <Select
                            aria-label="Component type"
                            value={componentEdit.component_type}
                            onChange={(e) => setComponentEdit((f) => ({ ...f, component_type: e.target.value }))}
                          >
                            {componentTypes.map((t) => (
                              <option key={t.value} value={t.value}>
                                {t.label}
                              </option>
                            ))}
                          </Select>
                          <Input
                            aria-label="Max score"
                            type="number"
                            step="0.01"
                            required
                            value={componentEdit.max_score}
                            onChange={(e) => setComponentEdit((f) => ({ ...f, max_score: e.target.value }))}
                          />
                          <Input
                            aria-label="Sort order"
                            type="number"
                            min="1"
                            required
                            value={componentEdit.sort_order}
                            onChange={(e) => setComponentEdit((f) => ({ ...f, sort_order: e.target.value }))}
                          />
                          <label className="flex items-center gap-2 text-sm text-slate-700">
                            <input
                              type="checkbox"
                              checked={componentEdit.is_active}
                              onChange={(e) => setComponentEdit((f) => ({ ...f, is_active: e.target.checked }))}
                            />{' '}
                            Active
                          </label>
                          <div className="sm:col-span-2 flex gap-2">
                            <Button type="submit" size="sm" disabled={busy === 'update-component'}>
                              Save
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="secondary"
                              onClick={() => setEditingComponentId(null)}
                            >
                              Cancel
                            </Button>
                          </div>
                        </form>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </div>
          </Section>

          {canManageComponents ? (
            <Section
              icon={GraduationCap}
              title="Grading scales"
              description="Define the default grade bands used when calculating totals and grades."
            >
              <div className="grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
                <form
                  className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2"
                  onSubmit={onCreateGradingScale}
                >
                  <div className="sm:col-span-2 text-sm font-medium text-slate-800">Create grading scale</div>
                  <Field label="Name" htmlFor="grading-name">
                    <Input
                      id="grading-name"
                      required
                      value={gradingScaleForm.name}
                      onChange={(e) => setGradingScaleForm((f) => ({ ...f, name: e.target.value }))}
                    />
                  </Field>
                  <Field label="Description" htmlFor="grading-description">
                    <Input
                      id="grading-description"
                      value={gradingScaleForm.description}
                      onChange={(e) => setGradingScaleForm((f) => ({ ...f, description: e.target.value }))}
                    />
                  </Field>
                  <label className="sm:col-span-2 flex items-center gap-2 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={gradingScaleForm.is_default}
                      onChange={(e) => setGradingScaleForm((f) => ({ ...f, is_default: e.target.checked }))}
                    />{' '}
                    Use as default for calculations
                  </label>
                  <div className="sm:col-span-2">
                    <Button type="submit" size="sm" disabled={busy === 'create-grading-scale'}>
                      <Plus className="h-3.5 w-3.5" /> Create grading scale
                    </Button>
                  </div>
                </form>

                <div className="space-y-3">
                  {gradingScales.length === 0 ? (
                    <EmptyState
                      icon={GraduationCap}
                      title="No grading scales"
                      description="Create a grading scale and add grade bands before running calculations."
                    />
                  ) : (
                    <>
                      <Field label="Grading scale" htmlFor="band-scale">
                        <Select
                          id="band-scale"
                          value={selectedGradingScaleId}
                          onChange={(e) => setSelectedGradingScaleId(e.target.value)}
                        >
                          {gradingScales.map((s) => (
                            <option key={s.id} value={s.id}>
                              {s.name}
                              {s.is_default ? ' (default)' : ''}
                            </option>
                          ))}
                        </Select>
                      </Field>
                      <form
                        className="grid gap-2 rounded-lg border border-slate-200 p-3 sm:grid-cols-2"
                        onSubmit={onCreateGradeBand}
                      >
                        <div className="sm:col-span-2 text-sm font-medium text-slate-800">Add grade band</div>
                        <Field label="Grade" htmlFor="band-grade">
                          <Input
                            id="band-grade"
                            required
                            maxLength={10}
                            value={gradeBandForm.grade}
                            onChange={(e) => setGradeBandForm((f) => ({ ...f, grade: e.target.value }))}
                          />
                        </Field>
                        <Field label="Sort order" htmlFor="band-sort">
                          <Input
                            id="band-sort"
                            type="number"
                            min="1"
                            required
                            value={gradeBandForm.sort_order}
                            onChange={(e) => setGradeBandForm((f) => ({ ...f, sort_order: e.target.value }))}
                          />
                        </Field>
                        <Field label="Min score" htmlFor="band-min">
                          <Input
                            id="band-min"
                            type="number"
                            min="0"
                            max="100"
                            step="0.01"
                            required
                            value={gradeBandForm.min_score}
                            onChange={(e) => setGradeBandForm((f) => ({ ...f, min_score: e.target.value }))}
                          />
                        </Field>
                        <Field label="Max score" htmlFor="band-max">
                          <Input
                            id="band-max"
                            type="number"
                            min="0"
                            max="100"
                            step="0.01"
                            required
                            value={gradeBandForm.max_score}
                            onChange={(e) => setGradeBandForm((f) => ({ ...f, max_score: e.target.value }))}
                          />
                        </Field>
                        <Field label="Remark" htmlFor="band-remark">
                          <Input
                            id="band-remark"
                            value={gradeBandForm.remark}
                            onChange={(e) => setGradeBandForm((f) => ({ ...f, remark: e.target.value }))}
                          />
                        </Field>
                        <div className="flex items-end">
                          <Button type="submit" size="sm" disabled={busy === 'create-grade-band'}>
                            <Plus className="h-3.5 w-3.5" /> Add band
                          </Button>
                        </div>
                      </form>
                      {gradingScales.map((s) => (
                        <div key={s.id} className="rounded-lg border border-slate-200 p-3">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="text-sm font-semibold text-slate-900">{s.name}</p>
                            {s.is_default ? <Badge variant="brand">Default</Badge> : null}
                          </div>
                          <p className="mt-1 text-xs text-slate-500">
                            {s.bands?.length
                              ? s.bands.map((b) => `${b.grade} (${b.min_score}–${b.max_score})`).join(' · ')
                              : 'No grade bands yet.'}
                          </p>
                        </div>
                      ))}
                    </>
                  )}
                </div>
              </div>
            </Section>
          ) : null}

          <Section
            icon={FileCheck2}
            title="Score entry and results"
            description="Create result records, enter component scores, and review computed outcomes."
          >
            <div className="grid gap-6 xl:grid-cols-[1fr_1.1fr]">
              <div className="space-y-4">
                {isTeacher && hasActivePeriod ? (
                  <div className="rounded-lg border border-brand-200 bg-brand-50 p-3 text-xs text-brand-800" role="status">
                    Active academic period: {activePeriodLabel}. This period is set by your school and is read-only.
                  </div>
                ) : null}
                {isTeacher && !hasActivePeriod ? (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800" role="alert">
                    No active academic session or term is configured. Score entry is disabled until your school activates one.
                  </div>
                ) : null}
                 {isFormMaster ? (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                    Form-master view: you can run class calculations for assigned classes. Score entry remains limited to your own subject assignments.
                  </div>
                 ) : null}

                {role === 'school_admin' ? (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                    Score entry is restricted to assigned subject teachers. Administrators retain verification, approval, and publication controls; class calculations are available to active Form Masters.
                  </div>
                ) : null}
                {scoreEntryEnabled ? (
                  isTeacher && myAssignments.length === 0 ? (
                    <div className="rounded-lg border border-slate-200 p-4">
                      <EmptyState
                        icon={Shield}
                        title="No assigned subjects"
                        description="You can enter results only for classes and subjects assigned to you. Contact your school administrator if you need assignments."
                      />
                    </div>
                  ) : isTeacher && enrollments.length === 0 ? (
                    <div className="rounded-lg border border-slate-200 p-4">
                      <EmptyState
                        icon={FileCheck2}
                        title="No enrolled students in your classes"
                        description="There are no enrollments in your assigned class arms yet. Result entry becomes available once students are enrolled."
                      />
                    </div>
                  ) : (
                  <form
                    className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2"
                    onSubmit={onCreateResult}
                  >
                    <div className="sm:col-span-2 text-sm font-medium text-slate-800">Create result record</div>
                    {isTeacher ? (
                      <p className="sm:col-span-2 text-xs text-slate-500">You can create and submit draft results only for your assigned class/subject combinations.</p>
                    ) : null}
                    <Field label="Enrollment (student)" htmlFor="res-enr">
                      <Select
                        id="res-enr"
                        required
                        value={createForm.enrollment_id}
                        onChange={(e) =>
                          setCreateForm((f) => ({
                            ...f,
                            enrollment_id: e.target.value,
                            term_id: isTeacher ? f.term_id : '',
                            subject_id: '',
                          }))
                        }
                      >
                        <option value="">Select enrollment</option>
                        {enrollments.map((e) => (
                          <option key={e.id} value={e.id}>
                            {e.student?.first_name} {e.student?.last_name} A� {e.session?.name} A�{' '}
                            {e.class_arm?.class_level?.name} {e.class_arm?.name}
                          </option>
                        ))}
                      </Select>
                    </Field>
                    {isTeacher ? (
                      <div>
                        <p className="text-sm font-medium text-slate-700">Academic period</p>
                        <div
                          id="res-period"
                          className="mt-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700"
                        >
                          {activePeriodLabel || 'No active academic period configured.'}
                        </div>
                      </div>
                    ) : (
                      <Field label="Term" htmlFor="res-term">
                        <Select
                          id="res-term"
                          required
                          value={createForm.term_id}
                          onChange={(e) => setCreateForm((f) => ({ ...f, term_id: e.target.value }))}
                        >
                          <option value="">Select term</option>
                          {termsForCreate.map((t) => (
                            <option key={t.id} value={t.id}>
                              {t.session_name} · {t.name}
                            </option>
                          ))}
                        </Select>
                      </Field>
                    )}
                    <Field
                      label="Subject"
                      htmlFor="res-sub"
                      hint={isTeacher && selectedEnrollment ? 'Limited to your assignments for this class and session.' : undefined}
                    >
                      <Select
                        id="res-sub"
                        required
                        value={createForm.subject_id}
                        onChange={(e) => setCreateForm((f) => ({ ...f, subject_id: e.target.value }))}
                        disabled={isTeacher && !selectedEnrollment}
                      >
                        <option value="">{isTeacher && !selectedEnrollment ? 'Select enrollment first' : 'Select subject'}</option>
                        {subjectsForCreate.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name} ({s.code})
                          </option>
                        ))}
                      </Select>
                    </Field>
                    <div className="sm:col-span-2 grid gap-2 sm:grid-cols-2">
                      {activeComponents.length === 0 ? (
                        <p className="text-xs text-slate-500 sm:col-span-2">No active assessment components are configured. Ask your school administrator to add them before entering scores.</p>
                      ) : (
                        activeComponents.map((c) => (
                          <Field key={c.id} label={`${c.name} (${c.code})`} htmlFor={`cs-${c.id}`} hint={`Max ${c.max_score}`}>
                            <Input
                              id={`cs-${c.id}`}
                              type="number"
                              min="0"
                              max={String(c.max_score)}
                              step="0.01"
                              value={createScores[c.id] ?? ''}
                              onChange={(e) =>
                                setCreateScores((m) => ({ ...m, [c.id]: e.target.value }))
                              }
                            />
                          </Field>
                        ))
                      )}
                    </div>
                    <div className="sm:col-span-2">
                      <Button type="submit" size="sm" disabled={busy === 'create-result'}>
                        <Plus className="h-3.5 w-3.5" />
                        Create result
                      </Button>
                    </div>
                  </form>
                  )
                ) : null}

                <div className="grid gap-2 rounded-lg border border-slate-200 p-3 sm:grid-cols-2">
                  <Input aria-label="Search results by student" placeholder="Search name or admission no." value={resultSearch} onChange={(e)=>{ if(!confirmDiscardUnsavedScores()) return; setResultSearch(e.target.value) }} />
                  <Select aria-label="Sort results" value={resultSort} onChange={(e)=>{ if(!confirmDiscardUnsavedScores()) return; setResultSort(e.target.value) }}>
                    <option value="name_asc">Name (A-Z)</option><option value="name_desc">Name (Z-A)</option>
                    <option value="admission_asc">Admission no. (asc)</option><option value="admission_desc">Admission no. (desc)</option>
                  </Select>
                  <Select aria-label="Filter results by term" value={resultTermFilter} onChange={(e)=>{ if(!confirmDiscardUnsavedScores()) return; setResultTermFilter(e.target.value) }}><option value="">All terms</option>{terms.map((t)=><option key={t.id} value={t.id}>{t.name}</option>)}</Select>
                  <Select aria-label="Filter results by class" value={resultClassFilter} onChange={(e)=>{ if(!confirmDiscardUnsavedScores()) return; setResultClassFilter(e.target.value) }}><option value="">All classes</option>{classArms.map((a)=><option key={a.id} value={a.id}>{armLabel(a)}</option>)}</Select>
                  <Select aria-label="Filter results by subject" value={resultSubjectFilter} onChange={(e)=>{ if(!confirmDiscardUnsavedScores()) return; setResultSubjectFilter(e.target.value) }}><option value="">All subjects</option>{subjects.map((s)=><option key={s.id} value={s.id}>{s.code}</option>)}</Select>
                  <Select aria-label="Filter results by status" value={resultStatusFilter} onChange={(e)=>{ if(!confirmDiscardUnsavedScores()) return; setResultStatusFilter(e.target.value) }}><option value="">All statuses</option><option value="DRAFT">Draft</option><option value="SUBMITTED">Submitted</option><option value="VERIFIED">Verified</option><option value="APPROVED">Approved</option><option value="PUBLISHED">Published</option></Select>
                  <div className="sm:col-span-2 flex items-center justify-between text-xs text-slate-500"><span>Showing {filteredResults.length} of {results.length} results</span>{hasResultControls ? <Button type="button" size="sm" variant="ghost" onClick={()=>{ if(!confirmDiscardUnsavedScores()) return; setResultSearch(''); setResultTermFilter(''); setResultClassFilter(''); setResultSubjectFilter(''); setResultStatusFilter(''); setResultSort('name_asc') }}>Clear all</Button> : null}</div>
                </div>
                <div className="space-y-2 max-h-[28rem] overflow-auto pr-1">
                  {filteredResults.length === 0 ? (
                    <EmptyState icon={FileCheck2} title="No matching results" description={hasResultControls ? 'Try adjusting or clearing your search and filters.' : 'Create a result record to begin.'} />
                  ) : (
                    filteredResults.map((r) => (
                      <button
                        key={r.id}
                        type="button"
                        onClick={() => selectResult(r)}
                        className={cn(
                          'w-full rounded-lg border p-3 text-left',
                          selectedResultId === r.id ? 'border-brand-300 bg-brand-50/40' : 'border-slate-200',
                        )}
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold text-slate-900">
                              {r.enrollment?.student?.first_name} {r.enrollment?.student?.last_name}
                            </p>
                            <p className="text-xs text-slate-500">
                              {r.subject?.code} · {r.term?.name} · {r.enrollment?.class_arm?.class_level?.name}{' '}
                              {r.enrollment?.class_arm?.name}
                            </p>
                          </div>
                          <Badge variant={statusVariant[r.status] || 'neutral'}>{r.status}</Badge>
                        </div>
                        <p className="mt-1 text-xs text-slate-600">
                          Total: {r.total_score ?? '—'} {r.grade ? `· ${r.grade}` : ''}{' '}
                          {r.subject_position ? `· Pos ${r.subject_position}` : ''}
                        </p>
                      </button>
                    ))
                  )}
                </div>
              </div>

              <div className="space-y-4">
                <div className="rounded-lg border border-slate-200 p-4">
                  <h3 className="text-sm font-semibold text-slate-900">Selected result</h3>
                  {!selectedResult ? (
                    <p className="mt-2 text-sm text-slate-500">Select a result to view details and take actions.</p>
                  ) : (
                    <>
                      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                        <div>
                          <dt className="text-slate-500">Student</dt>
                          <dd className="font-medium text-slate-900">
                            {selectedResult.enrollment?.student?.first_name}{' '}
                            {selectedResult.enrollment?.student?.last_name}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Status</dt>
                          <dd>
                            <Badge variant={statusVariant[selectedResult.status] || 'neutral'}>
                              {selectedResult.status}
                            </Badge>
                          </dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Subject</dt>
                          <dd className="font-medium text-slate-900">
                            {selectedResult.subject?.name} ({selectedResult.subject?.code})
                          </dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Term</dt>
                          <dd className="font-medium capitalize text-slate-900">{selectedResult.term?.name}</dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Total / Grade</dt>
                          <dd className="font-medium text-slate-900">
                            {selectedResult.total_score ?? '—'} {selectedResult.grade ? `(${selectedResult.grade})` : ''}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Position</dt>
                          <dd className="font-medium text-slate-900">
                            {selectedResult.subject_position ?? '—'}
                          </dd>
                        </div>
                      </dl>

                      {canEditSelectedResult ? (
                        <form className="mt-4 space-y-2 border-t border-slate-200 pt-4" onSubmit={onUpdateScores}>
                          <p className="text-sm font-medium text-slate-800">Edit scores (draft)</p>
                          {components.length === 0 ? (
                            <p className="text-sm text-slate-500">No active assessment components are configured. Ask your school administrator to add them before entering scores.</p>
                          ) : (
                            <div className="grid gap-2 sm:grid-cols-2">
                              {components.map((c) => (
                                <Field key={c.id} label={`${c.name} (${c.code})`} htmlFor={`es-${c.id}`}>
                                  <Input
                                    id={`es-${c.id}`}
                                    type="number"
                                    min="0"
                                    max={String(c.max_score)}
                                    step="0.01"
                                    value={editScores[c.id] ?? ''}
                                    onChange={(e) => setEditScores((m) => ({ ...m, [c.id]: e.target.value }))}
                                  />
                                </Field>
                              ))}
                            </div>
                          )}
                          <Button type="submit" size="sm" variant="secondary" disabled={busy === 'update-scores'}>
                            Save scores
                          </Button>
                        </form>
                      ) : (
                        <div className="mt-4 border-t border-slate-200 pt-4">
                          <p className="text-sm font-medium text-slate-800">Scores</p>
                          {selectedResult.scores?.length ? (
                            <ul className="mt-2 space-y-1 text-sm text-slate-700">
                              {selectedResult.scores.map((s) => (
                                <li key={s.id}>
                                  {s.component?.name || s.component_id}: <span className="font-medium">{s.score}</span>
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <p className="mt-1 text-sm text-slate-500">No scores recorded.</p>
                          )}
                        </div>
                      )}

                      <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-200 pt-4">
                        {canSubmit && canEditSelectedResult ? (
                          <Button size="sm" onClick={() => onTransition('submit', 'submitted', submitResult)} disabled={busy !== ''}>
                            <Send className="h-3.5 w-3.5" /> Submit
                          </Button>
                        ) : null}
                        {canVerify && selectedResult.status === 'submitted' ? (
                          <Button size="sm" onClick={() => onTransition('verify', 'verified', verifyResult)} disabled={busy !== ''}>
                            <CheckCircle2 className="h-3.5 w-3.5" /> Verify
                          </Button>
                        ) : null}
                        {canApprove && selectedResult.status === 'verified' ? (
                          <Button size="sm" onClick={() => onTransition('approve', 'approved', approveResult)} disabled={busy !== ''}>
                            <Stamp className="h-3.5 w-3.5" /> Approve
                          </Button>
                        ) : null}
                        {canPublish && selectedResult.status === 'approved' ? (
                          <Button size="sm" onClick={() => onTransition('publish', 'published', publishResult)} disabled={busy !== ''}>
                            <FileCheck2 className="h-3.5 w-3.5" /> Publish
                          </Button>
                        ) : null}
                      </div>
                    </>
                  )}
                </div>

                {canCalculate && !gradingReady ? (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800" role="alert">
                    No default grading scale with grade bands is configured. Add one in Grading scales before running calculations.
                  </div>
                ) : null}
                {canCalculate ? (
                  <form className="grid gap-3 rounded-lg border border-slate-200 p-4" onSubmit={onCalculate}>
                    <div className="flex items-center gap-2 text-sm font-medium text-slate-800">
                      <Calculator className="h-4 w-4 text-brand-700" /> Calculate class results
                    </div>
                    <Field label="Term" htmlFor="calc-term">
                      <Select
                        id="calc-term"
                        required
                        value={calcForm.term_id}
                        onChange={(e) => setCalcForm((f) => ({ ...f, term_id: e.target.value }))}
                      >
                        <option value="">Select term</option>
                        {terms.map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.session_name} · {t.name}
                          </option>
                        ))}
                      </Select>
                    </Field>
                    <Field label="Class arm" htmlFor="calc-arm">
                      <Select
                        id="calc-arm"
                        required
                        value={calcForm.class_arm_id}
                        onChange={(e) => setCalcForm((f) => ({ ...f, class_arm_id: e.target.value }))}
                      >
                        <option value="">Select class arm</option>
                        {calcArms.map((a) => (
                          <option key={a.id} value={a.id}>
                            {a.label}
                          </option>
                        ))}
                      </Select>
                    </Field>
                    <Field label="Subject" htmlFor="calc-sub">
                      <Select
                        id="calc-sub"
                        required
                        value={calcForm.subject_id}
                        onChange={(e) => setCalcForm((f) => ({ ...f, subject_id: e.target.value }))}
                      >
                        <option value="">Select subject</option>
                        {subjects.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name} ({s.code})
                          </option>
                        ))}
                      </Select>
                    </Field>
                    <Button type="submit" size="sm" disabled={busy === 'calculate' || !gradingReady}>
                      <Calculator className="h-3.5 w-3.5" /> Run calculation
                    </Button>
                  </form>
                ) : null}
              </div>
            </div>
          </Section>
        </div>
      )}
    </div>
  )
}
