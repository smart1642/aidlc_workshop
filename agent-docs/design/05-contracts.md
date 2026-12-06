# 05 계약

> 요소 사이에 오가는 파일·이벤트·도구 반환·API의 모양과 버전 규칙을 한 곳에 모은다. 1차 → 2차 → 3차는 여기에 덧붙이기만 한다.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| JSON 계약 9종과 덧붙인 스키마 5종의 이름·핵심 필드·값 규칙 · 결과 CSV 18칸 · SSE 이벤트 · 응답 봉투와 오류 코드 8종 · 웹 계층 오류를 8종으로 옮기는 표 · 도구 10종의 이름·인자·출력 칸 · 웹 API 경로·헤더 · 버전 규칙과 하위 호환 검사 · 덧붙이기 장부 · 변경 절차 | ID 문법·S3 경로·레지스트리 키·테이블과 컬럼·KB 메타데이터·값 목록(→ `04-data-model.md`) · 값을 만드는 로직(→ `06-collect-dates.md` · `07-parse-ingest-kb.md` · `08-graph.md` · `09-retrieval-agent.md`) · 화면(→ `11-web.md`) · 리소스·IAM·Cedar 본문(→ `13-infra-security-ops.md`) · 판정 전체(→ `02-resolutions.md`) · JSON Schema 전문과 예(→ 받은 04) |

근거: 받은 04 §0~§10 · 받은 01 §0·§3 · 받은 02 §3·§4.1~§4.3·§4.8·§6 · 받은 03 §2.2·§3.6·§5·§7 · 받은 06 §1·§3-1·§4-4·§5-2·§10 · 받은 07 §1-1·§3·§5·§14~§18 · 받은 09 §1-1·§2~§6·§9·§11~§13·§15 · 받은 10 §2~§4·§8·§9 · 받은 12 #1·#8~#11·#16·#20 · 받은 13 §1·§3·§4 · 받은 14 §0·§1 · 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`) 0절 · 받은 P00·P02·P05·P10 · D-016·D-017·D-018·D-019·D-020·D-022·D-027·D-095

표기: `(확인 필요)`·`(추정)`·시작값은 `00-conventions.md` 8절. 받은 04가 제안으로 표시한 필드·값(선택 필드, `html` 어댑터, `report` 스키마, 도구 출력의 표시 칸 등)은 이 문서의 값으로 확정했다(D-095). 계약 본문의 이름·타입·순서는 받은 03·04 그대로이고, 이 문서가 더한 것은 전부 10.2절 장부에 있다.

## 0. 한눈에

```text
[수집] rqa-collect-finalize ──manifest──▶ rqa-manifest-lambda ─▶ 적재 SF rqa-ingest
[파싱] 어댑터 ──blocks──▶ 분할 ──clauses · report──▶ Glue rqa-load
[결과] 수집 결과 행(RES#…) ──collect_result(CSV 18칸)──▶ rqa-web-api ─▶ 브라우저
[질의] SPA ──POST /api/chat──▶ FastAPI ──Bearer──▶ Runtime
       도구 ──envelope{result = tool_outputs}──▶ 라우터 ─▶ 조합 ──compose_output──▶ 인용 검증 ──sse_events──▶ SPA
```

- 계약 = `contracts/*.schema.json`(원천) + 같은 이름의 Pydantic 모델(`rqa_common.schemas`). 생성기는 두지 않고 대조 테스트로 맞춘다(D-026).
- `schema_version`은 `"1.0"`에서 시작하고 스키마 정의는 패턴 `^1\.[0-9]+$`다. 읽는 쪽은 `1.x`를 전부 받는다(D-027).
- 버전 규칙: 선택 필드 추가·enum 값 추가·새 스키마 파일 = MINOR(`1.x`) · 이름·타입·뜻 변경, 필수 추가, enum 값 삭제 = MAJOR(`2.0`) → 코드를 쓰지 않고 멈춰 묻는다(11절).
- 읽는 쪽은 모르는 필드와 모르는 enum 값에서 실패하지 않는다(D-074).
- 고정 숫자: JSON 계약 9종(+ 덧붙인 스키마 5종, D-022) · 결과 CSV 18칸 · SSE 이벤트 5종 + ping · `cannot_answer_reason` 5종 · 오류 코드 8종 · 도구 [1차] 3종 → [2차] 10종 · 웹 API [1차] 6개.
- [1차]·[2차]는 만드는 순서다. 2차에 쓰는 enum 값(`evaluate` · `guardrail` · `textract` · `rerank` · `compare` 등)은 `1.0`에 이미 들어 있고, 2차는 그 값을 쓰기 시작한다.
- 정본: `contracts/`가 생기기 전(P00 전)에는 받은 04, 생긴 뒤에는 `contracts/`(1.2절).
- 날짜 센티널은 셋이다: 현행 끝 `99991231` = `"9999-12-31"` · 시작일 모름 `10000101` = `"1000-01-01"`(D-043 · D-055) · 시점 없는 노드 `VALID_FROM_TIMELESS = 0`(`kg.node`만, D-080 · D-102).
- 결과 CSV 17·18칸 `ref_enfc` · `diff_vs_ref`는 항상 빈 값이다(받은 13 §1, D-016).
- 이 문서에 반영된 결정은 13절. 남은 사람 결정은 없다. 받은 계약의 뜻을 바꾼 곳은 사람이 승인한 D-099(폐지 판의 `doc_status`) 하나이고 장부(10.2절)에 있다.

## 1. 공통 규칙

### 1.1 위치·버전·검사

받은 04 §0 · 받은 02 §3·§4.8 · 받은 10 §6 · 받은 12 #9 · 받은 P00.

