import { useCallback, useEffect, useMemo, useState } from 'react'
import { ClipboardCheck, Eye, GraduationCap, Plus, RefreshCw, Save, Settings2, Trash2 } from 'lucide-react'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { fetchClassLevels, fetchSessions, fetchTerms } from '../services/academicService'
import {
  createAssessmentConfig,
  fetchAssessmentConfigs,
  updateAssessmentConfig,
} from '../services/resultService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const sections = [
  { value: 'nursery', label: 'Nursery', title: "Head Teacher's Remark" },
  { value: 'primary', label: 'Primary', title: "Head Teacher's Remark" },
  { value: 'junior_secondary', label: 'Junior Secondary', title: "Principal's Remark" },
  { value: 'senior_secondary', label: 'Senior Secondary', title: "Principal's Remark" },
]

const componentTypes = [
  { value: 'continuous_assessment', label: 'Continuous assessment' },
  { value: 'examination', label: 'Examination' },
  { value: 'competency', label: 'Competency' },
]

function defaultComponents() {
  return [
    {
      key: 'component-ca1',
      name: 'First Continuous Assessment',
      code: 'CA1',
      component_type: 'continuous_assessment',
      max_score: '10',
      is_active: true,
    },
    {
      key: 'component-ca2',
      name: 'Second Continuous Assessment',
      code: 'CA2',
      component_type: 'continuous_assessment',
      max_score: '10',
      is_active: true,
    },
    {
      key: 'component-ca3',
      name: 'Third Continuous Assessment',
      code: 'CA3',
      component_type: 'continuous_assessment',
      max_score: '10',
      is_active: true,
    },
    {
      key: 'component-exam',
      name: 'Examination',
      code: 'EXAM',
      component_type: 'examination',
      max_score: '70',
      is_active: true,
    },
  ]
}

function defaultGradeBands() {
  return [
    { key: 'band-1', grade: 'A', min_score: '75', max_score: '100', interpretation: 'Excellent' },
    { key: 'band-2', grade: 'B', min_score: '65', max_score: '74.99', interpretation: 'Very Good' },
    { key: 'band-3', grade: 'C', min_score: '55', max_score: '64.99', interpretation: 'Good' },
    { key: 'band-4', grade: 'D', min_score: '45', max_score: '54.99', interpretation: 'Fair' },
    { key: 'band-5', grade: 'E', min_score: '40', max_score: '44.99', interpretation: 'Pass' },
    { key: 'band-6', grade: 'F', min_score: '0', max_score: '39.99', interpretation: 'Fail' },
  ]
}

function defaultPerformanceRemarks() {
  return [
    { key: 'remark-1', min_score: '95', max_score: '100', remark: 'Outstanding performance. Keep it up!', is_active: true },
    { key: 'remark-2', min_score: '85', max_score: '94.99', remark: 'Excellent performance. Maintain the standard.', is_active: true },
    { key: 'remark-3', min_score: '75', max_score: '84.99', remark: 'Excellent result. Keep working hard.', is_active: true },
    { key: 'remark-4', min_score: '65', max_score: '74.99', remark: 'Very good performance. Aim higher.', is_active: true },
    { key: 'remark-5', min_score: '55', max_score: '64.99', remark: 'Good performance. Keep improving.', is_active: true },
    { key: 'remark-6', min_score: '45', max_score: '54.99', remark: 'Fair performance. More effort is required.', is_active: true },
    { key: 'remark-7', min_score: '40', max_score: '44.99', remark: 'Satisfactory performance. Greater effort is encouraged.', is_active: true },
    { key: 'remark-8', min_score: '0', max_score: '39.99', remark: 'Performance needs improvement. Additional academic support is recommended.', is_active: true },
  ]
}

