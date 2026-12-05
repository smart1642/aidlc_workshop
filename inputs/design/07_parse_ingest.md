# 07 파싱·적재 (parse · ingest) — 요소별 설계

한 줄 목적: 매니페스트로 들어온 판을 조항(`clauses.json`)으로 나누고, Aurora(`meta.clause`·그래프)·`curated/kb/`·Bedrock KB에 한 번에 싣는다.

| 이 문서로 정하는 것 | 정하지 않는 것 (정본) |
|---|---|
| 형식 우선순위·어댑터, 공통 블록 → 조항 분할 규칙, `clause_key` 문법, `clauses.json`·`report.json` 내용, 품질 검사, 파서 버전, 적재 SF `rqa-ingest`(1차 단순형·2차), Glue 작업 명세, curated 파일·`.metadata.json`, KB 구성, 유효 구간 계산, 적재 게이트·스모크, 무효화 | 테이블 DDL(03), JSON 스키마 본문 `blocks`·`clauses`·`manifest`(04), CDK·IAM(05), 그래프 노드·간선 규칙(08), 검색 도구(09), 파싱 골든셋 형식·CI(11) |

- 관련 결정: 적재-R4·R7~R19, 검색-R2·R6, 그래프-R5, 수집-R5·R6, 운영-R16.
- 먼저 읽을 문서: `_brief.md` 3·4절 → `06_collect.md` §4·§8 → `03_data_model.md` → 이 문서 → `08_graph.md`.
- 표기: `(확인)` 원문에 있음, `(제안)` 이 문서가 정함, `(확인 필요)`, 숫자는 `시작값(추정)`.

---

## 0. 한눈에

```
[1차] rqa-ingest: 매니페스트 검사·잠금 → Map A(판마다 파싱: 어댑터 → blocks → 분할 → clauses·report)
      → Glue rqa-load(판 확정·유효 구간·meta.clause·그래프 3종·curated) → KB 수집 1회 → 마무리(잠금 해제)
[2차] + 스캔 쪽 Textract · Guardrails G3 · Map B(조항 비교·clause_change·LLM 분류)
      · Glue 3종(kg-propose · abox-load · curated-build) · 적재 게이트 전부 · 개정 알림 SNS · 무효화
      · 표 규칙 전부 · 일반 규칙 대체 경로 · 파싱 골든셋 CI(11)
[3차] S3 Tables parse_snapshot · 비교 KB(S3 Vectors) · 파서 비교 실습
```

---

# 1차 절

## 1. 형식 우선순위와 어댑터 [1차] (적재-R8)

| 순위 | 형식 | 어댑터 | 1차 | 메모 |
|---|---|---|---|---|
| ① | 국가법령 API XML(법령·행정규칙) | `api_xml` | O | 식약처 고시 기본 경로. 조문·항·호·목 요소 그대로 |
| — | eCFR XML | `api_xml` | O | Part·Section 요소 그대로 |
| ② | 게시판 HWPX | `kordoc` | O | 자동 번호(1. → 가. → 1))를 글자로. XML 직접 파싱 안 함 |
| ③ | 게시판·기관 PDF | `kordoc` 기본, `pdfplumber` 보조 | O | pdfplumber는 쪽별 글자 수(스캔 판정)와 kordoc 실패 시 대체 |
| ④ | HWP5 | `kordoc` | O | 품질 미달이면 검토 |
| — | HTML 웹 문서 | `html` (제안) | O | h1~h4 → heading, p·li → paragraph, table → table |
| — | 스캔 쪽 | `textract` | 2차 | 1차는 `needs_ocr` 판을 검토로 보내고 텍스트 쪽만 파싱 |

- 문서마다 `formats`의 가장 앞선 형식 1개만 판(나머지는 첨부). 앞 판과 형식이 바뀌면 검토(`format_changed`), 흐름은 계속(확인).
- 쓰지 않는 것: LibreOffice, PyMuPDF(AGPL). 의존성 라이선스 표를 `docs/licenses.md`에 둔다(확인).
- kordoc는 파싱 Lambda 컨테이너에 Node 20+와 함께 넣고 kordoc Python SDK로 부른다(확인).

### 1-1. 공통 블록 `blocks.json` (정본 `contracts/blocks.schema.json`)

```json
{"block_id":"b0123","type":"heading","text":"제12조(제조관리)","level":2,
 "number_label":"제12조","page":4,"table":null,"src":{"adapter":"kordoc","ref":"outline[3]"}}
```

| 칸 | 값 |
|---|---|
| `type` | `heading`·`paragraph`·`list_item`·`table`·`caption`·`header_footer` |
| `level` | kordoc outline · XML 요소 깊이 · (2차) Textract LAYOUT |
| `number_label` | 분할 규칙이 읽는 번호(`제12조`, `5.21`, `(a)`, `가.`) |
| `table` | 병합 셀을 살린 HTML(`rowspan`·`colspan`) |
| 검사 | 어댑터 직후 스키마 검사 ①. 실패 = 판 실패 → 검토 `parse_below` |

## 2. 파싱 Lambda `rqa-parse-lambda` [1차]

