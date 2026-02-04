"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { createSession, uploadMedia, setParticipants, processSession } from "@/lib/api";

export default function NewSessionPage() {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [topic, setTopic] = useState("");
  const [targetLanguage, setTargetLanguage] = useState("");
  const [focus, setFocus] = useState<"fluency" | "accuracy" | "interactions">("fluency");
  const [namesText, setNamesText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [step, setStep] = useState(1);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);

  async function handleCreate() {
    setError("");
    try {
      const s = await createSession({ title: title || undefined, topic: topic || undefined, target_language: targetLanguage || undefined, focus });
      setSessionId(s.id);
      setStep(2);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create session");
    }
  }

  async function handleUpload() {
    if (!sessionId || !file) {
      setError("Select a file first");
      return;
    }
    setError("");
    setUploading(true);
    try {
      await uploadMedia(sessionId, file);
      setStep(3);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleRosterAndProcess() {
    if (!sessionId) return;
    const names = namesText.split(/[\n,]/).map((n) => n.trim()).filter(Boolean);
    if (!names.length) {
      setError("Enter at least one participant name");
      return;
    }
    setError("");
    try {
      await setParticipants(sessionId, names);
      await processSession(sessionId);
      router.push(`/sessions/${sessionId}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  return (
    <main className="min-h-screen p-6 bg-slate-50">
      <div className="max-w-2xl mx-auto">
        <Link href="/" className="text-sky-600 hover:underline mb-6 inline-block">← Back</Link>
        <h1 className="text-2xl font-bold text-slate-800 mb-6">New lesson session</h1>

        {step === 1 && (
          <div className="card space-y-4">
            <label className="block">
              <span className="text-slate-700 font-medium">Title (optional)</span>
              <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} className="input mt-1" placeholder="e.g. Tuesday Group" />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Topic (optional)</span>
              <input type="text" value={topic} onChange={(e) => setTopic(e.target.value)} className="input mt-1" placeholder="e.g. Past tense" />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Target language</span>
              <input type="text" value={targetLanguage} onChange={(e) => setTargetLanguage(e.target.value)} className="input mt-1" placeholder="e.g. en, es" />
            </label>
            <label className="block">
              <span className="text-slate-700 font-medium">Focus</span>
              <select value={focus} onChange={(e) => setFocus(e.target.value as typeof focus)} className="input mt-1">
                <option value="fluency">Fluency</option>
                <option value="accuracy">Accuracy</option>
                <option value="interactions">Interactions</option>
              </select>
            </label>
            {error && <p className="text-red-600 text-sm">{error}</p>}
            <button onClick={handleCreate} className="btn-primary">Create session</button>
          </div>
        )}

        {step === 2 && (
          <div className="card space-y-4">
            <p className="text-slate-600">Session created. Upload your recording (mp3, mp4, m4a, wav, webm).</p>
            <input type="file" accept=".mp3,.mp4,.m4a,.wav,.webm" onChange={(e) => setFile(e.target.files?.[0] || null)} className="input" />
            {error && <p className="text-red-600 text-sm">{error}</p>}
            <button onClick={handleUpload} disabled={!file || uploading} className="btn-primary">
              {uploading ? "Uploading…" : "Upload"}
            </button>
          </div>
        )}

        {step === 3 && (
          <div className="card space-y-4">
            <p className="text-slate-600">Upload complete. Enter participant names (one per line or comma-separated), then start processing.</p>
            <textarea value={namesText} onChange={(e) => setNamesText(e.target.value)} className="input min-h-[120px]" placeholder="Alice\nBob\nCarol" rows={5} />
            {error && <p className="text-red-600 text-sm">{error}</p>}
            <button onClick={handleRosterAndProcess} className="btn-primary">Set roster & generate feedback</button>
          </div>
        )}
      </div>
    </main>
  );
}
