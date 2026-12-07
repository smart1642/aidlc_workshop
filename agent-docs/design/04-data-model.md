# 04 데이터 모델

> 저장소(S3·DynamoDB·Aurora·KB)마다 무엇을 어떤 이름·키·컬럼으로 두고 누가 쓰는지 한 곳에 모은다. 이름과 핵심만 싣고 DDL·속성 전문은 받은 03을 가리킨다.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 저장소별 역할 · S3 접두사 전부 · 레지스트리 키·항목·속성·인덱스·쓰기 규칙·접근 패턴 · Aurora 스키마·테이블·핵심 컬럼·마이그레이션 규칙 · DB 사용자 5개·시크릿·GRANT · KB `.metadata.json` 필드 · ID 규칙과 정규식 · 값 목록과 상태 전이 · 유효 구간 규칙 · 순서별 생성·채움 | JSON 계약 본문·도구 인자·API 경로·결과 CSV 18칸 정의(→ `05-contracts.md`) · 수집 판정·날짜 규칙(→ `06-collect-dates.md`) · 분할·조각·유효 구간 계산·적재 절차(→ `07-parse-ingest-kb.md`) · TBox·간선 생성 규칙(→ `08-graph.md`) · 도구 SQL·필터 적용(→ `09-retrieval-agent.md`) · 리소스 생성·IAM·수명 주기 구현(→ `13-infra-security-ops.md`) · 작업 단위 확정(→ `14-delivery-plan.md`) · DDL 전문(→ 받은 03 §3·§4) |

근거: 받은 03 §0~§7 · 받은 12 #1~#4·#8·#13·#19 · 받은 13 §1~§4 · 받은 14 §1 · 받은 06 §3~§10·§15 · 받은 07 §2·§4·§7~§12·§16·§18 · 받은 08 §1·§2·§5·§7·§9·§10 · 받은 01 §3 · 받은 04 §1·§5 · 받은 P10 · D-015·D-016·D-018·D-019·D-020·D-095

표기: `(확인 필요)`·`(추정)`·시작값은 `00-conventions.md` 8절. "원문"은 받은 묶음이 근거로 삼은 아키텍처 문서를 뜻한다. 받은 03이 `(제안)`으로 표시한 항목(추가 컬럼, `RES#`·`DOC` 항목, GSI2, DB 사용자 이름, `ATT`·`HOST` 키)은 이 문서의 값으로 확정했다(D-095). 작업 ID(P0N·Qnn·Rnn)의 정본은 `14-delivery-plan.md`다.

## 0. 한눈에

```text
config/targets_public.csv → 수집 → S3 raw/ (+ .meta.json) → 파싱 → S3 parsed/…/{blocks,clauses,report}.json
                              ↓                                          ↓
            DynamoDB rqa-registry                               Glue rqa-load
            (VER · LATEST · DOC · RES · RUN · LOCK)               → Aurora meta.clause · kg.node · kg.edge · review.item
                              ↓                                   → S3 curated/kb/*.txt + .txt.metadata.json → Bedrock KB → Aurora bedrock_integration
                    결과 CSV(18칸, 요청 때 만듦)                    → S3 kg/presence.json
에이전트 → Aurora app.query_log        평가 → Aurora app.eval_run · app.eval_item
```

