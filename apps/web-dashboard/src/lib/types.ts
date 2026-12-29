/** What the API sends. Only the fields the dashboard uses. */

export type Role = "viewer" | "operator" | "admin" | "service";
export type IncidentStatus =
  | "open"
  | "investigating"
  | "awaiting_approval"
  | "resolved"
  | "failed";
export type Severity = "low" | "medium" | "high" | "critical";

export interface User {
  username: string;
  role: Role;
}

export interface Incident {
  id: string;
  title: string;
  summary: string;
  source: string;
  service: string;
  severity: Severity;
  status: IncidentStatus;
  created_at: string;
}

export interface Evidence {
  id: string;
  summary: string;
  strength: number;
}

export interface Candidate {
  kind: string;
  evidence_id: string;
  score: number;
}

export interface RootCause {
  verdict: "likely" | "possible" | "unknown";
  title: string;
  explanation: string;
  confidence: number;
  cause: Candidate | null;
  alternatives: Candidate[];
  doubts: string[];
  llm_explanation: string | null;
}

export interface Option {
  action: { kind: string; title: string; reason: string; parameters: Record<string, string> };
  risk: { level: "low" | "medium" | "high"; score: number; reasons: string[] } | null;
}

export interface PastIncident {
  incident_id: string;
  title: string;
  service: string;
  similarity: number;
  cause: string;
  explanation: string;
  action: string | null;
  action_helped: boolean | null;
}

export interface Steps {
  synthesis?: { quality: "good" | "partial" | "missing"; summary: string; evidence: Evidence[] };
  root_cause?: RootCause;
  remediation?: { options: Option[] };
  memory?: {
    similar: PastIncident[];
    service: { causes: Record<string, number> };
    problems: string[];
  };
  [step: string]: unknown;
}

export interface Investigation {
  id: string;
  status: "queued" | "running" | "completed" | "failed";
  error: string | null;
  created_at: string;
  finished_at: string | null;
  steps?: Steps;
}

export interface Approval {
  id: string;
  incident_id: string;
  options: Option[];
  status: string;
  chosen_option: number | null;
  note: string;
  outcome: string | null;
  expires_at: string;
  decided_at: string | null;
}

export interface Review {
  cause: string;
  explanation: string;
  action: string | null;
  action_helped: boolean | null;
  assessment: string;
}

export interface Accuracy {
  verdicts: Partial<Record<string, Partial<Record<string, number>>>>;
  actions: Record<string, { helped: number; did_not_help: number }>;
}
