// Q19 pattern approval screen (11-web.md 9.1): drafts with rate and samples, a decision posts the
// shown rule_hash, the approval shows the patch to copy / save; nothing is applied by the web.
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../src/api/client";
import { createEndpoints } from "../src/api/endpoints";
import { AppRoutes } from "../src/App";
import { TEXT } from "../src/messages";
import { DateRulesPage, rateText } from "../src/pages/DateRulesPage";
import type { AdminDateRules } from "../src/types/api_admin_date_rules";
import type { AdminDateRulesDecision } from "../src/types/api_admin_date_rules_decision";
import { axeViolations, example, fakeApi, ME, renderWithAuth } from "./helpers";

const VIEW = example<AdminDateRules>("admin_date_rules");
const MFDS = VIEW.items.find((i) => i.site_code === "MFDS")!;
const APPROVED = example<AdminDateRulesDecision>("admin_date_rules_decision");

function card(site: string): HTMLElement {
  return screen.getByRole("article", { name: new RegExp("^" + site + " ") });
}

describe("pattern approval (screen 8)", () => {
  it("shows drafts, rate and samples; approve shows the patch to copy and save", async () => {
    const api = fakeApi();
    const save = vi.fn();
    const copy = vi.fn(async () => undefined);
    const { container } = renderWithAuth(<DateRulesPage save={save} copy={copy} />, { api });
    expect(await screen.findByText(TEXT.patternNote)).toBeTruthy();
    const mfds = await screen.findByRole("heading", { name: /^MFDS/ });
    expect(mfds).toBeTruthy();
    expect(screen.getByRole("table", { name: "MFDS 표본 행" })).toBeTruthy();
    const box = card("MFDS");
    fireEvent.change(box.querySelector("textarea") as HTMLElement, {
      target: { value: " 표본 확인 " },
    });
    fireEvent.click(box.querySelectorAll("button")[0] as HTMLElement);
    await waitFor(() =>
      expect(api.dateRulesDecision).toHaveBeenCalledWith("MFDS", {
        rule_hash: MFDS.rule_hash,
        decision: "approve",
        memo: "표본 확인",
      }),
    );
    const patch = await screen.findByLabelText("패치 글");
    expect(patch.textContent).toContain("+      approved: true");
    fireEvent.click(screen.getByRole("button", { name: TEXT.patchCopy }));
    expect(await screen.findByText(new RegExp(TEXT.copied))).toBeTruthy();
    expect(copy).toHaveBeenCalledWith(APPROVED.patch);
    fireEvent.click(screen.getByRole("button", { name: TEXT.patchSave }));
    const [blob, name] = save.mock.calls[0] as [Blob, string];
    expect(name).toBe("rqa-date-rules-MFDS-" + APPROVED.rule_hash + ".patch");
    expect(await blob.text()).toBe(APPROVED.patch);
    fireEvent.click(screen.getByRole("button", { name: TEXT.bodyCopy }));
    await waitFor(() => expect(copy).toHaveBeenLastCalledWith(APPROVED.pr_body));
    expect(await axeViolations(container)).toEqual([]);
  });

  it("reject records without a patch", async () => {
    const rejected = { ...APPROVED, decision: "reject" as const, patch: null, pr_body: null };
    const api = fakeApi({ dateRulesDecision: vi.fn(async () => rejected) });
    renderWithAuth(<DateRulesPage copy={vi.fn(async () => Promise.reject(new Error("no")))} />, {
      api,
    });
    await screen.findByRole("heading", { name: /^MFDS/ });
    fireEvent.click(card("MFDS").querySelectorAll("button")[1] as HTMLElement);
    expect(await screen.findByText(TEXT.recorded + " MFDS · reject")).toBeTruthy();
    expect(screen.queryByLabelText("패치 글")).toBeNull();
  });

  it("stale hash error; approved rules cannot be approved again", async () => {
    const stale = new ApiError(400, "INVALID", "규칙이 바뀌었어요. 새로 불러오세요.", "rule_hash");
    const approved: AdminDateRules = {
      ...VIEW,
      items: [
        { ...MFDS, approved: true },
        { ...MFDS, site_code: "FDA" },
      ],
    };
    const api = fakeApi({
      dateRules: vi.fn(async () => approved),
      dateRulesDecision: vi.fn(async () => Promise.reject(stale)),
    });
    renderWithAuth(<DateRulesPage />, { api });
    await screen.findByRole("heading", { name: /^MFDS/ });
    const mfdsButtons = card("MFDS").querySelectorAll("button");
    expect((mfdsButtons[0] as HTMLButtonElement).disabled).toBe(true);
    expect((mfdsButtons[2] as HTMLButtonElement).disabled).toBe(true);
    const fda = card("FDA");
    fireEvent.change(fda.querySelector("input") as HTMLElement, {
      target: { value: "https://github.com/o/r/pull/7" },
    });
    fireEvent.click(fda.querySelectorAll("button")[2] as HTMLElement);
    expect(await screen.findByText("규칙이 바뀌었어요. 새로 불러오세요.")).toBeTruthy();
    expect(api.dateRulesDecision).toHaveBeenCalledWith("FDA", {
      rule_hash: MFDS.rule_hash,
      decision: "memo",
      pr_url: "https://github.com/o/r/pull/7",
    });
  });

  it("copy failure text", async () => {
    renderWithAuth(<DateRulesPage copy={vi.fn(async () => Promise.reject(new Error("x")))} />);
    await screen.findByRole("heading", { name: /^MFDS/ });
    fireEvent.click(card("MFDS").querySelectorAll("button")[0] as HTMLElement);
    fireEvent.click(await screen.findByRole("button", { name: TEXT.patchCopy }));
    expect(await screen.findByText(new RegExp(TEXT.copyFailed))).toBeTruthy();
  });

  it("empty list, no samples, rate text", async () => {
    renderWithAuth(<DateRulesPage />, {
      api: fakeApi({
        dateRules: vi.fn(async () => ({ schema_version: null, run_id: null, items: [] })),
      }),
    });
    expect(await screen.findByText(TEXT.empty)).toBeTruthy();
    expect([rateText(null), rateText(0.5), rateText(1)]).toEqual(["-", "50.0%", "100.0%"]);
  });

  it("users do not see the screen; reviewers do", async () => {
    const user = fakeApi();
    renderWithAuth(<AppRoutes />, { api: user, path: "/patterns" });
    await waitFor(() => expect(screen.getByRole("alert").textContent).toBe(TEXT.roleDenied));
    expect(user.dateRules).not.toHaveBeenCalled();
  });

  it("reviewer opens it from the menu path", async () => {
    const api = fakeApi({ me: vi.fn(async () => ({ ...ME, rqa_role: "reviewer" })) });
    renderWithAuth(<AppRoutes />, { api, path: "/patterns" });
    expect(await screen.findByRole("heading", { name: "패턴 승인" })).toBeTruthy();
  });

  it("endpoints: GET view, POST decision with the encoded site code", async () => {
    const request = vi.fn(async () => Response.json(APPROVED));
    const api = createEndpoints({ request });
    await api.dateRules();
    await api.dateRulesDecision("OTH-AU", { rule_hash: "0".repeat(16), decision: "reject" });
    expect(request.mock.calls).toEqual([
      ["/api/admin/sources/date-rules"],
      [
        "/api/admin/sources/OTH-AU/date-rules/decision",
        { method: "POST", body: { rule_hash: "0".repeat(16), decision: "reject" } },
      ],
    ]);
  });
});
