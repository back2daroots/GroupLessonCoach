"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { getTeacherReport, getSession, getShareLink, getParticipants, type TeacherReportJson, type Session, type Participant } from "@/lib/api";

export default function DashboardPage() {
  const params = useParams();
  const id = params.id as string;
  const [report, setReport] = useState<TeacherReportJson | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [participants, setParticipants] = useState<Participant[]>([]);
  const [shareLinks, setShareLinks] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  useEffect(() => {
    getSession(id).then(setSession).catch(() => setSession(null));
    getParticipants(id).then(setParticipants).catch(() => setParticipants([]));
    getTeacherReport(id).then(setReport).catch((e) => {
      setError(e instanceof Error ? e.message : "Report not ready");
    });
  }, [id]);

  async function copyShareLink(participantId: string) {
    try {
      const { url } = await getShareLink(id, participantId);
      setShareLinks((s) => ({ ...s, [participantId]: url }));
      await navigator.clipboard.writeText(url);
    } catch {}
  }

  if (error && !report) return <div className="p-6 text-red-600">{error}</div>;
  if (!report) return <div className="p-6">Loading dashboard…</div>;

  return (
    <main className="min-h-screen p-6 bg-slate-50">
      <div className="max-w-3xl mx-auto">
        <Link href={`/sessions/${id}`} className="text-sky-600 hover:underline mb-6 inline-block">← Session</Link>
        <h1 className="text-2xl font-bold text-slate-800 mb-6">Teacher dashboard</h1>

        <div className="card mb-6">
          <h2 className="font-semibold text-slate-800 mb-2">Session summary</h2>
          <p className="text-slate-700 whitespace-pre-wrap">{report.session_summary}</p>
        </div>

        <div className="card mb-6">
          <h2 className="font-semibold text-slate-800 mb-4">Participation</h2>
          <div className="space-y-2">
            {report.participation.map((p) => (
              <div key={p.student_name} className="flex items-center gap-4">
                <span className="w-32 text-slate-700">{p.student_name}</span>
                <div className="flex-1 h-6 bg-slate-200 rounded overflow-hidden">
                  <div className="h-full bg-sky-500 rounded" style={{ width: `${Math.min(100, p.talk_time_percent)}%` }} />
                </div>
                <span className="text-slate-600 text-sm">{p.talk_time_percent.toFixed(0)}% · {p.turns} turns</span>
              </div>
            ))}
          </div>
        </div>

        {report.common_issues.length > 0 && (
          <div className="card mb-6">
            <h2 className="font-semibold text-slate-800 mb-4">Common issues</h2>
            <ul className="space-y-4">
              {report.common_issues.map((issue, i) => (
                <li key={i} className="border-l-4 border-amber-300 pl-4">
                  <strong>{issue.title}</strong>
                  <p className="text-slate-600 text-sm mt-1">{issue.description}</p>
                  <p className="text-sky-600 text-sm mt-1">{issue.activity_suggestion}</p>
                </li>
              ))}
            </ul>
          </div>
        )}

        {report.next_lesson_plan.length > 0 && (
          <div className="card mb-6">
            <h2 className="font-semibold text-slate-800 mb-4">Next lesson plan</h2>
            <ul className="space-y-3">
              {report.next_lesson_plan.map((item, i) => (
                <li key={i}>
                  <strong>{item.title}</strong> — {item.duration_min} min
                  <ul className="list-disc list-inside text-slate-600 text-sm mt-1 ml-2">
                    {item.instructions.map((inst, j) => (
                      <li key={j}>{inst}</li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="card">
          <h2 className="font-semibold text-slate-800 mb-2">Share student reports</h2>
          <p className="text-slate-600 text-sm mb-4">Copy link for each student to view their personalized report.</p>
          <ul className="space-y-2">
            {participants.map((p) => (
              <li key={p.id} className="flex items-center gap-2">
                <span className="text-slate-700">{p.name}</span>
                <button type="button" onClick={() => copyShareLink(p.id)} className="btn-secondary text-sm">
                  Copy link
                </button>
                {shareLinks[p.id] && <span className="text-green-600 text-sm">Copied</span>}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </main>
  );
}
