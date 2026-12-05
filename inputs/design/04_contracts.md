# 04 계약 (JSON Schema 초안)

> 목적: 단계 사이에 오가는 파일·이벤트·도구 반환의 모양을 고정한다. 1차에서 2차로 갈 때 이 계약은 **필드 추가만** 한다. Claude Code는 이 문서의 스키마를 `contracts/*.schema.json`으로 옮기고, 같은 이름의 Pydantic 모델을 `rqa_common.schemas`에 만든다(`rqa_common.models`는 SSM 모델 설정 모듈이라 이름이 겹치지 않게 — 02 문서).

| 이 문서로 정하는 것 | 정하지 않는 것 |
|---|---|
| manifest · blocks · clauses · report · collect_result · sse_events · compose_output · tool_outputs(1차 3종 완전, 2차 7종 칸 목록) · 응답 봉투(envelope)의 필드·타입·필수 여부, 버전 규칙 | 값을 만드는 로직(→ 06·07·09), 도구 설명문 6항목(→ 09, `tools/gateway_tools.json`), 화면(→ 10), 저장 위치·DDL(→ 03) |

관련 결정: 수집-R6·R15 · 적재-R7·R14 · 웹-R5 · 검색-R6·R7 · 에이전트-R11·R15·R17

표기: `[1차]` · `[2차]` · `(제안)` 원문에 없어 정함 · `(확인 필요)`.

---

## 0. 공통 규칙

| 규칙 | 내용 |
|---|---|
| 위치 | `contracts/{이름}.schema.json`, 도구는 `contracts/tool_outputs/{도구}.schema.json` (원문 저장소 정본) |
| 스키마 방언 | JSON Schema draft 2020-12 (제안) |
| 버전 필드 | 파일·메시지마다 `schema_version: "MAJOR.MINOR"`. 시작값 `"1.0"`(원문 매니페스트 예) |
| 추가만 | 필드 추가 = MINOR 올림(선택 필드로만). 이름·타입·뜻 변경, 필수 추가, enum 값 삭제 = MAJOR(`2.0`) (원문: "필드는 추가만, 바꾸려면 2.0") |
| 읽는 쪽 | 모르는 필드는 무시한다(tolerant reader). 스키마에는 `additionalProperties: true`를 기본으로 둔다(제안). 쓰는 쪽은 스키마 검사 후 쓴다 |
| 날짜 | 표시용 날짜는 `YYYY-MM-DD` 문자열. 시점 필터용은 정수 `YYYYMMDD`(KB·DB). 시각은 ISO 8601 UTC |
| 빈 값 | 문자열 `""` = "원문이 비움"(검색-R7). `null` = 아직 모름/해당 없음 |
| 검사 시점 | manifest: 적재 SF 첫 단계 · blocks: 어댑터 직후 · clauses: 분할 직후 · report: 파싱 끝 · collect_result: CSV 생성 때 · sse/compose: FastAPI·Runtime 전송 전 · tool_outputs: 핸들러 반환 전(단위 테스트) |
| enum 정본 | enum 값 목록은 `rqa_common.enums`가 정본이고(`rqa_common.codes`는 조항번호·코드 추출 정규식 모듈 — 02 문서), 스키마 생성 스크립트(`contracts/gen.py`, 제안)가 같은 목록을 쓴다 |

---

## 1. manifest — 수집 → 적재 [1차] (수집-R6)

`s3://rqa-data-{account}/manifests/{run_id}.json`. SF에는 경로만 넘긴다(입력 256KB 한도).

