"use client";

import { type FormEvent, useState } from "react";
import { Problem } from "@/components/Problem";
import { errorFrom, messageOf } from "@/lib/api";

export default function LoginPage() {
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(undefined);
    try {
      const answer = await fetch("/api/session", {
        method: "POST",
        body: JSON.stringify({ username: form.get("username"), password: form.get("password") }),
      });
      if (!answer.ok) throw await errorFrom(answer);
      window.location.assign("/");
    } catch (problem) {
      setError(messageOf(problem));
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <h1>SentinelOps</h1>
      <form method="post" onSubmit={signIn} className="card stack">
        <label>
          Username
          <input name="username" autoComplete="username" required />
        </label>
        <label>
          Password
          <input name="password" type="password" autoComplete="current-password" required />
        </label>
        <Problem message={error} />
        <button type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </main>
  );
}
