// Phase-2 screens (11-web.md 9 · 14, Q15): route guard per role, each screen against the
// contracts/examples/api responses, keyboard review decisions, manifest draft, axe.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError, type ApiClient } from "../src/api/client";
import { createEndpoints, withQuery, type Endpoints } from "../src/api/endpoints";
import { AppRoutes } from "../src/App";
import { Pager, kstDate, show } from "../src/components/ListParts";
import { isCurrent } from "../src/components/citation";
import { changeClassText, SCREENS, TEXT } from "../src/messages";
import { AdminPage } from "../src/pages/AdminPage";
import { CollectResultsPage, lowConfidence } from "../src/pages/CollectResultsPage";
import { DiffPage } from "../src/pages/DiffPage";
import { DocumentsPage, versionTag } from "../src/pages/DocumentsPage";
import { EvalPage } from "../src/pages/EvalPage";
import {
  manifestDraft,
  needsPr,
  ReviewsPage,
  sourceOf,
  type ReviewItem,
} from "../src/pages/ReviewsPage";
import { RevisionsPage } from "../src/pages/RevisionsPage";
import type { ClauseAt } from "../src/types/api_clause_at";
import type { ClauseDiff } from "../src/types/api_clause_diff";
import type { CollectResults } from "../src/types/api_collect_results";
import type { Reviews } from "../src/types/api_reviews";
import type { Revisions } from "../src/types/api_revisions";
import { axeViolations, example, fakeApi, ME, renderWithAuth } from "./helpers";

function as(role: string, overrides: Partial<Endpoints> = {}): Endpoints {
  return fakeApi({
    me: vi.fn(async () => ({ ...ME, rqa_role: role, groups: [role] })),
    ...overrides,
  });
}

function menu(): string[] {
  const nav = screen.getByRole("navigation", { name: "화면" });
  return within(nav)
    .getAllByRole("link")
    .map((a) => a.textContent ?? "");
}

describe("route guard (WB-09)", () => {
  it.each([
    ["user", ["채팅", "결과 CSV", "수집 결과", "문서·조항", "개정 비교", "개정 현황", "평가"]],
    [
      "reviewer",
      [
        "채팅",
        "결과 CSV",
        "수집 결과",
        "문서·조항",
        "개정 비교",
        "개정 현황",
        "평가",
        "검토함",
        "패턴 승인",
      ],
    ],
    ["admin", Object.values(SCREENS).map((s) => s.label)],
  ])("%s sees only the screens of its role", async (role, labels) => {
    renderWithAuth(<AppRoutes />, { api: as(role), path: "/revisions" });
    expect(await screen.findByRole("heading", { name: "개정 현황" })).toBeTruthy();
    expect(menu()).toEqual(labels);
  });

  it.each([
    ["user", "/reviews"],
    ["user", "/admin"],
    ["reviewer", "/admin"],
  ])("%s opening %s gets the denied text", async (role, path) => {
    const api = as(role);
    renderWithAuth(<AppRoutes />, { api, path });
    await waitFor(() => expect(screen.getByRole("alert").textContent).toBe(TEXT.roleDenied));
    expect(api.reviews).not.toHaveBeenCalled();
    expect(api.adminModels).not.toHaveBeenCalled();
  });

  it("admin opens the admin screen", async () => {
    renderWithAuth(<AppRoutes />, { api: as("admin"), path: "/admin" });
    expect(await screen.findByRole("heading", { name: "관리" })).toBeTruthy();
  });
});

