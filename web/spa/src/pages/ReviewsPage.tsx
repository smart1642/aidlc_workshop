// Screen 4 "검토함" (11-web.md 9 #4, WB-12, reviewer+): review items by `kind` and state;
// approve / reject / memo only adds a `review.decision` row. Keyboard: `j`/`k` move, `a`
// approves, `r` rejects the current item (outside text fields); every button also works with
// Tab + Enter. TBox · topics changes go through a Git PR whose link is attached to the decision.
// The reprocess / invalidate manifest is a JSON draft the person runs with the CLI (no API,
// execution button is R19).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { DecisionRequest } from "../api/endpoints";
import { useAuth } from "../auth/AuthProvider";
import {
  errorText,
  kstDate,
  Pager,
  QueryState,
  saveBlob,
  saveText,
  show,
  type SaveBlob,
} from "../components/ListParts";
import { TEXT } from "../messages";
import type { Reviews } from "../types/api_reviews";

export type ReviewItem = Reviews["items"][number];

/** `04-data-model.md` 4.3; unknown kinds from the API are listed too (D-074). */
export const KINDS = [
  "parse_below",
  "rules_mismatch",
  "format_changed",
  "table_mismatch",
  "effective_parse_fail",
  "collection_basis",
  "tbox_violation",
  "window_conflict",
  "same_label_changed",
  "hub_mapping_missing",
  "ocr_low_conf",
  "guardrails",
  "about_rejected",
  "change_low_conf",
  "impact",
  "revision",
] as const;

/** Kinds whose fix is a Git PR (TBox / topics), so the decision carries the PR link. */
export function needsPr(kind: string): boolean {
  return kind === "tbox_violation" || kind.includes("topic");
}

export type ManifestAction = "reprocess" | "invalidate";

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

/** Source of an item: the clause key head (`SRC/DOC/…`), else `payload.source`. */
export function sourceOf(item: ReviewItem): string {
  const head = (item.target.clause_ver_id ?? "").split("/")[0] ?? "";
  if (head) return head;
  return text((item.payload as Record<string, unknown> | undefined)?.source);
}

/** Manifest draft (contracts/manifest.schema.json): `s3_key` · `file_sha` from the payload when
 * the item has them, else empty for the person to fill before running it. */
export function manifestDraft(items: ReviewItem[], action: ManifestAction, now: Date) {
  const day = kstDate(now);
  return {
    schema_version: "1.1",
    run_id: "manual-" + day,
    trigger: "reprocess",
    created_at: now.toISOString().replace(/\.\d{3}Z$/, "Z"),
    items: items.map((item) => {
      const payload = (item.payload ?? {}) as Record<string, unknown>;
      const row: Record<string, unknown> = {
        source: sourceOf(item),
        doc_id: item.target.doc_id ?? "",
        action: action === "invalidate" ? "invalidate" : "ingest",
        s3_key: text(payload.s3_key),
        file_sha: text(payload.file_sha),
        reason: "review " + item.id + " (" + item.kind + ")",
      };
      if (action === "reprocess") row.force_reprocess = true;
      if (item.target.version_id) row.version_id = item.target.version_id;
      return row;
    }),
  };
}

function isTyping(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (!el || typeof el.tagName !== "string") return false;
  return ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) || el.isContentEditable;
}

