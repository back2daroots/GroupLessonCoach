"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { getSession, getParticipants, getSpeakers, getSegments, mapSpeakers, processSession, type Session, type Participant, type DiarizedSpeaker, type Segment } from "@/lib/api";

const API = typeof window !== "undefined" ? "" : process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const MEDIA_PREFIX = typeof window !== "undefined" ? "/api" : (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000");

export default function SessionPage() {
  const params = useParams();
  const router = useRouter();
  const id = params.id as string;
  const [session, setSession] = useState<Session | null>(null);
  const [participants, setParticipants] = useState<Participant[]>([]);
  const [speakers, setSpeakers] = useState<DiarizedSpeaker[]>([]);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const hasExistingMapping = speakers.some((s) => s.mapped_participant_id);
  useEffect(() => {
    if (!hasExistingMapping || speakers.length === 0) return;
    const initial: Record<string, string> = {};
    speakers.forEach((sp) => {
      if (sp.mapped_participant_id) initial[sp.label] = sp.mapped_participant_id;
    });
    setMapping((prev) => (Object.keys(prev).length ? prev : { ...prev, ...initial }));
  }, [hasExistingMapping, speakers]);

  function load() {
    getSession(id).then(setSession).catch(() => setSession(null));
    getParticipants(id).then(setParticipants).catch(() => setParticipants([]));
    getSpeakers(id).then(setSpeakers).catch(() => setSpeakers([]));
    getSegments(id).then(setSegments).catch(() => setSegments([]));
  }

  useEffect(() => {
    load();
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [id]);

  useEffect(() => {
    setLoading(false);
  }, [session]);

  async function handleMapSpeakers() {
    const mappings = Object.entries(mapping).filter(([, pid]) => pid).map(([label, participant_id]) => ({ speaker_label: label, participant_id }));
    if (!mappings.length) {
      setError("Map at least one speaker to a participant");
      return;
    }
    setError("");
    try {
      await mapSpeakers(id, mappings);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  async function handleRegenerate() {
    try {
      await processSession(id);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  if (loading && !session) return <div className="p-6">Loading…</div>;
  if (!session) return <div className="p-6">Session not found.</div>;

  const mediaUrl = `${MEDIA_PREFIX}/sessions/${id}/media`;

  return (
    <main className="min-h-screen p-6 bg-slate-50">
      <div className="max-w-4xl mx-auto">
        <Link href="/sessions/new" className="text-sky-600 hover:underline mb-6 inline-block">← Sessions</Link>
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-bold text-slate-800">{session.title || "Session"} — {session.status}</h1>
          <div className="flex gap-2">
            <Link href={`/sessions/${id}/dashboard`} className="btn-secondary">Dashboard</Link>
            {(session.status === "completed" || session.status === "failed") && (
              <button onClick={handleRegenerate} className="btn-primary">Regenerate feedback</button>
            )}
          </div>
        </div>
        {session.error_log && <div className="card border-amber-200 bg-amber-50 mb-6"><pre className="text-sm text-amber-800">{session.error_log}</pre></div>}

        <div className="card mb-6">
          <h2 className="font-semibold text-slate-800 mb-2">Roster</h2>
          <ul className="list-disc list-inside text-slate-600">
            {participants.map((p) => (
              <li key={p.id}>{p.name}</li>
            ))}
          </ul>
        </div>

        {speakers.length > 0 && (
          <div className="card mb-6">
            <h2 className="font-semibold text-slate-800 mb-4">Speaker mapping</h2>
            <p className="text-slate-600 text-sm mb-4">Map each detected speaker to a participant. Play a short clip to identify who is who.</p>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200">
                  <th className="text-left py-2">Speaker</th>
                  <th className="text-left py-2">Preview</th>
                  <th className="text-left py-2">Map to</th>
                </tr>
              </thead>
              <tbody>
                {speakers.map((sp) => {
                  const firstSegment = segments.find((s) => s.speaker_label === sp.label);
                  const startSec = firstSegment ? firstSegment.start_ms / 1000 : 0;
                  return (
                    <tr key={sp.id} className="border-b border-slate-100">
                      <td className="py-2 font-medium">{sp.label}</td>
                      <td className="py-2">
                        {session.media_path && (
                          <audio controls src={`${mediaUrl}?start=${startSec}`} className="max-w-xs h-8">
                            Your browser does not support audio.
                          </audio>
                        )}
                      </td>
                      <td className="py-2">
                        <select
                          value={mapping[sp.label] ?? ""}
                          onChange={(e) => setMapping((m) => ({ ...m, [sp.label]: e.target.value }))}
                          className="input max-w-[200px]"
                        >
                          <option value="">—</option>
                          {participants.map((p) => (
                            <option key={p.id} value={p.id}>{p.name}</option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {error && <p className="text-red-600 text-sm mt-2">{error}</p>}
            <button onClick={handleMapSpeakers} className="btn-primary mt-4">Save mapping & regenerate reports</button>
          </div>
        )}

        {session.status === "completed" && (
          <div className="card">
            <h2 className="font-semibold text-slate-800 mb-2">Talk time</h2>
            <p className="text-slate-600 text-sm mb-4">Per-participant share (after mapping).</p>
            <div className="space-y-2">
              {participants.map((p) => {
                const mapped = speakers.find((s) => mapping[s.label] === p.id || s.mapped_participant_id === p.id);
                const segs = segments.filter((s) => s.speaker_label === mapped?.label);
                const totalMs = segs.reduce((a, s) => a + (s.end_ms - s.start_ms), 0);
                const pct = session.media_duration_seconds ? (totalMs / 1000 / session.media_duration_seconds) * 100 : 0;
                return (
                  <div key={p.id} className="flex items-center gap-4">
                    <span className="w-24 text-slate-700">{p.name}</span>
                    <div className="flex-1 h-6 bg-slate-200 rounded overflow-hidden">
                      <div className="h-full bg-sky-500 rounded" style={{ width: `${Math.min(100, pct)}%` }} />
                    </div>
                    <span className="text-slate-600 text-sm">{pct.toFixed(0)}%</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </main>
  );
}
