"use client";

import { useCallback, useEffect, useState } from "react";
import { API, Job, TailorResult, doNotApply, listJobs, tailorAdhoc, tailorJob } from "./api";

type RowState = { status: string; result?: TailorResult; error?: string };

function statusOf(job: Job, s?: RowState): string {
  if (s) return s.status;
  const t = job.tailored.toLowerCase();
  if (t === "done") return "done";
  if (t === "closed") return "closed";
  if (t.startsWith("warned")) return "warned";
  return "new";
}

export default function Home() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [todayOnly, setTodayOnly] = useState(true);
  const [state, setState] = useState<Record<number, RowState>>({});
  const [selected, setSelected] = useState<number | null>(null);
  const [pasted, setPasted] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [adhocCompany, setAdhocCompany] = useState("");
  const [adhoc, setAdhoc] = useState<RowState | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setJobs(await listJobs(todayOnly));
      setState({});
      setSelected(null);
    } catch (e) {
      setError(`Could not load the job sheet: ${(e as Error).message}`);
    } finally {
      setLoading(false);
    }
  }, [todayOnly]);

  useEffect(() => { load(); }, [load]);

  const run = async (job: Job, jd?: string, force = false) => {
    setState((s) => ({ ...s, [job.row]: { status: "working" } }));
    try {
      const result = await tailorJob(job.row, jd, force);
      setState((s) => ({ ...s, [job.row]: { status: result.status, result } }));
    } catch (e) {
      setState((s) => ({ ...s, [job.row]: { status: "new", error: (e as Error).message } }));
    }
  };

  const runAll = async () => {
    for (const job of jobs) {
      const st = statusOf(job, state[job.row]);
      if (st === "new") await run(job); // one at a time, so the sheet updates stay in order
    }
  };

  const block = async (job: Job) => {
    try {
      const r = await doNotApply(job.row, job.link);
      alert(`${r.company} ${r.added ? "added to" : "was already on"} the Do Not Apply list, and the row was removed.`);
      await load(); // row numbers shift after a delete
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const runAdhoc = async () => {
    setAdhoc({ status: "working" });
    try {
      const result = await tailorAdhoc(adhocCompany, pasted);
      setAdhoc({ status: result.status, result });
    } catch (e) {
      setAdhoc({ status: "new", error: (e as Error).message });
    }
  };

  const job = jobs.find((j) => j.row === selected) ?? null;
  const detail: RowState | null = job ? state[job.row] ?? null : adhoc;

  return (
    <main>
      <h1>Resume Tailor</h1>
      <p className="sub">Reads your job sheet, screens each posting, and tailors your master resume with Claude.</p>

      <div className="toolbar">
        <button onClick={load} disabled={loading}>{loading ? "Loading…" : "Refresh"}</button>
        <label><input type="checkbox" checked={todayOnly} onChange={(e) => setTodayOnly(e.target.checked)} /> Today only</label>
        <button className="primary" onClick={runAll} disabled={!jobs.length}>Tailor all new</button>
        <button onClick={() => setSelected(null)}>Paste a JD</button>
        {error && <span className="error">{error}</span>}
      </div>

      <div className="layout">
        <table>
          <thead>
            <tr><th>Row</th><th>Company</th><th>Status</th><th></th></tr>
          </thead>
          <tbody>
            {jobs.map((j) => {
              const s = state[j.row];
              const st = statusOf(j, s);
              return (
                <tr key={j.row} className={selected === j.row ? "selected" : ""} onClick={() => setSelected(j.row)}>
                  <td>{j.row}</td>
                  <td>
                    <strong>{j.company || "—"}</strong><br />
                    <a href={j.link} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>{j.link.slice(0, 70)}</a>
                    {s?.error && <div className="error">{s.error}</div>}
                  </td>
                  <td><span className={`badge ${st}`}>{st === "needs_jd" ? "paste JD" : st}</span></td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {st === "new" && <button onClick={() => run(j)}>Tailor</button>}
                    {st === "warned" && <button className="danger" onClick={() => block(j)}>Do not apply</button>}
                  </td>
                </tr>
              );
            })}
            {!jobs.length && !loading && <tr><td colSpan={4} className="muted">No jobs to tailor.</td></tr>}
          </tbody>
        </table>

        <div className="panel">
          {job ? (
            <h2>{job.company} <span className="muted">· row {job.row}</span></h2>
          ) : (
            <>
              <h2>Tailor from a pasted JD</h2>
              <input placeholder="Company" value={adhocCompany} onChange={(e) => setAdhocCompany(e.target.value)}
                     style={{ width: "100%", marginBottom: 8, padding: 6 }} />
            </>
          )}

          {(!job || detail?.status === "needs_jd" || detail?.status === "warned") && (
            <>
              {detail?.status === "needs_jd" && <p className="error">{detail.result?.message}</p>}
              {(!job || detail?.status === "needs_jd") && (
                <>
                  <textarea placeholder="Paste the job description here" value={pasted} onChange={(e) => setPasted(e.target.value)} />
                  <button className="primary" disabled={!pasted.trim() || (!job && !adhocCompany.trim())}
                          onClick={() => (job ? run(job, pasted) : runAdhoc())}>Tailor with this JD</button>
                </>
              )}
            </>
          )}

          {detail?.status === "working" && <p className="muted">Working… fetching, screening and tailoring take about a minute.</p>}
          {detail?.error && <p className="error">{detail.error}</p>}

          {detail?.result?.screening && (
            <>
              <h3>Screening</h3>
              <p>{detail.result.screening.title} · {detail.result.screening.location}</p>
              <p className="muted">{detail.result.message}</p>
              {detail.result.screening.flags.length > 0 && (
                <ul className="flags">
                  {detail.result.screening.flags.map((f, i) => <li key={i}><b>{f.type}</b>: “{f.evidence}”</li>)}
                </ul>
              )}
              {job && detail.status === "warned" && (
                <p><button className="danger" onClick={() => block(job)}>Add to Do Not Apply and remove row</button>{" "}
                   <button onClick={() => run(job, undefined, true)}>Tailor anyway</button></p>
              )}
            </>
          )}

          {detail?.result?.resume && (
            <>
              {detail.result.pdf_url && (
                <>
                  <h3>PDF</h3>
                  <p><a href={`${API}${detail.result.pdf_url}`} target="_blank" rel="noreferrer">Download PDF</a></p>
                  <iframe src={`${API}${detail.result.pdf_url}`} title="Tailored resume" />
                </>
              )}
              <h3>ATS alignment</h3>
              <ul>{detail.result.resume.ats_alignment.map((k, i) => <li key={i}><b>{k.keyword}</b> → {k.placed_in}</li>)}</ul>
              <h3>Interview prep</h3>
              <ul>{detail.result.resume.interview_prep.map((t, i) => <li key={i}>{t}</li>)}</ul>
            </>
          )}

          {job && !detail && <p className="muted">Click Tailor to fetch and screen this posting.</p>}
        </div>
      </div>
    </main>
  );
}
