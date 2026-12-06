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
} as const;
