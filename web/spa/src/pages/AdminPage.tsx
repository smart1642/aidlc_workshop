// Screen 7 "관리" (11-web.md 9 #7, WB-14, admin): models per node (SSM `/rqa/models/*`, view
// only — the source of truth is config/models.yaml, D-100 · D-066), collect targets of the
// deployed sources.yaml with registry state, and the signed-in user's role (changes in Cognito).
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthProvider";
import { QueryState, show } from "../components/ListParts";
import { TEXT } from "../messages";

function Models() {
  const { api } = useAuth();
  const query = useQuery({ queryKey: ["admin-models"], queryFn: () => api.adminModels() });
  return (
    <section aria-labelledby="models-title">
      <h2 id="models-title">노드별 모델</h2>
      <p className="small muted">{TEXT.viewOnly}</p>
      <QueryState pending={query.isPending} error={query.error} />
      {query.data && (
        <>
          <table className="list">
            <thead>
              <tr>
                <th scope="col">노드</th>
                <th scope="col">제공자</th>
                <th scope="col">모델</th>
                <th scope="col">effort</th>
                <th scope="col">max_tokens</th>
                <th scope="col">값 출처</th>
              </tr>
            </thead>
            <tbody>
              {query.data.items.map((m) => (
                <tr key={m.node}>
                  <th scope="row">{m.node}</th>
                  <td>{show(m.provider)}</td>
                  <td>{show(m.model_id)}</td>
                  <td>{show(m.effort)}</td>
                  <td>{show(m.max_tokens)}</td>
                  <td>{show(m.source)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="small muted">정본: {query.data.source_of_truth}</p>
        </>
      )}
    </section>
  );
}

function Sources() {
  const { api } = useAuth();
  const query = useQuery({ queryKey: ["admin-sources"], queryFn: () => api.adminSources() });
  const data = query.data;
  return (
    <section aria-labelledby="sources-title">
      <h2 id="sources-title">수집 대상</h2>
      <p className="small muted">켜고 끄기는 Git PR(config/sources.yaml)이에요.</p>
      <QueryState pending={query.isPending} error={query.error} />
      {data && (
        <>
          <p className="muted small">
            schema {show(data.schema_version)} · 최근 수집 {show(data.run?.run_id)} · 지난 시간{" "}
            {show(data.run?.freshness_hours)}h
          </p>
          <table className="list">
            <thead>
              <tr>
                <th scope="col">출처</th>
                <th scope="col">이름</th>
                <th scope="col">신뢰</th>
                <th scope="col">문서 수</th>
                <th scope="col">날짜 규칙 승인</th>
                <th scope="col">같은 표기 정책</th>
                <th scope="col">최근 행</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((s) => (
                <tr key={s.source}>
                  <th scope="row">{s.source}</th>
                  <td>{show(s.name)}</td>
                  <td>{show(s.trust)}</td>
                  <td>{show(s.n_docs)}</td>
                  <td>{s.date_rules_approved ? "승인" : "미승인"}</td>
                  <td>{show(s.same_label_policy)}</td>
                  <td>
                    {Object.entries(s.last_run_rows as Record<string, unknown>)
                      .map(([k, v]) => k + " " + show(v))
                      .join(" · ") || "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}

export function AdminPage() {
  const { state } = useAuth();
  return (
    <section>
      <h1>관리</h1>
      <section aria-labelledby="roles-title">
        <h2 id="roles-title">사용자 역할</h2>
        {state.status === "done" && (
          <p>
            {state.me.username}: {state.me.rqa_role} (그룹 {state.me.groups.join(", ") || "-"})
          </p>
        )}
        <p className="small muted">{TEXT.roleChange}</p>
      </section>
      <Models />
      <Sources />
    </section>
  );
}