| 규칙 | 내용 |
| --- | --- |
| 위치 | `contracts/{이름}.schema.json` · 도구는 `contracts/tool_outputs/{도구}.schema.json` · 예는 `contracts/examples/{이름}.json`(스키마마다 1개 이상) · ID 기준 벡터 `contracts/examples/ids.json` · SSE 시퀀스 `contracts/examples/sse/` · 옛 버전 사본 `contracts/examples/history/`(1.3절) |
| 스키마 방언 | JSON Schema draft 2020-12 |
| 원천 | 스키마 파일이 원천이다. 모델과는 대조 테스트 4개로 맞춘다(D-026): 예가 스키마를 통과 · 예가 모델로 파싱됨 · `model_dump` 결과가 스키마를 통과 · `properties`·`required`·enum 목록이 같음 |
| 버전 필드 | 파일·메시지의 `schema_version: "MAJOR.MINOR"`, 시작값 `"1.0"`. 스키마 정의는 `{"type": "string", "pattern": "^1\\.[0-9]+$"}`(D-027) |
| 파일별 버전 | 버전은 스키마 파일마다 따로 올린다. 그 파일의 현재 버전은 스키마 최상위 `x-schema-version`에 적고 모델 상수와 대조한다. `x-schema-version`은 처음으로 MINOR를 올리는 작업 PR에서 넣는다(그 전에는 모두 `1.0`, D-103) |
| 필수 범위 | `schema_version`이 필수인 것은 manifest · blocks · clauses · report 4종이다(받은 04 스키마 본문). 나머지는 선택 |
| MINOR | 선택 필드 추가 · enum 값 추가(D-074) · 새 스키마 파일 → 그 파일의 `1.x`. 장부(10.2절)에 한 줄 |
| MAJOR | 이름·타입·뜻 변경, 필수 추가, enum 값 삭제 → `2.0`. 코드를 쓰지 않고 멈춘다(11절) |
| 읽는 쪽 | `1.x`를 전부 받는다. 모르는 필드는 무시한다(모델 `extra="ignore"`, 스키마는 `additionalProperties`를 막지 않는다). 모르는 enum 값에서 실패하지 않는다: 읽기 검사는 enum 칸을 문자열로만 보고, 모르는 값의 항목은 건너뛰거나 값 그대로 보여 준다(D-074) |
| 쓰는 쪽 | 그 스키마의 현재 버전을 쓰고, 스키마(enum 목록 포함)로 검사한 뒤 쓴다 |
| 날짜 | 표시용 `YYYY-MM-DD` 문자열 · 시점 필터용 정수 `YYYYMMDD`(KB·DB) · 시각 ISO 8601 UTC. 구간은 반열림 `valid_from ≤ as_of < valid_to` |
| 센티널 | 현행 끝 `VALID_TO_OPEN`: 정수 `99991231` = 문자열 `"9999-12-31"`(D-055) · 시작일 모름 `VALID_FROM_UNKNOWN`: 정수 `10000101` = 문자열 `"1000-01-01"`(D-043) · 시점 없는 노드 `VALID_FROM_TIMELESS`: 정수 `0`(`kg.node`의 `Agency`·`Topic`·`ExternalRef`만, D-080 · D-102). 도구 출력·`final.citations`·API는 문자열, DB·KB 메타데이터는 정수다. null로 바꾸지 않는다 |
| 빈 값 | 문자열 `""` = "원문이 비움"(받은 결정 검색-R7) · `null` = 아직 모름 또는 해당 없음 |
| enum 정본 | `rqa_common.enums`(str Enum). 스키마의 enum 목록과 대조 테스트로 맞춘다. `rqa_common.codes`는 조항번호·코드 추출 정규식 모듈이다(enum 아님) |
| ID | 만들기·분해·검증은 `rqa_common.ids` 한 모듈에만 둔다(D-095). 문법과 정규식은 `04-data-model.md` 7절 |
| 모델 | `rqa_common.schemas`에 계약마다 Pydantic 모델 1개: `Manifest` · `BlocksFile` · `ClausesFile` · `Report` · `CollectResultRow` · `SseMeta` · `SseStage` · `SseFinal` · `SseAbort` · `SseError` · `ComposeOutput` · `Envelope` · `SearchClausesResult` · `GetClauseResult` · `RevisionChainResult` + 덧붙임(D-022) `SourcesFile` · `RawMeta` · `ClauseRulesFile` · `KbMetadata` · `QueryPlan`. `rqa_common.models`는 SSM 모델 설정 전용(받은 12 #9) |
| 검사 명령 | `make contracts` = 스키마 자체 검사(`jsonschema`) + `contracts/examples/*.json` 검사 + 모델 대조 4개 + 하위 호환(1.3절, 첫 MINOR 올림 PR부터 — D-103) + 도구 입력 스키마(P06부터) |
| 검사 시점 | manifest: 수집 finalize가 쓰기 전 + 적재 SF 첫 단계 · blocks: 어댑터 직후 · clauses: 분할 직후 · report: 파싱 끝 · collect_result: CSV 생성 때 · sse_events·compose_output: FastAPI·Runtime 전송 전 · tool_outputs: 핸들러 반환 전(단위 테스트) · sources·clause_rules: 로더 시작 때 + PR CI · raw_meta·kb_metadata: 쓰기 전 |
| 프런트 타입 | `contracts/*.schema.json` → `json-schema-to-typescript` → `web/spa/src/types/`(P07) |

### 1.2 정본 관계

| 시점·대상 | 계약 본문의 정본 | 이 문서의 몫 |
| --- | --- | --- |
| `contracts/`가 생기기 전(P00 전) | 받은 04(스키마 전문·예). 받은 12·13의 판정과 이 문서의 결정(13절)이 그 위에 온다 | 요약·포인터 + 결정 반영. 받은 04와 다른 곳은 "받은 설계와 다른 곳" 표에 있는 것뿐이다 |
| P00 뒤 | 코드의 `contracts/*.schema.json`과 `rqa_common.schemas` · `enums` | 장부(10절)와 변경 절차(11절). 스키마와 어긋나면 같은 PR에서 이 문서를 고친다(D-018) |
| 도구 | 설명문·입력 스키마 = `tools/gateway_tools.json` · 출력 = `contracts/tool_outputs/*.schema.json`(받은 09 §2) | 이름·인자·출력 칸 목록(8절) |
| 웹 API | FastAPI 라우터(`web/api/rqa_web/routers/`)와 `/api/openapi.json` | 경로·헤더 목록(9절) |

- 받은 문서는 넣은 뒤로 고치지 않는다(D-016). 계약을 바꿔야 하면 받은 04를 고치는 것이 아니라 11절 절차를 밟는다.
- 기준선(이 문서 포함)이 유일한 정본이다(D-105). 다르게 정해지면 새 D-번호와 함께 같은 PR에서 이 문서를 고친다(D-018).

### 1.3 하위 호환 검사와 공용 예

`make contracts`가 PR마다 돈다(D-027). 계약은 바꾸지 않고 MAJOR 변경을 기계로 잡는다. P00은 스키마 자체 검사·예 검사·모델 대조 4개만 만든다. 아래의 옛 예 통과·필수·이름·enum·버전 검사, 검사기 자체 테스트, `x-schema-version`, `contracts/examples/history/`는 처음으로 MINOR를 올리는 작업 PR이 만든다(D-103). 도구 입력 검사는 P06, 모르는 값 읽기·가짜 어댑터 검사는 P00부터다.

| 검사 | 방법 | 실패 조건 |
| --- | --- | --- |
| 옛 예 통과 | MINOR를 올리는 PR이 직전 버전의 예와 스키마를 `contracts/examples/history/{이름}@{버전}.json` · `{이름}@{버전}.schema.json`으로 복사한다(넣은 뒤 고치지 않는다). 검사는 history의 모든 예를 현재 스키마에 통과시킨다 | 예 하나라도 통과하지 못함 |
| 필수·이름·enum | history의 스키마와 현재 스키마를 견준다 | `required`가 달라짐 · `properties` 이름이 빠짐 · 타입이 바뀜 · enum 값이 빠짐 |
| 버전 | `schema_version` 패턴이 `^1\.[0-9]+$`이고 `x-schema-version`이 history의 가장 큰 버전 이상 | 어긋남 |
| 도구 입력 | `tools/gateway_tools.json`의 도구별 입력 스키마가 유효하고 도구 이름·인자 이름이 8절과 같다. 1차 프로세스 안 도구(`agent/tools_local.py`)와 2차 핸들러가 이 파일 하나를 읽는지 테스트한다(파일이 생기는 P06부터) | 이름·인자가 어긋남 |
| 모르는 값 읽기 | 스키마마다 모르는 필드 1개와 모르는 enum 값 1개를 넣은 예가 읽기에서 통과한다(D-074) | 예외 |
| 가짜 어댑터 | 포트마다 계약 테스트 묶음 하나를 가짜와 진짜 어댑터에 같이 돌린다(→ `15-test-strategy.md`) | 묶음 실패 |
| 검사기 자체 | 일부러 어긴 스키마 픽스처(필수 추가 · enum 값 삭제)에서 검사가 실패하는지 테스트한다 | 통과해 버림 |

공용 예 파일:

| 파일 | 내용 | 만드는 작업 · 쓰는 곳 |
| --- | --- | --- |
| `contracts/examples/ids.json` | ID 종류(`source` · `doc_id` · `site_code` · `version_id` · `file_sha` · `text_sha` · `run_id` · `parser_version` · `clause_key` · `clause_ver_id`)마다 `valid[]` · `invalid[]`, 그리고 `roundtrip[]`(부품 → 완성 ID). 값은 전부 가짜 | P00 · `rqa_common.ids` 왕복 테스트, 다른 작업의 ID 테스트(D-095) |
| `contracts/examples/sse/{ok,out_of_scope,no_evidence,abort,error}.txt` | SSE 프레임 원문 다섯 경우(순서는 `09-retrieval-agent.md` 6절) | P06 테스트가 만들고 검사 · P07 가짜 Runtime과 SPA 파서 테스트가 재생 |

## 2. 계약 목록

스키마 파일은 모두 `contracts/` 아래다. "JSON 계약 9종"은 위 9행이다(받은 01 §3).

| 이름 | 스키마 파일 | 만드는 쪽 → 읽는 쪽 | 순서(스키마 · 쓰기 · 읽기) | 받은 절 |
| --- | --- | --- | --- | --- |
| manifest | `manifest.schema.json` | `rqa-collect-finalize`(+ `manual_put.py --emit-manifest`, [2차] Q09 사람이 만든 재처리·무효화 JSON) → `rqa-manifest-lambda` · 적재 SF `rqa-ingest` | [1차] P00 · P02 · P05 | 04 §1 · 06 §4-4 · 12 #8 |
| blocks | `blocks.schema.json` | 파싱 Lambda 어댑터 → 분할 | [1차] P00 · P04 · P04 | 04 §2 · 07 §1-1 |
| clauses | `clauses.schema.json` | 파싱 Lambda 분할 → Glue `rqa-load`, [2차] Map B | [1차] P00 · P04 · P05 | 04 §3 · 07 §5-1 |
| report | `report.schema.json` | 파싱 Lambda → Glue · 사람 · 평가 | [1차] P00 · P04 · P05 | 04 §4 · 07 §5-2 |
| collect_result | `collect_result.schema.json` | 수집 Lambda(결과 행) → `rqa_common.collect_result` → `rqa-web-api` · 평가 스크립트 | [1차] P00 · P03 · P07·P08 | 04 §5 · 06 §10 |
| sse_events | `sse_events.schema.json` | Runtime(+ FastAPI의 ping·중계 오류) → SPA | [1차] P00 · P06 · P07 | 04 §6 · 09 §6 · 10 §3 |
| compose_output | `compose_output.schema.json` | 조합 노드(LLM) → 인용 검증(코드) | [1차] P00 · P06 · P06 | 04 §7 · 09 §3-3 |
| envelope | `envelope.schema.json` | 도구(1차 프로세스 안 함수, 2차 Lambda·FastMCP) · Glue 내부 함수 → 라우터 에이전트 | [1차] P00 · P06 · P06 | 04 §8 · 02 §4.1~§4.3 |
| tool_outputs | `tool_outputs/{search_clauses,get_clause,revision_chain}.schema.json` + [2차] 7종 | 도구 `impl.py` → 라우터 에이전트 | [1차] 3종 P00 · P06 / [2차] 7종 Q13 | 04 §9 · 09 §2·§11 |
| sources | `sources.schema.json` | 사람·Claude가 쓰는 `config/sources.yaml` → `rqa-collect-targets` · PR CI | [1차] P02 | 06 §1 |
| raw_meta | `raw_meta.schema.json` | 수집 Lambda(`.meta.json` 사이드카) → 파싱 Lambda(웹은 S3를 읽지 않는다, D-102) | [1차] P02 | 06 §7 |
| clause_rules | `clause_rules.schema.json` | 사람·Claude가 쓰는 `config/clause_rules.yaml` → 파싱 Lambda 로더 · PR CI | [1차] P04 | 07 §4 |
| kb_metadata | `kb_metadata.schema.json` | Glue `rqa-load`(`.txt.metadata.json` 사이드카) → KB 데이터 소스 | [1차] P05 | 03 §5 |
| query_plan | `query_plan.schema.json` | 질의 처리 노드(LLM) → 라우터 · 코드 | [1차] P06 | 09 §3-1 |

- 표의 끝 5행은 받은 04 목록 밖 스키마다. MINOR 덧붙임으로 `contracts/`에 두고 같은 버전 규칙을 적용한다(D-022). 칸 정의는 각각 `06-collect-dates.md` · `04-data-model.md` 2절 · `07-parse-ingest-kb.md` · `04-data-model.md` 6절 · `09-retrieval-agent.md` 4절이 정본이다.
- `kb_metadata`는 Bedrock KB가 정한 꼴(`{"metadataAttributes": {…}}`)이라 파일 안에 `schema_version` 칸을 두지 않는다. 버전은 스키마 파일의 `x-schema-version`만 본다.
- `contracts/`에 스키마 파일이 없는 JSON: `staging/` 요약 파일(`results.json` · `summary.json`, → `07-parse-ingest-kb.md`) · `kg/presence.json`(`schema_version`은 문자열 `"1.0"`(D-027), 스키마 파일 `kg/schema/presence.schema.json`으로 검사, → `08-graph.md`). 골든셋 스키마는 `tests/golden/schema/`에 둔다(D-022, → `12-eval.md`).

## 3. 파일 계약 4종

### 3.1 manifest

받은 04 §1 · 받은 06 §3-1·§4-4 · 받은 12 #8. 수집 → 적재.

| 항목 | 내용 |
| --- | --- |
| 위치 | `s3://rqa-data-{account}/manifests/{run_id}.json`. SF에는 경로만 넘긴다(입력 256KB 한도) |
| 쓰는 쪽 | 수집 finalize Lambda가 스키마 검사 후 쓴다(받은 12 #8 — 받은 03 §1의 "수집 SF"는 이 판정으로 대체) |
| 최상위 필수 | `schema_version` · `run_id` · `trigger` · `items` |
| 최상위 선택 | `target_account`(받은 결정 적재-R19: 적재 SF가 `sts:GetCallerIdentity`와 비교. 원문 예에 없어 선택 필드) · `created_at` |
| `run_id` | 계약 패턴 `^[a-z]+-\d{4}-\d{2}-\d{2}(-\d+)?$`. 만드는 쪽 규칙(접두 · KST 날짜 · `-2`부터)은 `04-data-model.md` 7.5절 |
| `trigger` | `schedule` · `manual` · `backfill` · `reprocess` · `upload` · `email` |
| `items[]` 필수 | `source` · `doc_id` · `action` · `s3_key` · `file_sha` |
| `items[]` 선택 | `url` · `meta_key` · `mime` · `content_hash` · `prev_content_hash` · `change_type` · `version_id_provisional` · `version_basis_provisional` · `doc_status` · `needs_ocr` · `ai_assisted` · `force_reprocess` · `version_id`(`invalidate` 대상 판) · `reason` · `kind` · `trust` · `status`(수집 판정 값 사본, 적재는 읽기만) + 덧붙임 `title` · `doc_type` · `lang` · `issuer`(문서 행이 없는 임시 문서 행도 적재가 문서 정보를 쓰게, `06-collect-dates.md` 6.4절, D-102) |
| enum | `action`: `ingest` · `invalidate` / `change_type`: `NEW` · `CHANGED` · `UNCHANGED`(`force_reprocess`일 때만) / `version_basis_provisional`: `effective` · `issue` · `label` · `collection` · null / `doc_status`: `draft` · `final` · `superseded` · `withdrawn` · `invalid` / `kind`: `regulation` · `list_page` · `not_a_regulation` · `version_of` / `trust`: `api_official` · `web_official` · `untrusted` |
| 담는 범위 | `change_type`이 `NEW` 또는 `CHANGED`이고 `kind = regulation`인 판 항목만(받은 06 §4-4). `version_of` 행은 부모 `doc_id`의 `regulation` 항목으로, 문서 행이 없는 임시 문서 행도 들어간다. 적재도 이것만 싣는다. 수집 실행의 `result_code = COLLECT_FAILED`면 적재를 시작하지 않는다(`ShouldIngest`, D-102) |
| 순서 | [1차] `trigger`는 `manual` · `backfill`, `action`은 `ingest`만, `needs_ocr`는 표시만 → [2차] `schedule`(Q04) · `needs_ocr` 사용(Q06) · `action: invalidate` · `trigger: reprocess` · `force_reprocess` · `trust` 읽기(적재 `Guardrails G3`)는 Q09(D-042) → [3차] `upload`(R13). `email`은 값만 두고 쓰지 않는다. 필드 목록은 처음부터 같다 |
| 1차에 `invalidate`가 오면 | `rqa-manifest-lambda`가 오류 `invalidate_not_supported`를 내고 적재 SF는 `LOAD_FAILED`로 끝난다(D-042) |
| `force_reprocess` | [2차] Q09. "있으면 건너뜀"만 무시하고 불변 `parsed/`는 다시 쓰지 않는다(D-049) |

### 3.2 blocks · clauses · report

받은 04 §2~§4 · 받은 07 §1-1·§5 · 받은 12 #1·#20. 위치는 모두 `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/` 아래 `blocks.json` · `clauses.json` · `report.json`(불변).

| 계약 | 항목 | 내용 |
| --- | --- | --- |
| blocks | 파일 모양 | 객체 + `blocks` 배열 |
| blocks | 파일 필수 | `schema_version` · `doc_id` · `file_sha` · `parser_version` · `blocks` (선택 `source`) |
| blocks | 블록 필수 | `block_id`(패턴 `^b\d{4,}$`) · `type` · `text` |
| blocks | 블록 선택 | `level` · `number_label` · `page` · `table`(병합 셀을 살린 HTML) · `src{adapter, ref}` · `ocr_conf`([2차] Q06) |
| blocks | `type` | `heading` · `paragraph` · `list_item` · `table` · `caption` · `header_footer` |
| blocks | `src.adapter` | `api_xml` · `kordoc` · `pdfplumber` · `textract` · `html` 5값(`html`은 받은 12 #20 · 받은 판단 B11로 `1.0`부터 둔다). `textract`는 [2차] Q06 |
| clauses | 파일 필수 | `schema_version` · `doc_id` · `version_id`(패턴 `^\d{4}-\d{2}-\d{2}(\.r\d+)?$`) · `file_sha` · `parser_version` · `clauses` (선택 `source` · `method`) |
| clauses | `method` | `numbered` · `law_kr` · `law_cfr` · `webpage` · `table_rows` · `whole` · `baseline`(받은 결정 적재-R18). [1차]에 쓰는 값은 `law_kr` · `numbered` · `whole`. `law_cfr`는 enum 값과 합성 픽스처만 두고, eCFR 어댑터는 입력에 21 CFR 본문 행이 생길 때 만든다(D-103). [2차] Q06이 `outline` · `parts_only` 두 값을 덧붙인다(MINOR, D-074) |
| clauses | 조항 필수 | `clause_key` · `clause_ver_id` · `source` · `doc_id` · `version_id` · `version_basis` · `section_path` · `text` · `text_sha`(패턴 `^sha256:[0-9a-f]{64}$`) · `file_sha` · `parser_version` |
| clauses | 조항 선택 | `published_at` · `effective_at` · `effective_override` · `number` · `tables[]`(표 HTML) · `lang`(`ko` · `en`) · `page` · `is_deleted`("삭제" 조문, 키 유지·KB 제외) · `rules_reviewed`(받은 결정 적재-R18, [2차] Q07) |
| clauses | 값 규칙 | `version_basis`: `effective` · `issue` · `label` · `collection` · `text`는 표를 뺀 본문 + 자리표 `[표 n]` · 조항 제목은 `section_path` 마지막 마디 · `clause_key`의 조항 경로는 원문 표기 꼴(받은 12 #1, 문법은 `04-data-model.md` 7.2절) |
| 공통 | `parser_version` | 문법 `parse-{semver}` + `+{부품}-{버전}` 0개 이상 + `+rules-{h8}`. 1차는 받은 03 꼴 `parse-0.4.0+kordoc-4.25.0+rules-1a2b3c4d`. 읽는 쪽은 문자열을 분해하지 않는다(D-039, 전문은 `04-data-model.md` 7.4절) |
| report | 필수 | `schema_version` · `doc_id` · `version_id` · `parser_version` · `clause_count` · `coverage`(그 안에서 `missing` 필수) · `schema_ok` · `verdict` |
| report | 선택 | `method` · `expected_clauses` · `numbering{skipped, duplicated}` · `empty_clauses` · `coverage{pages_low[], moved, known}` · `length{median_tokens, p95_tokens, pieces}` · `tables{count, merged, row_col_mismatch}` · `scan_pages[]`([2차] Textract 대상) · `review_kinds[]` |
| report | 값 규칙 | `verdict`: `ok` · `review`(`review`면 `staging/review/`에 항목) · `schema_ok{blocks, clauses}` · `review_kinds` 값은 `review.item.kind`(→ `04-data-model.md` 4.3절) |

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
| 11 | `is_current` | boolean | 저장하지 않고 CSV를 만들 때 계산: 그 행이 가리키는 판이 `doc_status = final`이고 `valid_from ≤ 오늘(KST) < valid_to`. 판이 없는 행은 `false` | [1차] P03 |
| 12 | `status` | enum | `NEW` · `CHANGED` · `UNCHANGED` · `QUARANTINED` · `BLOCKED` · `NOT_FOUND` · `ERROR` | [1차] P03 |
| 13 | `reason_summary` | string | 사유 요약 | 1차는 빈 값 → [2차] Q01 |
| 14 | `reason_quote` | string | 원문 인용(8자 이상, 원문에 글자 그대로) | 1차는 빈 값 → [2차] Q01 |
| 15 | `source_url` | string | 날짜를 읽은 페이지(실제로 읽은 주소 `final_url`) | [1차] P03 |
| 16 | `check_needed` | enum 또는 `""` | 한 값: `pattern_missing` · `crawl_suspect` · `collection_only` · `date_conflict` · `same_date_review` · `list_page` · `unsure`. 빈 값 = 확인 불필요 | [1차] P03(`unsure`는 [2차] Q01부터) |
| 17 | `ref_enfc` | date 또는 `""` | 참조 목록 시행일(참고 칸) | 항상 빈 값 |
| 18 | `diff_vs_ref` | enum 또는 `""` | `match` · `mismatch` · `""` | 항상 빈 값 |

| 규칙 | 내용 |
| --- | --- |
| 파일 | UTF-8 BOM 포함 · 줄바꿈 CRLF · RFC 4180 따옴표 · 빈 값은 빈 칸 · date는 `YYYY-MM-DD` |
| 표기 | boolean은 소문자 `true` · `false` · `confidence`는 소수 2자리 · 판이 없는 행(`list_page` · `not_a_regulation` · `BLOCKED` · `NOT_FOUND` 등)은 `is_current = false`, 날짜 칸과 `version_name`은 빈 칸(D-095) |
| `date_snippet` | 줄바꿈·연속 공백을 공백 1개로 바꾸고 300자(코드포인트)에서 자른다. 상한은 상수 하나다(D-035) |
| 수식 주입 방어 | string 칸(2 · 4 · 9 · 13 · 14 · 15칸)의 값이 `=` · `+` · `-` · `@`로 시작하면 `to_csv()`가 앞에 `'`를 붙인다. CSV 글자에만 적용하고 레지스트리 값과 API JSON은 그대로다. 엑셀로 여는 파일이고 `date_snippet`은 외부 사이트 글이기 때문이다 |
| 행 | 입력 행 1개 = CSV 행 1개. 기본은 가장 최근 수집 실행(`RUN`/`LATEST`. `COLLECT_FAILED`가 아닌 실행만 갱신된다). 결과 행이 하나도 없으면 머리 행만 |
| 스키마 필수 | `site_code` · `url` · `kind` · `status` · `check_needed` |
| API JSON에만 | `schema_version`(CSV에는 칸 없음) · `history[]`(판 이력 펼침, 항목 `version_id` · `version_name` · `effective_date` · `date_basis` · `reason_summary` — [2차] Q15) |
| 원천 | 레지스트리 결과 행 `RES#{run_id}#{site_code}`. CSV `status` 값은 속성 `row_status` 그대로다. 받기 실패는 처음부터 `ERROR`로 쓰고, 판 항목의 `FAILED`(파싱 실패)는 CSV에 나오지 않는다(→ `04-data-model.md` 8.1절) |
| 만드는 곳 | `rqa_common.collect_result`의 `rows_for_run(run_id)` · `to_csv(rows)`. 웹 API와 평가 스크립트가 같이 쓴다. 평가는 `rows_for_run()`의 값을 쓰고 CSV 글자를 다시 읽지 않는다 |
| 응답 | `text/csv; charset=utf-8` · `Content-Disposition`(`collect_results_{run_id}.csv`) · `X-Run-Id` · `X-Row-Count` · 실행 없음 204 |
| 17·18칸 | 칸은 계약대로 두고 값은 항상 비운다. 참조 목록 파일은 리포에 넣지 않는다 |
| `check_needed` 한 값 | 코드가 여러 개 걸리면 우선순위로 하나만 쓴다: `crawl_suspect` > `list_page` > `date_conflict` > `same_date_review` > `pattern_missing` > `collection_only` > `unsure`. 고르는 함수는 `rqa_common`의 `pick_check_needed()` 하나이고, 걸린 코드 전체는 레지스트리 덧붙임 속성 `check_codes`(L)에 남긴다(D-038) |

- `check_needed`의 `same_date_review`는 `window_state`의 같은 이름 값과 뜻이 다르다(→ `04-data-model.md` 8.3절).

## 5. SSE 이벤트

받은 04 §6 · 받은 09 §1-1·§6 · 받은 10 §3 · 받은 12 #10. `POST /api/chat`의 응답이고 Runtime이 만든 이벤트를 FastAPI가 그대로 중계한다.

### 5.1 프레임과 순서

| 규칙 | 내용 |
| --- | --- |
| 프레임 | `event: {type}\ndata: {json}\n\n` |
| ping | 주석 줄 `: ping\n\n`(데이터 없음). FastAPI가 첫 바이트로 바로 1번, 그 뒤 마지막으로 보낸 뒤 `web.ping_interval_s`(시작값 10초) 동안 조용하면 보낸다. 정본 `11-web.md`(D-102) |
| 순서 | `: ping` → `stage`(`query`, `start`) → `meta` → `stage`… → 끝 이벤트. 경우별 순서는 `09-retrieval-agent.md` 6절, 예 파일은 `contracts/examples/sse/`(1.3절) |
| 1번뿐 | `meta`는 `as_of` 확정 뒤 1번, `final`은 인용 검증 뒤 1번. 검증이 끝난 답만 보낸다(토큰 단위 표시 없음) |
| 끝 이벤트 | `final` · `abort` · `error` 중 하나를 받으면 끝 |
| 재시도 | Runtime·FastAPI 모두 자동 재시도 없음(같은 요청이 두 번 돌지 않게) |
| 끊김 | 끝 이벤트 전에 스트림이 끊기면 클라이언트가 `error{code: UNAVAILABLE, retryable: true, detail: "stream_closed"}`로 처리한다(7.3절) |
| 모르는 값 | 받는 쪽은 모르는 `stage.node` 값과 모르는 이벤트 타입을 무시한다(D-074) |

### 5.2 이벤트별 data

| event | 누가·언제 | 필수 | 선택·값 |
| --- | --- | --- | --- |
| `meta` | Runtime, `as_of` 확정 뒤(적용된 값) | `type` · `query_id` · `as_of` | `schema_version` · `version_basis`(문자열 또는 null) · `filters{agency[], doc_type[], include_draft}`(배열은 null 가능) · `as_of_source`(덧붙임, D-056) |
| `stage` | Runtime, 노드 시작·끝 | `type` · `node` · `status` | `node`: `query` · `router` · `evaluate` · `compose` · `verify`(1차는 `evaluate` 없음, [2차] Q12) · `status`: `start` · `done` · `skip` · `tool_calls`(정수) |
| `final` | Runtime, 인용 검증 뒤 | `type` · `answer` · `citations` · `cannot_answer` | `confidence`(number 또는 null) · `low_evidence` · `cannot_answer_reason`(6절) · `candidates[]{clause_ver_id, title}`(찾을 수 없을 때 최대 3, `title`은 `section_path` 마지막 마디) · `question_type` · `prompt_version` |
| `abort` | Runtime, 상한 도달 | `type` · `reason` | `reason`: `time_limit` · `token_budget` · `llm_calls`. [1차]는 `time_limit`만 쓴다. `token_budget` · `llm_calls`는 [2차] Q12부터(D-058) |
| `error` | Runtime 또는 FastAPI(중계 실패) | `type` · `code` · `retryable` | `code`는 7.2절 오류 코드 8종만 · `message`(사용자용 짧은 문구) · `detail`(세부 사유 문자열, 덧붙임 — D-054, 값은 7.3절) |

- `as_of_source`: `request`(요청 본문 `as_of`) · `question`(질문에서 읽음) · `memory`(직전 턴, [2차] Q14) · `default`(오늘, Asia/Seoul). 우선순위는 이 순서다. 날짜를 끝맺는 규칙(연도만 → 12-31 등)은 `09-retrieval-agent.md` 1.3절(D-056).
- `question_type`: `clause_search` · `revision_history` · `agency_compare` · `impact` · `out_of_scope`. 시점 질의는 유형이 아니라 `as_of`로 표시한다. `impact`는 [2차] Q12부터 쓴다. 그 전에는 코드가 `clause_search`로 낮추고 답에 "영향도 분석은 아직 지원하지 않음"을 적는다(`09-retrieval-agent.md`, D-102).
- `stage.node`는 5값을 유지한다. 에이전트 안쪽 6번째 노드 `review`는 이벤트를 내지 않고, 재검색은 `evaluate` 안에서 한다(D-053).
- 1차에 LLM 호출 상한에 닿으면 `abort`가 아니라 조합으로 건너뛰고, 근거가 0이면 `final{cannot_answer, budget_exceeded}`다(D-058).

### 5.3 final.citations 칸

| 구분 | 칸 |
| --- | --- |
| 필수 | `n` · `clause_ver_id` · `clause_key` · `version_id` · `valid_from` · `doc_status` · `source_url` · `text_sha` |
| 선택 | `version_label` · `valid_to` · `published_at` · `effective_override` · `version_basis` · `trust`(`api_official` · `web_official` · `untrusted`) · `quote`(compose 출력 그대로) · `agency`(카드 표시) · `section_path`(카드 표시) |
| 규칙 | `n`은 compose 출력과 같은 번호(본문 `[n]` 연결) · 날짜는 `YYYY-MM-DD` 문자열 · 표시 칸은 코드가 `meta.clause`에서 채운다 |
| 센티널 | 현행 판의 `valid_to`는 문자열 `"9999-12-31"`(null 아님)이고 카드가 "현행"으로 표시한다(D-055). 시작일 모름 판의 `valid_from`은 `"1000-01-01"`이고 카드가 "시작일 모름"으로 표시한다(D-043) |

## 6. compose_output과 cannot_answer_reason

받은 04 §7 · 받은 09 §3-3·§4·§5·§13. 조합 노드(LLM)가 내는 JSON이고, 코드가 인용 검증 뒤 `final`로 바꾼다(검증 알고리즘은 `09-retrieval-agent.md`).

| 항목 | 내용 |
| --- | --- |
| 필수 | `question_type` · `answer` · `citations` · `cannot_answer` · `cannot_answer_reason` · `prompt_version` |
| 선택 | `schema_version` · `confidence`(LLM 자기 보고, 참고만) |
| `citations[]` | 필수 `n` · `clause_ver_id` · `quote` / 선택 `clause_key` · `version_id` · `valid_from` · `published_at` · `version_basis` · `source_url` · `trust` |
| LLM이 채우는 칸 | `n` · `clause_ver_id` · `quote` · `answer` · `cannot_answer` · `cannot_answer_reason`뿐. `question_type`은 코드가 질의 처리 결과(`QueryPlan`)에서 채운다. 그래서 조합 노드에 주는 구조화 출력 스키마는 이 계약에서 `question_type`과 코드가 채우는 칸을 뺀 부분집합이고, 코드가 채운 뒤 이 계약 전체로 검사한다(`09-retrieval-agent.md`, D-102). 나머지 인용 칸은 코드가 `meta.clause`에서 채운다(LLM이 날짜를 지어내지 않게) |
| 값 규칙 | `answer`는 `[n]` 번호 인용 포함 · `quote`는 근거 본문 그대로 8자 이상 · `prompt_version` 꼴 `{node}@{정수}`, 예 `compose@7` |

| `cannot_answer_reason` | 나오는 곳 | 순서 |
| --- | --- | --- |
| `no_evidence` | 근거 0 · 인용 전부 삭제 | [1차] P06 |
| `version_not_found` | `as_of`에 유효한 판 없음 | [1차] P06 |
| `out_of_scope` | 질의 처리 판정 | [1차] P06 |
| `budget_exceeded` | 상한 도달 + 근거 없음 | [1차] P06 |
| `guardrail` | Guardrails G1(입력)·G2(출력) 탐지. Guardrails G1도 `error`가 아니라 `final`로 보낸다 | [2차] Q14 |
| null | 답함(`cannot_answer = false`) | [1차] P06 |

`query_plan`(D-022, 질의 처리 노드의 출력)의 칸은 `09-retrieval-agent.md` 4절이 정본이다. `sub_questions[]` 항목에는 선택 칸 `as_of`만 더한다(D-061).

## 7. 응답 봉투와 오류 코드

받은 04 §8 · 받은 02 §4.1~§4.3 · 받은 09 §2-4 · 받은 10 §2·§3-3.

### 7.1 봉투

도구 Lambda·FastMCP·프로세스 안 도구(1차)·Glue 내부 함수가 같은 봉투를 쓴다.

| 항목 | 내용 |
| --- | --- |
| 필수 | `status`(`ok` · `error`) · `request_id` |
| 선택 | `schema_version` · `result`(도구별 tool_outputs) · `error`(객체 또는 null) |
| `error` | 필수 `code` · `message` · `retryable` / 선택 `hint`(다음 행동 힌트, 예 "find_anchor로 ID를 먼저") |
| 0건 | 오류가 아니다. `status: ok` + `result.items = []` + `result.not_confirmed = true`(NOT_CONFIRMED, "이번 조회로는 확인되지 않음") |
| 크기 상한 | 도구별 `max_items` · `max_chars`(`tools/gateway_tools.json`)를 넘으면 `result.truncated = true` + `result.next_offset`. 이어 읽기는 선택 입력 `offset`(8.2절) |
| 메시지 | 짧은 문장(코드 + 다음 행동 힌트). 원문 예외는 CloudWatch 로그에만 남긴다 |
| 구현 | `rqa_common.envelope`의 `ok()` · `err()` · `wrap()`. `RqaError` → `err()`, 그 밖의 예외 → `UNAVAILABLE`. `retryable`을 안 주면 `errors.RETRYABLE[code]` |

### 7.2 오류 코드 8종

| 코드 | 뜻 | `retryable` | HTTP(FastAPI) | 힌트 예 | 처음 쓰는 순서 |
| --- | --- | --- | --- | --- | --- |
| `INVALID` | 인자·입력 형식 틀림, 한도 초과(`top_k` > 10 등) | false | 400 | "top_k는 10 이하" | [1차] |
| `NOT_FOUND` | ID·문서 없음 | false | 404 | "find_anchor로 ID를 먼저"(원문 예) | [1차] |
| `UNAVAILABLE` | 의존 서비스 일시 실패, Aurora 깨어남 백오프 소진 | true | 503 | "잠시 후 다시" | [1차] |
| `FORBIDDEN` | 권한·정책 거부(Cedar·IAM·역할) | false | 403(로그인 없음은 401) | "비교 KB는 dev·admin만" | 웹은 [1차] P07, 도구 쪽은 [2차] Q13(Cedar 거부) |
| `BUDGET` | 요청당 호출·토큰·시간 상한 도달 | false | 200 + `abort` 이벤트 | — | 도구 쪽은 [2차] Q12·Q13 |
| `THROTTLED` | 스로틀(재시도 가능) | true | 429 | "백오프 후 재시도" | [1차] |
| `QUOTA_EXCEEDED_DAILY` | 일일 한도 초과(재시도 안 함, 실행 실패) | false | 429 | "내일 다시 / 한도 상향" | [2차] Q18 웹(`web.daily_requests_per_sub`). 도구에는 일일 예산 장치를 두지 않는다(D-103) |
| `CONFIG_ERROR` | 설정·SSM·환경 변수 누락 | false | 500 | "SSM /rqa/models/{node} 확인" | [1차] |

- 이 표가 오류 코드의 정본이다(D-102). `03-architecture.md` 6.1절과 다른 영역 문서는 이 표를 가리킨다.
- SSE `error.code`는 이 8종만 쓴다(D-054). `BUDGET`만 `error`가 아니라 `abort` 이벤트로 보낸다.
- 웹 API의 HTTP 오류 본문은 `{"error": {"code", "message", "detail"?}}`이고 봉투와 다른 모양이다. `code`는 같은 8종이다.
- 예외 클래스는 코드마다 1개(`InvalidError` · `NotFoundError` · `UnavailableError` · `ForbiddenError` · `BudgetError` · `ThrottledError` · `QuotaExceededDailyError` · `ConfigError`), `from_boto()`가 AWS 오류를 옮긴다(받은 02 §4.2).

### 7.3 웹 계층 오류 → 8종

FastAPI와 SPA가 만드는 오류는 새 코드를 만들지 않고 8종으로 옮긴다. 세부 사유는 선택 칸 `detail`에 싣는다(D-054 · D-095). `detail`은 enum이 아닌 문자열이고 화면 분기에 쓰지 않는다(로그·문구 보조). HTTP 오류 본문(`{"error": {"code", "message", "detail"?}}`)에는 `retryable` 칸이 없어 HTTP 행은 `—`로 적는다. 화면 문구는 `11-web.md` 4.3절이 이 표를 가리켜 쓴다.

| 상황 | 어디서 | `code` | `retryable` | `detail` |
| --- | --- | --- | --- | --- |
| 토큰 없음·만료·검증 실패 | FastAPI, SSE 시작 전 HTTP 401 | `FORBIDDEN` | — | `unauthorized` |
| 역할 부족 | FastAPI, HTTP 403 | `FORBIDDEN` | — | `role` |
| 요청 본문·쿼리 검증 실패 | FastAPI, HTTP 400 | `INVALID` | — | 틀린 칸 이름 |
| 조항 없음(`/api/clauses`) | FastAPI, HTTP 404 | `NOT_FOUND` | — | — |
| 설정 누락(Runtime ARN·SSM·환경 변수) | FastAPI, SSE 시작 전 HTTP 500 | `CONFIG_ERROR` | — | 키 이름 |
| 일일 요청 상한 초과([2차] Q18) | FastAPI, SSE 시작 전 HTTP 429 | `QUOTA_EXCEEDED_DAILY` | — | — |
| Runtime 연결 실패·제한 시간·5xx | FastAPI, SSE `error` | `UNAVAILABLE` | true | `runtime_unavailable` |
| Runtime 401·403(인바운드 설정 문제) | FastAPI, SSE `error` | `FORBIDDEN` | false | `runtime_rejected` |
| Runtime 400 | FastAPI, SSE `error` | `INVALID` | false | `runtime_invalid` |
| Runtime 429·스로틀 | FastAPI, SSE `error` | `THROTTLED` | true | `runtime_throttled` |
| 끝 이벤트 전에 스트림 끊김 | 클라이언트가 만든다 | `UNAVAILABLE` | true | `stream_closed` |
| 그 밖의 FastAPI 내부 예외 | FastAPI, SSE `error` 또는 HTTP 500 | `UNAVAILABLE` | false(HTTP는 —) | `internal` |
| Runtime이 보낸 `error` | 중계 | 값 그대로 | 값 그대로 | 값 그대로 |

## 8. 도구 계약

### 8.1 공통

받은 04 §8·§9 · 받은 09 §2·§11 · 받은 12 #11·#16.

| 규칙 | 내용 |
| --- | --- |
| 한 구현 | `tools/search/impl.py`(`search_clauses` · `get_clause`) · `tools/graph/impl.py`(`revision_chain`). [1차] Runtime이 `impl`을 직접 import해 Strands `@tool`로 감싼다(`agent/tools_local.py`). [2차] 같은 `impl`을 `handler.py`(Lambda) · `mcp.py`(FastMCP, SDK 2.x면 `MCPServer`)로 감싼다 → 이름·입력 스키마·출력 봉투가 1차와 2차에 같다 |
| 핸들러 순서 | 모르는 인자 키 버림 → 한도 검사(`top_k ≤ 10`) → 시간·상태 필터 강제 → 실행 → 크기 상한 |
| 강제 필터 | `valid_from ≤ as_of < valid_to AND doc_status = final`(초안 요청이면 `final` · `draft`). `as_of`를 지정한 질의는 `version_basis ≠ collection` + `window_state`가 `closed` · `open`. LLM 인자로 끄지 못한다 |
| 기관 필터 | `filter.agency` 값은 수집 목록의 `source` 그대로다. 관할 묶음(`config/agency_groups.yaml`, 예 `KR: [LAW, MFDS]`)은 도구 코드가 넓힌다(D-030) |
| 공통 출력 | 모든 도구 반환에 `not_confirmed` · `truncated` · `next_offset`. 날짜 칸마다 `version_basis` · `window_state`를 같이 준다. 빈 칸 `""` = "원문이 비움" |
| 날짜 값 | `YYYY-MM-DD` 문자열. 현행 판의 `valid_to`는 `"9999-12-31"`, 시작일 모름 판의 `valid_from`은 `"1000-01-01"`(D-055 · D-043) |
| 이어 읽기 | 1차 3종에 선택 입력 `offset`(기본 0)을 덧붙인다. `truncated`면 `next_offset`을 `offset`으로 다시 부른다. 음수는 `INVALID` |
| 설명문 | 6항목 틀: [언제 쓰나] · [먼저 부를 것] · [답에 쓰는 필드] · [이어 읽기] · [0건·오류일 때] · [지어내지 않기](받은 09 §11-2) |
| 1차 번역 질의 | 도구 입력은 그대로 두고 Runtime 쪽 래퍼가 `queries.ko` · `queries.en`으로 `search_clauses`를 두 번 불러 `clause_ver_id` 기준 RRF(k = 60)로 합친다. 도구 1회로 센다(받은 12 #11, D-062). [2차] Q11부터는 래퍼가 한 번 부르고 다른 언어 질의를 `query_translated`로 넘겨 도구 안에서 합친다(D-132) |

### 8.2 1차 3종

받은 04 §9.1 · 받은 09 §2-1~§2-4. 순서 [1차] P06. 상한은 시작값이고 정본은 `tools/gateway_tools.json`이다.

| 도구 | 항목 | 내용 |
| --- | --- | --- |
| `search_clauses` | 입력 | `query`(필수) · `lang?`(`ko` · `en`) · `filter?{agency[], doc_type[]}` · `include_draft?`(기본 false) · `doc_id?` · `as_of?`(`YYYY-MM-DD`, 기본 오늘) · `top_k?`(기본 5, 1~10, 밖이면 `INVALID`) · `offset?`(항목 수) · `kb?`(`main`만. `compare`는 R07 전까지 `INVALID`, D-059) |
| `search_clauses` | 출력 필수 | `items` · `as_of` · `not_confirmed` / `items[]`: `clause_ver_id` · `clause_key` · `piece_nos` · `excerpt` · `score` · `version_id` · `valid_from` · `valid_to` · `version_basis` · `source_url` · `trust` |
| `search_clauses` | 출력 선택 | `schema_version` · `applied_filter`(도구가 실제로 붙인 필터) · `queries` · `truncated` · `next_offset` · `notices[]`(덧붙임, D-045) / `items[]`: `doc_id` · `agency` · `score_source`(`kb` · `rerank`, 1차는 `kb`) · `version_label` · `published_at` · `window_state` · `dup_of`([2차] Q11) |
| `search_clauses` | `notices[]` | 폐지·대체 안내. 항목 `doc_id` · `doc_status` · `valid_to`(폐지일) · `replaced_by_doc_id`(문자열 또는 null) · `reason`(`withdrawn` · `replaced`). 항목의 `doc_status`는 문서 상태(Regulation `props.lifecycle`)다. 코드가 `kg` Regulation 노드 `props`(`lifecycle` · `ended_at` · `replaced_by`)와 `meta.clause`에서 채우고([1차] P06 — Runtime에 DynamoDB 권한이 없다, D-102) [2차] Q10부터 `REPLACES`도 본다. 폐지 문서의 판은 `final` + `valid_to = 폐지일`이라 폐지 전 `as_of` 질의는 그 판 본문을 인용하고, 현행 질의에서는 `notices[]`로 "폐지됨"만 알린다(D-099) |
| `search_clauses` | 규칙 | 검색은 `top_k`(≤ 10)개까지 하고, LLM에 한 번에 넘기는 것은 `max_items` 5개 · `max_chars` 6,000자까지다. 넘는 항목은 `truncated = true` + `next_offset`으로 이어 받는다(D-102) · `excerpt`는 최고 점수 조각의 본문(헤더·반복 머리 문장 제외) 앞 600자 · 0건이면 `items = []` + `not_confirmed = true` |
| `get_clause` | 입력 | `clause_key` 또는 `clause_ver_id`(둘 중 하나 필수, 둘 다면 `clause_ver_id`) · `as_of?`(`clause_key`일 때만: 그날 유효한 `final` 판) · `offset?`(`text` 글자 수) |
| `get_clause` | 출력 필수 | `found` · `not_confirmed` / `clause`(객체 또는 null): `clause_ver_id` · `clause_key` · `doc_id` · `version_id` · `text` · `text_sha` · `valid_from` · `valid_to` · `doc_status` · `version_basis` · `window_state` |
| `get_clause` | 출력 선택 | `schema_version` · `nearest_prior`(객체 또는 null: `clause_ver_id` · `version_id` · `valid_from`) / `clause`: `agency` · `section_path` · `number` · `version_label` · `text_html` · `published_at` · `effective_override` · `source_url` · `file_sha` · `trust` |
| `get_clause` | 규칙 | ID가 있고 그날 판만 없으면 `found = false` + `nearest_prior`(조합이 `version_not_found`로 씀) · ID 자체가 없으면 `error{code: NOT_FOUND, message: "search_clauses로 먼저 찾을 것"}` · `max_items` 1 · `max_chars` 8,000 |
| `revision_chain` | 입력 | `clause_key`(필수) · `as_of?`(없으면 오늘) · `offset?`(step 수) |
| `revision_chain` | 출력 필수 | `clause_key` · `steps` · `not_confirmed` / `steps[]`: `clause_ver_id` · `version_id` · `valid_from` · `valid_to` · `doc_status` · `change_type` |
| `revision_chain` | 출력 선택 | `schema_version` / `steps[]`: `version_label` · `published_at` · `window_state` · `text_sha` · `change_class`(`substantive` · `editorial` · null, [2차]) · `summary`([2차]) · `edge_confidence`(0.8 미만은 "가능성") · `is_current`(`valid_from ≤ 오늘(KST) < valid_to`) · `pair_method`(`rule` · `similarity` · `llm` · null, 덧붙임) · `skipped`(건너뛴 판 수, 덧붙임) |
| `revision_chain` | 규칙 | `steps`는 옛 판 → 새 판 · `change_type`: `first` · `modified` · `added` · `deleted` · `renumbered` · `unchanged`(1차는 `text_sha` 비교로 `first` · `modified` · `unchanged`만) · 0건이면 `not_confirmed = true` · 깊이 상한 `revisionMaxDepth: 20`에 닿으면 `truncated = true` · `max_items` 20 · `max_chars` 4,000 |

### 8.3 2차 7종과 Gateway

받은 04 §9.2·§10 · 받은 09 §11·§12·§15. 순서 [2차] Q13(출력 스키마 전문은 받은 09 §11과 받은 04 §9.2로 Q13에서 쓰고 공통 3칸을 넣는다). Lambda 이름 = Gateway 타깃 이름.

| 도구 | Lambda | 입력 | `result` 칸 | 원천 |
| --- | --- | --- | --- | --- |
| `get_revision_history` | `rqa-tools-search` | `doc_id` · `from?` · `to?` | `versions[]{version_id, version_label, valid_from, valid_to, content_hash, doc_status, substantive, editorial}` · `not_confirmed` | `meta.clause` · `meta.clause_change` · 레지스트리 |
| `compare_versions` | `rqa-tools-search` | `clause_key` 또는 `doc_id` · `from_ver` · `to_ver` | `changes[]{clause_key, from_ver, to_ver, change_type, change_class, match_method, match_score, summary, evidence_from, evidence_to, diff(단어 단위)}` · `not_confirmed` | `meta.clause_change` |
| `list_sources` | `rqa-tools-search` | `agency?` | `sources[]{source, doc_id, title, latest_version_id, fetched_at, status}` · `not_confirmed` | 레지스트리 |
| `describe_graph` | `rqa-tools-graph` | `label?` | `map`(그래프 지도) 또는 `card{label, props[], edges[], meaning, time_rule}` + 덧붙임 `run_id`(존재표를 만든 적재 실행) · `generated_at`(D-102) | `tbox.label_card` · `summary` · `kg/presence.json` |
| `find_anchor` | `rqa-tools-graph` | `text` · `label?` | `candidates[]{node_id, label, name, score}` | `reg_vocab.yaml` + `kg.node` |
| `graph_neighbors` | `rqa-tools-graph` | `node_id` · `rel_types?` · `direction?`(`out` · `in`) · `depth`(2 이하) · `as_of?` | `nodes[]{id, label, props}` · `edges[]{id, label, src, dst, confidence, evidence, draft}` | `kg`(재귀 CTE) |
| `traverse` | `rqa-tools-graph` | `from_label` · `to_label` · `anchor_id` · `as_of?` | `paths[]{nodes[], edges[]}` | `tbox.routes` → `graph_sql` |

| 항목 | 내용 |
| --- | --- |
| 10종 배치 | `rqa-tools-search`: `search_clauses` · `get_clause` + 위 3종 / `rqa-tools-graph`: `revision_chain` + 위 4종 |
| Gateway 도구 이름 | `{타깃}___{도구}` 꼴, 예 `rqa-tools-search___search_clauses`. Cedar action은 `AgentCore::Action::"rqa-tools-search___search_clauses"` → 함수 이름을 바꾸지 않는다(받은 결정 권한-R3). 모델·프롬프트·로그에는 맨이름만 보인다 |
| 한도 이중 방어 | Cedar P3 `depth > 2` · P4 `top_k > 10` · P5 `kb == "compare"`(dev·admin·기계 클라이언트 외) forbid와 같은 한도를 도구 Lambda가 한 번 더 본다. 역할 claim은 `rqa_role`(`user` · `reviewer` · `admin` · `dev`) |
| 1차 3종에 더하는 것([2차] Q11) | `search_clauses` 선택 입력 `query_translated`(MINOR — 도구 안에서 두 번 Retrieve) · `score_source = rerank` · 선택 출력 `rerank_fallback`(boolean, 리랭크 실패 때 KB 점수 순으로 답함) · `items[].dup_of` · `items[].dup_members[]{clause_ver_id, agency}`(접힌 조항, D-082) · `items[].match`(값 `code`, 코드 조회 채널 정식형 — D-060) · `queries`에 번역 질의 · `applied_filter.agency_relaxed`. 계약 판 `search_clauses` 1.2 · `kb_metadata` 1.1(선택 `codes[]` · `dup_group`). `dup_of`는 칸만 있고 Q11은 채우지 않는다(D-131 · D-132) |
| 1차 3종에 더하는 것([2차] Q08 뒤) | `revision_chain`의 `change_type` 6값 전부 · `change_class` · `summary` |
| `kb` | 값 `compare`는 `1.0`부터 enum에 있다. R07 전까지는 [1차]·[2차] 모두 도구와 API가 역할과 무관하게 `INVALID`로 거절한다(D-059). Cedar P5는 [2차] Q13에 배포해 두고 시험만 한다 → [3차] R07에서 비교 KB와 함께 동작 |

## 9. 웹 API

### 9.1 1차 6개

받은 10 §2·§3-1 · 받은 04 §6 · 받은 01 §3. 순서 [1차] P07. 경로는 모두 `/api/...`이고 CloudFront가 접두를 떼지 않는다.

| 메서드 | 경로 | 요청 | 응답 | 권한 |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | — | `{"ok": true, "version"}` | 없음(배포 확인용) |
| GET | `/api/auth/me` | — | `{"sub", "username", "groups": ["user"], "rqa_role": "user", "collected_at"?}`. `rqa_role`은 그룹 중 가장 높은 것. 선택 칸 `collected_at`(수집 기준일 `YYYY-MM-DD` 또는 null)의 계산은 `11-web.md` 2.6절 | 로그인 |
| POST | `/api/chat` | `{"question", "session_id", "as_of"?, "kb"?}` | SSE(5절) + 응답 헤더 `X-Query-Id` | user+ |
| POST | `/api/chat/{session_id}/stop` | `{}` | `{"stopped": true}` → `StopRuntimeSession`(Bearer) | user+(본인 세션만 — 9.3절 세션 헤더 값, D-065) |
| GET | `/api/clauses?ver=…` | `ver`는 `clause_ver_id` | `get_clause` 출력의 `clause{}` 객체(8.2절 — `meta.clause` 한 행의 `text` · `text_html` · 표시 칸) | user+ |
| GET | `/api/collect/results.csv?run_id=` | `run_id`가 없으면 최근 실행 | 4절 | user+ |

- 요청 본문: `question` string(1~2,000자) · `session_id` string(UUID, 33자 이상 — 웹은 UUID v4 36자) · `as_of?` `YYYY-MM-DD` · `kb?` `main` 또는 `compare`(R07 전까지 `compare`는 `400 INVALID`, D-059).
- 역할 순위는 직선이다: `admin` > `dev` > `reviewer` > `user`. 표기 `reviewer+`는 그 역할 이상을 뜻한다. `require_role()`은 `rqa_role` claim이 있으면 그것을, 없으면 `cognito:groups`를 본다.
- `/api/clauses`는 1차에 `?ver=`만 받는다(D-063). 조항 ID에는 `/` · `@` · 한글이 들어가 경로 변수 대신 쿼리 문자열로 받는다.
- `?ver=` 규칙(D-095): 클라이언트는 `encodeURIComponent`, 서버는 디코드 1회 · 512자 이하 · `rqa_common.ids`의 `clause_ver_id` 검증(→ `04-data-model.md` 7.1·7.2절)을 통과해야 한다. 틀리면 `400 INVALID`, 없는 ID는 `404 NOT_FOUND`.
- `X-Query-Id`: FastAPI가 만든 `query_id`(UUID). Runtime 요청 본문과 로그·trace에 같은 값이 간다(D-026).
- HTTP 오류 본문은 7.2절, 웹 계층 오류의 코드 대응은 7.3절.
- 문서 경로: `docs_url="/api/docs"` · `openapi_url="/api/openapi.json"`.

### 9.2 2차 추가

받은 10 §8·§9. 순서 [2차] Q15(패턴 승인 보기는 Q19). 1차 6개는 그대로 둔다.

| 메서드 | 경로 | 내용 | 권한 |
| --- | --- | --- | --- |
| GET | `/api/documents` | 문서·버전 목록(기관 필터) | user+ |
| GET | `/api/clauses?key=&as_of=` | `clause_key`로 `as_of`에 유효한 판(없으면 오늘). `key` 검증은 9.1절 `?ver=`와 같다 | user+ |
| GET | `/api/clauses/diff?key=&from=&to=` | 단어 단위 DIFF + `change_class` · `summary` · `evidence` · `match_method` · `confidence` | user+ |
| GET | `/api/revisions` | 최근 수집·개정, 출처별 상태 | user+ |
| GET | `/api/reviews?kind=` | 검토 대기 목록. 필드 `target{doc_id, version_id, clause_ver_id}` · `reason` · `evidence` · `run_id` · `source_url`. `kind` 값은 `04-data-model.md` 4.3절 | reviewer+ |
| POST | `/api/reviews/{id}/decision` | 결정 기록만(승인·반려·메모, PR 링크). kg·레지스트리에 직접 쓰지 않는다 | reviewer+ |
| GET | `/api/eval/runs` | 실행 목록·유형별 점수·비용 | user+ |
| GET | `/api/eval/runs/{id}` | 문항별 결과·trace 링크 | user+ |
| GET | `/api/eval/compare?a=&b=` | 두 실행의 문항별 차이 | user+ |
| GET | `/api/admin/models[/{node}]` | 노드별 모델 보기(SSM `/rqa/models/*`). 값의 정본은 `config/models.yaml`이고 SSM은 배포 때 그 값으로 만든다(D-100). 2차는 보기만이고 바꾸기(PUT)는 [3차] R14다(D-066) | admin |
| GET | `/api/admin/sources` | 배포된 `sources.yaml` + 레지스트리 상태·신선도(웹은 Git에 쓰지 않는다) | admin |
| GET | `/api/collect/results?agency=&status=&check=&run_id=` | 결과 행 목록 + 판 이력(`history`) | user+ |
| GET | `/api/admin/sources/date-rules` | [2차] Q19 패턴 승인 보기: 승인 대기 `date_rules`와 근거(덧붙임, D-102). 응답 칸은 `11-web.md` 9.1절 | reviewer+ |
| POST | `/api/admin/sources/{site_code}/date-rules/decision` | [2차] Q19 패턴 승인 결정 기록 → `app.pattern_decision`(덧붙임, D-090). 응답은 사람이 PR로 올릴 패치 글·PR 설명 글. 요청 칸과 테이블 컬럼은 `11-web.md` 9.1절·10절 | reviewer+ |

- 재처리·무효화 매니페스트는 SPA가 JSON 파일로 만들어 주기만 한다. API가 없다.
- 답변 피드백(`POST /api/feedback`·`app.feedback`)은 만들지 않는다. 조회 화면이 없고 받은 문서에도 없다. 3차 후보로만 두고, 답 품질 메모는 `docs/worklog.md`에 적는다(D-103).
- [3차] 이름만(받은 10 3차 · 받은 14 §1): `PUT /api/admin/source-candidates/{id}`(R01) · `kb = compare` 웹 토글(R07) · `POST /api/uploads`(R13) · `PUT /api/admin/models/{node}`(R14 — 그날 SSM만 바꾸고 다음 배포에서 `config/models.yaml` 값으로 돌아간다. 유지하려면 `models.yaml`을 PR로, D-100) · 기준 시점 직접 선택(R15, 요청의 `as_of`는 처음부터 있다) · 검토함에서 재수집·재적재 실행(R19, 경로 이름은 R19에서 정해 덧붙인다 — D-091).

### 9.3 헤더와 인증 사슬

받은 10 §3-1·§4 · 받은 09 §6 · 받은 01 §3. AWS 쪽 이름은 받은 문서 기준이고 배포해서 확인한다(확인 필요 표).

| 구간 | 헤더·값 | 규칙 |
| --- | --- | --- |
| SPA → FastAPI | `X-Auth-Token: <Cognito 액세스 토큰>` | OAC가 `Authorization`을 SigV4로 덮어쓰기 때문에 따로 둔다 |
| SPA → FastAPI(POST·PUT) | `x-amz-content-sha256: <본문 SHA-256 hex>` | 401이면 토큰 갱신 → 본문 해시 다시 계산 → 1회 재시도 |
| FastAPI 검증 | — | JWKS 서명 · 만료 · `token_use = access` · `client_id`가 SPA 클라이언트(`rqa-spa`). `aud`로 검증하지 않는다. 역할은 [1차] `cognito:groups`(`user` · `reviewer` · `admin` · `dev`, 없으면 `user`) → [2차] `rqa_role` claim. `sub`는 토큰에서만 읽는다(요청 본문 값은 믿지 않는다) |
| FastAPI → Runtime | `Authorization: Bearer <같은 액세스 토큰>` · `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id: <sha256(sub + ":" + session_id) hex>` · `Content-Type: application/json` · `Accept: text/event-stream` | Runtime은 JWT 인바운드(허용 client_id = SPA 클라이언트). `rqa-web-api`에는 `InvokeAgentRuntime` 권한이 없다. 세션 헤더 값을 `sub`로 묶어 남의 `session_id`로 같은 세션에 닿지 못하게 한다(`/stop`도 같은 값, D-065) |
| Runtime 호출 | `POST https://bedrock-agentcore.{region}.amazonaws.com/runtimes/{url-encoded ARN}/invocations`(리전은 설정값) | 본문 `{"question", "session_id", "as_of"?, "kb"?, "query_id"}`. `query_id`는 FastAPI가 만든 UUID |
| Runtime → Gateway | 같은 액세스 토큰 | [2차] Q13 |
| SSE 응답 | `Content-Type: text/event-stream` · `Cache-Control: no-cache` · `X-Accel-Buffering: no` · `X-Query-Id` | 압축을 끈다 |

## 10. 덧붙이기 장부

### 10.1 바뀌지 않는 것

받은 01 §3(1~15행) · 받은 04 §10(5항목 — 1·2·7·8·9·12행에 들어 있다). 16~19행은 재검토에서 장부에 올린 것이다(D-095). 2차·3차 작업은 아래를 고치지 않고 더하기만 한다.

| # | 계약 | 정본(받은 문서) | 기준선 문서 | 허용되는 것 |
| --- | --- | --- | --- | --- |
| 1 | ID: `source` · `doc_id` · `site_code` · `clause_key` · `clause_ver_id` · `version_id`(`.rN`) · `text_sha` · `file_sha` · `content_hash` · `parser_version` · `run_id` · 노드 ID · 간선 ID | 03 §6 · 08 §1 | `04-data-model.md` 7절 | 없음(고정). `parser_version`은 문법 안의 부품 마디 추가(D-039), `run_id`는 접두 추가(D-053), `clause_key`는 마디 정규식 안의 꼴 추가(D-102)만 |
| 2 | S3 접두사·파일 이름(`raw/…/{file_sha}` · `parsed/…/{parser_version}/` · `curated/kb/` 이름 규칙 · `manifests/{run_id}.json` · `staging/` 파일 이름) | 03 §1 | `04-data-model.md` 2절 | 새 접두사 추가 |
| 3 | 레지스트리 키 `DOC#…`/`VER#…`/`LATEST`/`DOC`/`RES#…`/`RUN#…`/`LOCK#INGEST`, GSI1·GSI2 | 03 §2 | `04-data-model.md` 3절 | 새 항목 종류·속성 추가 |
| 4 | Aurora 스키마·테이블·컬럼 이름(1차에 1차 테이블 생성) | 03 §3 | `04-data-model.md` 4절 | 테이블·컬럼·인덱스 추가, 행 채우기 |
| 5 | DB 사용자 5개·시크릿 이름 | 03 §4 | `04-data-model.md` 5절 | GRANT 추가(D-번호를 받은 것만) |
| 6 | KB `.metadata.json` 필드 15개 + `trust` | 03 §5 | `04-data-model.md` 6절 | `codes` · `dup_group` 추가(D-075) |
| 7 | JSON 계약 9종(manifest · blocks · clauses · report · collect_result · sse_events · compose_output · envelope · tool_outputs) + 덧붙인 스키마 5종. `schema_version`은 `1.x` | 04 | 이 문서 1~8절 | 선택 필드·enum 값·새 스키마 파일 추가 + 그 파일의 `1.x` |
| 8 | 도구 이름 3종 · 입력 인자 이름 · 반환 필수 칸. Gateway 타깃 `rqa-tools-search` · `rqa-tools-graph`와 도구 이름 꼴 | 04 §9·§10 | 이 문서 8절 | 새 도구, 선택 인자·칸 추가 |
| 9 | 오류 코드 8종 · `cannot_answer_reason` 5종 · SSE 이벤트 5종 + ping · `stage.node` 5값 · `stage.status` 3값 · `abort.reason` 3값 · `question_type` 5값 | 02 §4.3 · 04 | 이 문서 5~7절 | 없음(고정). 세부 사유는 `error.detail`로 |
| 10 | 웹 API 경로 `/api/...`(1차 6개) · 요청 `{question, session_id, as_of?, kb?}` · 헤더 `X-Auth-Token` + `x-amz-content-sha256` · HTTP 오류 본문 `{"error": {"code", "message"}}` · CSV 응답 헤더 `X-Run-Id` · `X-Row-Count` | 10 §2·§4 | 이 문서 9절 | 새 경로·응답 헤더·선택 칸 추가 |
| 11 | 인증 사슬: SPA → FastAPI(`X-Auth-Token`) → Runtime(`Authorization: Bearer`, JWT 인바운드) | 05 · 10 | `13-infra-security-ops.md` | 2차에 Gateway가 같은 토큰 |
| 12 | 결과 CSV 18칸의 순서와 이름 · 파일 규칙(BOM · CRLF · RFC 4180 · date 꼴) | 04 §5 | 이 문서 4절 | 없음(고정) |
| 13 | 저장소 폴더 정본 트리 · `rqa_common` 모듈 이름·공개 함수 | 02 §1·§4 | `03-architecture.md` | 폴더·함수 추가 |
| 14 | 리소스 이름(스택 7개, `rqa-*` 역할·함수·시크릿·SSM 경로) | 05 | `13-infra-security-ops.md` | 리소스 추가 |
| 15 | 그래프 간선 이름(`HAS_VERSION` · `HAS_CLAUSE` · `SUPERSEDES`)과 idRule | 03 · 08 | `08-graph.md` | 간선·노드 종류 추가 |
| 16 | 값 목록(enum) 전부: `doc_status` · 판 `status` · `row_status` · `version_basis` · `window_state` · `date_basis` · `kind` · `trust` · `check_needed` · `result_code` · `trigger` 등 | 03 §2.2 · 04 | `04-data-model.md` 8절 · 이 문서 | 값 추가(MINOR, 장부에 올림 — D-074). 값 삭제·뜻 변경 없음. 예외는 사람이 승인한 `doc_status` 값 규칙 변경 하나(D-099, 10.2절 P05) |
| 17 | 날짜 표현: 정수 `YYYYMMDD` · 문자열 `YYYY-MM-DD` · 반열림 구간 · 센티널 3개(`VALID_TO_OPEN = 99991231` · `VALID_FROM_UNKNOWN = 10000101` · `VALID_FROM_TIMELESS = 0`, D-080 · D-102) | 03 · 07 §10 | `04-data-model.md` 9절 · 이 문서 1.1절 | 없음(고정) |
| 18 | 입력 CSV 11칸(`config/targets_public.csv`: `site_code` · `url` · `source` · `stratum` · `category` · `title` · `kind` · `doc_type` · `fetch` · `dup_of` · `note`) | 13 §3 | `06-collect-dates.md` | 없음(고정). 코드·설명에서 `fetch` 값은 `fetch_route`라 부른다(D-032) |
| 19 | 역할 값 `user` · `reviewer` · `admin` · `dev`와 순위 | 09 · 10 | 이 문서 9절 · `13-infra-security-ops.md` | 없음(고정) |

### 10.2 더해지는 것

받은 01 §1 · 받은 03 §7 · 받은 P10 · 받은 14 §1. 작업 PR은 이 표에 한 줄을 더한다. 행은 작업 순이다.

- "쓰기 시작"은 이미 `1.0`에 있는 값·칸을 채우기 시작한다는 뜻이고 스키마는 바뀌지 않는다(D 칸 `—`).
- D 칸의 `D-019`는 재검토에서 더한 것 가운데 따로 번호가 없는 항목이다. `D-102`는 재검토 2에서 더한 것이다.
- 덧붙이기가 아닌 행은 "값 규칙 변경(사람 승인, D-099)" 하나뿐이다. 받은 계약의 값 뜻을 바꿨고 사람이 정했다(DN-14 → D-099).
- 리소스·IAM·SSM 인프라 키의 덧붙임은 `13-infra-security-ops.md`, 폴더·`rqa_common` 함수의 덧붙임은 `03-architecture.md`가 정본이고 여기에는 적지 않는다.

| 작업 | 계약 | 더해지는 것 | D |
| --- | --- | --- | --- |
| P00 | JSON 계약 전부 | `schema_version` 정의를 패턴 `^1\.[0-9]+$`로(받은 `const "1.0"`을 넓힘). 스키마 최상위 `x-schema-version`과 옛 버전 사본 `contracts/examples/history/`는 처음으로 MINOR를 올리는 작업 PR에서 더한다(D-103) | D-027 · D-103 |
| P00 | blocks | `src.adapter` 값 `html`(`1.0`부터) | 받은 12 #20 |
| P00 | ID | 모듈 `rqa_common.ids` · 기준 벡터 `contracts/examples/ids.json` · 상수 `VALID_TO_OPEN` · `VALID_FROM_UNKNOWN` · `VALID_FROM_TIMELESS`(= 0, 쓰기는 Q10) | D-095 · D-043 · D-080 · D-102 |
| P01 | Aurora | 마이그레이션 장부 테이블 `meta.schema_migration` | D-095 |
| P02 | `contracts/` | `sources.schema.json`(모르는 키는 오류 — `additionalProperties: false`, `06-collect-dates.md` 3.1절. 일반 읽기 규칙 "모르는 칸은 무시"의 예외) · `raw_meta.schema.json` | D-022 · D-112 |
| P02 | 레지스트리 | 판 속성 `version_ord` · `hash_basis` · `hash_norm_version` · `LATEST` 속성 14개(`ver_sk` · `version_ord` · `hash_basis` · `hash_norm_version` 등) | D-035 · D-095 · D-102 |
| P02 | 레지스트리 | 판 속성 `dates_sig`(날짜 모듈 버전 상수 포함, P03이 다시 계산) · `RES#` 속성 `reason` · `DOC` 속성 `last_file_sha` · `hash_basis` · `hash_norm_version` | D-102 |
| P02 | `sources.yaml` | 문서 행 선택 칸 `issuer`(기본 = `source`) · 설정 `config/agency_groups.yaml` | D-030 |
| P02 | `sources.yaml` | 문서 행(`docs[]`) 선택 칸 `doc_status`(`final` · `draft`, 기본 `final`) | D-102 |
| P02 | manifest | `items[]` 선택 칸 `title` · `doc_type` · `lang` · `issuer` → 첫 MINOR 올림: `manifest.schema.json` `x-schema-version` `1.1`, 옛 사본 `contracts/examples/history/manifest@1.0.{json,schema.json}`, 검사기 `scripts/contract_compat.py`(1.3절). 수집이 쓰는 `schema_version`은 `1.1` | D-102 · D-103 · D-112 |
| P02 | collect `reason` | `BLOCKED` 사유 `api_not_configured`(법령 API 주소 `api.base_url`이 비어 있을 때, H-61) | D-112 |
| P02 | S3 | `staging/crawl/run_id={run_id}/targets.json` · `summary.{json,md}` | D-019 |
| P02 | S3 | 화면 HTML `raw/{source}/{doc_id}/{page_sha}.html` · `staging/crawl/run_id={run_id}/robots/{host}.txt` · 입력 매니페스트 `manifests/input/{run_id}.csv`(받은 `{파일명}` 자리에 `run_id`, 입력 = `s1_sample` ∪ `golden_docs`) | D-031 · D-102 |
| P03 | 레지스트리 | 판·결과 행 속성 `check_codes`(L) | D-038 |
| P03 | collect_result | 값 규칙: boolean 표기 · 판 없는 행 · `date_snippet` 정규화와 300자 · 수식 주입 방어 · `is_current` 식(`valid_from ≤ 오늘 < valid_to`) | D-035 · D-095 |
| P04 | `contracts/` | `clause_rules.schema.json`(`key_stability` 칸 포함 — D-048) | D-022 |
| P04 | ID | `parser_version` 문법(부품 마디 0개 이상, `h8` 입력에 `date_rules` · `expected_clauses`) | D-039 |
| P04 | ID | `clause_key` 조항 경로 꼴: 범위 마디 `별표n의m` · `서식n[의m]` · `Appendix` · `Part` · 범위 2단 · 도입부 `0` · 끝 마디 표 행 `r.`(마디 1~4개, 모두 마디 정규식 안. 공포일 접미 · `~k` 꼬리는 쓰지 않음) | D-102 |
| P04 | S3 | `staging/review/run_id={run_id}/` 파일 이름 `{doc_id}.{file_sha}.jsonl`(받은 03 `*.jsonl` 안) | D-102 |
| P04 | S3 | 검토 줄 한 줄 = `review.item` 칸(`id`·`kind`·`doc_id`·`version_id`·`clause_ver_id`·`reason`·`evidence`·`run_id`·`source_url`·`confidence`·`impact`·`payload{file_sha, parser_version, status, target}`), `id` = `rv-` + sha256 앞 24자 · 파싱 Lambda 입력 `{item, ingest_run_id, group}` | D-114 |
| P05 | `contracts/` | `kb_metadata.schema.json`(필수 14 + `trust`, `published_at`은 알 때만) | D-022 · D-095 |
| P05 | 날짜 | `open_no_start` 판의 `valid_from` 센티널 `10000101` = `"1000-01-01"` | D-043 |
| P05 | 레지스트리 | 적재 실행 요약 `RUN#{ingest_run_id}`/`META` · `RUN`/`LATEST_INGEST`(+ 속성 `manifest_run_id`) | D-095 · D-102 |
| P05 | S3 | `staging/load/…/summary.json`의 `n_held` · `held[]` | D-040 |
| P05 | S3 | `staging/load/run_id={run_id}/plan.json`(Glue `--dry_run` 때만) | D-102 |
| P05 | `doc_status` 값 규칙 변경(사람 승인, D-099) | 덧붙이기가 아니다. 폐지 문서의 판·조항(KB 사이드카 · `meta.clause` · `kg.node` RegulationVersion·Clause · 레지스트리 판 항목)은 `final` + `valid_to = 폐지일`. `withdrawn`은 레지스트리 `DOC` · `LATEST`(문서 상태)와 Regulation `props.lifecycle`에만. enum 값은 그대로(`withdrawn` 삭제 없음), 스키마는 바뀌지 않는다. 정하는 곳은 `rqa_common` 함수 하나 | D-099 |
| P05 | 그래프 · `sources.yaml` | Regulation `props`의 `lifecycle` · `ended_at` · `replaced_by` · 문서 행 선택 칸 `replaces` · `SUPERSEDES` `props`의 `skipped` · `key_stability`(표시만) | D-045 · D-048 · D-103 |
| P06 | `contracts/` | `query_plan.schema.json`(`sub_questions[].as_of` 포함) · SSE 시퀀스 예 `contracts/examples/sse/` | D-022 · D-061 |
| P06 | sse_events | `meta.as_of_source` · `error.detail` | D-056 · D-054 |
| P06 | tool_outputs · 도구 입력 | 3종 선택 입력 `offset` · `search_clauses.notices[]` · `revision_chain.steps[]`의 `pair_method` · `skipped` | D-019 · D-045 |
| P06 | 날짜 값 | 도구 출력·`final.citations`의 현행 `valid_to`는 `"9999-12-31"` | D-055 |
| P06 | SSM · 설정 | `/rqa/models/{node}` 5개(`query`·`router`·`compose`·`grader`·`evaluate`)를 함께 만듦 · 값의 선택 키 `effort` · `max_tokens` · `config/models.yaml`의 `allowed[]`. 값의 정본은 `config/models.yaml`이고 SSM은 배포 때 그 값으로 만든다 | D-096 · D-060 · D-100 |
| P07 | 웹 API | 응답 헤더 `X-Query-Id` · HTTP 오류 본문의 선택 칸 `detail` · 웹 계층 오류 → 8종 표 · `/api/auth/me` 응답 선택 칸 `collected_at` | D-026 · D-054 · D-019 |
| P07 | 헤더 | Runtime 세션 헤더 값 `sha256(sub + ":" + session_id)` hex | D-065 |
| Q01 | collect_result · 레지스트리 · SSM | CSV 13·14칸 값 · `check_needed = unsure` 쓰기 시작 · 속성 `reason_verdict` · SSM 키 `/rqa/models/reason`(모델 노드 `reason`, `rqa_common.models.NODES`) | D-121 |
| Q02 | 레지스트리 | 항목 `HOST#{host}`/`STATE` · `ATT#{기관 파일 ID}` · 판 `status = WITHDRAWN` 쓰기 시작 · `DOC` 속성 `pending_review{file_sha, content_hash, s3_key, run_id}` · `DOC` 속성 `doc_status`(문서 상태, 폐지면 `withdrawn`) · 판·`LATEST` 속성 `text_chars`·`fmt`·`bytes`(급감 비교값, 구현됨) | D-095 · D-072 · D-099 · D-122 |
| Q02 | S3 | 접두사 `review/same_label/run_id={run_id}/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json`(결정 뒤 90일 삭제) · 수집 쪽 검토 항목 파일 `staging/crawl/run_id={run_id}/review.jsonl`(`review.item` 줄 형식, `review.item`에 싣는 것은 Q15) | D-073 · D-019 |
| Q02 | `sources.yaml` · 검토 | 칸 `defaults.same_label_policy`(`auto_r2` · `review`, 출처 행에서 덮어쓸 수 있음) · `robots_override` · `reason` · `size.drop_ratio` · `hash.mode: rows` · 출처 행 `hub{code_pattern, file_id_pattern}` · `match.attach_pattern` · `review.item.kind` `same_label_changed` · `hub_mapping_missing`. `sources.schema.json` 1.1(구현됨, 옛 사본 `contracts/examples/history/sources@1.0.*`) | D-072 · D-122 |
| Q03 | `sources.yaml` · raw_meta | 칸 `fetch.wait_for` · `fetch.main_link` · `fetch.version`(문서 행 `fetch`에 선택 칸, `sources.schema.json` 1.1에 같이 덧붙임 — 1.1이 아직 배포 전이라 MINOR를 따로 올리지 않음) · 브라우저 화면에서 `match.link_pattern` · `match.attach_pattern` 쓰기 시작 · `collector.stage = playwright` 쓰기 시작(구현됨) | D-139 |
| Q04 | manifest · `sources.yaml` · 레지스트리 | `trigger = schedule` 쓰기 시작 · 칸 `cycle` · `rate_limit.per_run_max`(`sources.schema.json` 1.2에 함께, D-158) · 판·`LATEST` 속성 `last_checked_at` · 판 속성 `renorm_hash`·`renorm_version`(재정규화 해시 캐시) | D-102 · D-158 |
| Q04 | S3 | `staging/crawl/run_id={run_id}/sources.json`(출처 목록 `[{source, n, run_id, targets_key}]`, Distributed Map `ItemReader`) · `ResultWriter` 파일 `staging/crawl/run_id={run_id}/{map run id}/manifest.json`·결과 파일(AWS 형식, 계약 아님) | D-157 |
| Q05 | raw_meta · manifest | `collector.stage = harness` · `ai_assisted = true` 쓰기 시작(구현됨, 스키마 변경 없음, D-160) | — |
| Q06 | blocks · report · S3 | `src.adapter = textract` · `blocks[].ocr_conf` · `report.scan_pages` 쓰기 시작 · S3 `_ocr/textract.json` · `review.item.kind` `ocr_low_conf`. `parser_version`에는 마디를 더하지 않는다(semver를 올린다 — D-039) | — |
| Q06 | clauses | `method` 값 `outline` · `parts_only` 추가(MINOR) · `table_rows` · `webpage` 쓰기 시작 | D-074 |
| Q06 | clauses · sources · report · clause_rules | MINOR `1.1`(옛 사본 `contracts/examples/history/{clauses,sources,report,clause_rules}@1.0.{json,schema.json}`): `report.compared_table{found, blocks, article_lines, diff_lines}` · `clause_rules` 선택 방식 `outline`·`parts_only`·`table_rows`·`webpage` · `sequences.upper_letters` · 방식 칸 `symbols`·`min_markers` · 최상위 `cleanup`·`compared_table` · `sources` `parse.method` 값 `outline`·`parts_only` | D-124 |
| Q06 | S3 | `_ocr/scan.pdf`(스캔 쪽만) · `_ocr/out/{JobId}/{n}`(Textract `OutputConfig`) · `_ocr/textract.json` 내부 형식 `rqa-ocr-1`(계약 아님) · 파싱 Lambda 답 `status = needs_ocr` · 입력 칸 `ocr`·`ocr_job_id`·`ocr_failed` | D-124 · D-125 |
| Q07 | clauses | `method = baseline` 쓰기 시작 · `clauses[].rules_reviewed`(Q06부터 문서 행 `reviewed_hash`가 있을 때) · 검토 사유 `baseline` · 파싱 요약 칸 `method` | D-126 |
| Q08 | Aurora · 레지스트리 · S3 · tool_outputs | `meta.clause_change` 행(테이블은 1차 생성) · 판 `status` `REVISED` · `EDITORIAL` · 속성 `revision_counts` · S3 `staging/change/` · `revision_chain`의 `change_class` · `summary` · `change_type` 6값 · `review.item.kind` `change_low_conf` · 유사도 짝 `SUPERSEDES` `props.sim` · 덧붙임: 컬럼 `meta.clause_change.from_key`(마이그레이션 `0040`) · `revision_counts.unclassified` · 모델 노드 `compare`(SSM `/rqa/models/compare`) · `summary.json` `fingerprints`·`revisions`·`n_changes`·`compare_missing`·`compare_stale` | D-048 · D-103 · D-127~D-129 |
| Q09 | manifest · 레지스트리 | `action = invalidate` · `trigger = reprocess` · `reason` · `version_id` · `force_reprocess` · `trust` 읽기 쓰기 시작 · `doc_status = invalid` 전환과 curated 삭제 · 무효화 뒤 다시 잇기·구간 닫기 · `result_code` `LOAD_HELD` · 속성 `notified_at` | D-042 · D-076 |
| Q09 | 검토 | `review.item.kind` `guardrails`(적재 `Guardrails G3`, `rqa-ingest-guard`) | — |
| Q10 | 그래프 | `kg.edge` 행 `ISSUED_BY` · `REPLACES` · `REFERENCES` · `ABOUT` · 판 → 판 `SUPERSEDES` · `kg.node` 라벨 `Agency` · `Topic` · `ExternalRef`(시점 없는 노드는 `valid_from = 0`) · `kg.judgement` 행 · `window_state` `conflict` · `same_date_review` · `REFERENCES` `props.dst_clause_key` · `review.item.kind` `about_rejected` | D-080 |
| Q10 | `sources.yaml` | 문서 행 선택 칸 `replaces`(고유 `doc_id` 배열)를 스키마에 넣음 → `sources` 1.2. P05 행에 적었지만 스키마에 없던 것을 따라잡음(이력 `contracts/examples/history/sources@1.1.*`) | D-045 · D-153 ② |
| Q10 | 값 목록 | `l3_status` 값 `human_verified` · `human_rejected`. `how`·간선 `source`의 값 `human`은 `08-graph.md`가 정본이다 | D-078 |
| Q10 | S3 · SSM | `kg/staging/` · `kg/proposals/` · `kg/judgement/` · `kg/export/run_id={run_id}/` · `kg/presence.json` 선택 키(`edges_draft` · `degree_max` 등) · SSM 키 `/rqa/models/kg_propose` · `kg_verify` | D-077 · D-019 |
| Q11 | tool_outputs · 도구 입력 | `search_clauses` 선택 입력 `query_translated` · 출력 `score_source = rerank` · `rerank_fallback` · `items[].dup_of` · `dup_members[]` · `match` · `applied_filter.agency_relaxed` → `search_clauses` 1.2 / `kb_metadata` 1.1 선택 `codes[]` · `dup_group` | D-082 · D-060 · D-132 |
| Q11 | KB · Aurora | 사이드카 `codes` · `dup_group`(이 둘만, D-075) · 컬럼 `meta.clause.codes text[]` + GIN 인덱스(D-060) | D-075 · D-060 |
| Q12 | sse_events | `stage.node = evaluate` · `question_type = impact` · `abort.reason` `token_budget` · `llm_calls` 쓰기 시작. `stage.node`에 값을 더하지 않는다 | D-053 · D-058 |
| Q12 | Aurora · ID · SSM | `rqa_logwriter`에 `review.item` INSERT GRANT 1건 · `run_id` 접두 `qa` · `review.item.kind` `impact` · `revision` · SSM `/rqa/models/evaluate` 읽기 시작(파라미터는 P06에 만들어 둠, `09-retrieval-agent.md` 모델 표) | D-053 |
| Q13 | tool_outputs · Gateway | 도구 7종과 `contracts/tool_outputs/` 스키마 7개 · `tools/gateway_tools.json` 10종 · Gateway 타깃 2개 · `rqa_role` claim · 오류 코드 `FORBIDDEN` · `BUDGET`을 도구에서 쓰기 시작 · `describe_graph` 출력 칸 `run_id` · `generated_at` · Runtime에서 readonly 시크릿 읽기를 뺀다(받은 12 #13) | D-102 |
| Q14 | sse_events | `cannot_answer_reason = guardrail` · `meta.as_of_source = memory` 쓰기 시작 | D-056 |
| Q15 | 웹 API · Aurora | 웹 API 12행(9.2절의 Q15분) · `collect_result.history`(API JSON) · `review.decision` 행 | D-063 · D-066 |
| Q15 | `contracts/` | 2차 웹 API 응답 스키마 `contracts/api/*.schema.json` 12개(각 1.0, 예시 `contracts/examples/api/`, 검사 `web/api/tests/test_web_contracts.py`): `collect_results` · `documents` · `clause_at` · `clause_diff` · `reviews` · `review_decision` · `revisions` · `eval_runs` · `eval_run` · `eval_compare` · `admin_models` · `admin_sources` | D-019 · D-171 |
| Q15 | 웹 API 응답 | 목록 공통 `items` · `next_cursor`(불투명 커서) · 검토 목록 선택 칸 `state` · `decision` · `payload` · `n_decisions` · 쿼리 `state`(`open`·`closed`·`all`) · 수집 결과 쿼리 `check=any` | D-169 |
| Q15 | Aurora · S3 | 적재가 수집 검토 줄(`staging/crawl/run_id=…/review.jsonl`)을 `review.item`에 넣기 시작(`run_id`는 수집 실행) · 적재 요약 `n_collect_review` · `collect_review_bad` | D-170 |
| Q16·Q17 | — | JSON 계약은 그대로. `app.eval_run` · `app.eval_item` 값, 지표, CI 잡만 더한다 | — |
| Q18 | S3 | 접두사 `export/{export_id}/…`(30일 만료, context `s3_export_expire_days`) | D-089 |
| Q18 | 웹 API | `POST /api/chat` 일일 상한(`web.daily_requests_per_sub`) 초과 시 429 `QUOTA_EXCEEDED_DAILY` 쓰기 시작 | D-057 · D-103 |
| Q19 | 웹 API · Aurora | `GET /api/admin/sources/date-rules`(패턴 승인 보기, reviewer+) · `POST /api/admin/sources/{site_code}/date-rules/decision` · 테이블 `app.pattern_decision` + `rqa_app` INSERT GRANT 1건 | D-090 · D-102 |
| Q19 | `contracts/` · Aurora | 응답 스키마 `contracts/api/admin_date_rules` · `admin_date_rules_decision`(1.0) · 마이그레이션 `0170`(테이블 + CHECK `decision` 3종 · `rule_hash` 16자 hex) | D-171 · D-172 |
| R01 | `sources.yaml` · Aurora · 웹 API | 칸 `discovery` · 테이블 `meta.source_candidate` · `PUT /api/admin/source-candidates/{id}` | — |
| R03 | S3 · Aurora | S3 Tables `crawl_history` · `parse_snapshot` · S3 `staging/athena/` · 적재 지문 `fingerprint`(저장 위치는 R03에서 정한다) | — |
| R04 | 레지스트리 | 호스트 상태 `HOST#{host}`/`STATE`에 재시도 시각 속성(이름은 R04에서 정한다) | — |
| R05 | Aurora | 개정 중요도 값의 칸(이름은 R05에서 정한다) | — |
| R07 | KB · 웹 API | KB `rqa-kb-compare` · `kb = compare` 실제 동작(API·웹 토글) | D-059 |
| R09·R10 | 그래프 | `kg.edge` 행 `EQUIVALENT_TO` · 실행별 되돌리기·정정 알림 | D-076 |
| R13 | manifest · S3 · 웹 API | `trigger = upload` · `trust = untrusted` 쓰기 시작 · S3 `upload/` · `POST /api/uploads` | — |
| R14·R15 | 웹 API | `PUT /api/admin/models/{node}`(허용 목록 검증. SSM만 바꾸고 다음 배포에서 `config/models.yaml` 값으로 돌아간다) · 웹의 `as_of` 직접 선택(요청 칸은 그대로) | D-066 · D-100 |
| R19 | 웹 API | 검토함에서 재수집·재적재 SF 시작(`states:StartExecution` 한정, 경로 이름은 R19에서 정한다) | D-091 |
| R02·R06·R08·R11·R12·R16~R18 · 실험 X | — | 받은 14 §1에 새 계약 이름이 없다. 새 계약(A2A 등)은 그 작업에서 정해 여기에 더한다. 실험 X는 계약을 바꾸지 않는다(설정·어댑터 하나만) | — |

## 11. 변경 절차

`AGENTS.md` 7절 · 받은 04 §0 · 받은 02 §6 · 받은 14 §0 · D-018.

| 종류 | 해당하는 것 | 절차 |
| --- | --- | --- |
| 덧붙이기(MINOR) | 선택 필드 · enum 값 추가 · 새 도구 · 새 API 경로 · 새 테이블 행·컬럼 · 새 스키마 파일 | 그 작업(P·Q·R) PR 하나에서 함께: 스키마(`x-schema-version` `1.x`) · 직전 버전 사본을 `contracts/examples/history/`에(하위 호환 검사기와 함께 처음 MINOR를 올리는 PR에서 만든다, D-103) · `contracts/examples/` 예 · `rqa_common.schemas`·`enums` · 테스트(`make contracts`) · 도구면 `tools/gateway_tools.json` · 이 문서 10.2절 한 줄 |
| 바꾸기(MAJOR) | 이름·타입·뜻 변경 · 필수 추가 · enum 값 삭제 · CSV 칸 순서·이름 · 경로·ID 꼴 | 코드를 쓰지 않고 멈춘다 → 사람에게 묻는다 → `DECISIONS-NEEDED.md`에 `DN-nn`(선택지·추천·이유) → 정해지면 `agent-docs/DECISIONS.md`에 D-번호 → 그 뒤 한 PR로 스키마(`2.0`)·예·모델·읽는 쪽·이 문서 |
| 문서와 코드가 다름 | 기준선·받은 문서와 코드가 어긋남 | 코드를 맞추지 말고 먼저 묻는다 |
| (확인 필요) 속성 | AWS 속성 이름처럼 확인하지 않은 값 | 추측하지 않는다. `TODO(확인 필요)` 주석 + 설정값으로 뺀다 |
| 동시 수정 | `contracts/` | 두 작업이 같은 스키마 파일을 동시에 고치지 않는다(받은 prompts/README §1, 추정) |
| 보고 | 모든 계약 변경 | PR 본문 "설계와 다르게 한 곳"에 적는다 |

## 12. 구현 순서

계약에는 구현 조각 ID가 따로 없다. 작업마다 이 문서에서 가져가는 것만 적는다(조각은 각 영역 문서).

| 작업 | 이 문서에서 가져가는 것 |
| --- | --- |
| P00 | 받은 04의 9종 스키마와 예(`schema_version` 패턴만 넓힘) · `ids.json` · `rqa_common`의 `schemas` · `enums` · `ids` · `envelope` · `errors` · `make contracts`(스키마 자체 검사 · 예 검사 · 모델 대조 4개). 하위 호환 검사기·자체 테스트 · `history/` · `x-schema-version`은 처음 MINOR를 올리는 PR에서(D-103) |
| P02 | `sources` · `raw_meta` 스키마 · manifest 쓰기(3.1절) · `pick_check_needed()`(D-102) |
| P03 | `rqa_common.collect_result`(4절 값 규칙 전부) · P02가 만든 `pick_check_needed()`에 날짜 코드만 |
| P04 | `clause_rules` 스키마 · blocks · clauses · report 쓰기(3.2절) |
| P05 | `kb_metadata` 스키마 · manifest 읽기와 `invalidate` 거절 · 센티널 값 · `doc_status` 값 규칙(D-099, 10.2절) |
| P06 | `query_plan` 스키마 · 도구 3종과 `tools/gateway_tools.json`(8.1·8.2절) · 봉투·오류(7.1·7.2절) · SSE(5절)와 `contracts/examples/sse/` · compose_output(6절) |
| P07 | 웹 API 6개와 헤더(9.1·9.3절) · 웹 계층 오류 표(7.3절) · 프런트 타입 생성 |
| P08 | 계약 변경 없음. 평가가 `rows_for_run()`·SSE `final`을 읽는다 |
| Q01~Q19 · R01~R19 | 10.2절의 그 작업 행 |

## 13. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-022 | 받은 04 목록 밖 스키마 | `sources` · `raw_meta` · `clause_rules` · `kb_metadata` · `query_plan` 5종을 `contracts/`에(MINOR 덧붙임). 골든셋 스키마는 `tests/golden/schema/` | 1.1 · 2 · 10 |
| D-026 | 계약 원천 · ID 전파 | 스키마 파일이 원천, 생성기 없이 대조 테스트 4개 · `query_id`와 `X-Query-Id` | 1.1 · 9 |
| D-027 | 계약 검사 범위 | `make contracts`가 하위 호환과 도구 입력 스키마까지. `schema_version` 패턴 `^1\.[0-9]+$`, 읽는 쪽은 `1.x` 전부 | 1.1 · 1.3 |
| D-030 · D-032 | 기관 필터 값 · 입력 칸 이름 | `source` 그대로 + 관할 묶음은 도구 코드 · 입력 `fetch` 값은 `fetch_route`라 부름 | 8.1 · 10.1 |
| D-035 | `date_snippet` 상한 · 비교용 속성 | 300자(코드포인트) 상수 하나 · `version_ord` · `LATEST` 속성 | 4 · 10.2 |
| D-038 | `check_needed` 여러 코드 | 한 값(우선순위) + 레지스트리 `check_codes` | 4 |
| D-039 | `parser_version` 문법 | `parse-{semver}` + 부품 마디 0개 이상 + `rules-{h8}`. Q06은 마디를 더하지 않는다 | 3.2 · 10 |
| D-042 · D-049 | 무효화·`reprocess`·`force_reprocess` | [2차] Q09. 1차에 `invalidate`가 오면 `LOAD_FAILED` · `force_reprocess`는 건너뛰기만 무시 | 3.1 · 10.2 |
| D-043 | 시작일 모름 센티널 | `10000101` = `"1000-01-01"` | 1.1 · 5.3 · 8.1 |
| D-045 | 폐지·대체 안내(B안) | `search_clauses.notices[]` · `sources.yaml` `replaces` · Regulation `props` | 8.2 · 10.2 |
| D-053 | `stage.node` · 에이전트 검토 등록 | 5값 유지(`review`는 이벤트 없음) · `rqa_logwriter` GRANT 1건 · `run_id` 접두 `qa` | 5.2 · 10 |
| D-054 | SSE `error.code` | 8종 유지 + 선택 칸 `detail` + 웹 계층 오류 → 8종 표 | 5 · 7.2 · 7.3 |
| D-055 | 현행 판 `valid_to` | 도구 출력·`final.citations`는 `"9999-12-31"`, DB·KB는 `99991231`. 카드는 "현행" | 1.1 · 5.3 · 8.1 |
| D-056 | `as_of` 출처 | `meta` 선택 칸 `as_of_source` 4값 | 5.2 |
| D-058 | `abort.reason` | 1차는 `time_limit`만 | 5.2 |
| D-059 | `kb = compare` | R07 전까지 `400 INVALID` | 8.2 · 8.3 · 9.1 |
| D-060 · D-062 | 코드 조회 칸 · 번역 질의 | `items[].match`(Q11) · Runtime 래퍼가 두 번 불러 RRF | 8.1 · 8.3 |
| D-061 | `QueryPlan` 선택 칸 | `sub_questions[].as_of`만 | 6 |
| D-063 · D-066 | `/api/clauses` · 모델 관리 | 1차 `?ver=`만, `?key=&as_of=`는 Q15 · 2차는 GET만, PUT은 R14 | 9.1 · 9.2 |
| D-065 | `/stop` 소유 확인 | Runtime 세션 헤더 값 `sha256(sub + ":" + session_id)` hex, 1차부터 | 9.1 · 9.3 |
| D-073 · D-089 | S3 접두사 덧붙임 | `review/same_label/…`(Q02) · `export/{export_id}/…` 30일(Q18) | 10.2 |
| D-074 | enum 값 추가 등급 | MINOR 덧붙임(장부에 올림). 읽는 쪽은 모르는 값에서 실패하지 않는다. `outline` · `parts_only`는 Q06 | 0 · 1.1 · 1.3 · 3.2 · 5.1 |
| D-075 | 사이드카 2차 추가 칸 | `codes` · `dup_group`만 | 10 |
| D-078 · D-080 | 그래프 값 덧붙임 | `l3_status` 2값 · 시점 없는 노드 `valid_from = 0` · `props.dst_clause_key` | 10.2 |
| D-082 | 중복 접기 | `search_clauses` 선택 칸 `items[].dup_members[]` | 8.3 |
| D-091 | 검토함 버튼 실행 | 새 작업 R19 | 9.2 · 10.2 |
| D-095 | 재검토에서 채운 세부 | `rqa_common.ids`와 `ids.json` · CSV 표기·수식 주입 방어 · `?ver=` 검증 · 웹 계층 오류 표 · 장부 16~19행 · 받은 04의 제안 표시 항목 확정 | 1.1 · 1.3 · 4 · 7.3 · 9.1 · 10.1 |
| D-099 | 폐지 문서의 판·조항(DN-14, 사람 결정) | 판·조항은 `final` + `valid_to = 폐지일`, `withdrawn`은 레지스트리 `DOC` · `LATEST`와 Regulation `props.lifecycle`에만. 폐지 전 시점 질의는 그 판으로 답하고 `notices[]`도 함께. 장부의 유일한 값 규칙 변경 행 | 0 · 8.2 · 10.1 · 10.2 |
| D-100 | 일과 뒤 `make pause` 기본(DN-71) | 모델 ID 정본은 `config/models.yaml`, SSM은 배포 때 만든다. R14 바꾸기는 다음 배포에서 돌아간다 | 9.2 · 10.2 |
| D-102 | 정합성 보정(재검토 2) | 오류 코드 표는 이 문서 7.2절이 정본 · 레지스트리 덧붙임 속성 · S3 경로 · manifest 칸 · `clause_key` 꼴 · `LATEST_INGEST.manifest_run_id` · `question_type`은 코드가 채움 · `search_clauses` 상한 · `describe_graph` `run_id` · `generated_at` · 7.3절 404·500·429 행 · date-rules GET | 2 · 3.1 · 5 · 6 · 7 · 8 · 9.2 · 10.2 |
| D-103 | 과도 정리 | 하위 호환 검사기 · `history/` · `x-schema-version`은 처음 MINOR를 올리는 PR에서 · `law_cfr`는 enum + 합성 픽스처만 · `app.feedback` 삭제(3차 후보) · `props.sim`은 Q08 · 일일 상한은 웹 `QUOTA_EXCEEDED_DAILY`(Q18) 하나 | 1.1 · 1.3 · 3.2 · 7.2 · 9.2 · 10.2 |

- 남은 사람 결정: 없음.

## 받은 설계와 다른 곳

도구·에이전트 동작에서 받은 09와 다른 곳(번역 질의 합치기 · 노드 구성 · Runtime 세션 헤더 · 2차의 `kb = compare`)은 `09-retrieval-agent.md`의 같은 표에 있다.

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| CSV 17·18칸 값 | 04 §5 · 06 §10-1: 평가 스크립트가 참조 목록으로 로컬에서 채움 | 항상 빈 값 | 받은 13 §1 · D-016 |
| `site_code` 꼴 | 12 #4: 옛 코드 꼴 | `PUB-{출처}-{nnn}` | 받은 13 §3 · D-016 |
| `blocks.src.adapter` | 04 §2 enum 4값 | `html`을 더한 5값을 `1.0`에 둔다 | 받은 12 #20 · 받은 판단 B11. 코드가 생기기 전이라 처음부터 넣는다 |
| Pydantic 모델 위치 | P00 본문: `rqa_common.models` | `rqa_common.schemas` | 받은 12 #9 |
| 매니페스트 작성자 | 03 §1: 수집 SF | 수집 finalize Lambda | 받은 12 #8 |
| `trigger = upload` 순서 | 04 §1: 2차에 실사용 | [3차] R13 | 받은 14 §1(업로드는 3차)이 04보다 우선 |
| 무효화·`reprocess` 순서 | 01 F4-06 · 03 §2.3 · 04 §1: 1차 | [2차] Q09. 1차에 `invalidate`가 오면 `LOAD_FAILED` | 받은 07 §18 · 06 §3-1 · P05 · P10이 2차(D-042) |
| 계약 변경 절차 | prompts/README §6: 사람이 `04_contracts.md`를 먼저 고친 뒤 이어 감 | 받은 문서는 고치지 않는다. `DECISIONS-NEEDED.md` → D-번호 → `contracts/`와 이 문서 | D-016 · `AGENTS.md` 7절 |
| 범위·순서 표기 | 02 §6 초안: "지금 범위는 1차", 날짜가 붙은 확인 | 1차 + 2차 전부(만드는 순서), 확인은 해당 작업 단계에서 | 받은 13 §1·§4 |
| 폴더·검사 | P00: `aidlc-docs/` 폴더, PR 검사 워크플로 새로 만듦, 브랜치 `p00-kickoff` | 산출물 폴더 없음(기준선이 정본, D-105) · CI `policy`·`pr-rules`가 이미 있고 P00은 `ci.yml`에 잡만 더함 · 브랜치 `feat/p00-kickoff` | `inputs/README.md` 2절 · D-017 · D-025 |
| 2차 모델 바꾸기 | 10 §9: 2차 `GET·PUT /api/admin/models` | 2차는 GET만, PUT은 [3차] R14 | 받은 판단 B18 · 받은 14 §1 R14가 10보다 우선(D-066) |
| `schema_version` 정의 | 04 전 스키마: `{"const": "1.0"}` | 패턴 `^1\.[0-9]+$`, 파일별 현재 버전은 `x-schema-version` | `const`로는 `1.1` 파일이 옛 스키마에서, 옛 파일이 새 스키마에서 떨어진다. 불변 경로 `parsed/`에는 옛 버전 파일이 계속 남는다(D-027) |
| `schema_version` 필수 범위 | 04 §10 문장: "모든 스키마 필수" | 스키마 본문대로 manifest · blocks · clauses · report 4종만 필수 | 본문(필수 목록)이 정본이다 |
| 스키마 생성 스크립트 | 04 §0: 생성 스크립트 `contracts/gen.py`가 enum 목록을 같이 쓴다 | 스키마 파일이 원천, 생성기 없이 대조 테스트 4개 | 원천이 둘이 되지 않게(D-026) |
| 하위 호환·도구 입력 검사 | `make contracts`는 스키마·예·모델 일치만 본다. 도구는 출력만 `contracts/tool_outputs/`에 있다 | 옛 예 통과 · 필수·enum 삭제 검사(처음 MINOR를 올리는 PR부터, D-103) · `tools/gateway_tools.json` 입력 스키마 검사(P06부터) | MAJOR 변경과 도구 이름·인자 고정(10.1절 8행)을 기계로 지킨다(D-027). 바뀔 것이 없는 P00에는 만들지 않는다(D-103) |
| 목록 밖 스키마 | 04 목록 9종. 06·09가 "04에 추가 요청"으로만 적음 | 5종을 `contracts/`에 MINOR 덧붙임 | 검사 없는 파일이 계약 경로에 끼지 않게(D-022) |
| enum 값 추가 | 04 §0: enum 값 삭제만 MAJOR(추가는 답 없음). 07의 `outline` · `parts_only`가 `clauses.method`에 없음 | 추가는 MINOR, 읽는 쪽은 모르는 값에서 실패하지 않는다. 두 값은 Q06에서 덧붙임 | D-074 |
| `check_needed` 여러 코드 | 04 §5는 enum 한 값 · 06 §10-1은 `;`로 잇기 · 06 §9-1은 목록 | 한 값(우선순위) + 레지스트리 `check_codes` | 받은 04 enum을 지킨다(D-038) |
| `is_current` 식 | `LATEST`가 가리키는 판 + `final` + `valid_to = 99991231` | 가리키는 판이 `final`이고 `valid_from ≤ 오늘(KST) < valid_to` | 시행 전에 미리 받은 판이 현행으로 나오지 않게(D-095) |
| 레지스트리 `FAILED` → CSV `ERROR` | 04 §5 메모 | 대응을 두지 않는다. 받기 실패는 처음부터 `row_status = ERROR` | 판 항목 `FAILED`는 파싱 실패라 결과 행과 무관하다(D-095) |
| CSV 값 표기 | boolean 표기 · 판 없는 행 · 수식 주입에 대한 규칙 없음 | 4절 규칙 표 | 엑셀로 여는 파일이다(D-095) |
| SSE `error.code` | 04 §6·02 §4.3은 8종 · 10 §3-3은 웹 계층 코드 6종(`UNAUTHORIZED` · `RUNTIME_UNAVAILABLE` · `RUNTIME_REJECTED` · `THROTTLED` · `STREAM_CLOSED` · `INTERNAL`)을 더 씀 | 8종 유지. 웹 계층 사유는 7.3절 표로 옮기고 `detail`에 싣는다 | 오류 코드 고정(10.1절 9행, D-054) |
| 현행 판 `valid_to` | 04 §6·§9.1은 string · 09 §4는 citations에서 `99991231` → null + "현행" | 문자열 `"9999-12-31"`, "현행" 표시는 화면 | 계약 칸 타입을 바꾸지 않는다(D-055) |
| 시작일 모름 판 | 값 없음 | 센티널 `"1000-01-01"` | 필수 칸 `valid_from`을 비우지 않는다(D-043) |
| 이어 읽기 | 04 §9.1: `next_offset` 출력만 있고 입력이 없음 | 3종에 선택 입력 `offset` | 이어 읽을 길이 없다 |
| `GET /api/clauses` | 10 §2: 1차 구현은 선택 | 1차에 `?ver=`로 구현 | 인용 카드의 원문 보기에 쓴다(D-063) |
| Guardrails G3 작업 | P10이 작업 번호를 밝히지 않음 | Q09(Guardrails G1·G2는 Q14) | `14-delivery-plan.md` |
| 폐지 문서 판·조항의 `doc_status` | 07 §2·§18: 폐지는 `withdrawn`(판·조항·KB에도) | 판·조항은 `final` + `valid_to = 폐지일`, `withdrawn`은 레지스트리 `DOC` · `LATEST`와 Regulation `props.lifecycle`에만 | 폐지 전 시점 질의에 그 판으로 답한다. 사람이 정한 값 규칙 변경(D-099, 10.2절) |
| `question_type` 채우는 쪽 | 04 §7: compose 모델이 채우는 칸 | 코드가 채운다. 모델 출력 스키마는 이 칸을 뺀 부분집합 | `09-retrieval-agent.md` 정본(D-102) |
| 하루 요청 상한 | 09 §2-4 · §11-1: 도구의 `budget_guard`가 `QUOTA_EXCEEDED_DAILY`를 씀(2차) | 웹 `POST /api/chat`만(Q18, `web.daily_requests_per_sub`). 도구는 쓰지 않는다. 코드 값은 8종에 그대로 | 상한을 한 곳에(D-103) |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| `jsonschema` 검사기가 최상위 `x-schema-version`(모르는 키워드)을 무시하는지 | 처음 MINOR를 올리는 PR(D-103) | 설치한 버전으로 스키마 자체 검사 1회. 거부하면 `$comment`로 옮긴다 |
| `json-schema-to-typescript`가 draft 2020-12 스키마에서 타입을 만드는지 | P07 | 9종으로 생성 1회. 안 되면 필요한 타입만 손으로 쓰고 대조 테스트를 둔다 |
| Gateway 도구 이름 구분자 `___` · Cedar action 꼴 · `rqa_role` claim | Q13 | 정책 엔진으로 문법을 검증한다. 허용·거부 시험은 사람이 배포한 뒤(H-42) |
| OAC 뒤 POST의 `X-Auth-Token` · `x-amz-content-sha256` 동작, Runtime 호출 URL·헤더 이름, JWT 인바운드 | P06·P07 배포 뒤 | CloudFront 경유 POST·SSE 왕복 1회. 에이전트는 AWS를 호출하지 않는다(H-34 · H-35) |
| Runtime 세션 헤더가 64자 hex 값을 받는지(길이·문자 제한) | P06 배포 뒤 | 호출 1회. 안 되면 길이를 줄이는 설정값을 둔다(33자 이상은 유지, H-34) |
| MCP 서버 클래스(`FastMCP` 또는 SDK 2.x의 `MCPServer`) | Q13 | `mcp` 버전을 고정한 뒤 import 경로를 확인한다(받은 12 #16, 받은 문서 기준) |
| CSV가 엑셀에서 한글·날짜·앞 `'`로 깨지지 않고 열리는지 | P07 배포 뒤 | 내려받아 1회 연다(H-35) |

- 이 세션에서 확인한 것: `config/targets_public.csv`의 머리 행이 10.1절 18행의 11칸과 같다. 받은 04의 스키마 본문 11곳이 `schema_version`을 `{"const": "1.0"}`으로 정의한다.

## 수용 기준

- [ ] [1차] P00: `contracts/`에 9종 스키마(`tool_outputs/` 3개 포함)와 예 JSON, `examples/ids.json`이 있고 `make contracts`가 통과한다(스키마 자체 검사 · 예 검사 · 모델 대조 4개).
- [ ] [1차] P00: 스키마의 이름·필수 필드·enum 값이 3~8절과 글자까지 같다(PR 리뷰 + 테스트). `schema_version`은 패턴 `^1\.[0-9]+$`이고 `"1.0"`·`"1.1"` 예가 둘 다 통과한다.
- [ ] [1차] P00: 모르는 필드·모르는 enum 값을 넣은 예가 읽기에서 통과한다.
- [ ] [1차] P00: `rqa_common.ids`가 `contracts/examples/ids.json`의 통과·거부 예를 전부 맞힌다.
- [ ] [1차] P02: 매니페스트가 `manifest.schema.json`을 통과하고 `NEW` · `CHANGED` + `kind = regulation`만 담는다. `sources.yaml`과 `.meta.json`이 각자의 스키마를 통과한다.
- [ ] [1차] P03·P07: 결과 CSV 머리 행이 4절 18칸의 순서·이름과 같고 UTF-8 BOM이 있으며 13·14·17·18칸이 빈 값이다. `check_needed`는 한 값이다.
- [ ] [1차] P03: `=` · `+` · `-` · `@`로 시작하는 string 칸 값 앞에 `'`가 붙고, 판이 없는 행은 `is_current`가 `false`이며 날짜 칸이 비어 있다.
- [ ] [1차] P04: `blocks.json` · `clauses.json` · `report.json`이 스키마를 통과하고 `clause_rules.yaml`이 `clause_rules.schema.json`을 통과한다.
- [ ] [1차] P05: 사이드카가 `kb_metadata.schema.json`을 통과한다. 1차 매니페스트에 `action: invalidate`가 있으면 적재가 `LOAD_FAILED`로 끝난다. 폐지 문서의 판·조항 사이드카는 `doc_status = final`이고 `valid_to`가 폐지일이다(D-099).
- [ ] [1차] P06: 도구 3개가 봉투 형식으로 정상 1회·0건 1회(`not_confirmed = true`) 응답하고, `offset`으로 이어 읽기가 된다. 현행 판의 `valid_to`가 `"9999-12-31"`이다.
- [ ] [1차] P06: SSE 순서가 `stage`(`query`, `start`) → `meta` → `stage`… → `final`이고 `meta` · `final`은 각각 1번뿐이다. `meta`에 `as_of_source`가 있고 `contracts/examples/sse/`의 다섯 경우가 테스트로 재현된다.
- [ ] [1차] P06·P07: `error.code`가 8종 밖의 값을 쓰지 않는다. 7.3절의 상황마다 코드·`retryable`·`detail`이 표와 같다(단위 테스트).
- [ ] [1차] P07: API 6개가 9.1절 경로와 같고 `/api/docs`가 뜬다. `kb = compare`는 `400 INVALID`, 틀린 `?ver=`는 `400 INVALID`다. `/api/chat` 응답에 `X-Query-Id`가 있다.
- [ ] [2차] 처음 MINOR를 올리는 PR: 하위 호환 검사기가 일부러 어긴 픽스처(필수 추가 · enum 값 삭제)에서 실패하고, 스키마에 `x-schema-version`과 `contracts/examples/history/`가 생긴다(D-103).
- [ ] [2차] Q 작업마다: 스키마 변경이 선택 필드·enum 값 추가뿐이고 그 파일의 버전이 `1.x`이며, `contracts/examples/history/`의 옛 예가 새 스키마를 통과한다.
- [ ] [2차] Q01: 13·14칸이 채워져도 18칸의 순서·이름이 그대로다.
- [ ] [2차] Q13: 도구 10종의 이름이 8절과 같고 Gateway 도구 이름이 `rqa-tools-search___search_clauses` 꼴이며, 1차 3종의 인자·필수 칸이 그대로다.
- [ ] [2차] Q15: 2차 API가 9.2절 경로와 같고(`/api/feedback` 없음) 1차 6개가 그대로다.
- [ ] [2차] Q18: 일일 상한을 넘은 `POST /api/chat`이 `429 QUOTA_EXCEEDED_DAILY`이고 도구는 이 코드를 쓰지 않는다.
- [ ] [3차] R 작업마다: 10.1절의 행이 그대로이고 더한 것이 10.2절에 한 줄씩 있다.
- [ ] 항상: 계약을 바꾼(MAJOR) PR에는 D-번호가 있고 그 결과가 13절 표에 있다.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
