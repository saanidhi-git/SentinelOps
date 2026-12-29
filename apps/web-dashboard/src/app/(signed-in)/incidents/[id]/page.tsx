"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { ApprovalCard } from "@/components/ApprovalCard";
import { Badge } from "@/components/Badge";
import { ConfirmButton } from "@/components/ConfirmButton";
import { Findings } from "@/components/Findings";
import { Problem } from "@/components/Problem";
import { ReviewSection } from "@/components/ReviewSection";
import { useUser } from "@/components/UserProvider";
import { ApiError, call, messageOf } from "@/lib/api";
import { ago, words } from "@/lib/format";
import { canEdit } from "@/lib/rights";
import type { Approval, Incident, Investigation, Review } from "@/lib/types";
import { useData } from "@/lib/useData";

interface Everything {
  incident: Incident;
  investigation?: Investigation;
  approvals: Approval[];
  review: Review | null;
}

async function loadAll(id: string): Promise<Everything> {
  const [incident, investigations, approvals] = await Promise.all([
    call<Incident>(`incidents/${id}`),
    call<Investigation[]>(`incidents/${id}/investigations`),
    call<Approval[]>(`incidents/${id}/approvals`),
  ]);
  const newest = investigations[0];
  const [investigation, review] = await Promise.all([
    newest && call<Investigation>(`investigations/${newest.id}`),
    incident.status === "resolved" ? loadReview(id) : null,
  ]);
  return { incident, investigation, approvals, review };
}

async function loadReview(id: string): Promise<Review | null> {
  try {
    return await call<Review>(`incidents/${id}/review`);
  } catch (problem) {
    if (problem instanceof ApiError && problem.status === 404) return null;
    throw problem;
  }
}

function isRunning(investigation?: Investigation): boolean {
  return investigation?.status === "queued" || investigation?.status === "running";
}

export default function IncidentPage() {
  const { id } = useParams<{ id: string }>();
  const user = useUser();
  const { data, error, refresh } = useData(
    () => loadAll(id),
    (loaded) => (isRunning(loaded?.investigation) ? 3 : 15),
  );
  const [problem, setProblem] = useState<string>();
  const [busy, setBusy] = useState(false);

  /** Do something, then show the new state. Even after an error something may have changed. */
  async function act(work: () => Promise<unknown>) {
    setBusy(true);
    setProblem(undefined);
    try {
      await work();
    } catch (failure) {
      setProblem(messageOf(failure));
    }
    await refresh();
    setBusy(false);
  }

  if (!data) return error ? <Problem message={error} /> : <p className="quiet">Loading…</p>;
  const { incident, investigation, approvals, review } = data;
  const running = isRunning(investigation);
  const resolved = incident.status === "resolved";
  const mayEdit = canEdit(user.role);

  return (
    <>
      <div className="title-row">
        <h1>{incident.title}</h1>
        {mayEdit && !resolved && (
          <div className="buttons">
            <button
              type="button"
              disabled={busy || running}
              onClick={() => act(() => call(`incidents/${id}/investigations`, "POST"))}
            >
              {running ? "Investigating…" : investigation ? "Investigate again" : "Investigate"}
            </button>
            {incident.status !== "failed" && (
              <ConfirmButton
                label="Mark as resolved"
                confirmLabel="Yes, it is resolved"
                className="secondary"
                disabled={busy || running}
                onConfirm={() =>
                  act(() => call(`incidents/${id}/status`, "PATCH", { status: "resolved" }))
                }
              />
            )}
          </div>
        )}
      </div>
      <p className="facts">
        <Badge value={incident.status} />
        <Badge value={incident.severity} label={`${words(incident.severity)} severity`} />
        <span>{incident.service}</span>
        <span className="quiet">
          received {ago(incident.created_at)} from {incident.source}
        </span>
      </p>
      {incident.summary && <p className="outside-text">{incident.summary}</p>}
      <Problem message={problem ?? error} />

      {approvals.map((approval) => (
        <ApprovalCard key={approval.id} approval={approval} busy={busy} act={act} />
      ))}
      {investigation ? (
        <Findings investigation={investigation} />
      ) : (
        <p className="quiet">Not investigated yet.</p>
      )}
      {resolved && (
        <ReviewSection
          key={JSON.stringify(review)}
          incidentId={id}
          review={review}
          approvals={approvals}
          suspected={investigation?.steps?.root_cause}
          busy={busy}
          act={act}
        />
      )}
    </>
  );
}
