# 07 파싱·적재·KB

> 어댑터와 조항 분할, `clause_key` 정규화, 품질 검사, 적재 SF와 Glue `rqa-load`, 유효 구간 계산, curated 조각과 메타데이터, KB 구성과 스모크, 2차 게이트·Map B·무효화, 3차 확장을 정한다.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 형식 우선순위·어댑터 · 공통 블록 → 조항 분할 규칙 5종 · `clause_key` 문법 · `clauses.json`·`report.json` 핵심 · 품질 검사 · 파서 버전 · 적재 SF `rqa-ingest`(1차 단순형·2차) · Glue `rqa-load`와 2차 3종 분리 · 유효 구간 계산 · curated 파일·조각·맥락 헤더·`.metadata.json` 채우기 · KB 구성·스모크 · 적재 게이트·무효화 · 파싱 골든셋 CI 연결 · 3차 이름 | 테이블 DDL·S3 접두사·ID 규칙·`.metadata.json` 필드 정본(→ `04-data-model.md`) · `blocks`·`clauses`·`report`·`manifest` 스키마 본문(→ `05-contracts.md`) · CDK·IAM(→ `13-infra-security-ops.md`) · 그래프 노드·간선·`revision_chain`(→ `08-graph.md`) · 검색 도구·에이전트(→ `09-retrieval-agent.md`) · 파싱 골든셋 형식과 CI 게이트 계산(→ `12-eval.md`) · 수집·날짜 식별 모듈(→ `06-collect-dates.md`) · 판정 전체(→ `02-resolutions.md`) · 작업 순서 전체(→ `14-delivery-plan.md`) · 테스트 전략(→ `15-test-strategy.md`) |

근거: 받은 07 전체(§0~§18 · 1차·2차 구현 순서 · 3차) · 받은 12 #1·#3·#6·#7·#19·#20 · 받은 13 §2·§4·§5 · 받은 P04 · 받은 P05 · 받은 P10(Q06~Q09) · 받은 14 §1(R03·R06·R07·R10) · 받은 03 §1·§3.3~§3.6·§5·§6 · 받은 04 §2~§4 · 받은 05 §3.5·§5.3 · 받은 08 §3 · 받은 11 §11 · 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`) 0절 · D-015·D-016·D-018

## 0. 한눈에

```text
[1차] rqa-ingest: 매니페스트 검사 → 계정 검사 → 잠금(LOCK#INGEST)
      → Map A(판마다 rqa-parse-lambda: 어댑터 → blocks → 분할 → clauses·report)
      → Glue rqa-load(판 판정·레지스트리 · 유효 구간 · meta.clause · kg 3간선 · review.item · curated 조각+사이드카)
      → KB 수집 1회(kb_changed > 0 일 때) → ingested_at 표시 → 잠금 해제
      → (사람) eval/kb_smoke.py
[2차] + 스캔 쪽 Textract(Q06) · 표 규칙 전부(Q06) · 일반 규칙 대체 경로 + parse-ci(Q07)
      · Map B 조항 비교 + meta.clause_change · Glue 3종 분리(Q08)
      · 적재 게이트 전부 · 개정 알림 SNS · 무효화 · Guardrails G3(Q09)
[3차] R03 이력 레이크 · R06 파서 비교 · R07 비교 KB · R10 되돌리기·무효화 정리
```