| 항목 | 내용 |
|---|---|
| 실행 | 컨테이너(Python 3.12 + Node 20 + kordoc, ARM64), 판 1개 = 호출 1번, 메모리 3,008MB·제한 900초·`/tmp` 4GB 시작값(추정) |
| 입력 | 매니페스트 항목 1개 + `run_id` |
| 읽기 | `raw/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json`, `sources.yaml`(번들), `clause_rules.yaml`(번들) |
| 쓰기 | `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/{blocks,clauses,report}.json`(불변, 있으면 건너뜀) + 검토 줄 `staging/review/run_id={ingest_run_id}/{doc_id}.jsonl`. 판 요약은 **반환값**으로 SF에 돌려주고, SF가 `staging/parse/run_id={ingest_run_id}/results.json`에 모아 쓴다(03 §1: 쓰는 주체 = 적재 SF, 05 §5.1: 파싱 역할에 `staging/parse/*` 쓰기 없음) |
| 하지 않는 것 | Aurora 쓰기(검토 줄은 Glue가 넣음), `.metadata.json` 만들기, 레지스트리 쓰기(1차는 Glue가 함, 제안) |

순서:

| # | 단계 | 규칙 |
|---|---|---|
| 1 | 이미 있음 | 같은 `parsed/…/{parser_version}/report.json`이 있으면 읽어서 요약만 다시 만듦(재실행 안전) |
| 2 | 어댑터 | §1 → `blocks.json` → 스키마 검사 ① |
| 3 | 머리글 | 여러 쪽 위·아래에 반복되는 줄(제안: 3쪽 이상, 같은 위치 ±1줄, 숫자는 `#`로 바꿔 비교) + `parse.header_patterns`·`footer_patterns` → `header_footer` |
| 4 | 분할 | §3 규칙 → 조항 목록 |
| 5 | `clause_key` | §4 문법 |
| 6 | 판 확정 | 본문 앞 6,000자로 `rqa_common.dates.identify_dates` 다시 호출(06 §9) → `version_id`·`version_basis`·`published_at`·`effective_at` 확정. 부칙 "다만" → 조항별 `effective_override` |
| 7 | 검사 | §6 품질 검사 → `report.json`, 스키마 검사 ② |
| 8 | 요약(반환) | `{doc_id, source, file_sha, version_id, version_basis, version_label, published_at, effective_at, doc_status, parsed_prefix, parser_version, clause_count, status: ok|review|failed, review_kinds[]}` |

- 오류는 SF Catch → 요약 `status: failed` + 검토 줄(`parse_below`). 레지스트리 반영은 Glue가 한다.
- `doc_status`: FDA 초안 가이던스 등 `draft`, 나머지 `final`. 폐지는 API 폐지일자로 `withdrawn`(06 §4-2).

## 3. 조항 분할 규칙 [1차]

조항 하나 = 비교·인용의 최소 단위. 블록의 `number_label`·`level`을 읽는다. 출처 행 `parse.method`로 고른다.

| method | 출처 | 구조 단위 | 조항 경계 | 조항 단위(제안) | `section_path` 예 |
|---|---|---|---|---|---|
| `law_kr` | LAW, MFDS(API) | 제n조 → 항 → 호 → 목 | API XML 조문 요소 | **조**(항·호·목은 본문 안, 조각은 curated에서 나눔) | `약사법 › 제38조` |
| `law_cfr` | FDA 21 CFR | Part → § → (a)(1)(i) | eCFR Section 요소, 문단 접두 `(a)` | **§ 아래 첫 단계 문단 `(a)`**. 문단 없는 §는 § 통째 | `Part 211 › Subpart F › §211.100 › (a)` |
| `numbered` | WHO, EMA, MFDS 게시판 파일, ICH | Annex·Chapter → Section → 번호 문단 | 제목 `Annex n`·`Chapter n`, 번호 문단(`1.`, `1.1`, `5.21`), 한국 번호 기호 순서 `1. > 가. > 1) > 가)` | 가장 깊은 번호 문단(본문을 가진 것) | `Chapter 5 › Production › 5.21` · `3. › 가. › 1)` |
| `whole` | 규칙 없는 문서 | — | 없음 | 문서 전체 1조항(`h.1`) | — |

공통 규칙 (1차):

| 규칙 | 내용 |
|---|---|
| 머리글 | `header_footer` 블록은 건너뜀 |
| 번호 없는 문단 | EMA Principle 등 → 번호 `0`(확인) |
| 가지·삭제 조문 | `제38조의2`, "삭제" 조문은 키 유지. "삭제" 조문은 KB에 안 넣음 |
| 같은 번호 | 위치로 구분: 본문 `제1조` / `부칙/제1조` |
| 부칙·별표 | 별도 조항(`부칙/제1조`, `별표1`) |
| 조항 안의 표 | 그 조항 본문에(`tables[]`에 표 HTML 문자열 — 04 §3, 본문에는 자리표 `[표 n]`) |
| 별표서식(빈 양식) | 첨부 + 제목 항목 1개 |
| 그림 | 캡션만 |
| 부칙 시행일 | "다만, 제n조의 개정규정은 …부터 시행" → 그 조항 `effective_override`. 해석 실패 → 그 판 검토(`effective_parse_fail`). 1차는 한국 출처만(확인) |
| 번호절 경계(PDF) | "다음 번호"로 가장 길게 이어지는 번호 사슬만 절로. "2 hours"·날짜·References 뒤 번호는 제외. Annex·Part·별표 줄에서 번호 다시 시작(적재-R18, 1차에 넣음 — 제안: 영문 PDF 분할 품질에 필수) |

- 2차로 미루는 것: `outline`(FDA 가이던스 I. > A. > 1.), `parts_only`, `table_rows`, `webpage`(칸 이름: 값), 일반 규칙 대체 경로(§15).

## 4. `clause_key` 정규화 문법 [1차] (적재-R7, `config/clause_rules.yaml`)

