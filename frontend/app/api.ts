export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Job = { row: number; date: string; company: string; link: string; tailored: string };
export type Flag = { type: string; evidence: string };
export type Screening = { company: string; title: string; location: string; closed: boolean; flags: Flag[] };
export type Role = { company: string; title: string; location: string; dates: string; bullets: string[] };
export type Resume = {
  name: string; headline: string; contact_line: string; summary: string;
  competencies: { category: string; items: string[] }[];
  experience: Role[];
  education: { degree: string; school: string; location: string; dates: string }[];
  certifications: string[];
  ats_alignment: { keyword: string; placed_in: string }[];
  interview_prep: string[];
};
export type TailorResult = {
  status: "done" | "warned" | "closed" | "needs_jd";
  screening: Screening | null; resume: Resume | null; pdf_url: string | null; message: string;
};

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail ?? `HTTP ${r.status}`);
  }
  return r.json();
}

export const listJobs = (todayOnly: boolean) => req<Job[]>(`/api/jobs?today_only=${todayOnly}`);
export const tailorJob = (row: number, jd_text?: string, force = false) =>
  req<TailorResult>(`/api/jobs/${row}/tailor`, { method: "POST", body: JSON.stringify({ jd_text: jd_text || null, force }) });
export const tailorAdhoc = (company: string, jd_text: string) =>
  req<TailorResult>(`/api/tailor`, { method: "POST", body: JSON.stringify({ company, jd_text }) });
export const doNotApply = (row: number, link: string) =>
  req<{ company: string; added: boolean }>(`/api/jobs/${row}/do-not-apply`, { method: "POST", body: JSON.stringify({ link }) });
