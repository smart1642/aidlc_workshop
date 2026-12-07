// Screen texts in one place (11-web.md 2.5 · 2.6).
import type { Final } from "./types/sse_events";

type Reason = NonNullable<Final["cannot_answer_reason"]>;

export const REASON_TEXT: Record<Reason, string> = {
  no_evidence: "수집한 문서에서 근거를 찾지 못했어요.",
  version_not_found: "그 시점에 유효한 판을 갖고 있지 않아요. 가장 가까운 앞 판을 확인해 보세요.",
  out_of_scope: "규제 문서 범위 밖 질문이에요.",
  budget_exceeded: "시간·호출 한도 안에서 근거를 다 모으지 못했어요.",
  guardrail: "답변 검사에 걸려 보여 드릴 수 없어요.",
};

/** Unknown values are drawn like `no_evidence` but with the short text (D-074). */
export const REASON_UNKNOWN = "근거를 찾지 못했어요.";

export function reasonText(reason: string | null | undefined): string {
  if (reason && Object.prototype.hasOwnProperty.call(REASON_TEXT, reason)) {
    return REASON_TEXT[reason as Reason];
  }
  return REASON_UNKNOWN;
}

export const DISCLAIMER =
  "수집한 규제 문서를 근거로 한 참고 정보이며 법률 자문이 아닙니다. 원문과 시행일은 출처에서 확인하세요.";

export function collectedAtText(collectedAt: string | null | undefined): string {
  return "수집 기준일: " + (collectedAt ? collectedAt : "확인되지 않음");
}

export const TEXT = {
  configFailed: "설정을 읽지 못했어요",
  checking: "확인 중",
  needLogin: "로그인이 필요해요.",
  login: "로그인",
  loginFailed: "로그인을 확인하지 못했어요.",
  loginAgain: "다시 로그인",
  logout: "로그아웃",
  roleDenied: "권한이 없어요.",
  send: "보내기",
  stop: "중단",
  newChat: "새 대화",
  slowHint: "DB 깨우는 중일 수 있어요",
  aborted: "시간·예산 초과로 멈췄어요",
  askAgain: "다시 묻기",
  retry: "다시 시도",
  stopped: "중단했어요",
  cannotAnswer: "찾을 수 없음",
  lowEvidence: "근거 약함",
  todayBasis: "오늘 기준",
  original: "원문",
  close: "닫기",
  csvTitle: "결과 CSV 내려받기",
  csvNone: "실행 없음",
  csvMaking: "만드는 중",
  csvDone: "완료",
  csvFailed: "실패",
  csvWaiting: "대기",
  genericError: "문제가 생겼어요.",
  unknownStart: "시작일 모름",
  // Phase 2 (11-web.md 9).
  pages: "쪽 이동",
  firstPage: "처음",
  nextPage: "다음",
  empty: "항목이 없어요.",
  apply: "보기",
  all: "전체",
  current: "현행",
  past: "과거판",
  draft: "초안",
  history: "판 이력",
  needsCheck: "확인 필요",
  lowConfidence: "확신도 낮음",
  source: "출처",
  compare: "비교",
  recorded: "기록했어요.",
  approve: "승인",
  reject: "반려",
  memoOnly: "메모만",
  viewOnly: "보기만 — 바꾸기는 Git PR(config/models.yaml, 3차 R14)",
  roleChange: "역할 변경은 Cognito 콘솔에서 해요.",
  manifestMake: "매니페스트 JSON 만들기",
  manifestNote: "초안이에요. 빈 칸(s3_key·file_sha)을 채운 뒤 사람이 CLI로 실행해요.",
  prHint: "TBox·topics 변경은 Git PR로 올리고 PR 링크를 결정에 붙여요.",
  structureChanged: "구조 변경",
  patchCopy: "패치 복사",
  patchSave: ".patch 내려받기",
  bodyCopy: "PR 설명 복사",
  copied: "복사했어요.",
  copyFailed: "복사하지 못했어요. 글을 직접 골라 복사해 주세요.",
  patternNote:
    "승인은 결정 기록과 패치 글만 만들어요. 반영은 사람이 패치를 PR로 올려 머지할 때예요(웹은 Git에 쓰지 않아요).",
} as const;

/** Screen names and their minimum role (11-web.md 9 "권한", WB-09). */
export const SCREENS = {
  chat: { path: "/chat", label: "채팅", min: "user" },
  csv: { path: "/collect", label: "결과 CSV", min: "user" },
  results: { path: "/results", label: "수집 결과", min: "user" },
  documents: { path: "/documents", label: "문서·조항", min: "user" },
  diff: { path: "/diff", label: "개정 비교", min: "user" },
  revisions: { path: "/revisions", label: "개정 현황", min: "user" },
  eval: { path: "/eval", label: "평가", min: "user" },
  reviews: { path: "/reviews", label: "검토함", min: "reviewer" },
  patterns: { path: "/patterns", label: "패턴 승인", min: "reviewer" },
  admin: { path: "/admin", label: "관리", min: "admin" },
} as const;

export const CHANGE_CLASS_TEXT: Record<string, string> = {
  substantive: "실질 변경",
  editorial: "편집 변경",
};

export function changeClassText(value: string | null | undefined): string {
  if (!value) return "분류 없음";
  return CHANGE_CLASS_TEXT[value] ?? value;
}