```
clause_key   = source "/" doc_id "/" loc
source       = 출처 코드 (LAW · MFDS · FDA · EMA · WHO · ICH · EC · 기타 출처 코드)
doc_id       = 레지스트리 doc_id 그대로(03 §6)       ; 영문·숫자·'-', '/'·'@'·공백 금지
loc          = [ns "/"] num
ns           = "부칙" | "별표" digit+ | "Annex" digit+   ; 위치 구분 마디
num          = 출처별 번호 (아래 표)
clause_ver_id = clause_key "@" version_id               ; version_id = YYYY-MM-DD[.rN]
```

| method | `num` 꼴 | 예 (`clause_key`) |
|---|---|---|
| `law_kr` | `제{n}조[의{m}]` | `LAW/PHARM-AFFAIRS-ACT/제38조의2` · `MFDS/MFDS-GMP-REG/제12조의2` · `MFDS/MFDS-GMP-REG/부칙/제1조` · `MFDS/MFDS-GMP-REG/별표1` |
| `law_cfr` | `{part}.{section}[({a})]` | `FDA/21CFR211/211.100(a)` |
| `numbered` 영문 | 점 번호 그대로 | `EMA/GMP-P1-Ch5/5.18` · `WHO/TRS1033-A2/Annex2/1.3` (둘째 마디는 그 문서의 `doc_id`) |
| `numbered` 한국 | 기호를 `.`로 이음 | `MFDS/MFDS-GMP-GUIDE/3.가.1)` (doc_id 예는 가상) |
| 표 행(2차) | `r.{표}.{행}` | `…/별표1/r.1.3` |
| 번호 없음 | `h.{순번}` | `…/h.4` |

정규화(`clause_rules.yaml`): `12조` → `제12조`, 전각·반각 통일(NFKC), 공백 제거, `제 12 조` → `제12조`, `§ 211.68` → `211.68`, 로마자·대문자 표지 그대로. 파일 이름에 못 쓰는 문자는 curated 파일 이름에서만 바꾼다(§9).

- 둘째 마디는 `doc_id`(03 §6 결정 따름). 원문·브리프 예 `MFDS/GMP고시/제12조의2`의 `GMP고시`는 쓰지 않는다.
- 원문끼리 어긋남: 적재-R18 표의 점 문법(`211.68.b.1`, `A15.4.32`, 조.항.호.목)과 브리프·조항 JSON 예(`211.100(a)`, `제12조의2`)가 다르다. 이 문서는 **브리프 예 꼴**을 따른다(제안, `DECISIONS_FOR_DONGRYUL.md`·`12_rulings.md`).
- `text_sha` = `"sha256:" + hex(sha256(정규화 본문))`. ID에서는 뺀다(파서 수정으로 ID가 흔들리지 않게).

## 5. `clauses.json`·`report.json` [1차]

### 5-1. `clauses.json` (정본 `contracts/clauses.schema.json`, 04 §3)

파일은 객체 `{schema_version: "1.0", source, doc_id, version_id, file_sha, parser_version, method, clauses: [...]}`. 조항 한 항목 예:

```json
{"clause_key":"FDA/21CFR211/211.100(a)","clause_ver_id":"FDA/21CFR211/211.100(a)@2026-03-01",
 "source":"FDA","doc_id":"21CFR211","version_id":"2026-03-01","version_basis":"effective",
 "published_at":"2025-12-15","effective_at":"2026-03-01","effective_override":null,
 "section_path":["Part 211","Subpart F","§211.100","(a)"],"number":"211.100(a)",
 "text":"There shall be written procedures for production ...","text_sha":"sha256:9f2c1a7e…",
 "tables":[],"lang":"en","page":null,"file_sha":"4be0…",
 "parser_version":"parse-0.4.0+kordoc-4.25.0+pdfplumber-0.11.4+rules-1a2b3c4d","is_deleted":false}
```

- `text`는 표를 뺀 본문 + 자리표 `[표 n]`, `tables[]`는 표 HTML 문자열(병합 셀 유지).
- 조항 제목(예 "제12조(제조관리)"의 괄호 안)은 `section_path` 마지막 마디에 넣는다(제안 — 별도 칸 없음).

### 5-2. `report.json` (정본 `contracts/report.schema.json`, 04 §4)

```json
{"schema_version":"1.0","doc_id":"MFDS-GMP-REG","version_id":"2024-08-01","parser_version":"…","method":"law_kr",
 "clause_count":57,"expected_clauses":57,
 "numbering":{"skipped":0,"duplicated":0},"empty_clauses":0,
 "coverage":{"pages_low":[],"missing":0,"moved":0,"known":0},
 "length":{"median_tokens":410,"p95_tokens":1300,"pieces":61},
 "tables":{"count":4,"merged":2,"row_col_mismatch":0},
 "scan_pages":[],"schema_ok":{"blocks":true,"clauses":true},
 "verdict":"ok","review_kinds":[]}
```

## 6. 품질 검사 [1차] (적재-R14·R18)

| 검사 | 방법 | 기준 시작값(추정) | 미달이면 |
|---|---|---|---|
| 조항 수 | `clause_count` vs `expected_clauses` | ±10% 안 | 검토 `parse_below`(싣기는 함) |
| 조항 수 급감 | 기대의 절반 미만 또는 0 | — | 검토 `rules_mismatch`, 1차는 그대로 싣지 않음(2차: 일반 규칙 재파싱 §15) |
| 번호 연속성 | 건너뜀·중복 번호 | 0건 | 검토 |
| 빈 조항 | 본문 0자 | 0건 | 검토 |
| 긴 조항 | 조각 상한(§9-2) 넘는 비율 | 기록만 | — |
| 누락(coverage) | 쪽마다 원문 단어(반복 횟수까지)가 그 쪽을 덮는 조항에 들어갔는지(순서 안 봄) | `missing = 0` | 검토 `parse_below` |
| 표 | 행·열 불일치 표 수 | 0 | 검토 `table_mismatch` |
| 스캔 쪽 | pdfplumber 쪽별 글자 수 < 기준 | — | 1차: 검토 `parse_below`(reason `scan_pages`), 그 쪽 제외. `ocr_low_conf`는 2차 |
| 스키마 | blocks ①·clauses ② | 통과 | 판 실패 |