describe("list helpers", () => {
  it("withQuery drops empty values and encodes the rest", () => {
    expect(withQuery("/a", { x: "", y: null, z: undefined, f: false })).toBe("/a");
    expect(withQuery("/a", { key: "A/B 제1조", n: 5, t: true })).toBe(
      "/a?key=A%2FB+%EC%A0%9C1%EC%A1%B0&n=5&t=true",
    );
  });

  it("show, kstDate, isCurrent and version tags", () => {
    expect([show(null), show(""), show(2), show(0.12345), show("x"), show({ a: 1 })]).toEqual([
      "-",
      "-",
      "2",
      "0.123",
      "x",
      '{"a":1}',
    ]);
    expect(kstDate(new Date("2026-12-05T15:30:00Z"))).toBe("2026-12-06");
    expect(kstDate(new Date("2026-12-05T14:59:00Z"))).toBe("2026-12-05");
    expect(isCurrent("9999-12-31", "final")).toBe(true);
    expect(isCurrent(null, "final")).toBe(true);
    expect(isCurrent("9999-12-31", "draft")).toBe(false);
    expect(versionTag("2024-08-01", "final")).toBe(TEXT.past);
    expect(versionTag("9999-12-31", "draft")).toBe(TEXT.draft);
    expect(changeClassText("substantive")).toBe("실질 변경");
    expect(changeClassText("unknown_class")).toBe("unknown_class");
    expect(changeClassText(null)).toBe("분류 없음");
  });

  it("Pager hides on a single page, moves forward and back", async () => {
    const onChange = vi.fn();
    const single = renderWithAuth(<Pager cursor={null} next={null} onChange={onChange} />);
    expect(single.container.querySelector("nav")).toBeNull();
    single.unmount();
    renderWithAuth(<Pager cursor="c1" next="c2" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: TEXT.nextPage }));
    fireEvent.click(screen.getByRole("button", { name: TEXT.firstPage }));
    expect(onChange.mock.calls).toEqual([["c2"], [null]]);
  });

  it("phase-2 endpoints build their paths and post decisions", async () => {
    const request = vi.fn<ApiClient["request"]>(async () => Response.json({ ok: 1 }));
    const api = createEndpoints({ request });
    await api.collectResults({ status: "NEW", cursor: null });
    await api.documents({ agency: "MFDS" });
    await api.clauseAt("A/B/제1조");
    await api.clauseDiff("A/B/제1조", "2021-03-01", "2024-08-01");
    await api.reviews({ kind: "impact", state: "all" });
    await api.decide("rv 1", { decision: "approve", memo: "m" });
    await api.revisions();
    await api.evalRuns();
    await api.evalRun("eval-qa-1", { failed: true });
    await api.evalCompare("a", "b");
    await api.adminModels();
    await api.adminSources();
    expect(request.mock.calls.map((c) => c[0])).toEqual([
      "/api/collect/results?status=NEW",
      "/api/documents?agency=MFDS",
      "/api/clauses?key=A%2FB%2F%EC%A0%9C1%EC%A1%B0",
      "/api/clauses/diff?key=A%2FB%2F%EC%A0%9C1%EC%A1%B0&from=2021-03-01&to=2024-08-01",
      "/api/reviews?kind=impact&state=all",
      "/api/reviews/rv%201/decision",
      "/api/revisions",
      "/api/eval/runs",
      "/api/eval/runs/eval-qa-1?failed=true",
      "/api/eval/compare?a=a&b=b",
      "/api/admin/models",
      "/api/admin/sources",
    ]);
    expect(request.mock.calls[5]?.[1]).toEqual({
      method: "POST",
      body: { decision: "approve", memo: "m" },
    });
  });
});

describe("collect results (screen 1)", () => {
  it("shows rows, marks low confidence, opens the history, filters", async () => {
    const api = fakeApi();
    const { container } = renderWithAuth(<CollectResultsPage save={vi.fn()} />, { api });
    expect(await screen.findByText("run_id: collect-2026-12-06")).toBeTruthy();
    expect(screen.getAllByText(TEXT.lowConfidence).length).toBeGreaterThan(0);
    const historyButtons = screen.getAllByRole("button", { name: /판 이력/ });
    fireEvent.click(historyButtons[0] as HTMLElement);
    expect(await screen.findByRole("table", { name: /판 이력/ })).toBeTruthy();
    expect(historyButtons[0]?.getAttribute("aria-expanded")).toBe("true");
    fireEvent.change(screen.getByLabelText("상태"), { target: { value: "CHANGED" } });
    fireEvent.change(screen.getByLabelText(TEXT.needsCheck), { target: { value: "any" } });
    fireEvent.change(screen.getByLabelText("기관"), { target: { value: " mfds " } });
    fireEvent.click(screen.getByRole("button", { name: TEXT.apply }));
    await waitFor(() =>
      expect(api.collectResults).toHaveBeenLastCalledWith({
        agency: "MFDS",
        status: "CHANGED",
        check: "any",
        cursor: null,
      }),
    );
    expect(await axeViolations(container)).toEqual([]);
  });

  it("empty run and an API error", async () => {
    const empty: CollectResults = { run_id: null, items: [], next_cursor: null };
    renderWithAuth(<CollectResultsPage />, {
      api: fakeApi({ collectResults: vi.fn(async () => empty) }),
    });
    expect(await screen.findByText("run_id: 실행 없음")).toBeTruthy();
    expect(screen.getByText(TEXT.empty)).toBeTruthy();
  });

  it("shows the API error message", async () => {
    const error = new ApiError(400, "INVALID", "요청 값을 확인해 주세요.", "status");
    renderWithAuth(<CollectResultsPage />, {
      api: fakeApi({ collectResults: vi.fn(async () => Promise.reject(error)) }),
    });
    expect(await screen.findByText("요청 값을 확인해 주세요.")).toBeTruthy();
  });

  it("lowConfidence only for numbers below 0.8", () => {
    expect([lowConfidence(0.79), lowConfidence(0.8), lowConfidence("")]).toEqual([
      true,
      false,
      false,
    ]);
  });
});

