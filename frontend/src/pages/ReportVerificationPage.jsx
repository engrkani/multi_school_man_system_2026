import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'

import { fetchReportVerification } from '../services/reportVerificationService'
import { getApiErrorMessage } from '../utils/apiError'

const statusClass = {
  recorded: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  not_recorded: 'bg-amber-50 text-amber-700 ring-amber-200',
  unavailable: 'bg-slate-100 text-slate-600 ring-slate-200',
}

export function ReportVerificationPage() {
  const { reference } = useParams()
  const [verification, setVerification] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    fetchReportVerification(reference)
      .then((data) => {
        if (active) setVerification(data)
      })
      .catch((requestError) => {
        if (!active) return
        const detail = getApiErrorMessage(requestError, 'This verification link is not valid.')
        setError(
          requestError?.response?.status === 404
            ? 'This verification link is not valid.'
            : detail,
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [reference])

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-10 text-slate-900">
      <div className="mx-auto max-w-3xl space-y-6">
        <header className="text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-600">
            Report verification
          </p>
          <h1 className="mt-2 text-2xl font-semibold">Signatures and school stamp</h1>
        </header>

        {loading ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
            Checking report verification details…
          </div>
        ) : null}

        {error ? (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-center text-sm text-rose-700" role="alert">
            {error}
          </div>
        ) : null}

        {verification ? (
          <>
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">Report context</h2>
              <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-slate-500">School</dt>
                  <dd className="font-medium">{verification.school_name}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Class</dt>
                  <dd className="font-medium">{verification.class_name}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Term</dt>
                  <dd className="font-medium">{verification.term_name}</dd>
                </div>
                <div>
                  <dt className="text-slate-500">Session</dt>
                  <dd className="font-medium">{verification.session_name}</dd>
                </div>
              </dl>
            </section>

            <section className="space-y-4" aria-label="Approval items">
              {verification.approvals.map((item) => (
                <article
                  key={item.label}
                  className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                >
                  <div className="flex items-center justify-between gap-4">
                    <h3 className="text-sm font-semibold text-slate-900">{item.label}</h3>
                    <span
                      className={`rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${statusClass[item.status] || statusClass.unavailable}`}
                    >
                      {item.detail}
                    </span>
                  </div>
                  {item.image_url ? (
                    <img
                      src={item.image_url}
                      alt={item.label}
                      className="mt-4 max-h-32 max-w-full object-contain"
                    />
                  ) : null}
                </article>
              ))}
            </section>
          </>
        ) : null}
      </div>
    </main>
  )
}