```json
{
  "$id": "contracts/manifest.schema.json",
  "type": "object",
  "required": ["schema_version", "run_id", "trigger", "items"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "run_id": {"type": "string", "pattern": "^[a-z]+-\\d{4}-\\d{2}-\\d{2}(-\\d+)?$"},
    "trigger": {"enum": ["schedule", "manual", "backfill", "reprocess", "upload", "email"]},
    "target_account": {"type": "string", "description": "적재-R19: 적재 SF가 sts:GetCallerIdentity와 비교. 원문 예에는 없음 → 1.0에 선택 필드로 둠"},
    "created_at": {"type": "string", "format": "date-time", "description": "제안"},
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["source", "doc_id", "action", "s3_key", "file_sha"],
        "properties": {
          "source": {"type": "string"},
          "doc_id": {"type": "string"},
          "url": {"type": "string"},
          "s3_key": {"type": "string"},
          "meta_key": {"type": "string"},
          "mime": {"type": "string"},
          "file_sha": {"type": "string"},
          "content_hash": {"type": ["string", "null"]},
          "prev_content_hash": {"type": ["string", "null"]},
          "change_type": {"enum": ["NEW", "CHANGED", "UNCHANGED"], "description": "UNCHANGED는 force_reprocess일 때만(제안)"},
          "version_id_provisional": {"type": ["string", "null"]},
          "version_basis_provisional": {"enum": ["effective", "issue", "label", "collection", null]},
          "action": {"enum": ["ingest", "invalidate"]},
          "doc_status": {"enum": ["draft", "final", "superseded", "withdrawn", "invalid"]},
          "needs_ocr": {"type": "boolean"},
          "ai_assisted": {"type": "boolean"},
          "force_reprocess": {"type": "boolean", "description": "수집-R7 reprocess"},
          "version_id": {"type": "string", "description": "제안: action=invalidate 대상 판"},
          "reason": {"type": "string", "description": "제안: invalidate·reprocess 사유 → 레지스트리 reason"},
          "kind": {"enum": ["regulation", "list_page", "not_a_regulation", "version_of"], "description": "제안: 적재 대상 판정(regulation만 적재, 적재-R19)"},
          "trust": {"enum": ["api_official", "web_official", "untrusted"], "description": "제안: Map A Guardrails 단계(2차)가 읽음"},
          "status": {"type": "string", "description": "제안(06 문서 예): 수집 판정 값 그대로. 적재는 읽기만"}
        }
      }
    }
  }
}
```

1차/2차: 1차는 `trigger ∈ {manual, backfill, reprocess}`, `needs_ocr`는 표시만(Textract 2차). 2차는 `schedule`·`upload`·`email` 실사용. 필드 목록은 같다.

---

## 2. blocks — 어댑터 → 분할 [1차] (적재-R14)

파일 `…/{parser_version}/blocks.json`. 파일 모양은 객체 + `blocks` 배열(제안: 원문은 한 항목만 정의).

```json
{
  "$id": "contracts/blocks.schema.json",
  "type": "object",
  "required": ["schema_version", "doc_id", "file_sha", "parser_version", "blocks"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "source": {"type": "string"},
    "doc_id": {"type": "string"},
    "file_sha": {"type": "string"},
    "parser_version": {"type": "string"},
    "blocks": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["block_id", "type", "text"],
        "properties": {
          "block_id": {"type": "string", "pattern": "^b\\d{4,}$"},
          "type": {"enum": ["heading", "paragraph", "list_item", "table", "caption", "header_footer"]},
          "text": {"type": "string"},
          "level": {"type": ["integer", "null"]},
          "number_label": {"type": ["string", "null"]},
          "page": {"type": ["integer", "null"]},
          "table": {"type": ["string", "null"], "description": "병합 셀을 살린 HTML"},
          "src": {
            "type": "object",
            "properties": {
              "adapter": {"enum": ["api_xml", "kordoc", "pdfplumber", "textract"]},
              "ref": {"type": "string"}
            }
          },
          "ocr_conf": {"type": ["number", "null"], "description": "제안, [2차] Textract 블록 신뢰도"}
        }
      }
    }
  }
}
```

---

## 3. clauses — 분할 결과 [1차] (적재-R7)

파일 `…/{parser_version}/clauses.json`.

