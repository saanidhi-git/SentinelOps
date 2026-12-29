"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { Problem } from "@/components/Problem";
import { call, messageOf } from "@/lib/api";
import type { Incident } from "@/lib/types";

export function NewIncident() {
  const router = useRouter();
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    try {
      const body = { ...fields, source: "dashboard" };
      const incident = await call<Incident>("incidents/webhook", "POST", body);
      router.push(`/incidents/${incident.id}`);
    } catch (problem) {
      setError(messageOf(problem));
      setBusy(false);
    }
  }

  return (
    <details className="card">
      <summary>Report an incident</summary>
      <form onSubmit={create} className="stack">
        <label>
          What is wrong?
          <input name="title" maxLength={300} required />
        </label>
        <div className="columns">
          <label>
            Service
            <input name="service" maxLength={200} placeholder="payment-api" required />
          </label>
          <label>
            Severity
            <select name="severity" defaultValue="high">
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </label>
        </div>
        <label>
          Details (optional)
          <textarea name="summary" rows={3} maxLength={10000} />
        </label>
        <Problem message={error} />
        <button type="submit" disabled={busy}>
          Report
        </button>
      </form>
    </details>
  );
}
