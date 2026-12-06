import { useEffect, useState } from "react";
import { Home } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { BrandLogo } from "../components/BrandLogo";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { buttonStyles } from "../components/ui/buttonStyles";

import { getApiErrorMessage } from "../utils/apiError";
import { fetchStudentPortalMe, studentPortalLogin } from "../services/studentPortalService";

export function StudentPortalLoginPage() {
  const navigate = useNavigate();
  const [schoolCode, setSchoolCode] = useState("");
  const [admissionNumber, setAdmissionNumber] = useState("");
  const [accessId, setAccessId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchStudentPortalMe()
      .then(() => { if (!cancelled) navigate("/student-portal", { replace: true }); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [navigate]);

  async function onSubmit(e) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await studentPortalLogin({
        school_code: schoolCode.trim(),
        admission_number: admissionNumber.trim(),
        access_id: accessId.trim(),
      });
      navigate("/student-portal", { replace: true });
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to sign in."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-dvh items-center justify-center bg-canvas px-4 py-12">
      <div className="w-full max-w-md">
        <div className="mb-6 flex justify-center"><BrandLogo /></div>
        <Card className="p-6 sm:p-8">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Student Results Portal</p>
          <h1 className="mt-2 font-display text-2xl font-semibold tracking-tight text-slate-900">Sign in to view your results</h1>
          <p className="mt-2 text-sm leading-6 text-slate-600">Use your School Code, Admission Number, and Student Access ID issued by your school.</p>
          <form className="mt-6 space-y-4" onSubmit={onSubmit}>
            <div><label htmlFor="sp-school" className="block text-sm font-medium text-slate-700">School Code</label><input id="sp-school" required value={schoolCode} onChange={(e)=>setSchoolCode(e.target.value)} className="mt-1.5 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" /></div>
            <div><label htmlFor="sp-adm" className="block text-sm font-medium text-slate-700">Admission Number</label><input id="sp-adm" required value={admissionNumber} onChange={(e)=>setAdmissionNumber(e.target.value)} className="mt-1.5 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" /></div>
            <div><label htmlFor="sp-access" className="block text-sm font-medium text-slate-700">Student Access ID</label><input id="sp-access" required value={accessId} onChange={(e)=>setAccessId(e.target.value)} className="mt-1.5 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" /></div>
            {error ? <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{error}</div> : null}
            <Button type="submit" className="w-full" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</Button>
          </form>
          <div className="mt-6 flex justify-center border-t border-slate-200 pt-5">
            <Link to="/" className={buttonStyles({ variant: "secondary", size: "sm" })}>
              <Home size={15} aria-hidden="true" />
              Back to home
            </Link>
          </div>
        </Card>

      </div>
    </div>
  );
}
