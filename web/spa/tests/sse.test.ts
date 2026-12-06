import { describe, expect, it } from "vitest";
import { readSse, SseParser, STREAM_CLOSED, toKnownEvent } from "../src/api/sse";
import type { SseEvent } from "../src/types/sse_events";
import { bytes, fixture, FIXTURES, streamOf } from "./helpers";

async function collect(text: string, size?: number) {
  const events: SseEvent[] = [];
  const end = await readSse(streamOf(text, size), (e) => events.push(e));
  return { events, end };
}

const END_OF: Record<string, string> = {
  ok: "final",
  no_evidence: "final",
  out_of_scope: "final",
  abort: "abort",
  error: "error",
};

describe("SSE parser with the contract fixtures", () => {
  it.each(FIXTURES)(
    "replays %s in order (ping first, then stage query start, meta)",
    async (name) => {
      const { events, end } = await collect(": ping\n\n" + fixture(name));
      expect(events[0]).toEqual({ type: "stage", node: "query", status: "start" });
      expect(events[1]?.type).toBe("meta");
      expect(end.type).toBe(END_OF[name]);
      expect(events.at(-1)).toBe(end);
      expect(events.filter((e) => ["final", "abort", "error"].includes(e.type))).toHaveLength(1);
    },
  );

  it.each([1, 2, 3, 7, 64])(
    "gives the same events for %i-byte chunks (UTF-8 split)",
    async (size) => {
      const text = fixture("ok");
      const whole = await collect(text);
      const split = await collect(text, size);
      expect(split.events).toEqual(whole.events);
      const final = split.end;
      expect(final.type === "final" && final.answer).toContain("품질책임자");
    },
  );

  it("accepts CRLF and CR line ends, even split between chunks", async () => {
    const text = fixture("abort").replace(/\n/g, "\r\n");
    const { events, end } = await collect(text, 5);
    expect(end).toEqual({ type: "abort", reason: "time_limit" });
    expect(events.length).toBe(6);
    const cr = await collect('event: abort\rdata: {"type":"abort","reason":"llm_calls"}\r\r');
    expect(cr.end).toEqual({ type: "abort", reason: "llm_calls" });
  });
});

describe("SSE parser edge cases", () => {
  it("ignores comments, unknown types, bad JSON and name/type mismatches", async () => {
    const text = [
      ": ping",
      "",
      "event: progress",
      'data: {"type":"progress","pct":5}',
      "",
      "data: not json",
      "",
      "event: meta",
      'data: {"type":"stage","node":"query","status":"start"}',
      "",
      "event: stage",
      'data: {"type":"stage","node":"brand_new","status":"start"}',
      "",
      "event: stage",
      "",
      'data: {"type":"stage"}',
      "",
      'data: {"type":"error","code":"SOMETHING_NEW","retryable":false}',
      "",
      "",
    ].join("\n");
    const { events, end } = await collect(text);
    expect(events.map((e) => e.type)).toEqual(["stage", "error"]);
    expect(events[0]).toMatchObject({ node: "brand_new" }); // drawn later only if known
    expect(end).toMatchObject({ code: "SOMETHING_NEW" });
  });

  it("joins multi-line data and accepts fields without a space", async () => {
    const { end } = await collect(
      'event:final\ndata:{"type":"final","answer":"a",\ndata: "citations":[],"cannot_answer":false}\n\n',
    );
    expect(end).toMatchObject({ type: "final", answer: "a" });
  });

  it("makes UNAVAILABLE stream_closed when the stream ends before an end event", async () => {
    const text = fixture("ok");
    const cut = text.slice(0, text.indexOf("event: final"));
    const { events, end } = await collect(cut, 9);
    expect(end).toBe(STREAM_CLOSED);
    expect(end).toEqual({
      type: "error",
      code: "UNAVAILABLE",
      retryable: true,
      message: expect.any(String),
      detail: "stream_closed",
    });
    expect(events.at(-1)).toBe(STREAM_CLOSED);
  });

  it("drops a last event without its blank line (not an end)", async () => {
    const { end } = await collect('event: abort\ndata: {"type":"abort","reason":"time_limit"}');
    expect(end).toBe(STREAM_CLOSED);
  });

  it("stops at the first end event and ignores what follows", async () => {
    const extra =
      fixture("abort") +
      'event: final\ndata: {"type":"final","answer":"x","citations":[],"cannot_answer":false}\n\n';
    const { events, end } = await collect(extra);
    expect(end.type).toBe("abort");
    expect(events.filter((e) => e.type === "final")).toHaveLength(0);
  });

  it("treats a broken connection as stream_closed and rethrows an abort", async () => {
    let pulls = 0;
    const broken = new ReadableStream<Uint8Array>({
      pull(controller) {
        pulls += 1;
        if (pulls === 1) controller.enqueue(bytes(": ping\n\n"));
        else controller.error(new TypeError("network"));
      },
    });
    expect(await readSse(broken, () => undefined)).toBe(STREAM_CLOSED);

    const abort = new AbortController();
    const hanging = new ReadableStream<Uint8Array>({
      start(controller) {
        abort.signal.addEventListener("abort", () =>
          controller.error(new DOMException("aborted", "AbortError")),
        );
      },
    });
    const pending = readSse(hanging, () => undefined, abort.signal);
    abort.abort();
    await expect(pending).rejects.toThrow("aborted");
  });

  it("end() flushes a trailing line and resets", () => {
    const seen: SseEvent[] = [];
    const parser = new SseParser((e) => seen.push(e));
    parser.push(bytes('data: {"type":"abort","reason":"time_limit"}\n'));
    parser.end();
    expect(seen).toEqual([]);
  });

  it("checks the minimum fields of each known type", () => {
    expect(toKnownEvent(null)).toBeNull();
    expect(toKnownEvent([])).toBeNull();
    expect(toKnownEvent({ type: "meta" })).toBeNull();
    expect(toKnownEvent({ type: "meta", query_id: "q" })).not.toBeNull();
    expect(
      toKnownEvent({ type: "final", answer: "a", citations: {}, cannot_answer: false }),
    ).toBeNull();
    expect(toKnownEvent({ type: "abort" })).toBeNull();
    expect(toKnownEvent({ type: "error", code: "X" })).toBeNull();
    expect(toKnownEvent({ type: "stage", node: "query" })).toBeNull();
  });
});
