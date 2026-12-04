# 05 계약

> 요소 사이에 오가는 파일·이벤트·도구 반환·API의 모양과 버전 규칙을 한 곳에 모은다. 1차 → 2차 → 3차는 여기에 덧붙이기만 한다.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| JSON 계약 9종(+ 제안 2종)의 이름·핵심 필드·값 규칙 · 결과 CSV 18칸 · SSE 이벤트 · 응답 봉투와 오류 코드 8종 · 도구 10종의 이름·인자·출력 칸 · 웹 API 경로·헤더 · 버전 규칙 · 덧붙이기 장부 · 변경 절차 | ID 규칙·S3 경로·레지스트리 키·테이블과 컬럼·KB 메타데이터(→ `04-data-model.md`) · 값을 만드는 로직(→ `06-collect-dates.md` · `07-parse-ingest-kb.md` · `08-graph.md` · `09-retrieval-agent.md`) · 화면(→ `11-web.md`) · 리소스·IAM·Cedar 본문(→ `13-infra-security-ops.md`) · 판정 전체(→ `02-resolutions.md`) · JSON Schema 전문과 예(→ 받은 04) |

근거: 받은 04 §0~§10 · 받은 01 §0·§3 · 받은 02 §3·§4.1~§4.3·§4.8·§6 · 받은 03 §2.2·§3.6·§5·§7 · 받은 06 §1·§3-1·§4-4·§5-2·§10 · 받은 07 §1-1·§3·§5·§14~§18 · 받은 09 §1-1·§2~§6·§9·§11~§13·§15 · 받은 10 §2~§4·§8·§9 · 받은 12 #1·#8~#11·#16·#20 · 받은 13 §1·§3·§4 · 받은 14 §0·§1 · 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`) 0절 · 받은 P00·P02·P05·P10 · D-016·D-017·D-018

## 0. 한눈에

```text
[수집] rqa-collect-finalize ──manifest──▶ rqa-manifest-lambda ─▶ 적재 SF rqa-ingest
[파싱] 어댑터 ──blocks──▶ 분할 ──clauses · report──▶ Glue rqa-load
[결과] 수집 결과 행(RES#…) ──collect_result(CSV 18칸)──▶ rqa-web-api ─▶ 브라우저
[질의] SPA ──POST /api/chat──▶ FastAPI ──Bearer──▶ Runtime
       도구 ──envelope{result = tool_outputs}──▶ 라우터 ─▶ 조합 ──compose_output──▶ 인용 검증 ──sse_events──▶ SPA
```

- 계약 = `contracts/*.schema.json` + 같은 이름의 Pydantic 모델(`rqa_common.schemas`). 시작 버전은 `schema_version: "1.0"`.
- 버전 규칙: 선택 필드 추가 = MINOR(`1.x`) · 이름·타입·뜻 변경, 필수 추가, enum 값 삭제 = MAJOR(`2.0`) → 코드를 쓰지 않고 멈춰 묻는다(11절).
- 고정 숫자: JSON 계약 9종 · 결과 CSV 18칸 · SSE 이벤트 5종 + ping · `cannot_answer_reason` 5종 · 오류 코드 8종 · 도구 [1차] 3종 → [2차] 10종 · 웹 API [1차] 6개.
- [1차]·[2차]는 만드는 순서다. 2차에 쓰는 enum 값(`evaluate` · `guardrail` · `textract` · `rerank` · `compare` 등)은 `1.0`에 이미 들어 있고, 2차는 그 값을 쓰기 시작한다.
- 정본: `contracts/`가 생기기 전(P00 전)에는 받은 04, 생긴 뒤에는 `contracts/`(1.2절).
- 결과 CSV 17·18칸 `ref_enfc` · `diff_vs_ref`는 항상 빈 값이다(받은 13 §1, D-016).
- 열린 질문 7건(12절)은 사람이 정한다. 이 문서는 정하지 않았다. OQ-6은 우선순위 사슬로 이미 정해져 12절에 결과만 적었다.

## 1. 공통 규칙

### 1.1 위치·버전·검사

받은 04 §0 · 받은 02 §3·§4.8 · 받은 10 §6 · 받은 12 #9 · 받은 P00.

