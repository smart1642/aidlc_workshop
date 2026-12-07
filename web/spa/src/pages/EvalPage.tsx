// Screen 6 "평가 대시보드" (11-web.md 9 #6, WB-13, read only): runs of `app.eval_run` with
// scores by type, gate keys (Q16 `eval/report.py`), prompt / parser versions; one run's items
// (failed only by default) with the trace; two runs compared item by item.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useAuth } from "../auth/AuthProvider";
import { Pager, QueryState, show } from "../components/ListParts";
import { TEXT } from "../messages";
import type { EvalRun } from "../types/api_eval_run";

type Run = EvalRun["run"];

const CHANGE_TEXT: Record<string, string> = {
  fixed: "고쳐짐",
  broken: "깨짐",
  same: "같음",
  only_a: "A에만",
  only_b: "B에만",
};

function entries(value: unknown): [string, unknown][] {
  return value && typeof value === "object" && !Array.isArray(value)
    ? Object.entries(value as Record<string, unknown>)
    : [];
}

function KeyValues(props: { title: string; value: unknown }) {
  const rows = entries(props.value);
  if (rows.length === 0) return null;
  return (
    <>
      <h3>{props.title}</h3>
      <dl className="facts">
        {rows.map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{show(v)}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}

function RunDetail(props: { runId: string }) {
  const { api } = useAuth();
  const [failedOnly, setFailedOnly] = useState(true);
  const [cursor, setCursor] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ["eval-run", props.runId, failedOnly, cursor],
    queryFn: () => api.evalRun(props.runId, { failed: failedOnly, cursor }),
  });
  const run: Run | undefined = query.data?.run;
  return (
    <section aria-labelledby="run-title">
      <h2 id="run-title">{props.runId}</h2>
      <QueryState pending={query.isPending} error={query.error} />
      {run && (
        <>
          <p className="muted small">
            {show(run.kind)} · {show(run.split)} · git {show(run.git_sha)} · parser{" "}
            {show(run.parser_version)} · 상태 {show(run.status)}
          </p>
          <KeyValues title="지표" value={run.metrics} />
          <KeyValues title="게이트 값" value={run.gate_keys} />
          <KeyValues title="프롬프트 버전" value={run.prompt_ver} />
          <KeyValues title="비용" value={run.cost} />
          {entries(run.by_type).length > 0 && (
            <>
              <h3>유형별 점수</h3>
              <table className="list">
                <thead>
                  <tr>
                    <th scope="col">유형</th>
                    <th scope="col">값</th>
                  </tr>
                </thead>
                <tbody>
                  {entries(run.by_type).map(([k, v]) => (
                    <tr key={k}>
                      <th scope="row">{k}</th>
                      <td>
                        {entries(v)
                          .map(([m, n]) => m + " " + show(n))
                          .join(" · ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </>
      )}
      <label>
        <input
          type="checkbox"
          checked={failedOnly}
          onChange={(e) => {
            setFailedOnly(e.target.checked);
            setCursor(null);
          }}
        />{" "}
        실패 문항만
      </label>
      {query.data && query.data.items.length === 0 && <p>{TEXT.empty}</p>}
      <ul className="items">
        {query.data?.items.map((item) => (
          <li key={item.q_id}>
            <strong>{item.q_id}</strong> {show(item.q_type)} ·{" "}
            {item.passed === true ? "통과" : item.passed === false ? "실패" : "-"} ·{" "}
            {entries(item.scores)
              .map(([k, v]) => k + " " + show(v))
              .join(" · ")}
            {item.trace_id && <span className="small muted"> · trace {item.trace_id}</span>}
            {item.trace !== undefined && item.trace !== null && (
              <details>
                <summary>trace</summary>
                <pre>{JSON.stringify(item.trace, null, 2)}</pre>
              </details>
            )}
          </li>
        ))}
      </ul>
      {query.data && <Pager cursor={cursor} next={query.data.next_cursor} onChange={setCursor} />}
    </section>
  );
}

function Compare(props: { a: string; b: string }) {
  const { api } = useAuth();
  const query = useQuery({
    queryKey: ["eval-compare", props.a, props.b],
    queryFn: () => api.evalCompare(props.a, props.b),
  });
  const data = query.data;
  return (
    <section aria-labelledby="compare-title">
      <h2 id="compare-title">
        비교 A {props.a} · B {props.b}
      </h2>
      <QueryState pending={query.isPending} error={query.error} />
      {data && (
        <>
          <p>
            {Object.entries(data.counts)
              .map(([k, n]) => (CHANGE_TEXT[k] ?? k) + " " + n)
              .join(" · ")}
          </p>
          <table className="list">
            <thead>
              <tr>
                <th scope="col">문항</th>
                <th scope="col">유형</th>
                <th scope="col">A</th>
                <th scope="col">B</th>
                <th scope="col">변화</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.q_id}>
                  <th scope="row">{item.q_id}</th>
                  <td>{show(item.q_type)}</td>
                  <td>{item.a_passed === null ? "-" : item.a_passed ? "통과" : "실패"}</td>
                  <td>{item.b_passed === null ? "-" : item.b_passed ? "통과" : "실패"}</td>
                  <td>{CHANGE_TEXT[item.change] ?? item.change}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}

export function EvalPage() {
  const { api } = useAuth();
  const [cursor, setCursor] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const [pair, setPair] = useState<[string, string] | null>(null);
  const query = useQuery({
    queryKey: ["eval-runs", cursor],
    queryFn: () => api.evalRuns({ cursor }),
  });
  const runs = query.data?.items ?? [];
  return (
    <section>
      <h1>평가 대시보드</h1>
      <QueryState pending={query.isPending} error={query.error} />
      {query.data && runs.length === 0 && <p>{TEXT.empty}</p>}
      {runs.length > 0 && (
        <table className="list">
          <thead>
            <tr>
              <th scope="col">run_id</th>
              <th scope="col">시각</th>
              <th scope="col">종류</th>
              <th scope="col">상태</th>
              <th scope="col">지표</th>
              <th scope="col">보기</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((run) => (
              <tr key={run.run_id}>
                <th scope="row">{run.run_id}</th>
                <td>{show(run.ts)}</td>
                <td>{show(run.kind)}</td>
                <td>{show(run.status)}</td>
                <td>
                  {entries(run.metrics)
                    .map(([k, v]) => k + " " + show(v))
                    .join(" · ") || "-"}
                </td>
                <td>
                  <button type="button" onClick={() => setSelected(run.run_id)}>
                    문항
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {query.data && <Pager cursor={cursor} next={query.data.next_cursor} onChange={setCursor} />}
      <form
        className="filters"
        onSubmit={(e) => {
          e.preventDefault();
          if (a && b) setPair([a, b]);
        }}
      >
        <label>
          A{" "}
          <select value={a} onChange={(e) => setA(e.target.value)}>
            <option value="">-</option>
            {runs.map((r) => (
              <option key={r.run_id}>{r.run_id}</option>
            ))}
          </select>
        </label>{" "}
        <label>
          B{" "}
          <select value={b} onChange={(e) => setB(e.target.value)}>
            <option value="">-</option>
            {runs.map((r) => (
              <option key={r.run_id}>{r.run_id}</option>
            ))}
          </select>
        </label>{" "}
        <button type="submit" disabled={!a || !b}>
          {TEXT.compare}
        </button>
      </form>
      {pair && <Compare a={pair[0]} b={pair[1]} />}
      {selected && <RunDetail key={selected} runId={selected} />}
    </section>
  );
}