describe("documents and clause viewer (screen 2)", () => {
  it("lists documents with 현행 chips and opens a clause by key", async () => {
    const api = fakeApi();
    const key = "MFDS/MFDS-GMP-REG/제12조";
    const { container } = renderWithAuth(<DocumentsPage />, {
      api,
      path: "/documents?key=" + encodeURIComponent(key) + "&as_of=2025-01-01",
    });
    expect(await screen.findByText("제조업자는 기록을 5년 보관한다.")).toBeTruthy();
    expect(api.clauseAt).toHaveBeenCalledWith(key, "2025-01-01");
    expect(screen.getAllByText(/개정 · 현행/).length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: TEXT.source }).getAttribute("href")).toBe(
      "https://www.mfds.go.kr/x",
    );
    fireEvent.click(screen.getByRole("button", { name: "2024-08-01 개정 · 현행" }));
    await waitFor(() => expect(api.clauseAt).toHaveBeenLastCalledWith(key, "2024-08-01"));
    expect(await axeViolations(container)).toEqual([]);
  });

  it("no version on the day shows the nearest prior; two versions link to the diff", async () => {
    const at = example<ClauseAt>("clause_at");
    const prior = { ...(at.clause as object), text: "앞 판 본문", valid_to: "2024-08-01" };
    const older = { ...at.versions[0]!, version_id: "2021-03-01", valid_to: "2024-08-01" };
    const missing: ClauseAt = {
      ...at,
      found: false,
      clause: null,
      nearest_prior: prior,
      versions: [...at.versions, older],
    };
    const api = fakeApi({ clauseAt: vi.fn(async () => missing) });
    renderWithAuth(<DocumentsPage />, { api, path: "/documents?key=A%2FB%2F%EC%A0%9C1%EC%A1%B0" });
    expect(await screen.findByText("그 날짜에 유효한 판이 없어요.")).toBeTruthy();
    expect(screen.getByText("앞 판 본문")).toBeTruthy();
    expect(api.clauseAt).toHaveBeenCalledWith("A/B/제1조", undefined);
    const link = screen.getByRole("link", { name: TEXT.compare });
    expect(link.getAttribute("href")).toBe(
      "/diff?key=A%2FB%2F%EC%A0%9C1%EC%A1%B0&from=2021-03-01&to=2024-08-01",
    );
  });

  it("the key form sets the query; the document filter refetches; no key -> no call", async () => {
    const api = fakeApi();
    renderWithAuth(<DocumentsPage />, { api, path: "/documents" });
    expect(await screen.findByText("MFDS / MFDS-GMP-REG")).toBeTruthy();
    expect(api.clauseAt).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("기관"), { target: { value: "fda" } });
    fireEvent.click(screen.getAllByRole("button", { name: TEXT.apply })[1] as HTMLElement);
    await waitFor(() =>
      expect(api.documents).toHaveBeenLastCalledWith({ agency: "FDA", cursor: null }),
    );
    fireEvent.change(screen.getByLabelText("clause_key"), { target: { value: " X/Y/제2조 " } });
    fireEvent.change(screen.getByLabelText("기준일"), { target: { value: "2026-01-01" } });
    fireEvent.click(screen.getAllByRole("button", { name: TEXT.apply })[0] as HTMLElement);
    await waitFor(() => expect(api.clauseAt).toHaveBeenCalledWith("X/Y/제2조", "2026-01-01"));
  });
});

