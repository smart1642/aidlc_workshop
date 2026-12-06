# 07 파싱·적재·KB

> 매니페스트로 들어온 판을 조항으로 나누고 Aurora(`meta.clause`·그래프)·`curated/kb/`·Bedrock KB에 싣는 규칙을 정한다: 어댑터와 조항 분할, `clause_key` 문법, 품질 검사, 적재 SF와 Glue `rqa-load`, 유효 구간, curated 조각과 메타데이터, KB 구성과 스모크, 2차 게이트·Map B·무효화, 3차 이름.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 형식 우선순위·어댑터 · 공통 블록 → 조항 분할 규칙 · `clause_key` 조항 경로 문법 · `clauses.json`·`report.json` 핵심 · 품질 검사 · 파서 버전 · 적재 SF `rqa-ingest`(1차 단순형·2차) · Glue `rqa-load`와 2차 3종 분리 · 유효 구간 계산 · curated 파일·조각·맥락 헤더·`.metadata.json` 채우기 · KB 구성·스모크 · 적재 게이트·무효화 · 파싱 골든셋 CI 연결 · 3차 이름 | 테이블 DDL·S3 접두사·ID 규칙 전체·`.metadata.json` 필드 정본(→ `04-data-model.md`) · `blocks`·`clauses`·`report`·`manifest` 스키마 본문(→ `05-contracts.md`) · CDK·IAM(→ `13-infra-security-ops.md`) · 그래프 노드·간선·`revision_chain`(→ `08-graph.md`) · 검색 도구·에이전트(→ `09-retrieval-agent.md`) · 파싱 골든셋 형식과 CI 게이트 계산(→ `12-eval.md`) · 수집·날짜 식별 모듈(→ `06-collect-dates.md`) · 판정 전체(→ `02-resolutions.md`) · 작업 순서 전체(→ `14-delivery-plan.md`) · 테스트 전략(→ `15-test-strategy.md`) |

근거: 받은 07 전체 · 받은 12 #1·#3·#6·#7·#19·#20 · 받은 13 §2·§4·§5 · 받은 P04 · 받은 P05 · 받은 P10(Q06~Q09) · 받은 14 §1 · 받은 03 §1·§3.3~§3.6·§5·§6 · 받은 04 §2~§4 · 받은 05 §3.5·§5.3 · 받은 08 §3 · 받은 11 §11 · 받은 판단 0절·B4 · `10-graphrag-review.md` GR-01·02·03·16·20 · D-022 · D-037 · D-039~D-050 · D-074~D-076 · D-092 · D-094 · D-095 · D-099 · D-101 · D-102 · D-103

## 0. 한눈에

| 순서 | 작업 | 흐름 |
| --- | --- | --- |
| [1차] | P04 · P05 | `rqa-ingest`: 매니페스트 검사 → 계정 검사 → 잠금(`LOCK#INGEST`) → Map A(판마다 `rqa-parse-lambda`: 어댑터 → blocks → 분할 → clauses·report) → Glue `rqa-load`(문서 단위 재계산: 유효 구간 · `meta.clause` · kg 3간선 · 차집합 닫기 · `review.item` · curated 조각+사이드카 · 레지스트리 확정) → KB 수집 1회(`kb_changed > 0`일 때) → `ingested_at` 표시 → 잠금 해제 → (사람) `eval/kb_smoke.py` |
| [2차] | Q06~Q09 | + 스캔 쪽 Textract·표 규칙 전부(Q06) · 일반 규칙 대체 경로 + parse-ci(Q07) · Map B 조항 비교 + `meta.clause_change` · Glue 분리(abox-load·curated-build, Q08. kg-propose는 Q10 U3) · 적재 게이트 전부 · 개정 알림 SNS · 무효화 · 적재 Guardrails G3(Q09) |
| [3차] | R03 · R06 · R07 · R10 | 이력 레이크 · 파서 비교 · 비교 KB · 실행별 되돌리기·정정 알림 |

