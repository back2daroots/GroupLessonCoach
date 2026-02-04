"use client";

import { useState } from "react";
import Link from "next/link";
import { requestMagicLink } from "@/lib/api";

export default function HomePage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [link, setLink] = useState<string | null>(null);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const res = await requestMagicLink(email);
      setSent(true);
      if (res.dev_link) setLink(res.dev_link);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    }
  }

  return (
    <main className="min-h-screen flex flex-col items-center justify-center p-6 bg-slate-50">
      <div className="card max-w-md w-full">
        <h1 className="text-2xl font-bold text-slate-800 mb-2">GroupLessonCoach</h1>
        <p className="text-slate-600 mb-6">Sign in with your email to get started.</p>
        {!sent ? (
          <form onSubmit={handleSubmit} className="space-y-4">
            <input
              type="email"
              placeholder="teacher@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input"
              required
            />
            {error && <p className="text-red-600 text-sm">{error}</p>}
            <button type="submit" className="btn-primary w-full">
              Send magic link
            </button>
          </form>
        ) : (
          <div className="space-y-4">
            <p className="text-green-700">Check your email for a sign-in link.</p>
            {link && (
              <p className="text-sm text-slate-600 break-all">
                Dev link:{" "}
                <a href={link} className="text-sky-600 underline">
                  {link}
                </a>
              </p>
            )}
            <Link href="/sessions/new" className="btn-primary w-full inline-block text-center">
              Continue to new session
            </Link>
          </div>
        )}
        <p className="mt-6 text-center text-sm text-slate-500">
          <Link href="/sessions/new" className="text-sky-600 hover:underline">
            Skip to new session →
          </Link>
        </p>
      </div>
    </main>
  );
}