```json
{
  "$id": "contracts/clauses.schema.json",
  "type": "object",
  "required": ["schema_version", "doc_id", "version_id", "file_sha", "parser_version", "clauses"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "source": {"type": "string"},
    "doc_id": {"type": "string"},
    "version_id": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}(\\.r\\d+)?$"},
    "file_sha": {"type": "string"},
    "parser_version": {"type": "string"},
    "method": {"enum": ["numbered", "law_kr", "law_cfr", "webpage", "table_rows", "whole", "baseline"], "description": "적재-R18"},
    "clauses": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["clause_key", "clause_ver_id", "source", "doc_id", "version_id", "version_basis", "section_path", "text", "text_sha", "file_sha", "parser_version"],
        "properties": {
          "clause_key": {"type": "string"},
          "clause_ver_id": {"type": "string"},
          "source": {"type": "string"},
          "doc_id": {"type": "string"},
          "version_id": {"type": "string"},
          "version_basis": {"enum": ["effective", "issue", "label", "collection"]},
          "published_at": {"type": ["string", "null"], "format": "date"},
          "effective_at": {"type": ["string", "null"], "format": "date"},
          "effective_override": {"type": ["string", "null"], "format": "date"},
          "section_path": {"type": "array", "items": {"type": "string"}},
          "number": {"type": ["string", "null"]},
          "text": {"type": "string"},
          "text_sha": {"type": "string", "pattern": "^sha256:[0-9a-f]{64}$"},
          "tables": {"type": "array", "items": {"type": "string"}, "description": "표 HTML"},
          "lang": {"enum": ["ko", "en"]},
          "page": {"type": ["integer", "null"]},
          "file_sha": {"type": "string"},
          "parser_version": {"type": "string"},
          "is_deleted": {"type": "boolean", "description": "제안: \"삭제\" 조문(키 유지, KB 제외)"},
          "rules_reviewed": {"type": "boolean", "description": "적재-R18 v8, [2차]"}
        }
      }
    }
  }
}
```

---

## 4. report — 파싱 품질 [1차] (적재-R14·R18, 제안 스키마)

원문은 들어갈 내용만 적었다: 조항 수 · 누락 검사(missing·moved·known) · 표 불일치 · 스키마 결과 · `coverage{pages_low, missing, moved, known}` · 출처별 길이 분포(중앙값·상위 5%·조각 수) · 표 개수·병합 셀 표·행열 불일치.

```json
{
  "$id": "contracts/report.schema.json",
  "type": "object",
  "required": ["schema_version", "doc_id", "version_id", "parser_version", "clause_count", "coverage", "schema_ok", "verdict"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "doc_id": {"type": "string"},
    "version_id": {"type": "string"},
    "parser_version": {"type": "string"},
    "method": {"type": "string"},
    "clause_count": {"type": "integer"},
    "expected_clauses": {"type": ["integer", "null"]},
    "numbering": {"type": "object", "properties": {"skipped": {"type": "integer"}, "duplicated": {"type": "integer"}}},
    "empty_clauses": {"type": "integer"},
    "coverage": {
      "type": "object",
      "required": ["missing"],
      "properties": {
        "pages_low": {"type": "array", "items": {"type": "integer"}},
        "missing": {"type": "integer"},
        "moved": {"type": "integer"},
        "known": {"type": "integer"}
      }
    },
    "length": {"type": "object", "properties": {"median_tokens": {"type": "number"}, "p95_tokens": {"type": "number"}, "pieces": {"type": "integer"}}},
    "tables": {"type": "object", "properties": {"count": {"type": "integer"}, "merged": {"type": "integer"}, "row_col_mismatch": {"type": "integer"}}},
    "scan_pages": {"type": "array", "items": {"type": "integer"}, "description": "[2차] Textract 대상"},
    "schema_ok": {"type": "object", "properties": {"blocks": {"type": "boolean"}, "clauses": {"type": "boolean"}}},
    "verdict": {"enum": ["ok", "review"], "description": "review면 staging/review/에 항목"},
    "review_kinds": {"type": "array", "items": {"type": "string"}, "description": "03 문서 review.item.kind"}
  }
}
```

---

## 5. collect_result — 결과 CSV 한 행 [1차] (수집-R15, 18칸)

