import { describe, expect, it, vi } from "vitest";
import {
  ApiError,
  createApiClient,
  errorFrom,
  HASH_HEADER,
  sha256Hex,
  TOKEN_HEADER,
} from "../src/api/client";
import type { TokenSource } from "../src/auth/tokens";

const EMPTY_SHA = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";

function tokens(values: (string | null)[]): TokenSource & { calls: boolean[] } {
  const calls: boolean[] = [];
  return {
    calls,
    getToken: async (force = false) => {
      calls.push(force);
      return values[Math.min(calls.length - 1, values.length - 1)] ?? null;
    },
    signIn: async () => undefined,
    signOut: async () => undefined,
  };
}

type FetchMock = { mock: { calls: unknown[][] } };

function initOf(fetcher: FetchMock, call: number): RequestInit {
  return fetcher.mock.calls[call]?.[1] as RequestInit;
}

function headersOf(fetcher: FetchMock, call: number): Record<string, string> {
  const init = initOf(fetcher, call);
  return init.headers as Record<string, string>;
}

describe("fetch wrapper", () => {
  it("hashes like SHA-256 hex", async () => {
    expect(await sha256Hex("")).toBe(EMPTY_SHA);
    expect(await sha256Hex("abc")).toBe(
      "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
    );
  });

  it("sends the token header; GET has no body hash, POST hashes the exact body", async () => {
    const fetcher = vi.fn(async () => new Response("{}", { status: 200 }));
    const client = createApiClient({ tokens: tokens(["t1"]), fetcher });
    await client.request("/api/auth/me");
    expect(headersOf(fetcher, 0)).toEqual({ [TOKEN_HEADER]: "t1" });

    await client.request("/api/chat", { method: "post", body: { question: "질문" } });
    const init = initOf(fetcher, 1);
    expect(init.method).toBe("POST");
    expect(init.body).toBe('{"question":"질문"}');
    expect(headersOf(fetcher, 1)[HASH_HEADER]).toBe(await sha256Hex('{"question":"질문"}'));
    expect(headersOf(fetcher, 1)["Content-Type"]).toBe("application/json");

    await client.request("/api/chat/x/stop", { method: "POST" });
    expect(headersOf(fetcher, 2)[HASH_HEADER]).toBe(EMPTY_SHA);
  });

  it("refreshes the token on 401, recomputes the hash and retries once", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response("", { status: 401 }))
      .mockResolvedValueOnce(new Response("ok", { status: 200 }));
    const digest = vi.fn(async (text: string) => "h:" + text.length);
    const source = tokens(["old", "new"]);
    const onUnauthorized = vi.fn();
    const client = createApiClient({ tokens: source, fetcher, digest, onUnauthorized });
    const response = await client.request("/api/chat", { method: "POST", body: { a: 1 } });
    expect(await response.text()).toBe("ok");
    expect(source.calls).toEqual([false, true]);
    expect(digest).toHaveBeenCalledTimes(2);
    expect(headersOf(fetcher, 1)[TOKEN_HEADER]).toBe("new");
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("goes back to login when the retry is 401 too", async () => {
    const fetcher = vi.fn(async () => new Response("", { status: 401 }));
    const onUnauthorized = vi.fn();
    const client = createApiClient({ tokens: tokens(["a", "b"]), fetcher, onUnauthorized });
    await expect(client.request("/api/auth/me")).rejects.toMatchObject({
      status: 401,
      code: "FORBIDDEN",
    });
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it("does not call the API without a token", async () => {
    const fetcher = vi.fn();
    const onUnauthorized = vi.fn();
    const client = createApiClient({ tokens: tokens([null]), fetcher, onUnauthorized });
    await expect(client.request("/api/auth/me")).rejects.toBeInstanceOf(ApiError);
    expect(fetcher).not.toHaveBeenCalled();
    expect(onUnauthorized).toHaveBeenCalled();
  });

  it("turns error bodies into ApiError with code, detail, query id and retryable", async () => {
    const body = JSON.stringify({
      error: { code: "INVALID", message: "요청이 잘못됐어요.", detail: "question" },
    });
    const fetcher = vi.fn(
      async () => new Response(body, { status: 400, headers: { "X-Query-Id": "q-1" } }),
    );
    const client = createApiClient({ tokens: tokens(["t"]), fetcher });
    const error = await client.request("/api/chat").catch((e: unknown) => e);
    expect(error).toMatchObject({
      status: 400,
      code: "INVALID",
      message: "요청이 잘못됐어요.",
      detail: "question",
      queryId: "q-1",
      retryable: false,
    });
  });

  it("keeps defaults for non-JSON errors; 5xx and THROTTLED are retryable", async () => {
    const e502 = await errorFrom(new Response("<html>", { status: 502 }));
    expect(e502).toMatchObject({ code: "UNAVAILABLE", retryable: true, detail: undefined });
    const e403 = await errorFrom(new Response("", { status: 403 }));
    expect(e403).toMatchObject({ code: "FORBIDDEN", retryable: false });
    expect(new ApiError(429, "THROTTLED", "m").retryable).toBe(true);
  });

  it("uses the global fetch by default", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}"));
    await createApiClient({ tokens: tokens(["t"]) }).request("/api/health");
    expect(spy).toHaveBeenCalledWith("/api/health", expect.objectContaining({ method: "GET" }));
  });
});
