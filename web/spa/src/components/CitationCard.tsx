import type { Ref } from "react";
import type { Citation } from "../types/sse_events";
import { TEXT } from "../messages";
import { cardFields, safeHttpsUrl } from "./citation";

export function CitationCard(props: {
  citation: Citation;
  highlighted?: boolean;
  onOpen?: (clauseVerId: string) => void;
  ref?: Ref<HTMLElement>;
}) {
  const { citation: c, highlighted, onOpen, ref } = props;
  const f = cardFields(c);
  const href = safeHttpsUrl(c.source_url);
  const published = c.published_at ? "(공포 " + c.published_at + ")" : "";
  const state = f.current ? "현행" : "과거판" + (f.endDate ? "(~" + f.endDate + ")" : "");
  const parts = [c.agency, f.title, f.number].filter((p) => p);
  return (
    <article
      ref={ref}
      tabIndex={-1}
      id={"citation-" + c.n}
      className={"card" + (highlighted ? " card-highlight" : "")}
      title={c.clause_ver_id}
      aria-label={"인용 " + c.n}
    >
      <p className="card-head">
        <strong>[{c.n}]</strong> {parts.join(" · ")} · {f.start}
        {published} · {state}
      </p>
      {f.badges.length > 0 && (
        <ul className="badges">
          {f.badges.map((b) => (
            <li key={b} className="badge">
              {b}
            </li>
          ))}
        </ul>
      )}
      {c.quote && <blockquote>“{c.quote}”</blockquote>}
      <p className="card-actions">
        {href ? (
          <a href={href} target="_blank" rel="noopener noreferrer">
            출처
          </a>
        ) : (
          <span>{c.source_url}</span>
        )}{" "}
        {onOpen && (
          <button type="button" onClick={() => onOpen(c.clause_ver_id)}>
            {TEXT.original}
          </button>
        )}
      </p>
    </article>
  );
}
