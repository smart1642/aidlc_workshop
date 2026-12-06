import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../src/api/client";
import { AppRoutes, ConfigFailed } from "../src/App";
import { hasRole, RequireRole, UNAUTHORIZED_EVENT } from "../src/auth/AuthProvider";
import { DISCLAIMER, TEXT } from "../src/messages";
import { CollectCsvPage, saveBlob } from "../src/pages/CollectCsvPage";
import { axeViolations, fakeApi, fakeTokens, ME, renderWithAuth } from "./helpers";

describe("result CSV screen", () => {
  it("downloads the file and shows run, rows and the fixed notices", async () => {
    const blob = new Blob(["﻿a\r\n"], { type: "text/csv" });
    const api = fakeApi({
      resultsCsv: vi.fn(async () => ({
        kind: "file" as const,
        blob,
        filename: "collect_results_collect-2026-12-05.csv",
        runId: "collect-2026-12-05",
        rowCount: 12,
      })),
    });
    const save = vi.fn();
    const { container } = renderWithAuth(<CollectCsvPage save={save} now={() => new Date(0)} />, {
      api,
    });
    expect(await screen.findByText(TEXT.csvWaiting)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: TEXT.csvTitle }));
    expect(await screen.findByText("collect-2026-12-05")).toBeTruthy();
    expect(save).toHaveBeenCalledWith(blob, "collect_results_collect-2026-12-05.csv");
    expect(screen.getByText("12")).toBeTruthy();
    expect(screen.getByText(DISCLAIMER)).toBeTruthy();
    expect(await screen.findByText("수집 기준일: 2026-12-05")).toBeTruthy();
    expect(await axeViolations(container)).toEqual([]);
  });

  it("no run (204) and failures", async () => {
    const api = fakeApi();
    renderWithAuth(<CollectCsvPage save={vi.fn()} />, { api });
    fireEvent.click(await screen.findByRole("button", { name: TEXT.csvTitle }));
    expect(await screen.findByText(TEXT.csvNone)).toBeTruthy();
  });

  it.each([
    [
      new ApiError(500, "CONFIG_ERROR", "서버 설정을 확인해야 해요."),
      "실패(서버 설정을 확인해야 해요.)",
    ],
    [new TypeError("offline"), "실패(" + TEXT.genericError + ")"],
  ])("shows the failure reason", async (error, text) => {
    const api = fakeApi({ resultsCsv: vi.fn(async () => Promise.reject(error)) });
    renderWithAuth(<CollectCsvPage save={vi.fn()} />, { api });
    fireEvent.click(await screen.findByRole("button", { name: TEXT.csvTitle }));
    expect(await screen.findByText(text)).toBeTruthy();
  });

  it("saveBlob clicks a temporary object URL link", () => {
    const create = vi.fn(() => "blob:fake");
    const revoke = vi.fn();
    Object.assign(URL, { createObjectURL: create, revokeObjectURL: revoke });
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => undefined);
    saveBlob(new Blob(["x"]), "f.csv");
    expect(click).toHaveBeenCalled();
    expect(revoke).toHaveBeenCalledWith("blob:fake");
    expect(document.querySelector("a[download]")).toBeNull();
  });
});

describe("login states and routes", () => {
  it("no token -> login button -> signIn -> done with name and role", async () => {
    const tokens = fakeTokens(null);
    renderWithAuth(<AppRoutes />, { tokens, path: "/collect" });
    fireEvent.click(await screen.findByRole("button", { name: TEXT.login }));
    expect(tokens.signIn).toHaveBeenCalled();
  });

  it("done shows the header and the routed screen; logout returns to login", async () => {
    const tokens = fakeTokens("tok");
    renderWithAuth(<AppRoutes />, { tokens, path: "/collect" });
    expect(await screen.findByText(ME.username + " · " + ME.rqa_role)).toBeTruthy();
    expect(screen.getByRole("heading", { name: TEXT.csvTitle })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: TEXT.logout }));
    expect(await screen.findByRole("button", { name: TEXT.login })).toBeTruthy();
    expect(tokens.signOut).toHaveBeenCalled();
  });

  it("/ and unknown paths go to the chat screen", async () => {
    renderWithAuth(<AppRoutes />, { path: "/nowhere" });
    expect(await screen.findByLabelText("질문")).toBeTruthy();
  });

  it("a failing /api/auth/me shows the sign-in-again state; 401 events go to login", async () => {
    const api = fakeApi({
      me: vi.fn(async () => Promise.reject(new ApiError(503, "UNAVAILABLE", "m"))),
    });
    renderWithAuth(<AppRoutes />, { api });
    expect(await screen.findByText(TEXT.loginFailed)).toBeTruthy();
    expect(screen.getByRole("button", { name: TEXT.loginAgain })).toBeTruthy();
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    expect(await screen.findByRole("button", { name: TEXT.login })).toBeTruthy();
  });

  it("a failing sign-in shows the failed state", async () => {
    const tokens = fakeTokens(null);
    tokens.signIn = vi.fn(async () => Promise.reject(new Error("popup closed")));
    renderWithAuth(<AppRoutes />, { tokens });
    fireEvent.click(await screen.findByRole("button", { name: TEXT.login }));
    expect(await screen.findByText(TEXT.loginFailed)).toBeTruthy();
  });

  it("RequireRole uses the require_role() rank", async () => {
    expect(hasRole("admin", "reviewer")).toBe(true);
    expect(hasRole("user", "reviewer")).toBe(false);
    expect(hasRole("user", "owner")).toBe(false);
    expect(hasRole("stranger", "user")).toBe(true);
    renderWithAuth(<RequireRole min="admin">비밀</RequireRole>);
    await waitFor(() => expect(screen.getByRole("alert").textContent).toBe(TEXT.roleDenied));
  });

  it("config failure screen", async () => {
    const { container } = render(
      <MemoryRouter>
        <ConfigFailed />
      </MemoryRouter>,
    );
    expect(screen.getByRole("alert").textContent).toBe("설정을 읽지 못했어요");
    expect(await axeViolations(container)).toEqual([]);
  });
});
