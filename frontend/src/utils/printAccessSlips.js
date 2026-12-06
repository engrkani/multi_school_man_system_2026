export async function printAccessSlips(slips) {
  if (!Array.isArray(slips) || slips.length === 0) {
    return { ok: false, error: "No printable access slips are available." };
  }

  const escapeHtml = (value) =>
    String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const slipHtml = slips
    .map((slip) => {
      const portal = String(slip.portal_url ?? "").trim();
      return `
        <section class="slip">
          <header class="slip-header">
            <p class="school">${escapeHtml(slip.school_name)}</p>
            <p class="portal-title">Student Results Portal</p>
            <p class="meta"><span class="label">Class:</span> <span class="value">${escapeHtml(slip.class_name)}</span></p>
            <p class="meta"><span class="label">Student Name:</span> <span class="value">${escapeHtml(slip.student_name)}</span></p>
          </header>
          <div class="fields">
            <p class="row"><span class="label">Admission Number:</span> <span class="value">${escapeHtml(slip.admission_number)}</span></p>
            <p class="row"><span class="label">Student Access Code:</span> <span class="value code">${escapeHtml(slip.access_id)}</span></p>
            <p class="row"><span class="label">School Code:</span> <span class="value">${escapeHtml(slip.school_code)}</span></p>
            ${portal ? `<p class="row"><span class="label">Portal Address:</span> <span class="value portal">${escapeHtml(portal)}</span></p>` : ""}
          </div>
        </section>`;
    })
    .join("");

  const html = `<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <title>Student Access Slips</title>
    <style>
      @page { size: A4; margin: 10mm; }
      * { box-sizing: border-box; }
      html, body { margin: 0; padding: 0; font-family: Arial, sans-serif; color: #111; background: #fff; }
      .sheet { display: grid; grid-template-columns: 1fr 1fr; gap: 8mm; align-items: stretch; }
      .slip {
        border: 1px dashed #94a3b8;
        padding: 7mm;
        min-height: 54mm;
        break-inside: avoid;
        page-break-inside: avoid;
        display: flex;
        flex-direction: column;
        gap: 3.5mm;
      }
      .slip-header { border-bottom: 1px solid #cbd5e1; padding-bottom: 2.5mm; }
      .school { margin: 0; font-size: 13pt; font-weight: 700; line-height: 1.25; word-break: break-word; }
      .portal-title { margin: 1mm 0 0; font-size: 10pt; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: #334155; }
      .meta, .row { margin: 0; font-size: 10.5pt; line-height: 1.35; word-break: break-word; }
      .meta { margin-top: 1.2mm; }
      .fields { display: flex; flex-direction: column; gap: 2mm; }
      .label { font-weight: 600; }
      .value { font-weight: 400; }
      .code { font-family: "Courier New", monospace; font-size: 12.5pt; font-weight: 700; letter-spacing: 0.03em; }
      .portal { font-size: 9.5pt; word-break: break-all; }
      @media print {
        html, body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
      }
    </style>
  </head>
  <body>
    <main class="sheet">${slipHtml}</main>
  </body>
</html>`;

  const iframe = document.createElement("iframe");
  iframe.setAttribute("title", "Student access slips print");
  iframe.setAttribute("aria-hidden", "true");
  iframe.style.position = "fixed";
  iframe.style.left = "-10000px";
  iframe.style.top = "0";
  iframe.style.width = "1px";
  iframe.style.height = "1px";
  iframe.style.border = "0";
  iframe.style.opacity = "0";
  iframe.style.pointerEvents = "none";
  document.body.appendChild(iframe);

  const cleanup = () => {
    iframe.onload = null;
    try {
      if (iframe.contentWindow) iframe.contentWindow.onafterprint = null;
    } catch {
      // ignore cross-context cleanup errors
    }
    if (iframe.parentNode) iframe.parentNode.removeChild(iframe);
  };

  const waitForLoad = () =>
    new Promise((resolve, reject) => {
      let settled = false;
      const timer = setTimeout(() => {
        if (settled) return;
        settled = true;
        reject(new Error("The print preview did not finish loading. Please try again."));
      }, 5000);
      iframe.onload = () => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        resolve();
      };
      iframe.onerror = () => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        reject(new Error("Unable to prepare the print document. Please try again."));
      };
    });

  try {
    const loaded = waitForLoad();
    iframe.srcdoc = html;
    await loaded;

    const win = iframe.contentWindow;
    const doc = iframe.contentDocument || win?.document;
    if (!win || !doc) {
      cleanup();
      return { ok: false, error: "Unable to open the print document. Please try again." };
    }

    if (doc.fonts?.ready) {
      try {
        await Promise.race([doc.fonts.ready, new Promise((r) => setTimeout(r, 500))]);
      } catch {
        // continue with system fonts
      }
    }

    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));

    let printed = false;
    const done = () => {
      if (printed) return;
      printed = true;
      setTimeout(cleanup, 1000);
    };
    try {
      win.onafterprint = done;
    } catch {
      // ignore; fallback cleanup below
    }

    win.focus();
    win.print();
    setTimeout(done, 60000);
    return { ok: true };
  } catch (error) {
    cleanup();
    return {
      ok: false,
      error:
        error instanceof Error && error.message
          ? error.message
          : "Unable to open the print dialog. Please allow printing and try again.",
    };
  }
}
