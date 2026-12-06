import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  BookOpen,
  CalendarDays,
  GraduationCap,
  Layers,
  Plus,
  RefreshCw,
  Shield,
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
  activateSession,
  activateTerm,
  createClassArm,
  createClassLevel,
  createSession,
  createSubject,
  createTerm,
  fetchClassArms,
  fetchClassLevels,
  fetchSessions,
  fetchSubjects,
  fetchTerms,
  updateClassArm,
  updateClassLevel,
  updateSession,
  updateSubject,
  updateTerm,
} from '../services/academicService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const classSections = [
  { value: 'nursery', label: 'Nursery' },
  { value: 'primary', label: 'Primary' },
  { value: 'junior_secondary', label: 'Junior secondary' },
  { value: 'senior_secondary', label: 'Senior secondary' },
]
const termNames = [
  { value: 'first', label: 'First' },
  { value: 'second', label: 'Second' },
  { value: 'third', label: 'Third' },
]

const defaultSessionForm = { name: '', start_date: '', end_date: '' }
const defaultTermForm = { name: 'first', start_date: '', end_date: '' }
const defaultLevelForm = {
  name: '',
  code: '',
  section: 'junior_secondary',
  level_order: 1,
  is_active: true,
}
const defaultArmForm = { name: '', capacity: '', is_active: true }
const defaultSubjectForm = { name: '', code: '', description: '', is_active: true }