- 누락 검사의 `known`은 `parse.known_gaps`(의도한 제외)로 셈.
- 검토 `kind` 이름은 03 §3.6 표가 정본(1차: `parse_below`·`rules_mismatch`·`format_changed`·`table_mismatch`·`effective_parse_fail`·`collection_basis`·`tbox_violation`·`window_conflict`).

## 7. 파서 버전 고정 [1차]

- `parser_version = "parse-{패키지 버전}+kordoc-{v}+pdfplumber-{v}+rules-{h8}"`. `h8` = `clause_rules.yaml` + 해당 출처 `parse` 블록의 sha256 앞 8자(제안). 2차에 `+textractor-{v}`를 더한다.
- 의존성은 `ingest/parse/requirements.lock`·`package-lock.json`으로 정확한 버전 고정. kordoc 버전은 12/7 RIE 스모크 때 고정하고 현장에서 안 바꾼다.
- 같은 파일·같은 `parser_version`이면 다시 파싱하지 않는다. 쓸 결과는 레지스트리 `parsed_prefix`가 가리킨다(적재-R12).

## 8. 적재 SF `rqa-ingest` — 1차 단순형 [1차]

### 8-1. 입력·실행 ID

```json
{"manifest_key":"manifests/collect-2026-12-07-1.json"}
```
- 적재 실행 ID `ingest_run_id = ingest-YYYY-MM-DD[-n]`(03 §6) = SF 실행 이름. 매니페스트의 `run_id`(수집 실행)는 `manifest_run_id`로 따로 들고 다닌다.
- `staging/parse/`·`staging/review/`·`staging/load/`의 `run_id=`는 **적재 실행 ID**다.

### 8-2. 상태 정의

| # | 상태 | 종류 | 입력 → 출력 | Retry | Catch |
|---|---|---|---|---|---|
| 1 | `ValidateManifest` | Task Lambda `rqa-manifest-lambda` | 매니페스트 읽기 → `manifest.schema.json` 검사 → `kind = regulation`만 남김 → `{manifest_run_id, target_account, items[], n}` | 2회 | 실패 → `Fail`(`LOAD_FAILED`) |
| 2 | `CheckAccount` | Task `aws-sdk:sts:getCallerIdentity` → Choice(`Account == target_account`, 매니페스트에 값이 있을 때) | — | 0회 | 다르면 `Fail`(`LOAD_FAILED`, 적재-R19) |
| 3 | `AcquireLock` | DynamoDB PutItem(SDK) `PK=LOCK#INGEST, SK=LOCK`, 조건 `attribute_not_exists(PK) OR expires_at < :now`, `expires_at = now + 2h`, `run_id` | — | 0회 | 조건 실패 → `Fail`(`LOCKED`) |
| 4 | `MapA` | Map(inline, MaxConcurrency 5) → Task `rqa-parse-lambda` | 항목 → 판 요약(§2 8번) | 2회, 지수 백오프 | `States.ALL` → Pass `{status: failed, doc_id, file_sha}` |
| 5 | `WriteMapAResults` | Task `aws-sdk:s3:putObject` → `staging/parse/run_id={ingest_run_id}/results.json`(Body = `States.JsonToString($.mapA)`) | — | 2회 | → `ReleaseLock` → `Fail` |
| 6 | `Load` | Glue `startJobRun.sync` `rqa-load` | `--run_id {ingest_run_id} --manifest_key …` → `staging/load/run_id=…/summary.json` | 1회 | → `ReleaseLock` → `Fail`(`LOAD_FAILED`) |
| 7 | `HasKbChanges` | Task `aws-sdk:s3:getObject`(summary) → Choice: `kb_changed > 0` → 8, 아니면 10 | — | — | — |
| 8 | `StartIngestion` | `aws-sdk:bedrockagent:startIngestionJob`(KB 메인, 데이터 소스 1개) | → `ingestionJobId` | `ConflictException` 3회 60초 | → `ReleaseLock` → `Fail` |
| 9 | `WaitIngestion` | Wait 30초 → `getIngestionJob` → Choice(`COMPLETE` → 10, `FAILED`·`STOPPED` → 실패, 그 밖 → Wait) | — | — | 실패 → `ReleaseLock` → `Fail`(`LOAD_FAILED`) |
| 10 | `MarkIngested` | Map(inline, 성공 항목, MaxConcurrency 10) → DynamoDB `UpdateItem`(SDK) 판 항목 `ingested_at = $$.State.EnteredTime` | — | 2회 | 실패는 로그만(다음 실행이 다시 표시) |
| 11 | `ReleaseLock` | DynamoDB DeleteItem `LOCK#INGEST`(조건 `run_id = :me`) | — | 2회 | — |
| 12 | `Done` | Pass `{result_code: "OK", counts}` → Succeed | — | — | — |

