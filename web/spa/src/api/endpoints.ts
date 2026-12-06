// The phase-1 web API (11-web.md 3, 05-contracts.md 9.1).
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

const FILENAME_RE = /filename="?([A-Za-z0-9._-]+)"?/;

export function filenameOf(disposition: string | null, runId: string): string {
  const match = disposition ? FILENAME_RE.exec(disposition) : null;
  return match?.[1] ?? "collect_results_" + runId + ".csv";
}

export function createEndpoints(client: ApiClient) {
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
  };
}

export type Endpoints = ReturnType<typeof createEndpoints>;