`GET /api/collect/results.csv`가 이 순서로 낸다. UTF-8 BOM(엑셀 한글, a9_09 S2). 빈 값은 `""`.

| # | 칸 | 타입 | 값 | 1차 |
|---|---|---|---|---|
| 1 | `site_code` | string | 입력 CSV 코드 | 채움 |
| 2 | `url` | string | 입력 URL | 채움 |
| 3 | `kind` | enum | `regulation`·`list_page`·`not_a_regulation`·`version_of` | 채움 |
| 4 | `version_name` | string | 판 표기(`version_label`) | 채움 |
| 5 | `enacted_date` | date\|"" | 제정일 | 채움(없으면 빈 값) |
| 6 | `effective_date` | date\|"" | 시행일(`collection`이면 비움) | 채움 |
| 7 | `revised_date` | date\|"" | 개정일 | 채움 |
| 8 | `date_basis` | enum\|"" | `api_field`·`text_effective`·`page_field`·`text`·`file_name`·`collection` | 채움 |
| 9 | `date_snippet` | string | 읽은 글 | 채움 |
| 10 | `confidence` | number\|"" | 0~1 | 채움 |
| 11 | `is_current` | boolean | 03 문서 2.2 계산식 | 채움 |
| 12 | `status` | enum | `NEW`·`CHANGED`·`UNCHANGED`·`QUARANTINED`·`BLOCKED`·`NOT_FOUND`·`ERROR` | 채움 |
| 13 | `reason_summary` | string | 사유 요약 | **빈 값**(2차) |
| 14 | `reason_quote` | string | 원문 인용(8자 이상) | **빈 값**(2차) |
| 15 | `source_url` | string | 날짜를 읽은 페이지 | 채움 |
| 16 | `check_needed` | enum\|"" | `pattern_missing`·`crawl_suspect`·`collection_only`·`date_conflict`·`same_date_review`·`list_page`·`unsure` | 채움 |
| 17 | `ref_enfc` | date\|"" | 참조 목록 시행일 | 빈 값(평가 스크립트가 로컬에서 채움) |
| 18 | `diff_vs_ref` | enum\|"" | `match`·`mismatch`·`""` (제안 값) | 빈 값(위와 같음) |

```json
{
  "$id": "contracts/collect_result.schema.json",
  "type": "object",
  "required": ["site_code", "url", "kind", "status", "check_needed"],
  "properties": {
    "schema_version": {"const": "1.0", "description": "API JSON 응답에만. CSV에는 칸 없음(제안)"},
    "site_code": {"type": "string"},
    "url": {"type": "string"},
    "kind": {"enum": ["regulation", "list_page", "not_a_regulation", "version_of"]},
    "version_name": {"type": "string"},
    "enacted_date": {"type": "string", "pattern": "^(\\d{4}-\\d{2}-\\d{2})?$"},
    "effective_date": {"type": "string", "pattern": "^(\\d{4}-\\d{2}-\\d{2})?$"},
    "revised_date": {"type": "string", "pattern": "^(\\d{4}-\\d{2}-\\d{2})?$"},
    "date_basis": {"enum": ["api_field", "text_effective", "page_field", "text", "file_name", "collection", ""]},
    "date_snippet": {"type": "string"},
    "confidence": {"type": ["number", "string"]},
    "is_current": {"type": "boolean"},
    "status": {"enum": ["NEW", "CHANGED", "UNCHANGED", "QUARANTINED", "BLOCKED", "NOT_FOUND", "ERROR"]},
    "reason_summary": {"type": "string"},
    "reason_quote": {"type": "string"},
    "source_url": {"type": "string"},
    "check_needed": {"enum": ["", "pattern_missing", "crawl_suspect", "collection_only", "date_conflict", "same_date_review", "list_page", "unsure"]},
    "ref_enfc": {"type": "string"},
    "diff_vs_ref": {"type": "string"},
    "history": {"type": "array", "description": "API JSON 응답에만(판 이력 펼침, 웹-R7). 항목: version_id·version_name·effective_date·date_basis·reason_summary (제안)"}
  }
}
```

