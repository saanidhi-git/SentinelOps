"use client";

import { Badge } from "@/components/Badge";
import { Problem } from "@/components/Problem";
import { call } from "@/lib/api";
import { words } from "@/lib/format";
import type { Accuracy } from "@/lib/types";
import { useData } from "@/lib/useData";

const VERDICTS = ["likely", "possible", "unknown"];
const ASSESSMENTS = ["correct", "wrong", "missed", "unclear"];

export default function AccuracyPage() {
  const { data, error } = useData(() => call<Accuracy>("reviews/accuracy"), () => 60);
  if (!data) return error ? <Problem message={error} /> : <p className="quiet">Loading…</p>;
  const verdicts = VERDICTS.filter((verdict) => data.verdicts[verdict]);
  const actions = Object.entries(data.actions);

  return (
    <>
      <h1>Accuracy</h1>
      <p className="quiet">
        How investigations compare with the reviews people wrote. A handful of reviews says little.
      </p>
      <Problem message={error} />
      <h2>Causes</h2>
      {verdicts.length === 0 ? (
        <p className="quiet">No investigated incident has been reviewed yet.</p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>The investigation said</th>
                {ASSESSMENTS.map((name) => (
                  <th key={name} className="number">
                    {words(name)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {verdicts.map((verdict) => (
                <tr key={verdict}>
                  <td>
                    <Badge value={verdict} />
                  </td>
                  {ASSESSMENTS.map((name) => (
                    <td key={name} className="number">
                      {data.verdicts[verdict]?.[name] ?? 0}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <h2>Actions</h2>
      {actions.length === 0 ? (
        <p className="quiet">No review says yet whether an action helped.</p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Action</th>
                <th className="number">Helped</th>
                <th className="number">Did not help</th>
              </tr>
            </thead>
            <tbody>
              {actions.map(([action, record]) => (
                <tr key={action}>
                  <td>{words(action)}</td>
                  <td className="number">{record.helped}</td>
                  <td className="number">{record.did_not_help}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