- 마무리는 Lambda 대신 SF SDK 통합으로 한다(05 §5.3 추천 채택 — 역할 수 유지). 그래서 `rqa-ingest-finalize` Lambda는 만들지 않는다.
- 판 항목 키(`VER#…`)는 매니페스트 항목에 없으므로 Map A 반환에 `registry_sk`를 넣는다(파싱 Lambda가 레지스트리 Query로 찾음, 제안).
- 1차는 매니페스트 항목이 작아 inline Map, 2차에 Distributed Map(`ItemReader`).
- 재실행: 판 항목에 `ingested_at`이 있고 `parsed_prefix`가 같으면 1번에서 그 항목을 건너뛴다.
- 05 §3.5의 1차 흐름에 적힌 "건수 게이트"는 브리프상 2차 적재 게이트 묶음이라 이 문서는 2차(§17)에 둔다(`DECISIONS_FOR_DONGRYUL.md` B4, `12_rulings.md` #6).

## 9. Glue 작업 `rqa-load` [1차]

| 항목 | 내용 |
|---|---|
| 종류 | Glue Python Shell(Python 3.9+, 1 DPU 이하), 실행당 1회, 동시 실행 1(순서 보장) |
| 코드 | 진입점 `glue/load.py` → `glue/abox_load.py`의 함수 + `glue/curated_build.py`의 함수를 차례로 부름(2차에 작업만 나눔, 코드 재사용) |
| DB | Data API만(Glue Connection 없음), 시크릿 `rqa/aurora-etl` |
| 역할 | `rqa-glue`(05) |
| 인자 | `--run_id`(적재 실행 ID), `--manifest_key`, `--data_bucket`, `--registry_table`, `--cluster_arn`, `--secret_arn`, `--kb_prefix curated/kb/`, `--dry_run` |

순서:

| # | 단계 | 규칙 |
|---|---|---|
| 1 | 읽기 | `staging/parse/run_id={ingest_run_id}/results.json` 중 `status ∈ {ok, review}` |
| 2 | 레지스트리 | 판 항목에 확정 값(`version_id`·`version_basis`·`published_at`·`effective_at`·`doc_status`·`parsed_prefix`) 기록. LATEST는 판 날짜 순으로 다시 계산(들어온 순서 아님, 수집-R6) |
| 3 | 유효 구간 | §10으로 문서의 **모든 판** 구간 다시 계산 |
| 4 | `meta.clause` | 새 판 조항 upsert(`clause_ver_id` PK), 이전 판 `valid_to`·`window_state` 갱신 |
| 5 | 그래프 | 노드 3종·간선 3종 upsert(08 §2) + `kg/presence.json`(라벨·간선별 행 수, 08 §3) |
| 6 | curated | §11: 새 판 조각 + 사이드카, `valid_to`가 바뀐 이전 판은 사이드카만 다시 씀. 내용 해시가 같으면 S3에 다시 쓰지 않음 |
| 7 | 검토 | `staging/review/run_id=…/*.jsonl` → `review.item` INSERT(같은 `run_id`+`target`+`kind`면 건너뜀) |
| 8 | 요약 | `staging/load/run_id=…/summary.json` `{n_versions, n_clauses_upserted, n_nodes, n_edges, kb_files_written, kb_files_deleted, kb_changed}` |

- 모든 쓰기는 규칙 ID + upsert라 같은 매니페스트로 두 번 돌려도 건수가 같다(수집-R6).
- `meta.clause` 칸(검색-R6, DDL 정본 03): `clause_ver_id`(PK), `clause_key`, `doc_id`, `version_id`, `text`, `text_html`, `text_sha`, `valid_from`, `valid_to`, `doc_status`, `effective_override`, `file_sha`, `parsed_prefix`. 날짜 칸은 KB와 같게 `YYYYMMDD` 정수(제안, 03 확인).

## 10. 유효 구간 계산 [1차] (적재-R11, 그래프-R5)

| 항목 | 규칙 |
|---|---|
| `valid_from`(판) | 시행일 → 발행일 → 판 날짜(`version_basis=label`). 수집일은 쓰지 않음. 근거는 `valid_from_basis` |
| `valid_from`(조항) | `effective_override`가 있으면 그 날짜, 아니면 판 값 |
| `valid_to` | 같은 문서의 다음 `final` 판 `valid_from`(반열림, `valid_from ≤ as_of < valid_to`). 현행은 `99991231` |
| 폐지 | `valid_to = 폐지일`, `doc_status = withdrawn` |
| 초안 | `doc_status = draft`, 구간 계산에서 뺌(다음 판 계산에 안 끼움) |
| 정렬 | 판 날짜(`valid_from`) 순. 같은 날짜면 `.rN` 순 |
| `window_state` (1차 4종) | `closed`(시작·끝 앎) · `open`(시작만, 현행) · `open_no_start`(현행인데 시작일 모름 → `version_basis = collection`으로 둠, 검토 `collection_basis`) · `draft` |
| 과거 판 `doc_status` | `final` 그대로 둔다. 레지스트리 표시용 `superseded`는 KB·`meta.clause`에 쓰지 않는다(제안 — 필터가 `doc_status = final`이라 과거 시점 질의가 막히지 않게) |
| 2차 | `conflict`·`same_date_review` 상태와 어긋남 검사(§16) |

## 11. curated 파일과 `.metadata.json` [1차] (적재-R15)

### 11-1. 경로·이름

- `curated/kb/{doc_id}/{safe(clause_ver_id)}[#p{n}].txt` + 짝 `…txt.metadata.json`(Bedrock KB S3 데이터 소스 규칙 `{원본 파일 이름}.metadata.json`, 03 §1 — KB 문서 대조는 확인 필요).
- `safe()`: `/` → `_`, `\ : * ? " < > |`·공백 → `_`. 원래 ID는 메타데이터에.
- 조각이 1개면 접미사 없음(`piece_no = 1`), 여러 개면 `#p1…#pN`.
- 예: `curated/kb/21CFR211/FDA_21CFR211_211.100(a)@2026-03-01.txt`, `curated/kb/MFDS-GMP-REG/MFDS_MFDS-GMP-REG_별표1@2024-08-01#p2.txt`.

### 11-2. 맥락 헤더

```
[{agency} | {doc_title_short} | {date} {시행|발행} | {section_path(첫 마디 뺀 것) ' › '로} ({i}/{n})]
```
- `version_basis = effective` → `시행`, `issue`·`label` → `발행`, `collection` → `수집일 기준`(제안).
- `(i/n)`은 조각이 여러 개일 때만.
- 예: `[FDA | 21 CFR Part 211 | 2026-03-01 시행 | Subpart F › §211.100 › (a)]`

### 11-3. 조각 규칙

| 대상 | 규칙 |
|---|---|
| 나누는 곳 | curated에서만. `clauses.json` 조항은 통째(비교·인용 단위) |
| 상한 | 1,500토큰 시작값(추정). 토큰 추정 = 한국어 글자 수 × 1.0, 영어 글자 수 ÷ 4 (제안, 12/8에 800과 비교) |
| 방법 | 하위 구조(항·호, (a)(1), 가.·1)) 먼저 → 그래도 길면 문장 경계. 글자 수로 중간을 자르지 않음 |
| 짧은 조항 | 합치지 않음 |
| "삭제" 조문 | KB에 안 넣음(그래프·DB에만) |
| 단순 표 | 마크다운 표 |
| 병합 셀 표 | 병합 셀을 펼친 마크다운(걸친 값을 아래 칸마다 반복) |
| 별표 | 별도 조항, 길면 행 묶음 조각 + 조각마다 머리 행 반복 |
| 별표서식 | 제목·서식 번호 항목 1개 |
| 그림 | 캡션만 |
| 인용 원문 | 원본(HTML 표 포함)은 `parsed`·`meta.clause.text_html`에 그대로. 인용 대조는 원본 텍스트 기준, 펼친 반복 값은 안 씀 |

