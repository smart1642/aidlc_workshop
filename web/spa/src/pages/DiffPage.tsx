// Screen 3 "개정 비교" (11-web.md 9 #3, WB-11): word diff between two versions of a clause.
// Deleted words are `[-…]` and added words `[+…]` (sign + colour, never colour alone), with the
// `change_class` badge, summary, evidence and match method of `meta.clause_change`.
import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { useAuth } from "../auth/AuthProvider";
import { QueryState, show } from "../components/ListParts";
import { changeClassText, TEXT } from "../messages";
import type { ClauseDiff } from "../types/api_clause_diff";

export function DiffText(props: { diff: ClauseDiff["diff"] }) {
  return (
    <p className="clause-text diff">
      {props.diff.map((piece, i) => {
        if (piece.op === "del") return <del key={i}>{"[-" + piece.text + "]"}</del>;
        if (piece.op === "add") return <ins key={i}>{"[+" + piece.text + "]"}</ins>;
        return <span key={i}>{piece.text}</span>;
      })}
    </p>
  );
}

export function DiffPage() {
  const { api } = useAuth();
  const [params, setParams] = useSearchParams();
  const key = params.get("key") ?? "";
  const from = params.get("from") ?? "";
  const to = params.get("to") ?? "";
  const [draft, setDraft] = useState({ key, from, to });
  const ready = key !== "" && from !== "" && to !== "";
  const query = useQuery({
    queryKey: ["diff", key, from, to],
    queryFn: () => api.clauseDiff(key, from, to),
    enabled: ready,
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    setParams({ key: draft.key.trim(), from: draft.from.trim(), to: draft.to.trim() });
  };
  const change = query.data?.change;
  return (
    <section>
      <h1>개정 비교</h1>
      <form className="filters" onSubmit={submit}>
        <label>
          clause_key{" "}
          <input
            value={draft.key}
            onChange={(e) => setDraft({ ...draft, key: e.target.value })}
            required
          />
        </label>{" "}
        <label>
          앞 판{" "}
          <input
            value={draft.from}
            onChange={(e) => setDraft({ ...draft, from: e.target.value })}
            required
          />
        </label>{" "}
        <label>
          뒤 판{" "}
          <input
            value={draft.to}
            onChange={(e) => setDraft({ ...draft, to: e.target.value })}
            required
          />
        </label>{" "}
        <button type="submit">{TEXT.compare}</button>
      </form>
      {ready && <QueryState pending={query.isPending} error={query.error} />}
      {query.data && (
        <article>
          <h2>
            {query.data.clause_key} ({from} → {to})
          </h2>
          {query.data.from_key !== query.data.clause_key && (
            <p className="muted">앞 판 조항 번호: {query.data.from_key}</p>
          )}
          <ul className="badges">
            <li className="badge">{changeClassText(change?.change_class)}</li>
            {change && <li className="badge">{change.change_type}</li>}
          </ul>
          <DiffText diff={query.data.diff} />
          {change ? (
            <dl className="facts">
              <dt>요약</dt>
              <dd>{show(change.summary)}</dd>
              <dt>근거(앞)</dt>
              <dd>{show(change.evidence_from)}</dd>
              <dt>근거(뒤)</dt>
              <dd>{show(change.evidence_to)}</dd>
              <dt>대응 방법</dt>
              <dd>
                {show(change.match_method)} {change.match_score != null && show(change.match_score)}
              </dd>
              <dt>확신도</dt>
              <dd>{show(change.confidence)}</dd>
            </dl>
          ) : (
            <p className="muted">이 두 판의 변경 기록(clause_change)이 없어요.</p>
          )}
        </article>
      )}
    </section>
  );
}