- 조항 하나 = 비교·인용의 최소 단위. `clauses.json`은 조항을 통째로 두고, 조각 나누기는 curated에서만 한다(§11).
- `clause_key`는 원문 표기 꼴(`211.100(a)`, `제12조의2`)이다. 점 문법(`211.100.a`)은 ID가 아니라 `codes`에만 쓴다(받은 12 #1).
- 과거 판도 `meta.clause`·KB에서는 `doc_status = final` 그대로 두고 유효 구간으로만 가른다(받은 12 #3).
- 건수 게이트(10% 감소 보류)는 2차다. 1차는 KB 적재 후 스모크만 한다(받은 12 #6).
- 적재 마무리는 전용 Lambda 없이 SF SDK 통합으로 한다. `rqa-ingest-finalize` Lambda는 만들지 않는다(받은 12 #7).
- 에이전트(Claude)는 AWS와 외부 규제 사이트를 호출하지 않는다. 코드·단위 테스트·`cdk synth`까지. 컨테이너 빌드·RIE 스모크·KB 수집·Retrieve는 사람이 로컬(WSL)에서 한다(`AGENTS.md` 7절).
- 받은 문서끼리 어긋나 정하지 못한 것 5건은 §20에 있다. 이 문서는 정하지 않았다.

## 1. 만드는 순서와 작업 ID

| 순서 | 작업 ID | 이 문서의 내용 |
| --- | --- | --- |
| [1차] | P04 | 어댑터 4종 · 공통 블록 · 분할 규칙 · `clause_key` 정규화 · 품질 검사 · `report.json` · 파싱 Lambda 핸들러·Dockerfile (§2~§7) |
| [1차] | P05 | `rqa-manifest-lambda` · `rqa-ingest` SF · Glue `rqa-load` · 유효 구간 · curated · KB · `eval/kb_smoke.py` (§8~§12) |
| [2차] | Q06 | Textract · 표 규칙 전부 (§14) |
| [2차] | Q07 | 일반 규칙 대체 경로 · parse-ci (§15) |
| [2차] | Q08 | Map B · `meta.clause_change` · Glue 3종 분리 (§16) |
| [2차] | Q09 | 적재 게이트 전부 · 개정 알림 SNS · 무효화 · Guardrails G3 (§17) |
| [3차] | R03 · R06 · R07 · R10 | 이름·증거만 (§18) |

- 1차·2차는 "만드는 순서"다. 최종 상태는 2차까지 들어간 것이다(받은 13 §4).
- 1차의 임시 예외(건수 게이트 2차 등)는 해당 Q 항목에서 2차 형태로 바꾼다. 바꿀 때 계약은 덧붙이기만 한다(받은 13 §4).
- 표기: `(제안)`은 받은 문서가 정한 제안, `(확인 필요)`·`(추정)`·"시작값"은 받은 문서 그대로 유지한다.

## 2. 형식 우선순위와 어댑터 [1차 P04] (받은 07 §1)

| 순위 | 형식 | 어댑터 | 1차 | 메모 |
| --- | --- | --- | --- | --- |
| ① | 국가법령 API XML(법령·행정규칙) | `api_xml` | O | 식약처 고시 기본 경로. 조문·항·호·목 요소 그대로 |
| — | eCFR XML | `api_xml` | O | Part·Section 요소 그대로 |
| ② | 게시판 HWPX | `kordoc` | O | 자동 번호(`1.` → `가.` → `1)`)를 글자로. XML 직접 파싱 안 함 |
| ③ | 게시판·기관 PDF | `kordoc` 기본, `pdfplumber` 보조 | O | `pdfplumber`는 쪽별 글자 수(스캔 판정)와 `kordoc` 실패 시 대체 |
| ④ | HWP5 | `kordoc` | O | 품질 미달이면 검토 |
| — | HTML 웹 문서 | `html` (제안) | O | h1~h4 → heading, p·li → paragraph, table → table. 1차 포함(받은 12 #20, 동률 확인) |
| — | 스캔 쪽 | `textract` | 2차 | 1차는 `needs_ocr` 판을 검토로 보내고 텍스트 쪽만 파싱 |

- 문서마다 `formats`의 가장 앞선 형식 1개만 판으로 삼는다(나머지는 첨부). 앞 판과 형식이 바뀌면 검토 `format_changed`를 만들고 흐름은 계속한다(받은 07 기준).
- 쓰지 않는 것: LibreOffice, PyMuPDF(AGPL). 의존성 라이선스 표를 `docs/licenses.md`에 둔다(받은 07 기준).
- `kordoc`은 파싱 Lambda 컨테이너에 Node 20+와 함께 넣고 `kordoc` Python SDK로 부른다(받은 07 기준).
- 어댑터는 `ingest/parse/adapters/{api_xml,kordoc,pdfplumber,html}.py`(받은 07 1차 구현 순서 P1). 출처 판별 → 어댑터 선택은 `sources.yaml` 출처 행의 `parse` 블록이 정한다(받은 P04).
- `blocks.src.adapter` 값에 `html`을 더한다(받은 12 #20). 받은 04 §2 스키마는 `api_xml`·`kordoc`·`pdfplumber`·`textract` 4값이라 덧붙이기다.

### 2.1 공통 블록 `blocks.json`

정본은 `contracts/blocks.schema.json`(받은 04 §2, 기준선 `05-contracts.md` §3.2). 한 항목 예:

```json
{"block_id":"b0123","type":"heading","text":"제12조(제조관리)","level":2,
 "number_label":"제12조","page":4,"table":null,"src":{"adapter":"kordoc","ref":"outline[3]"}}
```

| 칸 | 값 |
| --- | --- |
| `block_id` | `b` + 4자리 이상 숫자 |
| `type` | `heading` · `paragraph` · `list_item` · `table` · `caption` · `header_footer` |
| `level` | `kordoc` outline · XML 요소 깊이 · (2차) Textract LAYOUT |
| `number_label` | 분할 규칙이 읽는 번호(`제12조`, `5.21`, `(a)`, `가.`) |
| `table` | 병합 셀을 살린 HTML(`rowspan`·`colspan`) |
| `ocr_conf` | (제안, 2차) Textract 블록 신뢰도 |
| 검사 | 어댑터 직후 스키마 검사 ①. 실패 = 판 실패 → 검토 `parse_below` |

## 3. 파싱 Lambda `rqa-parse-lambda` [1차 P04] (받은 07 §2)

| 항목 | 내용 |
| --- | --- |
| 실행 | 컨테이너(Python 3.12 + Node 20 + `kordoc`, ARM64). 판 1개 = 호출 1번. 메모리 3,008MB · 제한 900초 · `/tmp` 4GB 시작값(추정) |
| 입력 | 매니페스트 항목 1개 + `run_id` |
| 읽기 | `raw/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json`, `sources.yaml`(번들), `clause_rules.yaml`(번들) |
| 쓰기 | `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/{blocks,clauses,report}.json`(불변, 있으면 건너뜀) + 검토 줄 `staging/review/run_id={ingest_run_id}/{doc_id}.jsonl` |
| 반환 | 판 요약(아래 8번). SF가 `staging/parse/run_id={ingest_run_id}/results.json`에 모아 쓴다(받은 03 §1: 쓰는 주체 = 적재 SF. 받은 05 §5.1: 파싱 역할에 `staging/parse/*` 쓰기 없음) |
| 하지 않는 것 | Aurora 쓰기(검토 줄은 Glue가 넣음) · `.metadata.json` 만들기 · 레지스트리 쓰기(1차는 Glue가 함, 제안) |

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 이미 있음 | 같은 `parsed/…/{parser_version}/report.json`이 있으면 읽어서 요약만 다시 만든다(재실행 안전) |
| 2 | 어댑터 | §2 → `blocks.json` → 스키마 검사 ① |
| 3 | 머리글 | 여러 쪽 위·아래에 반복되는 줄(제안: 3쪽 이상, 같은 위치 ±1줄, 숫자는 `#`로 바꿔 비교) + `parse.header_patterns`·`footer_patterns` → `header_footer` |
| 4 | 분할 | §4 규칙 → 조항 목록 |
| 5 | `clause_key` | §5 문법 |
| 6 | 판 확정 | 본문 앞 6,000자로 `rqa_common.dates.identify_dates`를 다시 호출(`06-collect-dates.md`) → `version_id`·`version_basis`·`published_at`·`effective_at` 확정. 부칙 "다만" → 조항별 `effective_override` |
| 7 | 검사 | §7 품질 검사 → `report.json`, 스키마 검사 ② |
| 8 | 요약(반환) | `{doc_id, source, file_sha, version_id, version_basis, version_label, published_at, effective_at, doc_status, parsed_prefix, parser_version, clause_count, status, review_kinds[]}` — `status`는 `ok`·`review`·`failed` 중 하나. SF 재실행·`MarkIngested`용 `registry_sk`도 반환에 넣는다(§8) |

- 오류는 SF Catch → 요약 `status: failed` + 검토 줄 `parse_below`. 레지스트리 반영은 Glue가 한다.
- `doc_status`: FDA 초안 가이던스 등 `draft`, 나머지 `final`. 폐지는 API 폐지일자로 `withdrawn`(받은 06 §4-2).
- 같은 파일·같은 `parser_version`이면 다시 파싱하지 않는다. 쓸 결과는 레지스트리 `parsed_prefix`가 가리킨다(받은 07 §7, 적재-R12).
- 외부 사이트·AWS 호출은 없다. S3 읽기·쓰기는 `rqa_common` 어댑터로 하고 테스트는 `moto`로 한다(받은 P04).

## 4. 조항 분할 규칙 [1차 P04] (받은 07 §3)

블록의 `number_label`·`level`을 읽는다. 출처 행 `parse.method`로 규칙을 고른다. 기관별 `if` 분기를 코드에 늘리지 않고, 경계·키 규칙은 `config/clause_rules.yaml`에 둔다(받은 P04).

| method | 출처 | 구조 단위 | 조항 경계 | 조항 단위(제안) | `section_path` 예 |
| --- | --- | --- | --- | --- | --- |
| `law_kr` | LAW, MFDS(API) | 제n조 → 항 → 호 → 목 | API XML 조문 요소 | **조**(항·호·목은 본문 안, 조각은 curated에서 나눔) | `약사법 › 제38조` |
| `law_cfr` | FDA 21 CFR | Part → § → (a)(1)(i) | eCFR Section 요소, 문단 접두 `(a)` | **§ 아래 첫 단계 문단 `(a)`**. 문단 없는 §는 § 통째 | `Part 211 › Subpart F › §211.100 › (a)` |
| `numbered` | WHO, EMA, MFDS 게시판 파일, ICH | Annex·Chapter → Section → 번호 문단 | 제목 `Annex n`·`Chapter n`, 번호 문단(`1.`, `1.1`, `5.21`), 한국 번호 기호 순서 `1. > 가. > 1) > 가)` | 가장 깊은 번호 문단(본문을 가진 것) | `Chapter 5 › Production › 5.21` · `3. › 가. › 1)` |
| `whole` | 규칙 없는 문서 | — | 없음 | 문서 전체 1조항(`h.1`) | — |
| `baseline` | 대체 경로 결과 | `whole`·번호 사슬 일반 규칙 | — | 2차 §15 | — |

- `clauses.json`의 `method` enum은 `numbered`·`law_kr`·`law_cfr`·`webpage`·`table_rows`·`whole`·`baseline`이다(받은 04 §3). 1차가 쓰는 값은 `numbered`·`law_kr`·`law_cfr`·`whole`이다. 2차에서 쓰는 `outline`·`parts_only`는 받은 04 §3 enum에 없어 덧붙여야 한다(§14, 확인 필요).
- 2차로 미루는 method: `outline`(FDA 가이던스 `I. > A. > 1.`), `parts_only`, `table_rows`, `webpage`(칸 이름: 값). §14.

### 4.1 공통 규칙 (1차)

| 규칙 | 내용 |
| --- | --- |
| 머리글 | `header_footer` 블록은 건너뜀 |
| 번호 없는 문단 | EMA Principle 등 → 번호 `0`(받은 07 기준) |
| 가지·삭제 조문 | `제38조의2`, "삭제" 조문은 키 유지. "삭제" 조문은 KB에 안 넣음(`is_deleted`) |
| 같은 번호 | 위치로 구분: 본문 `제1조` / `부칙/제1조` |
| 부칙·별표 | 별도 조항(`부칙/제1조`, `별표1`) |
| 조항 안의 표 | 그 조항 본문에. `tables[]`에 표 HTML 문자열, 본문에는 자리표 `[표 n]`(받은 04 §3) |
| 별표서식(빈 양식) | 첨부 + 제목 항목 1개 |
| 그림 | 캡션만 |
| 부칙 시행일 | "다만, 제n조의 개정규정은 …부터 시행" → 그 조항 `effective_override`. 해석 실패 → 그 판 검토 `effective_parse_fail`. 1차는 한국 출처만(받은 07 기준) |
| 번호절 경계(PDF) | "다음 번호"로 가장 길게 이어지는 번호 사슬만 절로. "2 hours"·날짜·References 뒤 번호는 제외. Annex·Part·별표 줄에서 번호 다시 시작(적재-R18, 1차에 넣음 — 제안: 영문 PDF 분할 품질에 필수) |

## 5. `clause_key` 정규화 문법 [1차 P04] (받은 07 §4, 받은 12 #1)

```text
clause_key    = source "/" doc_id "/" loc
source        = 출처 코드 (LAW · MFDS · FDA · EMA · WHO · ICH · EC · OTH-{국가})
doc_id        = 레지스트리 doc_id 그대로(받은 03 §6) ; 영문·숫자·'-', '/'·'@'·공백 금지
loc           = [ns "/"] num
ns            = "부칙" | "별표" digit+ | "Annex" digit+   ; 위치 구분 마디
num           = 출처별 번호 (아래 표)
clause_ver_id = clause_key "@" version_id               ; version_id = YYYY-MM-DD[.rN]
```

| method | `num` 꼴 | 예 (`clause_key`) |
| --- | --- | --- |
| `law_kr` | `제{n}조[의{m}]` | `LAW/PHARM-AFFAIRS-ACT/제38조의2` · `MFDS/MFDS-GMP-REG/제12조의2` · `MFDS/MFDS-GMP-REG/부칙/제1조` · `MFDS/MFDS-GMP-REG/별표1` |
| `law_cfr` | `{part}.{section}[({a})]` | `FDA/21CFR211/211.100(a)` |
| `numbered` 영문 | 점 번호 그대로 | `EMA/GMP-P1-Ch5/5.18` · `WHO/TRS1033-A2/Annex2/1.3` (둘째 마디는 그 문서의 `doc_id`) |
| `numbered` 한국 | 기호를 `.`로 이음 | `MFDS/MFDS-GMP-GUIDE/3.가.1)` (`doc_id` 예는 가상) |
| 표 행(2차) | `r.{표}.{행}` | `…/별표1/r.1.3` |
| 번호 없음 | `h.{순번}` | `…/h.4` |

- 정규화 규칙은 `config/clause_rules.yaml`에 둔다: `12조` → `제12조`, 전각·반각 통일(NFKC), 공백 제거, `제 12 조` → `제12조`, `§ 211.68` → `211.68`, 로마자·대문자 표지 그대로. 파일 이름에 못 쓰는 문자는 curated 파일 이름에서만 바꾼다(§11).
- 둘째 마디는 레지스트리 `doc_id`다. 받은 문서 예 `MFDS/GMP고시/제12조의2`의 `GMP고시`는 쓰지 않는다(받은 03 §6). 테스트 예도 `doc_id` 꼴로 쓴다.
- 받은 07 §4가 적재-R18 표의 점 문법(`211.68.b.1`, `A15.4.32`, 조.항.호.목)과 브리프 예(`211.100(a)`, `제12조의2`)의 어긋남을 짚는다. 받은 12 #1이 원문 표기 꼴로 정했다. 점 문법은 `codes`(2차 Q11)에만 쓴다.
- `text_sha` = `"sha256:" + hex(sha256(정규화 본문))`. ID에는 넣지 않는다(파서 수정으로 ID가 흔들리지 않게).
- ID는 바뀌지 않는다: `clause_key`는 안 바뀌고 `clause_ver_id`는 판마다 바뀐다(받은 03 §6).

## 6. `clauses.json`·`report.json` 핵심 [1차 P04] (받은 07 §5, 받은 04 §3·§4)

### 6.1 `clauses.json`

정본 `contracts/clauses.schema.json`. 파일은 객체이고 조항은 `clauses` 배열에 둔다.

| 위치 | 칸 |
| --- | --- |
| 파일 머리 | `schema_version`(`"1.0"`) · `source` · `doc_id` · `version_id` · `file_sha` · `parser_version` · `method` · `clauses` |
| 조항 필수 | `clause_key` · `clause_ver_id` · `source` · `doc_id` · `version_id` · `version_basis` · `section_path` · `text` · `text_sha` · `file_sha` · `parser_version` |
| 조항 선택 | `published_at` · `effective_at` · `effective_override` · `number` · `tables` · `lang`(`ko`·`en`) · `page` · `is_deleted` · `rules_reviewed`(2차) |

- `version_id` 패턴은 `YYYY-MM-DD` 또는 `YYYY-MM-DD.rN`. `version_basis`는 `effective`·`issue`·`label`·`collection`.
- `text`는 표를 뺀 본문 + 자리표 `[표 n]`. `tables[]`는 표 HTML 문자열(병합 셀 유지).
- 조항 제목(예 "제12조(제조관리)"의 괄호 안)은 `section_path` 마지막 마디에 넣는다(제안 — 별도 칸 없음).
- `parser_version` 예: `parse-0.4.0+kordoc-4.25.0+pdfplumber-0.11.4+rules-1a2b3c4d`(받은 07 §5-1 예).

### 6.2 `report.json`

정본 `contracts/report.schema.json`(제안 스키마).

| 칸 | 뜻 |
| --- | --- |
| 필수 | `schema_version` · `doc_id` · `version_id` · `parser_version` · `clause_count` · `coverage`(`missing` 필수) · `schema_ok` · `verdict` |
| 개수 | `method` · `expected_clauses`(없으면 null) · `numbering`(`{skipped, duplicated}`) · `empty_clauses` · `length`(`{median_tokens, p95_tokens, pieces}`) · `tables`(`{count, merged, row_col_mismatch}`) |
| 쪽·스캔 | `coverage`(`{pages_low[], missing, moved, known}`) · `scan_pages`(2차) · `schema_ok`(`{blocks, clauses}`) |
| 판정 | `verdict` = `ok` 또는 `review`(`review`면 `staging/review/`에 항목) · `review_kinds`(`04-data-model.md` §4.3 값 목록) |

## 7. 품질 검사와 파서 버전 [1차 P04] (받은 07 §6·§7)

| 검사 | 방법 | 기준 시작값(추정) | 미달이면 |
| --- | --- | --- | --- |
| 조항 수 | `clause_count` vs `expected_clauses` | ±10% 안 | 검토 `parse_below`(싣기는 함) |
| 조항 수 급감 | 기대의 절반 미만 또는 0 | — | 검토 `rules_mismatch`, 1차는 그대로 싣지 않음(2차: 일반 규칙 재파싱 §15. 열린 질문 4) |
| 번호 연속성 | 건너뜀·중복 번호 | 0건 | 검토 |
| 빈 조항 | 본문 0자 | 0건 | 검토 |
| 긴 조항 | 조각 상한(§11.3) 넘는 비율 | 기록만 | — |
| 누락(coverage) | 쪽마다 원문 단어(반복 횟수까지)가 그 쪽을 덮는 조항에 들어갔는지(순서 안 봄) | `missing = 0` | 검토 `parse_below` |
| 표 | 행·열 불일치 표 수 | 0 | 검토 `table_mismatch` |
| 스캔 쪽 | `pdfplumber` 쪽별 글자 수 < 기준 | — | 1차: 검토 `parse_below`(reason `scan_pages`), 그 쪽 제외. `ocr_low_conf`는 2차 |
| 스키마 | blocks ① · clauses ② | 통과 | 판 실패 |

- 누락 검사의 `known`은 `parse.known_gaps`(의도한 제외)로 센다.
- 검토 `kind` 이름 정본은 받은 03 §3.6이고 기준선은 `04-data-model.md` §4.3이다. 1차 값: `parse_below` · `rules_mismatch` · `format_changed` · `table_mismatch` · `effective_parse_fail` · `collection_basis` · `tbox_violation` · `window_conflict`.

### 7.1 파서 버전 고정

| 항목 | 규칙 |
| --- | --- |
| 꼴 | `parser_version = "parse-{패키지 버전}+kordoc-{v}+pdfplumber-{v}+rules-{h8}"`(받은 07 §7). 받은 03 §6 꼴과 다르다 → 열린 질문 1 |
| `h8` | `clause_rules.yaml` + 해당 출처 `parse` 블록의 sha256 앞 8자(제안) |
| 2차 | `+textractor-{v}`를 더한다 |
| 고정 | `ingest/parse/requirements.lock` · `package-lock.json`으로 정확한 버전 고정. `kordoc` 버전은 P04 머지 뒤 WSL RIE 스모크 때 고정하고 이후 안 바꾼다(받은 07의 "12/7" 표기를 이 단계로 바꿈) |
| 재파싱 | 같은 파일 + 같은 `parser_version`이면 안 한다. 같은 입력을 두 번 파싱하면 `parser_version`·`text_sha`가 같아야 한다(받은 P04 증거) |

## 8. 적재 SF `rqa-ingest` — 1차 단순형 [1차 P05] (받은 07 §8)

### 8.1 입력·실행 ID

```json
{"manifest_key":"manifests/collect-2026-12-07-1.json"}
```

- 적재 실행 ID `ingest_run_id = ingest-YYYY-MM-DD[-n]`(받은 03 §6) = SF 실행 이름. 매니페스트의 `run_id`(수집 실행)는 `manifest_run_id`로 따로 들고 다닌다.
- `staging/parse/` · `staging/review/` · `staging/load/`의 `run_id=`는 **적재 실행 ID**다.
- 실행: `aws stepfunctions start-execution --input '{"manifest_key": ...}'`. 편의 CLI가 필요하면 얇게 만든다(받은 P05). 수집 SF의 `StartExecution.sync`로도 불린다(`06-collect-dates.md`).

### 8.2 상태 정의

| # | 상태 | 종류 | 입력 → 출력 | Retry | Catch |
| --- | --- | --- | --- | --- | --- |
| 1 | `ValidateManifest` | Task Lambda `rqa-manifest-lambda` | 매니페스트 읽기 → `manifest.schema.json` 검사 → `kind = regulation`만 남김 → `{manifest_run_id, target_account, items[], n}` | 2회 | 실패 → `Fail`(`LOAD_FAILED`) |
| 2 | `CheckAccount` | Task `aws-sdk:sts:getCallerIdentity` → Choice(`Account == target_account`, 매니페스트에 값이 있을 때) | — | 0회 | 다르면 `Fail`(`LOAD_FAILED`, 적재-R19) |
| 3 | `AcquireLock` | DynamoDB PutItem(SDK) `PK=LOCK#INGEST`, `SK=LOCK`. 조건 `attribute_not_exists(PK) OR expires_at < :now`. `expires_at = now + 2h`, `run_id` | — | 0회 | 조건 실패 → `Fail`(`LOCKED`) |
| 4 | `MapA` | Map(inline, MaxConcurrency 5) → Task `rqa-parse-lambda` | 항목 → 판 요약(§3 8번) | 2회, 지수 백오프 | `States.ALL` → Pass `{status: failed, doc_id, file_sha}` |
| 5 | `WriteMapAResults` | Task `aws-sdk:s3:putObject` → `staging/parse/run_id={ingest_run_id}/results.json`(Body = `States.JsonToString($.mapA)`) | — | 2회 | → `ReleaseLock` → `Fail` |
| 6 | `Load` | Glue `startJobRun.sync` `rqa-load` | `--run_id {ingest_run_id} --manifest_key …` → `staging/load/run_id=…/summary.json` | 1회 | → `ReleaseLock` → `Fail`(`LOAD_FAILED`) |
| 7 | `HasKbChanges` | Task `aws-sdk:s3:getObject`(summary) → Choice: `kb_changed > 0` → 8, 아니면 10 | — | — | — |
| 8 | `StartIngestion` | `aws-sdk:bedrockagent:startIngestionJob`(KB 메인, 데이터 소스 1개) | → `ingestionJobId` | `ConflictException` 3회 60초 | → `ReleaseLock` → `Fail` |
| 9 | `WaitIngestion` | Wait 30초 → `getIngestionJob` → Choice(`COMPLETE` → 10, `FAILED`·`STOPPED` → 실패, 그 밖 → Wait) | — | — | 실패 → `ReleaseLock` → `Fail`(`LOAD_FAILED`) |
| 10 | `MarkIngested` | Map(inline, 성공 항목, MaxConcurrency 10) → DynamoDB `UpdateItem`(SDK) 판 항목 `ingested_at = $$.State.EnteredTime` | — | 2회 | 실패는 로그만(다음 실행이 다시 표시) |
| 11 | `ReleaseLock` | DynamoDB DeleteItem `LOCK#INGEST`(조건 `run_id = :me`) | — | 2회 | — |
| 12 | `Done` | Pass `{result_code: "OK", counts}` → Succeed | — | — | — |

- 결과 코드: `OK` · `LOAD_FAILED` · `LOCKED`(2차에 `LOAD_HELD` 추가, §17). 마지막 상태가 `result_code`를 낸다(받은 05 §3.5).
- 마무리는 Lambda 대신 SF SDK 통합이다(받은 12 #7, 받은 05 §5.3 추천 채택 — 역할 수 유지). `rqa-ingest-finalize` Lambda는 만들지 않는다.
- 판 항목 키(`VER#…`)는 매니페스트 항목에 없으므로 Map A 반환에 `registry_sk`를 넣는다(파싱 Lambda가 레지스트리 Query로 찾음, 제안).
- 1차는 매니페스트 항목이 작아 inline Map이고, 2차에 Distributed Map(`ItemReader`)으로 바꾼다(Q06).
- 재실행: 판 항목에 `ingested_at`이 있고 `parsed_prefix`가 같으면 1번에서 그 항목을 건너뛴다. 중간 실패 뒤 재실행하면 남은 항목만 처리한다.
- 잠금이 걸린 상태에서 두 번째 실행은 `LOCKED`로 바로 끝난다. 2시간이 지난 잠금(`expires_at < :now`)은 덮어쓴다.
- 받은 05 §3.5의 1차 흐름에 적힌 "건수 게이트"는 브리프상 2차 적재 게이트 묶음이라 이 문서는 2차(§17)에 둔다(받은 12 #6, 판단 목록 B4).
- KB 수집 동시성(데이터 소스당 1개)은 SF 잠금과 `ConflictException` 재시도로 지킨다(받은 P05).

## 9. Glue `rqa-load` [1차 P05] (받은 07 §9)

| 항목 | 내용 |
| --- | --- |
| 종류 | Glue Python Shell(Python 3.9+, 1 DPU 이하). 실행당 1회, 동시 실행 1(순서 보장) |
| 코드 | 진입점 `glue/load.py` → `glue/abox_load.py` 함수 + `glue/curated_build.py` 함수를 차례로 부름. 2차에 작업만 나누고 코드는 재사용(§16) |
| DB | Data API만(Glue Connection 없음). 시크릿 `rqa/aurora-etl` |
| 역할 | `rqa-glue`(`13-infra-security-ops.md` §5) |
| 인자 | `--run_id`(적재 실행 ID) · `--manifest_key` · `--data_bucket` · `--registry_table` · `--cluster_arn` · `--secret_arn` · `--kb_prefix curated/kb/` · `--dry_run` |
| 분리 | 변환 함수(조항 → 행, 간선, 사이드카)는 순수 함수로 빼서 테스트한다. Data API는 가짜 어댑터로(받은 P05) |

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 읽기 | `staging/parse/run_id={ingest_run_id}/results.json` 중 `status`가 `ok`·`review`인 것 |
| 2 | 레지스트리 | 판 항목에 확정 값(`version_id` · `version_basis` · `published_at` · `effective_at` · `doc_status` · `parsed_prefix`) 기록. `LATEST`는 판 날짜 순으로 다시 계산(들어온 순서 아님, 받은 06 수집-R6) |
| 3 | 유효 구간 | §10으로 문서의 **모든 판** 구간을 다시 계산 |
| 4 | `meta.clause` | 새 판 조항 upsert(`clause_ver_id` PK), 이전 판 `valid_to`·`window_state` 갱신. 내용 해시가 같으면 다시 쓰지 않음(받은 P05) |
| 5 | 그래프 | 노드 3종·간선 3종 upsert(`HAS_VERSION` · `HAS_CLAUSE` · `SUPERSEDES`, `08-graph.md` §2·§5) + `kg/presence.json`(라벨·간선별 행 수) |
| 6 | curated | §11: 새 판 조각 + 사이드카. `valid_to`가 바뀐 이전 판은 사이드카만 다시 씀. 내용 해시가 같으면 S3에 다시 쓰지 않음 |
| 7 | 검토 | `staging/review/run_id=…/*.jsonl` → `review.item` INSERT(같은 `run_id`+`target`+`kind`면 건너뜀) |
| 8 | 요약 | `staging/load/run_id=…/summary.json` = `{n_versions, n_clauses_upserted, n_nodes, n_edges, kb_files_written, kb_files_deleted, kb_changed}` |

- 모든 쓰기는 규칙 ID + upsert라 같은 매니페스트로 두 번 돌려도 건수가 같다(받은 06 수집-R6).
- `meta.clause` 칸(검색-R6, DDL 정본 `04-data-model.md` §4.2·받은 03 §3.3): `clause_ver_id`(PK) · `clause_key` · `doc_id` · `version_id` · `text` · `text_html` · `text_sha` · `valid_from` · `valid_to` · `doc_status` · `effective_override` · `file_sha` · `parsed_prefix`. 받은 03 §3.3이 추가한 제안 칸(`source` · `version_label` · `version_basis` · `published_at` · `window_state` · `section_path` · `number` · `lang` · `source_url` · `trust` · `rules_reviewed` · `run_id` · `updated_at`)도 이 단계가 채운다.
- 날짜 칸은 KB와 같게 `YYYYMMDD` 정수다(제안, 받은 03 확인).
- 그래프 간선 규칙·ID(`kg/ids.py`, 모델이 ID를 만들지 않음)·끊긴 간선 0 검사·`tbox_violation`은 `08-graph.md`가 정한다. 어긋나면 그 문서만 적재를 보류하고 검토 `tbox_violation`을 만든다(받은 08 §3).
- 적재 대상은 `kind = regulation`만이다(받은 P05).
- 1차 Glue는 레지스트리 쓰기도 한다(파싱 Lambda 역할에는 레지스트리 쓰기가 없음, 제안).

## 10. 유효 구간 계산 [1차 P05] (받은 07 §10, 적재-R11·그래프-R5, 받은 12 #3)

| 항목 | 규칙 |
| --- | --- |
| `valid_from`(판) | 시행일 → 발행일 → 판 날짜(`version_basis = label`). 수집일은 쓰지 않음. 근거는 `valid_from_basis` |
| `valid_from`(조항) | `effective_override`가 있으면 그 날짜, 아니면 판 값 |
| `valid_to` | 같은 문서의 다음 `final` 판 `valid_from`(반열림 `valid_from ≤ as_of < valid_to`). 현행은 `99991231` |
| 폐지 | `valid_to = 폐지일`, `doc_status = withdrawn` |
| 초안 | `doc_status = draft`. 구간 계산에서 뺌(다음 판 계산에 안 끼움) |
| 정렬 | 판 날짜(`valid_from`) 순. 같은 날짜면 `.rN` 순. 들어온 순서가 아님 |
| `window_state`(1차 4종) | `closed`(시작·끝 앎) · `open`(시작만, 현행) · `open_no_start`(현행인데 시작일 모름 → `version_basis = collection`으로 둠, 검토 `collection_basis`) · `draft` |
| 과거 판 `doc_status` | `final` 그대로 둔다. 레지스트리 표시용 `superseded`는 KB·`meta.clause`·그래프에 쓰지 않는다(받은 12 #3 — 필터가 `doc_status = final`이라 과거 시점 질의가 막히지 않게) |
| 수집일 기준 판 | `version_id` = 수집일(KST) `YYYY-MM-DD` + `version_basis = collection`. 시점 질의에서 제외(받은 12 #19) |
| 2차 | `conflict`·`same_date_review` 상태와 어긋남 검사(`08-graph.md`, Q10) |

- 불변식(테스트로 확인): 같은 문서의 판 구간이 겹치지 않고, 현행 판이 문서마다 1개다(받은 P05).
- `open_no_start` 판의 `valid_from`에 넣을 값은 받은 문서에 없다 → 열린 질문 3(`04-data-model.md` OQ-7).
- `as_of` 지정 질의의 `window_state ∈ (closed, open)` + `version_basis ≠ collection` 조건은 `04-data-model.md` §6·§9와 `09-retrieval-agent.md`가 정한다.

## 11. curated 파일과 `.metadata.json` [1차 P05] (받은 07 §11, 적재-R15)

### 11.1 경로·이름

- `curated/kb/{doc_id}/{safe(clause_ver_id)}[#p{n}].txt` + 짝 `….txt.metadata.json`. Bedrock KB S3 데이터 소스 규칙 `{원본 파일 이름}.metadata.json`을 따른다(받은 03 §1 — KB 문서 대조는 확인 필요).
- `safe()`: `/` → `_`, `\ : * ? " < > |`·공백 → `_`. 원래 ID는 메타데이터에 둔다.
- 조각이 1개면 접미사 없음(`piece_no = 1`), 여러 개면 `#p1…#pN`.
- 예: `curated/kb/21CFR211/FDA_21CFR211_211.100(a)@2026-03-01.txt` · `curated/kb/MFDS-GMP-REG/MFDS_MFDS-GMP-REG_별표1@2024-08-01#p2.txt`.
- 쓰는 주체는 Glue `rqa-load`(2차 `curated-build`). 삭제도 같은 주체가 한다.

### 11.2 맥락 헤더

```text
[{agency} | {doc_title_short} | {date} {시행|발행} | {section_path(첫 마디 뺀 것) ' › '로} ({i}/{n})]
```

- `version_basis = effective` → `시행`, `issue`·`label` → `발행`, `collection` → `수집일 기준`(제안).
- `(i/n)`은 조각이 여러 개일 때만 붙인다.
- 예: `[FDA | 21 CFR Part 211 | 2026-03-01 시행 | Subpart F › §211.100 › (a)]`

### 11.3 조각 규칙

| 대상 | 규칙 |
| --- | --- |
| 나누는 곳 | curated에서만. `clauses.json` 조항은 통째(비교·인용 단위) |
| 상한 | 1,500토큰 시작값(추정). 토큰 추정 = 한국어 글자 수 × 1.0, 영어 글자 수 ÷ 4(제안). 해당 작업 단계에서 800과 비교 |
| 방법 | 하위 구조(항·호, `(a)(1)`, `가.`·`1)`) 먼저 → 그래도 길면 문장 경계. 글자 수로 중간을 자르지 않음 |
| 짧은 조항 | 합치지 않음 |
| "삭제" 조문 | KB에 안 넣음(그래프·DB에만) |
| 단순 표 | 마크다운 표 |
| 병합 셀 표 | 병합 셀을 펼친 마크다운(걸친 값을 아래 칸마다 반복) |
| 별표 | 별도 조항. 길면 행 묶음 조각 + 조각마다 머리 행 반복 |
| 별표서식 | 제목·서식 번호 항목 1개 |
| 그림 | 캡션만 |
| 인용 원문 | 원본(HTML 표 포함)은 `parsed/`·`meta.clause.text_html`에 그대로. 인용 대조는 원본 텍스트 기준이고 펼친 반복 값은 안 씀 |

### 11.4 `.metadata.json` (KB 필터용)

꼴은 `{"metadataAttributes": {…}}`. 필드 표와 예는 `04-data-model.md` §6이 정본이다(받은 03 §5). 이 문서는 값을 채우는 규칙만 정한다.

| 칸 | 타입 | 채우는 규칙 |
| --- | --- | --- |
| `agency` | str | 출처 코드 = `source`. `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}`(받은 12 #2) |
| `doc_type` | str | 문서 행 `doc_type`. `regulation`(법령·고시·CFR) · `guidance` · `guideline` · `annex` + `webpage`(받은 07 제안) |
| `doc_id` · `version` | str | 레지스트리 `doc_id` · `version_id` |
| `valid_from` · `valid_to` · `published_at` | int `YYYYMMDD` | 현행 `valid_to = 99991231`. 폐지는 폐지일 |
| `doc_status` | str | `final` · `draft` · `withdrawn`(무효화 판은 파일 삭제) |
| `version_basis` · `window_state` | str | §10 값 |
| `language` | str | `ko` · `en` |
| `clause_key` · `clause_ver_id` · `piece_no` · `file_sha` | str·num | 조각이 1개여도 `piece_no = 1` |
| `trust` | str | 받은 03 §5 표가 1차에 둠(제안). 받은 07 §11-4 예에는 없다 → 기준선은 `04-data-model.md` §6을 따라 넣는다 |
| 2차 추가 | — | `codes` · `dup_group`(Q11). `rules_reviewed`는 열린 질문 5 |

- 사이드카 테스트는 04 문서의 필드 전부가 있는지(칸 누락 0)와 날짜 칸이 정수인지 확인한다(받은 P05 증거).

## 12. KB 구성과 스모크 [1차 P05] (받은 07 §12·§13, 검색-R2)

### 12.1 KB 구성

| 항목 | 값 |
| --- | --- |
| KB | 메인 1개(역할 `rqa-kb-main`). 데이터 소스 1개 = `s3://<data-bucket>/curated/kb/` |
| 임베딩 | Titan Text Embeddings V2, 1024차원 |
| 벡터 저장소 | Aurora PostgreSQL pgvector. `bedrock_integration` 스키마, HNSW, `to_tsvector('simple', chunks)` GIN, `custom_metadata jsonb` GIN(DDL 정본 받은 03·05) |
| 청킹 | `NONE`(파일 하나 = 벡터 하나) |
| 파싱 | 기본(텍스트) |
| 검색 | 도구가 `Retrieve`에 `overrideSearchType = HYBRID`, `numberOfResults = 30` |
| 필터 | 도구가 강제: `valid_from ≤ as_of`(`lessThanOrEquals`) AND `valid_to > as_of`(`greaterThan`) AND `doc_status = final` + 질의 처리가 뽑은 `agency`·`doc_type`(`09-retrieval-agent.md`) |
| 수집 | `StartIngestionJob` 실행당 1회(증분 동기화) |
| 데이터 소스 삭제 정책 | `RETAIN`(받은 05). 삭제 때 사람이 KB·데이터 소스를 직접 확인한다 |

- KB는 Aurora DDL 뒤에 만들어지게 의존을 건다(받은 P05 메모). CDK는 `DataStack`에 KB·데이터 소스를 덧붙인다.
- 숫자 필터 + HYBRID 동시 동작은 해당 작업 단계에서 확인한다. 안 되면 도구 후처리(확인 필요).
- 모델 ID·리전·ARN·계정 ID는 하드코딩하지 않는다(받은 P05).

### 12.2 KB 적재 후 스모크 (적재-R19)

`eval/kb_smoke.py --run-id <run_id>`(제안). 사람이 적재 뒤 바로 돌린다. 1차는 SF 상태가 아니라 스크립트다. 질의 파일은 `eval/smoke_queries.yaml`.

| 검사 | 통과 기준 |
| --- | --- |
| 실패 문서 | 수집 작업 통계 `numberOfDocumentsFailed = 0` |
| 자기 검색 | 표본 조각 10개를 자기 본문(헤더 빼고 앞 300자)으로 Retrieve → 자기 `clause_ver_id`가 1위(10/10, 시작값 0.95 이상) |
| 기관별 질의 | 기관마다 표본 질의 1개(`eval/smoke_queries.yaml`)에 결과 1건 이상 |
| 필터 | `as_of = 오늘` 필터로 `valid_to < 오늘` 조각이 안 나옴 |

- 하나라도 어긋나면 에이전트 단계(`09-retrieval-agent.md`)로 넘어가지 않는다.
- 실제 KB 수집·Retrieve는 사람이 WSL에서 한다. 에이전트는 스크립트와 단위 테스트까지 만든다.

## 13. 무효화 — 범위 구분 (받은 07 §18·§0, 받은 P05, 받은 03 §2.3)

- 1차 범위(받은 07·P05 기준): 만드는 것 없음. 받은 P05 "하지 않을 것"에 무효화가 있다. 1차에 이미 있는 것은 `doc_status = final` KB 필터와 `LATEST` 재계산 코드뿐이다.
- 2차 범위(Q09): 매니페스트 `action: invalidate` 경로 전부(§17.2). 3차 R10: 간선 invalid + 구간 닫기 + SUPERSEDES 다시 잇기, Map B 재비교, 정정 메일(§18).
- 받은 03 §2.3·받은 01 F4-06은 무효화를 [1차]로 적는다. 받은 07 §0·§18·P05·P10 Q09는 2차다. 이 문서는 받은 07 원문대로 2차에 두고 어긋남을 열린 질문 2에 적는다(`04-data-model.md` OQ-2와 같은 질문).
- 무효화한 판의 파일은 curated에서 삭제하고(KB 수집 때 벡터도 빠짐), `raw/`·`parsed/`는 지우지 않는다.

## 14. 2차 파싱 추가 [2차 Q06] (받은 07 §14)

| 항목 | 규칙 |
| --- | --- |
| 스캔 쪽 Textract | 쪽별 글자 수 기준 미만 쪽만. SF가 `StartDocumentAnalysis`(LAYOUT + TABLES) → Wait 루프 → `GetDocumentAnalysis`. 결과 `parsed/…/{file_sha}/_ocr/textract.json`을 파일당 1번(재파싱 때 안 부름). `amazon-textract-textractor`로 블록 변환. 페이지 평균 신뢰도 기준 미만이면 검토 `ocr_low_conf`. 스로틀 시 동시 수를 낮춤(받은 P10 Q06) |
| 표 → 행 | 다단 머리행은 왼쪽 값 이어받기 · 쪽 넘김으로 첫 칸 빈 행은 앞 행에 붙이기 · 반복 머리행 버리기 · 기호 행렬(○·×)은 뜻을 열 이름으로. 행 키 `r.{표}.{행}`, method `table_rows` |
| 줄바꿈 하이픈 | 줄 끝 하이픈으로 이은 낱말이 같은 문서에 따로 나오면 붙임 |
| 신구조문 대비표 | 이름 표시 + 줄 머리 「제N조(」 5개 이상 + `-`·`+` 줄 5개 이상 → KB에서 빼고 `clause_change` 근거·개정 골든셋 정답으로만. 문서 키 `~compared` |
| 개요식 번호 | 제목 줄 로마자·대문자 표지가 2개 이상이고 점 번호보다 많으면 `outline` 방식. 발췌 문서는 `parts_only` |
| 검토한 판 | 문서 행 `reviewed_hash`와 다르면 조항 메타 `rules_reviewed: false` |
| 작은 규칙 | 자리표시 `○○`·`△△` → `[값]` · 체크 상자·기입란 정리 · 짧은 서식 통째 1조각 · 칸만 있는 웹페이지는 `칸 이름: 값`(`webpage`) · 영·한 아닌 번역 블록 KB 제외 |

- `blocks.src.adapter = textract`와 `ocr_conf`, `report.scan_pages`가 이때 채워진다. `parser_version`에 `+textractor-{v}`가 붙는다(§7.1).
- 증거: 스캔 쪽이 섞인 PDF 골든셋 통과, 두 번째 파싱 때 Textract를 다시 부르지 않음(§17 수용 기준).

## 15. 일반 규칙 대체 경로와 parse-ci [2차 Q07] (받은 07 §15, 받은 11 §11)

- 조항 수가 `expected_clauses`의 절반 미만(또는 0)이면 `whole`·번호 사슬 일반 규칙으로 다시 파싱 → 결과 `method: baseline` → 검토 `rules_mismatch`. 두 배를 넘는 건 그대로 둔다(글은 다 있고 구조만 잃음).
- 1차 범위 어긋남(받은 P04는 기본 재분할을 1차에 둠) → 열린 질문 4.

| parse-ci 항목 | 규칙(받은 11 §11, `12-eval.md`가 정본) |
| --- | --- |
| 골든셋 | 문서 6~8개: 식약처 고시 HWPX · 예전 고시 HWP5 · 게시판 PDF · 행정규칙 API XML · eCFR 21 CFR 211 일부 · EMA·WHO PDF 각 1 · 스캔 쪽 섞인 PDF |
| 정답(제안) | `tests/golden/parse/{case}/source.*` + `expected.yaml`(`clauses: [{clause_key, start_text 앞 30자, text_sha?, n_tables, merged_cells}]`, `scan_pages: []`) |
| 분리 · 만드는 법 | 수정용과 검증용 분리. Claude 초안 → 사람 검수. 검수 전 정답은 `status: draft` |
| CI | `.github/workflows/parse-ci.yml`: 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/`을 바꾸는 PR에서 AWS 없이(스캔 쪽은 `_ocr` 픽스처) 기준 미달이면 실패 + 스키마 검사 |

## 16. 적재 SF 2차 — Map B · Glue 3종 [2차 Q08] (받은 07 §16, 적재-R10)

```text
검사·잠금 → Map A(Distributed, 동시 5) → Map B(문서마다, 판 순서) → kg-propose → abox-load → curated-build
→ [건수 게이트] → KB 수집 → 마무리(개정 알림 SNS · 잠금 해제 · 완료 이벤트)
```

| 상태 | 실행 주체 | 입력 → 출력 | 실패 |
| --- | --- | --- | --- |
| Map B | Map(문서마다 병렬, 문서 안은 판 순서) + Lambda `rqa-compare-lambda`(제안, 역할 `rqa-parse-lambda`) | 이전 판과 조항 비교: 같은 `clause_key` → 번호, 아니면 유사도 → 애매한 것만 LLM. 바뀐 조항만 LLM 분류(substantive·editorial)·요약·근거 → `staging/change/run_id=…/` | 2회 · 낮은 신뢰도 검토 `change_low_conf` |
| kg-propose | Glue `rqa-glue-kg-propose` | `08-graph.md` §9 | 1회 |
| abox-load | Glue `rqa-glue-abox-load` | 1차 `glue/abox_load.py` + `clause_change` 적재 + 판 판정 → 레지스트리 + TBox 게이트(`08-graph.md`) | 1회 · TBox 위반 검토 |
| curated-build | Glue `rqa-glue-curated-build` | 1차 `glue/curated_build.py` + 무효화 판 파일 삭제 | 1회 |
| 마무리 | SDK 통합 | 개정 알림 SNS · 잠금 해제 · EventBridge 완료 이벤트 | — |

- `meta.clause_change` 칸(적재-R13, DDL `04-data-model.md` §4.2): `clause_key` · `from_ver` · `to_ver` · `change_type`(`modified`·`added`·`deleted`·`renumbered`) · `match_method`(`number`·`similarity`·`llm`) · `match_score` · `change_class`(`substantive`·`editorial`) · `summary` · `evidence_from` · `evidence_to` · `model` · `prompt_version` · `confidence` · `run_id`(+ 제안 칸 `doc_id`·`created_at`). 키 `(clause_key, from_ver, to_ver)` upsert. 안 바뀐 조항은 저장 안 함. 번호만 바뀐 건 `renumbered` + `editorial`.
- 판 판정: 실질 변경 1개 이상 → `REVISED`(`SUPERSEDES`·알림), 편집만 → `EDITORIAL`(알림 없음), 0개 → `UNCHANGED`.
- Map B·kg-propose LLM 입력: 조항 본문은 구분 태그 안 데이터로만, 정해진 JSON만 받음, 도구 권한 없음. 프롬프트는 `prompts/`에 명세로.
- Glue 3종 분리 때 코드는 그대로이고 작업만 나눈다. 증거: 판 2개 문서의 `change_type` 산출, `rqa-load`와 같은 결과(지문 대조)(받은 P10 Q08).
- 사유 요약(`06-collect-dates.md`)은 abox-load 뒤 같은 SF에서(제안: curated-build와 병렬 Lambda).

## 17. 적재 게이트·개정 알림·무효화·G3 [2차 Q09] (받은 07 §17·§18)

### 17.1 적재 게이트 전부 (적재-R19)

| 장치 | 규칙 |
| --- | --- |
| 건수 게이트 | curated-build 끝에 출처별 조항 수가 직전 실행보다 10% 넘게 줄면 `StartIngestionJob`을 안 부르고 운영 알림, result_code `LOAD_HELD`. `parsed_prefix`는 그대로 |
| 변경분만 쓰기 | 조항 파일 내용 해시가 같으면 다시 쓰지 않음(1차부터). 사이드카만 바뀐 판이 재임베딩되는지는 해당 작업 단계 통계로 확인 |
| 적재 지문 | 3차 `parse_snapshot`의 `fingerprint`(R03). 2차는 `summary.json`에 문서별 `{file_sha, n_clauses, content_hash}` |
| 호출 규율 | 스로틀은 SF Retry(BackoffRate 2, MaxAttempts 4). 일일 한도 초과는 재시도 없이 실행 실패 |
| 쓰기 대상 보호 | CDK context `allowed_accounts` + 1번 상태의 계정 비교(1차부터) |
| 스모크 | §12.2를 SF 마지막 상태(Lambda)로 옮김 + "현행 KB에 신구조문 대비표 0" 추가 |

### 17.2 무효화 (적재-R17)

| 단계 | 하는 일 |
| --- | --- |
| 입력 | 매니페스트 항목 `action: invalidate` + `reason`(수집 `reprocess` 또는 검토함이 만든 JSON을 사람이 CLI로). `force_reprocess: true`면 내용 해시가 같아도 다시 파싱·적재(upsert) |
| 레지스트리 | `doc_status = invalid` + `reason`, `LATEST` 다시 계산 |
| curated-build | 그 판 조항 파일 삭제 → KB 수집 때 벡터도 빠짐 |
| KB 필터 | `doc_status = final` 필터가 한 번 더 막음 |
| abox-load | 그 판 `kg.node`·`meta.clause`에 `doc_status = invalid` 표시만 |
| 보관 | `raw/`·`parsed/`는 지우지 않음 |

### 17.3 개정 알림 SNS와 G3

- 개정 알림: 새 버전 + 실질 변경만, `clause_change` 요약을 담는다. backfill·재처리 때는 끈다. `notified_at` 조건부로 재시도 때 두 번 안 간다. 토픽 `rqa-revision`, 게시 주체는 `rqa-sfn-ingest`뿐. 알림 형식은 `12-eval.md`(받은 11).
- Guardrails G3: `rqa-ingest-guard`(Standard tier, 프롬프트 공격 필터만). `trust`별로 `api_official`은 건너뜀, `web_official`은 문서 묶음, `untrusted`는 조항마다. 탐지된 묶음의 조항만 검토 `guardrails` + KB 보류. 작업 ID는 받은 01 F4-23 기준 Q09이나 다른 문서는 Q09 또는 Q14로 적는다 → `14-delivery-plan.md`에서 정함.
- 증거: 게이트별 테스트 · 의도적으로 10% 넘게 줄인 실행이 `LOAD_HELD` · 무효화한 판이 KB 검색·`meta.clause` 조회에서 안 나옴 · 실질 변경이 있을 때만 메일 1통 · G3 탐지 조항만 검토로 가고 나머지는 적재.

## 18. 3차 [R03 · R06 · R07 · R10] (받은 07 3차, 받은 14 §1)

| ID | 이름 | 이 문서와 닿는 곳 | 끝났다는 증거 | 의존 |
| --- | --- | --- | --- | --- |
| R03 | 실행 이력 레이크: S3 Tables `crawl_history`·`parse_snapshot`(Iceberg, `run_id` 키, `MERGE INTO`) + Athena 워크그룹 + 적재 지문 `fingerprint` | §17.1 지문 | 과거 시점 조회 1회 · 지문 대조로 적재 게이트 동작 | Q09 |
| R06 | 파서 비교 실습: KB 기본 파서 · FM 파서 · Docling · (로컬) PaddleOCR-VL·MinerU를 파싱 골든셋으로 비교 | §15 골든셋 | 파서별 경계 F1·누락·표 불일치 표 1장 | Q07 |
| R07 | 비교 KB: S3 Vectors 기반 `rqa-kb-compare`(다른 임베딩, 예 Cohere Embed v4) + API `kb=compare` + 웹 토글 | §12.1 | 같은 골든셋을 main·compare로 돌린 r@5·비용 비교 | Q11 |
| R10 | 그래프 되돌리기 + 무효화 정리: 실행별 차이로 되돌리기 · 간선 invalid · 구간 닫기 · SUPERSEDES 다시 잇기 · Map B 재비교 · 정정 알림 | §17.2 | 일부러 넣은 잘못된 판을 무효화 → 사슬이 원래대로, 정정 메일 1통 | Q09·Q10 |

- 받은 07 3차 이름 중 contextual retrieval 실험은 실험 항목(X)이다. 3차 R 번호는 받은 14 §1 기준이다.

## 19. 구현 순서와 테스트 포인트

### 19.1 받은 PR 단위 → 작업 매핑 (받은 07 구현 순서 · P04 · P05 · P10)

| 받은 PR | 내용 | 작업 |
| --- | --- | --- |
| P1~P3 | 계약 확인 + `ingest/parse/adapters/*.py` + 분할 `ingest/parse/split/{law_kr,law_cfr,numbered,whole}.py` + `config/clause_rules.yaml` + 품질 검사 `ingest/parse/quality.py`(각각 테스트) | P04 |
| P4 | 파싱 Lambda 핸들러 + Dockerfile(RIE 스모크 HWPX·PDF 1건씩, 사람이 WSL) | P04 |
| P5 | `rqa-manifest-lambda` | P05 |
| P6~P7 | `glue/abox_load.py`(레지스트리·유효 구간·`meta.clause`·그래프) → `glue/curated_build.py`(헤더·조각·표·사이드카) | P05 |
| P8~P9 | `glue/load.py` + `rqa-ingest` ASL → `eval/kb_smoke.py` + `eval/smoke_queries.yaml` | P05 |
| P10 · P17 | Map A Distributed Map + Textract 분기 + `_ocr` 재사용 · §14 보강 규칙 + §15 대체 경로 | Q06 · Q07 |
| P12~P13 | Map B `rqa-compare-lambda` + `meta.clause_change` → `rqa-load`를 Glue 3종으로 분리(코드 그대로) | Q08 |
| P11 · P14~P16 | Guardrails G3 Lambda 단계 · 건수 게이트·스모크 상태·`LOAD_HELD` · 개정 알림 SNS · 무효화 경로 | Q09 |

- 받은 PR 번호 P1~P17은 받은 07 안의 PR 단위이며 작업 ID P04·P05와 다르다. 브랜치는 리포 정책대로 `feat/p04-parse` · `feat/p05-ingest-kb-graph`(받은 P04·P05의 `p04-parse` 꼴을 바꿈), PR 대상은 `develop`.

### 19.2 테스트 포인트

| 대상 | 확인 | 작업 |
| --- | --- | --- |
| 어댑터 3종+`html` | `kordoc` 출력 픽스처·합성 XML·텍스트·PDF로 blocks 스키마 통과 | P04 |
| 분할·`clause_key` | method별 키 예(§5 표) 전부 + 정규화 규칙(`12조`·`제 12 조`·`§ 211.68`) + `doc_id` 꼴(예 `GMP고시` 아님) | P04 |
| 품질 검사 | 조항 수 ±10%·급감·번호 건너뜀·빈 조항·누락·표 불일치 각각이 올바른 `kind`를 냄 | P04 |
| 재현성 | 같은 입력 두 번 → `parser_version`·`text_sha` 같음. 로컬 파싱 CLI 이름은 세션이 정하고 보고 | P04 |
| 핸들러 | `moto` S3. 이미 있는 `report.json`이면 재파싱 안 함 | P04 |
| 변환 순수 함수 | 조항 → 행, 간선, 사이드카. Data API 가짜 어댑터 | P05 |
| 유효 구간 | 구간 겹침 0 · 현행 판 1개 · 수집일이 시작일로 안 쓰임 · `window_state` 4종 · 같은 날짜 `.rN` 순 | P05 |
| 사이드카 | 필드 전부 · 날짜 정수 · `piece_no` | P05 |
| 멱등 | 같은 매니페스트 두 번 → `meta.clause`·`kg.node`·`kg.edge`·curated 파일 수 그대로 | P05 |
| CDK | `DataStack`에 KB·데이터 소스, `IngestStack`에 SF·Glue 작업 존재(`cdk synth`까지) | P05 |
| 게이트 | 10% 감소 → `LOAD_HELD`·KB 수집 안 불림 · 알림 1회 · 무효화 판이 검색에서 빠짐 | Q09 |

- 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만 둔다. 수집 원문(`raw/`·`parsed/`·`curated/`)은 리포에 넣지 않는다(받은 13 §2).
- 골든셋 원문 6~8개는 사람이 구해 `tests/golden/parse/`에 둔다. 없으면 합성 픽스처로 단위 테스트만 하고 정답은 사람이 검수한다(받은 P04).
- 자동 테스트에서 외부 규제 사이트·AWS를 부르지 않는다. 컨테이너 빌드·RIE 스모크·표본 적재·KB 수집·HYBRID Retrieve 1회는 사람이 WSL에서 한다.

## 20. 열린 질문

받은 문서끼리 어긋나는데 우선순위 사슬로도 정해지지 않는 것. 이 문서는 정하지 않았다. 정해지면 D-번호로 기록하고 본문을 고친다.

| # | 질문 | 어긋난 곳 | 필요한 때 |
| --- | --- | --- | --- |
| 1 | `parser_version` 꼴 | 받은 03 §6: `parse-{코드}+kordoc-{버전}+rules-{clause_rules 해시 8자}` / 받은 07 §7: `+pdfplumber-{v}` 포함. S3 불변 경로에 들어간다 | P04 전(`04-data-model.md` OQ-1) |
| 2 | 무효화를 어느 작업에서 만드나 | 받은 03 §2.3·받은 01 F4-06: 1차 / 받은 07 §18·받은 P05·받은 P10 Q09: 2차 | P05 전(`04-data-model.md` OQ-2) |
| 3 | `open_no_start` 판의 `valid_from` 값 | 받은 03 §3.3은 `NOT NULL` / 받은 07 §10은 수집일을 안 씀 / 받은 08은 오늘 기준 질의에서 유효 | P05 전(`04-data-model.md` OQ-7) |
| 4 | 조항 수 급감 때 baseline 재분할이 1차인가 2차인가 | 받은 P04: 1차에서 재분할 + 검토 / 받은 07 §6·§15: 1차는 재분할 없이 안 싣고, 대체 경로는 2차(받은 P04도 "고도화"는 2차) | P04 전 |
| 5 | KB 사이드카 2차 추가 필드에 `rules_reviewed`를 넣나 | 받은 03 §5: `codes`·`dup_group`만 / 받은 07 §11-4: `rules_reviewed`도 | Q06·Q11(`04-data-model.md` OQ-6) |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 날짜 표기 | 받은 07 §7 "12/7 RIE 스모크", §11-3 "12/8에 800과 비교", §17 "12/7 통계" | "P04 머지 뒤 WSL" · "해당 작업 단계" | 받은 13 §1, `AGENTS.md` 4절 |
| 브랜치 이름 | 받은 P04 `p04-parse`, 받은 P05 `p05-ingest-kb-graph` | `feat/p04-parse` · `feat/p05-ingest-kb-graph` | `docs/inputs/README.md` 2절 |
| `clause_key` 둘째 마디 | 받은 P04 메모의 예 `MFDS/GMP고시/제12조의2` | 레지스트리 `doc_id` | 받은 03 §6, 받은 07 §4 |
| 사이드카 `trust` | 받은 07 §11-4 예에 없음 | 받은 03 §5 표를 따라 1차에 포함(`04-data-model.md` §6) | 받은 12 우선순위(03 → 07) |
| 2차 OCR 검토 kind | 받은 07 §14 `ocr_confidence` | `ocr_low_conf` | 받은 03 §3.6 kind 표가 정본(받은 12 우선순위 03 → 07) |
| 2차 method 값 | 받은 04 §3 enum에 `outline`·`parts_only` 없음, 받은 07 §3·§14는 사용 | 덧붙이기로 enum에 추가(계약 변경은 Q06 작업에서 확인) | 받은 13 §4 덧붙이기 원칙 |
| 적재 마무리 | 받은 05 §3.5의 `rqa-ingest-finalize` Lambda | 없음(SF SDK 통합) | 받은 12 #7 |
| 건수 게이트 | 받은 05 §3.5·받은 01 F4-04가 1차 | 2차(§17) | 받은 12 #6 |
| 산출물·기록 위치 | `aidlc-docs/`, `docs/design/` | `aidlc/`, `docs/inputs/design/` | `docs/inputs/README.md` 2절 |
| 보강 제안(결정 필요) | `rqa-ingest` 1번 상태가 항목을 건너뛰는 기준은 `ingested_at` + `parsed_prefix` 같음뿐 | 바꾸지 않음. 파서 버전만 바뀐 재파싱 요청을 구분할 `force_reprocess` 사용 규칙을 두자는 의견 | 같은 `parsed_prefix`라도 `rules_reviewed` 갱신이 필요할 수 있다 |
| 보강 제안(결정 필요) | 받은 07 §11-3 토큰 추정(한국어 글자 × 1.0, 영어 ÷ 4) | 바꾸지 않음. 실제 임베딩 토크나이저 기준으로 상한을 재는 테스트를 두자는 의견 | 1,500토큰 상한이 추정이라 조각 수가 흔들린다 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| `kordoc` 버전·HWPX·PDF 파싱 품질, 컨테이너 ARM64 빌드 | P04 머지 뒤 | 사람이 WSL에서 `docker buildx` + RIE 스모크 1건씩 |
| 파싱 Lambda 메모리 3,008MB · 900초 · `/tmp` 4GB | P04 뒤 | 표본 실행에서 실측(시작값(추정)) |
| `.txt.metadata.json` 파일 이름 규칙이 KB 데이터 소스와 맞는지 | P05 뒤 | 표본 적재 후 KB 문서와 대조 |
| KB 숫자 필터 + HYBRID 동시 동작 | P05 뒤 | 사람이 `Retrieve` 1회. 안 되면 도구 후처리 |
| 조각 상한 1,500토큰 vs 800 | P05 뒤 | 같은 골든셋으로 비교 |
| 사이드카만 바뀐 판이 재임베딩되는지 | P05 뒤·Q09 | 수집 작업 통계 |
| Glue Python Shell 1 DPU·Data API 묶음 크기 200 | P05 | 표본 적재 시간 실측(시작값(추정)) |
| 의존성 라이선스(`docs/licenses.md`) | P04 | 표 작성 |
| `clauses.json` `method` enum에 `outline`·`parts_only` 추가 | Q06 | `05-contracts.md`에 덧붙이기로 기록, 바꿔야 하면 멈추고 묻기 |
| 열린 질문 1~5 | 각 "필요한 때" | 사람이 정하고 D-번호로 기록 |

## 수용 기준

- [ ] [1차 P04] 표본의 `kind = regulation` 문서마다 `report.json`이 있고 조항 수·누락·표 불일치·스키마 결과가 있다. 모든 `clauses.json`이 스키마를 통과하고 `clause_key`가 §5 테스트를 통과한다.
- [ ] [1차 P04] 같은 입력을 두 번 파싱하면 `parser_version`·`text_sha`가 같다.
- [ ] [1차 P05] 같은 매니페스트로 `rqa-ingest`를 두 번 돌려도 `meta.clause`·`kg.node`·`kg.edge`·curated 파일 수가 그대로다. 중간 실패 뒤 재실행하면 남은 항목만 처리된다.
- [ ] [1차 P05] 같은 문서 판 구간이 겹치지 않고 현행 판이 문서마다 1개다. 잠금 상태의 두 번째 실행은 `LOCKED`로 끝난다.
- [ ] [1차 P05] 사이드카 예가 `04-data-model.md` §6의 칸을 모두 가진다. `cdk synth`가 KB·SF·Glue 작업을 포함한다.
- [ ] [1차 P05] 사람이 돌린 `eval/kb_smoke.py`의 네 검사가 통과한다.
- [ ] [2차 Q06] 스캔 쪽 PDF에서 Textract가 그 쪽만 부르고 두 번째 파싱 때 다시 부르지 않는다.
- [ ] [2차 Q07] 기준 미달 PR이 parse-ci에서 실패한다.
- [ ] [2차 Q08] 개정 전후 판 문서에서 `meta.clause_change` 행과 판 판정이 나오고, Glue 3종 결과가 `rqa-load`와 같다.
- [ ] [2차 Q09] 10% 넘게 줄인 실행이 `LOAD_HELD`로 끝나고 KB 수집이 안 불린다. 무효화한 판이 검색·`meta.clause`에서 안 나온다. G3 탐지 조항만 검토로 간다. 개정 알림은 실질 변경이 있을 때 한 번만 간다.
- [ ] [3차] R03·R06·R07·R10의 증거(§18)가 각 작업에서 나온다.
