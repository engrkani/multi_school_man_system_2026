import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { ErrorState } from "../components/ui/ErrorState";
import { Spinner } from "../components/ui/Spinner";
import { getApiErrorMessage } from "../utils/apiError";
import {
  downloadStudentPortalResult,
  fetchStudentPortalMe,
  fetchStudentPortalResults,
  studentPortalLogout,
} from "../services/studentPortalService";

export function StudentPortalPage() {
  const navigate = useNavigate();
  const [session, setSession] = useState(null);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyKey, setBusyKey] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true); setError("");
      try {
        const me = await fetchStudentPortalMe();
        const data = await fetchStudentPortalResults();
        if (cancelled) return;
        setSession(me);
        setResults(data);
      } catch (err) {
        if (!cancelled) {
          const status = err?.response?.status;
          if (status === 401) { navigate("/student-portal/login", { replace: true }); return; }
          setError(getApiErrorMessage(err, "Unable to load your results."));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => { cancelled = true; };
  }, [navigate]);

  async function onLogout() {
    try { await studentPortalLogout(); } finally { navigate("/student-portal/login", { replace: true }); }
  }

  async function onDownload(item) {
    const key = `${item.enrollment_id}:${item.term_id}`;
    setBusyKey(key); setError("");
    try {
      const { blob, filename } = await downloadStudentPortalResult(item.enrollment_id, item.term_id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to download this result."));
    } finally { setBusyKey(""); }
  }

  if (loading) return <div className="flex min-h-dvh items-center justify-center bg-canvas"><Spinner label="Loading results" /></div>;

  return (
    <div className="min-h-dvh bg-canvas px-4 py-8">
      <div className="mx-auto max-w-5xl space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Student Results Portal</p>
            <h1 className="mt-2 font-display text-2xl font-semibold text-slate-900">{session?.student?.full_name}</h1>
            <p className="mt-1 text-sm text-slate-600">{session?.student?.admission_number} • {session?.school?.name}</p>
          </div>
          <Button variant="secondary" onClick={onLogout}>Sign out</Button>
        </div>
        {error ? <ErrorState title="Portal error" description={error} /> : null}
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900">Published results</h2>
          <p className="mt-1 text-sm text-slate-600">Only fully published term results are available for download.</p>
          <div className="mt-4 space-y-3">
            {results.length === 0 ? (
              <EmptyState title="No results have been published for you yet" description="When your school publishes your term results, they will appear here." />
            ) : results.map((item) => {
              const key = `${item.enrollment_id}:${item.term_id}`;
              return (
                <div key={key} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-4">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{item.academic_session} • {item.term_name}</p>
                    <p className="text-xs text-slate-500">{item.class_name} • {item.subject_count} subject(s)</p>
                  </div>
                  <Button size="sm" onClick={() => onDownload(item)} disabled={busyKey === key}>{busyKey === key ? "Downloading..." : "Download PDF"}</Button>
                </div>
              );
            })}
          </div>
        </Card>
      </div>
    </div>
  );
}
