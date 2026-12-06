// Screen 1 "수집 결과" (11-web.md 9 #1, WB-10): result rows of the latest collect run (or
// `run_id`) with dates, basis and check reason; a row opens its version history. Filters are
// the API's `agency` · `status` · `check`; the CSV button is the phase-1 download.
import { useQuery } from "@tanstack/react-query";
import { Fragment, useState, type FormEvent } from "react";
import { useAuth } from "../auth/AuthProvider";
import { Pager, QueryState, show } from "../components/ListParts";
import { CONFIDENCE_HIGH } from "../constants";
import { TEXT } from "../messages";
import type { CollectResults } from "../types/api_collect_results";
import { CollectCsvPage, type SaveBlob } from "./CollectCsvPage";

type Row = CollectResults["items"][number];

export const STATUSES = [
  "NEW",
  "CHANGED",
  "UNCHANGED",
  "QUARANTINED",
  "BLOCKED",
  "NOT_FOUND",
  "ERROR",
] as const;

export const CHECKS = [
  "pattern_missing",
  "crawl_suspect",
  "collection_only",
  "date_conflict",
  "same_date_review",
  "list_page",
  "unsure",
] as const;

/** `confidence < 0.8` rows are marked (yellow + the words), empty confidence is not. */
export function lowConfidence(confidence: number | string): boolean {
  return typeof confidence === "number" && confidence < CONFIDENCE_HIGH;
}

interface Filter {
  agency: string;
  status: string;
  check: string;
}

function History(props: { row: Row }) {
  if (props.row.history.length === 0) return <p className="muted">{TEXT.empty}</p>;
  return (
    <table className="sub">
      <caption>
        {props.row.site_code} {TEXT.history}
      </caption>
      <thead>
        <tr>
          <th scope="col">판</th>
          <th scope="col">시작</th>
          <th scope="col">끝</th>
          <th scope="col">근거</th>
          <th scope="col">사유 요약</th>
        </tr>
      </thead>
      <tbody>
        {props.row.history.map((h) => (
          <tr key={h.version_id}>
            <td>{h.version_label ?? h.version_id}</td>
            <td>{show(h.valid_from)}</td>
            <td>{show(h.valid_to)}</td>
            <td>{show(h.date_basis)}</td>
            <td>{show(h.reason_summary)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function CollectResultsPage(props: { save?: SaveBlob }) {
  const { api } = useAuth();
  const [draft, setDraft] = useState<Filter>({ agency: "", status: "", check: "" });
  const [filter, setFilter] = useState<Filter>(draft);
  const [cursor, setCursor] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ["collect-results", filter, cursor],
    queryFn: () => api.collectResults({ ...filter, cursor }),
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setFilter({ ...draft, agency: draft.agency.trim().toUpperCase() });
    setCursor(null);
  };

  return (
    <section>
      <h1>수집 결과</h1>
      <form className="filters" onSubmit={submit}>
        <label>
          기관{" "}
          <input
            value={draft.agency}
            onChange={(e) => setDraft({ ...draft, agency: e.target.value })}
            placeholder="MFDS"
          />
        </label>{" "}
        <label>
          상태{" "}
          <select
            value={draft.status}
            onChange={(e) => setDraft({ ...draft, status: e.target.value })}
          >
            <option value="">{TEXT.all}</option>
            {STATUSES.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>{" "}
        <label>
          {TEXT.needsCheck}{" "}
          <select
            value={draft.check}
            onChange={(e) => setDraft({ ...draft, check: e.target.value })}
          >
            <option value="">{TEXT.all}</option>
            <option value="any">확인 필요한 행만</option>
            {CHECKS.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>{" "}
        <button type="submit">{TEXT.apply}</button>
      </form>
      <QueryState pending={query.isPending} error={query.error} />
      {query.data && (
        <>
          <p className="muted">run_id: {query.data.run_id ?? "실행 없음"}</p>
          {query.data.items.length === 0 ? (
            <p>{TEXT.empty}</p>
          ) : (
            <table className="list">
              <thead>
                <tr>
                  <th scope="col">site_code</th>
                  <th scope="col">판</th>
                  <th scope="col">제정일</th>
                  <th scope="col">시행일</th>
                  <th scope="col">개정일</th>
                  <th scope="col">근거</th>
                  <th scope="col">상태</th>
                  <th scope="col">{TEXT.needsCheck}</th>
                  <th scope="col">확신도</th>
                  <th scope="col">{TEXT.history}</th>
                </tr>
              </thead>
              <tbody>
                {query.data.items.map((row) => {
                  const key = row.source + "/" + row.site_code + "/" + row.version_name;
                  const low = lowConfidence(row.confidence);
                  return (
                    <Fragment key={key}>
                      <tr className={low ? "row-low" : undefined}>
                        <td>{row.site_code}</td>
                        <td>{show(row.version_name)}</td>
                        <td>{show(row.enacted_date)}</td>
                        <td>{show(row.effective_date)}</td>
                        <td>{show(row.revised_date)}</td>
                        <td>
                          {show(row.date_basis)}
                          {row.date_snippet && <q className="small"> {row.date_snippet}</q>}
                        </td>
                        <td>{row.status}</td>
                        <td>{show(row.check_needed)}</td>
                        <td>
                          {show(row.confidence)}
                          {low && <span className="tag tag-mid"> {TEXT.lowConfidence}</span>}
                        </td>
                        <td>
                          <button
                            type="button"
                            aria-expanded={open === key}
                            onClick={() => setOpen(open === key ? null : key)}
                          >
                            {TEXT.history} {row.history.length}
                          </button>
                        </td>
                      </tr>
                      {open === key && (
                        <tr>
                          <td colSpan={10}>
                            <History row={row} />
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          )}
          <Pager cursor={cursor} next={query.data.next_cursor} onChange={setCursor} />
        </>
      )}
      <CollectCsvPage save={props.save} nested />
    </section>
  );
}
