// The web API: phase 1 (11-web.md 3, 05-contracts.md 9.1) and phase 2 (11-web.md 10, 9.2).
import type { AdminDateRules } from "../types/api_admin_date_rules";
import type { AdminDateRulesDecision } from "../types/api_admin_date_rules_decision";
import type { AdminModels } from "../types/api_admin_models";
import type { AdminSources } from "../types/api_admin_sources";
import type { ClauseAt } from "../types/api_clause_at";
import type { ClauseDiff } from "../types/api_clause_diff";
import type { CollectResults } from "../types/api_collect_results";
import type { Documents } from "../types/api_documents";
import type { EvalCompare } from "../types/api_eval_compare";
import type { EvalRun } from "../types/api_eval_run";
import type { EvalRuns } from "../types/api_eval_runs";
import type { ReviewDecision } from "../types/api_review_decision";
import type { Reviews } from "../types/api_reviews";
import type { Revisions } from "../types/api_revisions";
import type { GetClauseOutput } from "../types/get_clause";
import { ApiError, QUERY_ID_HEADER, type ApiClient } from "./client";

export interface Me {
  sub: string;
  username: string;
  groups: string[];
  rqa_role: string;
  collected_at?: string | null;
}

export type Clause = NonNullable<GetClauseOutput["clause"]>;

export interface ChatRequest {
  question: string;
  session_id: string;
}

export interface ChatStream {
  queryId: string | null;
  body: ReadableStream<Uint8Array>;
}

export type ResultCsv =
  | { kind: "none" }
  | { kind: "file"; blob: Blob; filename: string; runId: string; rowCount: number };

/** Query values; empty, null and undefined are left out. */
export type Params = Record<string, string | number | boolean | null | undefined>;

export function withQuery(path: string, params: Params = {}): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "" || value === false) continue;
    search.set(key, String(value));
  }
  const text = search.toString();
  return text ? path + "?" + text : path;
}

export interface PatternDecisionRequest {
  rule_hash: string;
  decision: "approve" | "reject" | "memo";
  memo?: string;
  pr_url?: string;
}

export interface DecisionRequest {
  decision: "approve" | "reject" | "memo";
  memo?: string;
  pr_url?: string;
}

const FILENAME_RE = /filename="?([A-Za-z0-9._-]+)"?/;

export function filenameOf(disposition: string | null, runId: string): string {
  const match = disposition ? FILENAME_RE.exec(disposition) : null;
  return match?.[1] ?? "collect_results_" + runId + ".csv";
}

export function createEndpoints(client: ApiClient) {
  async function getJson<T>(path: string, params?: Params): Promise<T> {
    const response = await client.request(withQuery(path, params));
    return (await response.json()) as T;
  }

  return {
    async me(): Promise<Me> {
      const response = await client.request("/api/auth/me");
      return (await response.json()) as Me;
    },

    async chat(request: ChatRequest, signal?: AbortSignal): Promise<ChatStream> {
      const response = await client.request("/api/chat", { method: "POST", body: request, signal });
      const queryId = response.headers.get(QUERY_ID_HEADER);
      if (response.body === null) {
        throw new ApiError(502, "UNAVAILABLE", "응답 본문이 없어요.", "empty_body", queryId);
      }
      return { queryId, body: response.body };
    },

    async stop(sessionId: string): Promise<void> {
      await client.request("/api/chat/" + encodeURIComponent(sessionId) + "/stop", {
        method: "POST",
      });
    },

    async clause(ver: string): Promise<Clause> {
      const response = await client.request("/api/clauses?ver=" + encodeURIComponent(ver));
      return (await response.json()) as Clause;
    },

    async resultsCsv(): Promise<ResultCsv> {
      const response = await client.request("/api/collect/results.csv");
      if (response.status === 204) return { kind: "none" };
      const runId = response.headers.get("X-Run-Id") ?? "";
      const rows = Number(response.headers.get("X-Row-Count") ?? "0");
      return {
        kind: "file",
        blob: await response.blob(),
        filename: filenameOf(response.headers.get("Content-Disposition"), runId),
        runId,
        rowCount: Number.isFinite(rows) ? rows : 0,
      };
    },

    // Phase 2 (Q15). Lists take `limit` · `cursor` (11-web.md 10 "목록 응답").
    collectResults(params: Params = {}): Promise<CollectResults> {
      return getJson("/api/collect/results", params);
    },

    documents(params: Params = {}): Promise<Documents> {
      return getJson("/api/documents", params);
    },

    clauseAt(key: string, asOf?: string): Promise<ClauseAt> {
      return getJson("/api/clauses", { key, as_of: asOf });
    },

    clauseDiff(key: string, from: string, to: string): Promise<ClauseDiff> {
      return getJson("/api/clauses/diff", { key, from, to });
    },

    reviews(params: Params = {}): Promise<Reviews> {
      return getJson("/api/reviews", params);
    },

    async decide(itemId: string, body: DecisionRequest): Promise<ReviewDecision> {
      const response = await client.request(
        "/api/reviews/" + encodeURIComponent(itemId) + "/decision",
        { method: "POST", body },
      );
      return (await response.json()) as ReviewDecision;
    },

    revisions(params: Params = {}): Promise<Revisions> {
      return getJson("/api/revisions", params);
    },

    evalRuns(params: Params = {}): Promise<EvalRuns> {
      return getJson("/api/eval/runs", params);
    },

    evalRun(runId: string, params: Params = {}): Promise<EvalRun> {
      return getJson("/api/eval/runs/" + encodeURIComponent(runId), params);
    },

    evalCompare(a: string, b: string): Promise<EvalCompare> {
      return getJson("/api/eval/compare", { a, b });
    },

    adminModels(): Promise<AdminModels> {
      return getJson("/api/admin/models");
    },

    adminSources(): Promise<AdminSources> {
      return getJson("/api/admin/sources");
    },

    // Q19 pattern approval (11-web.md 9.1, reviewer+).
    dateRules(): Promise<AdminDateRules> {
      return getJson("/api/admin/sources/date-rules");
    },

    async dateRulesDecision(
      siteCode: string,
      body: PatternDecisionRequest,
    ): Promise<AdminDateRulesDecision> {
      const response = await client.request(
        "/api/admin/sources/" + encodeURIComponent(siteCode) + "/date-rules/decision",
        { method: "POST", body },
      );
      return (await response.json()) as AdminDateRulesDecision;
    },
  };
}

export type Endpoints = ReturnType<typeof createEndpoints>;
