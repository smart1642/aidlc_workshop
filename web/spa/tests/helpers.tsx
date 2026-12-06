import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";
import { configureAxe } from "vitest-axe";
import type { Clause, Endpoints, Me } from "../src/api/endpoints";
import { AuthProvider } from "../src/auth/AuthProvider";
import type { TokenSource } from "../src/auth/tokens";

export const API_DIR = resolve(import.meta.dirname, "../../../contracts/examples/api");

/** A response example of contracts/examples/api (the same files the API tests check). */
export function example<T>(name: string): T {
  return JSON.parse(readFileSync(resolve(API_DIR, name + ".json"), "utf8")) as T;
}

export const SSE_DIR = resolve(import.meta.dirname, "../../../contracts/examples/sse");
export const FIXTURES = ["ok", "no_evidence", "out_of_scope", "abort", "error"] as const;
export const SESSION = "11111111-1111-4111-8111-111111111111";
export const QUERY_ID = "22222222-2222-4222-8222-222222222222";

export function fixture(name: string): string {
  return readFileSync(resolve(SSE_DIR, name + ".txt"), "utf8");
}

export function bytes(text: string): Uint8Array {
  return new TextEncoder().encode(text);
}

/** A stream that hands out `text` in chunks of `size` bytes (splits lines and characters). */
export function streamOf(text: string, size = 1 << 20): ReadableStream<Uint8Array> {
  const all = bytes(text);
  let at = 0;
  return new ReadableStream<Uint8Array>({
    pull(controller) {
      if (at >= all.length) {
        controller.close();
        return;
      }
      controller.enqueue(all.slice(at, at + size));
      at += size;
    },
  });
}

export const ME: Me = {
  sub: "u-1",
  username: "tester",
  groups: ["user"],
  rqa_role: "user",
  collected_at: "2026-12-05",
};

export const CLAUSE: Clause = {
  clause_ver_id: "MFDS/MFDS-GMP-REG/제12조의2@2024-08-01",
  clause_key: "MFDS/MFDS-GMP-REG/제12조의2",
  doc_id: "MFDS-GMP-REG",
  version_id: "2024-08-01",
  text: "제조업자는 기록을 3년간 보관하여야 한다.",
  text_html: '<table><tr><td colspan="2">표 칸</td></tr></table><script>alert(1)</script>',
  text_sha: "sha256:00",
  valid_from: "2024-08-01",
  valid_to: "9999-12-31",
  doc_status: "final",
  version_basis: "effective",
  window_state: "current",
};

export function fakeApi(overrides: Partial<Endpoints> = {}): Endpoints {
  const api: Endpoints = {
    me: vi.fn(async () => ME),
    chat: vi.fn(async () => ({ queryId: QUERY_ID, body: streamOf(fixture("ok")) })),
    stop: vi.fn(async () => undefined),
    clause: vi.fn(async () => CLAUSE),
    resultsCsv: vi.fn(async () => ({ kind: "none" as const })),
    collectResults: vi.fn(async () => example("collect_results")),
    documents: vi.fn(async () => example("documents")),
    clauseAt: vi.fn(async () => example("clause_at")),
    clauseDiff: vi.fn(async () => example("clause_diff")),
    reviews: vi.fn(async () => example("reviews")),
    decide: vi.fn(async () => example("review_decision")),
    revisions: vi.fn(async () => example("revisions")),
    evalRuns: vi.fn(async () => example("eval_runs")),
    evalRun: vi.fn(async () => example("eval_run")),
    evalCompare: vi.fn(async () => example("eval_compare")),
    adminModels: vi.fn(async () => example("admin_models")),
    adminSources: vi.fn(async () => example("admin_sources")),
    dateRules: vi.fn(async () => example("admin_date_rules")),
    dateRulesDecision: vi.fn(async () => example("admin_date_rules_decision")),
  };
  return { ...api, ...overrides } as Endpoints;
}

export function fakeTokens(token: string | null = "tok"): TokenSource {
  return {
    getToken: vi.fn(async () => token),
    signIn: vi.fn(async () => undefined),
    signOut: vi.fn(async () => undefined),
  };
}

export function renderWithAuth(
  ui: ReactNode,
  options: { api?: Endpoints; tokens?: TokenSource; path?: string } = {},
) {
  const api = options.api ?? fakeApi();
  const tokens = options.tokens ?? fakeTokens();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const view = render(
    <QueryClientProvider client={client}>
      <AuthProvider tokens={tokens} api={api}>
        <MemoryRouter initialEntries={[options.path ?? "/"]}>{ui}</MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
  return { ...view, api, tokens };
}

/** axe without color-contrast (jsdom has no layout); the rest must have no violations. */
const axe = configureAxe({ rules: { "color-contrast": { enabled: false } } });

export async function axeViolations(node: Element): Promise<string[]> {
  const result = await axe(node);
  return result.violations.map((v) => v.id + ": " + v.help);
}
