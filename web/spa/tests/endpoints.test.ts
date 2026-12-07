import { describe, expect, it, vi } from "vitest";
import type { ApiClient } from "../src/api/client";
import { createEndpoints, filenameOf } from "../src/api/endpoints";
import { CLAUSE, ME, SESSION } from "./helpers";

function client(response: Response): ApiClient & { request: ReturnType<typeof vi.fn> } {
  return { request: vi.fn(async () => response) };
}

describe("endpoints", () => {
  it("me and clause read JSON; clause encodes ver", async () => {
    expect(await createEndpoints(client(Response.json(ME))).me()).toEqual(ME);
    const c = client(Response.json(CLAUSE));
    expect(await createEndpoints(c).clause(CLAUSE.clause_ver_id)).toEqual(CLAUSE);
    expect(c.request.mock.calls[0]?.[0]).toBe(
      "/api/clauses?ver=" + encodeURIComponent(CLAUSE.clause_ver_id),
    );
  });

  it("chat posts the body and returns the stream with X-Query-Id", async () => {
    const c = client(new Response("event: x\n\n", { headers: { "X-Query-Id": "q-9" } }));
    const signal = new AbortController().signal;
    const out = await createEndpoints(c).chat({ question: "q", session_id: SESSION }, signal);
    expect(out.queryId).toBe("q-9");
    expect(out.body).toBeInstanceOf(ReadableStream);
    expect(c.request).toHaveBeenCalledWith("/api/chat", {
      method: "POST",
      body: { question: "q", session_id: SESSION },
      signal,
    });
  });

  it("chat without a body is an UNAVAILABLE ApiError", async () => {
    const c = client(new Response(null, { status: 200 }));
    await expect(
      createEndpoints(c).chat({ question: "q", session_id: SESSION }),
    ).rejects.toMatchObject({
      code: "UNAVAILABLE",
      detail: "empty_body",
    });
  });

  it("stop posts to the session path", async () => {
    const c = client(Response.json({ stopped: true }));
    await createEndpoints(c).stop(SESSION);
    expect(c.request).toHaveBeenCalledWith("/api/chat/" + SESSION + "/stop", { method: "POST" });
  });

  it("result CSV: 204 is none; a file has name, run and rows", async () => {
    expect(await createEndpoints(client(new Response(null, { status: 204 }))).resultsCsv()).toEqual(
      {
        kind: "none",
      },
    );
    const csv = new Response("﻿a,b\r\n", {
      headers: {
        "Content-Disposition": 'attachment; filename="collect_results_collect-2026-12-05.csv"',
        "X-Run-Id": "collect-2026-12-05",
        "X-Row-Count": "3",
      },
    });
    const out = await createEndpoints(client(csv)).resultsCsv();
    expect(out).toMatchObject({
      kind: "file",
      filename: "collect_results_collect-2026-12-05.csv",
      runId: "collect-2026-12-05",
      rowCount: 3,
    });
    const odd = new Response("x", { headers: { "X-Row-Count": "many" } });
    expect(await createEndpoints(client(odd)).resultsCsv()).toMatchObject({
      rowCount: 0,
      filename: "collect_results_.csv",
    });
  });

  it("filenameOf falls back when the header is missing or odd", () => {
    expect(filenameOf(null, "r1")).toBe("collect_results_r1.csv");
    expect(filenameOf("attachment", "r1")).toBe("collect_results_r1.csv");
    expect(filenameOf("attachment; filename=x.csv", "r1")).toBe("x.csv");
  });
});
