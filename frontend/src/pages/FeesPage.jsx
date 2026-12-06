import { useCallback, useEffect, useMemo, useState } from 'react'
import { Banknote, Layers, Plus, RefreshCw, Send, Wallet } from 'lucide-react'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { fetchClassLevels, fetchSessions, fetchTerms } from '../services/academicService'
import { fetchEnrollments } from '../services/studentService'
import {
  allocateFeeStructure,
  createFeeCategory,
  createFeeStructure,
  createStudentFee,
  fetchFeeCategories,
  fetchFeeStructures,
  fetchFeeSummary,
  fetchStudentFees,
  updateFeeCategory,
  updateFeeStructure,
  updateStudentFee,
} from '../services/feeService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const feeStatusVariant = { pending: 'warning', partial: 'brand', paid: 'success', waived: 'neutral' }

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

const defaultCategory = { name: '', code: '', description: '' }
const defaultStructure = { session_id: '', term_id: '', class_level_id: '', category_id: '', amount: '', is_mandatory: true, due_date: '', description: '' }
const defaultStudentFee = { enrollment_id: '', fee_structure_id: '', amount_due: '' }

export function FeesPage() {
  const { user, tenantContext } = useAuth()
  const role = user?.role?.code
  const isPlatformUser = user?.role?.scope === 'platform'
  const hasSchoolContext = Boolean(tenantContext?.school?.id)
  const canAccess = !isPlatformUser || hasSchoolContext
  const canManage = role === 'school_admin'

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')

  const [sessions, setSessions] = useState([])
  const [terms, setTerms] = useState([])
  const [classLevels, setClassLevels] = useState([])
  const [enrollments, setEnrollments] = useState([])
  const [categories, setCategories] = useState([])
  const [structures, setStructures] = useState([])
  const [studentFees, setStudentFees] = useState([])
  const [summary, setSummary] = useState(null)

  const [catForm, setCatForm] = useState(defaultCategory)
  const [editingCat, setEditingCat] = useState(null)
  const [catEdit, setCatEdit] = useState({ name: '', code: '', description: '', is_active: true })

  const [structForm, setStructForm] = useState(defaultStructure)
  const [editingStruct, setEditingStruct] = useState(null)
  const [structEdit, setStructEdit] = useState({ amount: '', is_mandatory: true, due_date: '', description: '' })

  const [feeForm, setFeeForm] = useState(defaultStudentFee)
  const [editingFee, setEditingFee] = useState(null)
  const [feeEdit, setFeeEdit] = useState({ amount_due: '', status: 'pending' })
  const [feeFilter, setFeeFilter] = useState({ status: '' })

  const sessionById = useMemo(() => new Map(sessions.map((s) => [s.id, s])), [sessions])
  const termLabel = useCallback((t) => `${sessionById.get(t.session_id)?.name ? `${sessionById.get(t.session_id).name} · ` : ''}${t.name}`, [sessionById])
  const levelLabel = useCallback((id) => classLevels.find((l) => l.id === id)?.name || id, [classLevels])
  const enrollmentLabel = useCallback((e) => `${e.student?.first_name || ''} ${e.student?.last_name || ''} — ${e.session?.name || ''} ${e.class_arm?.class_level?.name || ''} ${e.class_arm?.name || ''}`.trim(), [])
  const structureLabel = useCallback((s) => {
    const cat = s.category?.name || categories.find((c) => c.id === s.category_id)?.name || 'Category'
    const lvl = s.class_level?.name || levelLabel(s.class_level_id)
    const term = s.term?.name || terms.find((t) => t.id === s.term_id)?.name || ''
    const ses = s.session?.name || sessionById.get(s.session_id)?.name || ''
    return `${cat} · ${lvl} · ${ses} ${term}`.trim()
  }, [categories, levelLabel, sessionById, terms])

  const load = useCallback(async () => {
    if (!canAccess) { setLoading(false); return }
    setLoading(true)
    setError(null)
    try {
      const [ses, lvls, enr, cats, structs, fees, sum] = await Promise.all([
        fetchSessions(),
        fetchClassLevels(),
        fetchEnrollments(),
        fetchFeeCategories(),
        fetchFeeStructures(),
        fetchStudentFees(),
        fetchFeeSummary(),
      ])
      const termLists = await Promise.all(ses.map((s) => fetchTerms(s.id)))
      const allTerms = termLists.flat()
      setSessions(ses)
      setTerms(allTerms)
      setClassLevels(lvls)
      setEnrollments(enr)
      setCategories(cats)
      setStructures(structs)
      setStudentFees(fees)
      setSummary(sum)
      setStructForm((f) => ({
        ...f,
        session_id: f.session_id && ses.some((s) => s.id === f.session_id) ? f.session_id : ses[0]?.id || '',
        term_id: f.term_id && allTerms.some((t) => t.id === f.term_id) ? f.term_id : allTerms[0]?.id || '',
        class_level_id: f.class_level_id && lvls.some((l) => l.id === f.class_level_id) ? f.class_level_id : lvls[0]?.id || '',
        category_id: f.category_id && cats.some((c) => c.id === f.category_id) ? f.category_id : cats[0]?.id || '',
      }))
      setFeeForm((f) => ({
        ...f,
        enrollment_id: f.enrollment_id && enr.some((e) => e.id === f.enrollment_id) ? f.enrollment_id : enr[0]?.id || '',
        fee_structure_id: f.fee_structure_id && structs.some((s) => s.id === f.fee_structure_id) ? f.fee_structure_id : structs[0]?.id || '',
      }))
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load fees data.'))
    } finally {
      setLoading(false)
    }
  }, [canAccess])

  const reloadFees = useCallback(async () => {
    const params = feeFilter.status ? { status: feeFilter.status } : {}
    const [fees, sum] = await Promise.all([fetchStudentFees(params), fetchFeeSummary(params)])
    setStudentFees(fees)
    setSummary(sum)
  }, [feeFilter.status])

  useEffect(() => { queueMicrotask(() => { void load() }) }, [load])

  async function run(key, fn) {
    setBusy(key); setMessage(''); setError(null)
    try { await fn() } catch (err) { setError(getApiErrorMessage(err, 'Action failed.')) } finally { setBusy('') }
  }

  async function onCreateCategory(e) {
    e.preventDefault()
    await run('create-cat', async () => {
      await createFeeCategory({ name: catForm.name.trim(), code: catForm.code.trim(), description: catForm.description || null })
      setCatForm(defaultCategory); setMessage('Fee category created.'); await load()
    })
  }
  async function onSaveCategory(id) {
    await run(`cat-${id}`, async () => {
      await updateFeeCategory(id, { name: catEdit.name.trim(), code: catEdit.code.trim(), description: catEdit.description || null, is_active: catEdit.is_active })
      setEditingCat(null); setMessage('Fee category updated.'); await load()
    })
  }

  async function onCreateStructure(e) {
    e.preventDefault()
    await run('create-struct', async () => {
      await createFeeStructure({ ...structForm, amount: structForm.amount, is_mandatory: structForm.is_mandatory, due_date: structForm.due_date || null, description: structForm.description || null })
      setMessage('Fee structure created.'); await load()
    })
  }
  async function onSaveStructure(id) {
    await run(`struct-${id}`, async () => {
      await updateFeeStructure(id, { amount: structEdit.amount, is_mandatory: structEdit.is_mandatory, due_date: structEdit.due_date || null, description: structEdit.description || null })
      setEditingStruct(null); setMessage('Fee structure updated.'); await load()
    })
  }
  async function onAllocate(id) {
    await run(`alloc-${id}`, async () => {
      const res = await allocateFeeStructure(id)
      setMessage(`Allocated: ${res.created_count} created, ${res.skipped_count} skipped.`)
      await load()
    })
  }

  async function onCreateStudentFee(e) {
    e.preventDefault()
    await run('create-fee', async () => {
      const payload = { enrollment_id: feeForm.enrollment_id, fee_structure_id: feeForm.fee_structure_id }
      if (feeForm.amount_due) payload.amount_due = feeForm.amount_due
      await createStudentFee(payload)
      setMessage('Student fee assigned.'); await load()
    })
  }
  async function onSaveStudentFee(id) {
    await run(`fee-${id}`, async () => {
      const payload = { status: feeEdit.status }
      if (feeEdit.amount_due !== '') payload.amount_due = feeEdit.amount_due
      await updateStudentFee(id, payload)
      setEditingFee(null); setMessage('Student fee updated.'); await reloadFees()
    })
  }

  if (isPlatformUser && !hasSchoolContext) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Fees" title="Fees & billing" description="Manage fee categories, structures, and student fee assignments." />
        <Card className="p-6"><p className="text-sm text-slate-700">Select a school context from the top bar to work with fees for a specific school.</p></Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Fees"
        title="Fees & billing"
        description={canManage ? 'Manage fee categories, structures, allocations, and student fees.' : 'Review fee structures, student fees, and summaries (read-only).'}
        actions={<Button variant="secondary" onClick={() => load()} disabled={loading || !!busy}><RefreshCw className={cn('h-4 w-4', loading ? 'animate-spin' : '')} aria-hidden="true" /> Refresh</Button>}
      />
      {message ? <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{message}</div> : null}
      {error ? <ErrorState title="Fees error" description={error} onRetry={() => load()} /> : null}
      {loading ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600"><Spinner /> Loading fees…</Card>
      ) : (
        <>
          {summary ? (
            <Card className="p-5">
              <div className="flex items-start gap-3">
                <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100"><Banknote className="h-4 w-4" aria-hidden="true" /></div>
                <div><h2 className="text-sm font-semibold text-slate-900">Fee summary</h2><p className="mt-0.5 text-sm text-slate-600">Totals across student fee assignments.</p></div>
              </div>
              <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
                {[
                  ['Fees', summary.student_fee_count],
                  ['Due', summary.total_due],
                  ['Paid', summary.total_paid],
                  ['Balance', summary.total_balance],
                  ['Pending', summary.pending],
                  ['Partial', summary.partial],
                  ['Paid #', summary.paid],
                  ['Waived', summary.waived],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
                    <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
                    <div className="mt-1 text-sm font-semibold text-slate-900">{String(value)}</div>
                  </div>
                ))}
              </div>
            </Card>
          ) : null}

          <div className="grid gap-6 lg:grid-cols-2">
            <Section icon={Layers} title="Fee categories" description="Define fee types used by structures.">
              {canManage ? (
                <form onSubmit={onCreateCategory} className="mb-4 grid gap-3 sm:grid-cols-3">
                  <Field label="Name" htmlFor="cat-name"><Input id="cat-name" value={catForm.name} onChange={(e) => setCatForm((f) => ({ ...f, name: e.target.value }))} required /></Field>
                  <Field label="Code" htmlFor="cat-code"><Input id="cat-code" value={catForm.code} onChange={(e) => setCatForm((f) => ({ ...f, code: e.target.value }))} required /></Field>
                  <Field label="Description" htmlFor="cat-desc"><Input id="cat-desc" value={catForm.description} onChange={(e) => setCatForm((f) => ({ ...f, description: e.target.value }))} /></Field>
                  <div className="sm:col-span-3"><Button type="submit" disabled={!!busy}><Plus className="h-4 w-4" aria-hidden="true" /> {busy === 'create-cat' ? 'Creating…' : 'Create category'}</Button></div>
                </form>
              ) : null}
              {categories.length === 0 ? <EmptyState title="No categories" description="No fee categories defined yet." /> : (
                <ul className="divide-y divide-slate-100">
                  {categories.map((c) => (
                    <li key={c.id} className="py-3">
                      {editingCat === c.id ? (
                        <div className="grid gap-2 sm:grid-cols-4">
                          <Input value={catEdit.name} onChange={(e) => setCatEdit((f) => ({ ...f, name: e.target.value }))} />
                          <Input value={catEdit.code} onChange={(e) => setCatEdit((f) => ({ ...f, code: e.target.value }))} />
                          <Input value={catEdit.description} onChange={(e) => setCatEdit((f) => ({ ...f, description: e.target.value }))} placeholder="Description" />
                          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={catEdit.is_active} onChange={(e) => setCatEdit((f) => ({ ...f, is_active: e.target.checked }))} /> Active</label>
                          <div className="flex gap-2 sm:col-span-4">
                            <Button size="sm" onClick={() => void onSaveCategory(c.id)} disabled={!!busy}>Save</Button>
                            <Button size="sm" variant="secondary" onClick={() => setEditingCat(null)}>Cancel</Button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex items-center justify-between gap-3">
                          <div>
                            <div className="font-medium text-slate-900">{c.name} <span className="text-slate-500">({c.code})</span></div>
                            {c.description ? <div className="text-sm text-slate-600">{c.description}</div> : null}
                          </div>
                          <div className="flex items-center gap-2">
                            <Badge variant={c.is_active ? 'success' : 'neutral'}>{c.is_active ? 'active' : 'inactive'}</Badge>
                            {canManage ? <Button size="sm" variant="secondary" onClick={() => { setEditingCat(c.id); setCatEdit({ name: c.name, code: c.code, description: c.description || '', is_active: c.is_active }) }}>Edit</Button> : null}
                          </div>
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section icon={Wallet} title="Fee structures" description="Define amounts per session, term, class level, and category.">
              {canManage ? (
                <form onSubmit={onCreateStructure} className="mb-4 grid gap-3 sm:grid-cols-2">
                  <Field label="Session" htmlFor="st-session"><Select id="st-session" value={structForm.session_id} onChange={(e) => setStructForm((f) => ({ ...f, session_id: e.target.value }))} required>{sessions.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select></Field>
                  <Field label="Term" htmlFor="st-term"><Select id="st-term" value={structForm.term_id} onChange={(e) => setStructForm((f) => ({ ...f, term_id: e.target.value }))} required>{terms.map((t) => <option key={t.id} value={t.id}>{termLabel(t)}</option>)}</Select></Field>
                  <Field label="Class level" htmlFor="st-level"><Select id="st-level" value={structForm.class_level_id} onChange={(e) => setStructForm((f) => ({ ...f, class_level_id: e.target.value }))} required>{classLevels.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}</Select></Field>
                  <Field label="Category" htmlFor="st-cat"><Select id="st-cat" value={structForm.category_id} onChange={(e) => setStructForm((f) => ({ ...f, category_id: e.target.value }))} required>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select></Field>
                  <Field label="Amount" htmlFor="st-amt"><Input id="st-amt" type="number" step="0.01" min="0" value={structForm.amount} onChange={(e) => setStructForm((f) => ({ ...f, amount: e.target.value }))} required /></Field>
                  <Field label="Due date" htmlFor="st-due"><Input id="st-due" type="date" value={structForm.due_date} onChange={(e) => setStructForm((f) => ({ ...f, due_date: e.target.value }))} /></Field>
                  <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" checked={structForm.is_mandatory} onChange={(e) => setStructForm((f) => ({ ...f, is_mandatory: e.target.checked }))} /> Mandatory</label>
                  <div className="sm:col-span-2"><Button type="submit" disabled={!!busy || !categories.length}><Plus className="h-4 w-4" aria-hidden="true" /> {busy === 'create-struct' ? 'Creating…' : 'Create structure'}</Button></div>
                </form>
              ) : null}
              {structures.length === 0 ? <EmptyState title="No structures" description="No fee structures defined yet." /> : (
                <ul className="space-y-3">
                  {structures.map((s) => (
                    <li key={s.id} className="rounded-lg border border-slate-200 p-3">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <div className="font-medium text-slate-900">{structureLabel(s)}</div>
                          <div className="text-sm text-slate-600">Amount: {s.amount} · {s.is_mandatory ? 'Mandatory' : 'Optional'}{s.due_date ? ` · Due ${s.due_date}` : ''}</div>
                        </div>
                        {canManage ? (
                          <div className="flex flex-wrap gap-2">
                            <Button size="sm" variant="secondary" onClick={() => { setEditingStruct(s.id); setStructEdit({ amount: String(s.amount), is_mandatory: s.is_mandatory, due_date: s.due_date || '', description: s.description || '' }) }}>Edit</Button>
                            <Button size="sm" onClick={() => void onAllocate(s.id)} disabled={!!busy}><Send className="h-4 w-4" aria-hidden="true" /> {busy === `alloc-${s.id}` ? 'Allocating…' : 'Allocate'}</Button>
                          </div>
                        ) : null}
                      </div>
                      {editingStruct === s.id ? (
                        <div className="mt-3 grid gap-2 sm:grid-cols-2">
                          <Input type="number" step="0.01" min="0" value={structEdit.amount} onChange={(e) => setStructEdit((f) => ({ ...f, amount: e.target.value }))} />
                          <Input type="date" value={structEdit.due_date} onChange={(e) => setStructEdit((f) => ({ ...f, due_date: e.target.value }))} />
                          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={structEdit.is_mandatory} onChange={(e) => setStructEdit((f) => ({ ...f, is_mandatory: e.target.checked }))} /> Mandatory</label>
                          <Input value={structEdit.description} onChange={(e) => setStructEdit((f) => ({ ...f, description: e.target.value }))} placeholder="Description" />
                          <div className="flex gap-2 sm:col-span-2">
                            <Button size="sm" onClick={() => void onSaveStructure(s.id)} disabled={!!busy}>Save</Button>
                            <Button size="sm" variant="secondary" onClick={() => setEditingStruct(null)}>Cancel</Button>
                          </div>
                        </div>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </Section>
          </div>

          <Section icon={Banknote} title="Student fees" description="Assign fees to enrollments and track status.">
            {canManage ? (
              <form onSubmit={onCreateStudentFee} className="mb-4 grid gap-3 sm:grid-cols-4">
                <div className="sm:col-span-2"><Field label="Enrollment" htmlFor="fee-enr"><Select id="fee-enr" value={feeForm.enrollment_id} onChange={(e) => setFeeForm((f) => ({ ...f, enrollment_id: e.target.value }))} required>{enrollments.map((e) => <option key={e.id} value={e.id}>{enrollmentLabel(e)}</option>)}</Select></Field></div>
                <div className="sm:col-span-2"><Field label="Fee structure" htmlFor="fee-struct"><Select id="fee-struct" value={feeForm.fee_structure_id} onChange={(e) => setFeeForm((f) => ({ ...f, fee_structure_id: e.target.value }))} required>{structures.map((s) => <option key={s.id} value={s.id}>{structureLabel(s)}</option>)}</Select></Field></div>
                <Field label="Amount due (optional)" htmlFor="fee-amt"><Input id="fee-amt" type="number" step="0.01" min="0" value={feeForm.amount_due} onChange={(e) => setFeeForm((f) => ({ ...f, amount_due: e.target.value }))} /></Field>
                <div className="flex items-end"><Button type="submit" disabled={!!busy || !enrollments.length || !structures.length}><Plus className="h-4 w-4" aria-hidden="true" /> {busy === 'create-fee' ? 'Assigning…' : 'Assign fee'}</Button></div>
              </form>
            ) : null}
            <div className="mb-3 flex items-end gap-3">
              <div className="w-48"><Field label="Status filter" htmlFor="fee-filter"><Select id="fee-filter" value={feeFilter.status} onChange={(e) => setFeeFilter({ status: e.target.value })}><option value="">All</option><option value="pending">pending</option><option value="partial">partial</option><option value="paid">paid</option><option value="waived">waived</option></Select></Field></div>
              <Button variant="secondary" onClick={() => void reloadFees()} disabled={!!busy}>Apply</Button>
            </div>
            {studentFees.length === 0 ? <EmptyState title="No student fees" description="No student fee records match the current view." /> : (
              <div className="overflow-x-auto">
                <table className="min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-3 py-2">Student</th><th className="px-3 py-2">Structure</th><th className="px-3 py-2">Due</th><th className="px-3 py-2">Paid</th><th className="px-3 py-2">Balance</th><th className="px-3 py-2">Status</th>{canManage ? <th className="px-3 py-2">Actions</th> : null}</tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {studentFees.map((f) => (
                      <tr key={f.id} className="align-top">
                        <td className="px-3 py-3 font-medium text-slate-900">{f.enrollment?.student ? `${f.enrollment.student.first_name} ${f.enrollment.student.last_name}` : f.enrollment_id}</td>
                        <td className="px-3 py-3 text-slate-700">{f.fee_structure?.category?.name || ''} · {f.fee_structure?.class_level?.name || ''} · {f.fee_structure?.term?.name || ''}</td>
                        <td className="px-3 py-3 text-slate-700">{editingFee === f.id ? <Input type="number" step="0.01" min="0" value={feeEdit.amount_due} onChange={(e) => setFeeEdit((x) => ({ ...x, amount_due: e.target.value }))} /> : f.amount_due}</td>
                        <td className="px-3 py-3 text-slate-700">{f.amount_paid}</td>
                        <td className="px-3 py-3 text-slate-700">{f.balance}</td>
                        <td className="px-3 py-3">{editingFee === f.id ? <Select value={feeEdit.status} onChange={(e) => setFeeEdit((x) => ({ ...x, status: e.target.value }))}><option value="pending">pending</option><option value="waived">waived</option></Select> : <Badge variant={feeStatusVariant[f.status] || 'neutral'}>{f.status}</Badge>}</td>
                        {canManage ? (
                          <td className="px-3 py-3">
                            {editingFee === f.id ? (
                              <div className="flex gap-2"><Button size="sm" onClick={() => void onSaveStudentFee(f.id)} disabled={!!busy}>Save</Button><Button size="sm" variant="secondary" onClick={() => setEditingFee(null)}>Cancel</Button></div>
                            ) : (
                              <Button size="sm" variant="secondary" onClick={() => { setEditingFee(f.id); setFeeEdit({ amount_due: String(f.amount_due), status: f.status === 'waived' ? 'waived' : 'pending' }) }}>Edit</Button>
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
