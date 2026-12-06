// Shared pieces of the phase-2 screens (11-web.md 9 · 10): loading / error state, the
// `next_cursor` pager and text downloads (manifest JSON, patch).
import { ApiError } from "../api/client";
import { TEXT } from "../messages";

export function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : TEXT.genericError;
}

/** Loading and error lines of one query; nothing once the data is there. */
export function QueryState(props: { pending: boolean; error: unknown }) {
  if (props.error) return <p role="alert">{errorText(props.error)}</p>;
  if (props.pending) return <p role="status">{TEXT.checking}</p>;
  return null;
}

/** Cursor stack: "처음" drops it, "다음" pushes `next_cursor` (null at the end). */
export function Pager(props: {
  cursor: string | null;
  next: string | null | undefined;
  onChange: (cursor: string | null) => void;
}) {
  if (props.cursor === null && !props.next) return null;
  return (
    <nav className="pager" aria-label={TEXT.pages}>
      <button type="button" disabled={props.cursor === null} onClick={() => props.onChange(null)}>
        {TEXT.firstPage}
      </button>{" "}
      <button
        type="button"
        disabled={!props.next}
        onClick={() => props.onChange(props.next ?? null)}
      >
        {TEXT.nextPage}
      </button>
    </nav>
  );
}

export type SaveBlob = (blob: Blob, filename: string) => void;

export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function saveText(save: SaveBlob, text: string, filename: string, type: string): void {
  save(new Blob([text], { type }), filename);
}

/** Today in Asia/Seoul as `YYYY-MM-DD` (run ids and file names). */
export function kstDate(now: Date): string {
  return new Date(now.getTime() + 9 * 3600 * 1000).toISOString().slice(0, 10);
}

/** Numbers with up to 3 decimals; anything else as text; null / undefined as "-". */
export function show(value: unknown): string {
  if (value === null || value === undefined || value === "") return "-";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(3);
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}