### 11-4. `.metadata.json` (KB 필터용, 정본 04)

```json
{"metadataAttributes":{
  "agency":"FDA","doc_type":"regulation","doc_id":"21CFR211","version":"2026-03-01",
  "valid_from":20260301,"valid_to":99991231,"doc_status":"final","published_at":20251215,
  "version_basis":"effective","window_state":"open","language":"en",
  "clause_key":"FDA/21CFR211/211.100(a)","clause_ver_id":"FDA/21CFR211/211.100(a)@2026-03-01",
  "piece_no":1,"file_sha":"4be0…"}}
```

| 칸 | 타입 | 규칙 |
|---|---|---|
| `agency` | str | 출처 코드 = `source`. 브리프 값 `WHO·EMA·FDA·MFDS·LAW` + `ICH·EC·OTH-{국가}`(03 §5·§6, 확인 필요: 브리프 목록 확장) |
| `doc_type` | str | 문서 행 `doc_type`. 값 목록은 03 §5 제안을 따름: `regulation`(법령·고시·CFR)·`guidance`·`guideline`·`annex`(+ `webpage`, 이 문서 제안) |
| `version` | str | `version_id` |
| `valid_from`·`valid_to`·`published_at` | int `YYYYMMDD` | 현행 `valid_to = 99991231` |
| 2차 추가 | — | `dup_group`, `codes`, `rules_reviewed` |

## 12. KB 구성 [1차] (검색-R2)

| 항목 | 값 |
|---|---|
| KB | 메인 1개(`rqa-kb-main` 역할), 데이터 소스 1개 = `s3://<data-bucket>/curated/kb/` |
| 임베딩 | Titan Text Embeddings V2, 1024차원 |
| 벡터 저장소 | Aurora PostgreSQL pgvector(`bedrock_integration` 스키마, HNSW, `to_tsvector('simple', chunks)` GIN, `custom_metadata jsonb` GIN — DDL 정본 05/03) |
| 청킹 | `NONE`(파일 하나 = 벡터 하나) |
| 파싱 | 기본(텍스트) |
| 검색 | 도구가 `Retrieve`에 `overrideSearchType = HYBRID`, `numberOfResults = 30` |
| 필터 | 도구가 강제: `valid_from ≤ as_of` (`lessThanOrEquals`) AND `valid_to > as_of` (`greaterThan`) AND `doc_status = final` + 질의 처리가 뽑은 `agency`·`doc_type`(09) |
| 수집 | `StartIngestionJob` 실행당 1회(증분 동기화) |
| 데이터 소스 삭제 정책 | `RETAIN`(05) |

## 13. KB 적재 후 스모크 [1차] (적재-R19)

- 스크립트 `eval/kb_smoke.py --run-id <run_id>` (제안). 사람이 적재 뒤 바로 돌린다. 1차는 SF 상태가 아니라 스크립트.

| 검사 | 통과 기준 |
|---|---|
| 실패 문서 | 수집 작업 통계 `numberOfDocumentsFailed = 0` |
| 자기 검색 | 표본 조각 10개를 자기 본문(헤더 빼고 앞 300자)으로 Retrieve → 자기 `clause_ver_id`가 1위 (10/10, 시작값 0.95 이상) |
| 기관별 질의 | 기관마다 표본 질의 1개(`eval/smoke_queries.yaml`)에 결과 1건 이상 |
| 필터 | `as_of = 오늘` 필터로 `valid_to < 오늘` 조각이 안 나옴 |

- 하나라도 어긋나면 에이전트 단계(09)로 넘어가지 않는다.

## 1차 구현 순서 (PR 단위)

