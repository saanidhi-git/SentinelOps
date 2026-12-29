import Link from "next/link";
import { Badge } from "@/components/Badge";
import { Problem } from "@/components/Problem";
import { percent, words } from "@/lib/format";
import type { Investigation, PastIncident } from "@/lib/types";

const QUALITY = {
  good: "Every source answered.",
  partial: "Some sources failed or had no data.",
  missing: "No source could be checked, so this says very little.",
};

export function Findings({ investigation }: { investigation: Investigation }) {
  const { synthesis, root_cause: cause, remediation, memory } = investigation.steps ?? {};
  const running = investigation.status === "queued" || investigation.status === "running";
  const manual = remediation?.options.filter((option) => option.risk === null) ?? [];
  const evidence = new Map(synthesis?.evidence.map((item) => [item.id, item.summary]));

  return (
    <>
      {running && (
        <p className="quiet" role="status">
          Investigating. Finished steps:{" "}
          {Object.keys(investigation.steps ?? {}).map(words).join(", ") || "none yet"}
        </p>
      )}
      {investigation.status === "failed" && (
        <Problem message={`The investigation failed: ${investigation.error}`} />
      )}
      {cause && (
        <section className="card">
          <h2>
            Probable cause <Badge value={cause.verdict} />
          </h2>
          <p className="lead">{cause.title}</p>
          <p>{cause.explanation}</p>
          {cause.llm_explanation && <p>AI explanation: {cause.llm_explanation}</p>}
          {cause.cause && (
            <p className="quiet">
              Score {percent(cause.confidence)}. This is not a measured probability.
            </p>
          )}
          {cause.doubts.length > 0 && (
            <>
              <h3>Doubts</h3>
              <ul>
                {cause.doubts.map((doubt) => (
                  <li key={doubt}>{doubt}</li>
                ))}
              </ul>
            </>
          )}
          {cause.alternatives.length > 0 && (
            <>
              <h3>Other possible causes</h3>
              <ul>
                {cause.alternatives.map((other) => (
                  <li key={other.evidence_id}>
                    {words(other.kind)} ({percent(other.score)}): {evidence.get(other.evidence_id)}
                  </li>
                ))}
              </ul>
            </>
          )}
          {manual.length > 0 && (
            <>
              <h3>What to do by hand</h3>
              <ul>
                {manual.map((option) => (
                  <li key={option.action.title}>{option.action.title}</li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}
      {synthesis && (
        <section className="card">
          <h2>
            Evidence <Badge value={synthesis.quality} />
          </h2>
          <p className="quiet">{QUALITY[synthesis.quality]}</p>
          <p>{synthesis.summary}</p>
          <ul className="evidence">
            {synthesis.evidence.map((item) => (
              <li key={item.id}>
                <meter value={item.strength} aria-label={`Strength ${percent(item.strength)}`} />
                <span>{item.summary}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      {memory && (
        <section className="card">
          <h2>Similar past incidents</h2>
          {memory.problems.map((problem) => (
            <Problem key={problem} message={problem} />
          ))}
          {memory.similar.length === 0 && memory.problems.length === 0 && (
            <p className="quiet">None among the reviewed incidents.</p>
          )}
          <ul>
            {memory.similar.map((past) => (
              <li key={past.incident_id}>
                <Link href={`/incidents/${past.incident_id}`}>{past.title}</Link>{" "}
                <span className="quiet">
                  {past.service}, {percent(past.similarity)} similar
                </span>
                <br />
                Real cause: {words(past.cause)}. {past.explanation} {resultOf(past)}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

function resultOf(past: PastIncident): string {
  if (!past.action || past.action_helped === null) return "";
  return `${words(past.action)} ${past.action_helped ? "helped" : "did not help"}.`;
}
