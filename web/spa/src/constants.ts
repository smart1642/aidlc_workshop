// Single place for the SPA's thresholds (11-web.md 2.2). Same start values as
// config/thresholds.yaml web.confidence_high / web.confidence_mid.
export const CONFIDENCE_HIGH = 0.8;
export const CONFIDENCE_MID = 0.5;

/** Question length bounds of `POST /api/chat` (05-contracts.md 9.1). */
export const QUESTION_MAX = 2000;

/** After this long without a first event the screen hints that the DB may be waking up. */
export const SLOW_HINT_MS = 5000;

/** Card "current" marker and unknown start (D-043 · D-055). */
export const OPEN_END = "9999-12-31";
export const UNKNOWN_START = "1000-01-01";

/** `[n]` markers in the answer text (D-065). */
export const CITATION_MARK = /\[(\d{1,2})\]/g;

export const ROLE_RANK: Record<string, number> = { user: 0, reviewer: 1, dev: 2, admin: 3 };
