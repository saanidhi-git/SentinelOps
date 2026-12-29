import { words } from "@/lib/format";

const TONES: Record<string, string> = {
  open: "info",
  investigating: "info",
  running: "info",
  queued: "info",
  sending: "info",
  awaiting_approval: "warning",
  pending: "warning",
  medium: "warning",
  possible: "warning",
  partial: "warning",
  unknown: "warning",
  resolved: "good",
  accepted: "good",
  completed: "good",
  likely: "good",
  low: "good",
  correct: "good",
  failed: "bad",
  high: "bad",
  critical: "bad",
  missing: "bad",
  wrong: "bad",
  missed: "bad",
};

/** The text says everything. The color only helps to find it. */
export function Badge({ value, label }: { value: string; label?: string }) {
  return <span className={`badge ${TONES[value] ?? "neutral"}`}>{label ?? words(value)}</span>;
}