describe("diff (screen 3)", () => {
  const path = "/diff?key=MFDS%2FMFDS-GMP-REG%2F%EC%A0%9C12%EC%A1%B0&from=2021-03-01&to=2024-08-01";

  it("draws [-…] and [+…] with the change badge and evidence", async () => {
    const { container } = renderWithAuth(<DiffPage />, { path });
    expect(await screen.findByText("[-3년]")).toBeTruthy();
    expect(screen.getByText("[-3년]").tagName).toBe("DEL");
    expect(screen.getByText("[+5년]").tagName).toBe("INS");
    expect(screen.getByText("실질 변경")).toBeTruthy();
    expect(screen.getByText("기간 변경")).toBeTruthy();
    expect(screen.getByText("앞 판 조항 번호: MFDS/MFDS-GMP-REG/제11조")).toBeTruthy();
    expect(await axeViolations(container)).toEqual([]);
  });

  it("no change row says so; no params -> no call; the form sets them", async () => {
    const diff = { ...example<ClauseDiff>("clause_diff"), change: null };
    const api = fakeApi({ clauseDiff: vi.fn(async () => diff) });
    renderWithAuth(<DiffPage />, { api, path: "/diff" });
    expect(api.clauseDiff).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("clause_key"), { target: { value: "A/B/제1조" } });
    fireEvent.change(screen.getByLabelText("앞 판"), { target: { value: "2021-03-01" } });
    fireEvent.change(screen.getByLabelText("뒤 판"), { target: { value: "2024-08-01" } });
    fireEvent.click(screen.getByRole("button", { name: TEXT.compare }));
    expect(await screen.findByText(/변경 기록\(clause_change\)이 없어요/)).toBeTruthy();
    expect(screen.getByText("분류 없음")).toBeTruthy();
    expect(api.clauseDiff).toHaveBeenCalledWith("A/B/제1조", "2021-03-01", "2024-08-01");
  });

  it("a 404 shows the message", async () => {
    const error = new ApiError(404, "NOT_FOUND", "조항을 찾지 못했어요.");
    renderWithAuth(<DiffPage />, {
      api: fakeApi({ clauseDiff: vi.fn(async () => Promise.reject(error)) }),
      path,
    });
    expect(await screen.findByText("조항을 찾지 못했어요.")).toBeTruthy();
  });
});