| PR | 내용 | 의존 |
|---|---|---|
| P1 | `contracts/blocks·clauses` 스키마 확인(04) + `ingest/parse/adapters/{api_xml,kordoc,pdfplumber,html}.py` + 픽스처 테스트 | 04 |
| P2 | 머리글·분할 규칙 `ingest/parse/split/{law_kr,law_cfr,numbered,whole}.py` + `config/clause_rules.yaml` + `clause_key` 정규화 테스트 | P1 |
| P3 | 품질 검사·`report.json`·누락 검사 `ingest/parse/quality.py` | P2 |
| P4 | 파싱 Lambda 핸들러 + 컨테이너(Dockerfile, RIE 스모크 HWPX·PDF 1건씩) | P1~P3 |
| P5 | `rqa-manifest-lambda` | 04, 05 |
| P6 | `glue/abox_load.py`(레지스트리·유효 구간·`meta.clause`·그래프 — 그래프는 08) | 03, 08 |
| P7 | `glue/curated_build.py`(헤더·조각·표·사이드카) | P6 |
| P8 | `glue/load.py` + `rqa-ingest` ASL | P5~P7, 05 |
| P9 | `eval/kb_smoke.py` + `eval/smoke_queries.yaml` | P8 |

## 1차 끝났다는 증거 (수용 기준)

- [ ] 표본의 `kind=regulation` 문서마다 `report.json`이 있고 조항 수·누락 검사·표 불일치·스키마 결과가 있다(S3).
- [ ] 모든 `clauses.json`이 스키마를 통과하고, `clause_key`가 §4 문법 테스트를 통과한다.
- [ ] 같은 매니페스트로 `rqa-ingest`를 두 번 돌려도 `meta.clause`·`kg.node`·`kg.edge`·curated 파일 수가 그대로다.
- [ ] 중간 실패 뒤 재실행하면 남은 항목만 처리된다(`ingested_at`).
- [ ] 같은 문서 판 구간이 겹치지 않고, 현행 판이 문서마다 1개다.
- [ ] 잠금이 걸린 상태에서 두 번째 실행은 `LOCKED`로 바로 끝난다.
- [ ] `eval/kb_smoke.py`의 네 검사가 통과한다(S4).

---

# 2차 절

## 14. 2차 파싱 추가 [2차]

