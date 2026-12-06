// Card fields from `final.citations[]` (11-web.md 2.2, 05-contracts.md 5.3).
import { OPEN_END, UNKNOWN_START } from "../constants";
import type { Citation } from "../types/sse_events";

export interface CardFields {
  title: string;
  number: string;
  start: string;
  current: boolean;
  /** The last valid day of a past version (`valid_to - 1 day`, D-055). */
  endDate: string | null;
  badges: string[];
}

export function dayBefore(ymd: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(ymd);
  if (match === null) return ymd;
  const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
  date.setUTCDate(date.getUTCDate() - 1);
  return date.toISOString().slice(0, 10);
}

/** "현행" only when `valid_to` is the open end and the version is `final` (11-web.md 2.2 · 9 #2). */
export function isCurrent(
  validTo: string | null | undefined,
  docStatus: string | null | undefined,
) {
  return (validTo ?? OPEN_END) === OPEN_END && docStatus === "final";
}

export function cardFields(c: Citation): CardFields {
  const path = c.section_path ?? [];
  const title = path.length > 0 ? (path[0] ?? "") : c.clause_key;
  const number = path.length > 0 ? (path[path.length - 1] ?? "") : "";
  const validTo = c.valid_to ?? OPEN_END;
  const current = isCurrent(validTo, c.doc_status);
  const badges: string[] = [];
  if (c.effective_override) badges.push("이 조항만 " + c.effective_override + " 시행(부칙)");
  if (c.version_basis && c.version_basis !== "effective") badges.push("발행일 기준");
  if (c.doc_status === "draft") badges.push("초안");
  if (c.trust === "untrusted") badges.push("출처 미확인");
  return {
    title,
    number,
    start: c.valid_from === UNKNOWN_START ? "시작일 모름" : c.valid_from + " 시행",
    current,
    endDate: current || validTo === OPEN_END ? null : dayBefore(validTo),
    badges,
  };
}

/** Only `https:` URLs become links (11-web.md 8). */
export function safeHttpsUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" ? parsed.toString() : null;
  } catch {
    return null;
  }
}
