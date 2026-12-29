"use client";

import Link from "next/link";
import { useState } from "react";
import { Badge } from "@/components/Badge";
import { NewIncident } from "@/components/NewIncident";
import { Problem } from "@/components/Problem";
import { useUser } from "@/components/UserProvider";
import { call } from "@/lib/api";
import { ago, minutesLeft, words } from "@/lib/format";
import { canEdit } from "@/lib/rights";
import type { Approval, Incident, IncidentStatus } from "@/lib/types";
import { useData } from "@/lib/useData";

const STATUSES: IncidentStatus[] = [
  "open",
  "investigating",
  "awaiting_approval",
  "resolved",
  "failed",
];
const PAGE_SIZE = 100;

export default function IncidentsPage() {
  const user = useUser();
  const [status, setStatus] = useState("");
  const load = async () => {
    const filter = status ? `&status=${status}` : "";
    const [incidents, approvals] = await Promise.all([
      call<Incident[]>(`incidents?limit=${PAGE_SIZE}${filter}`),
      call<Approval[]>("approvals"),
    ]);
    return { incidents, approvals };
  };

  return (
    <>
      <div className="title-row">
        <h1>Incidents</h1>
        <label className="inline">
          Status
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All</option>
            {STATUSES.map((name) => (
              <option key={name} value={name}>
                {words(name)}
              </option>
            ))}
          </select>
        </label>
      </div>
      {canEdit(user.role) && <NewIncident />}
      {/* The key starts a fresh list, so rows of another filter are never shown. */}
      <IncidentList key={status} load={load} />
    </>
  );
}

function IncidentList({
  load,
}: {
  load: () => Promise<{ incidents: Incident[]; approvals: Approval[] }>;
}) {
  const { data, error } = useData(load, () => 10);
  return (
    <>
      <Problem message={error} />
      {!data && !error && <p className="quiet">Loading…</p>}
      {data && data.approvals.length > 0 && (
        <section className="card waiting">
          <h2>Waiting for your decision</h2>
          <ul>
            {data.approvals.map((approval) => (
              <li key={approval.id}>
                <Link href={`/incidents/${approval.incident_id}`}>
                  {approval.options[0]?.action.title}
                </Link>{" "}
                <span className="quiet">expires in {minutesLeft(approval.expires_at)} min</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      {data && data.incidents.length === 0 && <p className="quiet">No incidents here.</p>}
      {data && data.incidents.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Incident</th>
                <th>Service</th>
                <th>Severity</th>
                <th>Status</th>
                <th>Received</th>
              </tr>
            </thead>
            <tbody>
              {data.incidents.map((incident) => (
                <tr key={incident.id}>
                  <td>
                    <Link href={`/incidents/${incident.id}`}>{incident.title}</Link>
                  </td>
                  <td>{incident.service}</td>
                  <td>
                    <Badge value={incident.severity} />
                  </td>
                  <td>
                    <Badge value={incident.status} />
                  </td>
                  <td className="quiet">{ago(incident.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data?.incidents.length === PAGE_SIZE && (
        <p className="quiet">Only the newest {PAGE_SIZE} are shown.</p>
      )}
    </>
  );
}
