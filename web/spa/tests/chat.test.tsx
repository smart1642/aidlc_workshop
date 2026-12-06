import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../src/api/client";
import { STREAM_CLOSED } from "../src/api/sse";
import { chatReducer, errorOf, initialState } from "../src/chat/useChat";
import { DISCLAIMER, REASON_TEXT, TEXT } from "../src/messages";
import { ChatPage } from "../src/pages/ChatPage";
import {
  axeViolations,
  fakeApi,
  fixture,
  QUERY_ID,
  renderWithAuth,
  SESSION,
  streamOf,
} from "./helpers";

function renderChat(api = fakeApi()) {
  const view = renderWithAuth(<ChatPage makeSessionId={() => SESSION} />, { api });
  return view;
}

async function ask(question = "일탈 보고 기한은?") {
  const box = await screen.findByLabelText("질문");
  fireEvent.change(box, { target: { value: question } });
  fireEvent.keyDown(box, { key: "Enter" });
}

describe("chat screen", () => {
  it("answers with chips, stages, confidence, [n] button, card and fixed notices", async () => {
    const { api, container } = renderChat();
    await ask("  일탈 보고 기한은?  ");
    await screen.findByRole("article", { name: "인용 1" });
    expect(api.chat).toHaveBeenCalledWith(
      { question: "일탈 보고 기한은?", session_id: SESSION },
      expect.any(AbortSignal),
    );
    expect(screen.getByText("오늘 기준 2026-03-01")).toBeTruthy();
    expect(screen.getByText("라우터(도구 1회) ✓")).toBeTruthy();
    const live = container.querySelector('[aria-live="polite"]') as HTMLElement;
    expect(live.textContent).toContain("품질책임자");
    expect(live.textContent).toContain("확신도 보통");
    expect(live.textContent).not.toContain("질의 처리"); // stages are outside the live region
    expect(live.textContent).not.toContain(DISCLAIMER);
    expect(screen.getByText(DISCLAIMER)).toBeTruthy();
    expect(await screen.findByText("수집 기준일: 2026-12-05")).toBeTruthy();

    fireEvent.click(within(live).getByRole("button", { name: "인용 1번으로 이동" }));
    const card = screen.getByRole("article", { name: "인용 1" });
    await waitFor(() => expect(document.activeElement).toBe(card));
    expect(card.className).toContain("card-highlight");
    expect(await axeViolations(container)).toEqual([]);
  });

  it("opens the original text panel through /api/clauses", async () => {
    const { api } = renderChat();
    await ask();
    fireEvent.click(await screen.findByRole("button", { name: "원문" }));
    const panel = await screen.findByRole("complementary", { name: "조항 원문" });
    await within(panel).findByText("제조업자는 기록을 3년간 보관하여야 한다.");
    expect(api.clause).toHaveBeenCalledWith("MFDS/MFDS-GMP-REG/제12조의2@2024-08-01");
    expect(panel.querySelector("td")?.getAttribute("colspan")).toBe("2");
    expect(panel.querySelector("script")).toBeNull();
    fireEvent.click(within(panel).getByRole("button", { name: "닫기" }));
    expect(screen.queryByRole("complementary")).toBeNull();
  });

  it("shows a clause error in the panel", async () => {
    const api = fakeApi({
      clause: vi.fn(async () => {
        throw new ApiError(404, "NOT_FOUND", "찾을 수 없어요.");
      }),
    });
    renderChat(api);
    await ask();
    fireEvent.click(await screen.findByRole("button", { name: "원문" }));
    expect(await screen.findByText("찾을 수 없어요.")).toBeTruthy();
  });

  it.each([
    ["no_evidence", REASON_TEXT.no_evidence],
    ["out_of_scope", REASON_TEXT.out_of_scope],
  ])("cannot answer (%s) shows the reason text", async (name, text) => {
    const api = fakeApi({
      chat: vi.fn(async () => ({ queryId: QUERY_ID, body: streamOf(fixture(name)) })),
    });
    const { container } = renderChat(api);
    await ask();
    const live = container.querySelector('[aria-live="polite"]') as HTMLElement;
    await waitFor(() => expect(live.textContent).toContain(text));
    expect(live.textContent).toContain(TEXT.cannotAnswer);
    expect(screen.queryByRole("article")).toBeNull();
  });

  it("abort shows the stop text and asks again", async () => {
    const chat = vi.fn(async () => ({ queryId: QUERY_ID, body: streamOf(fixture("abort")) }));
    renderChat(fakeApi({ chat }));
    await ask();
    fireEvent.click(await screen.findByRole("button", { name: TEXT.askAgain }));
    await waitFor(() => expect(chat).toHaveBeenCalledTimes(2));
    expect(screen.getByText(TEXT.aborted)).toBeTruthy();
  });

  it("an error event shows the message, retry and the query id", async () => {
    renderChat(
      fakeApi({
        chat: vi.fn(async () => ({ queryId: QUERY_ID, body: streamOf(fixture("error")) })),
      }),
    );
    await ask();
    expect(await screen.findByText("잠시 후 다시 시도해 주세요.")).toBeTruthy();
    expect(screen.getByRole("button", { name: TEXT.retry })).toBeTruthy();
    expect(screen.getByText("문의 번호 " + QUERY_ID)).toBeTruthy();
  });

  it("a cut stream becomes a retryable error", async () => {
    const ok = fixture("ok");
    const cut = ok.slice(0, ok.indexOf("event: final"));
    renderChat(
      fakeApi({ chat: vi.fn(async () => ({ queryId: QUERY_ID, body: streamOf(cut, 11) })) }),
    );
    await ask();
    expect(await screen.findByText(STREAM_CLOSED.message as string)).toBeTruthy();
    expect(screen.getByRole("button", { name: TEXT.retry })).toBeTruthy();
  });

  it("an HTTP 400 is a non-retryable error with its message", async () => {
    const chat = vi.fn(async () => {
      throw new ApiError(400, "INVALID", "요청이 잘못됐어요.", "question", "q-400");
    });
    renderChat(fakeApi({ chat }));
    await ask();
    expect(await screen.findByText("요청이 잘못됐어요.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: TEXT.retry })).toBeNull();
    expect(screen.getByText("문의 번호 q-400")).toBeTruthy();
  });

  it("stop (Esc) aborts the stream, calls /stop and shows the stopped state", async () => {
    const hanging = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(fixture("ok").split("\n\n")[0] + "\n\n"));
      },
    });
    const api = fakeApi({ chat: vi.fn(async () => ({ queryId: QUERY_ID, body: hanging })) });
    renderChat(api);
    await ask();
    await screen.findByText("질의 처리 진행 중");
    fireEvent.keyDown(screen.getByLabelText("질문"), { key: "Escape" });
    expect(await screen.findByText(TEXT.stopped)).toBeTruthy();
    expect(api.stop).toHaveBeenCalledWith(SESSION);
  });

  it("new chat resets the screen; empty questions are not sent", async () => {
    const { api } = renderChat();
    const box = await screen.findByLabelText("질문");
    fireEvent.change(box, { target: { value: "   " } });
    fireEvent.keyDown(box, { key: "Enter" });
    expect(api.chat).not.toHaveBeenCalled();
    await ask();
    await screen.findByRole("article");
    fireEvent.click(screen.getByRole("button", { name: TEXT.newChat }));
    expect(screen.queryByRole("article")).toBeNull();
  });

  it("hints that the DB may be waking after 5 seconds without events", async () => {
    vi.useFakeTimers();
    try {
      const api = fakeApi({ chat: vi.fn(() => new Promise<never>(() => undefined)) });
      renderChat(api);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10);
      });
      const box = screen.getByLabelText("질문");
      fireEvent.change(box, { target: { value: "질문" } });
      fireEvent.click(screen.getByRole("button", { name: TEXT.send }));
      expect(screen.getByText("보내는 중")).toBeTruthy();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5001);
      });
      expect(screen.getByText(TEXT.slowHint)).toBeTruthy();
      fireEvent.click(screen.getByRole("button", { name: TEXT.stop }));
      expect(screen.getByText(TEXT.stopped)).toBeTruthy();
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("chat reducer", () => {
  it("ignores late events after stop and keeps the last state per node", () => {
    let s = chatReducer(initialState(SESSION), { kind: "send", question: "q" });
    s = chatReducer(s, {
      kind: "event",
      event: { type: "stage", node: "compose", status: "start" },
    });
    s = chatReducer(s, {
      kind: "event",
      event: { type: "stage", node: "compose", status: "done" },
    });
    s = chatReducer(s, {
      kind: "event",
      event: { type: "stage", node: "compose", status: "start" },
    });
    expect(s.stages.compose).toEqual({ status: "start" });
    s = chatReducer(s, { kind: "stopped" });
    expect(s.status).toBe("stopped");
    const after = chatReducer(s, { kind: "event", event: { type: "abort", reason: "time_limit" } });
    expect(after).toBe(s);
    expect(chatReducer(s, { kind: "slow" })).toBe(s);
    expect(chatReducer(s, { kind: "stopped" })).toBe(s);
    expect(chatReducer(s, { kind: "fail", error: errorOf(new Error("x")).error })).toBe(s);
  });

  it("errorOf maps ApiError and unknown failures", () => {
    expect(errorOf(new ApiError(503, "UNAVAILABLE", "m", "d", "q"))).toEqual({
      error: { code: "UNAVAILABLE", message: "m", detail: "d", retryable: true },
      queryId: "q",
    });
    expect(errorOf("boom").error).toMatchObject({
      code: "UNAVAILABLE",
      detail: "network",
      retryable: true,
    });
  });
});
