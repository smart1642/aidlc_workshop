import { reasonText, TEXT } from "../messages";
import type { Final } from "../types/sse_events";

export const MAX_CANDIDATES = 3;

export function CannotAnswer(props: { final: Final }) {
  const candidates = (props.final.candidates ?? []).slice(0, MAX_CANDIDATES);
  return (
    <div className="cannot-answer">
      <p>
        <strong>{TEXT.cannotAnswer}</strong> — {reasonText(props.final.cannot_answer_reason)}
      </p>
      {candidates.length > 0 && (
        <ul>
          {candidates.map((c, i) => (
            <li key={(c.clause_ver_id ?? "") + i} title={c.clause_ver_id}>
              {c.title ?? c.clause_ver_id}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
