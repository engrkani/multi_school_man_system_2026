import { useCallback, useEffect, useMemo, useState } from 'react'
import { ArrowLeft, Download, FileUp, Upload } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { fetchClassArms, fetchClassLevels, fetchSessions } from '../services/academicService'
import {
  downloadStudentBulkImportTemplate,
  importStudentBulkImport,
  previewStudentBulkImport,
} from '../services/studentService'
import { getApiErrorMessage } from '../utils/apiError'

function Field({ label, htmlFor, children, hint }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-700">{label}</label>
      {children}
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  )
}

function Select(props) {
  return (
    <select
      {...props}
      className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition focus:border-brand-500 focus:ring-2 focus:ring-brand-200 disabled:bg-slate-50"
    />
  )
}

export function StudentsBulkImportPage() {
  const { user, tenantContext } = useAuth()
  const isPlatformUser = user?.role?.scope === 'platform'
  const isSchoolAdmin = user?.role?.code === 'school_admin'
  const hasSchoolContext = Boolean(tenantContext?.school?.id)
  const canUse = (isSchoolAdmin && Boolean(user?.school?.id)) || (isPlatformUser && hasSchoolContext)

  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState('')
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [message, setMessage] = useState('')
  const [sessions, setSessions] = useState([])
  const [classArms, setClassArms] = useState([])
  const [sessionId, setSessionId] = useState('')
  const [classArmId, setClassArmId] = useState('')
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)

  const load = useCallback(async () => {
    if (!canUse) return
    setLoading(true)
    setLoadError('')
    try {
      const [sess, levels, arms] = await Promise.all([
        fetchSessions({ limit: 100 }),
        fetchClassLevels({ limit: 200 }),
        fetchClassArms({ limit: 300 }),
      ])
      const levelMap = new Map(levels.map((l) => [l.id, l]))
      const armsWithLabels = arms.map((a) => {
        const level = levelMap.get(a.class_level_id)
        return { ...a, label: `${level?.name || 'Level'} ${a.name}`, levelName: level?.name || '' }
      })
      setSessions(sess)
      setClassArms(armsWithLabels)
      const activeSession = sess.find((s) => s.is_active) || sess[0]
      setSessionId((cur) => cur || activeSession?.id || '')
    } catch (error) {
      setLoadError(getApiErrorMessage(error, 'Unable to load sessions/classes.'))
    } finally {
      setLoading(false)
    }
  }, [canUse])

  useEffect(() => {
    const t = setTimeout(() => { void load() }, 0)
    return () => clearTimeout(t)
  }, [load])

  const selectedClass = useMemo(() => classArms.find((a) => a.id === classArmId) || null, [classArms, classArmId])

  async function onDownloadTemplate() {
    setBusy('template'); setActionError('')
    try {
      const blob = await downloadStudentBulkImportTemplate()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'student_bulk_import_template.csv'
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch (error) {
      setActionError(getApiErrorMessage(error, 'Unable to download template.'))
    } finally {
      setBusy('')
    }
  }

  function buildFormData() {
    const fd = new FormData()
    fd.append('session_id', sessionId)
    fd.append('class_arm_id', classArmId)
    if (file) fd.append('file', file)
    return fd
  }

  async function onPreview(e) {
    e.preventDefault()
    if (!file || !sessionId || !classArmId) return
    setBusy('preview'); setActionError(''); setMessage(''); setPreview(null)
    try {
      const result = await previewStudentBulkImport(buildFormData())
      setPreview(result)
      if (result.invalid_rows > 0) {
        setActionError(`Found ${result.invalid_rows} invalid row(s). Correct the CSV and upload again before importing.`)
      } else {
        setMessage(`Preview ready: ${result.valid_rows} valid row(s) for ${result.destination_class}.`)
      }
    } catch (error) {
      const detail = error?.response?.data?.detail
      if (detail && typeof detail === 'object' && Array.isArray(detail.errors)) {
        setPreview({ destination_class: selectedClass?.label || '-', destination_session: sessions.find(s=>s.id===sessionId)?.name || '-', total_rows: detail.errors.length, valid_rows: 0, invalid_rows: detail.errors.length, errors: detail.errors, rows: [] })
        setActionError(typeof detail.message === 'string' ? detail.message : getApiErrorMessage(error, 'Unable to preview CSV.'))
      } else {
        setActionError(getApiErrorMessage(error, 'Unable to preview CSV.'))
      }
    } finally {
      setBusy('')
    }
  }

  async function onImport() {
    if (!preview || preview.invalid_rows > 0 || !file) return
    const ok = window.confirm(`Import ${preview.valid_rows} student(s) into ${preview.destination_class}? This will create student and enrollment records.`)
    if (!ok) return
    setBusy('import'); setActionError(''); setMessage('')
    try {
      const result = await importStudentBulkImport(buildFormData())
      setMessage(`Imported ${result.created_count} student(s) into ${result.destination_class} (${result.destination_session}).`)
      setPreview(null)
      setFile(null)
    } catch (error) {
      const detail = error?.response?.data?.detail
      if (detail && typeof detail === 'object' && Array.isArray(detail.errors)) {
        setPreview((p) => ({ ...(p || {}), invalid_rows: detail.errors.length, valid_rows: 0, errors: detail.errors, rows: [] }))
        setActionError(typeof detail.message === 'string' ? detail.message : getApiErrorMessage(error, 'Bulk import failed. No records were created.'))
      } else {
        setActionError(getApiErrorMessage(error, 'Bulk import failed. No records were created.'))
      }
    } finally {
      setBusy('')
    }
  }

  if (!canUse) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Students" title="Bulk add students" description="Import multiple students from CSV." />
        <Card className="p-6"><EmptyState icon={Upload} title="School admin access required" description="Only authorized school admins can bulk import students in their school context." /></Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Students"
        title="Bulk add students"
        description="Upload a CSV to register multiple students into one class. Rows are validated before any records are created."
        actions={<Link to="/modules/students" className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"><ArrowLeft className="h-4 w-4" />Back to students</Link>}
      />

      {actionError ? <ErrorState title="Import issue" description={actionError} /> : null}
      {message ? <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">{message}</div> : null}

      {loading ? <div className="flex justify-center py-12"><Spinner label="Loading" /></div> : loadError ? <ErrorState title="Unable to load" description={loadError} onRetry={load} /> : (
        <>
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" onClick={onDownloadTemplate} disabled={busy === 'template'}><Download className="h-4 w-4" />Download CSV template</Button>
            </div>
            <p className="text-sm text-slate-600">Use the template headers. The example row is fictional; remove it before uploading. Admission numbers are preserved as text, including leading zeros.</p>

            <form className="grid gap-4 sm:grid-cols-2" onSubmit={onPreview}>
              <Field label="Academic session" htmlFor="bulk-session"><Select id="bulk-session" value={sessionId} onChange={(e)=>{ setSessionId(e.target.value); setPreview(null) }} required><option value="">Select session</option>{sessions.map((s)=><option key={s.id} value={s.id}>{s.name}{s.is_active ? ' (active)' : ''}</option>)}</Select></Field>
              <Field label="Destination class" htmlFor="bulk-class"><Select id="bulk-class" value={classArmId} onChange={(e)=>{ setClassArmId(e.target.value); setPreview(null) }} required><option value="">Select class</option>{classArms.map((a)=><option key={a.id} value={a.id}>{a.label}</option>)}</Select></Field>
              <div className="sm:col-span-2">
                <Field label="CSV file" htmlFor="bulk-file" hint="Required columns: admission_number, first_name, last_name, gender. Optional: middle_name, date_of_birth, email, phone, address, admission_date, status.">
                  <input id="bulk-file" type="file" accept=".csv,text/csv" className="mt-1.5 block w-full text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-brand-700 hover:file:bg-brand-100" onChange={(e)=>{ setFile(e.target.files?.[0] || null); setPreview(null); setActionError(''); setMessage('') }} required />
                </Field>
              </div>
              <div className="sm:col-span-2 flex flex-wrap gap-2">
                <Button type="submit" disabled={busy === 'preview' || !file || !sessionId || !classArmId}><FileUp className="h-4 w-4" />Preview import</Button>
                <Button type="button" variant="secondary" onClick={onImport} disabled={busy === 'import' || !preview || preview.invalid_rows > 0 || preview.valid_rows === 0}><Upload className="h-4 w-4" />Confirm import</Button>
              </div>
            </form>
          </Card>

          {preview ? (
            <Card className="p-5 space-y-4">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Preview</h2>
                <p className="text-sm text-slate-600">Destination: {preview.destination_class} A? Session: {preview.destination_session}. Valid: {preview.valid_rows}. Invalid: {preview.invalid_rows}. Total rows: {preview.total_rows}.</p>
              </div>

              {preview.errors?.length ? (
                <div className="rounded-lg border border-red-200 bg-red-50 p-3">
                  <p className="text-sm font-medium text-red-800">Row errors</p>
                  <ul className="mt-2 space-y-1 text-sm text-red-700">
                    {preview.errors.map((err) => (
                      <li key={`${err.row_number}-${err.admission_number || 'row'}`}>Row {err.row_number}{err.admission_number ? ` (${err.admission_number})` : ''}: {err.errors.join(' ')}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {preview.rows?.length ? (
                <div className="overflow-auto rounded-lg border border-slate-200">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead className="bg-slate-50 text-left text-slate-600"><tr><th className="px-3 py-2">Row</th><th className="px-3 py-2">Admission no.</th><th className="px-3 py-2">First name</th><th className="px-3 py-2">Last name</th><th className="px-3 py-2">Gender</th><th className="px-3 py-2">Status</th></tr></thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {preview.rows.map((r) => (
                        <tr key={r.row_number}><td className="px-3 py-2">{r.row_number}</td><td className="px-3 py-2 font-mono">{r.admission_number}</td><td className="px-3 py-2">{r.first_name}</td><td className="px-3 py-2">{r.last_name}</td><td className="px-3 py-2">{r.gender}</td><td className="px-3 py-2">{r.status}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </Card>
          ) : null}
        </>
      )}
    </div>
  )
}
