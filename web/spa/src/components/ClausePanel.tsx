// "원문" side panel: `GET /api/clauses?ver=` (11-web.md 2.2). `text` first; only clauses with a
// table also draw `text_html` through the table allowlist.
import { useQuery } from "@tanstack/react-query";
import { ApiError } from "../api/client";
import type { Endpoints } from "../api/endpoints";
import { TEXT } from "../messages";
import { SafeHtmlTable } from "./SafeHtmlTable";

export function ClausePanel(props: { ver: string; api: Endpoints; onClose: () => void }) {
  const query = useQuery({
    queryKey: ["clause", props.ver],
    queryFn: () => props.api.clause(props.ver),
    retry: false,
  });
  return (
    <aside className="panel" aria-label="조항 원문">
      <header className="panel-head">
        <h2>{TEXT.original}</h2>
        <button type="button" onClick={props.onClose}>
          {TEXT.close}
        </button>
      </header>
      <p className="muted">{props.ver}</p>
      {query.isPending && <p role="status">{TEXT.checking}</p>}
      {query.isError && (
        <p role="alert">
          {query.error instanceof ApiError ? query.error.message : TEXT.genericError}
        </p>
      )}
      {query.data && (
        <>
          <p className="clause-text">{query.data.text}</p>
          {query.data.text_html && <SafeHtmlTable html={query.data.text_html} />}
        </>
      )}
    </aside>
  );
}