---

## 6. sse_events — `POST /api/chat` 응답 [1차] (웹-R5)

요청 본문: `{question: string, session_id: string(UUID, 33자 이상), as_of?: "YYYY-MM-DD", kb?: "main"|"compare"}`. 1차는 `kb=main`만(compare는 3차 비교 KB).

SSE 프레임: `event: {type}\ndata: {json}\n\n`. ping은 주석 줄 `: ping\n\n`(데이터 없음, 10~15초마다).

```json
{
  "$id": "contracts/sse_events.schema.json",
  "oneOf": [
    {"title": "meta", "type": "object", "required": ["type", "query_id", "as_of"],
     "properties": {"type": {"const": "meta"}, "schema_version": {"const": "1.0"},
       "query_id": {"type": "string"}, "as_of": {"type": "string"},
       "version_basis": {"type": ["string", "null"]},
       "filters": {"type": "object", "properties": {"agency": {"type": ["array", "null"]}, "doc_type": {"type": ["array", "null"]}, "include_draft": {"type": "boolean"}}}}},
    {"title": "stage", "type": "object", "required": ["type", "node", "status"],
     "properties": {"type": {"const": "stage"},
       "node": {"enum": ["query", "router", "evaluate", "compose", "verify"], "description": "질의 처리·라우터·평가·조합·인용 검증. 1차는 query·router·compose·verify (09 문서), evaluate는 2차"},
       "status": {"enum": ["start", "done", "skip"], "description": "09 문서와 같음"},
       "tool_calls": {"type": "integer"}}},
    {"title": "final", "type": "object", "required": ["type", "answer", "citations", "cannot_answer"],
     "properties": {"type": {"const": "final"},
       "answer": {"type": "string"},
       "citations": {"type": "array", "items": {"$ref": "#/$defs/citation"}},
       "confidence": {"type": ["number", "null"]},
       "low_evidence": {"type": "boolean"},
       "cannot_answer": {"type": "boolean"},
       "cannot_answer_reason": {"enum": ["no_evidence", "version_not_found", "out_of_scope", "budget_exceeded", "guardrail", null]},
       "candidates": {"type": "array", "items": {"type": "object", "properties": {"clause_ver_id": {"type": "string"}, "title": {"type": "string"}}}},
       "question_type": {"enum": ["clause_search", "revision_history", "agency_compare", "impact", "out_of_scope"], "description": "09 문서 QueryPlan 값과 같음(원문 예 revision_history). 시점 질의는 유형이 아니라 as_of로 표시"},
       "prompt_version": {"type": "string"}}},
    {"title": "abort", "type": "object", "required": ["type", "reason"],
     "properties": {"type": {"const": "abort"}, "reason": {"enum": ["time_limit", "token_budget", "llm_calls"]}}},
    {"title": "error", "type": "object", "required": ["type", "code", "retryable"],
     "properties": {"type": {"const": "error"}, "code": {"type": "string", "description": "02 문서 오류 코드"}, "retryable": {"type": "boolean"}, "message": {"type": "string", "description": "제안: 사용자용 짧은 문구"}}}
  ],
  "$defs": {
    "citation": {"type": "object",
      "required": ["n", "clause_ver_id", "clause_key", "version_id", "valid_from", "doc_status", "source_url", "text_sha"],
      "properties": {
        "n": {"type": "integer", "description": "compose 출력과 같은 번호(제안: sse 원문 목록엔 없지만 [n] 연결에 필요)"},
        "clause_ver_id": {"type": "string"}, "clause_key": {"type": "string"},
        "version_id": {"type": "string"}, "version_label": {"type": ["string", "null"]},
        "valid_from": {"type": "string"}, "valid_to": {"type": "string"},
        "published_at": {"type": ["string", "null"]}, "effective_override": {"type": ["string", "null"]},
        "version_basis": {"type": "string"}, "doc_status": {"type": "string"},
        "source_url": {"type": "string"}, "text_sha": {"type": "string"},
        "trust": {"enum": ["api_official", "web_official", "untrusted"]},
        "quote": {"type": "string", "description": "제안: compose 출력의 quote를 그대로"},
        "agency": {"type": "string", "description": "제안: 카드 표시"},
        "section_path": {"type": "array", "items": {"type": "string"}, "description": "제안: 카드 표시"}}}
  }
}
```

