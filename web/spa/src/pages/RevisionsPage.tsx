// Screen 5 "개정 현황" (11-web.md 9 #5, WB-15): the latest collect / ingest runs, per-source
// state (ok · failed · blocked · new versions · structure changed) and the recent NEW / CHANGED
// rows. Structure change = shrink · block_pattern · hub_mapping_missing (D-169).
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useAuth } from "../auth/AuthProvider";
import { Pager, QueryState, show } from "../components/ListParts";
import { TEXT } from "../messages";
import type { Revisions } from "../types/api_revisions";

function RunFacts(props: { title: string; run: Revisions["collect"] }) {
  return (
    <div className="run">
      <h2>{props.title}</h2>
      {props.run ? (
        <dl className="facts">
          <dt>run_id</dt>
          <dd>{props.run.run_id}</dd>
          <dt>결과</dt>
          <dd>{show(props.run.result_code)}</dd>
          <dt>끝난 시각</dt>
          <dd>{show(props.run.finished_at)}</dd>
          <dt>계기</dt>
          <dd>{show(props.run.trigger)}</dd>
        </dl>
      ) : (
        <p>실행 없음</p>
      )}
    </div>
  );
}

export function RevisionsPage() {
  const { api } = useAuth();
  const [cursor, setCursor] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ["revisions", cursor],
    queryFn: () => api.revisions({ cursor }),
  });
  const data = query.data;
  return (
    <section>
      <h1>개정 현황</h1>
      <QueryState pending={query.isPending} error={query.error} />
      {data && (
        <>
          <div className="runs">
            <RunFacts title="최근 수집" run={data.collect} />
            <RunFacts title="최근 적재" run={data.ingest} />
          </div>
          <h2>출처별 상태</h2>
          {data.sources.length === 0 ? (
            <p>{TEXT.empty}</p>
          ) : (
            <table className="list">
              <thead>
                <tr>
                  <th scope="col">출처</th>
                  <th scope="col">행</th>
                  <th scope="col">성공</th>
                  <th scope="col">실패</th>
                  <th scope="col">차단</th>
                  <th scope="col">새 판</th>
                  <th scope="col">{TEXT.structureChanged}</th>
                </tr>
              </thead>
              <tbody>
                {data.sources.map((s) => (
                  <tr
                    key={s.source}
                    className={s.structure_changed > 0 || s.failed > 0 ? "row-low" : undefined}
                  >
                    <th scope="row">{s.source}</th>
                    <td>{s.rows}</td>
                    <td>{s.ok}</td>
                    <td>{s.failed}</td>
                    <td>{s.blocked}</td>
                    <td>{s.new_versions}</td>
                    <td>
                      {s.structure_changed}
                      {s.structure_changed > 0 && (
                        <span className="tag tag-mid"> {TEXT.structureChanged}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <h2>최근 개정</h2>
          {data.items.length === 0 ? (
            <p>{TEXT.empty}</p>
          ) : (
            <table className="list">
              <thead>
                <tr>
                  <th scope="col">출처</th>
                  <th scope="col">site_code</th>
                  <th scope="col">상태</th>
                  <th scope="col">판</th>
                  <th scope="col">시행일</th>
                  <th scope="col">개정일</th>
                  <th scope="col">사유 요약</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((row) => (
                  <tr key={row.source + "/" + row.site_code + "/" + show(row.version_name)}>
                    <td>{row.source}</td>
                    <td>{row.site_code}</td>
                    <td>{row.row_status}</td>
                    <td>{show(row.version_name)}</td>
                    <td>{show(row.effective_date)}</td>
                    <td>{show(row.revised_date)}</td>
                    <td>{show(row.reason_summary)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <Pager cursor={cursor} next={data.next_cursor} onChange={setCursor} />
        </>
      )}
    </section>
  );
}
