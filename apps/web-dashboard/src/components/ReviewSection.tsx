"use client";

import { type FormEvent, useState } from "react";
import { Badge } from "@/components/Badge";
import { useUser } from "@/components/UserProvider";
import { call } from "@/lib/api";
import { words } from "@/lib/format";
import { canEdit } from "@/lib/rights";
import type { Approval, Review, RootCause } from "@/lib/types";

const CAUSES = [
  "change",
  "traffic_rise",
  "cpu",
  "memory",
  "out_of_memory",
  "disk_full",
  "network",
  "connection",
  "timeout",
  "access_denied",
  "other_error",
  "something_else",
  "not_found",
];

interface Props {
  incidentId: string;
  review: Review | null;
  approvals: Approval[];
  suspected?: RootCause;
  busy: boolean;
  act: (work: () => Promise<unknown>) => Promise<void>;
}

export function ReviewSection({ incidentId, review, approvals, suspected, busy, act }: Props) {
  const user = useUser();
  const [editing, setEditing] = useState(review === null);
  const mayEdit = canEdit(user.role);
  const carriedOut = approvals.some(
    (approval) => approval.chosen_option !== null && approval.status !== "failed",
  );

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const helped = form.get("helped");
    const body = {
      cause: form.get("cause"),
      explanation: form.get("explanation"),
      action_helped: helped ? helped === "yes" : null,
    };
    act(() => call(`incidents/${incidentId}/review`, "PUT", body));
  }

  return (
    <section className="card">
      <h2>What really happened</h2>
      {review && !editing && (
        <>
          <p className="lead">
            {words(review.cause)}{" "}
            <Badge value={review.assessment} label={`Investigation: ${words(review.assessment)}`} />
          </p>
          <p>{review.explanation}</p>
          {review.action && review.action_helped !== null && (
            <p>
              {words(review.action)} {review.action_helped ? "helped" : "did not help"}.
            </p>
          )}
        </>
      )}
      {!review && !mayEdit && <p className="quiet">Not reviewed yet.</p>}
      {editing && mayEdit && (
        <form onSubmit={save} className="stack">
          <p className="quiet">
            Your answer helps with future incidents
            {suspected?.cause ? `. The investigation suspected: ${suspected.title.toLowerCase()}` : ""}
            .
          </p>
          <label>
            Real cause
            {/* Nothing is chosen in advance, so nobody confirms the suspicion by accident. */}
            <select name="cause" defaultValue={review?.cause ?? ""} required>
              <option value="" disabled>
                Choose
              </option>
              {CAUSES.map((cause) => (
                <option key={cause} value={cause}>
                  {words(cause)}
                </option>
              ))}
            </select>
          </label>
          <label>
            Explanation
            <textarea
              name="explanation"
              rows={3}
              maxLength={5000}
              defaultValue={review?.explanation}
              required
            />
          </label>
          {carriedOut && (
            <label>
              Did the approved action help?
              <select
                name="helped"
                defaultValue={
                  review?.action_helped == null ? "" : review.action_helped ? "yes" : "no"
                }
              >
                <option value="">Not known</option>
                <option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
            </label>
          )}
          <button type="submit" disabled={busy}>
            Save review
          </button>
        </form>
      )}
      <div className="buttons">
        {review && !editing && mayEdit && (
          <button type="button" className="secondary" onClick={() => setEditing(true)}>
            Change review
          </button>
        )}
        <a href={`/api/backend/incidents/${incidentId}/postmortem`} download="postmortem.md">
          Download postmortem
        </a>
      </div>
    </section>
  );
}