---

## 7. compose_output — 조합 노드 구조화 출력 [1차] (에이전트-R11·R15)

LLM이 내는 JSON. 코드가 인용 검증 뒤 `final`로 바꾼다.

```json
{
  "$id": "contracts/compose_output.schema.json",
  "type": "object",
  "required": ["question_type", "answer", "citations", "cannot_answer", "cannot_answer_reason", "prompt_version"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "question_type": {"enum": ["clause_search", "revision_history", "agency_compare", "impact", "out_of_scope"]},
    "answer": {"type": "string", "description": "[n] 번호 인용 포함"},
    "citations": {"type": "array", "items": {
      "type": "object", "required": ["n", "clause_ver_id", "quote"],
      "properties": {
        "n": {"type": "integer"}, "clause_ver_id": {"type": "string"}, "clause_key": {"type": "string"},
        "version_id": {"type": "string"}, "valid_from": {"type": "string"}, "published_at": {"type": ["string", "null"]},
        "version_basis": {"type": "string"}, "source_url": {"type": "string"},
        "trust": {"type": "string"}, "quote": {"type": "string"}}}},
    "confidence": {"type": ["number", "null"], "description": "LLM 자기 보고, 참고만"},
    "cannot_answer": {"type": "boolean"},
    "cannot_answer_reason": {"enum": ["no_evidence", "version_not_found", "out_of_scope", "budget_exceeded", "guardrail", null]},
    "prompt_version": {"type": "string", "description": "예 compose@7"}
  }
}
```

LLM이 채우는 칸은 `n`·`clause_ver_id`·`quote`·`answer`·`question_type`·`cannot_answer*`뿐이고 나머지 인용 칸은 코드가 `meta.clause`에서 채운다(제안: LLM이 날짜를 지어내지 않게).

---

## 8. 응답 봉투 envelope [1차] (검색-R7)

도구 Lambda·FastMCP·in-process 도구(1차)·Glue 내부 함수가 같은 봉투를 쓴다.

```json
{
  "$id": "contracts/envelope.schema.json",
  "type": "object",
  "required": ["status", "request_id"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "status": {"enum": ["ok", "error"], "description": "값 제안"},
    "request_id": {"type": "string"},
    "result": {"description": "도구별 tool_outputs 스키마. 0건이면 result.items=[] + result.not_confirmed=true"},
    "error": {"type": ["object", "null"], "required": ["code", "message", "retryable"],
      "properties": {
        "code": {"enum": ["INVALID", "NOT_FOUND", "UNAVAILABLE", "FORBIDDEN", "BUDGET", "THROTTLED", "QUOTA_EXCEEDED_DAILY", "CONFIG_ERROR"]},
        "message": {"type": "string", "description": "짧은 문장. 원문 예외는 CloudWatch에만"},
        "retryable": {"type": "boolean"},
        "hint": {"type": "string", "description": "다음 행동 힌트(예 \"find_anchor로 ID를 먼저\"). 원문 '코드 + 다음 행동 힌트'를 칸으로 둠(제안)"}}}
  }
}
```

크기 상한(검색-R7·v8): 결과가 도구별 `max_items`·`max_chars`(`tools/gateway_tools.json`)를 넘으면 `result.truncated=true` + `result.next_offset`.

---

## 9. tool_outputs — 도구 반환 (`result` 안)

### 9.1 1차 도구 3종 (완전) — 1차는 Runtime 안의 함수, 2차는 같은 함수를 Lambda·Gateway로 내보냄

공통 입력 처리(핸들러 순서, 검색-R7): 모르는 인자 키 버림 → 한도 검사(`top_k ≤ 10`) → 시간·상태 필터 강제 → 실행 → 크기 상한.

