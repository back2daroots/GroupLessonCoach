"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { getReportByToken, type ParticipantReportJson } from "@/lib/api";

export default function StudentReportPage() {
  const searchParams = useSearchParams();
  const participantId = searchParams.get("participant_id");
  const token = searchParams.get("token");
  const [report, setReport] = useState<ParticipantReportJson | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token || !participantId) {
      setError("Missing token or participant");
      return;
    }
    getReportByToken(participantId, token)
      .then((r) => setReport(r.report))
      .catch((e) => setError(e instanceof Error ? e.message : "Invalid link"));
  }, [participantId, token]);

  if (error) return <div className="p-6 text-red-600">{error}</div>;
  if (!report) return <div className="p-6">Loading…</div>;

  return (
    <main className="min-h-screen p-6 bg-slate-50">
      <div className="max-w-2xl mx-auto">
        <h1 className="text-2xl font-bold text-slate-800 mb-2">Your lesson feedback</h1>
        <p className="text-slate-600 mb-6">{report.student_name}</p>

        <div className="card mb-6">
          <h2 className="font-semibold text-slate-800 mb-2">Summary</h2>
          <p className="text-slate-700">{report.summary}</p>
        </div>

        {report.strengths.length > 0 && (
          <div className="card mb-6">
            <h2 className="font-semibold text-slate-800 mb-4">Strengths</h2>
            <ul className="space-y-3">
              {report.strengths.map((s, i) => (
                <li key={i}>
                  <strong>{s.title}</strong>
                  {s.evidence.length > 0 && (
                    <p className="text-slate-600 text-sm mt-1 italic">&ldquo;{s.evidence[0].quote}&rdquo;</p>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}

        {report.top_improvements.length > 0 && (
          <div className="card mb-6">
            <h2 className="font-semibold text-slate-800 mb-4">Top improvements</h2>
            <ul className="space-y-4">
              {report.top_improvements.map((imp, i) => (
                <li key={i} className="border-l-4 border-sky-300 pl-4">
                  <strong>{imp.title}</strong>
                  <p className="text-slate-600 text-sm mt-1">{imp.why_it_matters}</p>
                  {imp.examples.length > 0 && (
                    <p className="text-slate-500 text-sm mt-2">
                      Example: &ldquo;{imp.examples[0].original}&rdquo; → &ldquo;{imp.examples[0].better}&rdquo;
                    </p>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}

        {report.practice_plan.length > 0 && (
          <div className="card mb-6">
            <h2 className="font-semibold text-slate-800 mb-4">Practice plan (5–10 min)</h2>
            <ul className="space-y-3">
              {report.practice_plan.map((p, i) => (
                <li key={i}>
                  <strong>{p.title}</strong> — {p.minutes} min
                  <ul className="list-disc list-inside text-slate-600 text-sm mt-1 ml-2">
                    {p.steps.map((step, j) => (
                      <li key={j}>{step}</li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="card">
          <h2 className="font-semibold text-slate-800 mb-2">Metrics</h2>
          <p className="text-slate-600">
            Talk time: {report.metrics_snapshot.talk_time_percent.toFixed(0)}% · Turns: {report.metrics_snapshot.turns} · WPM: {report.metrics_snapshot.wpm.toFixed(0)}
          </p>
        </div>
      </div>
    </main>
  );
}
