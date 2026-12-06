// Screen 8 "패턴 승인 보기" (11-web.md 9.1, WB-14 Q19 part, reviewer+): per source the
// `date_rules` draft, approval state, extraction rate and 3 sample rows. A decision adds one
// `app.pattern_decision` row; an approval also returns the patch (unified diff of
// config/sources.yaml, `approved: false` -> `true`) and a PR body for a person to copy or save
// as `.patch` and open as a PR. The web never writes Git and never applies the patch (D-090).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { PatternDecisionRequest } from "../api/endpoints";
import { useAuth } from "../auth/AuthProvider";
import {
  errorText,
  QueryState,
  saveBlob,
  saveText,
  show,
  type SaveBlob,
} from "../components/ListParts";
import { TEXT } from "../messages";
import type { AdminDateRules } from "../types/api_admin_date_rules";
import type { AdminDateRulesDecision } from "../types/api_admin_date_rules_decision";

type RuleItem = AdminDateRules["items"][number];
export type CopyText = (text: string) => Promise<void>;

function copyToClipboard(text: string): Promise<void> {
  return navigator.clipboard.writeText(text);
}

export function rateText(rate: number | null): string {
  return rate === null ? "-" : (rate * 100).toFixed(1) + "%";
}

function Samples(props: { item: RuleItem }) {
  const samples = props.item.extraction.samples;
  if (samples.length === 0) return <p className="muted small">표본 행이 없어요.</p>;
  return (
    <table className="sub">
      <caption>{props.item.site_code} 표본 행</caption>
      <thead>
        <tr>
          <th scope="col">site_code</th>
          <th scope="col">판</th>
          <th scope="col">제정일</th>
          <th scope="col">시행일</th>
          <th scope="col">개정일</th>
          <th scope="col">근거</th>
          <th scope="col">읽은 글</th>
        </tr>
      </thead>
      <tbody>
        {samples.map((s) => (
          <tr key={s.site_code + s.version_name}>
            <td>{s.site_code}</td>
            <td>{show(s.version_name)}</td>
            <td>{show(s.enacted_date)}</td>
            <td>{show(s.effective_date)}</td>
            <td>{show(s.revised_date)}</td>
            <td>{show(s.date_basis)}</td>
            <td>{show(s.date_snippet)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Result(props: { out: AdminDateRulesDecision; save: SaveBlob; copy: CopyText }) {
  const [note, setNote] = useState("");
  const { out } = props;
  const copy = (text: string) =>
    props.copy(text).then(
      () => setNote(TEXT.copied),
      () => setNote(TEXT.copyFailed),
    );
  if (out.patch === null || out.pr_body === null) {
    return <p role="status">{TEXT.recorded + " " + out.site_code + " · " + out.decision}</p>;
  }
  const patch = out.patch;
  const body = out.pr_body;
  return (
    <section aria-labelledby={"patch-" + out.site_code}>
      <h3 id={"patch-" + out.site_code}>{out.site_code} 패치</h3>
      <p role="status">
        {TEXT.recorded} {note}
      </p>
      <pre aria-label="패치 글">{patch}</pre>
      <button type="button" onClick={() => void copy(patch)}>
        {TEXT.patchCopy}
      </button>{" "}
      <button
        type="button"
        onClick={() =>
          saveText(
            props.save,
            patch,
            "rqa-date-rules-" + out.site_code + "-" + out.rule_hash + ".patch",
            "text/x-diff",
          )
        }
      >
        {TEXT.patchSave}
      </button>
      <pre aria-label="PR 설명 글">{body}</pre>
      <button type="button" onClick={() => void copy(body)}>
        {TEXT.bodyCopy}
      </button>
    </section>
  );
}

function RuleCard(props: { item: RuleItem; save: SaveBlob; copy: CopyText }) {
  const { api } = useAuth();
  const client = useQueryClient();
  const { item } = props;
  const [memo, setMemo] = useState("");
  const [prUrl, setPrUrl] = useState("");
  const mutation = useMutation({
    mutationFn: (body: PatternDecisionRequest) => api.dateRulesDecision(item.site_code, body),
    onSuccess: () => void client.invalidateQueries({ queryKey: ["date-rules"] }),
  });
  const decide = (decision: PatternDecisionRequest["decision"]) => {
    const body: PatternDecisionRequest = { rule_hash: item.rule_hash, decision };
    if (memo.trim()) body.memo = memo.trim();
    if (prUrl.trim()) body.pr_url = prUrl.trim();
    mutation.mutate(body);
  };
  const id = "rules-" + item.site_code;
  return (
    <article className="review" aria-labelledby={id}>
      <h2 id={id}>
        {item.site_code} {item.name && <span className="muted">({item.name})</span>}{" "}
        <span className="badge">{item.approved ? "승인됨" : "초안"}</span>
      </h2>
      <p className="small muted">
        rule_hash {item.rule_hash} · run_id {show(item.run_id)} · 추출률{" "}
        {rateText(item.extraction.rate)} ({item.extraction.n_dated}/{item.extraction.n_rows})
      </p>
      <details>
        <summary>규칙 초안</summary>
        <pre>{JSON.stringify(item.rules, null, 2)}</pre>
      </details>
      <Samples item={item} />
      <div className="decision-box">
        <label>
          메모{" "}
          <textarea
            value={memo}
            maxLength={2000}
            rows={2}
            onChange={(e) => setMemo(e.target.value)}
          />
        </label>
        <label>
          PR 링크{" "}
          <input
            type="url"
            value={prUrl}
            placeholder="https://github.com/…"
            onChange={(e) => setPrUrl(e.target.value)}
          />
        </label>
      </div>
      <div className="actions">
        <button
          type="button"
          disabled={item.approved || mutation.isPending}
          onClick={() => decide("approve")}
        >
          {TEXT.approve}
        </button>{" "}
        <button type="button" disabled={mutation.isPending} onClick={() => decide("reject")}>
          {TEXT.reject}
        </button>{" "}
        <button
          type="button"
          disabled={mutation.isPending || (!memo.trim() && !prUrl.trim())}
          onClick={() => decide("memo")}
        >
          {TEXT.memoOnly}
        </button>
      </div>
      {mutation.isError && <p role="alert">{errorText(mutation.error)}</p>}
      {mutation.data && <Result out={mutation.data} save={props.save} copy={props.copy} />}
    </article>
  );
}

export function DateRulesPage(props: { save?: SaveBlob; copy?: CopyText }) {
  const { api } = useAuth();
  const save = props.save ?? saveBlob;
  const copy = props.copy ?? copyToClipboard;
  const query = useQuery({ queryKey: ["date-rules"], queryFn: () => api.dateRules() });
  return (
    <section>
      <h1>패턴 승인</h1>
      <p className="small muted">{TEXT.patternNote}</p>
      <QueryState pending={query.isPending} error={query.error} />
      {query.data && query.data.items.length === 0 && <p>{TEXT.empty}</p>}
      {query.data?.items.map((item) => (
        <RuleCard key={item.site_code} item={item} save={save} copy={copy} />
      ))}
    </section>
  );
}