**`search_clauses`** — 입력: `query`(필수), `lang?`, `filter?{agency[], doc_type[]}`, `include_draft?`(기본 false), `doc_id?`, `as_of?`(기본 오늘), `top_k?`(기본 5, ≤10), `kb?`(1차 `main`만).

```json
{
  "$id": "contracts/tool_outputs/search_clauses.schema.json",
  "type": "object",
  "required": ["items", "as_of", "not_confirmed"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "as_of": {"type": "string"},
    "applied_filter": {"type": "object", "description": "도구가 실제로 붙인 필터(시간·상태 포함, 제안)"},
    "queries": {"type": "array", "items": {"type": "string"}, "description": "원문 + 번역 질의(번역은 2차, 제안)"},
    "items": {"type": "array", "maxItems": 10, "items": {
      "type": "object",
      "required": ["clause_ver_id", "clause_key", "piece_nos", "excerpt", "score", "version_id", "valid_from", "valid_to", "version_basis", "source_url", "trust"],
      "properties": {
        "clause_ver_id": {"type": "string"}, "clause_key": {"type": "string"},
        "doc_id": {"type": "string"}, "agency": {"type": "string"},
        "piece_nos": {"type": "array", "items": {"type": "integer"}},
        "excerpt": {"type": "string", "description": "발췌. 2차에서 <evidence id trust>로 감싸는 건 에이전트 쪽"},
        "score": {"type": "number"},
        "score_source": {"enum": ["kb", "rerank"], "description": "1차는 kb. 2차 리랭크 실패 시 kb + rerank_fallback (제안)"},
        "version_id": {"type": "string"}, "version_label": {"type": ["string", "null"]},
        "valid_from": {"type": "string"}, "valid_to": {"type": "string"},
        "published_at": {"type": ["string", "null"]}, "version_basis": {"type": "string"},
        "window_state": {"type": "string"},
        "source_url": {"type": "string"},
        "trust": {"enum": ["api_official", "web_official", "untrusted"]},
        "dup_of": {"type": ["string", "null"], "description": "[2차] 근접 중복 접기"}}}},
    "not_confirmed": {"type": "boolean", "description": "0건이면 true (NOT_CONFIRMED)"},
    "truncated": {"type": "boolean"}, "next_offset": {"type": ["integer", "null"]}
  }
}
```

**`get_clause`** — 입력: `clause_key` 또는 `clause_ver_id`(둘 중 하나 필수), `as_of?`.

```json
{
  "$id": "contracts/tool_outputs/get_clause.schema.json",
  "type": "object",
  "required": ["found", "not_confirmed"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "found": {"type": "boolean"},
    "clause": {"type": ["object", "null"],
      "required": ["clause_ver_id", "clause_key", "doc_id", "version_id", "text", "text_sha", "valid_from", "valid_to", "doc_status", "version_basis", "window_state"],
      "properties": {
        "clause_ver_id": {"type": "string"}, "clause_key": {"type": "string"}, "doc_id": {"type": "string"},
        "agency": {"type": "string"}, "section_path": {"type": "array", "items": {"type": "string"}},
        "number": {"type": ["string", "null"]},
        "version_id": {"type": "string"}, "version_label": {"type": ["string", "null"]},
        "text": {"type": "string"}, "text_html": {"type": ["string", "null"]}, "text_sha": {"type": "string"},
        "valid_from": {"type": "string"}, "valid_to": {"type": "string"},
        "published_at": {"type": ["string", "null"]}, "effective_override": {"type": ["string", "null"]},
        "doc_status": {"type": "string"}, "version_basis": {"type": "string"}, "window_state": {"type": "string"},
        "source_url": {"type": ["string", "null"]}, "file_sha": {"type": "string"},
        "trust": {"type": "string"}}},
    "nearest_prior": {"type": ["object", "null"], "description": "그날 판이 없을 때 가장 가까운 앞 판 요약(clause_ver_id·version_id·valid_from) — version_not_found 후보(그래프-R5)"},
    "not_confirmed": {"type": "boolean"}
  }
}
```