function toForm(config, sectionValue) {
  const section = sections.find((item) => item.value === sectionValue)
  return {
    name: config?.name || `${section?.label || 'Section'} assessment settings`,
    grading_mode: config?.grading_mode || 'numerical',
    minimum_passing_score: String(config?.minimum_passing_score ?? '40'),
    show_class_position: config ? Boolean(config.show_class_position) : true,
    is_active: config ? Boolean(config.is_active) : true,
    next_resumption_date: config?.next_resumption_date || '',
    principal_remark_title: config?.principal_remark_title ?? section?.title ?? '',
    components: config?.components?.length
      ? config.components.map((item, index) => ({
          key: item.id || `component-${index}`,
          name: item.name,
          code: item.code,
          component_type: item.component_type,
          max_score: String(item.max_score),
          is_active: Boolean(item.is_active),
        }))
      : defaultComponents(),
    grade_bands: config?.grade_bands?.length
      ? config.grade_bands.map((item, index) => ({
          key: item.id || `band-${index}`,
          grade: item.grade,
          min_score: String(item.min_score),
          max_score: String(item.max_score),
          interpretation: item.remark || '',
        }))
      : defaultGradeBands(),
    performance_remarks: config?.performance_remarks?.length
      ? config.performance_remarks.map((item, index) => ({
          key: item.id || `remark-${index}`,
          min_score: String(item.min_score),
          max_score: String(item.max_score),
          remark: item.remark,
          is_active: Boolean(item.is_active),
        }))
      : defaultPerformanceRemarks(),
  }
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

function Textarea(props) {
  return (
    <textarea
      {...props}
      className={cn(
        'mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-200',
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

function isScoreValue(value) {
  return /^\d{1,3}(\.\d{1,2})?$/.test(String(value).trim())
}

function toCents(value) {
  const amount = Number(value)
  return Number.isFinite(amount) ? Math.round(amount * 100) : Number.NaN
}

function validateRange(rows, label) {
  if (!rows.length) return [`At least one ${label} is required.`]
  if (rows.some((row) => !isScoreValue(row.min_score) || !isScoreValue(row.max_score))) {
    return [`${label} scores must use up to two decimal places.`]
  }
  const parsed = rows.map((row) => ({ min: toCents(row.min_score), max: toCents(row.max_score) }))
  if (parsed.some((row) => row.min < 0 || row.max > 10000 || row.min > row.max)) {
    return [`${label} ranges must be between 0 and 100.`]
  }
  const ordered = [...parsed].sort((a, b) => a.min - b.min)
  if (ordered[0].min !== 0) return [`${label} must start at 0.`]
  if (ordered[ordered.length - 1].max !== 10000) return [`${label} must end at 100.`]
  for (let index = 0; index < ordered.length - 1; index += 1) {
    if (ordered[index + 1].min !== ordered[index].max + 1) {
      return [`${label} must cover every score from 0 to 100 without gaps or overlaps.`]
    }
  }
  return []
}

function validateForm(form, section, sessionId, termId) {
  const errors = []
  if (!sessionId || !termId) errors.push('Select an academic session and term.')
  if (!form.name.trim()) errors.push('Enter a configuration name.')
  if (!form.components.length) errors.push('Add at least one assessment component.')

  const codes = form.components.map((item) => item.code.trim().toUpperCase())
  if (codes.some((code) => !code)) errors.push('Every assessment component needs a code.')
  if (new Set(codes).size !== codes.length) errors.push('Assessment component codes must be unique.')

  for (const [index, item] of form.components.entries()) {
    if (!item.name.trim()) errors.push(`Component ${index + 1} needs a name.`)
    if (!isScoreValue(item.max_score) || toCents(item.max_score) <= 0 || toCents(item.max_score) > 10000) {
      errors.push(`Component ${index + 1} max score must be greater than 0 and at most 100.`)
    }
  }

  const activeTotal = form.components.reduce(
    (total, item) => (item.is_active ? total + toCents(item.max_score) : total),
    0,
  )
  if (activeTotal !== 10000) errors.push('Active assessment component maximum scores must add up to 100.')

  if (form.grade_bands.some((item) => !item.grade.trim() || !item.interpretation.trim())) {
    errors.push('Every grade band needs a grade label and interpretation.')
  }
  const grades = form.grade_bands.map((item) => item.grade.trim().toUpperCase())
  if (new Set(grades).size !== grades.length) errors.push('Grade labels must be unique.')
  errors.push(...validateRange(form.grade_bands, 'Grade bands'))

  const activeRemarks = form.performance_remarks.filter((item) => item.is_active)
  if (activeRemarks.some((item) => !item.remark.trim())) {
    errors.push('Every active performance remark needs text.')
  }
  errors.push(...validateRange(activeRemarks, 'Performance remarks'))

  if (
    !isScoreValue(form.minimum_passing_score) ||
    toCents(form.minimum_passing_score) < 0 ||
    toCents(form.minimum_passing_score) > 10000
  ) {
    errors.push('Minimum passing score must be between 0 and 100.')
  }
  if (form.grading_mode === 'competency' && section !== 'nursery') {
    errors.push('Competency mode is only available for Nursery.')
  }
  return errors
}

function buildPayload(form, { section, sessionId, termId, classLevelId, gradingScaleId }) {
  const payload = {
    name: form.name.trim(),
    class_section: section,
    session_id: sessionId || null,
    term_id: termId || null,
    class_level_id: classLevelId || null,
    grading_mode: form.grading_mode,
    minimum_passing_score: Number(form.minimum_passing_score),
    show_class_position: form.show_class_position,
    is_active: form.is_active,
    next_resumption_date: form.next_resumption_date || null,
    principal_remark_title: form.principal_remark_title.trim() || null,
    components: form.components.map((item, index) => ({
      name: item.name.trim(),
      code: item.code.trim().toUpperCase(),
      component_type: item.component_type,
      max_score: Number(item.max_score),
      sort_order: index + 1,
      is_active: item.is_active,
    })),
    grade_bands: form.grade_bands.map((item, index) => ({
      grade: item.grade.trim().toUpperCase(),
      min_score: Number(item.min_score),
      max_score: Number(item.max_score),
      interpretation: item.interpretation.trim(),
      sort_order: index + 1,
    })),
    performance_remarks: form.performance_remarks.map((item, index) => ({
      min_score: Number(item.min_score),
      max_score: Number(item.max_score),
      remark: item.remark.trim(),
      sort_order: index + 1,
      is_active: item.is_active,
    })),
  }
  if (gradingScaleId) payload.grading_scale_id = gradingScaleId
  return payload
}

export function GradingSettingsPage() {
  const { user, tenantContext } = useAuth()
  const role = user?.role?.code
  const isPlatformUser = user?.role?.scope === 'platform'
  const hasSchoolContext = Boolean(tenantContext?.school?.id || user?.school?.id)
  const canManage = role === 'school_admin'

  const [configs, setConfigs] = useState([])
  const [sessions, setSessions] = useState([])
  const [terms, setTerms] = useState([])
  const [levels, setLevels] = useState([])
  const [section, setSection] = useState(sections[0].value)
  const [sessionId, setSessionId] = useState('')
  const [termId, setTermId] = useState('')
  const [classLevelId, setClassLevelId] = useState('')
  const [form, setForm] = useState(() => toForm(null, sections[0].value))
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const load = useCallback(async () => {
    if (!canManage || (isPlatformUser && !hasSchoolContext)) {
      setLoading(false)
      return
    }
    setLoading(true)
    setError('')
    try {
      const [configList, sessionList, levelList] = await Promise.all([
        fetchAssessmentConfigs(),
        fetchSessions(),
        fetchClassLevels(),
      ])
      const safeConfigs = Array.isArray(configList) ? configList : []
      const safeSessions = Array.isArray(sessionList) ? sessionList : []
      setConfigs(safeConfigs)
      setSessions(safeSessions)
      setLevels(Array.isArray(levelList) ? levelList : [])
      setSessionId((current) => {
        if (safeSessions.some((item) => item.id === current)) return current
        return safeSessions.find((item) => item.is_active)?.id || safeSessions[0]?.id || ''
      })
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load grading settings.'))
    } finally {
      setLoading(false)
    }
  }, [canManage, hasSchoolContext, isPlatformUser])

  useEffect(() => {
    queueMicrotask(() => {
      void load()
    })
  }, [load])

  useEffect(() => {
    let active = true
    queueMicrotask(() => {
      if (!active) return
      if (!sessionId) {
        setTerms([])
        setTermId('')
        return
      }
      fetchTerms(sessionId)
        .then((list) => {
          if (!active) return
          const safeTerms = Array.isArray(list) ? list : []
          setTerms(safeTerms)
          setTermId((current) => {
            if (safeTerms.some((item) => item.id === current)) return current
            return safeTerms.find((item) => item.is_active)?.id || safeTerms[0]?.id || ''
          })
        })
        .catch(() => {
          if (active) {
            setTerms([])
            setTermId('')
          }
        })
    })
    return () => {
      active = false
    }
  }, [sessionId])

  const activeConfig = useMemo(
    () =>
      configs.find(
        (item) =>
          item.class_section === section &&
          (item.session_id || null) === (sessionId || null) &&
          (item.term_id || null) === (termId || null) &&
          (item.class_level_id || null) === (classLevelId || null),
      ) || null,
    [classLevelId, configs, section, sessionId, termId],
  )

  useEffect(() => {
    queueMicrotask(() => {
      setForm(toForm(activeConfig, section))
    })
  }, [activeConfig, section])

  const levelsForSection = useMemo(
    () => levels.filter((item) => !item.section || item.section === section),
    [levels, section],
  )

  const activeTotal = useMemo(
    () =>
      form.components.reduce(
        (total, item) => (item.is_active ? total + toCents(item.max_score) : total),
        0,
      ),
    [form.components],
  )

  const validationErrors = useMemo(
    () => validateForm(form, section, sessionId, termId),
    [form, section, sessionId, termId],
  )

  function updateForm(patch) {
    setForm((current) => ({ ...current, ...patch }))
  }

  function updateRow(key, index, patch) {
    setForm((current) => ({
      ...current,
      [key]: current[key].map((row, rowIndex) => (rowIndex === index ? { ...row, ...patch } : row)),
    }))
  }

  function removeRow(key, index) {
    setForm((current) => ({ ...current, [key]: current[key].filter((_, rowIndex) => rowIndex !== index) }))
  }

  function addComponent() {
    setForm((current) => ({
      ...current,
      components: [
        ...current.components,
        {
          key: `component-${current.components.length}-${Date.now()}`,
          name: 'New component',
          code: `COMP${current.components.length + 1}`,
          component_type: 'continuous_assessment',
          max_score: '0',
          is_active: true,
        },
      ],
    }))
  }

  function addGradeBand() {
    setForm((current) => ({
      ...current,
      grade_bands: [
        ...current.grade_bands,
        {
          key: `band-${current.grade_bands.length}-${Date.now()}`,
          grade: '',
          min_score: '',
          max_score: '',
          interpretation: '',
        },
      ],
    }))
  }

  function addPerformanceRemark() {
    setForm((current) => ({
      ...current,
      performance_remarks: [
        ...current.performance_remarks,
        {
          key: `remark-${current.performance_remarks.length}-${Date.now()}`,
          min_score: '',
          max_score: '',
          remark: '',
          is_active: true,
        },
      ],
    }))
  }

  async function onSubmit(event) {
    event.preventDefault()
    if (validationErrors.length) {
      setError(validationErrors.join(' '))
      return
    }
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const payload = buildPayload(form, {
        section,
        sessionId,
        termId,
        classLevelId,
        gradingScaleId: activeConfig?.grading_scale_id,
      })
      const saved = activeConfig
        ? await updateAssessmentConfig(activeConfig.id, payload)
        : await createAssessmentConfig(payload)
      setMessage(`${activeConfig ? 'Updated' : 'Created'} ${saved.name || form.name}.`)
      await load()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to save grading settings.'))
    } finally {
      setBusy(false)
    }
  }

  if (isPlatformUser && !hasSchoolContext) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="School settings"
          title="Grading & assessment settings"
          description="Configure assessment components, grade bands, and remark templates for each school section."
        />
        <Card className="p-6">
          <p className="text-sm text-slate-700">Select a school context from the top bar to manage grading settings.</p>
        </Card>
      </div>
    )
  }

  if (!canManage) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="School settings"
          title="Grading & assessment settings"
          description="Configure assessment components, grade bands, and remark templates for each school section."
        />
        <Card className="p-6">
          <p className="text-sm text-slate-700">Only school administrators can view or update grading settings.</p>
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="School settings"
        title="Grading & assessment settings"
        description="Configure assessment components, grade bands, passing score, and remark templates for each section and academic period."
        actions={
          <Button variant="secondary" onClick={() => load()} disabled={loading || busy}>
            <RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} aria-hidden="true" />
            Refresh
          </Button>
        }
      />

      {message ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">
          {message}
        </div>
      ) : null}
      {error ? <ErrorState title="Grading settings error" description={error} /> : null}

      {loading ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600">
          <Spinner /> Loading grading settings…
        </Card>
      ) : (
        <form className="space-y-6" onSubmit={onSubmit}>
          <Section
            icon={Settings2}
            title="Configuration scope"
            description="Choose the section and academic period to create a new configuration or edit the matching one."
          >
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <Field label="Section" htmlFor="grading-section">
                <Select
                  id="grading-section"
                  value={section}
                  onChange={(event) => setSection(event.target.value)}
                >
                  {sections.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Academic session" htmlFor="grading-session">
                <Select
                  id="grading-session"
                  value={sessionId}
                  onChange={(event) => setSessionId(event.target.value)}
                  required
                >
                  <option value="">Select session</option>
                  {sessions.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Term" htmlFor="grading-term">
                <Select id="grading-term" value={termId} onChange={(event) => setTermId(event.target.value)} required>
                  <option value="">Select term</option>
                  {terms.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Class level (optional)" htmlFor="grading-level">
                <Select
                  id="grading-level"
                  value={classLevelId}
                  onChange={(event) => setClassLevelId(event.target.value)}
                >
                  <option value="">All levels in section</option>
                  {levelsForSection.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <Field label="Configuration name" htmlFor="grading-name">
                <Input
                  id="grading-name"
                  required
                  value={form.name}
                  onChange={(event) => updateForm({ name: event.target.value })}
                />
              </Field>
              <div className="flex items-end">
                <p className="text-xs text-slate-600">
                  {activeConfig ? 'Editing the configuration matching this section and period.' : 'No configuration matches this section and period; saving creates a new one.'}
                </p>
              </div>
            </div>
          </Section>

          <Section
            icon={ClipboardCheck}
            title="Assessment components"
            description="Component maximum scores must add up to exactly 100 for active components."
          >
            <div className="space-y-3">
              {form.components.map((item, index) => (
                <div key={item.key} className="grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-5">
                  <Input
                    aria-label={`Component ${index + 1} name`}
                    required
                    value={item.name}
                    onChange={(event) => updateRow('components', index, { name: event.target.value })}
                  />
                  <Input
                    aria-label={`Component ${index + 1} code`}
                    required
                    value={item.code}
                    onChange={(event) => updateRow('components', index, { code: event.target.value.toUpperCase() })}
                  />
                  <Select
                    aria-label={`Component ${index + 1} type`}
                    value={item.component_type}
                    onChange={(event) => updateRow('components', index, { component_type: event.target.value })}
                  >
                    {componentTypes.map((type) => (
                      <option key={type.value} value={type.value}>
                        {type.label}
                      </option>
                    ))}
                  </Select>
                  <Input
                    aria-label={`Component ${index + 1} max score`}
                    type="number"
                    min="0.01"
                    max="100"
                    step="0.01"
                    required
                    value={item.max_score}
                    onChange={(event) => updateRow('components', index, { max_score: event.target.value })}
                  />
                  <div className="flex items-center gap-2">
                    <label className="flex items-center gap-1 text-xs text-slate-600">
                      <input
                        type="checkbox"
                        aria-label={`Component ${index + 1} active`}
                        checked={item.is_active}
                        onChange={(event) => updateRow('components', index, { is_active: event.target.checked })}
                      />
                      Active
                    </label>
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Remove component ${index + 1}`}
                      onClick={() => removeRow('components', index)}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <Button type="button" size="sm" variant="secondary" onClick={addComponent}>
                <Plus className="h-4 w-4" aria-hidden="true" /> Add component
              </Button>
              <span
                className={cn(
                  'text-sm font-medium',
                  activeTotal === 10000 ? 'text-emerald-700' : 'text-rose-700',
                )}
                role="status"
              >
                Active total: {(activeTotal / 100).toFixed(2)} / 100.00
              </span>
            </div>
            {activeTotal !== 10000 ? (
              <p className="mt-2 text-xs text-rose-700" role="alert">
                Active component maximum scores must add up to 100 before you can save.
              </p>
            ) : null}
          </Section>

          <Section
            icon={GraduationCap}
            title="Grade bands"
            description="Grade labels and interpretations for the report card. Ranges must cover 0–100 in 0.01 steps without gaps or overlaps."
          >
            <div className="space-y-3">
              {form.grade_bands.map((item, index) => (
                <div key={item.key} className="grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-5">
                  <Input
                    aria-label={`Grade label ${index + 1}`}
                    required
                    maxLength={10}
                    value={item.grade}
                    onChange={(event) => updateRow('grade_bands', index, { grade: event.target.value.toUpperCase() })}
                  />
                  <Input
                    aria-label={`Grade ${index + 1} minimum score`}
                    type="number"
                    min="0"
                    max="100"
                    step="0.01"
                    required
                    value={item.min_score}
                    onChange={(event) => updateRow('grade_bands', index, { min_score: event.target.value })}
                  />
                  <Input
                    aria-label={`Grade ${index + 1} maximum score`}
                    type="number"
                    min="0"
                    max="100"
                    step="0.01"
                    required
                    value={item.max_score}
                    onChange={(event) => updateRow('grade_bands', index, { max_score: event.target.value })}
                  />
                  <Textarea
                    aria-label={`Grade interpretation ${index + 1}`}
                    rows={1}
                    required
                    value={item.interpretation}
                    onChange={(event) => updateRow('grade_bands', index, { interpretation: event.target.value })}
                  />
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Remove grade band ${index + 1}`}
                    onClick={() => removeRow('grade_bands', index)}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                  </Button>
                </div>
              ))}
            </div>
            <Button type="button" size="sm" variant="secondary" className="mt-4" onClick={addGradeBand}>
              <Plus className="h-4 w-4" aria-hidden="true" /> Add grade band
            </Button>
          </Section>

          <Section
            icon={Settings2}
            title="Report preferences"
            description="Pass mark, class position display, promotion title, and next resumption date."
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Minimum passing score" htmlFor="passing-score">
                <Input
                  id="passing-score"
                  type="number"
                  min="0"
                  max="100"
                  step="0.01"
                  required
                  value={form.minimum_passing_score}
                  onChange={(event) => updateForm({ minimum_passing_score: event.target.value })}
                />
              </Field>
              <Field label="Next resumption date" htmlFor="resumption-date">
                <Input
                  id="resumption-date"
                  type="date"
                  value={form.next_resumption_date}
                  onChange={(event) => updateForm({ next_resumption_date: event.target.value })}
                />
              </Field>
              <Field label="Principal / head teacher remark title" htmlFor="remark-title">
                <Input
                  id="remark-title"
                  value={form.principal_remark_title}
                  onChange={(event) => updateForm({ principal_remark_title: event.target.value })}
                />
              </Field>
              <div className="space-y-3 self-end">
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={form.show_class_position}
                    onChange={(event) => updateForm({ show_class_position: event.target.checked })}
                  />
                  Show class position
                </label>
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={form.is_active}
                    onChange={(event) => updateForm({ is_active: event.target.checked })}
                  />
                  Active configuration
                </label>
                {section === 'nursery' ? (
                  <label className="flex items-center gap-2 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={form.grading_mode === 'competency'}
                      onChange={(event) => updateForm({ grading_mode: event.target.checked ? 'competency' : 'numerical' })}
                    />
                    Use competency grading mode
                  </label>
                ) : null}
              </div>
            </div>
          </Section>

          <Section
            icon={ClipboardCheck}
            title="Performance remark templates"
            description="Automatic remarks selected by final score. Active templates must cover 0–100 without gaps or overlaps."
          >
            <div className="space-y-3">
              {form.performance_remarks.map((item, index) => (
                <div key={item.key} className="grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-5">
                  <Input
                    aria-label={`Remark ${index + 1} minimum score`}
                    type="number"
                    min="0"
                    max="100"
                    step="0.01"
                    required
                    value={item.min_score}
                    onChange={(event) => updateRow('performance_remarks', index, { min_score: event.target.value })}
                  />
                  <Input
                    aria-label={`Remark ${index + 1} maximum score`}
                    type="number"
                    min="0"
                    max="100"
                    step="0.01"
                    required
                    value={item.max_score}
                    onChange={(event) => updateRow('performance_remarks', index, { max_score: event.target.value })}
                  />
                  <Textarea
                    aria-label={`Performance remark ${index + 1}`}
                    rows={1}
                    required
                    className="sm:col-span-2"
                    value={item.remark}
                    onChange={(event) => updateRow('performance_remarks', index, { remark: event.target.value })}
                  />
                  <div className="flex items-center gap-2">
                    <label className="flex items-center gap-1 text-xs text-slate-600">
                      <input
                        type="checkbox"
                        aria-label={`Performance remark ${index + 1} active`}
                        checked={item.is_active}
                        onChange={(event) => updateRow('performance_remarks', index, { is_active: event.target.checked })}
                      />
                      Active
                    </label>
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Remove performance remark ${index + 1}`}
                      onClick={() => removeRow('performance_remarks', index)}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
            <Button type="button" size="sm" variant="secondary" className="mt-4" onClick={addPerformanceRemark}>
              <Plus className="h-4 w-4" aria-hidden="true" /> Add remark template
            </Button>
          </Section>

          <Section
            icon={Eye}
            title="Preview"
            description="Review the configuration that will be sent to the API before saving."
          >
            <div className="space-y-5 overflow-x-auto">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Assessment components</h3>
                <table className="mt-2 min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Name</th>
                      <th className="px-3 py-2">Code</th>
                      <th className="px-3 py-2">Type</th>
                      <th className="px-3 py-2">Max score</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {form.components.map((item) => (
                      <tr key={item.key}>
                        <td className="px-3 py-2 text-slate-900">{item.name || '—'}</td>
                        <td className="px-3 py-2 text-slate-700">{item.code || '—'}</td>
                        <td className="px-3 py-2 text-slate-700">{item.component_type.replaceAll('_', ' ')}</td>
                        <td className="px-3 py-2 text-slate-700">{item.max_score || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr className="text-sm font-medium text-slate-900">
                      <td className="px-3 py-2" colSpan={3}>
                        Active total
                      </td>
                      <td className="px-3 py-2">{(activeTotal / 100).toFixed(2)}</td>
                    </tr>
                  </tfoot>
                </table>
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Grade bands</h3>
                <table className="mt-2 min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Grade</th>
                      <th className="px-3 py-2">Range</th>
                      <th className="px-3 py-2">Interpretation</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {form.grade_bands.map((item) => (
                      <tr key={item.key}>
                        <td className="px-3 py-2 font-medium text-slate-900">{item.grade || '—'}</td>
                        <td className="px-3 py-2 text-slate-700">{item.min_score}–{item.max_score}</td>
                        <td className="px-3 py-2 text-slate-700">{item.interpretation || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Performance remarks</h3>
                <table className="mt-2 min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Range</th>
                      <th className="px-3 py-2">Remark</th>
                      <th className="px-3 py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {form.performance_remarks.map((item) => (
                      <tr key={item.key}>
                        <td className="px-3 py-2 text-slate-700">{item.min_score}–{item.max_score}</td>
                        <td className="px-3 py-2 text-slate-700">{item.remark || '—'}</td>
                        <td className="px-3 py-2 text-slate-700">{item.is_active ? 'Active' : 'Inactive'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </Section>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-xs text-slate-600">
              {validationErrors.length
                ? validationErrors[0]
                : activeConfig
                  ? 'This will update the matching assessment configuration.'
                  : 'This will create a new assessment configuration.'}
            </p>
            <Button type="submit" disabled={busy || validationErrors.length > 0}>
              <Save className="h-4 w-4" aria-hidden="true" />
              {busy ? 'Saving…' : 'Save assessment configuration'}
            </Button>
          </div>
        </form>
      )}
    </div>
  )
}