| 항목 | 규칙 |
|---|---|
| 스캔 쪽 Textract | 쪽별 글자 수 기준 미만 쪽만. SF가 `StartDocumentAnalysis`(LAYOUT + TABLES) → Wait 루프 → `GetDocumentAnalysis`. 결과 `parsed/…/{file_sha}/_ocr/textract.json` 파일당 1번(재파싱 때 안 부름). amazon-textract-textractor로 블록 변환. 페이지 평균 신뢰도 기준 미만이면 검토 `ocr_confidence` |
| Guardrails G3 | `rqa-ingest-guard`(Standard tier, 프롬프트 공격 필터만). `trust`별: `api_official` 건너뜀 · `web_official` 문서 묶음 · `untrusted` 조항마다. 탐지된 묶음의 조항만 검토 + KB 보류 |
| 표 → 행 | 다단 머리행은 왼쪽 값 이어받기, 쪽 넘김으로 첫 칸 빈 행은 앞 행에 붙이기, 반복 머리행 버리기, 기호 행렬(○·×)은 뜻을 열 이름으로 |
| 줄바꿈 하이픈 | 줄 끝 하이픈으로 이은 낱말이 같은 문서에 따로 나오면 붙임 |
| 신구조문 대비표 | 이름 표시 + 줄 머리 「제N조(」 5개 이상 + `-`/`+` 줄 5개 이상 → KB에서 빼고 `clause_change` 근거·개정 골든셋 정답으로만. 문서 키 `~compared` |
| 개요식 번호 | 제목 줄 로마자·대문자 표지가 2개 이상이고 점 번호보다 많으면 `outline` 방식. 발췌 문서는 `parts_only` |
| 검토한 판 | 문서 행 `reviewed_hash`와 다르면 조항 메타 `rules_reviewed: false` |
| 작은 규칙 | 자리표시 `○○`·`△△` → `[값]`, 체크 상자·기입란 정리, 짧은 서식 통째 1조각, 칸만 있는 웹페이지는 `칸 이름: 값`, 영·한 아닌 번역 블록 KB 제외 |
| 파싱 골든셋 CI | 11 문서 |

## 15. 일반 규칙 대체 경로 [2차]

- 조항 수가 `expected_clauses`의 절반 미만(또는 0)이면 `whole`·번호 사슬 일반 규칙으로 다시 파싱 → 결과에 `method: baseline` → 검토 `rules_mismatch`. 두 배를 넘는 건 그대로 둔다(글은 다 있고 구조만 잃음).

## 16. 적재 SF 2차 [2차] (적재-R10)

```
검사·잠금 → Map A(Distributed, 동시 5) → Map B(문서마다, 판 순서) → kg-propose → abox-load → curated-build
→ [건수 게이트] → KB 수집 → 마무리(개정 알림 SNS · 잠금 해제 · 완료 이벤트)
```

| 상태 | 실행 주체 | 입력 → 출력 | 실패 |
|---|---|---|---|
| Map B | Map(문서마다 병렬, 문서 안은 판 순서) + Lambda `rqa-compare-lambda`(제안, 역할 `rqa-parse-lambda`) | 이전 판과 조항 비교: 같은 `clause_key` → 번호, 아니면 유사도 → 애매한 것만 LLM. 바뀐 조항만 LLM 분류(substantive·editorial)·요약·근거 → `staging/change/run_id=…/` | 2회 · 낮은 신뢰도 검토 |
| kg-propose | Glue `rqa-glue-kg-propose` | 08 §8 | 1회 |
| abox-load | Glue `rqa-glue-abox-load` | 1차 `glue/abox_load.py` + `clause_change` 적재 + 판 판정 REVISED·EDITORIAL·UNCHANGED → 레지스트리 + TBox 게이트(08) | 1회 · TBox 위반 검토 |
| curated-build | Glue `rqa-glue-curated-build` | 1차 `glue/curated_build.py` + 무효화 판 파일 삭제 | 1회 |
| 마무리 | SDK 통합 | 개정 알림 SNS(새 버전 + 실질 변경만, `clause_change` 요약, backfill·재처리 땐 끔, `notified_at` 조건부) · 잠금 해제 · EventBridge 완료 이벤트 | — |

`meta.clause_change` 칸(적재-R13, DDL 03): `clause_key`, `from_ver`, `to_ver`, `change_type`(modified·added·deleted·renumbered), `match_method`(number·similarity·llm), `match_score`, `change_class`(substantive·editorial), `summary`, `evidence_from`, `evidence_to`, `model`, `prompt_version`, `confidence`, `run_id`. 키(`clause_key`, `from_ver`, `to_ver`) upsert. 안 바뀐 조항은 저장 안 함, 번호만 바뀐 건 renumbered + editorial.

- Map B·kg-propose LLM 입력: 조항 본문은 구분 태그 안 데이터로만, 정해진 JSON만 받음, 도구 권한 없음. 프롬프트는 `prompts/`에 명세로.
- 판 판정: 실질 변경 1개 이상 → `REVISED`(SUPERSEDES·알림), 편집만 → `EDITORIAL`(알림 없음), 0개 → `UNCHANGED`.
- 사유 요약(06 §16)은 abox-load 뒤 같은 SF에서(제안: curated-build와 병렬 Lambda).

## 17. 적재 게이트 전부 [2차] (적재-R19)

| 장치 | 규칙 |
|---|---|
| 건수 게이트 | curated-build 끝에 출처별 조항 수가 직전 실행보다 10% 넘게 줄면 `StartIngestionJob`을 안 부르고 운영 알림, result_code `LOAD_HELD`. `parsed_prefix`는 그대로 |
| 변경분만 쓰기 | 조항 파일 내용 해시가 같으면 다시 쓰지 않음(1차부터). 사이드카만 바뀐 판이 재임베딩되는지는 12/7 통계로 확인 |
| 적재 지문 | 3차 `parse_snapshot`의 `fingerprint`. 2차는 `staging/load/…/summary.json`에 문서별 `{file_sha, n_clauses, content_hash}` |
| 호출 규율 | 스로틀은 SF Retry(BackoffRate 2, MaxAttempts 4). 일일 한도 초과는 재시도 없이 실행 실패 |
| 쓰기 대상 보호 | CDK context `allowed_accounts` + 1번 상태의 계정 비교(1차부터) |
| 스모크 | §13을 SF 마지막 상태(Lambda)로 옮김 + "현행 KB에 신구조문 대비표 0" 추가 |

## 18. 무효화 [2차] (적재-R17)

| 단계 | 하는 일 |
|---|---|
| 입력 | 매니페스트 항목 `action: invalidate` + `reason`(수집 `reprocess` 또는 검토함이 만든 JSON을 사람이 CLI로) |
| 레지스트리 | `doc_status = invalid` + `reason`, LATEST 다시 계산 |
| curated-build | 그 판 조항 파일 삭제 → KB 수집 때 벡터도 빠짐 |
| KB 필터 | `doc_status = final` 필터가 한 번 더 막음 |
| abox-load | 그 판 `kg.node`·`meta.clause`에 `doc_status = invalid` 표시만 |
| 보관 | `raw/`·`parsed/`는 지우지 않음 |
| 3차 | 간선 invalid + 구간 닫기 + SUPERSEDES 다시 잇기, Map B 재비교, 정정 메일 |

- `force_reprocess: true` → 내용 해시가 같아도 다시 파싱·적재(upsert).

## 2차 구현 순서 (PR 단위)

| PR | 내용 |
|---|---|
| P10 | Map A를 Distributed Map으로 + Textract 분기 + `_ocr` 재사용 |
| P11 | Guardrails G3 Lambda 단계 |
| P12 | Map B `rqa-compare-lambda` + `meta.clause_change` |
| P13 | `rqa-load`를 Glue 3종으로 분리(코드 그대로) |
| P14 | 건수 게이트·스모크 상태·`LOAD_HELD` |
| P15 | 개정 알림 SNS(알림 형식은 11) |
| P16 | 무효화 경로 |
| P17 | §14 파싱 보강 규칙 + §15 대체 경로 |

## 2차 끝났다는 증거 (수용 기준)

- [ ] 개정 전후 판이 있는 문서에서 `meta.clause_change` 행이 나오고, 판 판정(REVISED·EDITORIAL·UNCHANGED)이 레지스트리에 있다.
- [ ] curated 조항 수를 일부러 10% 넘게 줄인 실행이 `LOAD_HELD`로 끝나고 KB 수집이 불리지 않는다.
- [ ] 무효화한 판이 KB 검색·`meta.clause` 조회에서 나오지 않는다.
- [ ] 스캔 쪽이 섞인 PDF에서 Textract가 그 쪽만 부르고, 두 번째 파싱 때 다시 부르지 않는다.
- [ ] G3에서 탐지된 조항만 검토로 가고 나머지는 적재된다.
- [ ] 개정 알림은 실질 변경이 있을 때만 한 번 간다(재시도 때 두 번 안 감).

## 3차 (이름만)

S3 Tables `parse_snapshot`(Iceberg 시점 조회) · 비교 KB(S3 Vectors, Cohere Embed v4) · 파서 비교 실습(KB 기본 파서·FM 파서·Docling) · contextual retrieval 실험 · 무효화 정리(간선 다시 잇기).