- 조항 하나 = 비교·인용의 최소 단위. `clauses.json`은 조항을 통째로 두고, 조각 나누기는 curated에서만 한다(§11).
- `clause_key`는 원문 표기 꼴(`211.100(a)`, `제12조의2`)이다. 점 문법(`211.100.a`)은 ID가 아니라 `codes`에만 쓴다(받은 12 #1).
- 과거 판도 `meta.clause`·KB에서는 `doc_status = final` 그대로 두고 유효 구간으로만 가른다(받은 12 #3). 폐지된 문서의 판도 `final`이고 `valid_to` = 폐지일로 닫는다. `withdrawn`은 레지스트리 `DOC`·`LATEST`와 Regulation 노드 `props.lifecycle`에만 쓴다(D-099).
- 건수 게이트(10% 감소 보류)는 2차다. 1차는 문서 단위 닫기 가드(§9)와 KB 적재 후 스모크로 지킨다(받은 12 #6).
- 적재 마무리는 전용 Lambda 없이 SF SDK 통합으로 한다. `rqa-ingest-finalize` Lambda는 만들지 않는다(받은 12 #7).
- 에이전트(Claude)는 AWS와 외부 규제 사이트를 호출하지 않는다. 코드·단위 테스트·`cdk synth`까지. 컨테이너 빌드·RIE 스모크·KB 수집·Retrieve는 사람이 로컬(WSL)에서 한다(`AGENTS.md` 7절).
- 숫자 기준은 시작값이고 `config/thresholds.yaml`의 키(본문 괄호 안)로 둔다. 읽기는 `rqa_common.config.thresholds()`, 바꾸면 값과 이유를 `docs/worklog.md`에 한 줄.

## 1. 만드는 순서와 작업 ID

| 순서 | 작업 ID | 이 문서의 내용 | 구현 조각(§19.1) | 머지 뒤 확인(D-037) |
| --- | --- | --- | --- | --- |
| [1차] | P04 | 어댑터 4종 · 공통 블록 · 분할 규칙 · `clause_key` 정규화 · 품질 검사 · `report.json` · 파싱 Lambda 핸들러·Dockerfile (§2~§7) | PI-01~PI-04 | 단계 S3 |
| [1차] | P05 | `rqa-manifest-lambda` · `rqa-ingest` SF · Glue `rqa-load` · 유효 구간 · curated · KB · `eval/kb_smoke.py` (§8~§13) | PI-05~PI-09 | 단계 S4·S5 |
| [2차] | Q06 | Textract · 표 규칙 전부 (§14) | PI-10 · PI-17 | — |
| [2차] | Q07 | 일반 규칙 대체 경로 · parse-ci (§15) | PI-18 | — |
| [2차] | Q08 | Map B · `meta.clause_change` · Glue 분리(abox-load·curated-build) (§16) | PI-12 · PI-13 | — |
| [2차] | Q09 | 적재 게이트 전부 · 개정 알림 SNS · 무효화 · 적재 Guardrails G3 (§17) | PI-11 · PI-14~PI-16 | — |
| [3차] | R03 · R06 · R07 · R10 | 이름·증거만 (§18) | — | — |

- 1차·2차는 "만드는 순서"다. 최종 상태는 2차까지 들어간 것이다(받은 13 §4).
- P04는 P02에만 의존한다(P03 ∥ P04). 날짜 확정(§3 6단계)은 P02의 자리 함수 `identify_dates`를 부르고, P03이 그 함수를 채운다(D-102). 병합 뒤에는 P03 엔진을 그대로 부른다(`parse-0.2.0`, D-114).
- 머지 뒤 확인은 그 작업의 단계를 다음 배포일에 한다(배포일 묶음 추천 P03·P05·P08 뒤, D-037 · D-102).
- 1차의 예외(건수 게이트 2차 등)는 해당 Q 작업에서 2차 형태로 바꾼다. 바꿀 때 계약은 덧붙이기만 한다(받은 13 §4).

## 2. 형식 우선순위와 어댑터 [1차 P04] (받은 07 §1)

| 순위 | 형식 | 어댑터 | 1차 | 메모 |
| --- | --- | --- | --- | --- |
| ① | 국가법령 API XML(법령·행정규칙) | `api_xml` | O | 식약처 고시 기본 경로. 조문·항·호·목 요소 그대로 |
| — | eCFR XML | `api_xml` | — | 입력에 21 CFR 본문 행이 없어 1차에 만들지 않는다. `law_cfr`는 enum 값과 합성 픽스처(직접 쓴 짧은 글)로만 둔다. 어댑터는 입력에 행이 생길 때(작업 미정, 3차 후보, D-103) |
| ② | 게시판 HWPX | `kordoc` | O | 자동 번호(`1.` → `가.` → `1)`)를 글자로. XML 직접 파싱 안 함 |
| ③ | 게시판·기관 PDF | `kordoc` 기본, `pdfplumber` 보조 | O | `pdfplumber`는 쪽별 글자 수(스캔 판정)와 `kordoc` 실패 시 대체 |
| ④ | HWP5 | `kordoc` | O | 품질 미달이면 검토 |
| — | HTML 웹 문서 | `html` | O | h1~h4 → heading, p·li → paragraph, table → table. 1차 포함(받은 12 #20) |
| — | 스캔 쪽 | `textract` | 2차 | 1차는 `needs_ocr` 판을 검토로 보내고 텍스트 쪽만 파싱 |

- 문서마다 `formats`의 가장 앞선 형식 1개만 판으로 삼는다(나머지는 첨부). 앞 판과 형식이 바뀌면 검토 `format_changed`를 만들고 흐름은 계속한다.
- 쓰지 않는 것: LibreOffice, PyMuPDF(AGPL). 의존성 라이선스 표 `docs/licenses.md`는 P04 산출물이다.
- `kordoc`은 파싱 Lambda 컨테이너에 Node 24.22.2(Dockerfile `node:24.22.2`, `AGENTS.md` 2.1)와 함께 넣고 `kordoc` Python SDK로 부른다. 이 Node에서 `kordoc`이 돌지 않으면 멈추고 사람에게 묻는다(D-041).
- 어댑터는 `ingest/parse/adapters/{api_xml,kordoc,pdfplumber,html}.py`. `api_xml`은 날짜 필드(`api_fields`)도 함께 뽑아 §3 6단계에 넘긴다.
- `blocks.src.adapter` 값은 `api_xml`·`kordoc`·`pdfplumber`·`textract`·`html` 5값이다(받은 04 §2의 4값에 `html` 덧붙임, 받은 12 #20).

### 2.1 공통 블록 `blocks.json`

정본은 `contracts/blocks.schema.json`(받은 04 §2, 기준선 `05-contracts.md`). 파일은 객체 `{schema_version, doc_id, file_sha, parser_version, blocks[]}`. 한 항목 예:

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
| `page` | 쪽 번호. 쪽이 없는 형식(XML·HTML)은 전부 `1` |
| `table` | 병합 셀을 살린 HTML(`rowspan`·`colspan`) |
| `ocr_conf` | (2차 Q06) Textract 블록 신뢰도 |
| 검사 | 어댑터 직후 스키마 검사 ①. 실패 = 판 실패 → 검토 `parse_below` |

## 3. 파싱 Lambda `rqa-parse-lambda` [1차 P04] (받은 07 §2)

| 항목 | 내용 |
| --- | --- |
| 실행 | 컨테이너(Python 3.12 + Node 24.22.2 + `kordoc`, ARM64). 판 1개 = 호출 1번. 메모리 3,008MB · 제한 900초 · `/tmp` 4GB 시작값(CDK context, 추정) |
| 입력 | 매니페스트 항목 1개 + `ingest_run_id` + 같은 `doc_id` 묶음의 항목 목록(`.rN` 번호용, §8.2 Map A). 꼴 `{"item": {…}, "ingest_run_id": "ingest-…", "group": [{…}]}`(D-114) |
| 읽기 | `raw/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json`(화면 본체면 `page.s3_key`의 화면 HTML도), `sources.yaml`(번들), `clause_rules.yaml`(번들), 레지스트리 판 항목(Query), 같은 묶음에서 먼저 처리한 항목의 `clauses.json` 머리 |
| 쓰기 | `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/{blocks,clauses,report}.json`(불변, 있으면 건너뜀) + 검토 줄 `staging/review/run_id={ingest_run_id}/{doc_id}.{file_sha}.jsonl`(판마다 한 파일, D-102) |
| 반환 | 판 요약(8단계). SF가 `staging/parse/run_id={ingest_run_id}/results.json`에 모아 쓴다(받은 03 §1: 쓰는 주체 = 적재 SF) |
| 하지 않는 것 | Aurora 쓰기(검토 줄은 Glue가 넣음) · `.metadata.json` 만들기 · 레지스트리 쓰기(1차는 Glue가 함) · 외부 사이트 호출 |

| # | 단계 | 규칙 |
| --- | --- | --- |
| 0 | 건너뛰기 | 레지스트리에서 판 항목을 찾는다: 매니페스트의 `version_id_provisional`·`content_hash`로 SK를 만들고, 없으면 `begins_with(SK, 'VER#')` Query에서 `file_sha`가 같은 항목. 찾은 SK를 `registry_sk`로 반환에 넣는다. 그 항목에 `ingested_at`이 있고 `parsed_prefix`가 이번 경로와 같으면 `status: skipped`만 돌려주고 끝낸다(중간 실패 뒤 재실행은 남은 항목만 처리). `force_reprocess`로 이 단계를 무시하는 것은 Q09(D-049) |
| 1 | 이미 있음 | 같은 `parsed/…/{parser_version}/report.json`이 있으면 다시 파싱하지 않고 요약만 다시 만든다. 재료: `clauses.json` 머리와 첫 조항(날짜 칸) + `report.json`(`clause_count`·`verdict`·`review_kinds`) + 매니페스트 항목(`doc_status`) + `.meta.json`(`version_label`) |
| 2 | 어댑터 | §2 → `blocks.json` → 스키마 검사 ① |
| 3 | 머리글 | 여러 쪽 위·아래에 반복되는 줄(`parse.header_min_pages: 3`쪽 이상, 같은 위치 ±1줄, 숫자는 `#`로 바꿔 비교) + `parse.header_patterns`·`footer_patterns` → `header_footer` |
| 4 | 분할 | §4 규칙 → 조항 목록 |
| 5 | `clause_key` | §5 문법. 전부 `rqa_common.ids` 검사를 통과해야 한다 |
| 6 | 판 확정 | 수집 때와 같은 입력 묶음으로 `rqa_common.dates.identify_dates`를 다시 호출한다(`06-collect-dates.md` 10절): `api_fields` · `page_html`(`.meta.json` `page.s3_key`) · `text_head`(본문 앞 `dates.text_head_chars` = 6,000자) · `text_tail`(본문 끝 `dates.text_tail_chars` = 3,000자) · `limits`(같은 `dates.*`) · `file_name`(`.meta.json`) · `fetched_at`(D-102). 본문 글은 수집과 같은 추출 함수·자르기로 만들고, `api_fields`는 본문 XML 기본정보에서 읽는다(수집 때의 검색 결과 필드는 저장되지 않음, D-114). → `version_id`·`version_basis`·`published_at`·`effective_at`·`repealed_date` 확정. 같은 날짜 번호: 확정 날짜가 같은 문서의 다른 `content_hash` 판과 같으면 다음 N을 붙인다(처음 겹치면 `.r2`). 비교 대상은 레지스트리 `VER#` 항목의 `version_id`와 같은 묶음에서 먼저 처리한 항목의 확정 `version_id`다. 같은 `doc_id` 묶음은 직렬이라 번호가 겹치지 않고, 이미 적재된 판의 `version_id`는 바꾸지 않는다(`04-data-model.md` 7.3절). 부칙 "다만" → 조항별 `effective_override`(§4.1) |
| 7 | 검사 | §7 품질 검사 → `report.json`, 스키마 검사 ② |
| 8 | 요약(반환) | `{doc_id, source, file_sha, registry_sk, version_id, version_basis, version_label, published_at, effective_at, repealed_date, doc_status, parsed_prefix, parser_version, clause_count, status, review_kinds[]}`. `status`는 `ok`·`review`·`failed`·`skipped` 중 하나 |

- Lambda가 예외로 끝나거나 죽으면(시간 초과·메모리) SF Catch가, 요약 `status`가 `failed`면 Map 안의 Choice가 레지스트리 판 항목 `status = FAILED`를 쓰고(SDK `UpdateItem`, SK = `VER#{version_id_provisional}#{content_hash}`) `{status: failed, doc_id, file_sha}`를 남긴다(`04-data-model.md` 8.1절, D-102). 이 항목의 검토 줄(`parse_below`, reason `parse_failed`)은 Glue가 `results.json`을 보고 만든다(§9 1단계).
- `doc_status`: 매니페스트 값을 쓴다(`sources.yaml` 문서 행 `doc_status` — FDA 초안 가이던스 등 `draft`, 기본 `final`). 폐지된 문서의 판도 `final`이고, 폐지일자는 `repealed_date` → `valid_to`로만 쓴다(§10, D-099).
- 같은 파일·같은 `parser_version`이면 다시 파싱하지 않는다. 쓸 결과는 레지스트리 `parsed_prefix`가 가리킨다(받은 결정 적재-R12).
- S3 읽기·쓰기는 `rqa_common` 어댑터로 하고 테스트는 `moto`로 한다(받은 P04).

## 4. 조항 분할 규칙 [1차 P04] (받은 07 §3)

블록의 `number_label`·`level`을 읽는다. 기관별 `if` 분기를 코드에 늘리지 않고, 경계·키 규칙은 `config/clause_rules.yaml`에 둔다(받은 P04). 이 파일의 스키마는 `contracts/clause_rules.schema.json`이고 로더가 시작할 때 검사한다(D-022).

| method | 출처 | 구조 단위 | 조항 경계 | 조항 단위 | `section_path` 예 |
| --- | --- | --- | --- | --- | --- |
| `law_kr` | LAW, MFDS(API) | 제n조 → 항 → 호 → 목 | API XML 조문 요소 | **조**(항·호·목은 본문 안, 조각은 curated에서 나눔) | `약사법 › 제5장 … › 제38조(…)` |
| `law_cfr` | FDA 21 CFR | Part → § → (a)(1)(i) | eCFR Section 요소, 문단 접두 `(a)` | **§ 아래 첫 단계 문단 `(a)`**. 문단 없는 §는 § 통째 | `Part 211 › Subpart F—… › §211.100 … › (a)` |
| `numbered` | WHO, EMA, MFDS 게시판 파일, ICH | Annex·Chapter → Section → 번호 문단 | 제목 `Annex n`·`Chapter n`, 번호 문단(`1.`, `1.1`, `5.21`), 한국 번호 기호 순서 `1. > 가. > 1) > 가)` | 깊이 `max_depth`까지의 번호 문단(§4.2) | `Chapter 5 Production › 5.21` · `3. › 가. › 1)` |
| `whole` | 규칙 없는 문서 | — | 없음 | 문서 전체 1조항(`h.1`) | — |
| `baseline` | 대체 경로 결과 | `whole`·번호 사슬 일반 규칙 | — | 2차 Q07(§15) | — |

- method 고르는 순서: 문서 행 `parse.method` → 출처 행 `parse.method` → 기본 매핑(`api.kind`가 `law`·`admrul`이면 `law_kr`, `ecfr`이면 `law_cfr`, 그 밖은 `numbered`). 한 출처에 method가 둘 이상인 경우(MFDS API와 게시판 파일, FDA CFR과 가이던스)는 문서 행에 적는다. 문서 행 `parse` 블록은 `sources.schema.json`의 덧붙임이다(→ `06-collect-dates.md`).
- `clauses.json`의 `method` enum은 `numbered`·`law_kr`·`law_cfr`·`webpage`·`table_rows`·`whole`·`baseline`이다(받은 04 §3). 1차가 쓰는 값은 `numbered`·`law_kr`·`law_cfr`·`whole`이다.
- 2차 method: `outline`(FDA 가이던스 `I. > A. > 1.`)·`parts_only`·`table_rows`·`webpage`(§14). `outline`·`parts_only`는 Q06에서 enum에 덧붙인다(MINOR, D-074). 1차에 이 method가 맞는 문서는 문서 행에 `numbered` 또는 `whole`을 적는다. 자동으로 바꾸지 않는다(자동 대체는 Q07).

### 4.1 공통 규칙 (1차)

| 규칙 | 내용 |
| --- | --- |
| 머리글 | `header_footer` 블록은 건너뜀 |
| 가지·삭제 조문 | `제38조의2`, "삭제" 조문은 키 유지. "삭제" 조문(본문이 `삭제`와 날짜 꺾쇠뿐)은 `is_deleted: true`로 두고 KB에 안 넣음 |
| 같은 번호 | 위치(범위 마디)로 구분: 본문 `제1조` / `부칙/제1조` |
| 부칙·별표·서식 | 범위 마디(§5). 부칙은 **그 판 자신의 부칙**만 조항으로 만든다(이 판의 공포번호·공포일과 맞는 부칙). 본문에 함께 실린 옛 부칙은 조항으로 만들지 않고 `report.coverage.known`에 센다(`04-data-model.md` 7.2절). 그 판의 부칙을 가려내지 못하면(번호, 번호가 없으면 공포일로 맞는 부칙이 정확히 1개가 아니면 — 부칙이 하나뿐이어도) 부칙 조항을 만들지 않고 그 판을 검토 `parse_below`(reason `addendum_unidentified`)로(D-114). 조가 있는 부칙은 조마다, 조가 없는 부칙·별표는 통째로 한 조항 |
| 조항 안의 표 | 그 조항 본문에. `tables[]`에 표 HTML 문자열, 본문에는 자리표 `[표 n]`(받은 04 §3) |
| 별표서식(빈 양식) | 첨부 + 제목 항목 1개(`서식{n}`) |
| 그림 | 캡션만 |
| 부칙 시행일 | "다만, 제n조의 개정규정은 …부터 시행" → 그 조항 `effective_override`. 읽는 곳은 **이 판의 공포번호·공포일과 맞는 부칙**뿐이다(옛 부칙의 단서는 이미 지난 날짜). "제5조부터 제7조까지"·나열은 풀어서 적용한다. 항·호 단위 단서, "공포 후 6개월" 같은 상대 기한, 판 시행일보다 이른 날짜는 계산하지 않고 그 판 검토 `effective_parse_fail`(날짜를 만들지 않는다). 1차는 한국 출처만 |
| 번호절 경계(PDF) | "다음 번호"로 가장 길게 이어지는 번호 사슬만 절로. "2 hours"·날짜·References 뒤 번호는 제외. 범위 표지 줄(Annex·Appendix·Part·별표)에서 번호 다시 시작(받은 결정 적재-R18, 1차에 넣음 — 영문 PDF 분할 품질에 필수) |
| 조항 제목 | `section_path` 마지막 마디에(별도 칸 없음) |

### 4.2 method별 세부

| method | 세부 |
| --- | --- |
| `law_kr` | 조 = API XML 조문 단위. 제1조 앞 전문은 `0`. 그 판의 부칙은 범위 `부칙` 하나(§4.1). 별표·서식은 각각 범위 하나 |
| `law_cfr` | 1차 입력에 대상 문서가 없어 합성 픽스처로만 시험한다(D-103). 첫 단계 문단은 직전 첫 단계 문자의 다음 문자일 때만 경계로 본다(`(h)` 다음의 `(i)`는 문자, 그 밖의 `(i)`는 하위 로마자). `(a)(1)`로 시작하는 줄은 `(a)`에 속한다. `(a)` 앞 도입문은 `{part}.{section}` 키의 별도 조항이다 |
| `numbered` | 조항 깊이는 `max_depth`(기본 3, `clause_rules.yaml`). 더 깊은 번호 문단은 부모 본문 안에 둔다. 중간 마디가 제목 한 줄이 아닌 문장을 가지면 자식을 뺀 본문으로 별도 조항, 제목뿐이면 `section_path`에만. 한 범위(문서 또는 범위 마디) 안에서 첫 번호 문단 앞 도입부(EMA Principle 등)는 `0` 하나로 합치고, 번호 사슬 밖 제목 단락(Glossary·References 등)은 `h.{k}`(그 범위 안 등장 순, 1부터) |
| `whole` | 문서 전체 `h.1` |

### 4.3 `section_path` 마디 (GR-20, D-092)

- 마디 = 번호 표지 + 원문이 주는 제목: `제5장 의약품등의 제조`, `제38조(생산 관리의무)`, `Subpart F—Production and Process Controls`, `§211.100 Written procedures; deviations.`. 제목이 없으면 표지만(`(a)`, `5.21`).
- `clause_key`는 번호로만 만들므로 제목이 바뀌어도 키는 그대로다.
- 첫 마디는 문서 제목이다(맥락 헤더에서는 뺀다, §11.2).

## 5. `clause_key` 조항 경로 문법 [1차 P04] (받은 07 §4, 받은 12 #1, D-095)

문법·정규식의 정본은 `04-data-model.md` 7.1·7.2절(받은 03 §6)이다. 이 절은 04의 경로 마디 정규식 `^[0-9A-Za-z가-힣.()-]+$` 안에 들어가는 덧붙임(`별표n의m`·`서식n`·`Appendix`·`Part`·범위 2단·범위만으로 된 조항)만 더하고, 덧붙임은 `05-contracts.md` 장부에 올린다(D-102).

```text
clause_key    = source "/" doc_id "/" loc
clause_ver_id = clause_key "@" version_id          ; version_id = YYYY-MM-DD[.rN]
source        = 출처 코드 (LAW · MFDS · FDA · EMA · WHO · ICH · EC · OTH-{국가})
doc_id        = ^[A-Za-z0-9]([A-Za-z0-9-]{0,62}[A-Za-z0-9])?$   ; 전체에서 유일(대소문자 무시)
loc           = scope | [scope "/"] num            ; scope만 = 그 범위가 통째로 한 조항
scope         = ns ["/" ns]                        ; 범위 마디, 최대 2단
ns            = "부칙"                              ; 그 판 자신의 부칙만(§4.1)
              | "별표" n ["의" m] | "서식" n ["의" m]
              | "Annex" tok | "Appendix" tok | "Part" tok   ; tok = 숫자 · 로마자 · 대문자 1자
num           = method별 번호(아래 표)
마디          = ^[0-9A-Za-z가-힣.()-]+$             ; loc의 마디는 1~4개(04 7.1절), 경로 200자 이하
```

| 종류 | `num` 꼴 | 예 (`clause_key`) |
| --- | --- | --- |
| `law_kr` | `제{n}조[의{m}]` | `LAW/PHARM-AFFAIRS-ACT/제38조의2` · `MFDS/MFDS-GMP-REG/제12조의2` · `MFDS/MFDS-GMP-REG/부칙/제1조` · `MFDS/MFDS-GMP-REG/별표1`(범위만) |
| `law_cfr` | `{part}.{section}[({a})]` | `FDA/21CFR211/211.100(a)` · 도입문·문단 없는 § `FDA/21CFR211/211.100`(1차는 합성 픽스처만) |
| `numbered` 영문 | 점 번호 그대로(로마자·대문자 표지 유지) | `EMA/GMP-P1-Ch5/5.18` · `WHO/TRS1033-A2/Annex2/1.3` |
| `numbered` 한국 | 번호 기호 토큰을 `.`로 이음 | `MFDS/MFDS-GMP-GUIDE/3.가.1)` (`doc_id` 예는 가상) |
| 도입부 | `0` | `EMA/GMP-P1-Ch5/0` |
| 번호 없는 제목 단락 · `whole` | `h.{k}` | `…/h.4` · `…/h.1` |
| 표 행(2차 Q06) | `r.{표}.{행}` | `…/별표1/r.1.3` |

정규화는 아래 순서로 한다. 규칙 값은 `config/clause_rules.yaml`에 둔다.

| # | 규칙 |
| --- | --- |
| 1 | 원문자(①~⑳)는 NFKC 전에 `c1`~`c20`으로 바꾼다(NFKC가 `1`로 접어 다른 단계 기호와 겹침). 적어 둔 규칙이라 결과는 마디 정규식 안이다 |
| 2 | 전각·반각 통일(NFKC), 공백 제거: `제 12 조` → `제12조`, `12조` → `제12조`, `§ 211.68` → `211.68`, `별표 1의2` → `별표1의2`, `별지 제3호서식` → `서식3` |
| 3 | 한국 번호 기호 토큰: 끝의 `.`만 뗀다(`1.` → `1`, `가.` → `가`). `1)`·`가)`·`(1)`·`(가)`는 그대로 |
| 4 | 로마자·대문자 표지는 그대로(대소문자 유지) |
| 5 | 1~4 뒤에도 마디 정규식 밖 글자(`/`·`@`·`#`·`~`·`_`·공백 등)가 남으면 **바꾸지 않는다**. `rqa_common.ids` 검사 실패 = 판 실패 → 검토 `parse_below`(04 7.2절) |
| 6 | 한 판 안에서 같은 키가 또 나오면 접미를 붙이지 않는다(`~k` 같은 꼬리는 정규식 밖). `report.numbering.duplicated`에 세고 판 실패 → 검토 `parse_below`(reason `duplicate_key`) |

- 범위 마디는 method별 `scope_markers`(`clause_rules.yaml`)에 적은 표지 줄에서만 만든다: `law_kr` = 부칙·별표·서식, `numbered` = Annex·Appendix·Part·별표, `law_cfr` = 없음(Part는 번호 안에 있다).
- 둘째 마디는 레지스트리 `doc_id`다. 받은 문서 예 `MFDS/GMP고시/제12조의2`의 `GMP고시`는 쓰지 않는다(받은 03 §6). 테스트 예도 `doc_id` 꼴로 쓴다.
- 문법 검사는 `rqa_common.ids` 한 모듈이 한다(04 정규식, D-095). 파서는 조항마다 이 검사를 부르고 어긋나면 그 판을 실패로 처리한다.
- 키 안정성: `clause_rules.yaml`의 `key_stability`가 `law_kr`·`law_cfr`는 `stable`, `numbered`·`h.{k}`·`whole`은 `positional`이다(D-048). `positional` 키는 번호가 밀리면 다른 문단을 가리킬 수 있다. P05는 `SUPERSEDES` 간선에 이 값을 표시만 하고, 본문 유사도로 짝을 가리는 것은 Q08이다(§9 · §16, D-103).
- `text_sha` = `"sha256:" + hex(sha256(정규화 본문))`. 정규화 본문 = `text`를 NFC → 줄 끝 공백 제거 → 연속 공백 1칸 → 줄바꿈 `\n` → 앞뒤 공백 제거한 것에, `tables[]`를 태그 속성을 뺀 HTML로 바꿔 `\n`으로 이어 붙인 것(표만 바뀐 개정도 잡는다). ID에는 넣지 않는다(파서 수정으로 ID가 흔들리지 않게).
- ID는 바뀌지 않는다: `clause_key`는 안 바뀌고 `clause_ver_id`는 판마다 바뀐다(받은 03 §6). curated 파일 이름은 `/` → `_`만 바꾼다(§11.1).
- 받은 결정 적재-R18 표의 점 문법(`211.68.b.1`)은 `codes`(2차 Q11)에만 쓴다(받은 12 #1).

## 6. `clauses.json`·`report.json` 핵심 [1차 P04] (받은 07 §5, 받은 04 §3·§4)

### 6.1 `clauses.json`

정본 `contracts/clauses.schema.json`. 파일은 객체이고 조항은 `clauses` 배열에 둔다.

| 위치 | 칸 |
| --- | --- |
| 파일 머리 | `schema_version` · `source` · `doc_id` · `version_id` · `file_sha` · `parser_version` · `method` · `clauses` |
| 조항 필수 | `clause_key` · `clause_ver_id` · `source` · `doc_id` · `version_id` · `version_basis` · `section_path` · `text` · `text_sha` · `file_sha` · `parser_version` |
| 조항 선택 | `published_at` · `effective_at` · `effective_override` · `number` · `tables` · `lang`(`ko`·`en`) · `page` · `is_deleted` · `rules_reviewed`(2차) |

- `version_id` 패턴은 `YYYY-MM-DD` 또는 `YYYY-MM-DD.rN`. `version_basis`는 `effective`·`issue`·`label`·`collection`.
- `text`는 표를 뺀 본문 + 자리표 `[표 n]`. `tables[]`는 표 HTML 문자열(병합 셀 유지).
- `parser_version` 예: `parse-0.4.0+kordoc-4.25.0+rules-1a2b3c4d`(§7.1).

### 6.2 `report.json`

정본 `contracts/report.schema.json`.

| 칸 | 뜻 |
| --- | --- |
| 필수 | `schema_version` · `doc_id` · `version_id` · `parser_version` · `clause_count` · `coverage`(`missing` 필수) · `schema_ok` · `verdict` |
| 개수 | `method` · `expected_clauses`(없으면 null) · `numbering`(`{skipped, duplicated}`) · `empty_clauses` · `length`(`{median_tokens, p95_tokens, pieces}`, 토큰은 §11.3 추정식) · `tables`(`{count, merged, row_col_mismatch}`) |
| 쪽·스캔 | `coverage`(`{pages_low[], missing, moved, known}`) · `scan_pages`(2차) · `schema_ok`(`{blocks, clauses}`) |
| 판정 | `verdict` = `ok` 또는 `review`(`review`면 `staging/review/`에 항목) · `review_kinds`(`04-data-model.md` §4.3 값 목록) |

- 실행별 `report.json`을 모아 문서별 표(method · 조항 수 · 기대 대비 · `missing` · 길이 p95 · `positional` 키 비율)로 내는 `eval/parse_report.py`를 P04에 둔다. 표본 실측(조항 길이·`numbered` 개정 쌍 수)의 재료다.

## 7. 품질 검사와 파서 버전 [1차 P04] (받은 07 §6·§7)

| 검사 | 방법 | 기준(시작값, `config/thresholds.yaml`) | 미달이면 |
| --- | --- | --- | --- |
| 조항 수 | `clause_count` vs `expected_clauses` | ±10% 안(`parse.clause_count_tolerance: 0.10`) | 검토 `parse_below`(싣기는 함) |
| 조항 수 급감 | 기대의 절반 미만(`parse.clause_drop_ratio: 0.5`) 또는 0 | — | 검토 `rules_mismatch`. 1차는 다시 나누지 않고 **싣지 않는다**(§9 1단계, D-040). 대체 경로는 Q07(§15) |
| 번호 연속성 | 건너뜀·중복 번호 | 0건 | 검토 `parse_below` |
| 빈 조항 | 본문 0자 | 0건 | 검토 `parse_below` |
| 긴 조항 | 조각 상한(§11.3) 넘는 비율 | 기록만 | — |
| 누락(coverage) | 쪽마다 원문 낱말(반복 횟수까지)이 그 쪽을 덮는 조항에 들어갔는지(순서 안 봄) | `missing = 0` | 검토 `parse_below` |
| 표 | 행·열 불일치 표 수 | 0 | 검토 `table_mismatch` |
| 스캔 쪽 | `pdfplumber` 쪽별 글자 수 < `sources.yaml` `scan.min_chars_per_page`(50) | — | 1차: 검토 `parse_below`(reason `scan_pages`), 그 쪽 제외. `ocr_low_conf`는 2차 |
| 스키마 | blocks ① · clauses ② · `clause_key` 문법 | 통과 | 판 실패 |

- `expected_clauses`가 없으면(null) 조항 수·급감 검사는 `clause_count = 0`일 때만 급감으로 본다.
- 누락 검사: 낱말 = NFKC 뒤 공백으로 나누고 문장부호를 뗀 것. `missing` = 쪽별 멀티셋 차의 합(`header_footer` 블록·옛 부칙·`parse.known_gaps` 제외, 제외한 수는 `known`). `parse.known_gaps`는 `thresholds.yaml`의 전역 정규식 목록, 조항 쪽 낱말에는 `section_path`로 옮긴 제목 줄도 센다(D-114). `moved` = 다른 쪽 조항에 들어간 낱말 수. `pages_low` = 덮임률이 `parse.coverage_page_min: 0.98` 미만인 쪽. 쪽이 없는 형식은 문서 전체가 1쪽이다. 비교 원천은 `blocks.json`이므로 분할 손실만 잡는다(어댑터 손실은 골든셋으로, §15).
- 실패 판(블록 스키마·키 문법·중복 키·어댑터 실패)은 `blocks.json`(유효할 때)과 `report.json`(`schema_ok.clauses = false`)만 쓰고 `clauses.json`은 쓰지 않는다. 요약 `status = failed`. `rules_mismatch` 판은 `status = review`로 돌려주고 Glue가 뺀다(D-114).
- 검토 `kind` 이름 정본은 `04-data-model.md` §4.3(받은 03 §3.6). 1차에 만드는 값: `parse_below` · `rules_mismatch` · `format_changed` · `table_mismatch` · `effective_parse_fail` · `collection_basis` · `tbox_violation`. `window_conflict`는 값만 있고 1차에는 만들지 않는다(같은 날짜 겹침은 Map A가 `.rN`으로 풀고, 어긋남 검사는 Q10 — `08-graph.md`, D-102).

### 7.1 파서 버전 고정 (D-039)

| 항목 | 규칙 |
| --- | --- |
| 꼴 | `parse-{semver}` + `+{부품}-{버전}` 0개 이상 + `+rules-{h8}`. 1차는 `parse-{semver}+kordoc-{v}+rules-{h8}`(받은 03 §6 꼴 그대로) |
| 부품 마디 | Python 잠금 파일 밖 부품만 적는다(1차 `kordoc` 하나). Python 의존성(pdfplumber·textractor 등)과 `rqa_common.dates`는 `parse-{semver}`에 귀속한다: 파싱 의존 그룹의 잠금이 바뀌었는데 semver가 같으면 테스트가 실패한다. Q06은 마디를 더하지 않는다 |
| `h8` | sha256(`clause_rules.yaml`의 LF 바이트 + `\n` + 그 문서에 적용되는 `{parse, date_rules, expected_clauses}`의 키 정렬 JSON) 앞 8자. 날짜 규칙·기대 조항 수를 고쳐도 새 경로가 되어 옛 결과가 재사용되지 않는다 |
| 읽는 쪽 | 문자열을 분해하지 않는다(같은지만 본다) |
| 고정 | Python은 uv 잠금의 파싱 의존 그룹, Node는 `package-lock.json`으로 정확한 버전 고정. `kordoc` 엔진은 P04에서 4.25.45로 고정했고(D-114) WSL RIE 스모크로 확인한다(H-31). 이후 바꾸면 `parser_version`이 바뀐다 |
| 재파싱 | 같은 파일 + 같은 `parser_version`이면 안 한다. 같은 입력을 두 번 파싱하면 `parser_version`·`text_sha`가 같아야 한다(받은 P04 증거) |

## 8. 적재 SF `rqa-ingest` — 1차 단순형 [1차 P05] (받은 07 §8)

### 8.1 입력·실행 ID

```json
{"manifest_key":"manifests/collect-2026-12-07-2.json"}
```

- 정의 파일 `ingest/sfn/ingest.asl.json`. 스택은 `RqaIngest`.
- 적재 실행 ID `ingest_run_id = ingest-YYYY-MM-DD[-n]`(받은 03 §6) = SF 실행 이름. 시작하는 쪽이 매니페스트의 수집 `run_id`에서 만든다: `collect-`를 `ingest-`로 바꾸고 날짜·접미는 그대로(예 `collect-2026-12-07-2` → `ingest-2026-12-07-2`). 수집 SF의 `StartIngest`와 사람이 쓰는 CLI가 같은 규칙을 쓴다(D-102). 매니페스트의 `run_id`(수집 실행)는 `manifest_run_id`로 따로 들고 다닌다.
- `staging/parse/` · `staging/review/` · `staging/load/`의 `run_id=`와 Glue `--run_id`, `kb_smoke.py --run-id`는 모두 **`ingest_run_id`**다.
- 실행: `aws stepfunctions start-execution --name <ingest_run_id> --input '{"manifest_key": ...}'`. 편의 CLI가 필요하면 얇게 만든다(받은 P05). 수집 SF의 `StartExecution.sync`로도 불린다(`06-collect-dates.md` 5.2절).

### 8.2 상태 정의

| # | 상태 | 종류 | 입력 → 출력 | Retry | Catch |
| --- | --- | --- | --- | --- | --- |
| 1 | `ValidateManifest` | Task Lambda `rqa-manifest-lambda` | 매니페스트 읽기 → `manifest.schema.json` 검사 → `kind = regulation`·`action = ingest`만 남김 → `doc_id`별 묶음(묶음 안은 `fetched_at` 오름차순) → `{manifest_key, manifest_run_id, ingest_run_id, target_account, groups[]{doc_id, items}, n, now_epoch, lock_expires_epoch}`(입력 `ingest_run_id`가 매니페스트 run_id와 다르면 오류, D-115). `action = invalidate` 항목이 하나라도 있으면 오류 `invalidate_not_supported`(D-042) | 2회 | 실패 → 실패 경로(`LOAD_FAILED`) |
| 2 | `CheckAccount` | Task `aws-sdk:sts:getCallerIdentity` → Choice(`Account == target_account`, 매니페스트에 값이 있을 때) | — | 0회 | 다르면 실패 경로(`LOAD_FAILED`, 받은 결정 적재-R19) |
| 3 | `AcquireLock` | DynamoDB PutItem(SDK) `PK=LOCK#INGEST`, `SK=LOCK`. 조건 `attribute_not_exists(PK) OR expires_at < :now`. `:now = now_epoch`, `expires_at = lock_expires_epoch`, `run_id` | — | 0회 | 조건 실패 → `Fail`(`LOCKED`, 잠금은 건드리지 않음) |
| 4 | `MapA` | Map(inline, `ItemsPath $.groups`, MaxConcurrency = context `map_concurrency`(`13-infra-security-ops.md`, 시작값 5)) → 안쪽 Map(MaxConcurrency 1, 같은 `doc_id` 직렬. `ItemSelector`가 항목 + `ingest_run_id` + 묶음 항목 목록을 넘김) → Task `rqa-parse-lambda` → Choice(`status = failed`면 판 항목 `status = FAILED` UpdateItem) | 항목 → 판 요약(§3 8단계) | 2회, 지수 백오프 | `States.ALL` → DynamoDB `UpdateItem`(SDK) 판 항목 `status = FAILED` → Pass `{status: failed, doc_id, file_sha}`(D-102) |
| 5 | `WriteMapAResults` | Task `aws-sdk:s3:putObject` → `staging/parse/run_id={ingest_run_id}/results.json`(Body = `States.JsonToString($.mapA)`) | — | 2회 | → 실패 경로 |
| 6 | `Load` | Glue `startJobRun.sync` `rqa-load` | `--run_id {ingest_run_id} --manifest_key …` → `staging/load/run_id=…/summary.json` | 1회 | → 실패 경로(`LOAD_FAILED`) |
| 7 | `HasKbChanges` | Task `aws-sdk:s3:getObject`(summary) → Choice: `kb_changed > 0` → 8, 아니면 10 | — | — | → 실패 경로 |
| 8 | `StartIngestion` | `aws-sdk:bedrockagent:startIngestionJob`(KB 메인, 데이터 소스 1개) | → `ingestionJobId` | `ConflictException` 3회 60초 | → 실패 경로 |
| 9 | `WaitIngestion` | Wait 30초 → `getIngestionJob` → Choice(`COMPLETE` → 10, `FAILED`·`STOPPED` → 실패, 그 밖 → Wait, 최대 120회) | → 수집 통계 | — | 실패 → 실패 경로(`LOAD_FAILED`) |
| 10 | `MarkIngested` | Map(inline, `summary.loaded[]`, MaxConcurrency 10) → DynamoDB `UpdateItem`(SDK) 판 항목 `ingested_at = $$.State.EnteredTime` | — | 2회 | 실패는 로그만(다음 실행이 다시 표시) |
| 11 | `ReleaseLock` | DynamoDB DeleteItem `LOCK#INGEST`(조건 `run_id = :me`) | — | 2회 | — |
| 12 | `WriteRunMeta` → `Done` | DynamoDB PutItem `RUN#{ingest_run_id}`/`META`(`result_code`·`counts`·`manifest_run_id`·시각) → PutItem `RUN`/`LATEST_INGEST`(`run_id`·`started_at`·덧붙임 `manifest_run_id`, D-102) → Pass → Succeed | 출력 `{result_code: "OK", counts, kb}` | 2회 | — |
| — | 실패 경로 | `ReleaseLockOnError`(DeleteItem, 같은 조건) → `WriteRunMetaFailed`(PutItem) → `Fail` | `Fail.Error` = 결과 코드, `Fail.Cause` = 원인 상태 이름·사유 | 2회 | — |

- 결과 코드: `OK` · `LOAD_FAILED` · `LOCKED`(2차에 `LOAD_HELD` 추가, §17). 성공은 `Done` 출력의 `result_code`, 실패는 `Fail.Error`로 낸다(받은 05 §3.5). 수집 SF는 이 값을 읽는다.
- `Done` 출력의 `kb` = `{ingestion_job_id, scanned, indexed_new, indexed_modified, deleted, failed}`(`getIngestionJob` 통계, 수집을 건너뛰면 null). 스모크의 실패 문서 검사와 재임베딩 확인에 쓴다.
- `RUN`/`LATEST_INGEST`는 적재 SF가 성공 경로 끝(12번)에서만 쓴다(2차에는 `LOAD_HELD`로 끝난 실행도). 실패 경로는 `RUN#{ingest_run_id}`/`META`만 쓴다. 웹은 이 항목의 `manifest_run_id`로 수집 시각을 읽는다(GetItem 2번, `11-web.md`).
- 시간(D-102): 모든 Task에 개별 `TimeoutSeconds`와 Catch(→ 실패 경로)를 둔다. 단계 상한(시작값): Lambda Task는 그 함수 제한 시간, `MapA` 3,600초(Map 상태에는 `TimeoutSeconds`가 없어 안쪽 Task 상한과 전체 상한으로 지킨다, D-115), `Load` 3,600초(Glue 작업 제한 60분), `WaitIngestion`은 30초 × 120회 = 3,600초, `MarkIngested` 600초, 나머지 SDK Task 60초. SF 전체 `TimeoutSeconds`는 단계 상한의 합(약 11,400초)보다 큰 12,600초, 잠금 수명은 그보다 긴 14,400초(`ingest.lock_ttl_s`). SF가 시간 초과로 끝나면 실패 경로가 돌지 않으므로 잠금은 수명이 지나 풀린다. 시각 계산은 `ValidateManifest`가 돌려준 값만 쓴다(ASL 안에서 날짜를 더하지 않는다).
- `MarkIngested`는 Glue가 실제로 실은 판(`summary.loaded[]{pk, sk}`)만 돈다. 보류(`held`)·실패·`skipped` 판은 표시하지 않아 다음 실행이 다시 본다.
- 1차는 매니페스트 항목이 작아 inline Map이고, 2차에 Distributed Map(`ItemReader`)으로 바꾼다(Q06). 바꾼 뒤에도 같은 `doc_id` 묶음은 한 자식 실행 안에서 직렬이다.
- 잠금 중의 두 번째 실행은 `LOCKED`로 바로 끝난다. 수명이 지난 잠금은 덮어쓴다.
- 받은 05 §3.5의 1차 흐름에 적힌 "건수 게이트"는 2차 적재 게이트 묶음이다(§17, 받은 12 #6, 받은 판단 B4).
- KB 수집 동시성(데이터 소스당 1개)은 SF 잠금과 `ConflictException` 재시도로 지킨다(받은 P05).

## 9. Glue `rqa-load` [1차 P05] (받은 07 §9)

| 항목 | 내용 |
| --- | --- |
| 종류 | Glue Python Shell(Python 3.9 문법, 1 DPU 이하). 실행당 1회, 동시 실행 1(순서 보장) |
| 코드 | 진입점 `glue/load.py` → `glue/abox_load.py` 함수 + `glue/curated_build.py` 함수를 차례로 부름. `abox_load.py`의 노드·간선 빌더·upsert·차집합 닫기와 시점 픽스처는 KG-02·KG-03(`08-graph.md`)이 맡고, 이 문서는 유효 구간·`meta.clause` 행·레지스트리 확정(PI-06)을 정한다(D-102). 2차에 작업만 나누고 코드는 재사용(§16) |
| DB | Data API만(Glue Connection 없음). 시크릿 `rqa/aurora-etl` |
| 역할 | `rqa-glue`. 이 문서가 쓰는 권한: `parsed/*`·`staging/*` 읽기 · `staging/load/*` 쓰기 · `curated/kb/*` 읽기·쓰기·삭제 · 접두사 목록 조회 `curated/kb/`·`staging/review/`·`parsed/`(D-115) · `kg/*` 쓰기 · 레지스트리 읽기·`UpdateItem` · Data API(정본 `13-infra-security-ops.md`) |
| 인자 | `--run_id`(`ingest_run_id`) · `--manifest_key` · `--data_bucket` · `--registry_table` · `--cluster_arn` · `--secret_arn` · `--kb_prefix curated/kb/` · `--dry_run` |
| 분리 | 변환 함수(조항 → 행, 간선, 사이드카, 구간)는 순수 함수로 빼서 테스트한다. Data API는 가짜 어댑터로(받은 P05) |

처리 단위는 **문서**다. 이번 실행에 판이 들어온 문서마다 2~7단계를 돌고, 한 문서가 실패하면 그 문서만 `failed_docs[]`에 적고 다음 문서로 간다.

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 읽기 | `staging/parse/run_id={ingest_run_id}/results.json`. 싣는 판 = `status`가 `ok`·`review`이고 `review_kinds`에 `rules_mismatch`가 **없는** 것. `rules_mismatch` 판은 싣지 않고 `held[]`에 적는다(D-040). `failed` 항목은 검토 줄(`parse_below`, reason `parse_failed`)을 만든다. `skipped`는 무시 |
| 2 | 문서 묶기 | 판을 문서별로 묶고 레지스트리에서 그 문서의 모든 판 항목을 읽는다(Query). 확정 `version_id`는 Map A 값을 그대로 쓴다(같은 날짜 번호는 Map A가 매김, §3 6단계). 그래서 1차에는 `window_conflict`를 만들지 않는다(어긋남 검사는 Q10, `08-graph.md`, D-102) |
| 3 | 유효 구간 | §10으로 그 문서의 **모든 판**과 조항의 구간을 다시 계산 |
| 4 | 목록 만들기 | 그 문서의 `final`·`draft` 판 전체의 `clauses.json`을 읽어 `meta.clause` 행 · 노드 3종 · 간선 3종(`HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`, `08-graph.md`) · curated 조각 목록을 처음부터 다시 만든다(순수 함수). 집합 불변식(아래)을 검사한다 |
| 5 | Aurora | 문서 하나 = 트랜잭션 하나: `meta.clause` upsert(`clause_ver_id` PK) · `kg.node`·`kg.edge` upsert · 차집합 닫기(아래) · `review.item` INSERT(`staging/review/run_id=…/*.jsonl` + 1·2단계가 만든 줄, 같은 `run_id`+`target`+`kind`면 건너뜀). 바뀐 칸이 없는 행은 다시 쓰지 않는다(쓰기 전에 그 문서 행의 지문을 SELECT로 읽어 바뀐 행만 upsert, D-115) |
| 6 | curated | §11: 조각 + 사이드카 쓰기, 목록에 없는 파일 삭제. 저장된 객체와 바이트가 같으면 다시 쓰지 않는다(S3 객체 메타 `sha256`은 쓰지 않음, D-115). `valid_to`가 바뀐 조항은 사이드카만 다시 쓴다 |
| 7 | 레지스트리 | 판 항목에 확정 값(`version_id` · `version_ord` · `version_basis` · `published_at` · `effective_at` · `repealed_date` · `doc_status` · `valid_from` · `valid_to` · `window_state` · `parsed_prefix`) 기록. `LATEST`는 `final` 판 중 `version_ord`가 가장 큰 판으로 다시 쓴다(들어온 순서 아님, 받은 결정 수집-R6 · D-102). 초안만 있는 문서는 `LATEST`를 그대로 둔다. 그 판에 폐지일이 있으면 `DOC`·`LATEST`의 `doc_status = withdrawn`(판 항목은 `final`, D-099) |
| 8 | 존재표·요약 | `kg/presence.json`(라벨·간선별 행 수, `run_id` = `ingest_run_id`, D-047) + `staging/load/run_id=…/summary.json` |

`summary.json` = `{n_versions, n_clauses_upserted, n_nodes, n_edges, kb_files_written, kb_files_deleted, kb_changed, n_held, held[], loaded[]{doc_id, version_id, file_sha, registry_sk}, failed_docs[], n_closed_nodes, n_closed_edges, n_clauses_invalidated, n_review, header_version}`(`loaded[]` 모양·`n_review`는 D-115). `kb_changed` = 쓴 `.txt` 수 + 쓴 사이드카 수 + 지운 파일 수.

차집합 닫기(GR-01, D-044):

| 대상 | 닫는 법 |
| --- | --- |
| 범위 | 이번 실행에 판이 들어온 문서. 그 문서의 `final`·`draft` 판 `clauses.json`을 **모두** 읽었을 때만 닫는다(하나라도 못 읽으면 닫기를 건너뛰고 검토 줄 reason `clauses_unreadable`, D-115) |
| `kg.node`·`kg.edge` | 그 문서의 기존 행 중 새 목록에 없는 ID를 `in_source = false`로(UPDATE만, 구간은 그대로). 과거판이 나중에 들어와 낡은 `SUPERSEDES`가 여기서 닫힌다 |
| `meta.clause` | 그 문서의 기존 행 중 새 목록에 없는 `clause_ver_id`를 `doc_status = 'invalid'`로. 이 값의 쓰임은 "재파싱·재확정으로 사라진 행"까지다(무효화 경로는 Q09) |
| curated | `curated/kb/{doc_id}/` 목록 중 새 조각 목록에 없는 `.txt`와 사이드카를 삭제(조각 수가 줄어 남은 `#p3`, 접미 없음 ↔ `#p1` 전환도 여기서 정리) |
| 가드 | 닫히는 `meta.clause` 행이 그 문서 현행 행의 50%를 넘거나(`load.close_ratio_max: 0.5`), 닫히는 `in_source` 노드·간선이 그 문서 그래프 행의 50%를 넘으면(`kg.close_ratio_max: 0.5`, `08-graph.md` 5절) 그 문서는 닫지 않고 검토 `rules_mismatch`(reason `close_guard`) |
| 되살아남 | 다시 나타난 행은 upsert가 `in_source = true`·`doc_status = 'final'`로 되돌린다 |

- 집합 불변식(최소형, 순수 함수 `glue/invariants.py`): 판마다 `clauses.json` 키 집합 = `meta.clause` 행 = `kg` Clause 노드 = curated 파일의 `clause_ver_id`(삭제 조문은 curated에서만 뺌) · 조항 노드당 나가는 `SUPERSEDES` 1개 이하. 4단계에서 만든 목록에 대해 돌리고, 어긋나면 그 문서를 싣지 않는다. P08 `eval/invariants.py`가 이 함수를 다시 쓴다.
- `SUPERSEDES`(GR-03, D-048 보정 · D-103): P05는 같은 `clause_key`의 바로 앞 `final` 판 조항에 잇고(0.95), `key_stability = positional`인 키의 간선에는 `props.key_stability = positional`만 표시한다. 본문 유사도(Jaccard) 검사와 확신 낮추기·유사도 정렬 짝은 Q08(§16).
- `--dry_run`: 1~4단계만 돌고 아무것도 쓰지 않은 채 `staging/load/run_id=…/plan.json`(문서별 `{upsert, unchanged, closed, kb_write, kb_delete, held}`)만 남긴다. 닫기가 많은 실행을 사람이 미리 본다.
- Data API: 묶음은 200행 또는 요청 1MB 중 먼저 닿는 쪽(`load.batch_rows`·`load.batch_bytes`). 0 ACU에서 깨어나는 동안의 오류(`DatabaseResumingException`, 추정)는 지수 백오프로 5회 다시 시도한다.
- 모든 쓰기는 규칙 ID + upsert라 같은 매니페스트로 두 번 돌려도 건수가 같다(받은 결정 수집-R6).
- `meta.clause`는 `04-data-model.md` §4.2의 칸을 전부 채운다(받은 결정 검색-R6). 시점 필터 칸(`valid_from`·`valid_to`)만 KB와 같은 `YYYYMMDD` 정수이고 표시용 날짜는 `date`다.
- 그래프 ID(`kg/ids.py`, 모델이 ID를 만들지 않음)와 1차 최소 검사 4항목(끊긴 간선·중복 ID·enum 밖·`evidence` 없음 = 0, D-046)은 `08-graph.md`가 정한다. 어긋나면 그 문서만 적재를 보류하고 검토 `tbox_violation`을 만든다(받은 08 §3).
- 적재 대상은 매니페스트의 `kind = regulation` 항목(판 항목이 있는 문서, `version_of` 행은 부모 `doc_id`로)이고, 판의 `doc_status`가 `final`·`draft`인 것이다(받은 P05 · D-102). `sources.yaml` 문서 행이 없는 임시 문서 행도 실리며, 그 문서의 `title`·`doc_type`·`lang`·`issuer`는 매니페스트 항목 칸에서 읽는다(`06-collect-dates.md` 6.1절). `draft` 판은 `doc_status = draft`로 싣고 기본 필터(`final`)에서 빠진다. 초안이라는 안내는 `notices[]`와 레지스트리로 한다.
- `meta.clause.source_url`은 그 판 레지스트리 `VER#` 항목의 `url`이다(수집이 `.meta.json`과 같은 값을 적는다, D-115). 웹은 S3를 읽지 않고 이 값으로 출처 링크를 만든다(D-102).
- 레지스트리 쓰기는 1차에 Glue가 한다(파싱 Lambda 역할에는 레지스트리 쓰기가 없음). 예외: 파싱 실패 `FAILED`는 적재 SF가 쓴다(§8.2). `RUN`/`LATEST_INGEST`도 적재 SF가 쓴다.
- SQL(upsert·닫기)은 PR CI의 PostgreSQL 서비스 컨테이너에서 시험한다(마커 `pg`, 어댑터 `rqa_common/adapters/pg_local.py`, D-050).

## 10. 유효 구간 계산 [1차 P05] (받은 07 §10, 받은 결정 적재-R11·그래프-R5, 받은 12 #3)

| 항목 | 규칙 |
| --- | --- |
| `valid_from`(판) | 시행일 → 발행일 → 판 날짜(`version_basis = label`). 수집일은 쓰지 않음. 근거는 `valid_from_basis` |
| `valid_from`(조항) | `effective_override`가 있으면 그 날짜, 아니면 판 값 |
| `valid_to`(판) | 같은 문서의 다음 `final` 판 `valid_from`(반열림 `valid_from ≤ as_of < valid_to`). 현행은 `VALID_TO_OPEN = 99991231` |
| `valid_to`(조항) | 다음 `final` 판에 같은 `clause_key` 조항이 있으면 **그 조항의 `valid_from`**, 없으면 다음 판 `valid_from`(GR-02, D-092). 한 조만 늦게 시행해도 구간에 구멍·겹침이 없다. `meta.clause`·사이드카·`kg.node`·간선에 같은 값을 쓴다 |
| 폐지 | 폐지 문서의 판·조항은 `doc_status = final` 그대로 두고 `valid_to` = 폐지일(`repealed_date`)로 구간만 닫는다. 그래서 폐지 전 시점 질의(`as_of` < 폐지일)는 그 판 본문으로 답하고, 현행 질의에는 안 나온다. `withdrawn`은 레지스트리 `DOC`·`LATEST`(문서 상태)와 Regulation 노드 `props.lifecycle`에만 쓴다. 안내는 `notices[]`·`replaces`·Regulation `props`로 함께 한다(D-045 · D-099, `08-graph.md`·`09-retrieval-agent.md`) |
| 초안 | `doc_status = draft`, `window_state = draft`. 구간 계산에서 뺌(다음 판 계산에 안 끼움). `valid_from` = 발행일(모르면 `VALID_FROM_UNKNOWN`), `valid_to = 99991231` |
| 정렬 | 판 날짜(`valid_from`) 순. 같은 날짜면 `.rN` 순. 들어온 순서가 아님 |
| `window_state`(1차 4종) | `closed`(시작·끝 앎) · `open`(시작만, 현행) · `open_no_start`(현행인데 시작일 모름, `version_basis = collection`, 검토 `collection_basis`) · `draft` |
| `open_no_start` 판(D-043) | `valid_from` = 센티널 `VALID_FROM_UNKNOWN = 10000101`(문자열 `"1000-01-01"`), `valid_from_basis`는 생략. 정렬 키는 `version_id`(수집일). 앞 판의 `valid_to` = 이 판의 `version_id` 날짜. 화면 표시는 "시작일 모름" |
| 과거 판 `doc_status` | `final` 그대로 둔다(받은 12 #3 — 필터가 `doc_status = final`이라 과거 시점 질의가 막히지 않게). `superseded`는 값만 예약이고 레지스트리를 포함해 어디에도 쓰지 않는다(`04-data-model.md`, D-102) |
| 수집일 기준 판 | `version_id` = 수집일(KST) `YYYY-MM-DD` + `version_basis = collection`. 시점 질의에서 제외(받은 12 #19) |
| 2차 | `conflict`·`same_date_review` 상태와 어긋남 검사(`08-graph.md`, Q10) |

- 불변식(테스트로 확인): ① 같은 문서의 `final` 판 구간이 겹치지 않는다 ② 현행(`valid_to = 99991231`) 판은 문서마다 1개다(폐지 문서와 초안만 있는 문서는 0개) ③ 같은 `clause_key`의 조항 구간이 겹치지 않고 첫 판과 마지막 판 사이에 구멍이 없다 ④ 수집일이 `valid_from`으로 쓰이지 않는다. 센티널 판은 `valid_from`을 `version_id` 날짜로 바꿔 계산한다.
- `doc_status` 값을 정하거나 조건으로 읽는 코드는 `rqa_common`의 함수 하나로 모은다(D-045 · D-099). 폐지 규칙(판은 `final`, 문서 상태만 `withdrawn`)도 이 함수가 정한다. P05부터.
- `as_of` 지정 질의의 `window_state ∈ (closed, open)` + `version_basis ≠ collection` 조건은 `04-data-model.md` §6·§9와 `09-retrieval-agent.md`가 정한다.
- 시점 픽스처 한 벌 `tests/fixtures/kg_temporal/`(v1·v3 뒤 v2 삽입 · 한 조만 늦게 시행 · 삭제 뒤 부활 · 같은 날 `.r2` · 시행 전 선수집 · 폐지·대체 · 번호 밀림)은 KG-02가 만든다(`08-graph.md`). 이 절의 구간 테스트(PI-06)와 P06·Q10이 같이 쓴다. 폐지 경우는 "폐지 전 `as_of`면 그 판, 폐지일 이후·현행이면 0건"을 확인한다(D-099).

## 11. curated 파일과 `.metadata.json` [1차 P05] (받은 07 §11, 받은 결정 적재-R15)

### 11.1 경로·이름

- `curated/kb/{doc_id}/{safe(clause_ver_id)}[#p{n}].txt` + 짝 `….txt.metadata.json`. Bedrock KB S3 데이터 소스 규칙 `{원본 파일 이름}.metadata.json`을 따른다(받은 03 §1 — KB 문서 대조는 확인 필요).
- `safe()`: `/` → `_`만. 경로 마디의 허용 글자(§5)에는 `_`와 파일 이름에 못 쓰는 문자가 없어 되돌릴 수 있다(`04-data-model.md` 2절). 원래 ID는 메타데이터에도 둔다.
- 조각이 1개면 접미사 없음(`piece_no = 1`), 여러 개면 `#p1…#pN`.
- 예: `curated/kb/21CFR211/FDA_21CFR211_211.100(a)@2026-03-01.txt` · `curated/kb/MFDS-GMP-REG/MFDS_MFDS-GMP-REG_별표1@2024-08-01#p2.txt`.
- 읽는 쪽은 S3 URI를 URL로 풀지 않는다(`#p2`가 fragment로 잘린다). 조항·조각은 사이드카의 `clause_ver_id`·`piece_no`로만 안다.
- 쓰는 주체는 Glue `rqa-load`(2차 `curated-build`). 삭제도 같은 주체가 한다.

### 11.2 맥락 헤더와 머리 문장

```text
[{agency} | {doc_title_short} | {date} {시행|발행} | {section_path(첫 마디 뺀 것) ' › '로} ({i}/{n})]
[머리] {조항의 머리 문장}          ← 조각 2번부터만
```

- `version_basis = effective` → `시행`, `issue`·`label` → `발행`, `collection` → 날짜 대신 `수집일 기준`.
- `(i/n)`은 조각이 여러 개일 때만 붙인다.
- 머리 문장(GR-20, D-092) = 조항 본문에서 첫 하위 표지 앞 도입문(없으면 첫 문장), `curated.head_sentence_max_chars: 200`자 안(넘으면 `…`). 조각 2번부터 헤더 다음 줄에 반복한다. 도구가 돌려주는 `excerpt`와 조각 상한 계산에서는 뺀다. LLM이 만든 맥락 문장은 넣지 않는다.
- 헤더·머리 문장 꼴은 `header_version`(지금 `h1`)으로 센다. 바꾸면 전 조각을 다시 임베딩하므로 값을 올리고 `summary.json`에 남긴다.
- 예: `[FDA | 21 CFR Part 211 | 2026-03-01 시행 | Subpart F—Production and Process Controls › §211.100 Written procedures; deviations. › (a)]`

### 11.3 조각 규칙

| 대상 | 규칙 |
| --- | --- |
| 나누는 곳 | curated에서만. `clauses.json` 조항은 통째(비교·인용 단위) |
| 상한 | 본문 1,500토큰(`curated.piece_max_tokens`, 헤더·머리 문장 제외). 토큰 = 추정식 **한글·한자 글자 수 + ceil(그 밖 글자 수 ÷ 4)**. 이 추정식이 상한의 정의다(D-049). 실제 임베딩 토큰은 사람이 스모크에서 표본 비율만 잰다 |
| 방법 | 하위 단위(항·호, `(a)(1)`, `가.`·`1)`)를 순서대로 담다가 상한을 넘기 직전에 끊는다. 단위 하나가 상한을 넘으면 그 단위만 한 단계 아래(호 → 문장 경계)로 다시 나눈다. 문장 하나가 상한을 넘으면 자르지 않고 한 조각으로 두고 `report.length`에 남는다. 글자 수로 중간을 자르지 않음 |
| 짧은 조항 | 합치지 않음 |
| "삭제" 조문 | KB에 안 넣음(그래프·DB에만) |
| 단순 표 | 자리표 `[표 n]` 위치에 마크다운 표 |
| 병합 셀 표 | 병합 셀을 펼친 마크다운(걸친 값을 아래 칸마다 반복) |
| 긴 표·별표 | 행 묶음 조각 + 조각마다 머리 행 반복 |
| 별표서식 | 제목·서식 번호 항목 1개 |
| 그림 | 캡션만 |
| 인용 원문 | 원본(HTML 표 포함)은 `parsed/`·`meta.clause.text_html`에 그대로. 인용 대조는 원본 텍스트 기준이고 펼친 반복 값·머리 문장은 안 씀 |

### 11.4 `.metadata.json` (KB 필터용)

꼴은 `{"metadataAttributes": {…}}`. 필드 표와 예는 `04-data-model.md` §6이 정본이고(받은 03 §5), 스키마 파일은 `contracts/kb_metadata.schema.json`(P05, D-022)이다. 이 문서는 값을 채우는 규칙만 정한다.

| 칸 | 타입 | 채우는 규칙 |
| --- | --- | --- |
| `agency` | str | 조항의 `source`. `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}`(받은 12 #2) |
| `doc_type` | str | 문서 행 `doc_type`(`04-data-model.md` 값 목록) |
| `doc_id` · `version` | str | 레지스트리 `doc_id` · 조항의 `version_id` |
| `valid_from` · `valid_to` | int `YYYYMMDD` | §10의 조항 값. 현행 `99991231`, 시작일 모름 `10000101`, 폐지는 폐지일 |
| `published_at` | int `YYYYMMDD` | 모르면 **키를 뺀다**(null·0을 넣지 않는다) |
| `doc_status` | str | `final` · `draft`. 폐지 문서의 판도 `final`이다(`withdrawn`은 사이드카에 쓰지 않음, D-099). `invalid` 행은 파일이 없다 |
| `version_basis` · `window_state` | str | §10 값 |
| `language` | str | 조항의 `lang`(`ko` · `en`) |
| `clause_key` · `clause_ver_id` · `piece_no` · `file_sha` | str·num | 조각이 1개여도 `piece_no = 1` |
| `trust` | str | 판 항목 `trust`(받은 03 §5 표가 1차에 둠) |
| 2차 추가 | — | `codes` · `dup_group`만(Q11, D-075). curated-build(`glue/curated_build.py` `sidecar`)가 `rqa_common.codes.clause_codes(number)`·`dup_group(title)`로 채우고, 값이 없으면 키를 뺀다. `rules_reviewed`는 `meta.clause`에만 둔다 |

- 사이드카 테스트는 스키마 통과, 필수 칸 누락 0(`published_at`만 선택), 날짜 칸이 정수인지를 확인한다(받은 P05 증거).

## 12. KB 구성과 스모크 [1차 P05] (받은 07 §12·§13, 받은 결정 검색-R2)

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

- KB는 Aurora DDL 뒤에 만들어지게 의존을 건다(받은 P05 메모). CDK는 `RqaData`에 KB·데이터 소스를 덧붙이고, ID는 SSM `/rqa/infra/kb_id`·`/rqa/infra/kb_data_source_id`로 낸다.
- 숫자 필터 + HYBRID 동시 동작은 배포 뒤 확인한다. 안 되면 도구 후처리(확인 필요).
- KB는 후보를 내는 곳이고 시점·상태의 정본은 `meta.clause`다. 도구가 검색 결과를 `meta.clause` 값으로 한 번 더 거른다(GR-16, `09-retrieval-agent.md`).
- 모델 ID·리전·ARN·계정 ID는 하드코딩하지 않는다(받은 P05).

### 12.2 KB 적재 후 스모크 (받은 결정 적재-R19, D-094)

`eval/kb_smoke.py --run-id <ingest_run_id>`. 사람이 적재 뒤 바로 돌린다. 1차는 SF 상태가 아니라 스크립트다. 질의 파일은 `eval/smoke_queries.yaml`, KB·데이터 소스 ID는 SSM `/rqa/infra/*`에서 읽는다.

| # | 검사 | 통과 기준 |
| --- | --- | --- |
| 1 | 실패 문서 | 가장 최근 수집 작업(`ListIngestionJobs` 1건 또는 SF `Done` 출력의 `kb`)의 실패 문서 수 0 |
| 2 | 자기 검색 | 현행 `final` 조각에서 기관 층화 표본 20개(`kb.smoke_sample`, seed = `run_id`)를 자기 본문(헤더·머리 문장 빼고 앞 300자)으로 Retrieve → 자기 `clause_ver_id`가 1위인 것이 19개 이상(`kb.smoke_self_top1_min`). 1위가 `text_sha`가 같은 다른 조항이면 통과로 센다 |
| 3 | 기관별 질의 | 기관마다 표본 질의 1개(`eval/smoke_queries.yaml`)에 결과 1건 이상 |
| 4 | 필터 | `as_of = 오늘` 필터로 `valid_to ≤ 오늘`인 조각이 안 나옴 |
| 5 | 과거 `as_of` 누수 | 표본 과거 `as_of`로 검색했을 때 구간 밖 조각 0 |
| 6 | 옛 판이 현행으로 | 이번 실행에 새 판이 들어온 문서의 옛 판 조각이 `as_of = 오늘` 검색에 0건 |

- 하나라도 어긋나면 에이전트 단계(`09-retrieval-agent.md`)로 넘어가지 않는다.
- 같은 실행에서 표본 조각의 실제 임베딩 토큰 수 대 추정 토큰 비율을 재서 `docs/worklog.md`에 남긴다(§11.3).
- 실제 KB 수집·Retrieve는 사람이 WSL에서 한다. 에이전트는 스크립트와 단위 테스트까지 만든다.

## 13. 무효화 — 범위 구분 (받은 07 §18·§0, 받은 P05, D-042)

- [1차] P05: 무효화 경로는 만들지 않는다. 매니페스트에 `action: invalidate`가 오면 `ValidateManifest`가 `LOAD_FAILED`(원인 `invalidate_not_supported`)로 끝낸다. 조용히 무시하지 않는다. 1차 복구는 재적재 또는 `RqaData` 재배포다.
- 1차에 있는 것: `doc_status = final` KB 필터, `LATEST` 재계산, 재파싱·재확정으로 사라진 행의 차집합 닫기(§9, D-044). 닫기는 사람이 판을 지목하는 무효화와 다르다.
- [2차] Q09: 매니페스트 `action: invalidate`·`trigger = reprocess`·`force_reprocess` 경로 전부와 무효화 뒤 다시 잇기·구간 닫기(§17.2). [3차] R10: 실행별 되돌리기·정정 알림(§18).

## 14. 2차 파싱 추가 [2차 Q06] (받은 07 §14)

| 항목 | 규칙 |
| --- | --- |
| 스캔 쪽 Textract | 쪽별 글자 수 기준 미만 쪽만. SF가 `StartDocumentAnalysis`(LAYOUT + TABLES) → Wait 루프 → `GetDocumentAnalysis`. 결과 `parsed/…/{file_sha}/_ocr/textract.json`을 파일당 1번(재파싱 때 안 부름). 블록 변환은 자체 코드(`adapters/textract.py`, D-124 — 받은 문서의 `amazon-textract-textractor`는 쓰지 않음). Textract에는 스캔 쪽만 자른 `_ocr/scan.pdf`, 출력은 `_ocr/out/{JobId}/`. 페이지 평균 신뢰도 기준 미만이면 검토 `ocr_low_conf`. 스로틀 시 동시 수를 낮춤(= 스로틀 오류 지수 백오프 + 지터 재시도, D-125)(받은 P10 Q06) |
| 표 → 행 | 다단 머리행은 왼쪽 값 이어받기 · 쪽 넘김으로 첫 칸 빈 행은 앞 행에 붙이기 · 반복 머리행 버리기 · 기호 행렬(○·×)은 뜻을 열 이름으로. 행 키 `r.{표}.{행}`, method `table_rows` |
| 줄바꿈 하이픈 | 줄 끝 하이픈으로 이은 낱말이 같은 문서에 따로 나오면 붙임 |
| 신구조문 대비표 | 이름 표시 + 줄 머리 「제N조(」 5개 이상 + `-`·`+` 줄 5개 이상 → KB에서 빼고 `clause_change` 근거·개정 골든셋 정답으로만. 대비표는 조항(`clause_key`)으로 만들지 않고 `report.json`에 표시만 한다(받은 07의 문서 키 `~compared`는 04 경로 마디 정규식 밖이라 쓰지 않는다, D-102) |
| 개요식 번호 | 제목 줄 로마자·대문자 표지가 2개 이상이고 점 번호보다 많으면 `outline` 방식. 발췌 문서는 `parts_only`. 두 값은 `clauses.method` enum에 덧붙인다(MINOR, `05-contracts.md` 장부, D-074) |
| 검토한 판 | 문서 행 `reviewed_hash`와 다르면 `meta.clause.rules_reviewed = false` |
| 작은 규칙 | 자리표시 `○○`·`△△` → `[값]` · 체크 상자·기입란 정리 · 짧은 서식 통째 1조각 · 칸만 있는 웹페이지는 `칸 이름: 값`(`webpage`) · 영·한 아닌 번역 블록 KB 제외 |

- `blocks.src.adapter = textract`와 `ocr_conf`, `report.scan_pages`가 이때 채워진다. `parser_version`에는 마디를 더하지 않고 `parse-{semver}`를 올린다(§7.1).
- Map A를 Distributed Map(`ItemReader`)으로 바꾸는 것도 Q06이다. Q06 구현은 인라인 Map을 두고 `DocQueue` 안에 OCR 분기만 더했다. 실행 이력 한도에 닿으면 바꾼다(D-125, H-103).
- 증거: 스캔 쪽이 섞인 PDF 골든셋 통과, 두 번째 파싱 때 Textract를 다시 부르지 않음.
- 구현 조각: Textract·Distributed Map은 PI-10, 표 → 행·하이픈·대비표·개요식 번호·작은 규칙은 PI-17이다. PI-17은 Q06에만 속한다(§15 대체 경로는 PI-18).

## 15. 일반 규칙 대체 경로와 parse-ci [2차 Q07] (받은 07 §15, 받은 11 §11)

- 조항 수가 `expected_clauses`의 절반 미만(또는 0)이면 `whole`·번호 사슬 일반 규칙으로 다시 파싱 → 결과 `method: baseline` → 검토 `rules_mismatch`. 두 배를 넘는 건 그대로 둔다(글은 다 있고 구조만 잃음).
- 이때 §9 1단계의 "`rules_mismatch` 판은 싣지 않음"을 "`baseline` 결과는 싣고 검토에 남김"으로 바꾼다(D-040).
- Q07 구현(D-126): 번호 사슬이 유효 키 2조 이상이면 그 결과, 아니면 `whole`. 검토 사유는 `baseline`. 나눌 글이 없으면 급감 그대로. 파싱 요약에 `method`. Glue `is_held`는 요약 `method = baseline`인 판을 빼지 않고 싣는다(`glue/load.py` `BASELINE_METHOD`, Q06·Q07·Q08 합친 뒤 반영). 검토 줄은 파싱이 남긴 그대로.
- 구현 조각은 PI-18(대체 경로 + parse-ci 연결)이고 Q07에만 속한다. 골든셋 기준 계산은 EV-10(`12-eval.md`).

| parse-ci 항목 | 규칙(받은 11 §11, `12-eval.md`가 정본) |
| --- | --- |
| 골든셋 | 문서 6~8개: 식약처 고시 HWPX · 예전 고시 HWP5 · 게시판 PDF · 행정규칙 API XML · eCFR 21 CFR 211 일부 · EMA·WHO PDF 각 1 · 스캔 쪽 섞인 PDF |
| 원문 범위 | H-28에서 이용 조건을 확인해 `sources.yaml` `license`에 적은 출처만 원문 **짧은 발췌**로 넣는다. 그 밖(확인 전 포함)은 구조만 흉내 낸 **직접 쓴 합성 글**. 이용 조건 판단은 사람(H-28)이고 확인 전 기본은 합성 글이다(D-067 · D-101). Q07부터 |
| 정답 | `tests/golden/parse/{case}/source.*` + `expected.yaml`(`clauses: [{clause_key, start_text 앞 30자, text_sha?, n_tables, merged_cells}]`, `scan_pages: []`). 형식은 P08이 정한다(`12-eval.md`, `14-delivery-plan.md`) |
| 분리 · 만드는 법 | 수정용과 검증용 분리. Claude 초안 → 사람 검수. 검수 전 정답은 `status: draft` |
| CI | `.github/workflows/parse-ci.yml`: 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/`을 바꾸는 PR에서 AWS 없이(스캔 쪽은 `_ocr` 픽스처) 기준 미달이면 실패 + 스키마 검사. 경로 조건 워크플로라 **필수 체크에 넣지 않는다**(D-007 · D-102) |
| 실행 | 파싱 골든 대조는 마커 없이 `tests/golden/parse/`에 둔다. `make golden` = `pytest tests/golden/parse`(parse-ci와 같은 명령). `testpaths`가 `tests/golden`을 빼므로 `make test`에서는 돌지 않는다. 마커 `golden`은 원문·DB가 필요한 골든 검사(사람 실행)에만 쓴다(D-102) |

## 16. 적재 SF 2차 — Map B · Glue 분리 [2차 Q08] (받은 07 §16, 받은 결정 적재-R10)

```text
검사·잠금 → Map A(Distributed, 동시 map_concurrency) → Map B(문서마다, 판 순서) → [GuardMap(G3), Q09부터] → [kg-propose, Q10 U3부터] → abox-load → curated-build
→ [건수 게이트, Q09] → KB 수집 → 마무리(개정 알림 SNS · 잠금 해제 · 완료 이벤트)
```

| 상태 | 실행 주체 | 입력 → 출력 | 실패 |
| --- | --- | --- | --- |
| Map B | Map(문서마다 병렬, 문서 안은 판 순서) + Lambda `rqa-compare-lambda`(역할 `rqa-parse-lambda`) | 이전 판과 조항 비교: 같은 `clause_key` → 번호, 아니면 유사도 → 애매한 것만 LLM. 바뀐 조항만 LLM 분류(substantive·editorial)·요약·근거 → `staging/change/run_id=…/` | 2회 · 낮은 신뢰도 검토 `change_low_conf` |
| kg-propose | Glue `rqa-glue-kg-propose`(`--stage propose`, 30분, SF 1,800초). Q08이 아니라 Q10 U3에서 만들고 이 자리에 넣는다(D-102). 인자 `--doc_ids` 기본 빈 값 = 호출 없음(표본 문서만, D-103 · D-153 ⑥) | `08-graph.md` 9절 | 1회 · 실패해도 `$.propose_error`에 남기고 abox-load로(저장된 판정으로 `ABOUT`). Q10이 SF 전체 상한을 12,600 → 14,400초로(D-153 ⑤) |
| abox-load | Glue `rqa-glue-abox-load` | 1차 `glue/abox_load.py` + `clause_change` 적재 + 판 판정 → 레지스트리 + TBox 게이트(`08-graph.md`) | 1회 · TBox 위반 검토 |
| curated-build | Glue `rqa-glue-curated-build` | 1차 `glue/curated_build.py` + 무효화 판 파일 삭제 | 1회 |
| 마무리 | SDK 통합 | 개정 알림 SNS · 잠금 해제 · EventBridge 완료 이벤트 | — |

- `meta.clause_change`(받은 결정 적재-R13, 칸·값 목록은 `04-data-model.md` §4.2·§8): 키 `(clause_key, from_ver, to_ver)` upsert. 안 바뀐 조항은 저장 안 함. 번호만 바뀐 건 `renumbered` + `editorial`.
- GR-03 본형(D-048): `positional` 키는 번호가 같아도 본문 유사도가 `kg.pair_sim_min` 이상일 때만 번호 짝으로 받고, 나머지는 유사도 정렬로 보낸다. 유사도만으로 정한 짝은 간선 `evidence = rule:similarity`.
- 판 판정: 실질 변경 1개 이상 → `REVISED`(`SUPERSEDES`·알림), 편집만 → `EDITORIAL`(알림 없음), 0개 → `UNCHANGED`.
- Map B·kg-propose LLM 입력: 조항 본문은 구분 태그 안 데이터로만, 정해진 JSON만 받음, 도구 권한 없음. 프롬프트는 `prompts/`에 명세로.
- Q08은 `rqa-load`를 abox-load·curated-build 두 작업으로 나눈다. 코드는 그대로이고 작업만 나눈다. kg-propose가 Q10 U3에 더해지면 받은 설계의 Glue 3종이 된다. 증거: 판 2개 문서의 `change_type` 산출, `rqa-load`와 같은 결과(지문 대조)(받은 P10 Q08).
- GR-03 본형(유사도 Jaccard 검사·확신 낮추기)도 Q08이다. P05는 `key_stability` 표시만 한다(§9, D-048 보정 · D-103).
- 사유 요약(Q01)은 적재 SF가 아니라 수집 SF의 날짜 단계 뒤에서 돈다(`06-collect-dates.md` 14.5절, D-102).

### 16.1 Q08 구현 (D-127 · D-128 · D-129)

| 항목 | 구현 |
| --- | --- |
| SF | `WriteMapAResults` → `MapB`(`$.manifest.groups`, 문서마다, `MaxConcurrency` = `map_concurrency`, 재시도 2회, 실패는 그 문서만 `failed`) → `AboxLoad`(`rqa-glue-abox-load`, 2,700초) → `CuratedBuild`(`rqa-glue-curated-build`, 900초) → `ReadSummary`. 1차 `Load` 상태는 없어짐 |
| Map B Lambda | `ingest/compare/`(`handler.py`·`pairing.py`·`classify.py`·`prompts/`). 계획은 적재와 같은 코드(`glue/model.py`), 짝 순서·문턱·모델 호출 규칙은 D-127, 시작값 `thresholds.yaml` `compare.*` |
| 파일 | `staging/change/run_id=…/{doc_id}.json`(`schema_version` 1.0, 판 쌍마다 `rows[]` = `meta.clause_change` 칸 + `from_key`) · 검토 줄 `staging/review/run_id=…/{doc_id}.compare.jsonl`(`change_low_conf`) |
| abox-load | 1~6단계 + `glue/change_load.py`(파일 검사 → `meta.clause_change` upsert → 판 판정 → 레지스트리 `status`·`revision_counts`) + Map B 짝 `SUPERSEDES` + 존재표 → `staging/load/run_id=…/abox.json` |
| curated-build | abox.json의 문서를 다시 계획 → 7단계 → `summary.json`(`fingerprints`·`revisions`·`n_changes`·`compare_missing`·`compare_stale`) |
| 같음 증거 | `--stage abox` + `--stage curated` = `--stage all`(1차 `rqa-load`): 지문·curated 객체·레지스트리·Aurora 행 비교(`tests/unit/glue/test_load.py`, `pg` 마커 `test_load_pg.py`) |

## 17. 적재 게이트·개정 알림·무효화·Guardrails G3 [2차 Q09] (받은 07 §17·§18)

### 17.1 적재 게이트 전부 (받은 결정 적재-R19)

| 장치 | 규칙 |
| --- | --- |
| 건수 게이트 | curated-build 끝에 출처별 조항 수가 직전 실행보다 max(10%, 5행) 넘게 줄면 `StartIngestionJob`을 안 부르고 운영 알림, result_code `LOAD_HELD`. `parsed_prefix`는 그대로. 해제는 Glue 인자 `--allow_shrink "<사유>"`로 다시 돌리고 사유를 작업 로그에 남긴다(바닥·해제 절차는 그래프 줄어듦 가드와 같다, D-076) |
| 변경분만 쓰기 | 조항 파일 내용 해시가 같으면 다시 쓰지 않음(1차부터). 사이드카만 바뀐 판이 재임베딩되는지는 수집 통계로 확인(확인 필요) |
| 적재 지문 | 3차 `parse_snapshot`의 `fingerprint`(R03). 2차는 `summary.json`에 문서별 `{file_sha, n_clauses, content_hash}` |
| 호출 규율 | 스로틀은 SF Retry(BackoffRate 2, MaxAttempts 4). 일일 한도 초과는 재시도 없이 실행 실패 |
| 쓰기 대상 보호 | CDK context `allowed_accounts` + 2번 상태의 계정 비교(1차부터) |
| 스모크 | §12.2를 SF 마지막 상태(Lambda)로 옮김 + "현행 KB에 신구조문 대비표 0" 추가 |

### 17.2 무효화 (받은 결정 적재-R17)

| 단계 | 하는 일 |
| --- | --- |
| 입력 | 매니페스트 항목 `action: invalidate` + `reason`(수집 `reprocess` 또는 검토함이 만든 JSON을 사람이 CLI로). `force_reprocess: true`는 §3 0단계의 건너뛰기만 무시한다 — 불변 `parsed/`는 다시 쓰지 않고 적재 단계만 다시 돈다(D-049). 파서·규칙이 바뀐 재파싱은 `parsed_prefix`가 달라 이 표시 없이도 다시 처리된다 |
| 레지스트리 | `doc_status = invalid` + `reason`, `LATEST` 다시 계산 |
| abox-load | 그 판 `kg.node`·`meta.clause`에 `doc_status = invalid` 표시 + 그 문서의 구간과 `SUPERSEDES`를 남은 `final` 판으로 다시 계산해 잇고 닫는다(§9 문서 단위 재계산을 그대로 씀, D-076) |
| curated-build | 그 판 조항 파일 삭제 → KB 수집 때 벡터도 빠짐. 앞 판의 사이드카(`valid_to`) 다시 씀 |
| KB 필터 | `doc_status = final` 필터가 한 번 더 막음 |
| 보관 | `raw/`·`parsed/`는 지우지 않음 |

### 17.3 개정 알림 SNS와 적재 Guardrails G3

- 개정 알림: 새 버전 + 실질 변경만, `clause_change` 요약을 담는다. backfill·재처리 때는 끈다. `notified_at` 조건부로 재시도 때 두 번 안 간다. 토픽 `rqa-revision`, 게시 주체는 `rqa-sfn-ingest`뿐. 알림 형식은 `12-eval.md`(받은 11).
- 적재 Guardrails G3: `rqa-ingest-guard`(Standard tier, 프롬프트 공격 필터만). `trust`별로 `api_official`은 건너뜀, `web_official`은 문서 묶음, `untrusted`는 조항마다. 탐지된 묶음의 조항만 검토 `guardrails` + KB 보류. 작업은 Q09다(Guardrails G1·G2와 Memory는 Q14).
- 증거: 게이트별 테스트 · 의도적으로 줄인 실행이 `LOAD_HELD` · 무효화한 판이 KB 검색·`meta.clause` 조회에서 안 나오고 사슬이 남은 판으로 다시 이어짐 · 실질 변경이 있을 때만 메일 1통 · Guardrails G3 탐지 조항만 검토로 가고 나머지는 적재.

### 17.4 구현 (Q09, D-148~D-150)

| 항목 | 값 |
| --- | --- |
| SF 상태 | 잠금 → `MarkInvalid`(무효화 VER에 `doc_status = invalid`·`reason`·`invalidated_at`) → `MapA` → `MapB`(짝에 `source`·`invalidated`) → `GuardMap`(G3) → `KgPropose`(Q10, `--allow_shrink` 없음) → abox-load·curated-build(`--allow_shrink`) → `ReadSummary` → `IsHeld`(보류면 `NotifyHeld` `rqa-ops` → `LOAD_HELD`, KB 수집·`ingested_at` 없음) → … → `MarkIngested` → `HasNotice` → `MarkNotified`(`notified_at` 조건부) → `PublishRevision`(`rqa-revision`, 재시도 없음) → 잠금 해제. `RUN#…`/`META`·`Done`의 `result_code`는 `$.outcome` |
| 무효화 | 매니페스트 Lambda가 항목을 VER 항목으로 찾는다(없으면 `invalidate_target_not_found`). Glue는 그 판을 계획에서 직접 뺀다. 문서별 닫기 가드 50%는 무효화가 있는 문서에서 건너뛴다(실행 단위 게이트는 그대로). 판이 하나도 안 남으면 `DOC`·`LATEST`도 `invalid`, curated 파일 전부 삭제 (D-148) |
| `--allow_shrink` | 실행 입력 `allow_shrink`(500자 이하) → 매니페스트 Lambda(`$$.Execution.Input`) → Glue 2종. 없으면 `none`(Glue에 빈 인자를 넘기지 않음). 사유는 `summary.json` `gate.allow_shrink` (D-148) |
| 건수 게이트 | curated-build 끝, 출처별 `meta.clause` `final`·`draft` 행 수. 기준 = 직전 `LATEST_INGEST` 실행의 `gate.kb.baseline_next`(보류면 옛 기준을 이어 감, 첫 실행은 건너뜀). curated 파일은 쓰고 KB 수집만 보류한다(다음 수집이 맞춘다) (D-149) |
| 그래프 줄어듦 가드 | abox-load 끝, `kg/presence.json` 라벨·간선별 수. 보류면 저장된 파일을 그대로 둔다 (D-149) |
| 알림 | curated-build가 `summary.json` `notice`를 만든다: 이번 실행 `REVISED` 판 중 실질 변경 있고 `notified_at` 없는 판만, `backfill`·`reprocess`면 안 만든다. 형식 검사 `eval/notice_format.py`(EV-14) (D-150) |
| G3 | `rqa-guard-lambda`(역할 `rqa-parse-lambda`): 이번 실행에 들어온 판만. 묶음 `ingest.guard_batch_chars`, 호출 상한 `ingest.guard_max_calls`. 막힘·호출 실패(재시도 1회 뒤)·상한 초과 → `staging/review/run_id=…/{doc_id}.guard.jsonl` `guardrails` 줄(`clause_ver_id`) → abox-load가 그 조항을 curated/kb/에서만 뺀다. Lambda 자체가 실패하면 실행 실패(닫힘 쪽) (D-150) |
| 못 한 것 | 스모크를 SF 마지막 Lambda 상태로 옮기기(17.1 "스모크")는 하지 않았다. `HANDOFF.md` H-151 |

## 18. 3차 [R03 · R06 · R07 · R10] (받은 07 3차, 받은 14 §1)

| ID | 이름 | 이 문서와 닿는 곳 | 끝났다는 증거 | 의존 |
| --- | --- | --- | --- | --- |
| R03 | 실행 이력 레이크: S3 Tables `crawl_history`·`parse_snapshot`(Iceberg, `run_id` 키, `MERGE INTO`) + Athena 워크그룹 + 적재 지문 `fingerprint` | §17.1 지문 | 과거 시점 조회 1회 · 지문 대조로 적재 게이트 동작 | Q09 |
| R06 | 파서 비교 실습: KB 기본 파서 · FM 파서 · Docling · (로컬) PaddleOCR-VL·MinerU를 파싱 골든셋으로 비교 | §15 골든셋 | 파서별 경계 F1·누락·표 불일치 표 1장 | Q07 |
| R07 | 비교 KB: S3 Vectors 기반 `rqa-kb-compare`(다른 임베딩, 예 Cohere Embed v4) + API `kb=compare` + 웹 토글 | §12.1 | 같은 골든셋을 main·compare로 돌린 r@5·비용 비교 | Q11 |
| R10 | 실행별 차이로 그래프 되돌리기 + Map B 재비교 + 정정 알림(다시 잇기·구간 닫기는 Q09로 당김, D-076) | §17.2 | 실행 하나를 되돌린 뒤 그래프가 그 실행 전과 같음 · 정정 메일 1통 | Q09·Q10 |

- 받은 07 3차 이름 중 contextual retrieval 실험은 실험 항목(X)이다(`17-experiments.md`). 3차 R 번호는 받은 14 §1 기준이다.

## 19. 구현 순서와 테스트 포인트

### 19.1 구현 조각 → 작업 (받은 07 구현 순서 · P04 · P05 · P10)

| 조각 | 내용 | 의존 | 작업 |
| --- | --- | --- | --- |
| PI-01 | 계약 확인(`blocks`·`clauses`) + `ingest/parse/adapters/{api_xml,kordoc,pdfplumber,html}.py`(eCFR 어댑터 없음, D-103) + 픽스처 테스트 | `rqa_common`(P00) · 계약(`05-contracts.md`) | P04 |
| PI-02 | 머리글·분할 `ingest/parse/split/{law_kr,law_cfr,numbered,whole}.py`(`law_cfr`는 합성 픽스처만) + `config/clause_rules.yaml` + `contracts/clause_rules.schema.json` + `clause_key` 정규화·스냅샷 테스트 | PI-01 · `rqa_common.ids`(P00) | P04 |
| PI-03 | 품질 검사·`report.json`·누락 검사 `ingest/parse/quality.py` + `eval/parse_report.py` | PI-02 | P04 |
| PI-04 | 파싱 Lambda 핸들러(건너뛰기·판 확정·`.rN`·요약) + Dockerfile(RIE 스모크 HWPX·PDF 1건씩은 사람이 WSL) | PI-01~PI-03 · P02(`raw/`·`.meta.json`·레지스트리 판 항목·`identify_dates` 자리 함수) | P04 |
| PI-05 | `rqa-manifest-lambda`(`ingest/manifest/`, `doc_id` 묶음) | P02(매니페스트) | P05 |
| PI-06 | 유효 구간 계산(§10)·`meta.clause` 행 변환·레지스트리 확정(§9 7단계) + `glue/invariants.py`. `glue/abox_load.py`의 노드·간선 빌더·upsert·차집합 닫기와 `tests/fixtures/kg_temporal/`은 KG-02·KG-03(`08-graph.md`)이 맡고 여기서는 가리키기만 한다(D-102) | PI-04 | P05 |
| PI-07 | `glue/curated_build.py`(헤더·머리 문장·조각·표·사이드카·삭제) + `contracts/kb_metadata.schema.json` | PI-06 | P05 |
| PI-08 | `glue/load.py`(`--dry_run` `plan.json`) + `ingest/sfn/ingest.asl.json`(Task별 시간 상한·Catch, `FAILED` 쓰기, `RUN`/`LATEST_INGEST`) | PI-05 · PI-06 · PI-07 · KG-03 | P05 |
| PI-09 | `eval/kb_smoke.py` + `eval/smoke_queries.yaml` | PI-08 | P05 |
| PI-10 | Map A Distributed Map + Textract 분기 + `_ocr` 재사용 | PI-04 · PI-08 | Q06 |
| PI-11 | 적재 Guardrails G3 Lambda 단계 | PI-13 | Q09 |
| PI-12 | Map B `rqa-compare-lambda` + `meta.clause_change` + GR-03 본형 | PI-08 | Q08 |
| PI-13 | `rqa-load`를 abox-load·curated-build로 분리(코드 그대로) | PI-08 | Q08 |
| PI-14 | 건수 게이트·스모크 상태·`LOAD_HELD`·`--allow_shrink` | PI-13 | Q09 |
| PI-15 | 개정 알림 SNS | PI-12 · PI-13 | Q09 |
| PI-16 | 무효화 경로(다시 잇기·구간 닫기 포함)·`force_reprocess` | PI-13 | Q09 |
| PI-17 | §14 보강 규칙(표 → 행 · 줄바꿈 하이픈 · 대비표 · 개요식 번호 · 검토한 판 · 작은 규칙) | PI-02 · PI-03 | Q06 |
| PI-18 | §15 일반 규칙 대체 경로(`baseline`) + parse-ci 연결 | PI-02 · PI-03 · P08(파싱 골든셋 형식) | Q07 |

- 조각 번호는 받은 07의 PR 번호를 그대로 잇는다. 브랜치는 리포 정책대로 `feat/p04-parse` · `feat/p05-ingest-kb-graph`, PR 대상은 `develop`.

### 19.2 테스트 포인트

| 대상 | 확인 | 작업 |
| --- | --- | --- |
| 어댑터 3종+`html` | `kordoc` 출력 픽스처·합성 XML·텍스트·PDF로 blocks 스키마 통과 | P04 |
| 분할·`clause_key` | method별 키 예(§5 표) 전부 · 정규화 6규칙(`12조`·`제 12 조`·`§ 211.68`·원문자 · 허용 밖 글자와 중복 키는 바꾸지 않고 판 실패 + `parse_below`) · 부칙이 여럿인 법령에서 그 판의 부칙만 `부칙/…`이 되고 옛 부칙은 `coverage.known`에 세어 키가 안 겹침 · `(h)` 다음 `(i)` 판정 · 도입부 `0`과 `h.{k}` · `doc_id` 꼴(예 `GMP고시` 아님) · 모든 키가 `rqa_common.ids` 검사 통과 | P04 |
| `clause_key` 스냅샷 | 픽스처마다 키 목록 `tests/unit/snapshots/clause_keys/{case}.txt`와 대조(규칙을 고쳐 키가 바뀌면 diff로 드러남) | P04 |
| `clause_rules.yaml` | `contracts/clause_rules.schema.json` 통과(`make contracts`) · 로더가 스키마에 어긋난 파일을 거부 | P04 |
| 품질 검사 | 조항 수 ±10%·급감·번호 건너뜀·빈 조항·누락·표 불일치 각각이 올바른 `kind`를 냄 · `expected_clauses` null 처리 | P04 |
| 부칙 시행일 | 이 판의 부칙에서만 읽음 · 범위·나열 풀기 · 항 단위 단서와 상대 기한은 `effective_parse_fail` | P04 |
| 재현성 | 같은 입력 두 번 → `parser_version`·`text_sha` 같음 · 잠금이 바뀌었는데 semver가 같으면 실패 · `date_rules`를 바꾸면 `h8`이 바뀜. 로컬 파싱 CLI 이름은 P04가 정해 보고 | P04 |
| 핸들러 | `moto` S3·DynamoDB. `ingested_at` + 같은 `parsed_prefix`면 `skipped` · 이미 있는 `report.json`이면 재파싱 없이 같은 요약 · 확정 날짜가 겹치면 `.r2`·`.r3`(같은 묶음의 앞 항목 포함) · 날짜 확정이 수집 때와 같은 입력 묶음을 넘김 · 폐지일자 → `repealed_date` | P04 |
| 변환 순수 함수 | 조항 → 행, 간선, 사이드카. Data API 가짜 어댑터 | P05 |
| 유효 구간 | `tests/fixtures/kg_temporal/`(KG-02) 전부: §10 불변식 4개 · `window_state` 4종 · 같은 날짜 `.rN` 순 · 센티널 판의 정렬과 앞 판 닫기 · 폐지 문서 현행 0개 · 폐지 판은 `final` + `valid_to` = 폐지일이라 폐지 전 `as_of`에는 나옴(D-099) · `LATEST` 재계산이 `final` 판 중 `version_ord` 최대 | P05 |
| 닫기 | v2를 나중에 넣으면 낡은 `SUPERSEDES`가 닫힘 · 재파싱으로 키가 바뀌면 `meta.clause`·curated 차집합 · 50% 가드 · 일부 판을 못 읽으면 닫지 않음 · `positional` 키 간선에 `key_stability` 표시(확신 0.6은 Q08) | P05 |
| 급감 보류 | `rules_mismatch` 판이 `held[]`로 가고 `meta.clause`·curated에 안 들어감, `MarkIngested` 대상이 아님 | P05 |
| 사이드카·조각 | 스키마 통과 · 날짜 정수 · `piece_no` · `published_at` 없으면 키 생략 · 조각 2번부터 머리 문장 · 상한 경계(추정식) · 문장 하나가 상한을 넘는 경우 | P05 |
| 멱등 | 같은 매니페스트 두 번 → `meta.clause`·`kg.node`·`kg.edge`·curated 파일 수 그대로, 두 번째 `kb_changed = 0` | P05 |
| SF 정의 | ASL 검사: 실패 경로가 잠금을 풀고 `Fail.Error`가 결과 코드 · `invalidate` 매니페스트는 `LOAD_FAILED` · `MarkIngested`가 `loaded[]`만 돎 · 모든 Task에 `TimeoutSeconds`·Catch, SF 전체 시간 > 단계 상한 합, 잠금 수명 > SF 전체 시간 · Map A Catch가 `FAILED`를 씀 · 같은 `doc_id` 직렬 · 성공 끝에 `RUN`/`LATEST_INGEST` | P05 |
| SQL | upsert·닫기·되살아남(마커 `pg`) | P05 |
| CDK | `RqaData`에 KB·데이터 소스, `RqaIngest`에 SF·Glue 작업 존재(`cdk synth`까지) | P05 |
| 게이트 | 줄어든 실행 → `LOAD_HELD`·KB 수집 안 불림 · `--allow_shrink`로 해제 · 알림 1회 · 무효화 판이 검색에서 빠지고 사슬이 다시 이어짐 | Q09 |

- 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만 둔다. 수집 원문(`raw/`·`parsed/`·`curated/`)은 리포에 넣지 않는다(받은 13 §2).
- 파싱 골든셋 6~8개는 `tests/golden/parse/`에 둔다. 원문은 H-28에서 이용 조건을 확인한 출처만 짧은 발췌, 그 밖은 직접 쓴 합성 글이다(D-101). 없으면 합성 픽스처로 단위 테스트만 하고 정답은 사람이 검수한다(받은 P04).
- 자동 테스트에서 외부 규제 사이트·AWS를 부르지 않는다. 컨테이너 빌드·RIE 스모크·표본 적재·KB 수집·HYBRID Retrieve 1회는 사람이 WSL에서 한다.

## 20. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-022 | 받은 04 목록 밖 스키마 | `contracts/clause_rules.schema.json`(P04) · `contracts/kb_metadata.schema.json`(P05) | §4 · §11.4 · §19 |
| D-037 | 머지 뒤 단계 확인 | P04 → 단계 S3 · P05 → 단계 S4·S5. 확인은 머지 뒤 다음 배포일에(D-102 보정) | §1 |
| D-039 | `parser_version` 꼴 | `parse-{semver}+kordoc-{v}+rules-{h8}`. Python 의존성은 semver에 귀속, Q06도 마디를 더하지 않음. `h8` 입력에 `date_rules`·`expected_clauses` 포함 | §6.1 · §7.1 · §14 |
| D-040 | 조항 수 급감 | 1차는 다시 나누지 않고 싣지 않음(`held[]`). 대체 경로는 Q07 | §7 · §9 · §15 |
| D-041 | 파싱 컨테이너 Node | 24.22.2. `kordoc`이 안 돌면 멈추고 묻기 | §2 · §3 |
| D-042 | 무효화 귀속 | Q09. 1차에 `invalidate`가 오면 `LOAD_FAILED` | §8.2 · §13 · §17.2 |
| D-043 | `open_no_start`의 `valid_from` | 센티널 `10000101`과 딸린 규칙 | §10 · §11.4 |
| D-044 | 문서 단위 재계산·차집합 닫기(GR-01) | P05에 넣음. 50% 가드 | §9 · §13 |
| D-045 | 폐지·대체 문서(GR-05 B안) | 안내는 `notices[]`·`replaces` 등. `doc_status` 코드는 함수 하나(판 상태는 D-099) | §10 |
| D-046 | 1차 TBox 범위 | `kg/ids.py` + 최소 검사 4항목 | §9 |
| D-047 | `presence.json`의 `run_id` | `ingest_run_id` | §9 |
| D-048 | 위치형 키 짝의 확신(GR-03) | `key_stability`. 유사도 검사(0.3 미만이면 0.6)와 본형은 Q08, P05는 표시만(D-103 보정) | §5 · §9 · §16 |
| D-049 | `force_reprocess` · 토큰 상한 | 건너뛰기만 무시(Q09) · 추정식이 상한의 정의 | §3 · §11.3 · §17.2 |
| D-050 | SQL 테스트 | PR CI PostgreSQL 컨테이너(마커 `pg`) | §9 · §19.2 |
| D-074 | enum 값 추가 등급 | MINOR 덧붙임. `outline`·`parts_only`는 Q06 장부 | §4 · §14 |
| D-075 | 사이드카 2차 추가 칸 | `codes`·`dup_group`만 | §11.4 |
| D-076 | 무효화 뒤 다시 잇기(GR-09) | Q09. 줄어듦 바닥 max(10%, 5행), 해제 `--allow_shrink` | §17 · §18 |
| D-092 | DN에 없던 보강안 | GR-02(조항 단위 구간) · GR-16(스모크 검사 2개) · GR-20(머리 문장·제목 마디) 채택 | §4.3 · §10 · §11.2 · §12.2 |
| D-094 | KB 스모크 기준 | 층화 표본 20개 중 19개 이상, 검사 6개 | §12.2 |
| D-095 | 조항 경로 문법 | 범위 마디·정규화 순서, 검사는 `rqa_common.ids`. 문법·정규식 정본은 `04-data-model.md`(D-102) | §5 |
| D-099 | 폐지 문서의 판(DN-14) | 판·조항은 `final` + `valid_to` = 폐지일. `withdrawn`은 레지스트리 `DOC`·`LATEST`와 Regulation `props.lifecycle`에만. 폐지 전 시점 질의는 그 판으로 답함 | §0 · §3 · §9 · §10 · §11.4 · §19.2 |
| D-101 | 파싱 골든셋 원문(DN-72) | H-28에서 이용 조건을 확인해 `license`에 적은 출처만 짧은 발췌, 그 밖은 직접 쓴 합성 글. Q07부터 | §15 · §19.2 |
| D-102 | 정합성 보정 | P04 의존 = P02 · 배포 확인은 다음 배포일에 · `clause_key`는 04 문법·정규식 안의 덧붙임만(`~k`·`부칙(yyyymmdd)` 없음, 허용 밖 글자·중복은 판 실패 + `parse_below`, 부칙은 그 판 자신의 것만) · `.rN`은 Map A가 매기고 같은 `doc_id` 직렬, 1차 `window_conflict` 없음 · `FAILED`는 적재 SF가 · `LATEST` 재계산 = `final` 판 중 `version_ord` 최대 · `RUN`/`LATEST_INGEST` + `manifest_run_id` · 검토 줄 파일 `{doc_id}.{file_sha}.jsonl` · Task별 시간 상한·Catch · `ingest_run_id`는 수집 `run_id`에서 · 날짜 확정은 수집과 같은 입력 묶음 + `repealed_date` · 적재 범위와 임시 문서 행의 문서 정보 · `draft` 판도 적재 · `source_url` · `superseded`는 예약만 · kg-propose는 Q10 U3 · 사유 요약은 수집 SF · PI-17/PI-18 나눔 · PI-06은 KG-02·KG-03을 가리킴 · parse-ci는 필수 체크 아님 | §1 · §3 · §5 · §7 · §8 · §9 · §10 · §14~§16 · §19 |
| D-114 | P04 구현 값 | 부칙 식별 엄격 · 판 확정 입력(수집 추출 함수, `api_fields`는 본문) · `.rN` 비교 대상 · 실패 판 파일 · `known_gaps` 전역 · 조 제목은 `section_path`만 · 파싱 Lambda 입력 꼴·검토 줄 칸 · 잠금 지문 · `kordoc` 4.25.45 · 로컬 CLI `python -m ingest.parse.cli` | §3 · §4.1 · §7 · §7.1 |
| D-103 | 과도 정리 | eCFR 어댑터는 입력에 행이 생길 때(`law_cfr`는 enum·합성 픽스처만) · GR-03 유사도 검사는 Q08 | §2 · §4.2 · §5 · §9 · §16 |

- 남은 사람 결정: 없음(DN-14 → D-099, DN-72 → D-101).

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 날짜 표기 | 받은 07 §7 "12/7 RIE 스모크", §11-3 "12/8에 800과 비교", §17 "12/7 통계" | "P04 머지 뒤 WSL" · "배포 뒤 확인" | 받은 13 §1, `AGENTS.md` 4절 |
| 브랜치 이름 | 받은 P04 `p04-parse`, 받은 P05 `p05-ingest-kb-graph` | `feat/p04-parse` · `feat/p05-ingest-kb-graph` | `inputs/README.md` 2절 |
| `clause_key` 둘째 마디 | 받은 P04 메모의 예 `MFDS/GMP고시/제12조의2` | 레지스트리 `doc_id` | 받은 03 §6, 받은 07 §4 |
| 조항 경로 문법 | `ns` = `부칙` · `별표n` · `Annexn` 하나. 번호 없는 문단은 §3 `0` / §4 `h.{순번}` | `별표n의m`·`서식n`·`Appendix`·`Part` · 범위 2단 · 범위만으로 된 조항(모두 04 경로 마디 정규식 안). 부칙은 그 판 자신의 것만 `부칙/…`. 중복 꼬리·글자 바꾸기 없이 판 실패 + `parse_below`. 도입부 = `0`, 제목 단락 = `h.{k}` | 덧붙이기라 받은 예는 그대로 유효(D-095). 정규식 밖 꼴은 쓰지 않는다(D-102) |
| 폐지 문서의 판 | 받은 07 §2·§10: 폐지일자 → `doc_status = withdrawn`, `valid_to` = 폐지일 | 판·조항은 `final` + `valid_to` = 폐지일, `withdrawn`은 문서 상태(`DOC`·`LATEST`·Regulation)에만 | 폐지 전 시점 질의에 답하게(D-099) |
| eCFR | 받은 07 §1: eCFR XML 1차 | 어댑터는 입력에 21 CFR 본문 행이 생길 때. `law_cfr`는 enum·합성 픽스처만 | 입력에 대상 행이 없다(D-103) |
| 신구조문 대비표 키 | 받은 07 §14: 문서 키 `~compared` | 조항으로 만들지 않고 `report.json` 표시만 | `~`는 04 경로 마디 정규식 밖(D-102) |
| Glue 3종 | 받은 07 §16: Q08에 kg-propose·abox-load·curated-build | Q08은 abox-load·curated-build, kg-propose는 Q10 U3 | kg-propose가 Q10 그래프 작업에 딸린다(D-102) |
| `parser_version` | 받은 07 §7 `+pdfplumber-{v}`, 2차 `+textractor-{v}` | 받은 03 §6 꼴. Python 의존성은 semver에 귀속 | D-039 |
| 파싱 컨테이너 Node | 받은 07 §1 "Node 20+" | 24.22.2 | `AGENTS.md` 2.1(D-041) |
| 재실행 건너뛰기 | 받은 07 §8-2 "1번(매니페스트 검사)에서 건너뜀" | 파싱 Lambda 0단계 | 매니페스트 Lambda는 레지스트리를 읽지 않고 `parser_version`을 모른다 |
| 급감 판 | 받은 P04 "baseline으로 다시 분할" / 받은 07 §6 "싣지 않음" | 1차는 싣지 않음, Glue가 `held[]`로 뺌 | D-040 |
| Glue 단계 순서 | 받은 07 §9 레지스트리 → 구간 → `meta.clause` → 그래프 → curated → 검토 | 문서 단위로 계산 → Aurora 트랜잭션 → curated → 레지스트리 | 중간 실패 때 반쯤 실린 문서가 조회되지 않게 |
| 닫기 | 받은 08 §10: 닫기는 2차, 1차 `in_source = true` 고정 | P05에서 문서 단위 차집합 닫기 | D-044 |
| 조항 `valid_to` | 받은 07 §10: 다음 `final` 판의 `valid_from` | 같은 `clause_key`의 다음 조항 `valid_from` | D-092(GR-02) |
| 실패 경로·실행 기록 | 받은 07 §8-2 "→ `ReleaseLock` → `Fail`" | `ReleaseLockOnError`·`WriteRunMeta`를 따로 둠, 잠금 시각은 Lambda가 계산 | 성공 경로와 섞이지 않게, 적재 실행의 `result_code`를 레지스트리에 남기게 |
| 토큰 상한 | 받은 07 §11-3 "한국어 × 1.0, 영어 ÷ 4" 추정 | 글자 종류별 추정식을 정의로 고정 | D-049 |
| 조각 머리 | 받은 07 §11-3: 별표 조각만 머리 행 반복 | 조각 2번부터 조항 머리 문장 반복, `section_path`에 제목 | D-092(GR-20) |
| KB 스모크 | 받은 07 §13: 표본 10개, 검사 4개, `valid_to < 오늘` | 표본 20개 중 19개, 검사 6개, `valid_to ≤ 오늘` | D-094 · 반열림 구간 |
| 사이드카 칸 | 받은 07 §11-4: `trust` 없음, 2차에 `rules_reviewed` 추가 | `trust`는 1차에 포함, `rules_reviewed`는 넣지 않음 | 받은 03 §5가 우선 · D-075 |
| 2차 이름 | 받은 07 §14 검토 kind `ocr_confidence` · 받은 04 §3 enum에 `outline`·`parts_only` 없음 | `ocr_low_conf` · Q06에서 enum 덧붙임 | 받은 03 §3.6이 정본 · D-074 |
| 적재 마무리 | 받은 05 §3.5의 `rqa-ingest-finalize` Lambda | 없음(SF SDK 통합) | 받은 12 #7 |
| 건수 게이트 · 다시 잇기 | 받은 05 §3.5·받은 01 F4-04: 건수 게이트 1차 / 받은 07 §18: 다시 잇기 3차 | 건수 게이트는 2차(바닥 5행·해제 인자 추가), 다시 잇기는 Q09 | 받은 12 #6 · D-076 |
| 적재 Guardrails G3 작업 | 받은 문서마다 Q09 또는 Q14 | Q09 | 적재 SF의 한 단계다 |
| 산출물·기록 위치 | `aidlc-docs/`, `docs/design/` | 산출물 폴더 없음(기준선이 정본, D-105), `inputs/design/` | `inputs/README.md` 2절 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| `kordoc` 4.25.45의 HWPX·PDF 파싱 품질, Node 24.22.2에서의 동작, 컨테이너 ARM64 빌드 | P04 머지 뒤 | CI `make engine-smoke`(합성 PDF, H-67) · 사람이 WSL에서 `docker buildx` + RIE 스모크 1건씩 (H-31) · 실제 문서 표본 로컬 파싱 (H-69) |
| 파싱 Lambda 메모리 3,008MB · 900초 · `/tmp` 4GB | P04 뒤 | 표본 실행에서 실측 (H-31) |
| 법령·행정규칙 API XML이 부칙 단위마다 공포일·공포번호를, eCFR XML이 Subpart·§ 표제를 주는지(추정) | P04 → H-68 | 실제 응답 1건으로 만든 짧은 픽스처. 그 판 자신의 부칙을 가려내는 데 필요하다. 가려내지 못하는 꼴이면 그 판은 `parse_below`(§4.2) |
| `.txt.metadata.json` 이름 규칙이 KB 데이터 소스와 맞는지, 키에 `#`·`@`·`+`·한글이 있어도 수집되는지 | P05 뒤 | 표본 적재 후 KB 문서와 대조. 안 되면 계약(조각 파일 이름) 변경이라 멈추고 묻는다 (H-32) |
| KB 숫자 필터 + HYBRID 동시 동작 | P05 뒤 | 사람이 `Retrieve` 1회. 안 되면 도구 후처리 (H-32) |
| 사이드카만 바뀐 판이 재임베딩되는지 | P05 뒤·Q09 | SF `Done` 출력의 수집 통계 (H-32) |
| 실제 임베딩 토큰 대 추정 토큰 비율 | P05 뒤 | 스모크에서 표본 측정 (H-32) |
| 조각 상한 1,500토큰 대 800 | P08 뒤 | 같은 골든셋으로 비교. 바꾸면 `header_version`을 올리고 전량 재적재 |
| Glue Python Shell 1 DPU · Data API 묶음 크기 · 0 ACU에서 깨어날 때의 오류 이름과 지연 | P05 뒤 | 표본 적재 시간 실측 (H-33) |
| ASL 검사 도구로 `ingest.asl.json`을 AWS 없이 검증할 수 있는 범위 | P05 | `cdk synth` + 정의 JSON 구조 테스트. 실행 검증은 배포 뒤 |
| Textract 한도·스로틀 | Q06 전 | 사람이 계정 한도 확인 |
| 파싱 골든셋 정답 검수 | Q07 | 사람이 검수(`status: draft` → 확정) (H-44) |

## 수용 기준

- [ ] [1차 P04] 표본의 `kind = regulation` 문서마다 `report.json`이 있고 조항 수·누락·표 불일치·스키마 결과가 있다. 모든 `clauses.json`이 스키마를 통과하고 모든 `clause_key`가 `rqa_common.ids` 검사와 §5 테스트를 통과한다.
- [ ] [1차 P04] 옛 부칙이 함께 실린 법령 픽스처에서 그 판 자신의 부칙만 `부칙/…` 조항이 되고 옛 부칙은 `report.coverage.known`에 세인다. 키가 겹치거나 허용 밖 글자가 있는 픽스처는 판 실패 + `parse_below`. `clause_key` 스냅샷 테스트가 있다(D-102).
- [ ] [1차 P04] P04는 P02만 기다린다. P03 전에는 `identify_dates` 자리표시로 테스트가 돈다(D-102).
- [ ] [1차 P04] 같은 입력을 두 번 파싱하면 `parser_version`·`text_sha`가 같다. `date_rules`를 바꾸면 `parser_version`이 바뀐다.
- [ ] [1차 P05] 같은 매니페스트로 `rqa-ingest`를 두 번 돌려도 `meta.clause`·`kg.node`·`kg.edge`·curated 파일 수가 그대로다. 중간 실패 뒤 재실행하면 남은 항목만 처리된다.
- [ ] [1차 P05] §10 불변식 4개와 §9 집합 불변식이 `tests/fixtures/kg_temporal/` 전부에서 통과한다. 과거판을 나중에 넣으면 낡은 간선이 닫힌다.
- [ ] [1차 P05] 폐지일이 있는 판 픽스처에서 판·조항은 `final` + `valid_to` = 폐지일이고 `DOC`·`LATEST`만 `withdrawn`이다(D-099).
- [ ] [1차 P05] Map A 항목이 실패하면 Catch가 그 판 `VER`을 `FAILED`로 쓴다. 성공한 실행은 `RUN`/`LATEST_INGEST`에 `manifest_run_id`를 남긴다. SF 정의 테스트가 Task마다 `TimeoutSeconds`·Catch를 확인한다(D-102).
- [ ] [1차 P05] `rules_mismatch` 판은 실리지 않고 `held[]`에 남는다. 잠금 상태의 두 번째 실행은 `LOCKED`로, `invalidate`가 든 매니페스트는 `LOAD_FAILED`로 끝난다.
- [ ] [1차 P05] 사이드카 예가 `contracts/kb_metadata.schema.json`을 통과한다. `cdk synth`가 KB·SF·Glue 작업을 포함한다.
- [ ] [1차 P05] 사람이 돌린 `eval/kb_smoke.py`의 여섯 검사가 통과한다(단계 S4).
- [ ] [2차 Q06] 스캔 쪽 PDF에서 Textract가 그 쪽만 부르고 두 번째 파싱 때 다시 부르지 않는다.
- [ ] [2차 Q07] 기준 미달 PR이 parse-ci에서 실패한다. 급감 판이 `baseline`으로 실리고 검토에 남는다.
- [ ] [2차 Q08] 개정 전후 판 문서에서 `meta.clause_change` 행과 판 판정이 나오고, abox-load·curated-build 결과가 `rqa-load`와 같다.
- [ ] [2차 Q09] 줄어든 실행이 `LOAD_HELD`로 끝나고 KB 수집이 안 불린다. 무효화한 판이 검색·`meta.clause`에서 안 나오고 사슬이 다시 이어진다. Guardrails G3 탐지 조항만 검토로 간다. 개정 알림은 실질 변경이 있을 때 한 번만 간다.
- [ ] [3차] R03·R06·R07·R10의 증거(§18)가 각 작업에서 나온다.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