describe("review box (screen 4)", () => {
  const items = example<Reviews>("reviews").items;

  it("lists every kind (unknown too), decides with memo and PR link by button", async () => {
    const api = fakeApi();
    const { container } = renderWithAuth(<ReviewsPage />, { api });
    expect(await screen.findByText("same_label_changed")).toBeTruthy();
    expect(screen.getByText("future_kind")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("메모"), { target: { value: "  확인함  " } });
    fireEvent.change(screen.getByLabelText("PR 링크"), {
      target: { value: "https://github.com/o/r/pull/1" },
    });
    fireEvent.click(screen.getAllByRole("button", { name: TEXT.approve })[0] as HTMLElement);
    await waitFor(() =>
      expect(api.decide).toHaveBeenCalledWith("rv-0123456789abcdef01234567", {
        decision: "approve",
        memo: "확인함",
        pr_url: "https://github.com/o/r/pull/1",
      }),
    );
    expect(await screen.findByText(/기록했어요/)).toBeTruthy();
    expect(await axeViolations(container)).toEqual([]);
  });

  it("keyboard: j moves, a approves, r rejects; keys inside a text field do nothing", async () => {
    const api = fakeApi();
    renderWithAuth(<ReviewsPage />, { api });
    await screen.findByText("future_kind");
    fireEvent.keyDown(screen.getByLabelText("메모"), { key: "a" });
    expect(api.decide).not.toHaveBeenCalled();
    fireEvent.keyDown(window, { key: "j" });
    fireEvent.keyDown(window, { key: "j" });
    fireEvent.keyDown(window, { key: "r" });
    await waitFor(() => expect(api.decide).toHaveBeenCalledWith("rv-x", { decision: "reject" }));
    fireEvent.keyDown(window, { key: "k" });
    await waitFor(() => expect(screen.getByText(/기록했어요/)).toBeTruthy());
    fireEvent.keyDown(window, { key: "a" });
    await waitFor(() =>
      expect(api.decide).toHaveBeenLastCalledWith("rv-0123456789abcdef01234567", {
        decision: "approve",
      }),
    );
    fireEvent.keyDown(window, { key: "a", ctrlKey: true });
    expect(api.decide).toHaveBeenCalledTimes(2);
  });

  it("memo-only needs text; a refused decision shows the reason; filters reset the page", async () => {
    const error = new ApiError(403, "FORBIDDEN", "권한이 없어요.");
    const api = fakeApi({ decide: vi.fn(async () => Promise.reject(error)) });
    renderWithAuth(<ReviewsPage />, { api });
    await screen.findByText("future_kind");
    const memoButtons = screen.getAllByRole("button", { name: TEXT.memoOnly });
    expect((memoButtons[0] as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("메모"), { target: { value: "메모" } });
    fireEvent.click(memoButtons[1] as HTMLElement);
    expect(await screen.findByText("권한이 없어요.")).toBeTruthy();
    expect(api.decide).toHaveBeenCalledWith("rv-x", { decision: "memo", memo: "메모" });
    fireEvent.change(screen.getByLabelText("kind"), { target: { value: "tbox_violation" } });
    fireEvent.change(screen.getByLabelText("상태"), { target: { value: "all" } });
    await waitFor(() =>
      expect(api.reviews).toHaveBeenLastCalledWith({
        kind: "tbox_violation",
        state: "all",
        cursor: null,
      }),
    );
  });

  it("downloads a manifest draft for the picked items", async () => {
    const save = vi.fn();
    renderWithAuth(<ReviewsPage save={save} now={() => new Date("2026-12-06T01:02:03.456Z")} />);
    await screen.findByText("future_kind");
    const make = screen.getByRole("button", { name: /매니페스트 JSON 만들기/ });
    expect((make as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getAllByRole("checkbox")[0] as HTMLElement);
    fireEvent.change(screen.getByLabelText("동작"), { target: { value: "invalidate" } });
    fireEvent.click(make);
    expect(save).toHaveBeenCalledTimes(1);
    const [blob, name] = save.mock.calls[0] as [Blob, string];
    expect(name).toBe("manifest_manual-2026-12-06_invalidate.json");
    const body = JSON.parse(await blob.text());
    expect(body.items).toHaveLength(1);
    expect(body.items[0]).toMatchObject({ doc_id: "FDA-Q7", action: "invalidate" });
    expect(await screen.findByText("매니페스트 초안 1건을 내려받았어요.")).toBeTruthy();
  });

  it("manifestDraft, sourceOf and needsPr", () => {
    const first = items[0] as ReviewItem;
    const clauseItem: ReviewItem = {
      ...first,
      target: {
        doc_id: "D-1",
        version_id: "2024-08-01",
        clause_ver_id: "MFDS/D-1/제1조@2024-08-01",
      },
      payload: { s3_key: "raw/MFDS/D-1/x.pdf", file_sha: "ab" },
    };
    const draft = manifestDraft([clauseItem], "reprocess", new Date("2026-12-06T01:00:00Z"));
    expect(draft).toMatchObject({
      schema_version: "1.1",
      run_id: "manual-2026-12-06",
      trigger: "reprocess",
      created_at: "2026-12-06T01:00:00Z",
    });
    expect(draft.items[0]).toEqual({
      source: "MFDS",
      doc_id: "D-1",
      action: "ingest",
      s3_key: "raw/MFDS/D-1/x.pdf",
      file_sha: "ab",
      force_reprocess: true,
      version_id: "2024-08-01",
      reason: "review " + first.id + " (" + first.kind + ")",
    });
    expect(sourceOf({ ...first, payload: { source: "FDA" } })).toBe("FDA");
    expect(sourceOf({ ...first, payload: undefined })).toBe("");
    expect([needsPr("tbox_violation"), needsPr("topics_gap"), needsPr("impact")]).toEqual([
      true,
      true,
      false,
    ]);
  });

  it("shows the PR hint for TBox items and the PR link of a closed item", async () => {
    const tbox: ReviewItem = {
      ...(items[1] as ReviewItem),
      kind: "tbox_violation",
      decision: { decision: "approve", pr_url: "https://github.com/o/r/pull/9" },
    };
    renderWithAuth(<ReviewsPage />, {
      api: fakeApi({ reviews: vi.fn(async () => ({ items: [tbox], next_cursor: null })) }),
    });
    expect(await screen.findByText(TEXT.prHint)).toBeTruthy();
    expect(screen.getByText("PR: https://github.com/o/r/pull/9")).toBeTruthy();
  });
});

describe("revisions (screen 5)", () => {
  it("shows the runs, per-source state with structure change, and recent rows", async () => {
    const { container } = renderWithAuth(<RevisionsPage />);
    expect(await screen.findByText("COLLECT_PARTIAL")).toBeTruthy();
    expect(screen.getAllByText(TEXT.structureChanged).length).toBeGreaterThan(1);
    expect(await axeViolations(container)).toEqual([]);
  });

  it("empty lists", async () => {
    const empty: Revisions = {
      collect: null,
      ingest: null,
      sources: [],
      items: [],
      next_cursor: null,
    };
    renderWithAuth(<RevisionsPage />, { api: fakeApi({ revisions: vi.fn(async () => empty) }) });
    expect(await screen.findAllByText(TEXT.empty)).toHaveLength(2);
    expect(screen.getAllByText("실행 없음")).toHaveLength(2);
  });
});

describe("eval dashboard (screen 6)", () => {
  it("lists runs, opens failed items with the trace, compares two runs", async () => {
    const api = fakeApi();
    const { container } = renderWithAuth(<EvalPage />, { api });
    expect(
      await screen.findByRole("rowheader", { name: "eval-qa-20261206T010000Z-def5678" }),
    ).toBeTruthy();
    fireEvent.click(screen.getAllByRole("button", { name: "문항" })[1] as HTMLElement);
    expect(await screen.findByText("G01")).toBeTruthy();
    expect(api.evalRun).toHaveBeenCalledWith("eval-qa-20261205T010000Z-abc1234", {
      failed: true,
      cursor: null,
    });
    expect(screen.getByText("유형별 점수")).toBeTruthy();
    expect(screen.getByText(/search_clauses/)).toBeTruthy();
    fireEvent.click(screen.getByLabelText("실패 문항만"));
    await waitFor(() =>
      expect(api.evalRun).toHaveBeenLastCalledWith("eval-qa-20261205T010000Z-abc1234", {
        failed: false,
        cursor: null,
      }),
    );
    const compare = screen.getByRole("button", { name: TEXT.compare });
    expect((compare as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("A"), {
      target: { value: "eval-qa-20261205T010000Z-abc1234" },
    });
    fireEvent.change(screen.getByLabelText("B"), {
      target: { value: "eval-qa-20261206T010000Z-def5678" },
    });
    fireEvent.click(compare);
    expect(await screen.findByText(/고쳐짐 1 · 깨짐 1/)).toBeTruthy();
    expect(await axeViolations(container)).toEqual([]);
  });

  it("no runs and a failing run read", async () => {
    const error = new ApiError(503, "UNAVAILABLE", "잠시 뒤 다시 시도해 주세요.");
    renderWithAuth(<EvalPage />, {
      api: fakeApi({ evalRuns: vi.fn(async () => Promise.reject(error)) }),
    });
    expect(await screen.findByText("잠시 뒤 다시 시도해 주세요.")).toBeTruthy();
  });

  it("empty run list", async () => {
    renderWithAuth(<EvalPage />, {
      api: fakeApi({ evalRuns: vi.fn(async () => ({ items: [], next_cursor: null })) }),
    });
    expect(await screen.findByText(TEXT.empty)).toBeTruthy();
  });
});

describe("admin (screen 7)", () => {
  it("shows models (view only), sources and the user's role", async () => {
    const api = as("admin");
    const { container } = renderWithAuth(<AdminPage />, { api });
    expect(await screen.findByRole("rowheader", { name: "query" })).toBeTruthy();
    expect(screen.getByText(TEXT.viewOnly)).toBeTruthy();
    expect(screen.getByText(TEXT.roleChange)).toBeTruthy();
    expect(await screen.findByText("국가법령정보센터")).toBeTruthy();
    expect(screen.getByText("tester: admin (그룹 admin)")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /저장|바꾸기/ })).toBeNull();
    expect(await axeViolations(container)).toEqual([]);
  });

  it("a failing model read shows the error and the rest still draws", async () => {
    const error = new ApiError(403, "FORBIDDEN", "권한이 없어요.");
    renderWithAuth(<AdminPage />, {
      api: as("admin", { adminModels: vi.fn(async () => Promise.reject(error)) }),
    });
    expect(await screen.findByText("권한이 없어요.")).toBeTruthy();
    expect(await screen.findByText("국가법령정보센터")).toBeTruthy();
  });
});
