// Chat state machine (11-web.md 2.3): idle -> sending -> streaming -> answered |
// cannot_answer | aborted | error | stopped. The stream is managed here, not by TanStack Query.
import { useCallback, useEffect, useReducer, useRef } from "react";
import { ApiError } from "../api/client";
import type { Endpoints } from "../api/endpoints";
import { readSse } from "../api/sse";
import { SLOW_HINT_MS } from "../constants";
import type { Abort, Final, Meta, SseEvent } from "../types/sse_events";

export type ChatStatus =
  "idle" | "sending" | "streaming" | "answered" | "cannot_answer" | "aborted" | "error" | "stopped";

export interface ChatError {
  code: string;
  message: string;
  detail?: string;
  retryable: boolean;
}

export interface StageState {
  status: string;
  toolCalls?: number;
}

export interface ChatState {
  status: ChatStatus;
  sessionId: string;
  question: string;
  stages: Record<string, StageState>;
  meta: Meta | null;
  final: Final | null;
  abort: Abort | null;
  error: ChatError | null;
  queryId: string | null;
  slow: boolean;
}

type Action =
  | { kind: "send"; question: string }
  | { kind: "query_id"; queryId: string | null }
  | { kind: "event"; event: SseEvent }
  | { kind: "fail"; error: ChatError; queryId?: string | null }
  | { kind: "slow" }
  | { kind: "stopped" }
  | { kind: "new"; sessionId: string };

export function newSessionId(): string {
  return globalThis.crypto.randomUUID();
}

export function initialState(sessionId: string): ChatState {
  return {
    status: "idle",
    sessionId,
    question: "",
    stages: {},
    meta: null,
    final: null,
    abort: null,
    error: null,
    queryId: null,
    slow: false,
  };
}

export function isBusy(status: ChatStatus): boolean {
  return status === "sending" || status === "streaming";
}

export function chatReducer(state: ChatState, action: Action): ChatState {
  switch (action.kind) {
    case "send":
      return { ...initialState(state.sessionId), status: "sending", question: action.question };
    case "query_id":
      return { ...state, queryId: action.queryId };
    case "slow":
      return state.status === "sending" ? { ...state, slow: true } : state;
    case "stopped":
      return isBusy(state.status) ? { ...state, status: "stopped" } : state;
    case "new":
      return initialState(action.sessionId);
    case "fail":
      if (!isBusy(state.status)) return state;
      return {
        ...state,
        status: "error",
        error: action.error,
        queryId: action.queryId ?? state.queryId,
      };
    case "event":
      return applyEvent(state, action.event);
  }
}

function applyEvent(state: ChatState, event: SseEvent): ChatState {
  if (!isBusy(state.status)) return state; // late events after stop / end
  switch (event.type) {
    case "stage": {
      // Only the last state per node is drawn (a re-compose sends the same node again).
      const stage: StageState = { status: event.status };
      if (typeof event.tool_calls === "number") stage.toolCalls = event.tool_calls;
      return { ...state, status: "streaming", stages: { ...state.stages, [event.node]: stage } };
    }
    case "meta":
      return { ...state, status: "streaming", meta: event };
    case "final":
      return { ...state, status: event.cannot_answer ? "cannot_answer" : "answered", final: event };
    case "abort":
      return { ...state, status: "aborted", abort: event };
    case "error":
      return {
        ...state,
        status: "error",
        error: {
          code: event.code,
          message: event.message ?? "",
          detail: event.detail,
          retryable: event.retryable,
        },
      };
  }
}

export function errorOf(e: unknown): { error: ChatError; queryId: string | null } {
  if (e instanceof ApiError) {
    return {
      error: { code: e.code, message: e.message, detail: e.detail, retryable: e.retryable },
      queryId: e.queryId,
    };
  }
  return {
    error: { code: "UNAVAILABLE", message: "", detail: "network", retryable: true },
    queryId: null,
  };
}

export function useChat(api: Endpoints, makeSessionId: () => string = newSessionId) {
  const [state, dispatch] = useReducer(chatReducer, undefined, () => initialState(makeSessionId()));
  const controller = useRef<AbortController | null>(null);
  const slowTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clearSlow = () => {
    if (slowTimer.current !== null) clearTimeout(slowTimer.current);
    slowTimer.current = null;
  };

  const send = useCallback(
    async (question: string) => {
      const text = question.trim();
      if (text === "" || controller.current !== null) return;
      const abort = new AbortController();
      controller.current = abort;
      dispatch({ kind: "send", question: text });
      slowTimer.current = setTimeout(() => dispatch({ kind: "slow" }), SLOW_HINT_MS);
      try {
        const stream = await api.chat(
          { question: text, session_id: state.sessionId },
          abort.signal,
        );
        dispatch({ kind: "query_id", queryId: stream.queryId });
        await readSse(
          stream.body,
          (event) => {
            clearSlow();
            dispatch({ kind: "event", event });
          },
          abort.signal,
        );
      } catch (e) {
        if (!abort.signal.aborted) dispatch({ kind: "fail", ...errorOf(e) });
      } finally {
        clearSlow();
        if (controller.current === abort) controller.current = null;
      }
    },
    [api, state.sessionId],
  );

  const stop = useCallback(() => {
    const current = controller.current;
    if (current === null) return;
    controller.current = null;
    current.abort();
    clearSlow();
    dispatch({ kind: "stopped" });
    api.stop(state.sessionId).catch(() => undefined); // best effort (11-web.md 4.2)
  }, [api, state.sessionId]);

  const newConversation = useCallback(() => {
    stop();
    dispatch({ kind: "new", sessionId: makeSessionId() });
  }, [stop, makeSessionId]);

  useEffect(() => () => controller.current?.abort(), []);

  return { state, send, stop, newConversation };
}
