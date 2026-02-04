const API = typeof window !== "undefined" ? "" : process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const API_PREFIX = typeof window !== "undefined" ? "/api" : (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000");

async function fetchApi<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_PREFIX}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || res.statusText);
  }
  if (res.headers.get("content-type")?.includes("application/json")) return res.json() as Promise<T>;
  return res.text() as Promise<T>;
}

export async function requestMagicLink(email: string) {
  return fetchApi<{ message: string; dev_link?: string }>("/auth/magic-link", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function createSession(data: { title?: string; topic?: string; target_language?: string; focus?: string }) {
  return fetchApi<{ id: string }>("/sessions", { method: "POST", body: JSON.stringify(data) });
}

export async function uploadMedia(sessionId: string, file: File) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_PREFIX}/sessions/${sessionId}/upload`, { method: "POST", body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function setParticipants(sessionId: string, names: string[]) {
  return fetchApi(`/sessions/${sessionId}/participants`, { method: "POST", body: JSON.stringify({ names }) });
}

export async function processSession(sessionId: string) {
  return fetchApi<{ job_id: string; status: string }>(`/sessions/${sessionId}/process`, { method: "POST" });
}

export async function getSession(sessionId: string) {
  return fetchApi<Session>(`/sessions/${sessionId}`);
}

export async function getParticipants(sessionId: string) {
  return fetchApi<Participant[]>(`/sessions/${sessionId}/participants`);
}

export async function getSpeakers(sessionId: string) {
  return fetchApi<DiarizedSpeaker[]>(`/sessions/${sessionId}/speakers`);
}

export async function mapSpeakers(sessionId: string, mappings: { speaker_label: string; participant_id: string }[]) {
  return fetchApi(`/sessions/${sessionId}/speakers/map`, { method: "POST", body: JSON.stringify({ mappings }) });
}

export async function getTeacherReport(sessionId: string) {
  return fetchApi<TeacherReportJson>(`/sessions/${sessionId}/teacher-report`);
}

export async function getSegments(sessionId: string) {
  return fetchApi<Segment[]>(`/sessions/${sessionId}/segments`);
}

export async function getReportByToken(participantId: string, token: string) {
  return fetchApi<{ report: ParticipantReportJson; report_id: string }>(`/reports/${participantId}?token=${encodeURIComponent(token)}`);
}

export async function getShareLink(sessionId: string, participantId: string) {
  return fetchApi<{ url: string; token: string }>(`/sessions/${sessionId}/participants/${participantId}/share-link`);
}

export type Session = {
  id: string;
  created_at: string;
  title: string | null;
  topic: string | null;
  target_language: string | null;
  focus: string | null;
  status: string;
  media_path: string | null;
  media_duration_seconds: number | null;
  error_log: string | null;
};

export type Participant = { id: string; session_id: string; name: string };
export type DiarizedSpeaker = { id: string; session_id: string; label: string; mapped_participant_id: string | null };
export type Segment = { id: string; speaker_label: string; start_ms: number; end_ms: number; transcript: string | null };

export type TeacherReportJson = {
  session_summary: string;
  participation: { student_name: string; talk_time_percent: number; turns: number }[];
  common_issues: { title: string; description: string; activity_suggestion: string }[];
  next_lesson_plan: { title: string; duration_min: number; instructions: string[] }[];
};

export type ParticipantReportJson = {
  student_name: string;
  summary: string;
  strengths: { title: string; evidence: { start_ms: number; end_ms: number; quote: string }[] }[];
  top_improvements: { title: string; why_it_matters: string; examples: { original: string; better: string; start_ms: number; end_ms: number }[] }[];
  practice_plan: { title: string; minutes: number; steps: string[] }[];
  metrics_snapshot: { talk_time_percent: number; turns: number; wpm: number };
};