| 규칙 | 내용 |
| --- | --- |
| 위치 | `contracts/{이름}.schema.json` · 도구는 `contracts/tool_outputs/{도구}.schema.json` · 예는 `contracts/examples/`(스키마마다 예 JSON 1개) |
| 스키마 방언 | JSON Schema draft 2020-12 (제안) |
| 버전 필드 | 파일·메시지마다 `schema_version: "MAJOR.MINOR"`. 시작값 `"1.0"` |
| MINOR | 선택 필드 추가만 → `1.x` |
| MAJOR | 이름·타입·뜻 변경, 필수 추가, enum 값 삭제 → `2.0`. 코드를 쓰지 않고 멈춘다(11절) |
| 읽는 쪽 | 모르는 필드는 무시한다(tolerant reader). 스키마 기본은 `additionalProperties: true` (제안) |
| 쓰는 쪽 | 스키마 검사 후 쓴다 |
| 날짜 | 표시용 `YYYY-MM-DD` 문자열 · 시점 필터용 정수 `YYYYMMDD`(KB·DB) · 시각 ISO 8601 UTC |
| 빈 값 | 문자열 `""` = "원문이 비움"(검색-R7) · `null` = 아직 모름 또는 해당 없음 |
| enum 정본 | `rqa_common.enums`(str Enum). 스키마 생성 스크립트 `contracts/gen.py`(제안)가 같은 목록을 쓴다. `rqa_common.codes`는 조항번호·코드 추출 정규식 모듈이다(enum 아님) |
| 모델 | `rqa_common.schemas`에 계약마다 Pydantic 모델 1개: `Manifest` · `BlocksFile` · `ClausesFile` · `Report` · `CollectResultRow` · `SseMeta` · `SseStage` · `SseFinal` · `SseAbort` · `SseError` · `ComposeOutput` · `Envelope` · `SearchClausesResult` · `GetClauseResult` · `RevisionChainResult`. `rqa_common.models`는 SSM 모델 설정 전용(받은 12 #9) |
| 검사 명령 | `make contracts` = 스키마 자체 검사(`jsonschema`) + `contracts/examples/*.json` 검사 + `schemas.py`와 일치 |
| 검사 시점 | manifest: 수집 finalize가 쓰기 전 + 적재 SF 첫 단계 · blocks: 어댑터 직후 · clauses: 분할 직후 · report: 파싱 끝 · collect_result: CSV 생성 때 · sse_events·compose_output: FastAPI·Runtime 전송 전 · tool_outputs: 핸들러 반환 전(단위 테스트) |
| 프런트 타입 | `contracts/*.schema.json` → `json-schema-to-typescript` → `web/spa/src/types/` (제안) |

### 1.2 정본 관계

| 시점·대상 | 계약 본문의 정본 | 이 문서의 몫 |
| --- | --- | --- |
| `contracts/`가 생기기 전(P00 전) | 받은 04(스키마 전문·예). 받은 12·13의 판정이 그 위에 온다 | 요약·포인터 + 판정 반영. 받은 04와 다른 곳은 "받은 설계와 다른 곳·보강" 표에 있는 것뿐이다 |
| P00 뒤 | 코드의 `contracts/*.schema.json`과 `rqa_common.schemas` · `enums` | 장부(10절)와 변경 절차(11절). 스키마와 어긋나면 같은 PR에서 이 문서를 고친다(D-018) |
| 도구 | 설명문·입력 스키마 = `tools/gateway_tools.json` · 출력 = `contracts/tool_outputs/*.schema.json`(받은 09 §2) | 이름·인자·출력 칸 목록(8절) |
| 웹 API | FastAPI 라우터(`web/api/app/routers/`)와 `/api/openapi.json` | 경로·헤더 목록(9절) |

- 받은 문서는 넣은 뒤로 고치지 않는다(D-016). 계약을 바꿔야 하면 받은 04를 고치는 것이 아니라 11절 절차를 밟는다.
- intent의 설계 산출물(`aidlc/`)이 그 intent의 정본이다. 여기와 다르게 정해지면 같은 PR에서 이 문서를 고친다(D-018).

## 2. 계약 목록

스키마 파일은 모두 `contracts/` 아래다. "JSON 계약 9종"은 위 9행이다(받은 01 §3).

| 이름 | 스키마 파일 | 만드는 쪽 → 읽는 쪽 | 순서(스키마 · 쓰기 · 읽기) | 받은 절 |
| --- | --- | --- | --- | --- |
| manifest | `manifest.schema.json` | `rqa-collect-finalize`(+ `manual_put.py --emit-manifest`, 사람이 만든 재처리·무효화 JSON) → `rqa-manifest-lambda` · 적재 SF `rqa-ingest` | [1차] P00 · P02 · P05 | 04 §1 · 06 §4-4 · 12 #8 |
| blocks | `blocks.schema.json` | 파싱 Lambda 어댑터 → 분할 | [1차] P00 · P04 · P04 | 04 §2 · 07 §1-1 |
| clauses | `clauses.schema.json` | 파싱 Lambda 분할 → Glue `rqa-load`, [2차] Map B | [1차] P00 · P04 · P05 | 04 §3 · 07 §5-1 |
| report | `report.schema.json` | 파싱 Lambda → Glue · 사람 · 평가 | [1차] P00 · P04 · P05 | 04 §4 · 07 §5-2 |
| collect_result | `collect_result.schema.json` | 수집 Lambda(결과 행) → `rqa_common.collect_result` → `rqa-web-api` · 평가 스크립트 | [1차] P00 · P03 · P07·P08 | 04 §5 · 06 §10 |
| sse_events | `sse_events.schema.json` | Runtime(+ FastAPI의 ping·중계 오류) → SPA | [1차] P00 · P06 · P07 | 04 §6 · 09 §6 · 10 §3 |
| compose_output | `compose_output.schema.json` | 조합 노드(LLM) → 인용 검증(코드) | [1차] P00 · P06 · P06 | 04 §7 · 09 §3-3 |
| envelope | `envelope.schema.json` | 도구(1차 프로세스 안 함수, 2차 Lambda·FastMCP) · Glue 내부 함수 → 라우터 에이전트 | [1차] P00 · P06 · P06 | 04 §8 · 02 §4.1~§4.3 |
| tool_outputs | `tool_outputs/{search_clauses,get_clause,revision_chain}.schema.json` + [2차] 7종 | 도구 `impl.py` → 라우터 에이전트 | [1차] 3종 P00 · P06 / [2차] 7종 Q13 | 04 §9 · 09 §2·§11 |
| sources (제안) | `sources.schema.json` | 사람·Claude가 쓰는 `config/sources.yaml` → `rqa-collect-targets` · PR CI | [1차] P02 | 06 §1 |
| query_plan (제안) | `query_plan.schema.json` | 질의 처리 노드(LLM) → 라우터 · 코드 | [1차] P06 | 09 §3-1 |

- 아래 두 행은 받은 04의 목록에 없다. 받은 06·09가 "04에 추가 요청"·"제안"으로 적었다(12절 OQ-8).
- `contracts/`에 스키마 파일이 없는 JSON: `.meta.json` 사이드카(받은 06 §7) · KB `.metadata.json` · `staging/` 요약 파일 · `kg/presence.json`. 모양은 `04-data-model.md` · `06-collect-dates.md` · `08-graph.md`가 가리킨다.

## 3. 파일 계약 4종

### 3.1 manifest

받은 04 §1 · 받은 06 §3-1·§4-4 · 받은 12 #8. 수집 → 적재.

| 항목 | 내용 |
| --- | --- |
| 위치 | `s3://rqa-data-{account}/manifests/{run_id}.json`. SF에는 경로만 넘긴다(입력 256KB 한도) |
| 쓰는 쪽 | 수집 finalize Lambda가 스키마 검사 후 쓴다(받은 12 #8 — 받은 03 §1의 "수집 SF"는 이 판정으로 대체) |
| 최상위 필수 | `schema_version` · `run_id` · `trigger` · `items` |
| 최상위 선택 | `target_account`(적재-R19: 적재 SF가 `sts:GetCallerIdentity`와 비교. 원문 예에 없어 선택 필드) · `created_at`(제안) |
| `run_id` | 패턴 `^[a-z]+-\d{4}-\d{2}-\d{2}(-\d+)?$` |
| `trigger` | `schedule` · `manual` · `backfill` · `reprocess` · `upload` · `email` |
| `items[]` 필수 | `source` · `doc_id` · `action` · `s3_key` · `file_sha` |
| `items[]` 선택 | `url` · `meta_key` · `mime` · `content_hash` · `prev_content_hash` · `change_type` · `version_id_provisional` · `version_basis_provisional` · `doc_status` · `needs_ocr` · `ai_assisted` · `force_reprocess` · `version_id`(제안: `invalidate` 대상 판) · `reason`(제안) · `kind`(제안) · `trust`(제안) · `status`(제안: 수집 판정 값 그대로, 적재는 읽기만) |
| enum | `action`: `ingest` · `invalidate` / `change_type`: `NEW` · `CHANGED` · `UNCHANGED`(`force_reprocess`일 때만, 제안) / `version_basis_provisional`: `effective` · `issue` · `label` · `collection` · null / `doc_status`: `draft` · `final` · `superseded` · `withdrawn` · `invalid` / `kind`: `regulation` · `list_page` · `not_a_regulation` · `version_of` / `trust`: `api_official` · `web_official` · `untrusted` |
| 담는 범위 | `change_type`이 `NEW` 또는 `CHANGED`이고 `kind = regulation`인 항목만(받은 06 §4-4). 적재도 `regulation`만 싣는다 |
| 순서 | [1차] `trigger`는 `manual` · `backfill`, `needs_ocr`는 표시만 → [2차] `schedule`(Q04) · `needs_ocr` 사용(Q06) · `trust` 읽기(G3) · `action: invalidate`(Q09, OQ-7) → [3차] `upload`(R13). 필드 목록은 처음부터 같다 |

### 3.2 blocks · clauses · report

받은 04 §2~§4 · 받은 07 §1-1·§5 · 받은 12 #1·#20. 위치는 모두 `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/` 아래 `blocks.json` · `clauses.json` · `report.json`(불변).

| 계약 | 항목 | 내용 |
| --- | --- | --- |
| blocks | 파일 모양 | 객체 + `blocks` 배열(제안: 원문은 한 항목만 정의) |
| blocks | 파일 필수 | `schema_version` · `doc_id` · `file_sha` · `parser_version` · `blocks` (선택 `source`) |
| blocks | 블록 필수 | `block_id`(패턴 `^b\d{4,}$`) · `type` · `text` |
| blocks | 블록 선택 | `level` · `number_label` · `page` · `table`(병합 셀을 살린 HTML) · `src{adapter, ref}` · `ocr_conf`(제안, [2차] Q06) |
| blocks | `type` | `heading` · `paragraph` · `list_item` · `table` · `caption` · `header_footer` |
| blocks | `src.adapter` | `api_xml` · `kordoc` · `pdfplumber` · `textract` + `html`(받은 12 #20으로 추가, 판단 목록 0절 B11 추천대로). `textract`는 [2차] Q06 |
| clauses | 파일 필수 | `schema_version` · `doc_id` · `version_id`(패턴 `^\d{4}-\d{2}-\d{2}(\.r\d+)?$`) · `file_sha` · `parser_version` · `clauses` (선택 `source` · `method`) |
| clauses | `method` | `numbered` · `law_kr` · `law_cfr` · `webpage` · `table_rows` · `whole` · `baseline`(적재-R18). [1차]에 쓰는 값은 `law_kr` · `law_cfr` · `numbered` · `whole` |
| clauses | 조항 필수 | `clause_key` · `clause_ver_id` · `source` · `doc_id` · `version_id` · `version_basis` · `section_path` · `text` · `text_sha`(패턴 `^sha256:[0-9a-f]{64}$`) · `file_sha` · `parser_version` |
| clauses | 조항 선택 | `published_at` · `effective_at` · `effective_override` · `number` · `tables[]`(표 HTML) · `lang`(`ko` · `en`) · `page` · `is_deleted`(제안: "삭제" 조문, 키 유지·KB 제외) · `rules_reviewed`(적재-R18, [2차]) |
| clauses | 값 규칙 | `version_basis`: `effective` · `issue` · `label` · `collection` · `text`는 표를 뺀 본문 + 자리표 `[표 n]` · 조항 제목은 `section_path` 마지막 마디(제안) · `clause_key`의 조항 경로는 원문 표기 꼴(받은 12 #1, 문법은 `04-data-model.md`) |
| report | 지위 | 제안 스키마(원문은 들어갈 내용만 적음) |
| report | 필수 | `schema_version` · `doc_id` · `version_id` · `parser_version` · `clause_count` · `coverage`(그 안에서 `missing` 필수) · `schema_ok` · `verdict` |
| report | 선택 | `method` · `expected_clauses` · `numbering{skipped, duplicated}` · `empty_clauses` · `coverage{pages_low[], moved, known}` · `length{median_tokens, p95_tokens, pieces}` · `tables{count, merged, row_col_mismatch}` · `scan_pages[]`([2차] Textract 대상) · `review_kinds[]` |
| report | 값 규칙 | `verdict`: `ok` · `review`(`review`면 `staging/review/`에 항목) · `schema_ok{blocks, clauses}` · `review_kinds` 값은 `review.item.kind`(→ `04-data-model.md`) |

## 4. 결과 CSV 18칸

받은 04 §5 · 받은 06 §5-2·§10 · 받은 10 §2 · 받은 13 §1·§3 · D-016. 계약 이름 `collect_result`, `GET /api/collect/results.csv`가 이 순서로 낸다.

| # | 칸 | 타입 | 뜻·값 | 채우는 순서 |
| --- | --- | --- | --- | --- |
| 1 | `site_code` | string | 입력 CSV 코드(`PUB-{출처}-{nnn}`) | [1차] P03 |
| 2 | `url` | string | 입력 URL | [1차] P03 |
| 3 | `kind` | enum | `regulation` · `list_page` · `not_a_regulation` · `version_of` | [1차] P03 |
| 4 | `version_name` | string | 판 표기(`version_label`) | [1차] P03 |
| 5 | `enacted_date` | date 또는 `""` | 제정일 | [1차] P03(없으면 빈 값) |
| 6 | `effective_date` | date 또는 `""` | 시행일(`date_basis`가 `collection`이면 비움) | [1차] P03 |
| 7 | `revised_date` | date 또는 `""` | 개정일 | [1차] P03 |
| 8 | `date_basis` | enum 또는 `""` | `api_field` · `text_effective` · `page_field` · `text` · `file_name` · `collection` | [1차] P03 |
| 9 | `date_snippet` | string | 읽은 글 | [1차] P03 |
| 10 | `confidence` | number 또는 `""` | 0~1, 소수 2자리 | [1차] P03 |
| 11 | `is_current` | boolean | 저장하지 않고 CSV를 만들 때 계산: `LATEST`가 가리키는 판 + `doc_status = final` + `valid_to = 99991231` | [1차] P03 |
| 12 | `status` | enum | `NEW` · `CHANGED` · `UNCHANGED` · `QUARANTINED` · `BLOCKED` · `NOT_FOUND` · `ERROR` | [1차] P03 |
| 13 | `reason_summary` | string | 사유 요약 | 1차는 빈 값 → [2차] Q01 |
| 14 | `reason_quote` | string | 원문 인용(8자 이상, 원문에 글자 그대로) | 1차는 빈 값 → [2차] Q01 |
| 15 | `source_url` | string | 날짜를 읽은 페이지(실제로 읽은 주소 `final_url`) | [1차] P03 |
| 16 | `check_needed` | enum 또는 `""` | `pattern_missing` · `crawl_suspect` · `collection_only` · `date_conflict` · `same_date_review` · `list_page` · `unsure`. 빈 값 = 확인 불필요 | [1차] P03(`unsure`는 [2차] Q01부터) |
| 17 | `ref_enfc` | date 또는 `""` | 참조 목록 시행일(참고 칸) | 항상 빈 값 |
| 18 | `diff_vs_ref` | enum 또는 `""` | `match` · `mismatch` · `""` (제안 값) | 항상 빈 값 |

| 규칙 | 내용 |
| --- | --- |
| 파일 | UTF-8 BOM 포함 · 줄바꿈 CRLF · RFC 4180 따옴표 · 빈 값은 빈 칸 · date는 `YYYY-MM-DD` |
| 행 | 입력 행 1개 = CSV 행 1개. 기본은 가장 최근 실행(`RUN`/`LATEST`). 결과 행이 하나도 없으면 머리 행만 |
| 스키마 필수 | `site_code` · `url` · `kind` · `status` · `check_needed` |
| API JSON에만 | `schema_version`(CSV에는 칸 없음, 제안) · `history[]`(판 이력 펼침, 항목 `version_id` · `version_name` · `effective_date` · `date_basis` · `reason_summary`, 제안 — [2차] Q15) |
| 원천 | 레지스트리 결과 행 `RES#{run_id}#{site_code}`. CSV `status` 값은 속성 `row_status`에 있다. 레지스트리 `FAILED` → CSV `ERROR`(제안) |
| 만드는 곳 | `rqa_common.collect_result`의 `rows_for_run(run_id)` · `to_csv(rows)`(제안). 웹 API와 평가 스크립트가 같이 쓴다 |
| 응답 | `text/csv; charset=utf-8` · `Content-Disposition`(`collect_results_{run_id}.csv`) · `X-Run-Id` · `X-Row-Count` · 실행 없음 204 |
| 17·18칸 | 칸은 계약대로 두고 값은 항상 비운다. 참조 목록 파일은 리포에 넣지 않는다 |
| 여러 코드 | `check_needed`에 코드가 여러 개일 때의 표현은 열린 질문(OQ-1) |

## 5. SSE 이벤트

받은 04 §6 · 받은 09 §1-1·§6 · 받은 10 §3 · 받은 12 #10. `POST /api/chat`의 응답이고 Runtime이 만든 이벤트를 FastAPI가 그대로 중계한다.

### 5.1 프레임과 순서

| 규칙 | 내용 |
| --- | --- |
| 프레임 | `event: {type}\ndata: {json}\n\n` |
| ping | 주석 줄 `: ping\n\n`(데이터 없음). FastAPI가 첫 바이트로 바로 1번, 그 뒤 이벤트 사이가 10~15초 비면 보낸다 |
| 순서 | `: ping` → `stage`(`query`, `start`) → `meta` → `stage`… → 끝 이벤트 |
| 1번뿐 | `meta`는 질의 처리 뒤 1번, `final`은 인용 검증 뒤 1번. 검증이 끝난 답만 보낸다(토큰 단위 표시 없음) |
| 끝 이벤트 | `final` · `abort` · `error` 중 하나를 받으면 끝 |
| 재시도 | Runtime·FastAPI 모두 자동 재시도 없음(같은 요청이 두 번 돌지 않게) |
| 끊김 | 끝 이벤트 전에 스트림이 끊기면 클라이언트가 `error{code: STREAM_CLOSED, retryable: true}`로 처리(제안, OQ-2) |

### 5.2 이벤트별 data

| event | 누가·언제 | 필수 | 선택·값 |
| --- | --- | --- | --- |
| `meta` | Runtime, 질의 처리 뒤(적용된 값) | `type` · `query_id` · `as_of` | `schema_version` · `version_basis`(문자열 또는 null) · `filters{agency[], doc_type[], include_draft}`(배열은 null 가능) |
| `stage` | Runtime, 노드 시작·끝 | `type` · `node` · `status` | `node`: `query` · `router` · `evaluate` · `compose` · `verify`(1차는 `evaluate` 없음, [2차] Q12) · `status`: `start` · `done` · `skip` · `tool_calls`(정수) |
| `final` | Runtime, 인용 검증 뒤 | `type` · `answer` · `citations` · `cannot_answer` | `confidence`(number 또는 null) · `low_evidence` · `cannot_answer_reason`(6절) · `candidates[]{clause_ver_id, title}`(찾을 수 없을 때 최대 3, `title`은 `section_path` 마지막 마디) · `question_type` · `prompt_version` |
| `abort` | Runtime, 상한 도달 | `type` · `reason` | `reason`: `time_limit` · `token_budget` · `llm_calls` |
| `error` | Runtime 또는 FastAPI(중계 실패) | `type` · `code` · `retryable` | `code`는 7절 오류 코드 · `message`(제안: 사용자용 짧은 문구) |

- `question_type`: `clause_search` · `revision_history` · `agency_compare` · `impact` · `out_of_scope`. 시점 질의는 유형이 아니라 `as_of`로 표시한다. `impact`는 [2차] Q12부터 쓴다.
- 받은 10 §3-3은 FastAPI·클라이언트가 내는 `error.code`로 `UNAUTHORIZED`(SSE 전 HTTP 401) · `RUNTIME_UNAVAILABLE` · `RUNTIME_REJECTED` · `THROTTLED` · `STREAM_CLOSED` · `INTERNAL`을 제안한다. 8종 밖의 값이라 열린 질문이다(OQ-2).

### 5.3 final.citations 칸

| 구분 | 칸 |
| --- | --- |
| 필수 | `n` · `clause_ver_id` · `clause_key` · `version_id` · `valid_from` · `doc_status` · `source_url` · `text_sha` |
| 선택 | `version_label` · `valid_to` · `published_at` · `effective_override` · `version_basis` · `trust`(`api_official` · `web_official` · `untrusted`) · `quote`(제안: compose 출력 그대로) · `agency`(제안: 카드 표시) · `section_path`(제안: 카드 표시) |
| 규칙 | `n`은 compose 출력과 같은 번호(제안: 본문 `[n]` 연결) · 날짜는 `YYYY-MM-DD` 문자열 · 표시 칸은 코드가 `meta.clause`에서 채운다 · 현행 판의 `valid_to` 표시값은 열린 질문(OQ-3) |

## 6. compose_output과 cannot_answer_reason

받은 04 §7 · 받은 09 §3-3·§4·§5·§13. 조합 노드(LLM)가 내는 JSON이고, 코드가 인용 검증 뒤 `final`로 바꾼다(검증 알고리즘은 `09-retrieval-agent.md`).

| 항목 | 내용 |
| --- | --- |
| 필수 | `question_type` · `answer` · `citations` · `cannot_answer` · `cannot_answer_reason` · `prompt_version` |
| 선택 | `schema_version` · `confidence`(LLM 자기 보고, 참고만) |
| `citations[]` | 필수 `n` · `clause_ver_id` · `quote` / 선택 `clause_key` · `version_id` · `valid_from` · `published_at` · `version_basis` · `source_url` · `trust` |
| LLM이 채우는 칸 | `n` · `clause_ver_id` · `quote` · `answer` · `question_type` · `cannot_answer` · `cannot_answer_reason`뿐. 나머지 인용 칸은 코드가 `meta.clause`에서 채운다(제안: LLM이 날짜를 지어내지 않게) |
| 값 규칙 | `answer`는 `[n]` 번호 인용 포함 · `quote`는 근거 본문 그대로 8자 이상(제안) · `prompt_version` 예 `compose@7` |

| `cannot_answer_reason` | 나오는 곳 | 순서 |
| --- | --- | --- |
| `no_evidence` | 근거 0 · 인용 전부 삭제 | [1차] P06 |
| `version_not_found` | `as_of`에 유효한 판 없음 | [1차] P06 |
| `out_of_scope` | 질의 처리 판정 | [1차] P06 |
| `budget_exceeded` | 상한 도달 + 근거 없음 | [1차] P06 |
| `guardrail` | Guardrails G1(입력)·G2(출력) 탐지. G1도 `error`가 아니라 `final`로 보낸다 | [2차] Q14 |
| null | 답함(`cannot_answer = false`) | [1차] P06 |

## 7. 응답 봉투와 오류 코드

받은 04 §8 · 받은 02 §4.1~§4.3 · 받은 09 §2-4 · 받은 10 §2. 도구 Lambda·FastMCP·프로세스 안 도구(1차)·Glue 내부 함수가 같은 봉투를 쓴다.

| 항목 | 내용 |
| --- | --- |
| 필수 | `status`(`ok` · `error`, 값 제안) · `request_id` |
| 선택 | `schema_version` · `result`(도구별 tool_outputs) · `error`(객체 또는 null) |
| `error` | 필수 `code` · `message` · `retryable` / 선택 `hint`(제안: 다음 행동 힌트, 예 "find_anchor로 ID를 먼저") |
| 0건 | 오류가 아니다. `status: ok` + `result.items = []` + `result.not_confirmed = true`(NOT_CONFIRMED, "이번 조회로는 확인되지 않음") |
| 크기 상한 | 도구별 `max_items` · `max_chars`(`tools/gateway_tools.json`)를 넘으면 `result.truncated = true` + `result.next_offset` |
| 메시지 | 짧은 문장(코드 + 다음 행동 힌트). 원문 예외는 CloudWatch 로그에만 남긴다 |
| 구현 | `rqa_common.envelope`의 `ok()` · `err()` · `wrap()`. `RqaError` → `err()`, 그 밖의 예외 → `UNAVAILABLE`. `retryable`을 안 주면 `errors.RETRYABLE[code]` |

| 코드 | 뜻 | `retryable` | HTTP(FastAPI) | 힌트 예 | 처음 쓰는 순서 |
| --- | --- | --- | --- | --- | --- |
| `INVALID` | 인자·입력 형식 틀림, 한도 초과(`top_k` > 10 등) | false | 400 | "top_k는 10 이하" | [1차] |
| `NOT_FOUND` | ID·문서 없음 | false | 404 | "find_anchor로 ID를 먼저"(원문 예) | [1차] |
| `UNAVAILABLE` | 의존 서비스 일시 실패, Aurora 깨어남 백오프 소진 | true | 503 | "잠시 후 다시" | [1차] |
| `FORBIDDEN` | 권한·정책 거부(Cedar·IAM·역할) | false | 403 | "비교 KB는 dev·admin만" | 도구 쪽은 [2차] Q13 |
| `BUDGET` | 요청당 호출·토큰·시간 상한 도달 | false | 200 + `abort` 이벤트 | — | 도구 쪽은 [2차] Q12·Q13 |
| `THROTTLED` | 스로틀(재시도 가능) | true | 429 | "백오프 후 재시도" | [1차] |
| `QUOTA_EXCEEDED_DAILY` | 일일 한도 초과(재시도 안 함, 실행 실패) | false | 429 | "내일 다시 / 한도 상향" | [2차] Q09·Q13 |
| `CONFIG_ERROR` | 설정·SSM·환경 변수 누락 | false | 500 | "SSM /rqa/models/{node} 확인" | [1차] |

- SSE `error.code`는 같은 코드를 쓴다. `BUDGET`만 `error`가 아니라 `abort` 이벤트로 보낸다.
- 웹 API의 HTTP 오류 본문은 `{"error": {"code", "message"}}`(제안)이고 봉투와 다른 모양이다.
- 예외 클래스는 코드마다 1개(`InvalidError` · `NotFoundError` · `UnavailableError` · `ForbiddenError` · `BudgetError` · `ThrottledError` · `QuotaExceededDailyError` · `ConfigError`), `from_boto()`가 AWS 오류를 옮긴다(받은 02 §4.2).

## 8. 도구 계약

### 8.1 공통

받은 04 §8·§9 · 받은 09 §2·§11 · 받은 12 #11·#16.

| 규칙 | 내용 |
| --- | --- |
| 한 구현 | `tools/search/impl.py`(`search_clauses` · `get_clause`) · `tools/graph/impl.py`(`revision_chain`). [1차] Runtime이 `impl`을 직접 import해 Strands `@tool`로 감싼다(`agent/tools_local.py`, 제안). [2차] 같은 `impl`을 `handler.py`(Lambda) · `mcp.py`(FastMCP, SDK 2.x면 `MCPServer`)로 감싼다 → 이름·입력 스키마·출력 봉투가 1차와 2차에 같다 |
| 핸들러 순서 | 모르는 인자 키 버림 → 한도 검사(`top_k ≤ 10`) → 시간·상태 필터 강제 → 실행 → 크기 상한 |
| 강제 필터 | `valid_from ≤ as_of < valid_to AND doc_status = final`(초안 요청이면 `final` · `draft`). `as_of`를 지정한 질의는 `version_basis ≠ collection` + `window_state`가 `closed` · `open`. LLM 인자로 끄지 못한다 |
| 공통 출력 | 모든 도구 반환에 `not_confirmed` · `truncated` · `next_offset`. 날짜 칸마다 `version_basis` · `window_state`를 같이 준다. 빈 칸 `""` = "원문이 비움" |
| 설명문 | 6항목 틀: [언제 쓰나] · [먼저 부를 것] · [답에 쓰는 필드] · [이어 읽기] · [0건·오류일 때] · [지어내지 않기](받은 09 §11-2) |
| 1차 번역 질의 | 도구 입력은 그대로 두고 라우터가 `queries.ko` · `queries.en`으로 `search_clauses`를 두 번 부른다. 코드가 `clause_ver_id`로 합친다(받은 12 #11) |

### 8.2 1차 3종

받은 04 §9.1 · 받은 09 §2-1~§2-4. 순서 [1차] P06. 상한은 시작값(추정).

| 도구 | 항목 | 내용 |
| --- | --- | --- |
| `search_clauses` | 입력 | `query`(필수) · `lang?`(`ko` · `en`) · `filter?{agency[], doc_type[]}` · `include_draft?`(기본 false) · `doc_id?` · `as_of?`(`YYYY-MM-DD`, 기본 오늘) · `top_k?`(기본 5, 10 이하, 넘으면 `INVALID`) · `kb?`(1차 `main`만) |
| `search_clauses` | 출력 필수 | `items` · `as_of` · `not_confirmed` / `items[]`: `clause_ver_id` · `clause_key` · `piece_nos` · `excerpt` · `score` · `version_id` · `valid_from` · `valid_to` · `version_basis` · `source_url` · `trust` |
| `search_clauses` | 출력 선택 | `schema_version` · `applied_filter`(제안: 도구가 실제로 붙인 필터) · `queries`(제안) · `truncated` · `next_offset` / `items[]`: `doc_id` · `agency` · `score_source`(`kb` · `rerank`, 1차는 `kb`) · `version_label` · `published_at` · `window_state` · `dup_of`([2차]) |
| `search_clauses` | 규칙 | `items` 최대 10 · `excerpt`는 조각 본문(헤더 제외) 앞 600자(제안) · 0건이면 `items = []` + `not_confirmed = true` · `max_items` 5 · `max_chars` 6,000 |
| `get_clause` | 입력 | `clause_key` 또는 `clause_ver_id`(둘 중 하나 필수, 둘 다면 `clause_ver_id`) · `as_of?`(`clause_key`일 때만: 그날 유효한 `final` 판) |
| `get_clause` | 출력 필수 | `found` · `not_confirmed` / `clause`(객체 또는 null): `clause_ver_id` · `clause_key` · `doc_id` · `version_id` · `text` · `text_sha` · `valid_from` · `valid_to` · `doc_status` · `version_basis` · `window_state` |
| `get_clause` | 출력 선택 | `schema_version` · `nearest_prior`(객체 또는 null: `clause_ver_id` · `version_id` · `valid_from`) / `clause`: `agency` · `section_path` · `number` · `version_label` · `text_html` · `published_at` · `effective_override` · `source_url` · `file_sha` · `trust` |
| `get_clause` | 규칙 | 그날 판이 없으면 `found = false` + `nearest_prior`(조합이 `version_not_found`로 씀) · 없으면 `error{code: NOT_FOUND, message: "search_clauses로 먼저 찾을 것"}` · `max_items` 1 · `max_chars` 8,000 |
| `revision_chain` | 입력 | `clause_key`(필수) · `as_of?`(없으면 오늘) |
| `revision_chain` | 출력 필수 | `clause_key` · `steps` · `not_confirmed` / `steps[]`: `clause_ver_id` · `version_id` · `valid_from` · `valid_to` · `doc_status` · `change_type` |
| `revision_chain` | 출력 선택 | `schema_version` / `steps[]`: `version_label` · `published_at` · `window_state` · `text_sha` · `change_class`(`substantive` · `editorial` · null, [2차]) · `summary`([2차]) · `edge_confidence`(0.8 미만은 "가능성") · `is_current` |
| `revision_chain` | 규칙 | `steps`는 옛 판 → 새 판 · `change_type`: `first` · `modified` · `added` · `deleted` · `renumbered` · `unchanged`(1차는 `text_sha` 비교로 `first` · `modified` · `unchanged`만, 제안) · 0건이면 `not_confirmed = true` · `max_items` 20 · `max_chars` 4,000 |

### 8.3 2차 7종과 Gateway

받은 04 §9.2·§10 · 받은 09 §11·§12·§15. 순서 [2차] Q13(스키마 전문은 Q13에서 완성). Lambda 이름 = Gateway 타깃 이름.

| 도구 | Lambda | 입력 | `result` 칸 | 원천 |
| --- | --- | --- | --- | --- |
| `get_revision_history` | `rqa-tools-search` | `doc_id` · `from?` · `to?` | `versions[]{version_id, version_label, valid_from, valid_to, content_hash, doc_status, substantive, editorial}` · `not_confirmed` | `meta.clause` · `meta.clause_change` · 레지스트리 |
| `compare_versions` | `rqa-tools-search` | `clause_key` 또는 `doc_id` · `from_ver` · `to_ver` | `changes[]{clause_key, from_ver, to_ver, change_type, change_class, match_method, match_score, summary, evidence_from, evidence_to, diff(단어 단위)}` · `not_confirmed` | `meta.clause_change` |
| `list_sources` | `rqa-tools-search` | `agency?` | `sources[]{source, doc_id, title, latest_version_id, fetched_at, status}` · `not_confirmed` | 레지스트리 |
| `describe_graph` | `rqa-tools-graph` | `label?` | `map`(그래프 지도) 또는 `card{label, props[], edges[], meaning, time_rule}` | `tbox.label_card` · `summary` |
| `find_anchor` | `rqa-tools-graph` | `text` · `label?` | `candidates[]{node_id, label, name, score}` | `reg_vocab.yaml` + `kg.node` |
| `graph_neighbors` | `rqa-tools-graph` | `node_id` · `rel_types?` · `direction?`(`out` · `in`) · `depth`(2 이하) · `as_of?` | `nodes[]{id, label, props}` · `edges[]{id, label, src, dst, confidence, evidence, draft}` | `kg`(재귀 CTE) |
| `traverse` | `rqa-tools-graph` | `from_label` · `to_label` · `anchor_id` · `as_of?` | `paths[]{nodes[], edges[]}` | `tbox.routes` → `graph_sql` |

| 항목 | 내용 |
| --- | --- |
| 10종 배치 | `rqa-tools-search`: `search_clauses` · `get_clause` + 위 3종 / `rqa-tools-graph`: `revision_chain` + 위 4종 |
| Gateway 도구 이름 | `{타깃}___{도구}` 꼴, 예 `rqa-tools-search___search_clauses`. Cedar action은 `AgentCore::Action::"rqa-tools-search___search_clauses"` → 함수 이름을 바꾸지 않는다(권한-R3) |
| 한도 이중 방어 | Cedar P3 `depth > 2` · P4 `top_k > 10` · P5 `kb == "compare"`(dev·admin·기계 클라이언트 외) forbid와 같은 한도를 도구 Lambda가 한 번 더 본다. 역할 claim은 `rqa_role`(`user` · `reviewer` · `admin` · `dev`) |
| 1차 3종에 더하는 것 | `search_clauses` 선택 입력 `query_translated`(제안, MINOR — 도구 안에서 두 번 Retrieve 후 합집합, [2차] Q11) · `score_source = rerank` · `dup_of` · `queries`에 번역 질의 · `revision_chain`의 `change_type` 6값 전부 · `change_class` · `summary`(Q08 뒤) |
| `kb` | 값 `compare`는 `1.0`부터 enum에 있다. [1차] `400 INVALID`로 거절 → [2차] 권한 규칙만 생김(OQ-4) → [3차] R07에서 비교 KB와 함께 동작 |

## 9. 웹 API

### 9.1 1차 6개

받은 10 §2·§3-1 · 받은 04 §6 · 받은 01 §3. 순서 [1차] P07. 경로는 모두 `/api/...`이고 CloudFront가 접두를 떼지 않는다.

| 메서드 | 경로 | 요청 | 응답 | 권한 |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | — | `{"ok": true, "version"}` | 없음(제안: 배포 확인용) |
| GET | `/api/auth/me` | — | `{"sub", "username", "groups": ["user"], "rqa_role": "user"}`. `rqa_role`은 그룹 중 가장 높은 것(admin > dev > reviewer > user, 제안) | 로그인 |
| POST | `/api/chat` | `{"question", "session_id", "as_of"?, "kb"?}` | SSE(5절) | user+ |
| POST | `/api/chat/{session_id}/stop` | `{}` | `{"stopped": true}` → `StopRuntimeSession`(Bearer) | user+(본인 세션. 세션과 `sub` 확인은 2차, 제안) |
| GET | `/api/clauses?ver=…` | `ver`는 `clause_ver_id`(URL 인코딩) | `meta.clause` 한 행(`text` · `text_html` · 표시 칸) | user+ (구현은 선택) |
| GET | `/api/collect/results.csv?run_id=` | `run_id`가 없으면 최근 실행 | 4절 | user+ |

- 요청 본문: `question` string · `session_id` string(UUID, 33자 이상 — 웹은 UUID v4 36자) · `as_of?` `YYYY-MM-DD` · `kb?` `main` 또는 `compare`(1차는 `main`만, `compare`는 `400 INVALID`).
- 조항 ID는 `/` · `@` · 한글이 들어가 경로 변수 대신 쿼리 문자열로 받는다.
- 문서 경로: `docs_url="/api/docs"` · `openapi_url="/api/openapi.json"`.

### 9.2 2차 추가

받은 10 §8·§9. 순서 [2차] Q15(패턴 승인 보기는 Q19). 1차 6개는 그대로 둔다.

| 메서드 | 경로 | 내용 | 권한 |
| --- | --- | --- | --- |
| GET | `/api/documents` | 문서·버전 목록(기관 필터) | user+ |
| GET | `/api/clauses?key=&as_of=` | `clause_key`로 `as_of`에 유효한 판(없으면 오늘) | user+ |
| GET | `/api/clauses/diff?key=&from=&to=` | 단어 단위 DIFF + `change_class` · `summary` · `evidence` · `match_method` · `confidence` | user+ |
| GET | `/api/revisions` | 최근 수집·개정, 출처별 상태 | user+ |
| GET | `/api/reviews?kind=` | 검토 대기 목록. 필드 `target{doc_id, version_id, clause_ver_id}` · `reason` · `evidence` · `run_id` · `source_url`. `kind` 값은 `04-data-model.md` | reviewer+ |
| POST | `/api/reviews/{id}/decision` | 결정 기록만(승인·반려·메모, PR 링크). kg·레지스트리에 직접 쓰지 않는다 | reviewer+ |
| GET | `/api/eval/runs` | 실행 목록·유형별 점수·비용 | user+ |
| GET | `/api/eval/runs/{id}` | 문항별 결과·trace 링크 | user+ |
| GET | `/api/eval/compare?a=&b=` | 두 실행의 문항별 차이 | user+ |
| GET | `/api/admin/models[/{node}]` | 노드별 모델 보기(SSM `/rqa/models/*`). 바꾸기(PUT)는 [3차] R14로 미룬다(OQ-6, 판단 목록 B18 · 받은 14 §1 R14) | admin |
| GET | `/api/admin/sources` | 배포된 `sources.yaml` + 레지스트리 상태·신선도. 패턴 승인 보기는 이 경로 확장(제안) | admin(패턴 승인 보기는 reviewer·admin) |
| GET | `/api/collect/results?agency=&status=&check=&run_id=` | 결과 행 목록 + 판 이력(`history`) | user+ |

- 재처리·무효화 매니페스트는 SPA가 JSON 파일로 만들어 주기만 한다. API가 없다.
- [3차] 이름만(받은 10 3차 · 받은 14 §1): `PUT /api/admin/models/{node}`(R14) · `POST /api/uploads`(R13) · `PUT /api/admin/source-candidates/{id}`(R01) · `kb = compare` 웹 토글(R07) · 기준 시점 직접 선택(R15, 요청의 `as_of`는 처음부터 있다).

### 9.3 헤더와 인증 사슬

받은 10 §3-1·§4 · 받은 09 §6 · 받은 01 §3. AWS 쪽 이름은 받은 문서 기준이고 이 세션에서 확인하지 않았다.

| 구간 | 헤더·값 | 규칙 |
| --- | --- | --- |
| SPA → FastAPI | `X-Auth-Token: <Cognito 액세스 토큰>` | OAC가 `Authorization`을 SigV4로 덮어쓰기 때문에 따로 둔다 |
| SPA → FastAPI(POST·PUT) | `x-amz-content-sha256: <본문 SHA-256 hex>` | 401이면 토큰 갱신 → 본문 해시 다시 계산 → 1회 재시도 |
| FastAPI 검증 | — | JWKS 서명 · 만료 · `token_use = access` · `client_id`가 SPA 클라이언트(`rqa-spa`). `aud`로 검증하지 않는다. 역할은 [1차] `cognito:groups`(`user` · `reviewer` · `admin` · `dev`, 없으면 `user`) → [2차] `rqa_role` claim |
| FastAPI → Runtime | `Authorization: Bearer <같은 액세스 토큰>` · `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id: <session_id>` · `Content-Type: application/json` · `Accept: text/event-stream` | Runtime은 JWT 인바운드(허용 client_id = SPA 클라이언트). `rqa-web-api`에는 `InvokeAgentRuntime` 권한이 없다 |
| Runtime 호출 | `POST https://bedrock-agentcore.ap-northeast-2.amazonaws.com/runtimes/{url-encoded ARN}/invocations` | 본문 `{"question", "session_id", "as_of"?, "kb"?, "query_id"}`. `query_id`는 FastAPI가 만든 UUID |
| Runtime → Gateway | 같은 액세스 토큰 | [2차] Q13 |
| SSE 응답 | `Content-Type: text/event-stream` · `Cache-Control: no-cache` · `X-Accel-Buffering: no` | 압축을 끈다 |

## 10. 덧붙이기 장부

### 10.1 바뀌지 않는 것

받은 01 §3(15행 전부) · 받은 04 §10(5항목 — 아래 1·2·7·8·9·12행에 들어 있다). 2차·3차 작업은 아래를 고치지 않고 더하기만 한다.

| # | 계약 | 정본(받은 문서) | 기준선 문서 | 허용되는 것 |
| --- | --- | --- | --- | --- |
| 1 | ID: `clause_key` · `clause_ver_id` · `version_id`(`.r2`) · `text_sha` · `file_sha` · `content_hash` · `parser_version` · `run_id` · 노드 ID | 03 §6 | `04-data-model.md` | 없음(고정) |
| 2 | S3 접두사·파일 이름(`raw/…/{file_sha}` · `parsed/…/{parser_version}/` · `curated/kb/` 이름 규칙 · `manifests/{run_id}.json`) | 03 §1 | `04-data-model.md` | 새 접두사 추가 |
| 3 | 레지스트리 키 `DOC#…`/`VER#…`/`LATEST`/`DOC`/`RES#…`/`RUN#…`/`LOCK#INGEST`, GSI1·GSI2 | 03 §2 | `04-data-model.md` | 새 항목 종류·속성 추가 |
| 4 | Aurora 스키마·테이블·컬럼 이름(1차에 모든 테이블 생성) | 03 §3 | `04-data-model.md` | 컬럼 추가, 행 채우기 |
| 5 | DB 사용자 5개·시크릿 이름 | 03 §4 | `04-data-model.md` | 없음(고정) |
| 6 | KB `.metadata.json` 필드 15개 + `trust` | 03 §5 | `04-data-model.md` | `codes` · `dup_group` 추가 |
| 7 | JSON 계약 9종의 `schema_version: "1.0"`(manifest · blocks · clauses · report · collect_result · sse_events · compose_output · envelope · tool_outputs) | 04 | 이 문서 3~8절 | 선택 필드 추가 + `1.x` |
| 8 | 도구 이름 3종 · 입력 인자 이름 · 반환 필수 칸. Gateway 타깃 `rqa-tools-search` · `rqa-tools-graph`와 도구 이름 꼴 | 04 §9·§10 | 이 문서 8절 | 새 도구, 선택 인자·칸 추가 |
| 9 | 오류 코드 8종 · `cannot_answer_reason` 5종 · SSE 이벤트 5종 + ping | 02 §4.3 · 04 | 이 문서 5~7절 | 없음(고정) |
| 10 | 웹 API 경로 `/api/...`(1차 6개) · 요청 `{question, session_id, as_of?, kb?}` · 헤더 `X-Auth-Token` + `x-amz-content-sha256` | 10 §2·§4 | 이 문서 9절 | 새 경로 추가 |
| 11 | 인증 사슬: SPA → FastAPI(`X-Auth-Token`) → Runtime(`Authorization: Bearer`, JWT 인바운드) | 05 · 10 | `13-infra-security-ops.md` | 2차에 Gateway가 같은 토큰 |
| 12 | 결과 CSV 18칸의 순서와 이름 | 04 §5 | 이 문서 4절 | 없음(고정) |
| 13 | 저장소 폴더 정본 트리 · `rqa_common` 모듈 이름·공개 함수 | 02 §1·§4 | `03-architecture.md` | 폴더·함수 추가 |
| 14 | 리소스 이름(스택 7개, `rqa-*` 역할·함수·시크릿·SSM 경로) | 05 | `13-infra-security-ops.md` | 리소스 추가 |
| 15 | 그래프 간선 이름(`HAS_VERSION` · `HAS_CLAUSE` · `SUPERSEDES`)과 idRule | 03 · 08 | `08-graph.md` | 간선·노드 종류 추가 |

### 10.2 더해지는 것

받은 01 §1 · 받은 03 §7 · 받은 P10 · 받은 14 §1. "쓰기 시작"은 이미 `1.0`에 있는 값·칸을 채우기 시작한다는 뜻이고 스키마는 바뀌지 않는다. 작업 PR은 이 표에 한 줄을 더한다.

| 순서 | 작업 | 더해지는 것 |
| --- | --- | --- |
| [2차] | Q01 | CSV 13·14칸 값 · `check_needed = unsure` 쓰기 시작 · 레지스트리 속성 `reason_verdict` · SSM 키 `/rqa/models/reason`(제안) |
| [2차] | Q02 | 레지스트리 항목 `HOST#{host}`(제안) · `ATT#{기관 파일 ID}` · `review.item.kind` `same_label_changed` · `hub_mapping_missing` · `sources.yaml` 칸 `robots_override` · `reason` · `size.drop_ratio` · `hash.mode: rows` |
| [2차] | Q03 | `sources.yaml` 칸 `fetch.wait_for` · `fetch.main_link` · `fetch.version` · `match.link_pattern` · `match.attach_pattern` · `.meta.json`의 `collector.stage = playwright` |
| [2차] | Q04 | `manifest.trigger = schedule` 쓰기 시작 · `sources.yaml` 칸 `cycle` · `rate_limit.per_run_max` · 레지스트리 속성 `last_checked_at` |
| [2차] | Q05 | `collector.stage = harness` · `ai_assisted = true` 쓰기 시작 |
| [2차] | Q06 | `blocks.src.adapter = textract` · `blocks[].ocr_conf` · `report.scan_pages` 쓰기 시작 · S3 `_ocr/textract.json` · `parser_version`에 `+textractor-{v}` · `review.item.kind` `ocr_low_conf` · `clauses.method` `table_rows` · `webpage` |
| [2차] | Q07 | `clauses.method = baseline` 쓰기 시작 · `clauses[].rules_reviewed` |
| [2차] | Q08 | `meta.clause_change` 행(테이블은 1차 생성) · 레지스트리 판 `status` `REVISED` · `EDITORIAL` · 속성 `revision_counts` · S3 `staging/change/` · `revision_chain`의 `change_class` · `summary` · `change_type` 6값 · `review.item.kind` `change_low_conf` |
| [2차] | Q09 | `manifest.items[]`의 `action = invalidate` · `reason` · `version_id` · `force_reprocess` 쓰기 시작(OQ-7) · `result_code` `LOAD_HELD` · 레지스트리 속성 `notified_at` |
| [2차] | Q10 | `kg.edge` 행 `ISSUED_BY` · `REPLACES` · `REFERENCES` · `ABOUT` · 판 → 판 `SUPERSEDES` · `kg.node` 라벨 `Agency` · `Topic` · `ExternalRef` · `kg.judgement` 행 · `window_state` `conflict` · `same_date_review` · S3 `kg/staging/` · `kg/proposals/` · `review.item.kind` `about_rejected` |
| [2차] | Q11 | `search_clauses` 선택 입력 `query_translated`(제안, MINOR) · 출력 `score_source = rerank` · `dup_of` · KB 메타데이터 `codes` · `dup_group` |
| [2차] | Q12 | `stage.node = evaluate` · `question_type = impact` 쓰기 시작 · SSM 키 `/rqa/models/evaluate` 읽기 시작(파라미터는 [1차] P06에 다른 키와 함께 만든다 — 받은 05 §3.4, `09-retrieval-agent.md`) · `review.item.kind` `impact` · `revision` |
| [2차] | Q13 | 도구 7종과 `contracts/tool_outputs/` 스키마 7개 · `tools/gateway_tools.json` 10종 · Gateway 타깃 2개 · `rqa_role` claim · 오류 코드 `FORBIDDEN` · `BUDGET` · `QUOTA_EXCEEDED_DAILY`를 도구에서 쓰기 시작 |
| [2차] | Q14 | `cannot_answer_reason = guardrail` 쓰기 시작 · `trust = untrusted` 값이 생김 · `review.item.kind` `guardrails`(적재 쪽 G3) |
| [2차] | Q15 | 웹 API 12행(9.2절) · `collect_result.history`(API JSON) · `review.decision` 행 |
| [2차] | Q16~Q18 | JSON 계약은 그대로. `app.eval_run` · `app.eval_item` 값, 지표, CI 잡만 더한다 |
| [2차] | Q19 | `GET /api/admin/sources` 확장(패턴 승인 보기, 제안) |
| [3차] | R01 | `sources.yaml` 칸 `discovery` · 테이블 `meta.source_candidate` · `PUT /api/admin/source-candidates/{id}` |
| [3차] | R03 | S3 Tables `crawl_history` · `parse_snapshot` · 적재 지문 `fingerprint` · S3 `staging/athena/` |
| [3차] | R07 | KB `rqa-kb-compare` · `kb = compare` 실제 동작(API·웹 토글) |
| [3차] | R09·R10 | `kg.edge` 행 `EQUIVALENT_TO` · 무효화 정리(간선 invalid·구간 닫기) |
| [3차] | R13 | `manifest.trigger = upload` 쓰기 시작 · S3 `upload/` · `POST /api/uploads` |
| [3차] | R14·R15 | 모델 바꾸기 allowlist(`models_allowlist.yaml`, OQ-6) · 웹의 `as_of` 직접 선택(요청 칸은 그대로) |
| [3차] | R04~R06 · R08 · R11 · R12 · R16~R18 | 받은 14 §1에 새 계약 이름이 없다. R05 중요도 값의 칸 이름은 R05에서 정해 덧붙인다(제안) |
| [3차] | R02·그 밖 | A2A 등 새 계약은 그 작업에서 새로 정해 여기에 더한다. 실험 X는 계약을 바꾸지 않는다(설정·어댑터 하나만) |

## 11. 변경 절차

`AGENTS.md` 7절 · 받은 04 §0 · 받은 02 §6 · 받은 14 §0 · D-018.

| 종류 | 해당하는 것 | 절차 |
| --- | --- | --- |
| 덧붙이기(MINOR) | 선택 필드 · 새 도구 · 새 API 경로 · 새 테이블 행·컬럼 · 새 스키마 파일 | 그 작업(P·Q·R) PR 하나에서 함께: 스키마(`schema_version` `1.x`) · `contracts/examples/` 예 · `rqa_common.schemas`·`enums` · 테스트(`make contracts`) · 도구면 `tools/gateway_tools.json` · 이 문서 10.2절 한 줄 |
| 바꾸기(MAJOR) | 이름·타입·뜻 변경 · 필수 추가 · enum 값 삭제 · CSV 칸 순서·이름 · 경로·ID 꼴 | 코드를 쓰지 않고 멈춘다 → 사람에게 묻는다(`/aidlc` 안이면 그 질문으로) → `DECISIONS-NEEDED.md`에 선택지·추천·이유 → 정해지면 `agent-docs/DECISIONS.md`에 D-번호 → 그 뒤 한 PR로 스키마(`2.0`)·예·모델·읽는 쪽·이 문서 |
| 문서와 코드가 다름 | 기준선·받은 문서와 코드가 어긋남 | 코드를 맞추지 말고 먼저 묻는다 |
| (확인 필요) 속성 | AWS 속성 이름처럼 확인하지 않은 값 | 추측하지 않는다. `TODO(확인 필요)` 주석 + 설정값으로 뺀다 |
| 동시 수정 | `contracts/` | 두 작업이 같은 스키마 파일을 동시에 고치지 않는다(받은 prompts/README §1, 추정) |
| 보고 | 모든 계약 변경 | PR 본문 "설계와 다르게 한 곳"에 적는다 |

## 12. 열린 질문

받은 문서끼리 어긋나거나 답이 없어 사람이 정해야 한다. 이 문서는 어느 쪽도 고르지 않았다. 정해지면 `DECISIONS-NEEDED.md`를 거쳐 D-번호로 남긴다.

| ID | 무엇 | 어긋나는 곳 | 걸리는 작업 |
| --- | --- | --- | --- |
| OQ-1 | 결과 CSV `check_needed`에 코드가 여러 개일 때의 표현 | 받은 04 §5 스키마는 enum 한 값 · 받은 06 §10-1은 `;`로 잇기(제안) · 받은 06 §9-1의 `DateResult.check_needed`는 목록 | P03 |
| OQ-2 | SSE `error.code`의 값 범위 | 받은 04 §6·§10과 02 §4.3은 오류 코드 8종 · 받은 10 §3-3은 웹 계층 코드 6종을 더 씀(제안). 스키마 타입은 string이라 둘 다 통과한다 | P07 |
| OQ-3 | 현행 판의 `valid_to` 표시값 | 받은 04 §6·§9.1은 `valid_to`가 string(도구 출력에서는 필수) · 받은 09 §4는 citations에서 `99991231` → null + "현행" | P06 |
| OQ-4 | [2차]에 `kb = compare` 요청을 받았을 때의 동작 | 받은 09 §11·§12와 10 §9는 2차에 권한 있는 호출을 허용 · 받은 04 §6과 14 §1 R07은 비교 KB 자체가 3차 | Q13 · Q15 |
| OQ-5 | enum 값 추가의 버전 등급, 그리고 enum에 없는 값 | 받은 04 §0은 enum 값 삭제만 MAJOR로 적음(추가는 답 없음) · 받은 07 §3·§14의 `outline` · `parts_only`가 `clauses.method`에 없음 · 받은 09 §9의 노드 `retrieve_more` · `review`가 `stage.node`에 없음 | Q06 · Q07 · Q12 |
| OQ-6 | `PUT /api/admin/models/{node}`의 순서 | 정함: 2차는 보기만, 바꾸기는 [3차] R14. 근거 판단 목록 B18 · 받은 14 §1 R14(받은 10 §8·§9와 2차 수용 기준의 "바꾸기"보다 우선). 사람 결정 아님 | Q15 · R14 |
| OQ-7 | 매니페스트 `action: invalidate` · `trigger: reprocess`를 쓰기 시작하는 순서 | 받은 01 F4-06 · 03 §2.3 · 04 §1은 1차 · 받은 07 §18 · 06 §3-1 · P05 · P10 Q09는 2차. 스키마는 어느 쪽이든 같다 | P05 · Q09 |
| OQ-8 | 받은 04 목록 밖 스키마의 지위 | `sources.schema.json`(받은 06 §1 제안) · `query_plan.schema.json`(받은 09 §3-1 제안) · `.meta.json` 스키마(받은 P02 수용 기준이 스키마 통과를 요구하나 파일 이름이 없음). `contracts/`에 두고 같은 버전 규칙을 적용할지 | P00 · P02 · P06 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| CSV 17·18칸 값 | 04 §5 · 06 §10-1: 평가 스크립트가 참조 목록으로 로컬에서 채움 | 항상 빈 값 | 받은 13 §1 · D-016 |
| `site_code` 꼴 | 12 #4: 옛 코드 꼴 | `PUB-{출처}-{nnn}` | 받은 13 §3 · D-016 |
| `blocks.src.adapter` | 04 §2 enum 4값 | `html`을 더한 5값을 `1.0`에 둔다 | 받은 12 #20 · 판단 목록 0절 B11. 코드가 생기기 전이라 처음부터 넣는다 |
| Pydantic 모델 위치 | P00 본문: `rqa_common.models` | `rqa_common.schemas` | 받은 12 #9 |
| 매니페스트 작성자 | 03 §1: 수집 SF | 수집 finalize Lambda | 받은 12 #8 |
| `trigger = upload` 순서 | 04 §1: 2차에 실사용 | [3차] R13 | 받은 14 §1(업로드는 3차)이 04보다 우선 |
| 계약 변경 절차 | prompts/README §6: 사람이 `04_contracts.md`를 먼저 고친 뒤 이어 감 | 받은 문서는 고치지 않는다. `DECISIONS-NEEDED.md` → D-번호 → `contracts/`와 이 문서 | D-016 · `AGENTS.md` 7절 |
| 범위·순서 표기 | 02 §6 초안: "지금 범위는 1차", 날짜가 붙은 확인 | 1차 + 2차 전부(만드는 순서), 확인은 해당 작업 단계에서 | 받은 13 §1·§4 |
| 폴더·검사 | P00: `aidlc-docs/` 폴더, PR 검사 워크플로 새로 만듦, 브랜치 `p00-kickoff` | `aidlc/` · CI `policy`·`pr-rules`가 이미 있고 P00은 lint·test·contracts 잡만 더함 · 브랜치 `feat/p00-kickoff` | `docs/inputs/README.md` 2절 · D-017 |
| 2차 모델 바꾸기 | 10 §9: 2차 `GET·PUT /api/admin/models` | 2차는 GET만, PUT은 [3차] R14 | 판단 목록 B18 · 받은 14 §1 R14가 10보다 우선 |
| 하위 호환 자동 검사 | `make contracts`는 스키마·예·모델 일치만 본다 | 보강 제안(결정 필요): 이전 버전 예가 새 스키마를 통과하는지, 필수·enum 값이 지워졌는지를 `make contracts`에서 같이 본다 | MAJOR 변경을 PR에서 기계로 잡는다. 계약은 바꾸지 않는다 |
| 도구 입력 스키마 검사 | 출력만 `contracts/tool_outputs/`에 있다 | 보강 제안(결정 필요): `tools/gateway_tools.json`의 입력 스키마도 `make contracts`로 검사하고, 1차 프로세스 안 도구와 2차 Gateway가 같은 정의를 읽는지 테스트한다 | 도구 이름·인자 고정(10.1절 8행)을 기계로 지킨다 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| `schema_version` 필수 범위: 받은 04 §10 문장은 "모든 스키마 필수", 스키마 본문은 manifest · blocks · clauses · report만 필수 | P00 | 본문(필수 목록)대로 옮기고 차이를 PR 보고에 적는다. 바꾸려면 11절 |
| JSON Schema draft 2020-12 · `additionalProperties: true` 기본(제안) | P00 | `jsonschema` 검사기 설정과 함께 정한다 |
| `get_clause`의 `NOT_FOUND` 오류와 `found = false`의 경계(ID가 없음 = 오류, 그날 판이 없음 = `found = false`로 읽었다) | P06 | 단위 테스트 두 경우로 고정한다 |
| `abort.reason`의 `token_budget` · `llm_calls`가 나오는 조건(받은 09 §1-1은 1차에 `time_limit`만 적음) | P06 · Q12 | `09-retrieval-agent.md` 규칙대로 테스트한다 |
| `rerank_fallback`을 도구 출력의 어느 칸에 둘지(받은 04 §9.1은 `score_source` 설명에만 적음) | Q11 | 선택 필드 추가(MINOR)로 정하고 장부에 적는다 |
| 2차 도구 7종의 출력 스키마 전문(받은 04 §9.2는 칸 목록) | Q13 | 받은 09 §11과 04 §9.2로 완성한다. 공통 3칸 포함 |
| Gateway 도구 이름 구분자 `___` · Cedar action 꼴 · `rqa_role` claim | Q13 | 정책 엔진으로 문법을 검증한다. 허용·거부 시험은 사람이 배포한 뒤 |
| OAC 뒤 POST의 `X-Auth-Token` · `x-amz-content-sha256` 동작, Runtime 호출 URL·헤더 이름, JWT 인바운드 | P07 배포 뒤(사람) | CloudFront 경유 POST·SSE 왕복 1회. 에이전트는 AWS를 호출하지 않는다 |
| MCP 서버 클래스(`FastMCP` 또는 SDK 2.x의 `MCPServer`) | Q13 | `mcp` 버전을 고정한 뒤 import 경로를 확인한다(받은 12 #16, 받은 문서 기준) |
| `manifest.trigger = email`을 쓰는 곳(받은 문서에 설명이 없다) | 쓰는 작업이 생길 때 | 값만 유지하고, 쓰게 되면 10.2절에 적는다 |
| Guardrails G3(적재 쪽)을 넣는 작업 번호(받은 P10이 밝히지 않음) | Q09 또는 Q14 | `14-delivery-plan.md`에서 정한다 |

- 이 세션에서 확인한 것: `config/targets_public.csv` 247행의 `site_code`가 모두 다르다(결과 행 키 `RES#{run_id}#{site_code}`의 전제).

## 수용 기준

- [ ] [1차] P00: `contracts/`에 9종 스키마(`tool_outputs/` 3개 포함)와 예 JSON이 있고 `make contracts`가 통과한다(스키마 자체 검사 · 예 검사 · `rqa_common.schemas`와 일치).
- [ ] [1차] P00: 스키마의 이름·필수 필드·enum 값이 3~8절과 글자까지 같다(PR 리뷰).
- [ ] [1차] P02: 매니페스트가 `manifest.schema.json`을 통과하고 `NEW` · `CHANGED` + `kind = regulation`만 담는다.
- [ ] [1차] P03·P07: 결과 CSV 머리 행이 4절 18칸의 순서·이름과 같고 UTF-8 BOM이 있으며 13·14·17·18칸이 빈 값이다.
- [ ] [1차] P04: `blocks.json` · `clauses.json` · `report.json`이 스키마를 통과한다.
- [ ] [1차] P06: 도구 3개가 봉투 형식으로 정상 1회·0건 1회(`not_confirmed = true`) 응답한다.
- [ ] [1차] P06: SSE 순서가 `stage`(`query`, `start`) → `meta` → `stage`… → `final`이고 `meta` · `final`은 각각 1번뿐이다.
- [ ] [1차] P07: API 6개가 9.1절 경로와 같고 `/api/docs`가 뜬다. `kb = compare`는 `400 INVALID`다.
- [ ] [2차] Q 작업마다: 스키마 변경이 선택 필드 추가뿐이고 `schema_version`이 `1.x`이며, `1.0` 예가 새 스키마를 통과한다.
- [ ] [2차] Q01: 13·14칸이 채워져도 18칸의 순서·이름이 그대로다.
- [ ] [2차] Q13: 도구 10종의 이름이 8절과 같고 Gateway 도구 이름이 `rqa-tools-search___search_clauses` 꼴이며, 1차 3종의 인자·필수 칸이 그대로다.
- [ ] [2차] Q15: 2차 API가 9.2절 경로와 같고 1차 6개가 그대로다.
- [ ] [3차] R 작업마다: 10.1절 15행이 그대로이고 더한 것이 10.2절에 한 줄씩 있다.
- [ ] 항상: 계약을 바꾼(MAJOR) PR에는 D-번호가 있고, 열린 질문을 정한 결과가 이 문서에 반영돼 있다.