function toOptional(value) {
  const trimmed = typeof value === 'string' ? value.trim() : value
  return trimmed ? trimmed : null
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

function SectionCard({ icon: Icon, title, description, children, action }) {
  return (
    <Card className="p-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100">
            <Icon className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
            {description ? <p className="mt-0.5 text-sm text-slate-600">{description}</p> : null}
          </div>
        </div>
        {action}
      </div>
      <div className="mt-5">{children}</div>
    </Card>
  )
}

export function AcademicsPage() {
  const { user, tenantContext } = useAuth()
  const isPlatformUser = user?.role?.scope === 'platform'
  const isSchoolAdmin = user?.role?.code === 'school_admin'
  const canWrite = isSchoolAdmin
  const hasSchoolContext = Boolean(tenantContext?.school || user?.school)
  const canLoad = hasSchoolContext && (isPlatformUser || user?.role?.scope === 'school')

  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')

  const [sessions, setSessions] = useState([])
  const [selectedSessionId, setSelectedSessionId] = useState(null)
  const [terms, setTerms] = useState([])
  const [sessionForm, setSessionForm] = useState(defaultSessionForm)
  const [termForm, setTermForm] = useState(defaultTermForm)
  const [editingSessionId, setEditingSessionId] = useState(null)
  const [sessionEditForm, setSessionEditForm] = useState(defaultSessionForm)
  const [editingTermId, setEditingTermId] = useState(null)
  const [termEditForm, setTermEditForm] = useState(defaultTermForm)

  const [classLevels, setClassLevels] = useState([])
  const [selectedLevelId, setSelectedLevelId] = useState(null)
  const [arms, setArms] = useState([])
  const [levelForm, setLevelForm] = useState(defaultLevelForm)
  const [armForm, setArmForm] = useState(defaultArmForm)
  const [editingLevelId, setEditingLevelId] = useState(null)
  const [levelEditForm, setLevelEditForm] = useState(defaultLevelForm)
  const [editingArmId, setEditingArmId] = useState(null)
  const [armEditForm, setArmEditForm] = useState(defaultArmForm)

  const [subjects, setSubjects] = useState([])
  const [subjectForm, setSubjectForm] = useState(defaultSubjectForm)
  const [editingSubjectId, setEditingSubjectId] = useState(null)
  const [subjectEditForm, setSubjectEditForm] = useState(defaultSubjectForm)
  const [classSearch, setClassSearch] = useState('')
  const [classSectionFilter, setClassSectionFilter] = useState('')
  const [classSort, setClassSort] = useState('name_asc')
  const [subjectSearch, setSubjectSearch] = useState('')
  const [subjectStatusFilter, setSubjectStatusFilter] = useState('')
  const [subjectSort, setSubjectSort] = useState('name_asc')

  const selectedSession = useMemo(
    () => sessions.find((s) => s.id === selectedSessionId) || null,
    [sessions, selectedSessionId],
  )
  const selectedLevel = useMemo(
    () => classLevels.find((l) => l.id === selectedLevelId) || null,
    [classLevels, selectedLevelId],
  )
  const filteredClassLevels = useMemo(() => {
    const q = classSearch.trim().toLowerCase()
    const filtered = classLevels.filter((l) => {
      const matchesSearch = !q || String(l.name || '').toLowerCase().includes(q)
      const matchesSection = !classSectionFilter || l.section === classSectionFilter
      return matchesSearch && matchesSection
    })
    return [...filtered].sort((a, b) => {
      if (classSort === 'name_desc') return String(b.name || '').localeCompare(String(a.name || ''))
      if (classSort === 'created_desc') return String(b.created_at || '').localeCompare(String(a.created_at || ''))
      if (classSort === 'created_asc') return String(a.created_at || '').localeCompare(String(b.created_at || ''))
      return String(a.name || '').localeCompare(String(b.name || ''))
    })
  }, [classLevels, classSearch, classSectionFilter, classSort])
  const filteredSubjects = useMemo(() => {
    const q = subjectSearch.trim().toLowerCase()
    const filtered = subjects.filter((s) => {
      const matchesSearch = !q || String(s.name || '').toLowerCase().includes(q) || String(s.code || '').toLowerCase().includes(q)
      const matchesStatus = !subjectStatusFilter || (subjectStatusFilter === 'active' ? s.is_active : !s.is_active)
      return matchesSearch && matchesStatus
    })
    return [...filtered].sort((a, b) => {
      if (subjectSort === 'name_desc') return String(b.name || '').localeCompare(String(a.name || ''))
      if (subjectSort === 'code_asc') return String(a.code || '').localeCompare(String(b.code || ''))
      if (subjectSort === 'code_desc') return String(b.code || '').localeCompare(String(a.code || ''))
      return String(a.name || '').localeCompare(String(b.name || ''))
    })
  }, [subjects, subjectSearch, subjectStatusFilter, subjectSort])
  const hasClassControls = Boolean(classSearch.trim() || classSectionFilter || classSort !== 'name_asc')
  const hasSubjectControls = Boolean(subjectSearch.trim() || subjectStatusFilter || subjectSort !== 'name_asc')

  const loadArms = useCallback(async (levelId) => {
    if (!levelId) {
      setArms([])
      return []
    }
    const data = await fetchClassArms(levelId)
    setArms(data)
    return data
  }, [])

  const loadTerms = useCallback(async (sessionId) => {
    if (!sessionId) {
      setTerms([])
      return []
    }
    const data = await fetchTerms(sessionId)
    setTerms(data)
    return data
  }, [])

  const loadAll = useCallback(async (opts = {}) => {
    if (!canLoad) return
    setIsLoading(true)
    setLoadError('')
    try {
      const [sessionData, levelData, subjectData] = await Promise.all([
        fetchSessions(),
        fetchClassLevels(),
        fetchSubjects(),
      ])
      setSessions(sessionData)
      setClassLevels(levelData)
      setSubjects(subjectData)

      const nextSessionId =
        opts.sessionId && sessionData.some((s) => s.id === opts.sessionId)
          ? opts.sessionId
          : sessionData.some((s) => s.id === selectedSessionId)
            ? selectedSessionId
            : sessionData.find((s) => s.is_active)?.id || sessionData[0]?.id || null
      setSelectedSessionId(nextSessionId)
      if (nextSessionId) {
        await loadTerms(nextSessionId)
      } else {
        setTerms([])
      }

      const nextLevelId =
        opts.levelId && levelData.some((l) => l.id === opts.levelId)
          ? opts.levelId
          : levelData.some((l) => l.id === selectedLevelId)
            ? selectedLevelId
            : levelData[0]?.id || null
      setSelectedLevelId(nextLevelId)
      if (nextLevelId) {
        await loadArms(nextLevelId)
      } else {
        setArms([])
      }
    } catch (error) {
      setLoadError(getApiErrorMessage(error, 'Unable to load academic setup.'))
    } finally {
      setIsLoading(false)
    }
  }, [canLoad, loadArms, loadTerms, selectedLevelId, selectedSessionId])

  useEffect(() => {
    if (!canLoad) return undefined
    const t = setTimeout(() => {
      void loadAll()
    }, 0)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canLoad, tenantContext?.school?.id])

  async function handleSelectSession(sessionId) {
    setSelectedSessionId(sessionId)
    setEditingTermId(null)
    setActionError('')
    try {
      await loadTerms(sessionId)
    } catch (error) {
      setActionError(getApiErrorMessage(error, 'Unable to load terms.'))
    }
  }

  async function handleSelectLevel(levelId) {
    setSelectedLevelId(levelId)
    setEditingArmId(null)
    setActionError('')
    try {
      await loadArms(levelId)
    } catch (error) {
      setActionError(getApiErrorMessage(error, 'Unable to load class arms.'))
    }
  }

  function runAction(key, fn) {
    return async (event) => {
      event?.preventDefault?.()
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

  const onCreateSession = runAction('create-session', async () => {
    const created = await createSession({
      name: sessionForm.name.trim(),
      start_date: sessionForm.start_date,
      end_date: sessionForm.end_date,
    })
    setSessionForm(defaultSessionForm)
    setMessage(`Session "${created.name}" created.`)
    await loadAll({ sessionId: created.id })
  })

  const onUpdateSession = runAction('update-session', async () => {
    const updated = await updateSession(editingSessionId, {
      name: sessionEditForm.name.trim(),
      start_date: sessionEditForm.start_date,
      end_date: sessionEditForm.end_date,
    })
    setEditingSessionId(null)
    setMessage(`Session "${updated.name}" updated.`)
    await loadAll({ sessionId: updated.id })
  })

  const onActivateSession = (session) =>
    runAction(`activate-session-${session.id}`, async () => {
      const updated = await activateSession(session.id)
      setMessage(`Session "${updated.name}" activated.`)
      await loadAll({ sessionId: updated.id })
    })()

  const onCreateTerm = runAction('create-term', async () => {
    if (!selectedSessionId) return
    const created = await createTerm(selectedSessionId, termForm)
    setTermForm(defaultTermForm)
    setMessage(`Term "${created.name}" created.`)
    await loadAll({ sessionId: selectedSessionId })
  })

  const onUpdateTerm = runAction('update-term', async () => {
    const updated = await updateTerm(selectedSessionId, editingTermId, termEditForm)
    setEditingTermId(null)
    setMessage(`Term "${updated.name}" updated.`)
    await loadTerms(selectedSessionId)
  })

  const onActivateTerm = (term) =>
    runAction(`activate-term-${term.id}`, async () => {
      const updated = await activateTerm(selectedSessionId, term.id)
      setMessage(`Term "${updated.name}" activated.`)
      await loadTerms(selectedSessionId)
    })()

  const onCreateLevel = runAction('create-level', async () => {
    const created = await createClassLevel({
      name: levelForm.name.trim(),
      code: toOptional(levelForm.code),
      section: levelForm.section,
      level_order: Number(levelForm.level_order),
      is_active: Boolean(levelForm.is_active),
    })
    setLevelForm(defaultLevelForm)
    setMessage(`Class level "${created.name}" created.`)
    await loadAll({ levelId: created.id })
  })

  const onUpdateLevel = runAction('update-level', async () => {
    const updated = await updateClassLevel(editingLevelId, {
      name: levelEditForm.name.trim(),
      code: toOptional(levelEditForm.code),
      section: levelEditForm.section,
      level_order: Number(levelEditForm.level_order),
      is_active: Boolean(levelEditForm.is_active),
    })
    setEditingLevelId(null)
    setMessage(`Class level "${updated.name}" updated.`)
    await loadAll({ levelId: updated.id })
  })

  const onCreateArm = runAction('create-arm', async () => {
    if (!selectedLevelId) return
    const payload = {
      name: armForm.name.trim(),
      is_active: Boolean(armForm.is_active),
    }
    if (armForm.capacity) payload.capacity = Number(armForm.capacity)
    const created = await createClassArm(selectedLevelId, payload)
    setArmForm(defaultArmForm)
    setMessage(`Class arm "${created.name}" created.`)
    await loadArms(selectedLevelId)
  })

  const onUpdateArm = runAction('update-arm', async () => {
    const payload = {
      name: armEditForm.name.trim(),
      is_active: Boolean(armEditForm.is_active),
      capacity: armEditForm.capacity ? Number(armEditForm.capacity) : null,
    }
    const updated = await updateClassArm(selectedLevelId, editingArmId, payload)
    setEditingArmId(null)
    setMessage(`Class arm "${updated.name}" updated.`)
    await loadArms(selectedLevelId)
  })

  const onCreateSubject = runAction('create-subject', async () => {
    const created = await createSubject({
      name: subjectForm.name.trim(),
      code: subjectForm.code.trim().toUpperCase(),
      description: toOptional(subjectForm.description),
      is_active: Boolean(subjectForm.is_active),
    })
    setSubjectForm(defaultSubjectForm)
    setMessage(`Subject "${created.name}" created.`)
    await loadAll()
  })

  const onUpdateSubject = runAction('update-subject', async () => {
    const updated = await updateSubject(editingSubjectId, {
      name: subjectEditForm.name.trim(),
      code: subjectEditForm.code.trim().toUpperCase(),
      description: toOptional(subjectEditForm.description),
      is_active: Boolean(subjectEditForm.is_active),
    })
    setEditingSubjectId(null)
    setMessage(`Subject "${updated.name}" updated.`)
    await loadAll()
  })

  if (isPlatformUser && !hasSchoolContext) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="School module · Phase 7"
          title="Academic setup"
          description="Configure sessions, terms, class levels, arms, and subjects for a school."
        />
        <Card className="p-6">
          <EmptyState
            icon={Shield}
            title="Select a school context"
            description="Platform users must select a school tenant context before managing school-scoped academic setup. Use Schools to choose a tenant context."
          />
        </Card>
      </div>
    )
  }

  if (!canLoad) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="School module · Phase 7"
          title="Academic setup"
          description="Configure sessions, terms, class levels, arms, and subjects for a school."
        />
        <Card className="p-6">
          <EmptyState
            icon={Shield}
            title="School access required"
            description="Academic setup is available within a school context for authorized school users."
          />
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="School module · Phase 7"
        title="Academic setup"
        description="Manage academic sessions and terms, class levels and arms, and subjects for the selected school."
        actions={
          <Button variant="secondary" size="sm" onClick={() => loadAll()} disabled={isLoading}>
            <RefreshCw className={cn('h-3.5 w-3.5', isLoading && 'animate-spin')} aria-hidden="true" />
            Refresh
          </Button>
        }
      />

      {!canWrite ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          Read-only view. Only school administrators can create, update, or activate academic records.
        </div>
      ) : null}
      {actionError ? <ErrorState title="Action failed" description={actionError} /> : null}
      {message ? (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">
          {message}
        </div>
      ) : null}

      {isLoading ? (
        <div className="flex justify-center py-12"><Spinner label="Loading academic setup" /></div>
      ) : loadError ? (
        <ErrorState title="Unable to load academic setup" description={loadError} onRetry={() => loadAll()} />
      ) : (
        <div className="space-y-6">
          <SectionCard
            icon={CalendarDays}
            title="Sessions and terms"
            description="Create and activate academic sessions and their terms."
          >
            <div className="grid gap-6 xl:grid-cols-2">
              <div className="space-y-4">
                {canWrite ? (
                  <form className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-3" onSubmit={onCreateSession}>
                    <div className="sm:col-span-3 text-sm font-medium text-slate-800">Create session</div>
                    <Field label="Name" htmlFor="session-name"><Input id="session-name" required value={sessionForm.name} onChange={(e) => setSessionForm((f) => ({ ...f, name: e.target.value }))} placeholder="2025/2026" /></Field>
                    <Field label="Start date" htmlFor="session-start"><Input id="session-start" type="date" required value={sessionForm.start_date} onChange={(e) => setSessionForm((f) => ({ ...f, start_date: e.target.value }))} /></Field>
                    <Field label="End date" htmlFor="session-end"><Input id="session-end" type="date" required value={sessionForm.end_date} onChange={(e) => setSessionForm((f) => ({ ...f, end_date: e.target.value }))} /></Field>
                    <div className="sm:col-span-3"><Button type="submit" size="sm" disabled={busy === 'create-session'}><Plus className="h-3.5 w-3.5" />Create session</Button></div>
                  </form>
                ) : null}
                <div className="space-y-2">
                  {sessions.length === 0 ? (
                    <EmptyState icon={CalendarDays} title="No sessions" description="Create an academic session to begin." />
                  ) : sessions.map((session) => (
                    <div key={session.id} className={cn('rounded-lg border p-3', selectedSessionId === session.id ? 'border-brand-300 bg-brand-50/40' : 'border-slate-200')}>
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <button type="button" className="text-left" onClick={() => handleSelectSession(session.id)}>
                          <p className="text-sm font-semibold text-slate-900">{session.name}</p>
                          <p className="text-xs text-slate-500">{session.start_date} to {session.end_date}</p>
                        </button>
                        <div className="flex items-center gap-2">
                          {session.is_active ? <Badge variant="success">Active</Badge> : <Badge variant="neutral">Inactive</Badge>}
                          {canWrite && !session.is_active ? <Button size="sm" variant="secondary" onClick={() => onActivateSession(session)} disabled={busy !== ''}>Activate</Button> : null}
                          {canWrite ? <Button size="sm" variant="ghost" onClick={() => { setEditingSessionId(session.id); setSessionEditForm({ name: session.name, start_date: session.start_date, end_date: session.end_date }) }}>Edit</Button> : null}
                        </div>
                      </div>
                      {editingSessionId === session.id ? (
                        <form className="mt-3 grid gap-2 sm:grid-cols-3" onSubmit={onUpdateSession}>
                          <Input aria-label="Session name" required value={sessionEditForm.name} onChange={(e) => setSessionEditForm((f) => ({ ...f, name: e.target.value }))} />
                          <Input aria-label="Session start date" type="date" required value={sessionEditForm.start_date} onChange={(e) => setSessionEditForm((f) => ({ ...f, start_date: e.target.value }))} />
                          <Input aria-label="Session end date" type="date" required value={sessionEditForm.end_date} onChange={(e) => setSessionEditForm((f) => ({ ...f, end_date: e.target.value }))} />
                          <div className="sm:col-span-3 flex gap-2"><Button type="submit" size="sm" disabled={busy === 'update-session'}>Save</Button><Button type="button" size="sm" variant="secondary" onClick={() => setEditingSessionId(null)}>Cancel</Button></div>
                        </form>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>

              <div className="space-y-4">
                <div className="text-sm font-medium text-slate-800">
                  Terms {selectedSession ? <span className="font-normal text-slate-500">for {selectedSession.name}</span> : null}
                </div>
                {canWrite && selectedSession ? (
                  <form className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-3" onSubmit={onCreateTerm}>
                    <Field label="Term" htmlFor="term-name">
                      <Select id="term-name" value={termForm.name} onChange={(e) => setTermForm((f) => ({ ...f, name: e.target.value }))}>
                        {termNames.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                      </Select>
                    </Field>
                    <Field label="Start date" htmlFor="term-start"><Input id="term-start" type="date" required value={termForm.start_date} onChange={(e) => setTermForm((f) => ({ ...f, start_date: e.target.value }))} /></Field>
                    <Field label="End date" htmlFor="term-end"><Input id="term-end" type="date" required value={termForm.end_date} onChange={(e) => setTermForm((f) => ({ ...f, end_date: e.target.value }))} /></Field>
                    <div className="sm:col-span-3"><Button type="submit" size="sm" disabled={busy === 'create-term'}><Plus className="h-3.5 w-3.5" />Create term</Button></div>
                  </form>
                ) : null}
                {!selectedSession ? (
                  <EmptyState icon={CalendarDays} title="Select a session" description="Choose a session to view and manage its terms." />
                ) : terms.length === 0 ? (
                  <EmptyState icon={CalendarDays} title="No terms" description="Create terms for this session." />
                ) : (
                  <div className="space-y-2">
                    {terms.map((term) => (
                      <div key={term.id} className="rounded-lg border border-slate-200 p-3">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold capitalize text-slate-900">{term.name} term</p>
                            <p className="text-xs text-slate-500">{term.start_date} to {term.end_date}</p>
                          </div>
                          <div className="flex items-center gap-2">
                            {term.is_active ? <Badge variant="success">Active</Badge> : <Badge variant="neutral">Inactive</Badge>}
                            {canWrite && !term.is_active ? <Button size="sm" variant="secondary" onClick={() => onActivateTerm(term)} disabled={busy !== ''}>Activate</Button> : null}
                            {canWrite ? <Button size="sm" variant="ghost" onClick={() => { setEditingTermId(term.id); setTermEditForm({ name: term.name, start_date: term.start_date, end_date: term.end_date }) }}>Edit</Button> : null}
                          </div>
                        </div>
                        {editingTermId === term.id ? (
                          <form className="mt-3 grid gap-2 sm:grid-cols-3" onSubmit={onUpdateTerm}>
                            <Select aria-label="Term name" value={termEditForm.name} onChange={(e) => setTermEditForm((f) => ({ ...f, name: e.target.value }))}>
                              {termNames.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                            </Select>
                            <Input aria-label="Term start date" type="date" required value={termEditForm.start_date} onChange={(e) => setTermEditForm((f) => ({ ...f, start_date: e.target.value }))} />
                            <Input aria-label="Term end date" type="date" required value={termEditForm.end_date} onChange={(e) => setTermEditForm((f) => ({ ...f, end_date: e.target.value }))} />
                            <div className="sm:col-span-3 flex gap-2"><Button type="submit" size="sm" disabled={busy === 'update-term'}>Save</Button><Button type="button" size="sm" variant="secondary" onClick={() => setEditingTermId(null)}>Cancel</Button></div>
                          </form>
                        ) : null}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </SectionCard>

          <SectionCard
            icon={Layers}
            title="Class levels and arms"
            description="Define class levels, then manage arms for each level."
          >
            <div className="grid gap-6 xl:grid-cols-2">
              <div className="space-y-4">
                {canWrite ? (
                  <form className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2" onSubmit={onCreateLevel}>
                    <div className="sm:col-span-2 text-sm font-medium text-slate-800">Create class level</div>
                    <Field label="Name" htmlFor="level-name"><Input id="level-name" required value={levelForm.name} onChange={(e) => setLevelForm((f) => ({ ...f, name: e.target.value }))} placeholder="JSS 1" /></Field>
                    <Field label="Code" htmlFor="level-code" hint="Optional, e.g. JSS1"><Input id="level-code" value={levelForm.code} onChange={(e) => setLevelForm((f) => ({ ...f, code: e.target.value }))} /></Field>
                    <Field label="Section" htmlFor="level-section">
                      <Select id="level-section" value={levelForm.section} onChange={(e) => setLevelForm((f) => ({ ...f, section: e.target.value }))}>
                        {classSections.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                      </Select>
                    </Field>
                    <Field label="Level order" htmlFor="level-order"><Input id="level-order" type="number" min={1} required value={levelForm.level_order} onChange={(e) => setLevelForm((f) => ({ ...f, level_order: e.target.value }))} /></Field>
                    <label className="flex items-center gap-2 text-sm text-slate-700 sm:col-span-2"><input type="checkbox" checked={levelForm.is_active} onChange={(e) => setLevelForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                    <div className="sm:col-span-2"><Button type="submit" size="sm" disabled={busy === 'create-level'}><Plus className="h-3.5 w-3.5" />Create level</Button></div>
                  </form>
                ) : null}
                <div className="space-y-2">
                  <div className="grid gap-2 rounded-lg border border-slate-200 p-3 sm:grid-cols-3">
                    <Input aria-label="Search class levels" placeholder="Search class name" value={classSearch} onChange={(e)=>setClassSearch(e.target.value)} />
                    <Select aria-label="Filter class section" value={classSectionFilter} onChange={(e)=>setClassSectionFilter(e.target.value)}><option value="">All sections</option>{classSections.map((s)=><option key={s.value} value={s.value}>{s.label}</option>)}</Select>
                    <Select aria-label="Sort class levels" value={classSort} onChange={(e)=>setClassSort(e.target.value)}><option value="name_asc">Name (A-Z)</option><option value="name_desc">Name (Z-A)</option><option value="created_desc">Date added (newest)</option><option value="created_asc">Date added (oldest)</option></Select>
                    <div className="sm:col-span-3 flex items-center justify-between text-xs text-slate-500"><span>Showing {filteredClassLevels.length} of {classLevels.length} classes</span>{hasClassControls ? <Button type="button" size="sm" variant="ghost" onClick={()=>{ setClassSearch(''); setClassSectionFilter(''); setClassSort('name_asc') }}>Clear all</Button> : null}</div>
                  </div>
                  {filteredClassLevels.length === 0 ? (
                    <EmptyState icon={Layers} title="No matching classes" description={hasClassControls ? 'Try adjusting or clearing your search and filters.' : 'Create a class level to begin.'} />
                  ) : filteredClassLevels.map((level) => (
                    <div key={level.id} className={cn('rounded-lg border p-3', selectedLevelId === level.id ? 'border-brand-300 bg-brand-50/40' : 'border-slate-200')}>
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <button type="button" className="text-left" onClick={() => handleSelectLevel(level.id)}>
                          <p className="text-sm font-semibold text-slate-900">{level.name} {level.code ? <span className="font-normal text-slate-500">({level.code})</span> : null}</p>
                          <p className="text-xs text-slate-500 capitalize">{level.section.replaceAll('_', ' ')} · Order {level.level_order}</p>
                        </button>
                        <div className="flex items-center gap-2">
                          <Badge variant={level.is_active ? 'success' : 'neutral'}>{level.is_active ? 'Active' : 'Inactive'}</Badge>
                          {canWrite ? <Button size="sm" variant="ghost" onClick={() => { setEditingLevelId(level.id); setLevelEditForm({ name: level.name, code: level.code || '', section: level.section, level_order: level.level_order, is_active: level.is_active }) }}>Edit</Button> : null}
                        </div>
                      </div>
                      {editingLevelId === level.id ? (
                        <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={onUpdateLevel}>
                          <Input aria-label="Level name" required value={levelEditForm.name} onChange={(e) => setLevelEditForm((f) => ({ ...f, name: e.target.value }))} />
                          <Input aria-label="Level code" value={levelEditForm.code} onChange={(e) => setLevelEditForm((f) => ({ ...f, code: e.target.value }))} />
                          <Select aria-label="Level section" value={levelEditForm.section} onChange={(e) => setLevelEditForm((f) => ({ ...f, section: e.target.value }))}>
                            {classSections.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                          </Select>
                          <Input aria-label="Level order" type="number" min={1} required value={levelEditForm.level_order} onChange={(e) => setLevelEditForm((f) => ({ ...f, level_order: e.target.value }))} />
                          <label className="flex items-center gap-2 text-sm text-slate-700 sm:col-span-2"><input type="checkbox" checked={levelEditForm.is_active} onChange={(e) => setLevelEditForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                          <div className="sm:col-span-2 flex gap-2"><Button type="submit" size="sm" disabled={busy === 'update-level'}>Save</Button><Button type="button" size="sm" variant="secondary" onClick={() => setEditingLevelId(null)}>Cancel</Button></div>
                        </form>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>

              <div className="space-y-4">
                <div className="text-sm font-medium text-slate-800">
                  Arms {selectedLevel ? <span className="font-normal text-slate-500">for {selectedLevel.name}</span> : null}
                </div>
                {canWrite && selectedLevel ? (
                  <form className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-2" onSubmit={onCreateArm}>
                    <Field label="Arm name" htmlFor="arm-name"><Input id="arm-name" required value={armForm.name} onChange={(e) => setArmForm((f) => ({ ...f, name: e.target.value }))} placeholder="A" /></Field>
                    <Field label="Capacity" htmlFor="arm-capacity" hint="Optional"><Input id="arm-capacity" type="number" min={1} value={armForm.capacity} onChange={(e) => setArmForm((f) => ({ ...f, capacity: e.target.value }))} /></Field>
                    <label className="flex items-center gap-2 text-sm text-slate-700 sm:col-span-2"><input type="checkbox" checked={armForm.is_active} onChange={(e) => setArmForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                    <div className="sm:col-span-2"><Button type="submit" size="sm" disabled={busy === 'create-arm'}><Plus className="h-3.5 w-3.5" />Create arm</Button></div>
                  </form>
                ) : null}
                {!selectedLevel ? (
                  <EmptyState icon={Layers} title="Select a class level" description="Choose a class level to view and manage its arms." />
                ) : arms.length === 0 ? (
                  <EmptyState icon={Layers} title="No arms" description="Create arms for this class level." />
                ) : (
                  <div className="space-y-2">
                    {arms.map((arm) => (
                      <div key={arm.id} className="rounded-lg border border-slate-200 p-3">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold text-slate-900">{arm.name}</p>
                            <p className="text-xs text-slate-500">Capacity: {arm.capacity ?? '—'}</p>
                          </div>
                          <div className="flex items-center gap-2">
                            <Badge variant={arm.is_active ? 'success' : 'neutral'}>{arm.is_active ? 'Active' : 'Inactive'}</Badge>
                            {canWrite ? <Button size="sm" variant="ghost" onClick={() => { setEditingArmId(arm.id); setArmEditForm({ name: arm.name, capacity: arm.capacity ?? '', is_active: arm.is_active }) }}>Edit</Button> : null}
                          </div>
                        </div>
                        {editingArmId === arm.id ? (
                          <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={onUpdateArm}>
                            <Input aria-label="Arm name" required value={armEditForm.name} onChange={(e) => setArmEditForm((f) => ({ ...f, name: e.target.value }))} />
                            <Input aria-label="Arm capacity" type="number" min={1} value={armEditForm.capacity} onChange={(e) => setArmEditForm((f) => ({ ...f, capacity: e.target.value }))} />
                            <label className="flex items-center gap-2 text-sm text-slate-700 sm:col-span-2"><input type="checkbox" checked={armEditForm.is_active} onChange={(e) => setArmEditForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                            <div className="sm:col-span-2 flex gap-2"><Button type="submit" size="sm" disabled={busy === 'update-arm'}>Save</Button><Button type="button" size="sm" variant="secondary" onClick={() => setEditingArmId(null)}>Cancel</Button></div>
                          </form>
                        ) : null}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </SectionCard>

          <SectionCard
            icon={BookOpen}
            title="Subjects"
            description="Manage the school subject catalogue."
          >
            <div className="grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
              {canWrite ? (
                <form className="grid gap-3 rounded-lg border border-slate-200 p-4" onSubmit={onCreateSubject}>
                  <div className="text-sm font-medium text-slate-800">Create subject</div>
                  <Field label="Name" htmlFor="subject-name"><Input id="subject-name" required value={subjectForm.name} onChange={(e) => setSubjectForm((f) => ({ ...f, name: e.target.value }))} placeholder="Mathematics" /></Field>
                  <Field label="Code" htmlFor="subject-code" hint="Uppercase letters, numbers, _ or -"><Input id="subject-code" required value={subjectForm.code} onChange={(e) => setSubjectForm((f) => ({ ...f, code: e.target.value }))} placeholder="MTH" /></Field>
                  <Field label="Description" htmlFor="subject-desc"><Input id="subject-desc" value={subjectForm.description} onChange={(e) => setSubjectForm((f) => ({ ...f, description: e.target.value }))} /></Field>
                  <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={subjectForm.is_active} onChange={(e) => setSubjectForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                  <div><Button type="submit" size="sm" disabled={busy === 'create-subject'}><Plus className="h-3.5 w-3.5" />Create subject</Button></div>
                </form>
              ) : <div />}
              <div className="space-y-2">
                <div className="grid gap-2 rounded-lg border border-slate-200 p-3 sm:grid-cols-3">
                  <Input aria-label="Search subjects" placeholder="Search name or code" value={subjectSearch} onChange={(e)=>setSubjectSearch(e.target.value)} />
                  <Select aria-label="Filter subjects by status" value={subjectStatusFilter} onChange={(e)=>setSubjectStatusFilter(e.target.value)}><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></Select>
                  <Select aria-label="Sort subjects" value={subjectSort} onChange={(e)=>setSubjectSort(e.target.value)}><option value="name_asc">Name (A-Z)</option><option value="name_desc">Name (Z-A)</option><option value="code_asc">Code (A-Z)</option><option value="code_desc">Code (Z-A)</option></Select>
                  <div className="sm:col-span-3 flex items-center justify-between text-xs text-slate-500"><span>Showing {filteredSubjects.length} of {subjects.length} subjects</span>{hasSubjectControls ? <Button type="button" size="sm" variant="ghost" onClick={()=>{ setSubjectSearch(''); setSubjectStatusFilter(''); setSubjectSort('name_asc') }}>Clear all</Button> : null}</div>
                </div>
                {filteredSubjects.length === 0 ? (
                  <EmptyState icon={GraduationCap} title="No matching subjects" description={hasSubjectControls ? 'Try adjusting or clearing your search and filters.' : 'Create subjects for this school.'} />
                ) : filteredSubjects.map((subject) => (
                  <div key={subject.id} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-900">{subject.name} <span className="font-normal text-slate-500">({subject.code})</span></p>
                        {subject.description ? <p className="text-xs text-slate-500">{subject.description}</p> : null}
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={subject.is_active ? 'success' : 'neutral'}>{subject.is_active ? 'Active' : 'Inactive'}</Badge>
                        {canWrite ? <Button size="sm" variant="ghost" onClick={() => { setEditingSubjectId(subject.id); setSubjectEditForm({ name: subject.name, code: subject.code, description: subject.description || '', is_active: subject.is_active }) }}>Edit</Button> : null}
                      </div>
                    </div>
                    {editingSubjectId === subject.id ? (
                      <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={onUpdateSubject}>
                        <Input aria-label="Subject name" required value={subjectEditForm.name} onChange={(e) => setSubjectEditForm((f) => ({ ...f, name: e.target.value }))} />
                        <Input aria-label="Subject code" required value={subjectEditForm.code} onChange={(e) => setSubjectEditForm((f) => ({ ...f, code: e.target.value }))} />
                        <Input aria-label="Subject description" className="sm:col-span-2" value={subjectEditForm.description} onChange={(e) => setSubjectEditForm((f) => ({ ...f, description: e.target.value }))} />
                        <label className="flex items-center gap-2 text-sm text-slate-700 sm:col-span-2"><input type="checkbox" checked={subjectEditForm.is_active} onChange={(e) => setSubjectEditForm((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                        <div className="sm:col-span-2 flex gap-2"><Button type="submit" size="sm" disabled={busy === 'update-subject'}>Save</Button><Button type="button" size="sm" variant="secondary" onClick={() => setEditingSubjectId(null)}>Cancel</Button></div>
                      </form>
                    ) : null}
                  </div>
                ))}
              </div>
            </div>
          </SectionCard>
        </div>
      )}
    </div>
  )
}
