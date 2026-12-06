import { forwardRef, useCallback, useEffect, useRef, useState } from 'react'

import { FileCheck2, RefreshCw, Save, Settings2, Upload } from 'lucide-react'


import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import {
  fetchSchoolLogo,
  fetchSchoolSettings,
  updateSchoolSettings,
  uploadSchoolLogo,
} from '../services/schoolSettingsService'

import { getApiErrorMessage } from '../utils/apiError'
import { cn } from '../utils/cn'

function Field({ label, htmlFor, children, hint }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-700">{label}</label>
      {children}
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  )
}
const Input = forwardRef(function Input(props, ref) {
  return (
    <input
      {...props}
      ref={ref}
      className={cn(

        'mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-200 disabled:bg-slate-50',
        props.className,
      )}
    />
  )
})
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

function toForm(settings) {
  return {
    result_pass_mark: settings?.result_pass_mark ?? '',
    show_class_position: Boolean(settings?.show_class_position),
    show_subject_position: Boolean(settings?.show_subject_position),
    show_attendance: Boolean(settings?.show_attendance),
    report_card_footer_note: settings?.report_card_footer_note ?? '',
  }
}

export function SchoolSettingsPage() {
  const { user, tenantContext } = useAuth()
  const role = user?.role?.code
  const isPlatformUser = user?.role?.scope === 'platform'
  const hasSchoolContext = Boolean(tenantContext?.school?.id)
  const canManage = role === 'school_admin'

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [settings, setSettings] = useState(null)
  const [form, setForm] = useState(toForm(null))
  const [logoPreview, setLogoPreview] = useState(null)
  const [logoFile, setLogoFile] = useState(null)
  const [logoBusy, setLogoBusy] = useState(false)
  const logoInputRef = useRef(null)

  const loadLogo = useCallback(async (data) => {
    if (!data?.logo_path) {
      setLogoPreview(null)
      return
    }
    try {
      setLogoPreview(await fetchSchoolLogo())
    } catch {
      setLogoPreview(null)
    }
  }, [])

  useEffect(() => () => {
    if (logoPreview && typeof URL.revokeObjectURL === 'function') {
      URL.revokeObjectURL(logoPreview)
    }
  }, [logoPreview])

  const load = useCallback(async () => {

    if (!canManage || (isPlatformUser && !hasSchoolContext)) {
      setLoading(false)
      setError(null)
      setSettings(null)
      return
    }
    setLoading(true)
    setError(null)
    try {
      const data = await fetchSchoolSettings()
      setSettings(data)
      setForm(toForm(data))
      await loadLogo(data)
    } catch (err) {

      setError(getApiErrorMessage(err, 'Unable to load school settings.'))
      setSettings(null)
    } finally {
      setLoading(false)
    }
  }, [canManage, hasSchoolContext, isPlatformUser, loadLogo])


  useEffect(() => {
    queueMicrotask(() => { void load() })
  }, [load])

  async function onSubmit(e) {
    e.preventDefault()
    setBusy(true); setMessage(''); setError(null)
    try {
      const payload = {
        result_pass_mark: form.result_pass_mark,
        show_class_position: form.show_class_position,
        show_subject_position: form.show_subject_position,
        show_attendance: form.show_attendance,
        report_card_footer_note: form.report_card_footer_note.trim() === '' ? null : form.report_card_footer_note,
      }
      const updated = await updateSchoolSettings(payload)
      setSettings(updated)
      setForm(toForm(updated))
      setMessage('School settings saved.')
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to save school settings.'))
    } finally {
      setBusy(false)
    }
  }

  async function onLogoSubmit(e) {
    e.preventDefault()
    if (!logoFile) return
    setLogoBusy(true); setMessage(''); setError(null)
    try {
      const updated = await uploadSchoolLogo(logoFile)
      setSettings(updated)
      setForm(toForm(updated))
      setLogoFile(null)
      if (logoInputRef.current) logoInputRef.current.value = ''
      await loadLogo(updated)
      setMessage('School logo uploaded.')
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to upload school logo.'))
    } finally {
      setLogoBusy(false)
    }
  }

  if (isPlatformUser && !hasSchoolContext) {

    return (
      <div className="space-y-6">
        <PageHeader eyebrow="School settings" title="School settings" description="Configure result and report-card preferences for a school." />
        <Card className="p-6"><p className="text-sm text-slate-700">Select a school context from the top bar to view or update school settings.</p></Card>
      </div>
    )
  }

  if (!canManage) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="School settings" title="School settings" description="Configure result and report-card preferences for a school." />
        <Card className="p-6"><p className="text-sm text-slate-700">Only school administrators can view or update school settings.</p></Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="School settings"
        title="School settings"
        description="Configure pass mark and report-card display preferences for this school."
        actions={<Button variant="secondary" onClick={() => load()} disabled={loading || busy}><RefreshCw className={cn('h-4 w-4', loading ? 'animate-spin' : '')} aria-hidden="true" /> Refresh</Button>}
      />

      {message ? <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{message}</div> : null}
      {error ? <ErrorState title="Settings error" description={error} onRetry={() => load()} /> : null}

      {loading ? (
        <Card className="flex items-center justify-center gap-3 p-10 text-sm text-slate-600"><Spinner /> Loading school settings…</Card>
      ) : settings ? (
        <>
          <Card className="p-5">
            <div className="flex items-start gap-3">
              <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100"><Settings2 className="h-4 w-4" aria-hidden="true" /></div>
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Result and report preferences</h2>
                <p className="mt-0.5 text-sm text-slate-600">These settings affect result calculations and report-card display.</p>
              </div>
            </div>
            <form onSubmit={onSubmit} className="mt-5 space-y-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Result pass mark (%)" htmlFor="pass-mark" hint="Value between 0 and 100.">
                  <Input id="pass-mark" type="number" min="0" max="100" step="0.01" value={form.result_pass_mark} onChange={(e) => setForm((f) => ({ ...f, result_pass_mark: e.target.value }))} required />
                </Field>
              </div>
              <div className="space-y-3">
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input type="checkbox" checked={form.show_class_position} onChange={(e) => setForm((f) => ({ ...f, show_class_position: e.target.checked }))} />
                  Show class position on reports
                </label>
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input type="checkbox" checked={form.show_subject_position} onChange={(e) => setForm((f) => ({ ...f, show_subject_position: e.target.checked }))} />
                  Show subject position on reports
                </label>
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input type="checkbox" checked={form.show_attendance} onChange={(e) => setForm((f) => ({ ...f, show_attendance: e.target.checked }))} />
                  Show attendance on reports
                </label>
              </div>
              <Field label="Report card footer note (optional)" htmlFor="footer-note">
                <Textarea id="footer-note" rows={4} maxLength={2000} value={form.report_card_footer_note} onChange={(e) => setForm((f) => ({ ...f, report_card_footer_note: e.target.value }))} />
              </Field>
              <Button type="submit" disabled={busy}><Save className="h-4 w-4" aria-hidden="true" /> {busy ? 'Saving…' : 'Save settings'}</Button>
            </form>
          </Card>

          <Card className="p-5">
            <div className="flex items-start gap-3">
              <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-100"><FileCheck2 className="h-4 w-4" aria-hidden="true" /></div>
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Branding assets</h2>
                <p className="mt-0.5 text-sm text-slate-600">Upload the school logo used on report cards. Signature and stamp paths remain read-only.</p>
              </div>
            </div>
            <form onSubmit={onLogoSubmit} className="mt-5 space-y-4">
              <Field label="School Logo" htmlFor="school-logo" hint="PNG or JPEG only, up to 2 MB. Upload again to replace the saved logo.">
                <Input
                  id="school-logo"
                  ref={logoInputRef}
                  type="file"
                  accept="image/png,image/jpeg"
                  onChange={(e) => setLogoFile(e.target.files?.[0] ?? null)}
                />
              </Field>
              <div className="flex items-center gap-4">
                {logoPreview ? (
                  <img src={logoPreview} alt="School logo preview" className="h-16 w-16 rounded-lg border border-slate-200 bg-white object-contain p-1" />
                ) : (
                  <div className="flex h-16 w-16 items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 text-xs text-slate-500">No logo</div>
                )}
                <Button type="submit" variant="secondary" disabled={logoBusy || !logoFile}><Upload className="h-4 w-4" aria-hidden="true" /> {logoBusy ? 'Uploading…' : 'Upload logo'}</Button>
              </div>
            </form>
            <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
              <div>
                <dt className="font-medium text-slate-700">Logo path</dt>
                <dd className="mt-1 text-slate-600 break-all">{settings.logo_path || 'Not set'}</dd>
              </div>
              <div>
                <dt className="font-medium text-slate-700">Principal signature path</dt>
                <dd className="mt-1 text-slate-600 break-all">{settings.principal_signature_path || 'Not set'}</dd>
              </div>
              <div>
                <dt className="font-medium text-slate-700">School stamp path</dt>
                <dd className="mt-1 text-slate-600 break-all">{settings.school_stamp_path || 'Not set'}</dd>
              </div>
            </dl>
          </Card>

        </>
      ) : null}
    </div>
  )
}