export function ReviewsPage(props: { save?: SaveBlob; now?: () => Date }) {
  const { api } = useAuth();
  const client = useQueryClient();
  const save = props.save ?? saveBlob;
  const now = props.now ?? (() => new Date());
  const [kind, setKind] = useState("");
  const [state, setState] = useState("open");
  const [cursor, setCursor] = useState<string | null>(null);
  const [current, setCurrent] = useState(0);
  const [memo, setMemo] = useState("");
  const [prUrl, setPrUrl] = useState("");
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [action, setAction] = useState<ManifestAction>("reprocess");
  const [message, setMessage] = useState("");

  const query = useQuery({
    queryKey: ["reviews", kind, state, cursor],
    queryFn: () => api.reviews({ kind, state, cursor }),
  });
  const items = query.data?.items ?? [];

  const mutation = useMutation({
    mutationFn: (args: { id: string; body: DecisionRequest }) => api.decide(args.id, args.body),
    onSuccess: (out) => {
      setMessage(TEXT.recorded + " " + out.item_id + " · " + out.decision);
      setMemo("");
      setPrUrl("");
      void client.invalidateQueries({ queryKey: ["reviews"] });
    },
    onError: (e) => setMessage(errorText(e)),
  });

  const decide = (item: ReviewItem | undefined, decision: DecisionRequest["decision"]) => {
    if (!item || mutation.isPending) return;
    const body: DecisionRequest = { decision };
    if (memo.trim()) body.memo = memo.trim();
    if (prUrl.trim()) body.pr_url = prUrl.trim();
    mutation.mutate({ id: item.id, body });
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey || e.ctrlKey || e.metaKey || isTyping(e.target)) return;
      if (e.key === "j") setCurrent((i) => Math.min(i + 1, Math.max(items.length - 1, 0)));
      else if (e.key === "k") setCurrent((i) => Math.max(i - 1, 0));
      else if (e.key === "a") decide(items[current], "approve");
      else if (e.key === "r") decide(items[current], "reject");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const toggle = (id: string) => {
    const next = new Set(picked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setPicked(next);
  };

  const makeManifest = () => {
    const chosen = items.filter((i) => picked.has(i.id));
    const draft = manifestDraft(chosen, action, now());
    saveText(
      save,
      JSON.stringify(draft, null, 2) + "\n",
      "manifest_" + draft.run_id + "_" + action + ".json",
      "application/json",
    );
    setMessage("매니페스트 초안 " + chosen.length + "건을 내려받았어요.");
  };

  const item = items[Math.min(current, Math.max(items.length - 1, 0))];

  return (
    <section>
      <h1>검토함</h1>
      <p className="muted small">키보드: j 다음 · k 이전 · a 승인 · r 반려</p>
      <form className="filters" onSubmit={(e) => e.preventDefault()}>
        <label>
          kind{" "}
          <select
            value={kind}
            onChange={(e) => {
              setKind(e.target.value);
              setCursor(null);
              setCurrent(0);
            }}
          >
            <option value="">{TEXT.all}</option>
            {KINDS.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>{" "}
        <label>
          상태{" "}
          <select
            value={state}
            onChange={(e) => {
              setState(e.target.value);
              setCursor(null);
              setCurrent(0);
            }}
          >
            <option value="open">열림</option>
            <option value="closed">닫힘</option>
            <option value="all">{TEXT.all}</option>
          </select>
        </label>
      </form>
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
      <p role="status">{message}</p>
      <QueryState pending={query.isPending} error={query.error} />
      {query.data && items.length === 0 && <p>{TEXT.empty}</p>}
      <ol className="reviews">
        {items.map((it, i) => (
          <li
            key={it.id}
            className={it === item ? "review current" : "review"}
            aria-current={it === item}
          >
            <header>
              <label>
                <input type="checkbox" checked={picked.has(it.id)} onChange={() => toggle(it.id)} />{" "}
                <strong>{it.kind}</strong> <span className="small muted">{it.id}</span>
              </label>{" "}
              <span className="badge">
                {it.state === "open" ? "열림" : "닫힘 · " + show(it.decision?.decision)}
              </span>
            </header>
            <p>
              {show(it.target.doc_id)} · {show(it.target.version_id)} ·{" "}
              {show(it.target.clause_ver_id)}
            </p>
            <p>
              사유: {show(it.reason)}
              {it.evidence && <q> {it.evidence}</q>}
            </p>
            <p className="small muted">
              run_id {show(it.run_id)} · 확신도 {show(it.confidence)} · 결정 {show(it.n_decisions)}
              건
            </p>
            {needsPr(it.kind) && <p className="small">{TEXT.prHint}</p>}
            {it.decision?.pr_url && <p className="small">PR: {it.decision.pr_url}</p>}
            <div className="actions">
              <button
                type="button"
                onClick={() => {
                  setCurrent(i);
                  decide(it, "approve");
                }}
              >
                {TEXT.approve}
              </button>{" "}
              <button
                type="button"
                onClick={() => {
                  setCurrent(i);
                  decide(it, "reject");
                }}
              >
                {TEXT.reject}
              </button>{" "}
              <button
                type="button"
                disabled={!memo.trim() && !prUrl.trim()}
                onClick={() => {
                  setCurrent(i);
                  decide(it, "memo");
                }}
              >
                {TEXT.memoOnly}
              </button>
            </div>
          </li>
        ))}
      </ol>
      {query.data && <Pager cursor={cursor} next={query.data.next_cursor} onChange={setCursor} />}
      <section aria-labelledby="manifest-title">
        <h2 id="manifest-title">재처리·무효화 매니페스트</h2>
        <p className="small muted">{TEXT.manifestNote}</p>
        <label>
          동작{" "}
          <select value={action} onChange={(e) => setAction(e.target.value as ManifestAction)}>
            <option value="reprocess">재처리</option>
            <option value="invalidate">무효화</option>
          </select>
        </label>{" "}
        <button type="button" disabled={picked.size === 0} onClick={makeManifest}>
          {TEXT.manifestMake} ({picked.size})
        </button>
      </section>
    </section>
  );
}
