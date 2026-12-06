// SSE parser for `POST /api/chat` (11-web.md 4.2): fetch + ReadableStream, line based, comment
// lines ignored, chunks may split lines and UTF-8 characters. Unknown event types are skipped.
// A stream that ends before `final` / `abort` / `error` becomes the SPA-made
// `error{UNAVAILABLE, retryable, detail: "stream_closed"}` (05-contracts.md 5.1 · 7.3).
import type { SseEvent, Error as SseError } from "../types/sse_events";

export const END_TYPES: ReadonlySet<string> = new Set(["final", "abort", "error"]);

export const STREAM_CLOSED: SseError = {
  type: "error",
  code: "UNAVAILABLE",
  retryable: true,
  message: "연결이 끊겼어요. 다시 시도해 주세요.",
  detail: "stream_closed",
};

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

/** The minimum each known type needs to be drawn; anything else is ignored. */
export function toKnownEvent(value: unknown): SseEvent | null {
  if (!isRecord(value)) return null;
  switch (value.type) {
    case "stage":
      return typeof value.node === "string" && typeof value.status === "string"
        ? (value as unknown as SseEvent)
        : null;
    case "meta":
      return typeof value.query_id === "string" ? (value as unknown as SseEvent) : null;
    case "final":
      return typeof value.answer === "string" &&
        Array.isArray(value.citations) &&
        typeof value.cannot_answer === "boolean"
        ? (value as unknown as SseEvent)
        : null;
    case "abort":
      return typeof value.reason === "string" ? (value as unknown as SseEvent) : null;
    case "error":
      return typeof value.code === "string" && typeof value.retryable === "boolean"
        ? (value as unknown as SseEvent)
        : null;
    default:
      return null;
  }
}

export class SseParser {
  private readonly decoder = new TextDecoder("utf-8");
  private buffer = "";
  private eventName = "";
  private data: string[] = [];
  private readonly onEvent: (event: SseEvent) => void;

  constructor(onEvent: (event: SseEvent) => void) {
    this.onEvent = onEvent;
  }

  push(chunk: Uint8Array): void {
    this.feed(this.decoder.decode(chunk, { stream: true }));
  }

  /** End of stream: flush the decoder; an event without its blank line is dropped. */
  end(): void {
    this.feed(this.decoder.decode());
    // A held-back "\r" is a complete line end at the end of the stream.
    if (this.buffer.endsWith("\r")) this.line(this.buffer.slice(0, -1));
    this.buffer = "";
    this.eventName = "";
    this.data = [];
  }

  private feed(text: string): void {
    this.buffer += text;
    for (;;) {
      const match = /\r\n|\r|\n/.exec(this.buffer);
      if (match === null) return;
      // A lone "\r" at the end may be the first half of "\r\n": wait for the next chunk.
      if (match[0] === "\r" && match.index === this.buffer.length - 1) return;
      const line = this.buffer.slice(0, match.index);
      this.buffer = this.buffer.slice(match.index + match[0].length);
      this.line(line);
    }
  }

  private line(line: string): void {
    if (line === "") {
      this.dispatch();
      return;
    }
    if (line.startsWith(":")) return; // comment (`: ping`)
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    let value = colon === -1 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (field === "event") this.eventName = value;
    else if (field === "data") this.data.push(value);
  }

  private dispatch(): void {
    const name = this.eventName;
    const raw = this.data.join("\n");
    const hasData = this.data.length > 0;
    this.eventName = "";
    this.data = [];
    if (!hasData) return;
    let parsed: unknown;
    try {
      parsed = JSON.parse(raw);
    } catch {
      return; // not JSON: ignored like an unknown event
    }
    const event = toKnownEvent(parsed);
    if (event === null) return;
    if (name !== "" && name !== event.type) return; // `event:` and `data.type` disagree
    this.onEvent(event);
  }
}

/**
 * Reads the body until an end event. Returns that end event, or STREAM_CLOSED (also passed to
 * `onEvent`) when the stream stops first. An abort through `signal` is rethrown.
 */
export async function readSse(
  body: ReadableStream<Uint8Array>,
  onEvent: (event: SseEvent) => void,
  signal?: AbortSignal,
): Promise<SseEvent> {
  const reader = body.getReader();
  let end: SseEvent | null = null;
  const parser = new SseParser((event) => {
    if (end !== null) return;
    if (END_TYPES.has(event.type)) end = event;
    onEvent(event);
  });
  try {
    while (end === null) {
      const { done, value } = await reader.read();
      if (done) {
        parser.end();
        break;
      }
      parser.push(value);
    }
  } catch (e) {
    if (signal?.aborted) throw e;
    // a cut connection is handled like an early end
  } finally {
    if (end !== null) void reader.cancel().catch(() => undefined);
  }
  if (end !== null) return end;
  onEvent(STREAM_CLOSED);
  return STREAM_CLOSED;
}