- 저장소: S3 버킷 1개(`rqa-data-{account}`) · DynamoDB `rqa-registry` · Aurora `rqa-aurora`(스키마 `meta`·`kg`·`review`·`app`·`bedrock_integration` + 시험용 `rqa_test`) · Bedrock KB 메인 1개 · Git(`kg/`·`config/`·`contracts/`).
- [1차]에 1차 테이블·필드·키를 만든다. 뒤 작업은 테이블·컬럼·인덱스·항목·필드·값을 덧붙이기만 하고 기존 것은 고치지 않는다. 더한 것은 `05-contracts.md` 10.2절 장부에 한 줄(받은 01 §3, D-102).
- 시점 필터에 쓰는 날짜는 어디서나 `YYYYMMDD` 정수다. 구간은 반열림 `valid_from ≤ as_of < valid_to`.
- 센티널은 셋이다: 현행 끝 `VALID_TO_OPEN = 99991231`(문자열 `"9999-12-31"`) · 시작일 모름 `VALID_FROM_UNKNOWN = 10000101`(문자열 `"1000-01-01"`, D-043) · 시점 없는 노드 `VALID_FROM_TIMELESS = 0`(`kg.node`만, D-080). 상수는 `rqa_common.ids`에 둔다.
- 과거 판도 `doc_status = final`로 두고 구간으로만 가른다(받은 12 #3). 폐지된 문서의 판도 `final`이고 `valid_to = 폐지일`로 닫는다. `withdrawn`은 레지스트리 `DOC`·`LATEST`(문서 상태)와 Regulation 노드 `props.lifecycle`에만 쓴다(D-099). `superseded`는 값만 예약하고 어디에도 쓰지 않는다(D-102).
- `clause_key`의 조항 경로는 원문 표기 꼴, 둘째 마디는 레지스트리 `doc_id`다(받은 12 #1).
- `site_code`는 `PUB-{출처}-{nnn}`. 결과 CSV 17·18칸 `ref_enfc`·`diff_vs_ref`는 항상 빈 값이고 어디에도 저장하지 않는다(받은 13 §1, D-016).
- ID 문법·정규식의 정본은 7절이고 코드는 `rqa_common.ids` 한 모듈이다(D-095).
- 이 문서에 반영된 결정은 11절. 남은 사람 결정은 없다.

## 1. 저장소별 역할

받은 03 §0.

| 저장소 | 담는 것 | 왜 여기 | 순서 |
| --- | --- | --- | --- |
| S3 `rqa-data-{account}` | 원문·파싱 결과(불변)·KB 입력·매니페스트·중간 산출물 | 파일·불변 경로·계보 | [1차] P01 |
| DynamoDB 레지스트리 `rqa-registry` | 문서·판 상태, 현행 포인터, 적재 잠금, 날짜·근거(결과 CSV 원천) | Aurora가 0 ACU여도 바로 읽고 씀(수집-R2) | [1차] P01 |
| Aurora PostgreSQL Serverless v2 `rqa-aurora` | 조항 원문(`meta`), 그래프 ABOX(`kg`), 검토함(`review`), 질의·평가 기록(`app`), KB 벡터(`bedrock_integration`) | 조인·필터·pgvector HYBRID 한 곳(인프라-R2·운영-R10) | [1차] P01 |
| Bedrock KB 메인 | 조각 임베딩(Titan V2 1024차원, 청킹 NONE, HYBRID) | 관리형 RAG(검색-R2) | [1차] P05 |
| Git(`kg/`·`config/`·`contracts/`) | TBox·어휘·주제·인용 규칙, `sources.yaml`, 계약 스키마 | 정본은 파일(그래프-R1) | [1차] P00 |
| S3 Tables `crawl_history`·`parse_snapshot` | 실행 이력 레이크 | 이름만 | [3차] R03 |
| S3 Vectors 비교 KB | 비교 KB | 이름만 | [3차] R07 |

## 2. S3 접두사

받은 03 §1. 버킷은 하나이고 접두사로 단계를 나눈다.

- 이름 규칙 `rqa-data-{account}`. 실제 이름·계정 ID는 코드·문서·커밋에 쓰지 않는다(공개 리포).
- 버킷 설정: 퍼블릭 차단, TLS 강제, 기본 SSE-KMS(`alias/rqa-data`) + Bucket Key, 버전 관리 켬 + 이전 버전 7일 만료(원문).

| 접두사·파일 이름 | 내용 | 쓰는 주체(역할) | 읽는 주체 | 수명 주기 | 순서 |
| --- | --- | --- | --- | --- | --- |
| `raw/{source}/{doc_id}/{file_sha}.{ext}` | 원문(덮어쓰기 없음) | 수집 Lambda(`rqa-collect-lambda`) | 파싱 Lambda, 적재 SF(Textract 입력, 2차) | 30일 후 Intelligent-Tiering | [1차] P02 |
| `raw/{source}/{doc_id}/{file_sha}.meta.json` | 메타 사이드카(아래 필드, 스키마 `raw_meta.schema.json` — D-022) | 수집 Lambda | 파싱 Lambda | 원문과 같음 | [1차] P02 |
| `raw/{source}/{doc_id}/{page_sha}.html` | 화면에서 본체로 넘어간 경우의 화면 HTML(`page_sha` = 그 바이트의 sha256 hex). 판 항목은 만들지 않는다. `page_field` 근거의 `date_snippet` 대조용(덧붙임, D-102) | 수집 Lambda | 평가 | 원문과 같음 | [1차] P02 |
| `raw/_quarantine/{run_id}/…` | 격리 파일 + 이유. 하위 꼴 `{source}/{doc_id}/{file_sha}.{ext}` + `.reason.json`(받은 06 §6) | 수집 Lambda | 사람 | 30일 뒤 삭제 | [1차] P02 |
| `raw/{source}/{doc_id}/manual/…` | 쓰지 않는다. 손으로 받은 파일도 일반 경로 `{file_sha}.{ext}`에 두고 `.meta.json`에 `collector.stage=manual`만 표시 | 사람(CLI) | 수집 SF 해시 단계 | — | [1차] P02 |
| `manifests/{run_id}.json` | 수집 → 적재 매니페스트(지우지 않음) | 수집 finalize Lambda(받은 12 #8), 사람(재처리·무효화) | 매니페스트 검사 Lambda, 적재 SF | 보관 | [1차] P02 |
| `manifests/input/{run_id}.csv` | 실행 입력 CSV: `config/s1_sample.csv` ∪ `config/golden_docs.csv`의 입력 11칸(`06-collect-dates.md` 4.4절, D-031). 받은 `{파일명}` 자리에 `run_id`를 쓴다 | 실행 CLI(사람) | 수집 SF `Targets` | 보관 | [1차] P02 |
| `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/blocks.json` | 공통 블록 | 파싱 Lambda(`rqa-parse-lambda`) | 파싱 Lambda(분할) | 불변. 미사용 `parser_version` 폴더는 이후 90일 삭제 규칙 | [1차] P04 |
| `…/{parser_version}/clauses.json` | 조항 | 파싱 Lambda | Glue(`rqa-load`), Map B(2차) | 불변 | [1차] P04 |
| `…/{parser_version}/report.json` | 품질 보고(조항 수·coverage·표·길이 분포·스키마 결과) | 파싱 Lambda | Glue, 사람, 평가 | 불변 | [1차] P04 |
| `parsed/{source}/{doc_id}/{file_sha}/_ocr/textract.json` | Textract 결과(파일당 1번, 재사용) | 적재 SF(Textract OutputConfig) → 파싱 Lambda가 합침 | 파싱 Lambda | 불변(반출 대상) | [2차] Q06 |
| `staging/parse/run_id={run_id}/` | Map A 결과. 1차 파일은 `results.json`(받은 07 §8-2) | 적재 SF(`rqa-sfn-ingest`) | Glue | 7일 뒤 삭제 | [1차] P05 |
| `staging/review/run_id={run_id}/{doc_id}.{file_sha}.jsonl` | 검토함 항목. 같은 문서의 판 여러 개가 한 실행에 와도 파일이 겹치지 않게 `file_sha`를 붙인다(받은 07 §2, D-102) | 파싱 Lambda(Map A·B) | Glue → `review.item` INSERT | 7일 | [1차] P04·P05 |
| `staging/change/run_id={run_id}/` | Map B 조항 비교 결과 | Map B Lambda(파싱 역할) | Glue abox-load | 7일 | [2차] Q08 |
| `staging/crawl/run_id={run_id}/` | 수집 Map 결과(Q04부터 `ResultWriter`의 `{map run id}/manifest.json`·결과 파일), 대상 목록 `targets.json`, [2차] Q04 출처 목록 `sources.json`(Distributed Map `ItemReader`), 실행 요약 `summary.{json,md}`(손으로 받을 행 목록 포함 — `06-collect-dates.md`), 실행당 1번 읽은 `robots/{host}.txt`(덧붙임, D-102). [2차] Q02부터 수집 쪽 검토 항목 `review.jsonl`(`review.item` 줄 형식. Q15부터 적재가 `review.item`에 넣는다, D-170 — `06-collect-dates.md` 14.2절) | 수집 SF, `rqa-collect-targets` | 수집 finalize Lambda(매니페스트 생성) · Glue(Q15, `review.jsonl` → `review.item`) | 7일 | [1차] P02 |
| `staging/load/run_id={run_id}/summary.json` | Glue 적재 요약. 싣지 않은 판은 `n_held`·`held[]`에 적는다(D-040) | Glue | 적재 SF(건수 게이트) | 7일 | [1차] P05 |
| `staging/load/run_id={run_id}/plan.json` | Glue `--dry_run` 때만: 문서별 `{upsert, unchanged, closed, kb_write, kb_delete, held}`(덧붙임, D-102 · `07-parse-ingest-kb.md`) | Glue | 사람 | 7일 | [1차] P05 |
| `staging/athena/` | Athena 결과 | 수집·적재 SF | — | 7일 | [3차] R03 |
| `curated/kb/{doc_id}/{file_stem}.txt` + `.txt.metadata.json` | KB 입력: 맥락 헤더 + 조각 본문 + 사이드카 | Glue(`rqa-load`, 2차 `curated-build`) — 삭제 포함 | KB 데이터 소스(`rqa-kb-main`) | 무효화 판은 삭제 | [1차] P05 |
| `kg/staging/`, `kg/proposals/` | ABOUT 제안·TBox diff. 어휘 대기열 `kg/staging/vocab_queue.jsonl`(받은 08 §6-2) | Glue kg-propose(Q10에서 만든다, D-102) | 사람·abox-load | 보관 | [2차] Q10 |
| `kg/judgement/`, `kg/export/run_id={run_id}/` | `ABOUT` 판정 파일(다시 배포해도 판정을 다시 사지 않게, D-077) · 그래프 스냅샷 반출 | Glue | 사람·abox-load | 보관 | [2차] Q10 |
| `kg/presence.json` | 라벨·간선별 행 수(존재표). `run_id`는 적재 실행 ID(D-047) | Glue(abox-load) | `tbox.py`(빌드 때 복사) | 덮어씀 | [1차] P05 |
| `eval/goldenset/`, `eval/runs/{run_id}/` | 골든셋 사본·평가 결과 파일 | 평가 스크립트(사람 SSO, 2차는 `rqa-ci-github`) | 사람 | 보관 | [1차] P08 |
| `export/{export_id}/…` | 반출(Aurora → CSV/Parquet) | 반출 스크립트 | 사람 | 30일 만료(context `s3_export_expire_days`, D-089) | [2차] Q18(최소 반출·복원은 P05 뒤 — `13-infra-security-ops.md`) |
| `review/same_label/run_id={run_id}/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json` | 판 표기는 같고 본문만 바뀐 새 본문(판을 만들지 않고 보관) | 수집 Lambda | 사람(검토) | 결정 뒤 90일 삭제 | [2차] Q02(D-073) |
| `glue-assets/` | Glue 스크립트·임시 | CDK 배포 | Glue | — | [1차] P05 |
| `upload/` | 웹 업로드 | — | — | — | [3차] R13(이름만) |

파일 이름 규칙:

- `.meta.json` 필드: `url`·`final_url`·`http{status,content_type,etag,last_modified,length}`·`fetched_at`·`run_id`·`trigger`·`collector{stage,version,image}`·`ai_assisted`·`checks`·`version_provisional`·`license`·`attribution`. 받은 06 §7 예에는 `dates{effective_date,date_basis,date_snippet,confidence}`가 더 있다.
- `.metadata.json` 짝: `X.txt`의 짝은 `X.txt.metadata.json`(Bedrock KB S3 데이터 소스 규칙 `{원본 파일 이름}.metadata.json` — 확인 필요).
- `file_stem`: `clause_ver_id`의 `/`를 `_`로 바꾼 값. 조각이면 끝에 `#p{n}`. 나누지 않은 조항은 접미사 없음 + `piece_no=1`. 조항 경로의 허용 글자(7.2절)에는 `_`와 파일 이름에 못 쓰는 문자가 없으므로 `safe()`는 `/` → `_`만 하면 되고 되돌릴 수 있다(받은 07 §11-1).
- 예: `curated/kb/21CFR211/FDA_21CFR211_211.100(a)@2026-03-01.txt`, `curated/kb/MFDS-GMP-REG/MFDS_MFDS-GMP-REG_별표1@2024-08-01#p2.txt`.
- `run_id=` 값: `staging/parse/`·`staging/review/`·`staging/load/`는 적재 실행 ID(`ingest-…`), `staging/crawl/`은 수집 실행 ID(`collect-…`)다(받은 07 §8-1).
- 웹(`rqa-web-api`)은 S3를 읽지 않는다. 인용 카드의 출처 링크는 `meta.clause.source_url`(도구 출력)에서 쓴다(D-102).
- 원문 경로에는 버전을 넣지 않는다(파일 해시 경로). 수집한 원문·파싱 결과·curated는 S3에만 두고 리포에 넣지 않는다(받은 13 §2).

## 3. 레지스트리 `rqa-registry`

받은 03 §2.

- 온디맨드, KMS(`alias/rqa-data`), PITR은 선택(dev 끔, production 켬).
- 테이블 이름 `rqa-registry`는 원문 예시다. CDK가 이름을 고정해 만든다.
- 키: `PK`(문자열) · `SK`(문자열).

### 3.1 항목 종류

| 항목 | PK | SK | 쓰는 주체 | 순서 |
| --- | --- | --- | --- | --- |
| 판(버전) | `DOC#{source}#{doc_id}` | `VER#{version_id}#{content_hash}` | 수집 Lambda(트랜잭션), Glue(판정·`parsed_prefix`), 적재 SF(`ingested_at`·`notified_at`) | [1차] P02 |
| 현행 포인터 | `DOC#{source}#{doc_id}` | `LATEST` | 수집 Lambda(더 새 판일 때만, 조건부), Glue(판 날짜 순 재계산), 무효화 뒤 재계산 | [1차] P02 |
| 문서 상태 | `DOC#{source}#{doc_id}` | `DOC` | 수집 Lambda(`last_status`·`last_checked_at`) | [1차] P02 |
| 결과 행 | `DOC#{source}#{doc_id}` | `RES#{run_id}#{site_code}` (받은 12 #4) | 수집 Lambda(무조건 덮어쓰기) | [1차] P02·P03 |
| 수집 실행 요약 | `RUN#{run_id}` | `META` | 수집 finalize Lambda | [1차] P02 |
| 최근 수집 실행 | `RUN` | `LATEST` (속성 `run_id`) | 수집 finalize Lambda | [1차] P02 |
| 적재 실행 요약 | `RUN#{ingest_run_id}` | `META` | 적재 SF(SDK 통합) | [1차] P05 |
| 최근 적재 실행 | `RUN` | `LATEST_INGEST` (속성 `run_id`·`manifest_run_id`) | 적재 SF 마지막 단계 `WriteRunMeta` | [1차] P05 |
| 적재 잠금 | `LOCK#INGEST` | `LOCK` | 적재 SF(조건부 PutItem·DeleteItem) | [1차] P05 |
| 첨부 | `DOC#{source}#{doc_id}` | `ATT#{기관 파일 ID}` (원문 키 `{doc_id}#{기관 파일 ID}`를 SK로 옮김) | 수집 Lambda | [2차] Q02 |
| 호스트 상태 | `HOST#{host}` | `STATE` | 다운로드 Lambda(연속 실패 수) | [2차] Q02 |

- 잠금: 문서별이 아니라 전역 1개. 속성 `run_id`·`expires_at`(epoch 초, 시작값 4시간 = `ingest.lock_ttl_s` 14,400초, 적재 SF 전체 상한보다 길게 — `07-parse-ingest-kb.md`)·`acquired_at`. 얻는 조건 `attribute_not_exists(PK) OR expires_at < :now`, 푸는 조건 `run_id = :me`(받은 07 §8-2).
- 결과 행: 입력 행마다 1개. 판이 없는 행(`list_page`·`not_a_regulation`·`BLOCKED`·`NOT_FOUND`)도 남기려고 둔다. 같은 규정이 다른 코드로 두 번 들어오면 `RES#`가 두 개 붙는다.
- `sources.yaml`에 문서 행이 없는 입력 행은 `doc_id = site_code`. `site_code`가 행마다 달라 성립한다(받은 12 #4, 13 §3).
- `kind`가 `regulation`이 아니면 판 항목을 만들지 않고 `RES#…` 결과 행만 남긴다(받은 06 §5-2).
- 판 SK 고정: `VER#…`의 `version_id`는 수집 때 임시값이다. 적재가 확정해 바뀌어도 SK는 다시 쓰지 않고 `version_id` 속성만 고친다. 판 순서는 SK가 아니라 `valid_from`·`version_id` 속성으로 정렬한다.

### 3.2 판 항목 속성

`SK = VER#…`. 전문은 받은 03 §2.2.

| 속성 | 타입 | 값·예 | 순서 |
| --- | --- | --- | --- |
| `PK`·`SK` | S | `DOC#MFDS#MFDS-GMP-REG` · `VER#2024-08-01#41be…` | [1차] |
| `source`·`doc_id` | S | `MFDS` · `MFDS-GMP-REG` | [1차] |
| `file_sha`·`content_hash` | S | `9f2c…` · `41be…` | [1차] |
| `version_id`·`version_basis`·`version_label` | S | `2024-08-01` · `effective` · `제2024-30호` | [1차] |
| `version_ord` | N | `20240801001`. 판 순서 비교용(3.3절, D-035) | [1차] P02 |
| `published_at`·`effective_at` | S(ISO 날짜) | `2024-07-15` | [1차] |
| `doc_status` | S | 8절 | [1차] |
| `status` | S | 8절. GSI1 파티션 키 | [1차] |
| `valid_from`·`valid_to` | N(YYYYMMDD) | `20240801` · `99991231` | [1차] |
| `valid_from_basis` | S | `effective`·`issue`·`label`. 센티널 판에는 두지 않는다(9절) | [1차] |
| `window_state` | S | 8절(6종) | [1차] |
| `url`·`etag`·`last_modified` | S | | [1차] |
| `s3_key`·`meta_key`·`run_id` | S | | [1차] |
| `fetched_at`·`ingested_at`·`notified_at` | S(ISO 시각) | `notified_at`은 [2차] Q09 | [1차] |
| `last_checked_at` | S(ISO 시각) | 수집 주기 | [2차] Q04 |
| `parsed_prefix` | S | `parsed/MFDS/MFDS-GMP-REG/9f2c…/parse-0.4.0+…/` | [1차] |
| `parser_version` | S | 조회 편의로 둠(`parsed_prefix`에도 들어 있다) | [1차] |
| `reason` | S | 무효화·격리 사유 | [1차] |
| `kind` | S | 8절 | [1차] |
| `trust` | S | 8절 | [1차] |
| `ai_assisted` | BOOL | | [1차] |
| `enacted_date`·`effective_date`·`revised_date` | S(ISO 날짜, 빈 값 허용) | 결과 CSV 재료 | [1차] P03 |
| `date_basis` | S | 8절 | [1차] P03 |
| `date_snippet` | S | 읽은 글. 줄바꿈·연속 공백은 공백 1개로, 300자(코드포인트) 상한(D-035) | [1차] P03 |
| `confidence` | N | `0.95` | [1차] P03 |
| `check_needed` | S | 빈 값 또는 8절 코드 한 값(우선순위 8.2절, D-038) | [1차] P03 |
| `check_codes` | L | 걸린 코드 전체 목록(덧붙임 속성, D-038) | [1차] P03 |
| `hash_basis`·`hash_norm_version` | S | `content_hash`를 만든 근거와 정규화 규칙 판(`06-collect-dates.md`) | [1차] P02 |
| `dates_sig` | S | 날짜 서명: 적용한 `date_rules`(`approved` + `fields`)와 날짜 모듈 버전 상수의 sha256 앞 8자. 바뀌면 저장 원문으로 날짜만 다시 계산한다(`06-collect-dates.md`, 덧붙임 — D-102) | [1차] P02(P03이 다시 계산) |
| `renorm_hash` · `renorm_version` | S | `hash_norm_version`이 바뀐 뒤 옛 판의 `raw/` 원문을 새 규칙으로 다시 정규화한 해시와 그 규칙 버전(캐시, 판의 SK는 그대로). 다음 실행이 원문을 다시 읽지 않게 한다(`06-collect-dates.md` 14.1절, 덧붙임 — D-158) | [2차] Q04 |
| `reason_summary`·`reason_quote` | S | 1차는 빈 값 | [1차 생성/2차 채움] Q01 |
| `reason_verdict` | S | `CORRECT`·`UNSURE`(WRONG은 버림) | [2차] Q01 |
| `revision_counts` | M | `{substantive: 3, editorial: 1}`. 분류 못 한 행이 있으면 `unclassified` 키를 더하고 그 수는 `substantive`에도 셈(D-127) | [2차] Q08 |
| `source_keys` | L | `[site_code…]` | [1차] |

`date_basis`(어디서 읽었나)와 `version_basis`(무슨 날짜인가)는 둘 다 저장한다(받은 06 §9-6). `effective_date`(수집의 날짜 식별 결과, 결과 CSV 재료)와 `effective_at`(적재가 본문으로 확정, 구간 계산)은 다를 수 있고 CSV는 `effective_date`만 본다.

### 3.3 그 밖 항목 속성

| 항목 | 속성 | 메모 |
| --- | --- | --- |
| `RES#{run_id}#{site_code}` | `site_code`·`url`·`kind`·`version_name`·`enacted_date`·`effective_date`·`revised_date`·`date_basis`·`date_snippet`·`confidence`·`row_status`·`reason_summary`·`reason_quote`·`source_url`·`check_needed` + `check_codes`·`linked_sk`·`res_run_id`·`fetched_at` + 덧붙임 `reason`(사유 코드 문자열, `06-collect-dates.md` 7.4절, D-102) | 결과 CSV 18칸에서 `is_current`·`ref_*`를 뺀 값. `row_status` = CSV `status` 칸 값(GSI1에 안 들어가게 이름만 다름). `linked_sk` = 그 행이 가리키는 판 SK(없으면 빈 값) |
| `DOC` | `title`·`kind`·`trust`·`source_keys`·`last_status`·`last_checked_at`·`last_run_id` + `content_hash`·`etag`·`last_modified` + 덧붙임 `last_file_sha`·`hash_basis`·`hash_norm_version`(D-102) + `doc_status`(문서 상태, 폐지면 `withdrawn` — D-099. [1차] P05 Glue가 판 확정 때 쓴다, D-115) + [2차] Q02 `pending_review{file_sha, content_hash, s3_key, run_id}` | `content_hash`부터 `hash_norm_version`까지는 판을 만들지 않는 `kind`(`list_page` 등)의 변경 비교용이다. 판 없는 행의 날짜는 저장하지 않는다(결과 행 날짜 칸은 빈 값). `pending_review`는 `same_label_policy = review`에서 보관한 본문을 다시 보관하지 않게 하는 표시다(`06-collect-dates.md` 14.2절, D-072) |
| `LATEST` | `ver_sk`·`version_id`·`version_ord`·`content_hash`·`file_sha`·`etag`·`last_modified`·`url`·`valid_from`·`doc_status`·`run_id`·`updated_at` + 덧붙임 `hash_basis`·`hash_norm_version`(P02, D-102) · `last_checked_at`([2차] Q04) | `doc_status`는 문서 상태다: 보통 `final`, 폐지 문서면 `withdrawn`(D-099). `ver_sk` = 가리키는 판의 SK(SK는 임시값으로 고정이라 `version_id`로는 못 찾는다). `version_ord`(N) = `version_id` 날짜 8자리 × 1000 + rN(접미사가 없으면 1). 예 `2024-08-01` → `20240801001`, `2024-08-01.r2` → `20240801002`(D-035) |
| `RUN#{run_id}` / `META` (수집) | `counts{discovered,new,changed,unchanged,quarantined,blocked,not_found,error}`·`result_code`·`started_at`·`finished_at`·`trigger` | 부분 실패는 `counts.partial = true`(받은 06 §3-2) |
| `RUN#{ingest_run_id}` / `META` (적재) | `result_code`·`started_at`·`finished_at`·`trigger`·`manifest_run_id`·`counts{items,loaded,held,failed,clauses,nodes,edges,kb_files,review}` | 적재 SF가 SDK 통합으로 쓴다. 잠금을 못 얻으면 `LOCKED`(D-095) |
| `RUN` / `LATEST` | `run_id`·`started_at` | 결과 CSV 기본 대상. `result_code`가 `COLLECT_FAILED`가 아닌 수집 실행만 갱신한다. 조건 `attribute_not_exists(PK) OR started_at < :new` |
| `RUN` / `LATEST_INGEST` | `run_id`·`started_at` + 덧붙임 `manifest_run_id`(D-102) | 마지막으로 끝난 적재 실행(`OK`·`LOAD_HELD`). 적재 SF 마지막 단계 `WriteRunMeta`가 SDK 통합으로 `RUN#…`/`META`와 함께 쓴다(`07-parse-ingest-kb.md` 8절). 웹의 수집 기준일(`collected_at`)은 이 항목 → `RUN#{manifest_run_id}`/`META` GetItem 2번으로 읽는다(3.6절) |
| `LOCK#INGEST` / `LOCK` | `run_id`·`expires_at`·`acquired_at` | |
| `ATT#{file_id}` (Q02) | `file_id`·`ver_sk`·`file_sha`·`url`·`run_id`·`updated_at` | 허브 검색(`hub_search`)으로 받은 첨부. 행과 같은 트랜잭션에 쓰고, 다음 실행에 같은 ID가 오면 받지 않고 `UNCHANGED`(`known_attachment`)로 `ver_sk` 판에 연결(D-122) |
| `HOST#{host}` / `STATE` (Q02) | `host`·`run_id`·`streak`·`last_failure_reason`·`updated_at` | 한 실행 안 같은 호스트의 연속 실패 수. `collect.host_fail_streak`(2)에 닿으면 그 실행의 남은 요청은 `BLOCKED`(`host_skipped`). 다른 실행이면 0부터(D-122) |
| 판·`LATEST` 덧붙임 (Q02) | `text_chars`(본문 글자 수, 스캔·글 없는 형식은 없음)·`fmt`(`formats` 값)·`bytes` | 급감 규칙·크기 급감 경고의 비교값. Q02 전 항목에는 없고 그 항목은 규칙 밖. 되돌림(`reverted`)은 `LATEST`를 과거 판 값으로 덮는다(조건 `ver_sk` = 현재 값, D-122) |

저장하지 않는 값:

- `is_current`: CSV를 만들 때 계산한다. 그 행이 가리키는 판(`linked_sk`)이 `doc_status = final`이고 `valid_from ≤ 오늘(KST) < valid_to`이면 `true`, 판이 없는 행은 `false`.
- 적재 전에도 계산되도록 수집이 새 판에 임시 구간을 쓴다: `valid_from` = 임시 `version_id` 날짜(`version_basis = collection`이면 센티널 `10000101`), `valid_to = 99991231`. `LATEST`를 바꾸는 트랜잭션은 직전 `LATEST` 판의 `valid_to`를 새 판의 `version_id` 날짜로 닫는다. 확정 구간은 적재가 문서 단위로 다시 계산한다(9절).
- `ref_enfc`·`diff_vs_ref`: 저장하지 않는다. 이 리포에서는 CSV에서도 항상 빈 값이다(받은 13 §1).
- 판 항목에도 날짜 칸을 두는 이유: 판 이력 펼침(받은 결정 웹-R7)이 실행과 무관하게 판 단위로 읽는다.

### 3.4 인덱스

| 인덱스 | 키 | 규칙 | 순서 |
| --- | --- | --- | --- |
| GSI1 | 파티션 `status` · 정렬 `fetched_at`(원문) | `VER#` 항목만 `status`를 가진다. 다른 항목은 `last_status`·`row_status` 같은 다른 이름을 써서 빠지게 한다(희소 인덱스) | [1차] P01 |
| GSI2 | 파티션 `res_run_id` · 정렬 `site_code` | `RES#` 항목에만 두 속성을 넣는 희소 인덱스. `rows_for_run(run_id)`가 Query 1번으로 끝난다 | [1차] P01 |

### 3.5 쓰기 규칙

받은 03 §2.3, 받은 06 §5-2·§5-3, 받은 07 §8-2·§9. 트랜잭션 모양은 받은 문서의 "한 건"을 둘로 나눴다(D-095).

| 동작 | 방법 | 순서 |
| --- | --- | --- |
| 새 판(더 새것) | `LATEST`를 강한 일관성으로 먼저 읽는다. `LATEST`가 없거나 새 판의 `version_ord`가 더 크면 `TransactWriteItems` 1건: VER Put(`attribute_not_exists(SK)`) + `LATEST` Put(`attribute_not_exists(SK) OR version_ord < :new`) + 직전 `LATEST` 판의 `valid_to` 임시 닫기 Update + `RES#` Put + `DOC` Put | [1차] P02 |
| 새 판(과거 판) | 새 판의 `version_ord`가 `LATEST` 이하이면 `LATEST`를 넣지 않은 트랜잭션: VER Put(`attribute_not_exists(SK)`) + `RES#` Put + `DOC` Put | [1차] P02 |
| 취소 처리 | `TransactionCanceledException`의 취소 사유를 본다. VER 조건 실패(이미 있는 판, 중복)면 넘어가고 `RES#`·`DOC`만 무조건 Put으로 다시 쓴다. 그 밖의 취소(`LATEST` 경합 포함)는 그 행을 `ERROR`로 한다(재시도 없음, D-102) | [1차] P02 |
| `UNCHANGED` | `LATEST`의 `url`·`etag`·`last_modified`, `DOC`의 `last_status`·`last_checked_at`·`last_run_id`, `RES#` Put. 판 항목은 건드리지 않는다(판의 `etag`는 받은 당시 값) | [1차] P02 |
| 판 없는 결과(`BLOCKED`·`NOT_FOUND`·`ERROR`·`QUARANTINED`) | `DOC` 항목 `last_status` 갱신 + `RES#` 행만 | [1차] P02 |
| 수집 실행 요약 | finalize Lambda가 `RUN#{run_id}`/`META` Put → `result_code ≠ COLLECT_FAILED`이면 `RUN`/`LATEST` 조건부 Put | [1차] P02 |
| 판 확정 | Glue가 확정 값(`version_id`·`version_ord`·`version_basis`·`published_at`·`effective_at`·`doc_status`·`parsed_prefix`)을 기록하고, 그 문서의 모든 판 구간을 다시 계산한다(9절). `LATEST`는 `doc_status = final`인 판 중 `version_ord`가 가장 큰 판으로 다시 쓴다(들어온 순서 아님). 판 `doc_status`는 판 상태라 폐지 문서의 판도 `final`이다(D-099 · D-102) | [1차] P05 |
| 체크포인트 | 적재 끝난 판에 `ingested_at` → 재실행 때 건너뜀(`parsed_prefix`가 같을 때만). 전용 Lambda 없이 SF SDK 통합(받은 12 #7) | [1차] P05 |
| 적재 실행 요약 | 적재 SF가 끝·실패 경로 모두에서 `RUN#{ingest_run_id}`/`META` Put, 끝난 실행은 마지막 단계 `WriteRunMeta`에서 `RUN`/`LATEST_INGEST`(`run_id`·`started_at`·`manifest_run_id`) Put | [1차] P05 |
| 판정 확정 | `REVISED`·`EDITORIAL`·`UNCHANGED`를 적재(abox-load)가 기록. 그 전에는 `CHANGED` 그대로 | [2차] Q08 |
| 무효화 | `doc_status = invalid` + `reason`, `LATEST` 재계산. 1차 매니페스트에 `action: invalidate`가 오면 적재 SF가 `LOAD_FAILED`(원인 `invalidate_not_supported`)로 끝낸다. 1차 복구는 재적재 또는 `RqaData` 재배포(D-042) | [2차] Q09 |
| 과거 해시 복귀 | 해시가 다르면 과거 판 중 같은 `content_hash`를 먼저 찾음(Query `begins_with(SK,'VER#')`) | [2차] Q02 |

### 3.6 접근 패턴

| 질의 | 키·인덱스 | 쓰는 곳 |
| --- | --- | --- |
| 문서의 현행 포인터 | GetItem `DOC#{source}#{doc_id}` / `LATEST`(ConsistentRead) | 수집 판정, 적재 |
| 문서의 판 전부 | Query `PK = DOC#…` + `begins_with(SK, 'VER#')` → `version_ord`로 정렬 | 판 확정·구간 재계산, `.rN` 부여, 과거 해시 복귀, 판 이력 |
| 문서 상태 | GetItem `DOC#…` / `DOC` | 수집(판 없는 `kind`의 비교), 웹 |
| 실행의 결과 행 전부 | GSI2 `res_run_id = :run`(정렬 `site_code`) | `rows_for_run()` → 결과 CSV |
| 최근 실행 | GetItem `RUN` / `LATEST` → `RUN#{run_id}` / `META` | 웹 API, 평가 |
| 수집 기준일 | GetItem `RUN` / `LATEST_INGEST` → `RUN#{manifest_run_id}` / `META`(GetItem 2번) | 웹 `collected_at`(`11-web.md` 2.6절) |
| 상태별 판 | GSI1 `status = :s`(정렬 `fetched_at`) | 실패한 판 다시 싣기, [2차] `list_sources` |
| 적재 잠금 | 조건부 Put·Delete `LOCK#INGEST` / `LOCK` | 적재 SF |

- GSI는 최종 일관성이다. 판정·조건 쓰기에는 쓰지 않고 화면·CSV 읽기에만 쓴다.
- Scan은 쓰지 않는다. 문서 목록은 `sources.yaml`(배포 사본)에서 얻고 문서별로 GetItem한다.

## 4. Aurora

받은 03 §3.

### 4.1 공통 규칙과 마이그레이션

- PostgreSQL Serverless v2, 최소 0 ACU, Data API만(받은 결정 인프라-R2). 확장 `vector`(pgvector). `aws_s3` 확장은 반출·대량 적재용(2차, 선택).
- 데이터베이스 이름 `rqa`.
- 마이그레이션 파일: `db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql` + 같은 이름 `_rollback.sql`(받은 결정 운영-R16). `NNNN`은 전체에서 하나뿐인 일련번호이고 실행 순서는 `NNNN`만으로 정한다. `{YYYYMMDD}`는 파일을 만든 날(표시용)이다.
- 번호 배정(D-095): `0001` 스키마·확장 · `0002` `meta` · `0003` `kg` · `0004` `review` · `0005` `app` · `0006` `bedrock_integration` · `0007`·`0008` 비움 · `0009` DB 사용자·GRANT(비밀번호는 커스텀 리소스가 시크릿에서 넣고 파일에 값 없음). 뒤 작업은 `0010`부터 덧붙인다.
- 적용 장부 `meta.schema_migration(version int PRIMARY KEY, name text, checksum text, applied_at timestamptz)`: 실행기(`RqaData` 커스텀 리소스)가 맨 먼저 `CREATE SCHEMA IF NOT EXISTS meta`와 이 테이블을 만든다. 번호 순으로 실행하고, 장부에 있는 번호는 건너뛰며, 장부의 `checksum`(파일 sha256)이 파일과 다르면 실패한다(적용된 파일은 고치지 않고 새 번호를 더한다).
- 실행 단위: 파일을 문장으로 나눠 Data API 호출 1번에 문장 1개, 파일 하나가 트랜잭션 하나다(여러 문장을 한 호출로 못 보내는 것으로 본다 — 추정). 문장은 줄 끝 `;`로 나누므로 `DO $$` 블록·함수 본문은 쓰지 않는다.
- `0001` 롤백: `DROP SCHEMA … CASCADE`를 역순으로. `rqa_test`·`bedrock_integration`은 KB 삭제 뒤에만.
- 시험: 마이그레이션 적용·롤백과 SQL 테스트는 PR CI의 PostgreSQL(pgvector) 서비스 컨테이너에서 돈다(마커 `pg`, AWS 호출 0, D-050). 배포한 Aurora에서는 `rqa_test` 스키마에서 스모크만 한다(받은 결정 운영-R16).
- 날짜 컬럼: 시점 필터에 쓰는 `valid_from`·`valid_to`는 KB와 같은 `int`(YYYYMMDD, 현행 99991231). 표시용 날짜는 `date`.
- 원문에 있는 컬럼은 이름·순서를 그대로 둔다. 받은 03이 더한 컬럼은 DDL 주석에 표시돼 있다.
- 쓰기는 규칙 ID + upsert(`ON CONFLICT … DO UPDATE`)라 같은 매니페스트로 두 번 돌려도 건수가 같다. `rqa_etl`에는 DELETE가 없다(사라진 행은 닫기만 — 받은 결정 그래프-R7).

### 4.2 테이블

쓰는·읽는 DB 사용자는 5절. DDL 전문은 표의 받은 03 절.

| 테이블 | 핵심 컬럼 | 쓰는 / 읽는 사용자 | 순서 | 전문 |
| --- | --- | --- | --- | --- |
| `meta.clause` | PK `clause_ver_id` · `clause_key`·`doc_id`·`version_id`·`text`·`text_html`·`text_sha`·`valid_from`·`valid_to`(기본 99991231)·`doc_status`·`effective_override`·`file_sha`·`parsed_prefix` + (제안) `source`·`version_label`·`version_basis`·`published_at`·`window_state`·`section_path`·`number`·`lang`·`source_url`·`trust`(기본 `web_official`)·`rules_reviewed`(2차: 파싱 `clauses[].rules_reviewed`를 Glue 적재가 그대로 옮김, 없으면 NULL — Q06·Q07)·`run_id`·`updated_at` + [2차] Q11 덧붙임 `codes text[]`(조항번호·코드 정규화 값, D-060) + GIN 인덱스 `clause_codes_gin`(마이그레이션 `0050_clause_codes`, 값은 Glue 적재(`glue/clause_rows.py`)가 `rqa_common.codes.clause_codes(number)`로 채움, 번호가 없으면 NULL이고 도구가 `number`로 찾음 — D-130). 인덱스 `clause_key_idx`(clause_key, valid_from)·`clause_doc_ver_idx`(doc_id, version_id)·`clause_status_idx`(doc_status) | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차] P05 · `codes` [2차] Q11 | §3.3 |
| `meta.clause_change` | PK (`clause_key`, `from_ver`, `to_ver`) — 추가는 `from_ver = ''`, 삭제는 `to_ver = ''`(제안) · `change_type`·`match_method`·`match_score`·`change_class`·`summary`·`evidence_from`·`evidence_to`·`model`·`prompt_version`·`confidence`·`run_id` + (제안) `doc_id`·`created_at` + `from_key`(Q08 덧붙임, 마이그레이션 `0040`, 짝의 옛 쪽 키, D-128). 인덱스 `clause_change_doc_idx`(doc_id, to_ver) | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차 생성/2차 채움] Q08 | §3.4 |
| `kg.node` | PK `id` · `label`·`props`(jsonb)·`valid_from`·`valid_to`·`doc_status`·`in_source`·`first_seen_at`·`last_seen_at`·`run_id`. 인덱스 `node_label_idx`·`node_props_gin` | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차] P05 | §3.5 |
| `kg.edge` | PK `id` · `label`·`src`·`dst`·`props`·`how`·`source`·`confidence`·`evidence`·`draft`·`l3_status`·`valid_from`·`valid_to`·`in_source`·`first_seen_at`·`last_seen_at`·`run_id`. 인덱스 `edge_src_label`·`edge_dst_label` | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차] P05(3종) · [2차] Q08·Q10(나머지) | §3.5 |
| `kg.judgement` | PK (`subject`, `object`, `kind`)(제안: 같은 쌍을 다시 묻지 않음) · `verdict`·`model`·`prompt_version`·`run_id`·`ts` | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차 생성/2차 채움] Q10. Q01 사유 요약은 레지스트리·결과 CSV에만 쓴다(D-102) | §3.5 |
| `review.item` (제안 DDL — 원문은 필드 이름만) | PK `id`(제안, 아래 규칙) · `kind`·`doc_id`·`version_id`·`clause_ver_id`·`reason`·`evidence`·`run_id`·`source_url` + (제안) `confidence`·`impact`·`payload`(jsonb)·`created_at`. 인덱스 `review_item_kind_idx`(kind, created_at DESC) | `rqa_etl`(Q15부터 수집 쪽 검토 줄도, D-170)·`rqa_logwriter`(Q12~, D-053) / `rqa_app` | [1차] P05(화면은 [2차] Q15) | §3.6 |
| `review.decision` (제안 테이블) | PK (`item_id`, `ts`) · `item_id` → `review.item(id)` · `decision`·`memo`·`pr_url`·`user_sub`. 웹은 item을 고치지 않고 결정만 쌓는다 | `rqa_app` / `rqa_app`·`rqa_etl` | [1차 생성/2차 채움] Q15 | §3.6 |
| `app.query_log` | PK `id`(제안: `query_id` UUID 그대로) · `ts`·`session_id`·`user_sub`·`q_type`·`tools`·`n_tool_calls`·`n_llm_calls`·`latency_ms`·`tokens`·`cannot_answer`·`cannot_answer_reason`·`citations`·`model_cfg`·`trace_id` + (제안) `question`·`intent`·`answer_basis`·`abort_reason`. 인덱스 `query_log_ts_idx`(ts DESC) + [2차] Q18 `query_log_user_ts_idx`(user_sub, ts DESC, 마이그레이션 `0120` — 웹 일일 상한 집계, D-154) | `rqa_logwriter` / `rqa_app` | [1차] P06 | §3.7 |
| `app.eval_run` | PK `run_id` · `ts`·`git_sha`·`profile`·`models`·`prompt_ver` + (제안) `kind`(기본 `qa`)·`parser_version`·`summary` | `rqa_logwriter` / `rqa_app` | [1차] P08 | §3.7 |
| `app.eval_item` | PK (`run_id`, `q_id`)(제안) · `run_id` → `app.eval_run(run_id)` · `q_type`·`expected`·`actual`·`scores`·`router_ok`·`all_agencies_cited`·`passed` | `rqa_logwriter` / `rqa_app` | [1차] P08 | §3.7 |
| `bedrock_integration.bedrock_kb` (테이블 이름 제안) | PK `id`(uuid) · `embedding` vector(1024) · `chunks` · `metadata`(json) · `custom_metadata`(jsonb). 인덱스: HNSW(`embedding vector_cosine_ops`) · GIN(`to_tsvector('simple', chunks)`) · GIN(`custom_metadata`) | `rqa_kb`(KB 서비스) / `rqa_kb` | [1차] P01(생성)·P05(채움) | §3.8 |
| `meta.schema_migration` | PK `version` · `name`·`checksum`·`applied_at`. 마이그레이션 적용 장부(4.1절, D-095) | 마스터(커스텀 리소스) / — | [1차] P01 | — |
| `app.pattern_decision` | PK (`site_code`, `rule_hash`, `ts`) · `decision`·`memo`·`pr_url`·`user_sub`. 패턴 승인 결정 기록(INSERT만, D-090). 컬럼 정본은 `11-web.md` 9.1절. 마이그레이션 `0170`: CHECK `decision` 3종 · `rule_hash` 16자 hex, `site_code`는 `sources.yaml` 항목의 `source` 코드(D-172) | `rqa_app` / `rqa_app` | [2차] Q19 | — |
| `meta.source_candidate` | 이름만 | — | [3차] R01 | §3.1 |

```text
review.item.id = sha256(kind|target_key|run_id) 앞 16자    같은 실행을 다시 돌려도 같은 ID(멱등)
target_key     = clause_ver_id → {doc_id}@{version_id} → doc_id 중 처음 있는 값. 에이전트 등록(Q12)은 query_id
```

- `bedrock_integration` 컬럼 이름과 KB 필드 매핑(primaryKeyField=`id`, vectorField=`embedding`, textField=`chunks`, metadataField=`metadata`, customMetadataField=`custom_metadata`)은 AWS의 "Aurora를 KB 벡터 저장소로 준비" 문서 예를 따른다(확인 필요: 배포 때 문서와 한 줄씩 대조).
- `kg` [1차]: 노드 `Regulation`·`RegulationVersion`·`Clause`, 간선 `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`(조항 → 조항). 나머지는 [2차]이고 테이블은 그대로라 행만 더한다. 본문(`text`)은 노드에 넣지 않고 `meta.clause`에 둔다(받은 08 §2-1).
- `kg.node.props`·`kg.edge.props`의 키 목록은 `08-graph.md`(받은 08 §2). `Clause`의 `props.title`은 `section_path` 마지막 마디다.
- `kg.node`의 `(props->>'clause_key')` 표현식 인덱스는 미룬다. `props` GIN 인덱스는 `->>` 등호 조건에 쓰이지 않지만 1차 행 수에서는 훑어도 된다. `Clause` 노드가 10만 행을 넘거나 `revision_chain` SQL이 1초를 넘으면 추가 마이그레이션으로 더한다(시작값, 덧붙임).
- `rqa_logwriter`는 INSERT뿐이라 `RETURNING`·UPDATE를 못 쓴다. 평가는 메모리에서 집계한 뒤 `app.eval_run` → `app.eval_item` 순으로 한 번에 INSERT하고, `run_id`가 겹치면 실패시키고 새 번호를 받는다.
- `meta.clause_change`는 1차에 비어 있다. 1차 `revision_chain`은 `kg` SUPERSEDES 사슬과 `text_sha` 비교로 변경 여부만 낸다.
- `meta.clause_change`: 안 바뀐 조항은 저장하지 않고, 번호만 바뀐 건 `renumbered` + `editorial`(받은 07 §16).

### 4.3 `review.item.kind` 값

받은 03 §3.6. 원문 이름이 있는 것은 그대로, 나머지는 받은 03이 붙인 이름이다. 원문 웹 탭의 "kind 11종"과 수집·적재 탭에 흩어진 사유를 이 표로 합친다.

| kind | 뜻 | 이름 출처 | 순서 |
| --- | --- | --- | --- |
| `parse_below` | 파싱 미달(coverage missing>0 등) | 원문 | [1차] |
| `rules_mismatch` | 조항 수 < expected 절반 → baseline 재파싱 | 원문 | [1차] |
| `format_changed` | 앞 판과 형식이 바뀜 | 받은 03 | [1차] |
| `table_mismatch` | 표 행·열 불일치 | 받은 03 | [1차] |
| `effective_parse_fail` | 부칙 시행일 해석 실패 | 받은 03 | [1차] |
| `collection_basis` | 수집일 기준 판 | 받은 03 | [1차] |
| `tbox_violation` | TBox 게이트 위반(게이트는 1차부터) | 받은 03 | [1차] |
| `window_conflict` | `window_state=conflict` | 받은 03 | [2차] Q10. 1차는 같은 날짜 판을 Map A가 `.rN`으로 직렬 처리해 만들지 않는다(D-102) |
| `same_label_changed` | 표기 같고 본문만 바뀜 | 원문 | [2차] Q02 |
| `hub_mapping_missing` | 허브 매칭 0건 | 원문 | [2차] Q02 |
| `ocr_low_conf` | OCR 신뢰도 낮음 | 받은 03 | [2차] Q06 |
| `guardrails` | 적재 쪽 `Guardrails G3` 탐지 | 받은 03 | [2차] Q09 |
| `about_rejected` | ABOUT 검증 탈락·UNSURE | 받은 03 | [2차] Q10 |
| `change_low_conf` | Map B 분류 낮은 신뢰도 | 받은 03 | [2차] Q08 |
| `impact` | 영향도 높음 질문(에이전트 사람 확인) | 원문 | [2차] Q12 |
| `revision` | 개정 판단 확인 | 원문 | [2차] Q12 |

## 5. DB 사용자·시크릿·GRANT

받은 03 §4. 사용자 이름은 `rqa_` + 역할, 시크릿 이름은 원문 그대로다. GRANT 문 전문은 받은 03 §4.

| DB 사용자 | 시크릿 | IAM 역할 | 권한 | 순서 |
| --- | --- | --- | --- | --- |
| `rqa_kb` | `rqa/aurora-kb` | `rqa-kb-main` | `bedrock_integration` 스키마만: USAGE + 모든 테이블 SELECT·INSERT·UPDATE·DELETE | [1차] |
| `rqa_etl` | `rqa/aurora-etl` | `rqa-glue` | `meta.*`·`kg.*` SELECT·INSERT·UPDATE(DELETE 없음) + `review.item` SELECT·INSERT(SELECT는 멱등 확인용) + `review.decision` SELECT + `rqa_test` ALL | [1차] |
| `rqa_app` | `rqa/aurora-app` | `rqa-web-api` | `meta`·`kg`·`app`·`review` SELECT + `review.decision` INSERT. [2차] Q19에 `app.pattern_decision` INSERT 1건을 더한다(D-090) | [1차] |
| `rqa_logwriter` | `rqa/aurora-logwriter` | `rqa-qa-runtime`, `rqa-ci-github`(2차) | `app.query_log`·`app.eval_run`·`app.eval_item` INSERT만. [2차] Q12에 `review.item` INSERT 1건을 더한다(D-053) | [1차] |
| `rqa_readonly` | `rqa/aurora-readonly` | `rqa-tool-lambda`(2차), 1차는 `rqa-qa-runtime` | `meta`·`kg` SELECT만 | [1차] |

- 마스터: Aurora 관리형 마스터 시크릿. DDL·GRANT 커스텀 리소스만 쓴다(서비스 역할 접근 없음).
- 공통: `REVOKE ALL ON SCHEMA public FROM PUBLIC`.
- 역할마다 `secretsmanager:GetSecretValue`는 Aurora 시크릿 1개만(원문). 1차 예외: `rqa-qa-runtime`이 `logwriter` + `readonly` 2개를 읽는다(받은 12 #13) → [2차] Q13에서 도구 Lambda로 옮기며 `readonly`를 뺀다.
- 새 테이블 기본 권한(`ALTER DEFAULT PRIVILEGES`, 마스터가 만든 테이블 기준): `meta`·`kg`는 SELECT → `rqa_readonly`·`rqa_app`, SELECT·INSERT·UPDATE → `rqa_etl`. `app`은 SELECT → `rqa_app`.
- upsert는 INSERT + UPDATE 권한이면 된다.
- GRANT를 더하는 것은 D-번호가 있는 결정과 추가 마이그레이션으로만 한다. 사용자·시크릿 이름은 바꾸지 않는다.
- 시크릿 값·비밀번호는 리포에 두지 않는다. `rqa-ci-github`는 OIDC 역할이다(받은 13 §2).

## 6. KB `.metadata.json`

받은 03 §5. 꼴은 `{"metadataAttributes": {…}}`. [1차]는 15필드 + `trust`, [2차]에 2개를 더한다. 스키마는 `contracts/kb_metadata.schema.json`(D-022).

| 필드 | 타입 | 값 규칙 | 쓰임 | 순서 |
| --- | --- | --- | --- | --- |
| `agency` | string | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}` = `source`(받은 12 #2) | 필터 | [1차] |
| `doc_type` | string | `regulation`·`guidance`·`guideline`·`annex`·`webpage` 5값(`sources.yaml`과 같게, D-095) | 필터 | [1차] |
| `doc_id` | string | 레지스트리 `doc_id` | 필터·표시 | [1차] |
| `version` | string | `version_id` | 표시 | [1차] |
| `valid_from`·`valid_to` | number(YYYYMMDD) | 현행 `99991231`, 폐지 = 폐지일, 시작일 모름 `10000101` | 시점 필터 | [1차] |
| `doc_status` | string | `final`·`draft`. 폐지 문서의 판도 `final` + `valid_to = 폐지일`이고 `withdrawn`은 값만 남는다(D-099). 무효화 판은 파일 삭제 | 필터 | [1차] |
| `published_at` | number(YYYYMMDD) | 모르면 키를 뺀다(null·0을 넣지 않는다) | 표시용(필터 아님) | [1차] |
| `version_basis` | string | `effective`·`issue`·`label`·`collection` | as_of 질의에서 `collection` 제외 | [1차] |
| `window_state` | string | 8절(6종) | as_of 질의는 `closed`·`open`만 | [1차] |
| `language` | string | `ko`·`en` | 필터·측정 | [1차] |
| `clause_key`·`clause_ver_id` | string | 7절 | 묶기·인용 | [1차] |
| `piece_no` | number | 1부터 | 조각 묶기 | [1차] |
| `file_sha` | string | | 원문 추적 | [1차] |
| `trust` | string | `api_official`·`web_official`·`untrusted` | 배지(도구 반환에 필요) | [1차] |
| `codes` | string list | 조항번호·코드(`rqa_common.codes`). 점 문법 정규화 값은 여기에만(받은 12 #1) | 목록 필터(되면) | [2차] Q11 |
| `dup_group` | string | 근접 중복 묶음 | 리랭크 뒤 접기 | [2차] Q11 |

받은 03 §5 예(값 그대로):

```json
{"metadataAttributes": {"agency": "FDA", "doc_type": "regulation", "doc_id": "21CFR211", "version": "2026-03-01",
  "valid_from": 20260301, "valid_to": 99991231, "doc_status": "final", "published_at": 20251215,
  "version_basis": "effective", "window_state": "open", "language": "en",
  "clause_key": "FDA/21CFR211/211.100(a)", "clause_ver_id": "FDA/21CFR211/211.100(a)@2026-03-01",
  "piece_no": 1, "file_sha": "4be0…"}}
```

필터식(도구가 강제, LLM은 못 바꿈):

```text
valid_from ≤ as_of < valid_to AND doc_status = final
as_of를 지정한 질의는 추가: version_basis ≠ collection AND window_state ∈ (closed, open)
```

- KB 연산자: `valid_from ≤ as_of`는 `lessThanOrEquals`, `valid_to > as_of`는 `greaterThan`(받은 07 §12).
- KB 숫자 필터 + HYBRID 동시 동작은 해당 작업 단계에서 확인한다. 안 되면 도구 후처리(확인 필요).
- 필수는 `published_at`을 뺀 14필드 + `trust`다. 값이 없는 필드는 키를 뺀다.
- `rules_reviewed`는 사이드카에 넣지 않고 `meta.clause`에만 둔다(D-075).

## 7. ID 규칙

받은 03 §6, 받은 08 §1, 받은 07 §4. 모든 문서 공통이고 1차부터 2차와 같다.

| ID | 형식 | 예 | 바뀌는 때 |
| --- | --- | --- | --- |
| `source` | 대문자 코드 | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}` | 안 바뀜 |
| `doc_id` | 영문·숫자·`-`, 64자 이하. `@`·공백·`/`·`_`·`.` 금지. 전체에서 유일(7.1절) | `MFDS-GMP-REG`, `21CFR211` | 안 바뀜(파일 이름 아님) |
| `site_code` | `PUB-{출처}-{nnn}`(받은 13 §3, D-016) | `PUB-LAW-001`, `PUB-OTH-AU-001` | 안 바뀜. `config/targets_public.csv` 행마다 다름 |
| `version_id` | `YYYY-MM-DD`, 조용한 정정 `.r2` | `2024-08-01`, `2024-08-01.r2` | 판마다. 임시 키(해시)는 영구 저장 금지 |
| `file_sha` | sha256 hex(접두사 없음) | `4be0…` | 파일 바이트가 바뀔 때 |
| `content_hash` | sha256 hex, 출처별 정규화 텍스트 | `41be…` | 정규화 본문이 바뀔 때 |
| `clause_key` | `{source}/{doc_id}/{조항 경로}`. 경로는 원문 표기 꼴(받은 12 #1) | `FDA/21CFR211/211.100(a)`, `MFDS/MFDS-GMP-REG/제12조의2`, `MFDS/MFDS-GMP-REG/부칙/제1조`, `MFDS/MFDS-GMP-REG/별표1` | 안 바뀜 |
| `clause_ver_id` | `{clause_key}@{version_id}` | `FDA/21CFR211/211.100(a)@2026-03-01` | 판마다 |
| `text_sha` | `sha256:` + hex | `sha256:9f2c…` | 본문이 바뀔 때(ID에 넣지 않음) |
| `parser_version` | `parse-{코드}+kordoc-{버전}+rules-{h8}`(문법은 7.4절) | `parse-0.4.0+kordoc-4.25.0+rules-1a2b3c4d` | 파서·규칙이 바뀔 때 |
| `run_id` | 아래 코드 블록(원문 예 `collect-2026-12-10`) | `ingest-2026-12-10-2` | 실행마다 |
| 노드 ID | `Agency:{code}` · `Regulation:{doc_id}` · `RegulationVersion:{doc_id}@{version_id}` · `Clause:{clause_ver_id}` · `Topic:{slug}` · `ExternalRef:{sha256(정규화 인용)[:16]}` | `Agency:MFDS`, `Regulation:MFDS-GMP-REG`, `RegulationVersion:21CFR211@2026-03-01`, `Clause:FDA/21CFR211/211.100(a)@2026-03-01`, `Topic:contamination_control` | idRule로만(`kg/ids.py`) |
| 간선 ID | 아래 코드 블록(받은 08 §1) | `E:3fa1…` | 안 바뀜 |
| 조각 파일 | `{clause_ver_id의 / → _}` + `#p{n}`(나눈 경우) | `MFDS_…_별표1@2024-08-01#p2` | — |
| 레지스트리 키 | `DOC#{source}#{doc_id}` / `VER#{version_id}#{content_hash}` · `LATEST` · `DOC` · `RES#{run_id}#{site_code}` / `RUN#{run_id}`·`META` / `LOCK#INGEST`·`LOCK` | 3절 | — |

```text
run_id  = {collect|ingest|eval|qa}-{YYYY-MM-DD}[-{n}]        매니페스트 패턴 ^[a-z]+-\d{4}-\d{2}-\d{2}(-\d+)?$ (받은 04 §1)
평가 run_id = eval-{qa|dates|parse}-{YYYYMMDDTHHMMSSZ}-{git_sha 7자}    app.eval_run.run_id(12-eval.md 4.1, D-120)
간선 ID = E:{sha256(label + "|" + src + "|" + dst + "|" + source)[:32]}    바뀌지 않는 컬럼만(받은 결정 그래프-R7)
```

### 7.1 정규식과 코드 위치

만들기·분해·검증은 `rqa_common.ids` 한 모듈에만 둔다. 기준 벡터 `contracts/examples/ids.json`(ID 종류마다 통과·거부 예)으로 왕복 테스트를 하고, 다른 작업은 이 모듈과 벡터만 쓴다(P00, D-095).

```text
source          ^(LAW|MFDS|FDA|EMA|ICH|WHO|EC|OTH-[A-Z]{2,5})$
doc_id          ^[A-Za-z0-9]([A-Za-z0-9-]{0,62}[A-Za-z0-9])?$        전체에서 유일(대소문자 무시)
site_code       ^PUB-(LAW|MFDS|FDA|EMA|ICH|WHO|EC|OTH-[A-Z]{2,5})-\d{3}$
version_id      ^\d{4}-\d{2}-\d{2}(\.r\d+)?$                           계약 패턴(받은 04 §3). 만드는 쪽은 .r2~.r999만 낸다
file_sha        ^[0-9a-f]{64}$                                         content_hash도 같다
text_sha        ^sha256:[0-9a-f]{64}$
run_id          ^(collect|ingest|eval|qa)-\d{4}-\d{2}-\d{2}(-([2-9]|[1-9]\d{1,2}))?$    계약 패턴은 ^[a-z]+-\d{4}-\d{2}-\d{2}(-\d+)?$
eval run_id     ^eval-(qa|dates|parse)-\d{8}T\d{6}Z-[0-9a-f]{7}$     app.eval_run.run_id만(D-120). make_eval_run_id
parser_version  ^parse-\d+\.\d+\.\d+(\+[a-z][a-z0-9]*-[0-9A-Za-z.]+)*\+rules-[0-9a-f]{8}$
경로 마디       ^[0-9A-Za-z가-힣.()-]+$
clause_key      {source}/{doc_id}/{마디}(/{마디}){0,3}                 조항 경로는 마디 1~4개, 200자 이하(7.2절 문법)
clause_ver_id   {clause_key}@{version_id}                              마지막 @에서 나눈다
```

- `doc_id`는 레지스트리 키로는 `source`별이지만 노드 ID·curated 경로·KB 필터에는 `source`가 없다. 그래서 전체에서 유일해야 한다. `sources.schema.json` 검사와 P02 테스트로 지킨다.
- `sources.yaml`에 문서 행이 없는 입력 행의 `doc_id = site_code`도 위 정규식을 통과한다(`config/targets_public.csv` 247행 확인).
- `#`은 레지스트리 키 구분자라 `source`·`doc_id`·`run_id`·`site_code`에 올 수 없다(정규식이 막는다).

### 7.2 조항 경로

```text
clause_key = source "/" doc_id "/" loc
loc        = scope | [scope "/"] num ["/" row]        ; 마디 1~4개. 별표1처럼 scope만으로 끝나는 조항이 있다
scope      = ns ["/" ns]                              ; 범위 마디, 최대 2단
ns         = "부칙" | "별표" digit+ ["의" digit+] | "서식" digit+ ["의" digit+]
           | "Annex" tok | "Appendix" tok | "Part" tok  ; tok = 숫자 · 로마자 · 대문자 1자
num        = 출처별 번호 | "0" | "h." 순번 | row        ; 도입부 0, 번호 없음 h.{순번}
row        = "r." 표 "." 행                            ; [2차] Q06 표 행
```

- 출처별 `num` 꼴과 정규화 규칙(`config/clause_rules.yaml`)은 `07-parse-ingest-kb.md`(받은 07 §4).
- 마디는 1~4개다(`07-parse-ingest-kb.md` 5절 기준). 허용 글자는 `[0-9A-Za-z가-힣.()-]`뿐이고 NFKC로 정규화한 뒤 NFC로 저장한다.
- 받은 03의 `ns`(`부칙`·`별표n`·`Annexn`)에 더한 꼴(`별표n의m`·`서식n[의m]`·`Appendix`·`Part`·범위 2단·도입부 `0`·끝 마디 `row`)은 모두 마디 정규식 안에 들어가는 덧붙임이다(`05-contracts.md` 10.2절 장부, D-102).
- `/`(구분자 밖)·`@`·`#`·`_`·`~`·`%`·`?`·`:`·`\`·`|`·공백·제어 문자는 올 수 없다. 허용 밖 글자가 나오면 조용히 바꾸지 않고 그 판을 검토 `parse_below`로 보낸다.
- 한 판 안에서 같은 키가 또 나오면 꼬리(`~k` 등)를 붙이지 않고 그 판을 검토 `parse_below`로 보낸다(D-102).
- `_`가 없으므로 curated 파일 이름의 `safe()`(`/` → `_`)를 되돌릴 수 있다.
- 부칙: 그 판 자신의 부칙만 `부칙/…` 조항으로 만든다(공포일 접미 `부칙(yyyymmdd)`는 쓰지 않는다, D-102). 본문에 함께 실린 과거 부칙은 조항으로 만들지 않고 `report.coverage.known`에 센다(한 판 안에서 `부칙/제1조`가 겹치지 않게).
- 원문 예 `MFDS/GMP고시/제12조의2`의 `GMP고시`는 쓰지 않는다. 둘째 마디는 레지스트리 `doc_id`다(받은 03 §6, 07 §4).
- 점 문법(`211.100.a`)은 ID가 아니라 검색·평가용 정규화 값(`codes`)에만 쓴다(받은 12 #1).
- URL에는 쿼리 문자열로만 싣는다(`encodeURIComponent`, 서버 디코드 1회 — `05-contracts.md` 9.1절).

### 7.3 `version_id`와 `.rN`

- `version_id`는 수집이 임시로 정하고(`version_id_provisional`·`version_basis_provisional`) 적재(Map A)가 본문 날짜로 확정한다(받은 06 §8).
- 수집일 기준 판: `version_id` = 수집일(KST) `YYYY-MM-DD` + `version_basis = collection`. 시점 질의에서 제외한다(받은 12 #19).
- 수집 단계: 같은 문서·같은 임시 날짜에 다른 `content_hash`가 오면 `.r2`, `.r3`…. [1차]는 자동으로 붙이고 `check_needed = same_date_review`. [2차] Q02는 `same_label_policy`(`auto_r2`·`review`)를 둘 다 구현하고 기본은 `auto_r2`, Q15 PR에서 기본을 `review`로 바꾼다(D-072).
- 적재 단계: Map A가 확정한 날짜가 같은 문서의 다른 `content_hash` 판과 같으면, Map A가 그 문서의 `VER#`을 Query해 같은 날짜의 가장 큰 N + 1을 붙인다(처음 겹치면 `.r2`). 같은 `doc_id`의 매니페스트 항목은 한 묶음으로 `fetched_at` 오름차순 직렬 처리한다.
- `.rN`을 붙이려고 이미 적재된 다른 판의 `version_id`를 바꾸지 않는다.
- 수집일 기준 판의 날짜가 뒤에 확정되면 `version_id`가 바뀌어 `clause_ver_id`도 새로 생긴다. 옛 행은 문서 단위 차집합 닫기로 닫는다(9절, D-044).
- 판 SK는 임시 `version_id`로 고정이다(3.1절). 순서 비교는 `version_ord`로만 한다.

### 7.4 `parser_version`

- 문법: `parse-{semver}` + `+{부품}-{버전}` 0개 이상 + `+rules-{h8}`(D-039).
- 부품 마디에는 Python 잠금 파일 밖 부품만 넣는다. 1차는 `kordoc` 하나라 받은 03 꼴 그대로다: `parse-0.4.0+kordoc-4.25.0+rules-1a2b3c4d`.
- Python 의존성(pdfplumber·textractor 등)은 `parse-{semver}`에 속한다. 파싱 의존 그룹의 잠금이 바뀌면 semver를 올린다(테스트로 강제). Q06은 마디를 더하지 않는다.
- `h8` = sha256(`clause_rules.yaml`의 LF 바이트 + `\n` + 그 문서에 적용되는 `{parse, date_rules, expected_clauses}`의 키 정렬 JSON) 앞 8자.
- 읽는 쪽은 문자열을 분해하지 않는다(경로 마디·같음 비교로만 쓴다).

### 7.5 `run_id`

- 날짜는 KST. 그날 첫 실행은 접미사가 없고 다음부터 `-2`, `-3`.
- 수집 실행 `collect-…` = SF 실행 이름. 실행을 시작하는 쪽(사람 CLI·Scheduler)이 정하고, SF가 같은 이름을 거부하면 +1해 다시 시작한다. 정기 실행(2차)은 하루 1개라 접미사가 없다.
- 손으로 받은 파일(`manual_put.py`)도 `collect-…` 실행 ID에 `trigger = manual`로 쓴다(계약 패턴 그대로, D-102).
- 적재 실행 `ingest-…`: collect SF가 적재 SF를 시작할 때 부모 수집 `run_id`의 날짜·접미를 그대로 이어 만든다(`collect-2026-12-10-2` → `ingest-2026-12-10-2`). 사람이 CLI로 적재만 시작할 때도 CLI가 같은 규칙을 쓴다(D-102). 매니페스트의 수집 `run_id`는 `manifest_run_id`로 들고 다닌다(받은 07 §8-1). Aurora의 `run_id` 컬럼은 마지막으로 쓴 적재 실행이다.
- 평가 `eval-…`: `app.eval_run` INSERT가 PK 충돌로 실패하면 다음 번호로 다시 쓴다(4.2절).
- `qa-{KST 날짜}`는 [2차] Q12에서 에이전트가 `review.item`을 등록할 때만 쓴다(D-053).

### 7.6 그 밖

- `content_hash`: 스캔본·텍스트 없음이면 `content_hash = file_sha`, `hash_basis = file`(받은 06 §4-3). 정규화 규칙은 `06-collect-dates.md`.
- 간선 ID의 해시 입력은 UTF-8·NFC 문자열이고 구분자는 `|`, 결과는 소문자 hex 앞 32자다. 여기의 `source`는 출처 코드가 아니라 `kg.edge.source`(간선 원천)이고, 1차·2차에 같은 값을 유지한다(받은 08 §2-2).
- 노드 ID는 idRule로만 만들고 모델이 ID를 만들지 않는다(받은 결정 그래프-R1).
- `Agency`·`Topic`·`ExternalRef` 노드는 [2차] Q10.

## 8. 값 목록

받은 문서에 나온 값 그대로다. 여기에 없는 값은 만들지 않는다.

| 이름 | 값 | 쓰는 곳 | 근거 |
| --- | --- | --- | --- |
| `source` · `agency` | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}`. 이 리포 목록의 `{국가}`: `AU`·`CA`·`PH`·`SA`·`MX`·`MY`·`CN`·`ASEAN`·`PICS`(D-174, 국가가 아닌 국제 기구 PIC/S) | S3 경로, 레지스트리 PK, `clause_key`, KB `agency` | 받은 12 #2, 13 §3 |
| `stratum`(표본 층) | 기관 7개 + 기타 9곳(PICS 포함, D-174)은 `OTHER` 하나 | `sources.yaml`, 표본 | 받은 12 #2 |
| `doc_status` | `draft`·`final`·`superseded`·`withdrawn`·`invalid` | 레지스트리, `meta.clause`, `kg.node`, KB | 받은 03 §2.2 |
| `status`(판 항목 `VER.status`) | 받은 03 값 그대로: `NEW`·`UNCHANGED`·`CHANGED`·`REVISED`·`EDITORIAL`·`REVIEW`·`FAILED`·`QUARANTINED`·`WITHDRAWN`. 실제로 쓰는 값과 전이는 8.1절 | 판 항목 `status`(GSI1) | 받은 03 §2.2 |
| `row_status`(결과 CSV `status`) · `last_status` | `NEW`·`CHANGED`·`UNCHANGED`·`QUARANTINED`·`BLOCKED`·`NOT_FOUND`·`ERROR` | `RES#` 항목, CSV 12칸, `DOC` 항목 | 받은 04 §5 |
| `version_basis` | `effective`·`issue`·`label`·`collection`(순위 순) | 판 항목, `meta.clause`, KB | 받은 06 §8 |
| `valid_from_basis` | `effective`·`issue`·`label` | 판 항목 | 받은 03 §2.2 |
| `window_state` | `closed`·`open`·`open_no_start`·`draft`·`conflict`·`same_date_review` | 판 항목, `meta.clause`, `kg.node` props, KB | 받은 03 §2.2, 08 §9 |
| `date_basis` | `api_field` → `text_effective` → `page_field` → `text` → `file_name` → `collection`(순위 순) | 판 항목, `RES#`, CSV 8칸 | 받은 06 §9-2 |
| `kind`(문서) | `regulation`·`list_page`·`not_a_regulation`·`version_of` | 판 항목, `DOC`, `RES#`, CSV 3칸 | 받은 03 §2.2 |
| `fetch`(입력 목록) | `api_law`·`api_admrul`·`http`·`hub_match`·`hub_search`·`browser`·`manual`. 코드·문서 설명에서는 이 값을 `fetch_route`라 부른다(문서 행의 `fetch.*` 칸과 구분, D-032) | `config/targets_public.csv` | 받은 13 §3 |
| `trust` | `api_official`·`web_official`·`untrusted` | 판 항목, `DOC`, `meta.clause`, KB | 받은 03 §2.2 |
| `check_needed` | 한 값(8.2절). 빈 값 또는 `pattern_missing`·`crawl_suspect`·`collection_only`·`date_conflict`·`same_date_review`·`list_page`·`unsure` | 판 항목, `RES#`, CSV 16칸 | 받은 03 §2.2 |
| `result_code` | `OK`·`COLLECT_FAILED`·`LOAD_HELD`·`LOAD_FAILED`·`LOCKED` | `RUN#{run_id}` / `META` | 받은 03 §2.2(운영-R16) |
| `trigger` | `schedule`·`manual`·`backfill`·`reprocess`·`upload`·`email`. 1차는 `manual`·`backfill`. `schedule`은 Q04, `reprocess`는 Q09(D-042), `upload`는 R13, `email`은 값만 두고 쓰지 않는다 | 매니페스트, `.meta.json`, `RUN#` | 받은 04 §1 |
| `collector.stage` | `api`·`download`·`manual`·`playwright`(2차)·`harness`(2차) | `.meta.json` | 받은 06 §7 |
| `verdict` · `reason_verdict` | `CORRECT`·`WRONG`·`UNSURE` | `kg.judgement`, 판 항목(WRONG은 버림) | 받은 03 §3.5 |
| `kg.judgement.kind` | `ABOUT`·`REFERENCES`·`reason_summary` 등 | `kg.judgement` | 받은 03 §3.5 |
| `change_type` | `modified`·`added`·`deleted`·`renumbered` | `meta.clause_change` | 받은 03 §3.4 |
| `match_method` | `number`·`similarity`·`llm` | `meta.clause_change` | 받은 03 §3.4 |
| `change_class` | `substantive`·`editorial` | `meta.clause_change`, `revision_counts` | 받은 03 §3.4 |
| `kg.node.label` | `Agency`·`Regulation`·`RegulationVersion`·`Clause`·`Topic`·`ExternalRef` | `kg.node` | 받은 03 §3.5 |
| `kg.edge.label` | `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES` · [2차] `REPLACES`·`ISSUED_BY`·`REFERENCES`·`ABOUT` · [3차] `EQUIVALENT_TO` | `kg.edge` | 받은 08 §5 |
| `how` · 간선 `source` | `rule`·`llm` · `registry`·`clauses`·`cite_patterns`·`llm`. [2차] Q10부터 둘 다 `human`을 더한다(D-078, 정본 `08-graph.md` 4.1절) | `kg.edge` | 받은 03 §3.5 |
| `l3_status` | `auto_verified` · [2차] Q10 `human_verified`·`human_rejected`(D-078) | `kg.edge` | 받은 03 §3.5 |
| `decision` | `approve`·`reject`·`memo` | `review.decision` · `app.pattern_decision`(Q19) | 받은 03 §3.6 |
| `impact` | `high`·`medium`(`kind=impact`일 때) | `review.item` | 받은 03 §3.6 |
| `abort_reason` | `time_limit`·`token_budget`·`llm_calls` | `app.query_log` | 받은 03 §3.7 |
| `app.eval_run.kind` · `profile` | `qa`·`dates`·`parse` · `aws`·`hybrid-kb`·`local` | `app.eval_run` | 받은 03 §3.7 |
| `doc_type` · `language` | `regulation`·`guidance`·`guideline`·`annex`·`webpage` · `ko`·`en` | KB, `sources.yaml` | 받은 03 §5 |

값에 딸린 규칙:

- `doc_status`: KB·`meta.clause`·그래프·레지스트리 판 항목에서는 과거 판도 `final` 그대로 두고 `valid_to`로만 닫는다(받은 12 #3 — 필터가 `doc_status = final`이라 과거 시점 질의가 막히지 않게). `superseded`는 값만 예약하고 어디에도 쓰지 않는다(D-102).
- `doc_status`: 초안(FDA 초안 가이던스 등)은 `draft` — `sources.yaml` `docs[]`의 선택 칸 `doc_status`(기본 `final`)로 정한다(D-102). 적재 대상은 `final`·`draft` 판이고, `draft`는 싣되 기본 필터 `final`에서 빠지며 초안 여부는 `notices[]`·레지스트리로 안내한다. 무효화는 `invalid`(받은 07 §2·§18).
- `doc_status`: 폐지는 받은 07 §18의 `withdrawn` 값 규칙을 바꿨다(사람 승인, D-099). 폐지 문서의 판·조항(KB 사이드카·`meta.clause`·`kg.node`의 RegulationVersion·Clause·레지스트리 판 항목)은 `final` 그대로 두고 `valid_to = 폐지일`(API 폐지일자, `DateResult.repealed_date`)로 구간만 닫는다. `withdrawn`은 레지스트리 `DOC`·`LATEST`(문서 상태)와 Regulation 노드 `props.lifecycle`에만 쓴다. 그래서 폐지 전 시점 질의(`as_of` < 폐지일)는 그 판 본문으로 답하고 현행 질의에는 나오지 않는다. `doc_status`를 정하는 곳은 `rqa_common` 함수 하나다(P05부터).
- `window_state`: [1차]는 4종(`closed`·`open`·`open_no_start`·`draft`), `conflict`·`same_date_review`는 [2차] Q10(받은 07 §10). 두 값의 조건은 `08-graph.md` 10.1절(D-151).
- `date_basis`의 `confidence` 시작값(추정, 키는 `06-collect-dates.md`): 0.95 · 0.95 · 0.9 · 0.8 · 0.7 · 0.3. `collection`이면 시행일 칸을 비우고 `collection_only`(받은 06 §9-2).
- `kind`·`fetch`·`dup_of`의 입력 목록 값은 초안이다. 실제 응답으로 판정한 값이 다르면 실제 값을 쓰고 `docs/worklog.md`에 남긴다(받은 13 §3).

### 8.1 판 항목 `status` 전이

| 값 | 쓰는 주체 | 조건 | 순서 |
| --- | --- | --- | --- |
| `NEW` | 수집 Lambda | `LATEST`가 없는 문서의 첫 판 | [1차] P02 |
| `CHANGED` | 수집 Lambda | `LATEST`와 `content_hash`가 다른 새 판 | [1차] P02 |
| `FAILED` | 적재 SF의 Catch | Map A 항목이 실패하면 그 항목의 Catch가 SDK 통합으로 쓴다(파싱 실패, 싣지 않음, `ingested_at` 없음, D-102). 다음 적재가 다시 시도한다 | [1차] P05 |
| `REVISED`·`EDITORIAL`·`UNCHANGED` | Glue abox-load | 조항 비교 결과: 실질 변경 1개 이상 · 편집만 · 0개(받은 07 §16). 그 전에는 `CHANGED` 그대로 | [2차] Q08 |
| `WITHDRAWN` | 수집 Lambda | 폐지 확정. 판 항목 `doc_status`는 `final` 그대로이고 `DOC`·`LATEST`의 `doc_status`가 `withdrawn`이 된다(D-099) | [2차] Q02 |
| `REVIEW`·`QUARANTINED` | — | 쓰지 않는다(값만 유지). 검토는 `review.item`, 격리는 `DOC.last_status`·`RES.row_status`에 남는다 | — |

- 수집 결과 `UNCHANGED`·`BLOCKED`·`NOT_FOUND`·`ERROR`·`QUARANTINED`는 판 항목을 만들거나 고치지 않는다. `RES.row_status`와 `DOC.last_status`에만 쓴다.
- 받기 실패는 처음부터 `row_status = ERROR`로 쓴다. 판 항목의 `FAILED`(파싱 실패)는 결과 CSV에 나오지 않는다.

### 8.2 `check_needed` 고르기

- 한 값만 쓴다. 우선순위: `crawl_suspect` > `list_page` > `date_conflict` > `same_date_review` > `pattern_missing` > `collection_only` > `unsure`(D-038).
- 고르는 함수는 `rqa_common`의 `pick_check_needed()` 하나다(P02 CL-04가 만들고 P03은 날짜 코드만 더한다, D-102). 걸린 코드 전체는 레지스트리 속성 `check_codes`(L)에 남긴다.
- `kind = list_page`면 `check_needed = list_page`다. `kind`는 입력·`docs[]` 값을 그대로 쓰고 응답으로 다시 분류하지 않는다(D-034).

### 8.3 이름 대조

같은 것을 가리키는 다른 이름과, 이름만 같고 뜻이 다른 것. 계약 이름이라 바꾸지 않고 여기서 구분한다(D-020).

| 무엇 | 이름 | 메모 |
| --- | --- | --- |
| 출처 코드 | `source`(S3·레지스트리·clauses) = `agency`(KB·도구·API) | `kg.edge.source`는 다른 뜻이다(간선 원천 `registry`·`clauses`·…) |
| 판 ID | `version_id` = KB `version` | |
| 판 표기 | `version_label` = 결과 CSV `version_name` | |
| 언어 | `lang`(clauses·`meta.clause`·도구 입력) = KB `language` | |
| 조각 번호 | KB `piece_no`(조각 하나) · 도구 `piece_nos`(조항에 속한 조각 목록) | |
| 시행일 | `effective_date`(수집) · `effective_at`(적재 확정) | 3.2절 |
| `status` | 판 항목(8.1절) · `RES.row_status` = CSV `status` · `DOC.last_status` · `manifest.items[].status`(수집 판정 사본) · Map A 요약 `ok`·`review`·`failed` · 봉투 `ok`·`error` · `stage.status` | 값 목록이 서로 다르다 |
| `kind` | 문서 `kind` · `review.item.kind` · `kg.judgement.kind` · `app.eval_run.kind` | 값 목록이 서로 다르다 |
| 실행 ID | 레지스트리 `VER`·`RES`·`RUN`의 `run_id` = 수집 실행(적재 `RUN`만 적재 실행) · Aurora `meta`·`kg`·`review`의 `run_id` = 적재 실행 · `app.eval_run.run_id` = 평가 실행 | `res_run_id`는 GSI2용 사본, `manifest_run_id`는 적재가 들고 다니는 수집 실행 |
| `same_date_review` | `check_needed` 값([1차], 결과 행 표시) · `window_state` 값([2차] Q10, 구간 상태) | 이름만 같다 |
| `LATEST` | `DOC#…` / `LATEST`(현행 포인터) · `RUN` / `LATEST`(최근 수집 실행) · `RUN` / `LATEST_INGEST`(최근 적재 실행) | |

## 9. 유효 구간 규칙 요약

받은 07 §10, 받은 08 §7·§9. 계산 절차는 `07-parse-ingest-kb.md`, 6종 상태와 어긋남 검사는 `08-graph.md`.

| 항목 | 규칙 |
| --- | --- |
| 구간 | 반열림 `valid_from ≤ as_of < valid_to`. 현행은 `valid_to = 99991231` |
| `valid_from`(판) | 시행일 → 발행일 → 판 날짜(`version_basis=label`). 수집일은 쓰지 않는다. 근거는 `valid_from_basis` |
| 시작일 모름 | `window_state = open_no_start` 판은 `valid_from = 10000101`(센티널). `valid_from_basis`는 두지 않는다. 화면은 "시작일 모름"(D-043) |
| `valid_from`(조항) | `effective_override`가 있으면 그 날짜, 아니면 판 값 |
| `valid_to`(판) | 정렬에서 다음 `final` 판의 `valid_from`. 다음 판이 센티널 판이면 그 판의 `version_id` 날짜(수집일). 폐지 문서의 마지막 판은 폐지일(`doc_status`는 `final` 그대로, D-099) |
| `valid_to`(조항) | 다음 `final` 판에 있는 같은 `clause_key` 조항의 `valid_from`. 그 조항이 없으면 다음 판의 `valid_from`(GR-02, D-092) |
| 초안 | `doc_status = draft`, 구간 계산에서 뺀다. 싣지만 기본 필터 `final`에서 빠진다(D-102) |
| 정렬 | `version_ord` 순(= `version_id` 날짜, 같은 날짜면 `.rN`). 센티널 판도 `version_id`(수집일)로 선다. 들어온 순서도 `valid_from`도 아니다 |
| 같은 날 `.rN` | 앞 판은 빈 구간(`valid_from = valid_to`)이 되어 어떤 `as_of`에도 잡히지 않는다 |
| 불변식 | 같은 문서 판 구간 겹침 0 · 현행(`valid_to = 99991231`) 판 1개 · `clause_key`별 구간 겹침 0. 센티널은 `version_id` 날짜로 바꿔서 계산한다 |
| as_of 지정 질의 | `window_state ∈ (closed, open)` + `version_basis ≠ collection`만. `open_no_start`는 `as_of`를 주지 않은(오늘 기준) 질의에서만 쓴다. `conflict`는 구간을 쓰지 않고 검토 |
| 그날 판 없음 | 가장 가까운 앞 판 + `version_not_found` + 후보 |
| 공통 조건(`kg`) | `doc_status = 'final' AND in_source AND valid_from <= :as_of AND valid_to > :as_of`(받은 결정 검색-R6) |
| 공통 조건(`meta.clause`) | `doc_status = 'final' AND valid_from <= :as_of AND valid_to > :as_of`. `in_source` 컬럼이 없어 사라진 행은 `doc_status`로 닫는다 |
| 사라진 행 | 지우지 않는다. 적재가 문서 단위로 다시 계산해 목록에 없는 행을 닫는다: `kg`는 `in_source = false`, `meta.clause`는 `doc_status = 'invalid'`, curated는 차집합 삭제. [1차] P05부터다(GR-01, D-044). 닫히는 행이 그 문서 현행 행의 50%를 넘으면 닫지 않고 검토 `rules_mismatch`(시작값, 키는 `07-parse-ingest-kb.md`) |
| 시점 없는 노드 | [2차] Q10의 `Agency`·`Topic`·`ExternalRef`는 `valid_from = VALID_FROM_TIMELESS(0)`·`valid_to = 99991231`·`final`(D-080) |
| 폐지·대체 | 폐지 문서의 판·조항은 `final` + `valid_to = 폐지일`이라 폐지 전 시점 질의에 답하고 현행 질의에는 안 나온다(D-099). 함께 `notices[]`·`sources.yaml`의 `replaces`·Regulation `props.lifecycle`로 안내한다(GR-05 B안, D-045). `doc_status`를 정하고 읽는 조건은 `rqa_common` 함수 하나에 둔다(P05부터) |

- 레지스트리 판의 `doc_status = invalid` 전환(무효화)은 [2차] Q09다(D-042). P05의 차집합 닫기는 `meta.clause` 행에만 `invalid`를 쓴다.
- 시점 픽스처 한 벌 `tests/fixtures/kg_temporal/`(v1·v3 뒤 v2, 한 조만 늦게 시행, 삭제 뒤 부활, 같은 날 `.r2`, 시행 전 선수집, 폐지·대체, 번호 밀림)을 P05·P06·Q10이 같이 쓴다.

## 10. 구현 순서(순서별 한눈에)

받은 03 §7, 받은 14 §1. [3차]는 이름만 있다.

| 저장소 | [1차] P00~P09 | [2차] Q01~Q19에 더하는 것 | [3차] R01~R19에 더하는 것 |
| --- | --- | --- | --- |
| S3 | `raw/`(+ 화면 `{page_sha}.html`)·`manifests/`(+ `input/{run_id}.csv`)·`parsed/`(blocks·clauses·report)·`staging/`(parse·review·crawl(+ `robots/`)·load(+ `plan.json`))·`curated/kb/`·`kg/presence.json`·`eval/`·`glue-assets/` | `_ocr/`(Q06), `staging/change/`(Q08), `kg/staging/`·`kg/proposals/`(Q10), `review/`(Q02), `kg/judgement/`·`kg/export/`(Q10), `export/`(Q18) | `upload/`(R13), `staging/athena/`(R03), S3 Tables `crawl_history`·`parse_snapshot`(R03) |
| 레지스트리 | `VER`·`LATEST`·`DOC`·`RES`·`RUN`(수집·적재)·`LOCK` 항목, 날짜·근거 속성, `version_ord`·`check_codes`·`dates_sig`, 덧붙임 속성(`RES.reason`·`DOC.last_file_sha`·`LATEST.hash_basis`·`LATEST_INGEST.manifest_run_id` 등, 3.3절), GSI1·GSI2 | `ATT`·`HOST` 항목·`DOC`의 `pending_review`·`doc_status`(Q02), `reason_summary`·`reason_quote`·`reason_verdict`(Q01), `revision_counts`(Q08), `notified_at`(Q09), 판·`LATEST`의 `last_checked_at`(Q04) | 호스트 상태의 재시도 시각(R04) |
| Aurora | 1차 테이블 + 장부 `meta.schema_migration` 생성. 채움: `meta.clause`, `kg.node`, `kg.edge`(3종), `review.item`, `app.query_log`, `app.eval_run`·`app.eval_item`, `bedrock_kb` | 채움: `meta.clause_change`(Q08), `kg.judgement`(Q10), `review.decision`(Q15), `kg.edge` 나머지(Q08·Q10), `rqa_logwriter` GRANT 1건(Q12). 덧붙임: `meta.clause.codes` + GIN(Q11), 테이블 `app.pattern_decision` + `rqa_app` INSERT GRANT 1건(Q19) | `meta.source_candidate`(R01), `EQUIVALENT_TO` 간선(R09), 적재 지문 `fingerprint`(R03, 저장 위치는 R03에서 정함) |
| KB | 메인 1개, 사이드카 15필드 + `trust` | `codes`·`dup_group`(Q11) | 비교 KB `rqa-kb-compare`(S3 Vectors, R07) |
| Git | `config/sources.yaml`·`config/clause_rules.yaml`·`contracts/`(+ `examples/ids.json`)·`kg/ids.py` | `kg/kg_schema.yaml`·`kg/reg_vocab.yaml`·`kg/topics.yaml`·`kg/cite_patterns.yaml`(Q10) | `sources.yaml`의 `discovery` 칸(R01) |

- 1차 쪽 임시 예외는 해당 Q에서 2차 형태로 바꾸고, 바꿀 때 계약은 덧붙이기만 한다(받은 13 §4). 데이터 모델에 걸리는 것: Runtime의 시크릿 2개(받은 12 #13 → Q13), 건수 게이트(받은 12 #6 → Q09. `LOAD_HELD` 값은 1차부터 목록에 있다).
- 받은 03 §7의 "edge 나머지 6종"은 판 → 판 `SUPERSEDES`·`REPLACES`·`ISSUED_BY`·`REFERENCES`·`ABOUT`(2차)와 `EQUIVALENT_TO`(3차)다(받은 08 §5).
- R05(개정 중요도)·R10(되돌리기)·R17(로컬 어댑터 `pgvector`·`minio`)·R18(반출·재현)의 저장 이름은 받은 14에 없다. 그 작업을 시작할 때 덧붙이는 이름으로 정한다.

## 11. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-022 | 받은 04 목록 밖 스키마 | `.meta.json`은 `raw_meta.schema.json`, 사이드카는 `kb_metadata.schema.json` | 2 · 6 |
| D-035 | `LATEST` 속성·비교용 속성·`date_snippet` 상한 | 속성 표 · `version_ord` · 300자(코드포인트) | 3.2 · 3.3 · 3.5 |
| D-038 | `check_needed` 여러 코드 | 한 값(우선순위) + 전체 목록 `check_codes` | 3.2 · 8.2 |
| D-039 | `parser_version` 꼴 | `parse-{semver}` + 부품 마디 0개 이상 + `rules-{h8}`. 1차는 받은 03 꼴 | 7.4 |
| D-040 | 조항 수 급감 판 | 싣지 않고 `summary.json`의 `n_held`·`held[]`에 적는다 | 2 |
| D-042 | 무효화·`reprocess`·`force_reprocess` | [2차] Q09. 1차에 `invalidate`가 오면 `LOAD_FAILED` | 3.5 · 8 |
| D-043 | `open_no_start`의 `valid_from` | 센티널 `10000101` + 딸린 규칙 | 0 · 9 |
| D-044 | 문서 단위 재계산·차집합 닫기 | P05부터. `meta.clause`는 `doc_status = 'invalid'` | 9 |
| D-045 | 폐지·대체 안내 | B안(`notices[]`·`replaces`·Regulation `props`) | 9 |
| D-047 | `presence.json`의 `run_id` | 적재 실행 ID | 2 |
| D-050 | SQL 테스트 위치 | PR CI의 PostgreSQL 서비스 컨테이너(마커 `pg`) | 4.1 |
| D-053 | 에이전트의 `review.item` 등록 | `rqa_logwriter`에 INSERT GRANT 1건(Q12) | 4.2 · 5 · 7.5 |
| D-072 | 판 표기 같고 본문만 바뀜 | `same_label_policy` 기본 `auto_r2`, Q15에서 `review` | 7.3 |
| D-073 | `review/` 접두사 | `review/same_label/run_id={run_id}/…`, 결정 뒤 90일 삭제 | 2 |
| D-075 | 사이드카 2차 추가 칸 | `codes`·`dup_group`만 | 6 |
| D-077 · D-078 | `ABOUT` 판정 파일 · 반려 간선 | `kg/judgement/` · `l3_status = human_verified`·`human_rejected` | 2 · 8 |
| D-080 | 시점 없는 노드 | `valid_from = 0`·`valid_to = 99991231`·`final` | 9 |
| D-089 | `export/` 수명 주기 | `export/{export_id}/…` 30일 만료 | 2 |
| D-092 | 조항 단위 유효 구간(GR-02) | 조항 `valid_to` = 다음 판 같은 조항의 `valid_from` | 9 |
| D-095 | 재검토에서 채운 세부 | ID 정규식·조항 경로 문법 · `VER.status` 전이 · 트랜잭션 모양 · 접근 패턴 · 마이그레이션 장부 · `doc_type` 5값 · `is_current` 식 | 3 · 4.1 · 6 · 7 · 8 |
| D-099 | 폐지 문서의 `doc_status`(값 규칙 변경, 사람 승인) | 판·조항은 `final` + `valid_to = 폐지일`. `withdrawn`은 `DOC`·`LATEST`·Regulation `props.lifecycle`에만. P05부터 | 0 · 3.3 · 3.5 · 6 · 8 · 8.1 · 9 |
| D-102 | 재검토 2 정합성 보정 | 뒤 작업도 테이블·컬럼·인덱스 덧붙이기 · 레지스트리 덧붙임 속성(`dates_sig`·`RES.reason`·`DOC.last_file_sha`·`LATEST.hash_*`·`LATEST_INGEST.manifest_run_id`) · 취소 처리 단순화 · `LATEST` = `final` 판 중 최대 · S3 `{page_sha}.html`·`robots/`·`plan.json`·`manifests/input/{run_id}.csv`·`staging/review/…/{doc_id}.{file_sha}.jsonl` · 조항 경로 덧붙임 꼴과 마디 1~4개 · `run_id` 정하는 법 · `FAILED`는 Catch · `superseded` 예약 · `draft` 칸 · `kg.judgement`는 Q10만 · `review.item`에 `rqa_logwriter` · `meta.clause.codes`(Q11, D-060) · `VALID_FROM_TIMELESS` | 0 · 2 · 3 · 4.2 · 4.3 · 7 · 8 · 9 · 10 |
| D-103 | 과도 정리 | `app.feedback` 테이블과 `rqa_app` GRANT를 만들지 않는다(3차 후보) | 4.2 · 5 · 10 |

- 남은 사람 결정: 없음.

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 기준 목록 코드 | `REF…` 꼴 | `PUB-{출처}-{nnn}` | 받은 13 §3, D-016 |
| `ref_enfc`·`diff_vs_ref` | 받은 03 §2.2: 평가 스크립트가 로컬에서 CSV에 붙임 | 항상 빈 값, 저장 안 함 | 받은 13 §1, D-016 |
| 입력 CSV | `1차 수집 대상.csv` | `config/targets_public.csv`·`config/s1_sample.csv` | 받은 13 §3 |
| 날짜 표기 | "12/7 확인", "12/11 반출 대상", "12/11 뒤 삭제", 마이그레이션 예 파일 이름의 날짜 | "해당 작업 단계에서 확인". 예의 날짜는 뺐고 파일 이름 꼴의 `{YYYYMMDD}`는 작성일로 남긴다 | 받은 13 §1, `AGENTS.md` 4절 |
| 3차 표기 | "3차(이름만)" | R번호를 붙임 | 받은 14 §1 |
| 매니페스트 쓰는 주체 | 받은 03 §1: 수집 SF(`rqa-sfn-collect`) | 수집 finalize Lambda | 받은 12 #8 |
| KB `agency` 값 | 받은 03 §5 (확인 필요) | 받은 12 #2 목록 | 받은 12 #2 |
| 검토 kind 이름 | 받은 07 §14 `ocr_confidence` | `ocr_low_conf` | 받은 03 §3.6이 정본(받은 07 §6) |
| curated 예의 문서 칸 | 받은 03 §1 예 `MFDS_GMP고시_별표1…` | `MFDS_MFDS-GMP-REG_별표1…`(받은 07 §11-1) | 둘째 마디 = `doc_id`(받은 12 #1) |
| `doc_id` 허용 문자 | 받은 06 §1-2 정규식은 `.`·`_`도 허용 | 받은 03 §6(영문·숫자·`-`) + 길이 64 · 전체 유일 | 우선순위 03 → 06. `_`가 없어야 curated 파일 이름을 되돌린다(D-095) |
| 문서·산출물 위치 | `docs/design/`, `aidlc-docs/` | `inputs/design/`, 산출물 폴더 없음(기준선이 정본, D-105) | `inputs/README.md` 2절 |
| 새 판 트랜잭션 | 받은 03 §2.3·06 §5-3: VER·`LATEST`·`RES#`·`DOC`를 한 건으로 | `LATEST`를 먼저 읽고 모양을 둘로 나눔. 취소는 VER 중복만 넘어가고 그 밖은 실패 | 조건 하나가 실패하면 전부 취소돼 과거 판과 그 실행의 결과 행이 안 남는다(D-095 · D-102) |
| `LATEST` | 속성 표 없음 · 조건 `version_id < :new`(문자열 비교) | 속성 표 + `ver_sk` + `version_ord` 비교 | `.r10`이 `.r2`보다 앞으로 정렬되고 SK가 임시값이라 가리킬 길이 없다(D-035) |
| `date_snippet` 상한 | 받은 03 300자(저장) · 받은 06 §9-1 200자(모듈 반환) | 상수 하나 300자(코드포인트) | 테스트 기준을 하나로(D-035) |
| `is_current` 식 | `LATEST`가 가리키는 판 + `final` + `valid_to = 99991231` | 가리키는 판이 `final`이고 `valid_from ≤ 오늘(KST) < valid_to` | 시행 전에 미리 받은 판이 현행으로 나오지 않게(D-095) |
| 판 항목 `status` | 값 12개를 한 목록으로 | 판 항목·`DOC.last_status`·`RES.row_status`로 나누고 전이표를 둠 | 판을 만들지 않는 결과는 판 항목에 올 수 없다(D-095) |
| `check_needed` | 받은 06 §9-6·§10-1: 목록 저장·`;`로 잇기 | 한 값 + 덧붙임 속성 `check_codes` | 받은 04 §5 enum 한 값을 지킨다(D-038) |
| `open_no_start`의 `valid_from` | 값 없음(`NOT NULL`·수집일 금지) | 센티널 `10000101` | 컬럼 타입을 안 바꾼다(D-043) |
| 조항 `valid_to` | 받은 07 §10: 다음 판의 `valid_from` | 다음 판 같은 조항의 `valid_from` | 한 조만 늦게 시행하면 구멍·겹침이 난다(D-092) |
| 사라진 행 | 받은 08: 닫기는 2차 Q10 | P05부터 문서 단위 차집합 닫기, `meta.clause`는 `invalid` | 1차 수용 기준(과거 판 삽입 뒤 사슬)이 성립하지 않는다(D-044) |
| `parser_version` | 받은 03 §6 꼴 / 받은 07 §7은 `+pdfplumber-{v}`·2차 `+textractor-{v}` | 받은 03 꼴 + 부품 마디 문법. Python 의존성은 semver에 귀속, `h8`에 `date_rules`·`expected_clauses` 포함 | 불변 경로의 키가 출력에 영향을 주는 것을 다 담아야 한다(D-039) |
| 사이드카 `published_at` | 15필드 모두 있음 | 모르면 키를 뺀다 | KB 메타데이터에 null을 못 넣는다(추정, D-095) |
| `doc_type` 값 | "…"로 열린 목록 | 5값으로 닫음 | 스키마 enum으로 검사한다(D-095) |
| 마이그레이션 | 번호 순 실행 | 번호 배정 + 적용 장부 `meta.schema_migration` + 문장 단위 실행 | 다시 배포할 때 중복 실행과 고친 파일을 잡는다(D-095) |
| 적재 실행 요약 | `RUN#…`/`META`는 수집 finalize만 | 적재 SF도 `RUN#{ingest_run_id}`/`META`·`RUN`/`LATEST_INGEST` | `LOAD_*`·`LOCKED`를 쓸 곳이 없었다(D-095) |
| 무효화 순서 | 받은 03 §2.3·01 F4-06은 [1차] | [2차] Q09 | 받은 브리프·07·P05·P10이 2차(D-042) |
| `review/` 접두사 | 받은 06 §15는 보관, 받은 03 §1 목록에 없음 | 접두사 덧붙임 | D-073 |
| Guardrails G3 검토 항목 | 작업 번호 없음 | Q09 | `14-delivery-plan.md` |
| 폐지 문서의 `doc_status` | 받은 07 §2·§18: 폐지는 `withdrawn`(판·조항·KB에도) | 판·조항·KB·그래프 버전·조항은 `final` + `valid_to = 폐지일`, `withdrawn`은 `DOC`·`LATEST`·Regulation `props.lifecycle`에만 | 폐지 전 시점 질의에 답하게(값 규칙 변경, 사람 승인 D-099) |
| `superseded` | 받은 03 §2.2: 레지스트리 표시용 | 값만 예약하고 쓰지 않는다 | 과거 판은 `final` + 구간으로 가른다(D-102) |
| 조항 경로 `ns` | 받은 03 §6: `부칙`·`별표n`·`Annexn` | + `별표n의m`·`서식n`·`Appendix`·`Part`·범위 2단·`row`, 마디 1~4개. 공포일 접미·`~k` 꼬리는 쓰지 않는다 | 마디 정규식 안의 덧붙임만(D-102) |
| 입력 매니페스트 | 받은 03 §1: `manifests/input/{파일명}.csv`(입력 CSV 사본) | `manifests/input/{run_id}.csv`(표본 ∪ 골든 문서) | 실행마다 입력 합집합이 다르다(D-031 · D-102) |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 사이드카 파일 이름 `X.txt.metadata.json`, 파일 이름의 `#`·`@`·한글을 KB 데이터 소스가 받는지 | P05 | Bedrock KB 문서 대조 + 표본 1건 수집 통계(H-32) |
| `bedrock_integration` 컬럼 이름·KB 필드 매핑 속성 이름 | P01·P05 | AWS "Aurora를 KB 벡터 저장소로 준비" 문서와 한 줄씩 대조(H-32) |
| KB 숫자 필터 + HYBRID 동시 동작 | P05·P06 | Retrieve 1회. 안 되면 도구 후처리(H-32) |
| KB 메타데이터에 null 값을 못 넣는지, 사이드카 크기 한도 | P05 | 표본 1건 수집. 넣을 수 있어도 "모르면 키를 뺀다"는 유지 |
| Data API가 여러 문장을 한 호출로 받는지 | P01 | 배포 때 마이그레이션 실행 로그. 받더라도 문장 단위 실행은 유지 |
| 법령 API 응답에 과거 부칙이 함께 오는 꼴 | P04 | 직접 쓴 짧은 픽스처 + `tests/live` 1건(H-29) |
| `TransactionCanceledException`의 항목별 취소 사유 순서 | P02 | mock 테스트로 고정하고 배포 뒤 1회 대조 |
| SF가 같은 실행 이름·같은 입력을 다시 받으면 기존 실행을 돌려주는지 | P02 | 같은 이름을 거부하면 +1해 다시 시작하므로 틀려도 겹치지 않는다(7.5절). 배포 뒤 1회 확인 |
| 수명 주기 일수(7일·30일·90일)와 PITR | P01 | CDK context 값으로 두고 `13-infra-security-ops.md`와 맞춤 |

## 수용 기준

[1차]

- [ ] (P00) `rqa_common.ids`가 `contracts/examples/ids.json`의 통과·거부 예를 전부 맞히고, 만들기 → 분해 → 만들기가 같은 값이다.
- [ ] (P00·P02) 경로·키 생성 함수의 단위 테스트가 2절·3절·7절의 예를 글자 그대로 재현한다.
- [ ] (P01) `cdk synth` 결과에 버킷 이름 규칙 `rqa-data-{account}`, 테이블 `rqa-registry`(PK·SK, GSI1·GSI2), 시크릿 `rqa/aurora-kb`·`-etl`·`-app`·`-logwriter`·`-readonly`가 있고 실제 계정 ID·리소스 이름이 커밋에 없다.
- [ ] (P01) `db/migrations/`에 스키마 6개와 4.2절의 [1차]·[1차 생성/2차 채움] 테이블이 전부 있고 `_rollback.sql` 짝이 있다. 컬럼 이름이 받은 03 §3과 같다(대조 테스트).
- [ ] (P01) 마이그레이션을 두 번 적용해도 장부 `meta.schema_migration`의 행 수가 같고, 적용된 파일을 고치면 실패한다(`pg` 테스트).
- [ ] (P01) GRANT가 5절과 같다: `rqa_etl`에 DELETE 없음, `rqa_logwriter`는 INSERT만, `rqa_readonly`는 `meta`·`kg` SELECT만.
- [ ] (P02) 같은 입력으로 수집을 두 번 돌려도 `VER#` 항목 수가 그대로이고 입력 행마다 `RES#{run_id}#{site_code}`가 있다. GSI1에는 `VER#` 항목만 들어간다(mock 테스트).
- [ ] (P02) 과거 판을 넣어도 판 항목과 결과 행이 남고 `LATEST`는 그대로다. 중복 판이면 `RES#`·`DOC`만 써진다(mock 테스트).
- [ ] (P02) `version_ord`로 `.r10`이 `.r2`보다 뒤에 온다.
- [ ] (P03) 레지스트리·결과 CSV 어디에도 `ref_enfc`·`diff_vs_ref` 값이 없다. `check_needed`는 한 값이고 전체 목록이 `check_codes`에 있다.
- [ ] (P05) 사이드카가 `kb_metadata.schema.json`을 통과한다(필수 14 + `trust`, `published_at`은 알 때만). `valid_from`·`valid_to`·`published_at`이 `YYYYMMDD` 정수이고 과거 판과 폐지 문서의 판의 `doc_status`가 `final`이며 폐지 판의 `valid_to`가 폐지일이다(시점 픽스처, D-099).
- [ ] (P05) 같은 문서 판 구간이 겹치지 않고 현행(`valid_to = 99991231`)이 문서마다 1개다. `clause_key`별 구간도 겹치지 않는다(시점 픽스처).
- [ ] (P05) `open_no_start` 판의 `valid_from`이 `10000101`이고 앞 판이 그 판의 `version_id` 날짜로 닫힌다.
- [ ] (P05) 노드·간선 ID가 7절 규칙으로 다시 만든 값과 모두 같다.

[2차]

- [ ] (Q01~Q19) 기존 테이블·컬럼·키·필드를 고치지 않고 테이블·컬럼·인덱스·항목·필드·값만 더했고, 더한 것이 `05-contracts.md` 10.2절에 있다(마이그레이션은 추가만, D-102).
- [ ] (Q08) `meta.clause_change`가 PK (`clause_key`, `from_ver`, `to_ver`)로 upsert되고 판 판정이 레지스트리 `status`에 있다.
- [ ] (Q11) 사이드카 `codes`·`dup_group`와 `meta.clause.codes`를 더한 뒤에도 1차 필드·컬럼이 그대로다.
- [ ] (Q12) `rqa_logwriter`에 더해진 권한이 `review.item` INSERT 1건뿐이다.
- [ ] (Q13) `rqa-qa-runtime`이 `rqa/aurora-readonly`를 읽지 않는다.

[3차]

- [ ] (R01·R03·R07·R13) 새 테이블·접두사·KB를 10절의 이름으로 더했고 기존 계약을 바꾸지 않았다.

공통

- [ ] 이 문서를 고친 PR은 `bash scripts/lint-md.sh` 통과(오류 0).
