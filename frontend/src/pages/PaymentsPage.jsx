import { useCallback, useEffect, useMemo, useState } from 'react'
import { Download, Plus, Receipt, RefreshCw } from 'lucide-react'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { fetchStudentFees } from '../services/feeService'
import { createPayment, downloadPaymentReceipt, fetchPayments } from '../services/paymentService'
import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

const methods = [
  { value: 'cash', label: 'Cash' },
  { value: 'bank_transfer', label: 'Bank transfer' },
  { value: 'card', label: 'Card' },
  { value: 'mobile_money', label: 'Mobile money' },
  { value: 'cheque', label: 'Cheque' },
  { value: 'other', label: 'Other' },
]

function todayStr() {
  return new Date().toISOString().slice(0, 10)
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename || 'receipt.pdf'
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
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

export function PaymentsPage() {
  const { user, tenantContext } = useAuth()
  const role = user?.role?.code
  const isPlatformUser = user?.role?.scope === 'platform'
  const hasSchoolContext = Boolean(tenantContext?.school?.id)
  const canAccess = !isPlatformUser || hasSchoolContext
  const canRecord = role === 'school_admin' || role === 'accountant'

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [payments, setPayments] = useState([])
  const [studentFees, setStudentFees] = useState([])
  const [filters, setFilters] = useState({ method: '', from_date: '', to_date: '' })
  const [form, setForm] = useState({
    student_fee_id: '',
    amount: '',
    method: 'cash',
    reference: '',
    receipt_number: '',
    paid_on: todayStr(),
    notes: '',
  })

  const feeById = useMemo(() => new Map(studentFees.map((f) => [f.id, f])), [studentFees])

  const feeLabel = useCallback((f) => {
    const student = f.enrollment?.student ? `${f.enrollment.student.first_name} ${f.enrollment.student.last_name}` : 'Student'
    const cat = f.fee_structure?.category?.name || 'Fee'
    const cls = [f.fee_structure?.class_level?.name, f.fee_structure?.term?.name].filter(Boolean).join(' ')
    return `${student} — ${cat}${cls ? ` (${cls})` : ''} — balance ${f.balance} (${f.status})`
  }, [])

  const payableFees = useMemo(
    () => studentFees.filter((f) => f.status !== 'waived' && Number(f.balance) > 0),
    [studentFees],
  )

  const load = useCallback(async () => {
    if (!canAccess) { setLoading(false); return }
    setLoading(true)
    setError(null)
    try {
      const params = {}
      if (filters.method) params.method = filters.method
      if (filters.from_date) params.from_date = filters.from_date
      if (filters.to_date) params.to_date = filters.to_date
      const [pays, fees] = await Promise.all([fetchPayments(params), fetchStudentFees()])
      setPayments(pays)
      setStudentFees(fees)
      setForm((f) => {
        const currentOk = f.student_fee_id && fees.some((x) => x.id === f.student_fee_id && x.status !== 'waived' && Number(x.balance) > 0)
        const nextId = currentOk ? f.student_fee_id : (fees.find((x) => x.status !== 'waived' && Number(x.balance) > 0)?.id || '')
        const nextFee = fees.find((x) => x.id === nextId)
        return {
          ...f,
          student_fee_id: nextId,
          amount: currentOk ? f.amount : (nextFee ? String(nextFee.balance) : ''),
        }
      })
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load payments.'))
    } finally {
      setLoading(false)
    }
  }, [canAccess, filters])

  useEffect(() => {
    queueMicrotask(() => { void load() })
  }, [load])

  async function run(key, fn) {
    setBusy(key); setMessage(''); setError(null)
    try { await fn() } catch (err) { setError(getApiErrorMessage(err, 'Action failed.')) } finally { setBusy('') }
  }

  async function onCreate(e) {
    e.preventDefault()
    await run('create', async () => {
      await createPayment({
        student_fee_id: form.student_fee_id,
        amount: form.amount,
        method: form.method,
        reference: form.reference.trim(),
        receipt_number: form.receipt_number.trim(),
        paid_on: form.paid_on,
        notes: form.notes || null,
      })
      setMessage('Payment recorded.')
      setForm((f) => ({ ...f, reference: '', receipt_number: '', notes: '' }))
      await load()
    })
  }

  async function onReceipt(id) {
    await run(`receipt-${id}`, async () => {
      const doc = await downloadPaymentReceipt(id)
      saveBlob(doc.blob, doc.filename)
    })
  }

  function paymentContext(p) {
    const fee = feeById.get(p.student_fee_id)
    if (!fee) return p.student_fee_id
    const student = fee.enrollment?.student ? `${fee.enrollment.student.first_name} ${fee.enrollment.student.last_name}` : 'Student'
    const cat = fee.fee_structure?.category?.name || 'Fee'
    return `${student} — ${cat}`
  }

  if (isPlatformUser && !hasSchoolContext) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Payments" title="Payments & receipts" description="Record payments and download receipts." />
        <Card className="p-6"><p className="text-sm text-slate-700">Select a school context from the top bar to work with payments for a specific school.</p></Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Payments"
        title="Payments & receipts"
        description={canRecord ? 'Record fee payments and download printable receipts.' : 'Review payments and download receipts (read-only).'}
        actions={<Button variant="secondary" onClick={() => load()} disabled={loading || !!busy}><RefreshCw className={cn('h-4 w-4', loading ? 'animate-spin' : '')} aria-hidden="true" /> Refresh</Button>}
      />

      {message ? <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{message}</div> : null}
      {error ? <ErrorState title="Payments error" description={error} onRetry={() => load()} /> : null}

      {loading ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600"><Spinner /> Loading payments…</Card>
      ) : (
        <>
          {canRecord ? (
            <Card className="p-5">
              <div className="flex items-start gap-3">
                <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100"><Plus className="h-4 w-4" aria-hidden="true" /></div>
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">Record payment</h2>
                  <p className="mt-0.5 text-sm text-slate-600">Record a payment against a student fee with an outstanding balance.</p>
                </div>
              </div>
              <form onSubmit={onCreate} className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <div className="sm:col-span-2 lg:col-span-3">
                  <Field label="Student fee" htmlFor="p-fee">
                    <Select id="p-fee" value={form.student_fee_id} onChange={(e) => {
                      const id = e.target.value
                      const fee = feeById.get(id)
                      setForm((f) => ({ ...f, student_fee_id: id, amount: fee ? String(fee.balance) : f.amount }))
                    }} required disabled={!payableFees.length}>
                      <option value="">Select student fee</option>
                      {payableFees.map((f) => <option key={f.id} value={f.id}>{feeLabel(f)}</option>)}
                    </Select>
                  </Field>
                </div>
                <Field label="Amount" htmlFor="p-amount"><Input id="p-amount" type="number" step="0.01" min="0.01" value={form.amount} onChange={(e) => setForm((f) => ({ ...f, amount: e.target.value }))} required /></Field>
                <Field label="Method" htmlFor="p-method"><Select id="p-method" value={form.method} onChange={(e) => setForm((f) => ({ ...f, method: e.target.value }))}>{methods.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}</Select></Field>
                <Field label="Paid on" htmlFor="p-date"><Input id="p-date" type="date" value={form.paid_on} onChange={(e) => setForm((f) => ({ ...f, paid_on: e.target.value }))} required /></Field>
                <Field label="Reference" htmlFor="p-ref"><Input id="p-ref" value={form.reference} onChange={(e) => setForm((f) => ({ ...f, reference: e.target.value }))} required /></Field>
                <Field label="Receipt number" htmlFor="p-rcpt"><Input id="p-rcpt" value={form.receipt_number} onChange={(e) => setForm((f) => ({ ...f, receipt_number: e.target.value }))} required /></Field>
                <Field label="Notes (optional)" htmlFor="p-notes"><Input id="p-notes" value={form.notes} onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))} /></Field>
                <div className="flex items-end sm:col-span-2 lg:col-span-3">
                  <Button type="submit" disabled={!!busy || !form.student_fee_id}><Plus className="h-4 w-4" aria-hidden="true" /> {busy === 'create' ? 'Recording…' : 'Record payment'}</Button>
                  {!payableFees.length ? <span className="ml-3 text-sm text-slate-500">No fees with an outstanding balance.</span> : null}
                </div>
              </form>
            </Card>
          ) : (
            <Card className="p-4 text-sm text-slate-600">Read-only view. Only school administrators and accountants can record payments.</Card>
          )}

          <Card className="p-5">
            <div className="flex items-start gap-3">
              <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100"><Receipt className="h-4 w-4" aria-hidden="true" /></div>
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Payment history</h2>
                <p className="mt-0.5 text-sm text-slate-600">Recorded payments and printable receipts.</p>
              </div>
            </div>
            <div className="mt-4 mb-4 flex flex-wrap items-end gap-3">
              <div className="w-44"><Field label="Method" htmlFor="f-method"><Select id="f-method" value={filters.method} onChange={(e) => setFilters((f) => ({ ...f, method: e.target.value }))}><option value="">All</option>{methods.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}</Select></Field></div>
              <div className="w-44"><Field label="From" htmlFor="f-from"><Input id="f-from" type="date" value={filters.from_date} onChange={(e) => setFilters((f) => ({ ...f, from_date: e.target.value }))} /></Field></div>
              <div className="w-44"><Field label="To" htmlFor="f-to"><Input id="f-to" type="date" value={filters.to_date} onChange={(e) => setFilters((f) => ({ ...f, to_date: e.target.value }))} /></Field></div>
              <Button variant="secondary" onClick={() => void load()} disabled={!!busy}>Apply</Button>
            </div>
            {payments.length === 0 ? (
              <EmptyState title="No payments" description="No payments match the current filters." />
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full text-left text-sm">
                  <thead className="text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Date</th>
                      <th className="px-3 py-2">Student / Fee</th>
                      <th className="px-3 py-2">Amount</th>
                      <th className="px-3 py-2">Method</th>
                      <th className="px-3 py-2">Reference</th>
                      <th className="px-3 py-2">Receipt #</th>
                      <th className="px-3 py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {payments.map((p) => (
                      <tr key={p.id} className="align-top">
                        <td className="px-3 py-3 text-slate-700">{p.paid_on}</td>
                        <td className="px-3 py-3 font-medium text-slate-900">{paymentContext(p)}</td>
                        <td className="px-3 py-3 text-slate-700">{p.amount}</td>
                        <td className="px-3 py-3"><Badge variant="neutral">{p.method?.replace('_', ' ')}</Badge></td>
                        <td className="px-3 py-3 text-slate-700">{p.reference}</td>
                        <td className="px-3 py-3 text-slate-700">{p.receipt_number}</td>
                        <td className="px-3 py-3">
                          <Button size="sm" variant="secondary" onClick={() => void onReceipt(p.id)} disabled={!!busy}>
                            <Download className="h-4 w-4" aria-hidden="true" /> {busy === `receipt-${p.id}` ? 'Saving…' : 'Receipt'}
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  )
}