**`revision_chain`** — 입력: `clause_key`(필수), `as_of?`.

```json
{
  "$id": "contracts/tool_outputs/revision_chain.schema.json",
  "type": "object",
  "required": ["clause_key", "steps", "not_confirmed"],
  "properties": {
    "schema_version": {"const": "1.0"},
    "clause_key": {"type": "string"},
    "steps": {"type": "array", "description": "옛 판 → 새 판 순서", "items": {
      "type": "object",
      "required": ["clause_ver_id", "version_id", "valid_from", "valid_to", "doc_status", "change_type"],
      "properties": {
        "clause_ver_id": {"type": "string"}, "version_id": {"type": "string"},
        "version_label": {"type": ["string", "null"]},
        "valid_from": {"type": "string"}, "valid_to": {"type": "string"},
        "published_at": {"type": ["string", "null"]},
        "doc_status": {"type": "string"}, "window_state": {"type": "string"},
        "text_sha": {"type": "string"},
        "change_type": {"enum": ["first", "modified", "added", "deleted", "renumbered", "unchanged"], "description": "1차는 text_sha 비교로 first·modified·unchanged만(제안). 2차는 clause_change 값"},
        "change_class": {"enum": ["substantive", "editorial", null], "description": "[2차]"},
        "summary": {"type": ["string", "null"], "description": "[2차] clause_change.summary"},
        "edge_confidence": {"type": ["number", "null"], "description": "SUPERSEDES 간선 confidence (0.8 미만은 '가능성')"},
        "is_current": {"type": "boolean"}}}},
    "not_confirmed": {"type": "boolean"}
  }
}
```

### 9.2 2차 도구 7종 (칸 목록 — 09 문서가 스키마로 완성)

| 도구 | Lambda | 입력 | `result` 칸 |
|---|---|---|---|
| `get_revision_history` | rqa-tools-search | doc_id, from?, to? | versions[]{version_id, version_label, valid_from, valid_to, content_hash, doc_status, substantive, editorial}, not_confirmed |
| `compare_versions` | rqa-tools-search | clause_key 또는 doc_id, from_ver, to_ver | changes[]{clause_key, from_ver, to_ver, change_type, change_class, match_method, match_score, summary, evidence_from, evidence_to, diff(단어 단위)}, not_confirmed |
| `list_sources` | rqa-tools-search | agency? | sources[]{source, doc_id, title, latest_version_id, fetched_at, status}, not_confirmed |
| `describe_graph` | rqa-tools-graph | label? | map(그래프 지도) 또는 card{label, props[], edges[], meaning, time_rule} |
| `find_anchor` | rqa-tools-graph | text, label? | candidates[]{node_id, label, name, score} |
| `graph_neighbors` | rqa-tools-graph | node_id, rel_types?, direction?(out·in), depth(≤2), as_of? | nodes[]{id, label, props}, edges[]{id, label, src, dst, confidence, evidence, draft} |
| `traverse` | rqa-tools-graph | from_label, to_label, anchor_id, as_of? | paths[]{nodes[], edges[]} |

모든 도구 반환에 공통으로 `not_confirmed`·`truncated`·`next_offset`을 둔다. 날짜 칸마다 `version_basis`·`window_state`를 같이 준다(검색-R7).

---

## 10. 1차 → 2차에서 바뀌지 않는 것 (계약 체크리스트)

- 파일 경로 규칙(03 문서 1절)과 ID 규칙(03 문서 6절).
- 이 문서 모든 스키마의 `schema_version: "1.0"` 필수 필드. 2차는 선택 필드만 더하고 `1.x`로 올린다.
- 도구 이름 3종·입력 인자 이름·반환 필수 칸. 2차 Gateway 타깃 이름은 `rqa-tools-search___search_clauses` 꼴(권한-R3)이므로 함수 이름을 바꾸지 않는다.
- SSE 이벤트 이름 5종 + ping, `cannot_answer_reason` 값 5종, 오류 코드 8종.
- 결과 CSV 18칸의 순서와 이름.
