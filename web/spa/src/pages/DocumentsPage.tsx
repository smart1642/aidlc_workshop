// Screen 2 "문서·조항 뷰어" (11-web.md 9 #2, WB-11): documents with their version chips, and the
// clause viewer for `?key=&as_of=` (text, source link, version chips). "현행" uses the same
// function as the citation cards (`isCurrent`, 11-web.md 2.2).
import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import type { Clause } from "../api/endpoints";
import { useAuth } from "../auth/AuthProvider";
import { isCurrent, safeHttpsUrl } from "../components/citation";
import { Pager, QueryState, show } from "../components/ListParts";
import { SafeHtmlTable } from "../components/SafeHtmlTable";
import { TEXT } from "../messages";

export function versionTag(
  validTo: string | null | undefined,
  docStatus: string | null | undefined,
) {
  if (docStatus === "draft") return TEXT.draft;
  return isCurrent(validTo, docStatus) ? TEXT.current : TEXT.past;
}

function VersionChip(props: {
  label: string;
  validTo: string | null | undefined;
  docStatus: string | null | undefined;
}) {
  const tag = versionTag(props.validTo, props.docStatus);
  return (
    <span className={"chip" + (tag === TEXT.current ? " chip-current" : "")}>
      {props.label} · {tag}
    </span>
  );
}

function DocumentList() {
  const { api } = useAuth();
  const [agency, setAgency] = useState("");
  const [applied, setApplied] = useState("");
  const [cursor, setCursor] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ["documents", applied, cursor],
    queryFn: () => api.documents({ agency: applied, cursor }),
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    setApplied(agency.trim().toUpperCase());
    setCursor(null);
  };
  return (
    <section aria-labelledby="docs-title">
      <h2 id="docs-title">문서</h2>
      <form className="filters" onSubmit={submit}>
        <label>
          기관 <input value={agency} onChange={(e) => setAgency(e.target.value)} />
        </label>{" "}
        <button type="submit">{TEXT.apply}</button>
      </form>
      <QueryState pending={query.isPending} error={query.error} />
      {query.data && query.data.items.length === 0 && <p>{TEXT.empty}</p>}
      {query.data && (
        <ul className="docs">
          {query.data.items.map((doc) => (
            <li key={doc.source + "/" + doc.doc_id}>
              <strong>
                {doc.source} / {doc.doc_id}
              </strong>
              <ul className="chips">
                {doc.versions.map((v) => (
                  <li key={v.version_id}>
                    <VersionChip
                      label={v.version_label ?? v.version_id}
                      validTo={v.valid_to}
                      docStatus={v.doc_status}
                    />{" "}
                    <span className="small muted">
                      {show(v.valid_from)} · 조항 {show(v.n_clauses)}
                    </span>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      )}
      {query.data && <Pager cursor={cursor} next={query.data.next_cursor} onChange={setCursor} />}
    </section>
  );
}

function ClauseView(props: { clause: Clause }) {
  const c = props.clause;
  const url = safeHttpsUrl(c.source_url);
  return (
    <article className="clause">
      <h3>
        {c.clause_key}{" "}
        <VersionChip
          label={c.version_label ?? c.version_id}
          validTo={c.valid_to}
          docStatus={c.doc_status}
        />
      </h3>
      <p className="muted small">
        {show(c.valid_from)} ~ {show(c.valid_to)} · {c.version_basis}
      </p>
      <p className="clause-text">{c.text}</p>
      {c.text_html && <SafeHtmlTable html={c.text_html} />}
      {url && (
        <p>
          <a href={url} target="_blank" rel="noopener noreferrer">
            {TEXT.source}
          </a>
        </p>
      )}
    </article>
  );
}

function ClauseViewer() {
  const { api } = useAuth();
  const [params, setParams] = useSearchParams();
  const key = params.get("key") ?? "";
  const asOf = params.get("as_of") ?? "";
  const [draftKey, setDraftKey] = useState(key);
  const [draftAsOf, setDraftAsOf] = useState(asOf);
  const query = useQuery({
    queryKey: ["clause-at", key, asOf],
    queryFn: () => api.clauseAt(key, asOf || undefined),
    enabled: key !== "",
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const next: Record<string, string> = { key: draftKey.trim() };
    if (draftAsOf) next.as_of = draftAsOf;
    setParams(next);
  };
  const data = query.data;
  const clause = (data?.clause ?? null) as Clause | null;
  const prior = (data?.nearest_prior ?? null) as Clause | null;
  const versions = data?.versions ?? [];
  return (
    <section aria-labelledby="viewer-title">
      <h2 id="viewer-title">조항 뷰어</h2>
      <form className="filters" onSubmit={submit}>
        <label>
          clause_key{" "}
          <input value={draftKey} onChange={(e) => setDraftKey(e.target.value)} required />
        </label>{" "}
        <label>
          기준일{" "}
          <input type="date" value={draftAsOf} onChange={(e) => setDraftAsOf(e.target.value)} />
        </label>{" "}
        <button type="submit">{TEXT.apply}</button>
      </form>
      {key !== "" && <QueryState pending={query.isPending} error={query.error} />}
      {data && clause && <ClauseView clause={clause} />}
      {data && !clause && (
        <div role="status">
          <p>그 날짜에 유효한 판이 없어요.</p>
          {prior && <ClauseView clause={prior} />}
        </div>
      )}
      {versions.length > 0 && (
        <>
          <h3>판</h3>
          <ul className="chips">
            {versions.map((v, i) => {
              const older = versions[i + 1];
              return (
                <li key={v.version_id}>
                  <button
                    type="button"
                    onClick={() => setParams({ key, as_of: v.valid_from ?? "" })}
                  >
                    {(v.version_label ?? v.version_id) +
                      " · " +
                      versionTag(v.valid_to, v.doc_status)}
                  </button>
                  {older && (
                    <>
                      {" "}
                      <Link
                        to={
                          "/diff?" +
                          new URLSearchParams({
                            key,
                            from: older.version_id,
                            to: v.version_id,
                          }).toString()
                        }
                      >
                        {TEXT.compare}
                      </Link>
                    </>
                  )}
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}

export function DocumentsPage() {
  return (
    <section>
      <h1>문서·조항</h1>
      <ClauseViewer />
      <DocumentList />
    </section>
  );
}
