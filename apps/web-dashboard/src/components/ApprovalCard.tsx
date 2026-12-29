"use client";

import { useState } from "react";
import { Badge } from "@/components/Badge";
import { ConfirmButton } from "@/components/ConfirmButton";
import { useUser } from "@/components/UserProvider";
import { call } from "@/lib/api";
import { minutesLeft } from "@/lib/format";
import { canApprove, canEdit } from "@/lib/rights";
import type { Approval } from "@/lib/types";

const RESULTS: Record<string, string> = {
  rejected: "Rejected. Nothing was done.",
  withdrawn: "Withdrawn, because the incident moved on before anyone decided.",
  manual: "Approved. Now a person has to carry it out.",
  sending: "Approved and being sent. If this does not change soon, check the service by hand.",
  accepted: "Approved, and the receiver accepted it. Check whether it helped.",
  failed: "Approved, but not carried out.",
  unknown: "Approved, but the result is unknown. Check the service before trying anything else.",
};

interface Props {
  approval: Approval;
  busy: boolean;
  act: (work: () => Promise<unknown>) => Promise<void>;
}

export function ApprovalCard({ approval, busy, act }: Props) {
  const user = useUser();
  const [note, setNote] = useState("");
  const left = minutesLeft(approval.expires_at);
  const open = approval.status === "pending" && left > 0;

  if (!open) {
    const chosen = approval.chosen_option === null ? null : approval.options[approval.chosen_option];
    const text = RESULTS[approval.status] ?? "Expired before anyone decided. Investigate again.";
    return (
      <section className="card">
        <h2>{(chosen ?? approval.options[0])?.action.title}</h2>
        <p>{text}</p>
        {approval.outcome && <p className="quiet">{approval.outcome}</p>}
        {approval.note && <p className="quiet">Note: {approval.note}</p>}
      </section>
    );
  }

  const decide = (path: string, body: object) =>
    act(() => call(`approvals/${approval.id}/${path}`, "POST", { ...body, note }));

  return (
    <section className="card waiting">
      <h2>Should this be done?</h2>
      <p className="quiet">Nothing happens until someone approves. Expires in {left} min.</p>
      {approval.options.map((option, number) => (
        <div key={option.action.title} className="option">
          <h3>
            {option.action.title}{" "}
            {option.risk && <Badge value={option.risk.level} label={`${option.risk.level} risk`} />}
          </h3>
          <p>{option.action.reason}</p>
          <ul className="quiet">
            {option.risk?.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
          {canApprove(user.role, option) ? (
            <div className="buttons">
              <ConfirmButton
                label="Approve"
                confirmLabel="Yes, do it now"
                disabled={busy}
                onConfirm={() => decide("approve", { option: number })}
              />
            </div>
          ) : (
            <p className="quiet">
              {canEdit(user.role) ? "High risk: an admin has to approve this." : "You can only look."}
            </p>
          )}
        </div>
      ))}
      {canEdit(user.role) && (
        <div className="option">
          <label>
            Note (optional)
            <input value={note} maxLength={500} onChange={(event) => setNote(event.target.value)} />
          </label>
          <button
            type="button"
            className="secondary"
            disabled={busy}
            onClick={() => decide("reject", {})}
          >
            Reject
          </button>
        </div>
      )}
    </section>
  );
}
