# 04 데이터 모델

> 저장소(S3·DynamoDB·Aurora·KB)마다 무엇을 어떤 이름·키·컬럼으로 두고 누가 쓰는지 한 곳에 모은다. 이름과 핵심만 싣고 DDL·속성 전문은 받은 03을 가리킨다.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 저장소별 역할 · S3 접두사 전부 · 레지스트리 키·항목·속성·인덱스·쓰기 규칙 · Aurora 스키마·테이블·핵심 컬럼 · DB 사용자 5개·시크릿·GRANT · KB `.metadata.json` 필드 · ID 규칙 · 값 목록 · 유효 구간 요약 · 순서별 생성·채움 | JSON 계약 본문·도구 인자·API 경로·결과 CSV 18칸 정의(→ `05-contracts.md`) · 수집 판정·날짜 규칙(→ `06-collect-dates.md`) · 분할·조각·유효 구간 계산·적재 절차(→ `07-parse-ingest-kb.md`) · TBox·간선 생성 규칙(→ `08-graph.md`) · 도구 SQL·필터 적용(→ `09-retrieval-agent.md`) · 리소스 생성·IAM·수명 주기 구현(→ `13-infra-security-ops.md`) · 작업 단위 확정(→ `14-delivery-plan.md`) · DDL 전문(→ 받은 03 §3·§4) |

근거: 받은 03 §0~§7 · 받은 12 #1~#4·#8·#13·#19 · 받은 13 §1~§4 · 받은 14 §1 · 받은 06 §3~§10·§15 · 받은 07 §2·§4·§7~§12·§16·§18 · 받은 08 §1·§2·§5·§7·§9·§10 · 받은 01 §3 · 받은 04 §1·§5 · 받은 P10 · D-015·D-016·D-018

표기: `(제안)`·`(확인 필요)`·시작값은 받은 문서 표시 그대로다. "원문"은 받은 묶음이 근거로 삼은 아키텍처 문서를 뜻한다. 작업 ID(P0N·Qnn·Rnn)는 받은 prompts README·P10·14의 범위 설명으로 붙였고(추정) 확정은 `14-delivery-plan.md`다.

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
- 테이블·필드·키는 [1차]에 전부 만든다. [2차]·[3차]는 행·값·항목·필드만 더한다(계약은 덧붙이기만 — 받은 01 §3).
- 시점 필터에 쓰는 날짜는 어디서나 `YYYYMMDD` 정수, 현행 `99991231`. 구간은 반열림 `valid_from ≤ as_of < valid_to`.
- 과거 판도 `doc_status = final`로 두고 구간으로만 가른다. `superseded`는 레지스트리 표시용이다(받은 12 #3).
- `clause_key`의 조항 경로는 원문 표기 꼴, 둘째 마디는 레지스트리 `doc_id`다(받은 12 #1).
- `site_code`는 `PUB-{출처}-{nnn}`. 결과 CSV 17·18칸 `ref_enfc`·`diff_vs_ref`는 항상 빈 값이고 어디에도 저장하지 않는다(받은 13 §1, D-016).
- 받은 03의 `(제안)` 항목(추가 컬럼, `RES#`·`DOC` 항목, GSI2, DB 사용자 이름)은 구현 단계에서 고쳐질 수 있다. 고치면 이 문서도 같은 PR에서 고친다.
- 사람이 정해야 하는 것은 11절(열린 질문 8개).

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
| `raw/{source}/{doc_id}/{file_sha}.meta.json` | 메타 사이드카(아래 필드) | 수집 Lambda | 파싱 Lambda, web-api(출처 링크) | 원문과 같음 | [1차] P02 |
| `raw/_quarantine/{run_id}/…` | 격리 파일 + 이유. 하위 꼴 `{source}/{doc_id}/{file_sha}.{ext}` + `.reason.json`(받은 06 §6) | 수집 Lambda | 사람 | 30일 뒤 삭제 | [1차] P02 |
| `raw/{source}/{doc_id}/manual/…` | 쓰지 않는다(제안). 손으로 받은 파일도 일반 경로 `{file_sha}.{ext}`에 두고 `.meta.json`에 `collector.stage=manual`만 표시 | 사람(CLI) | 수집 SF 해시 단계 | — | [1차] (제안) P02 |
| `manifests/{run_id}.json` | 수집 → 적재 매니페스트(지우지 않음) | 수집 finalize Lambda(받은 12 #8), 사람(재처리·무효화) | 매니페스트 검사 Lambda, 적재 SF | 보관 | [1차] P02 |
| `manifests/input/{파일명}.csv` | 입력 CSV 사본(`config/targets_public.csv`·`config/s1_sample.csv` — 받은 13 §3) | 사람(CLI) | 수집 SF ① 대상 목록 | 보관 | [1차] P02 |
| `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/blocks.json` | 공통 블록 | 파싱 Lambda(`rqa-parse-lambda`) | 파싱 Lambda(분할) | 불변. 미사용 `parser_version` 폴더는 이후 90일 삭제 규칙 | [1차] P04 |
| `…/{parser_version}/clauses.json` | 조항 | 파싱 Lambda | Glue(`rqa-load`), Map B(2차) | 불변 | [1차] P04 |
| `…/{parser_version}/report.json` | 품질 보고(조항 수·coverage·표·길이 분포·스키마 결과) | 파싱 Lambda | Glue, 사람, 평가 | 불변 | [1차] P04 |
| `parsed/{source}/{doc_id}/{file_sha}/_ocr/textract.json` | Textract 결과(파일당 1번, 재사용) | 적재 SF(Textract OutputConfig) → 파싱 Lambda가 합침 | 파싱 Lambda | 불변(반출 대상) | [2차] Q06 |
| `staging/parse/run_id={run_id}/` | Map A 결과. 1차 파일은 `results.json`(받은 07 §8-2) | 적재 SF(`rqa-sfn-ingest`) | Glue | 며칠 뒤 삭제(제안: 7일) | [1차] P05 |
| `staging/review/run_id={run_id}/*.jsonl` | 검토함 항목. 파일은 `{doc_id}.jsonl`(받은 07 §2) | 파싱 Lambda(Map A·B) | Glue → `review.item` INSERT | 7일(제안) | [1차] P04·P05 |
| `staging/change/run_id={run_id}/` | Map B 조항 비교 결과 | Map B Lambda(파싱 역할) | Glue abox-load | 7일(제안) | [2차] Q08 |
| `staging/crawl/run_id={run_id}/` | 수집 Map 결과, 대상 목록 `targets.json` | 수집 SF, `rqa-collect-targets` | 수집 finalize Lambda(매니페스트 생성) | 7일(제안) | [1차] P02 |
| `staging/load/run_id={run_id}/summary.json` | Glue 적재 요약 | Glue | 적재 SF(건수 게이트) | 7일(제안) | [1차] P05 |
| `staging/athena/` | Athena 결과 | 수집·적재 SF | — | 7일(제안) | [3차] R03 |
| `curated/kb/{doc_id}/{file_stem}.txt` + `.txt.metadata.json` | KB 입력: 맥락 헤더 + 조각 본문 + 사이드카 | Glue(`rqa-load`, 2차 `curated-build`) — 삭제 포함 | KB 데이터 소스(`rqa-kb-main`) | 무효화 판은 삭제 | [1차] P05 |
| `kg/staging/`, `kg/proposals/` | ABOUT 제안·TBox diff. 어휘 대기열 `kg/staging/vocab_queue.jsonl`(받은 08 §6-2) | Glue kg-propose | 사람·abox-load | 보관 | [2차] Q08·Q10 |
| `kg/presence.json` | 라벨·간선별 행 수(존재표) | Glue(abox-load) | `tbox.py`(빌드 때 복사) | 덮어씀 | [1차] P05 |
| `eval/goldenset/`, `eval/runs/{run_id}/` | 골든셋 사본·평가 결과 파일 | 평가 스크립트(사람 SSO, 2차는 `rqa-ci-github`) | 사람 | 보관 | [1차] P08 |
| `export/` | 반출(Aurora → CSV/Parquet) | 반출 스크립트 | 사람 | 열린 질문 OQ-5 | [2차] Q18 |
| `glue-assets/` | Glue 스크립트·임시 | CDK 배포 | Glue | — | [1차] P05 |
| `upload/` | 웹 업로드 | — | — | — | [3차] R13(이름만) |

파일 이름 규칙:

- `.meta.json` 필드: `url`·`final_url`·`http{status,content_type,etag,last_modified,length}`·`fetched_at`·`run_id`·`trigger`·`collector{stage,version,image}`·`ai_assisted`·`checks`·`version_provisional`·`license`·`attribution`. 받은 06 §7 예에는 `dates{effective_date,date_basis,date_snippet,confidence}`가 더 있다.
- `.metadata.json` 짝: `X.txt`의 짝은 `X.txt.metadata.json`(Bedrock KB S3 데이터 소스 규칙 `{원본 파일 이름}.metadata.json` — 확인 필요).
- `file_stem`: `clause_ver_id`의 `/`를 `_`로 바꾼 값. 조각이면 끝에 `#p{n}`. 나누지 않은 조항은 접미사 없음 + `piece_no=1`(제안). 파일 이름에 못 쓰는 문자(`\ : * ? " < > |`·공백)도 `_`로 바꾼다(받은 07 §11-1 `safe()`).
- 예: `curated/kb/21CFR211/FDA_21CFR211_211.100(a)@2026-03-01.txt`, `curated/kb/MFDS-GMP-REG/MFDS_MFDS-GMP-REG_별표1@2024-08-01#p2.txt`.
- `run_id=` 값: `staging/parse/`·`staging/review/`·`staging/load/`는 적재 실행 ID(`ingest-…`), `staging/crawl/`은 수집 실행 ID(`collect-…`)다(받은 07 §8-1).
- 원문 경로에는 버전을 넣지 않는다(파일 해시 경로). 수집한 원문·파싱 결과·curated는 S3에만 두고 리포에 넣지 않는다(받은 13 §2).

## 3. 레지스트리 `rqa-registry`

받은 03 §2.

- 온디맨드, KMS(`alias/rqa-data`), PITR은 선택(dev 끔, production 켬).
- 테이블 이름 `rqa-registry`는 원문 예시다. CDK가 이름을 고정해 만든다(제안).
- 키: `PK`(문자열) · `SK`(문자열).

### 3.1 항목 종류

| 항목 | PK | SK | 쓰는 주체 | 순서 |
| --- | --- | --- | --- | --- |
| 판(버전) | `DOC#{source}#{doc_id}` | `VER#{version_id}#{content_hash}` | 수집 Lambda(트랜잭션), Glue(판정·`parsed_prefix`), 적재 SF(`ingested_at`·`notified_at`) | [1차] P02 |
| 현행 포인터 | `DOC#{source}#{doc_id}` | `LATEST` | 수집 Lambda(더 새 판일 때만, 조건부), Glue(판 날짜 순 재계산), 무효화 뒤 재계산 | [1차] P02 |
| 문서 상태 | `DOC#{source}#{doc_id}` | `DOC` (제안) | 수집 Lambda(`last_status`·`last_checked_at`) | [1차] (제안) P02 |
| 결과 행 | `DOC#{source}#{doc_id}` | `RES#{run_id}#{site_code}` (제안에서 받은 12 #4로 확정) | 수집 Lambda(무조건 덮어쓰기) | [1차] P02·P03 |
| 실행 요약 | `RUN#{run_id}` | `META` | 수집 finalize Lambda | [1차] P02 |
| 최근 실행 | `RUN` | `LATEST` (속성 `run_id`) | 수집 finalize Lambda | [1차] P02 |
| 적재 잠금 | `LOCK#INGEST` | `LOCK` | 적재 SF(조건부 PutItem·DeleteItem) | [1차] P05 |
| 첨부 | `DOC#{source}#{doc_id}` | `ATT#{기관 파일 ID}` (원문 키 `{doc_id}#{기관 파일 ID}`를 SK로 옮김, 제안) | 수집 Lambda | [2차] Q02 |
| 호스트 상태 | `HOST#{host}` (제안) | `STATE` | 다운로드 Lambda(연속 실패 수) | [2차] Q02 |

- 잠금: 문서별이 아니라 전역 1개(제안). 속성 `run_id`·`expires_at`(epoch 초, 시작값 2시간)·`acquired_at`. 얻는 조건 `attribute_not_exists(PK) OR expires_at < :now`, 푸는 조건 `run_id = :me`(받은 07 §8-2).
- 결과 행: 입력 행마다 1개. 판이 없는 행(`list_page`·`not_a_regulation`·`BLOCKED`·`NOT_FOUND`)도 남기려고 둔다. 같은 규정이 다른 코드로 두 번 들어오면 `RES#`가 두 개 붙는다.
- `sources.yaml`에 문서 행이 없는 입력 행은 `doc_id = site_code`(제안). `site_code`가 행마다 달라 성립한다(받은 12 #4, 13 §3).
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
| `published_at`·`effective_at` | S(ISO 날짜) | `2024-07-15` | [1차] |
| `doc_status` | S | 8절 | [1차] |
| `status` | S | 8절. GSI1 파티션 키 | [1차] |
| `valid_from`·`valid_to` | N(YYYYMMDD) | `20240801` · `99991231` | [1차] |
| `valid_from_basis` | S | `effective`·`issue`·`label` | [1차] |
| `window_state` | S | 8절(6종) | [1차] |
| `url`·`etag`·`last_modified` | S | | [1차] |
| `s3_key`·`meta_key`·`run_id` | S | | [1차] |
| `fetched_at`·`ingested_at`·`notified_at` | S(ISO 시각) | `notified_at`은 [2차] Q09 | [1차] |
| `last_checked_at` | S(ISO 시각) | 수집 주기 | [2차] Q04 |
| `parsed_prefix` | S | `parsed/MFDS/MFDS-GMP-REG/9f2c…/parse-0.4.0+…/` | [1차] |
| `parser_version` | S | (제안: 조회 편의로 둠) | [1차] |
| `reason` | S | 무효화·격리 사유 | [1차] |
| `kind` | S | 8절 | [1차] |
| `trust` | S | 8절 | [1차] |
| `ai_assisted` | BOOL | | [1차] |
| `enacted_date`·`effective_date`·`revised_date` | S(ISO 날짜, 빈 값 허용) | 결과 CSV 재료 | [1차] P03 |
| `date_basis` | S | 8절 | [1차] P03 |
| `date_snippet` | S | 읽은 글(제안: 300자 상한) | [1차] P03 |
| `confidence` | N | `0.95` | [1차] P03 |
| `check_needed` | S | 빈 값 또는 8절 코드. 여러 개일 때는 열린 질문 OQ-4 | [1차] P03 |
| `reason_summary`·`reason_quote` | S | 1차는 빈 값 | [1차 생성/2차 채움] Q01 |
| `reason_verdict` | S | `CORRECT`·`UNSURE`(WRONG은 버림) (제안) | [2차] Q01 |
| `revision_counts` | M | `{substantive: 3, editorial: 1}` (제안) | [2차] Q08 |
| `source_keys` | L | `[site_code…]` | [1차] |

`date_basis`(어디서 읽었나)와 `version_basis`(무슨 날짜인가)는 둘 다 저장한다(받은 06 §9-6).

### 3.3 그 밖 항목 속성

| 항목 | 속성 | 메모 |
| --- | --- | --- |
| `RES#{run_id}#{site_code}` (제안) | `site_code`·`url`·`kind`·`version_name`·`enacted_date`·`effective_date`·`revised_date`·`date_basis`·`date_snippet`·`confidence`·`row_status`·`reason_summary`·`reason_quote`·`source_url`·`check_needed` + `linked_sk`·`res_run_id`·`fetched_at` | 결과 CSV 18칸에서 `is_current`·`ref_*`를 뺀 값. `row_status` = CSV `status` 칸 값(GSI1에 안 들어가게 이름만 다름). `linked_sk` = 그 행이 가리키는 판 SK(없으면 빈 값) |
| `DOC` (제안) | `title`·`kind`·`trust`·`source_keys`·`last_status`·`last_checked_at`·`last_run_id` | |
| `RUN#{run_id}` / `META` | `counts{discovered,new,changed,unchanged,quarantined,blocked,not_found,error}`·`result_code`·`started_at`·`finished_at`·`trigger` | 부분 실패는 `counts.partial = true`(받은 06 §3-2) |
| `RUN` / `LATEST` | `run_id` | 결과 CSV 기본 대상 |
| `LOCK#INGEST` / `LOCK` | `run_id`·`expires_at`·`acquired_at` | |
| `LATEST` | 받은 03에 속성 표 없음. 수집이 읽는 값은 `version_id`·`content_hash`·`etag`·`last_modified`(받은 06 §4-3·§5) | 확인 필요 |

저장하지 않는 값:

- `is_current`: CSV를 만들 때 계산한다. `LATEST`가 가리키는 판이고 `doc_status=final`이며 `valid_to=99991231`이면 `true`(제안).
- `ref_enfc`·`diff_vs_ref`: 저장하지 않는다. 이 리포에서는 CSV에서도 항상 빈 값이다(받은 13 §1).
- 판 항목에도 날짜 칸을 두는 이유: 판 이력 펼침(웹-R7)이 실행과 무관하게 판 단위로 읽는다.

### 3.4 인덱스

| 인덱스 | 키 | 규칙 | 순서 |
| --- | --- | --- | --- |
| GSI1 | 파티션 `status` · 정렬 `fetched_at`(원문) | `VER#` 항목만 `status`를 가진다. 다른 항목은 `last_status`·`row_status` 같은 다른 이름을 써서 빠지게 한다(희소 인덱스, 제안) | [1차] P01 |
| GSI2 (제안) | 파티션 `res_run_id` · 정렬 `site_code` | `RES#` 항목에만 두 속성을 넣는 희소 인덱스. `rows_for_run(run_id)`가 Query 1번으로 끝난다 | [1차] P01 |

### 3.5 쓰기 규칙

받은 03 §2.3, 받은 06 §5-2·§5-3, 받은 07 §8-2·§9.

| 동작 | 방법 | 순서 |
| --- | --- | --- |
| 새 판 + LATEST | `TransactWriteItems` 1건: VER Put(`attribute_not_exists(SK)`) + LATEST Update(`attribute_not_exists(SK) OR version_id < :new`). 같은 트랜잭션에 `RES#`·`DOC` 무조건 덮어쓰기 | [1차] P02 |
| 조건 실패 | 오류 아님 → 중복으로 기록 | [1차] P02 |
| `UNCHANGED` | `url`·`etag`·`last_modified`·`last_checked_at`만 갱신 | [1차] P02 |
| 판 없는 결과(`BLOCKED`·`NOT_FOUND`·`ERROR`·`QUARANTINED`) | `DOC` 항목 `last_status` 갱신 + `RES#` 행만 | [1차] P02 |
| 판 확정 | Glue가 확정 값(`version_id`·`version_basis`·`published_at`·`effective_at`·`doc_status`·`parsed_prefix`)을 기록하고 LATEST를 판 날짜 순으로 다시 계산(들어온 순서 아님) | [1차] P05 |
| 체크포인트 | 적재 끝난 판에 `ingested_at` → 재실행 때 건너뜀. 전용 Lambda 없이 SF SDK 통합(받은 12 #7) | [1차] P05 |
| 판정 확정 | `REVISED`·`EDITORIAL`·`UNCHANGED`를 적재(abox-load)가 기록. 그 전에는 `CHANGED` 그대로 | [2차] Q08 |
| 무효화 | `doc_status=invalid` + `reason`, LATEST 재계산 | 받은 03은 [1차] — 열린 질문 OQ-2 |
| 과거 해시 복귀 | 해시가 다르면 과거 판 중 같은 `content_hash`를 먼저 찾음(Query `begins_with(SK,'VER#')`) | [2차] Q02 |

## 4. Aurora

받은 03 §3.

### 4.1 공통 규칙과 마이그레이션

- PostgreSQL Serverless v2, 최소 0 ACU, Data API만(인프라-R2). 확장 `vector`(pgvector). `aws_s3` 확장은 반출·대량 적재용(2차, 선택).
- 데이터베이스 이름 `rqa`(제안).
- 마이그레이션 파일: `db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql` + 같은 이름 `_rollback.sql`(운영-R16, 번호 칸은 제안). DataStack 커스텀 리소스가 배포 때 번호 순서대로 실행한다.
- 받은 예: `…_0001_schemas.sql`(확장 `vector` + 스키마 `meta`·`kg`·`review`·`app`·`bedrock_integration`·`rqa_test`), `…_0009_grants.sql`(GRANT. 비밀번호는 커스텀 리소스가 시크릿에서 넣고 파일에 값 없음).
- 0001 롤백: `DROP SCHEMA … CASCADE`를 역순으로. `rqa_test`·`bedrock_integration`은 KB 삭제 뒤에만.
- 시험은 `rqa_test` 스키마에서만(운영-R16).
- 날짜 컬럼: 시점 필터에 쓰는 `valid_from`·`valid_to`는 KB와 같은 `int`(YYYYMMDD, 현행 99991231). 표시용 날짜는 `date`(제안).
- 원문에 있는 컬럼은 이름·순서를 그대로 둔다. `(제안)` 컬럼은 원문에 없어 받은 03이 더한 것이다.
- 쓰기는 규칙 ID + upsert(`ON CONFLICT … DO UPDATE`)라 같은 매니페스트로 두 번 돌려도 건수가 같다. `rqa_etl`에는 DELETE가 없다(사라진 행은 닫기만 — 그래프-R7).

### 4.2 테이블

쓰는·읽는 DB 사용자는 5절. DDL 전문은 표의 받은 03 절.

| 테이블 | 핵심 컬럼 | 쓰는 / 읽는 사용자 | 순서 | 전문 |
| --- | --- | --- | --- | --- |
| `meta.clause` | PK `clause_ver_id` · `clause_key`·`doc_id`·`version_id`·`text`·`text_html`·`text_sha`·`valid_from`·`valid_to`(기본 99991231)·`doc_status`·`effective_override`·`file_sha`·`parsed_prefix` + (제안) `source`·`version_label`·`version_basis`·`published_at`·`window_state`·`section_path`·`number`·`lang`·`source_url`·`trust`(기본 `web_official`)·`rules_reviewed`(2차부터 채움)·`run_id`·`updated_at`. 인덱스 `clause_key_idx`(clause_key, valid_from)·`clause_doc_ver_idx`(doc_id, version_id)·`clause_status_idx`(doc_status) | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차] P05 | §3.3 |
| `meta.clause_change` | PK (`clause_key`, `from_ver`, `to_ver`) — 추가는 `from_ver = ''`, 삭제는 `to_ver = ''`(제안) · `change_type`·`match_method`·`match_score`·`change_class`·`summary`·`evidence_from`·`evidence_to`·`model`·`prompt_version`·`confidence`·`run_id` + (제안) `doc_id`·`created_at`. 인덱스 `clause_change_doc_idx`(doc_id, to_ver) | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차 생성/2차 채움] Q08 | §3.4 |
| `kg.node` | PK `id` · `label`·`props`(jsonb)·`valid_from`·`valid_to`·`doc_status`·`in_source`·`first_seen_at`·`last_seen_at`·`run_id`. 인덱스 `node_label_idx`·`node_props_gin` | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차] P05 | §3.5 |
| `kg.edge` | PK `id` · `label`·`src`·`dst`·`props`·`how`·`source`·`confidence`·`evidence`·`draft`·`l3_status`·`valid_from`·`valid_to`·`in_source`·`first_seen_at`·`last_seen_at`·`run_id`. 인덱스 `edge_src_label`·`edge_dst_label` | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차] P05(3종) · [2차] Q08·Q10(나머지) | §3.5 |
| `kg.judgement` | PK (`subject`, `object`, `kind`)(제안: 같은 쌍을 다시 묻지 않음) · `verdict`·`model`·`prompt_version`·`run_id`·`ts` | `rqa_etl` / `rqa_readonly`·`rqa_app` | [1차 생성/2차 채움] Q01·Q10 | §3.5 |
| `review.item` (제안 DDL — 원문은 필드 이름만) | PK `id`(제안, 아래 규칙) · `kind`·`doc_id`·`version_id`·`clause_ver_id`·`reason`·`evidence`·`run_id`·`source_url` + (제안) `confidence`·`impact`·`payload`(jsonb)·`created_at`. 인덱스 `review_item_kind_idx`(kind, created_at DESC) | `rqa_etl` / `rqa_app` | [1차] P05(화면은 [2차] Q15) | §3.6 |
| `review.decision` (제안 테이블) | PK (`item_id`, `ts`) · `item_id` → `review.item(id)` · `decision`·`memo`·`pr_url`·`user_sub`. 웹은 item을 고치지 않고 결정만 쌓는다 | `rqa_app` / `rqa_app`·`rqa_etl` | [1차 생성/2차 채움] Q15 | §3.6 |
| `app.query_log` | PK `id`(제안: `query_id` UUID 그대로) · `ts`·`session_id`·`user_sub`·`q_type`·`tools`·`n_tool_calls`·`n_llm_calls`·`latency_ms`·`tokens`·`cannot_answer`·`cannot_answer_reason`·`citations`·`model_cfg`·`trace_id` + (제안) `question`·`intent`·`answer_basis`·`abort_reason`. 인덱스 `query_log_ts_idx`(ts DESC) | `rqa_logwriter` / `rqa_app` | [1차] P06 | §3.7 |
| `app.eval_run` | PK `run_id` · `ts`·`git_sha`·`profile`·`models`·`prompt_ver` + (제안) `kind`(기본 `qa`)·`parser_version`·`summary` | `rqa_logwriter` / `rqa_app` | [1차] P08 | §3.7 |
| `app.eval_item` | PK (`run_id`, `q_id`)(제안) · `run_id` → `app.eval_run(run_id)` · `q_type`·`expected`·`actual`·`scores`·`router_ok`·`all_agencies_cited`·`passed` | `rqa_logwriter` / `rqa_app` | [1차] P08 | §3.7 |
| `bedrock_integration.bedrock_kb` (테이블 이름 제안) | PK `id`(uuid) · `embedding` vector(1024) · `chunks` · `metadata`(json) · `custom_metadata`(jsonb). 인덱스: HNSW(`embedding vector_cosine_ops`) · GIN(`to_tsvector('simple', chunks)`) · GIN(`custom_metadata`) | `rqa_kb`(KB 서비스) / `rqa_kb` | [1차] P01(생성)·P05(채움) | §3.8 |
| `meta.source_candidate` | 이름만 | — | [3차] R01 | §3.1 |

```text
review.item.id = sha256(kind|target_key|run_id) 앞 16자    (제안: 재실행 멱등)
```

- `bedrock_integration` 컬럼 이름과 KB 필드 매핑(primaryKeyField=`id`, vectorField=`embedding`, textField=`chunks`, metadataField=`metadata`, customMetadataField=`custom_metadata`)은 AWS의 "Aurora를 KB 벡터 저장소로 준비" 문서 예를 따른다(확인 필요: 배포 때 문서와 한 줄씩 대조).
- `kg` [1차]: 노드 `Regulation`·`RegulationVersion`·`Clause`, 간선 `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`(조항 → 조항). 나머지는 [2차]이고 테이블은 그대로라 행만 더한다. 본문(`text`)은 노드에 넣지 않고 `meta.clause`에 둔다(받은 08 §2-1).
- `kg.node.props`·`kg.edge.props`의 키 목록은 `08-graph.md`(받은 08 §2).
- `meta.clause_change`는 1차에 비어 있다. 1차 `revision_chain`은 `kg` SUPERSEDES 사슬과 `text_sha` 비교로 변경 여부만 낸다(제안).
- `meta.clause_change`: 안 바뀐 조항은 저장하지 않고, 번호만 바뀐 건 `renumbered` + `editorial`(받은 07 §16).

### 4.3 `review.item.kind` 값

받은 03 §3.6. 원문 이름이 있는 것은 그대로, 나머지는 제안 이름. 원문 웹 탭의 "kind 11종"과 수집·적재 탭에 흩어진 사유를 이 표로 합친다(제안).

| kind | 뜻 | 이름 | 순서 |
| --- | --- | --- | --- |
| `parse_below` | 파싱 미달(coverage missing>0 등) | 원문 | [1차] |
| `rules_mismatch` | 조항 수 < expected 절반 → baseline 재파싱 | 원문 | [1차] |
| `format_changed` | 앞 판과 형식이 바뀜 | 제안 | [1차] |
| `table_mismatch` | 표 행·열 불일치 | 제안 | [1차] |
| `effective_parse_fail` | 부칙 시행일 해석 실패 | 제안 | [1차] |
| `collection_basis` | 수집일 기준 판 | 제안 | [1차] |
| `tbox_violation` | TBox 게이트 위반(게이트는 1차부터) | 제안 | [1차] |
| `window_conflict` | `window_state=conflict` | 제안 | [1차] (상태 판정은 [2차] Q10) |
| `same_label_changed` | 표기 같고 본문만 바뀜 | 원문 | [2차] Q02 |
| `hub_mapping_missing` | 허브 매칭 0건 | 원문 | [2차] Q02 |
| `ocr_low_conf` | OCR 신뢰도 낮음 | 제안 | [2차] Q06 |
| `guardrails` | G3 탐지 | 제안 | [2차] |
| `about_rejected` | ABOUT 검증 탈락·UNSURE | 제안 | [2차] Q10 |
| `change_low_conf` | Map B 분류 낮은 신뢰도 | 제안 | [2차] Q08 |
| `impact` | 영향도 높음 질문(에이전트 사람 확인) | 원문 | [2차] Q12 |
| `revision` | 개정 판단 확인 | 원문 | [2차] Q12 |

## 5. DB 사용자·시크릿·GRANT

받은 03 §4. 사용자 이름은 제안(`rqa_` + 역할), 시크릿 이름은 원문 그대로. GRANT 문 전문은 받은 03 §4.

| DB 사용자 (제안) | 시크릿 | IAM 역할 | 권한 | 순서 |
| --- | --- | --- | --- | --- |
| `rqa_kb` | `rqa/aurora-kb` | `rqa-kb-main` | `bedrock_integration` 스키마만: USAGE + 모든 테이블 SELECT·INSERT·UPDATE·DELETE | [1차] |
| `rqa_etl` | `rqa/aurora-etl` | `rqa-glue` | `meta.*`·`kg.*` SELECT·INSERT·UPDATE(DELETE 없음) + `review.item` SELECT·INSERT(SELECT는 멱등 확인용, 제안) + `review.decision` SELECT(제안) + `rqa_test` ALL(제안) | [1차] |
| `rqa_app` | `rqa/aurora-app` | `rqa-web-api` | `meta`·`kg`·`app`·`review` SELECT + `review.decision` INSERT | [1차] |
| `rqa_logwriter` | `rqa/aurora-logwriter` | `rqa-qa-runtime`, `rqa-ci-github`(2차) | `app.query_log`·`app.eval_run`·`app.eval_item` INSERT만 | [1차] |
| `rqa_readonly` | `rqa/aurora-readonly` | `rqa-tool-lambda`(2차), 1차는 `rqa-qa-runtime` | `meta`·`kg` SELECT만 | [1차] |

- 마스터: Aurora 관리형 마스터 시크릿. DDL·GRANT 커스텀 리소스만 쓴다(서비스 역할 접근 없음).
- 공통: `REVOKE ALL ON SCHEMA public FROM PUBLIC`.
- 역할마다 `secretsmanager:GetSecretValue`는 Aurora 시크릿 1개만(원문). 1차 예외: `rqa-qa-runtime`이 `logwriter` + `readonly` 2개를 읽는다(받은 12 #13) → [2차] Q13에서 도구 Lambda로 옮기며 `readonly`를 뺀다.
- 새 테이블 기본 권한(`ALTER DEFAULT PRIVILEGES`, 마스터가 만든 테이블 기준): `meta`·`kg`는 SELECT → `rqa_readonly`·`rqa_app`, SELECT·INSERT·UPDATE → `rqa_etl`. `app`은 SELECT → `rqa_app`.
- upsert는 INSERT + UPDATE 권한이면 된다.
- 시크릿 값·비밀번호는 리포에 두지 않는다. `rqa-ci-github`는 OIDC 역할이다(받은 13 §2).

## 6. KB `.metadata.json`

받은 03 §5. 꼴은 `{"metadataAttributes": {…}}`. [1차]는 15필드 + `trust`, [2차]에 2개를 더한다.

| 필드 | 타입 | 값 규칙 | 쓰임 | 순서 |
| --- | --- | --- | --- | --- |
| `agency` | string | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}` = `source`(받은 12 #2) | 필터 | [1차] |
| `doc_type` | string | `regulation`·`guidance`·`guideline`·`annex`…(제안 값 목록, `sources.yaml`과 같게) + `webpage`(받은 06 §1-2 제안) | 필터 | [1차] |
| `doc_id` | string | 레지스트리 `doc_id` | 필터·표시 | [1차] |
| `version` | string | `version_id` | 표시 | [1차] |
| `valid_from`·`valid_to` | number(YYYYMMDD) | 현행 `99991231`, 폐지 = 폐지일 | 시점 필터 | [1차] |
| `doc_status` | string | `final`·`draft`·`withdrawn`(무효화 판은 파일 삭제) | 필터 | [1차] |
| `published_at` | number(YYYYMMDD) | | 표시용(필터 아님) | [1차] |
| `version_basis` | string | `effective`·`issue`·`label`·`collection` | as_of 질의에서 `collection` 제외 | [1차] |
| `window_state` | string | 8절(6종) | as_of 질의는 `closed`·`open`만 | [1차] |
| `language` | string | `ko`·`en` | 필터·측정 | [1차] |
| `clause_key`·`clause_ver_id` | string | 7절 | 묶기·인용 | [1차] |
| `piece_no` | number | 1부터 | 조각 묶기 | [1차] |
| `file_sha` | string | | 원문 추적 | [1차] |
| `trust` | string | `api_official`·`web_official`·`untrusted` | 배지(제안: 도구 반환에 필요) | [1차] (제안) |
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
- 받은 07 §11-4는 2차 추가 필드에 `rules_reviewed`도 적는다 — 열린 질문 OQ-6.

## 7. ID 규칙

받은 03 §6, 받은 08 §1, 받은 07 §4. 모든 문서 공통이고 1차부터 2차와 같다.

| ID | 형식 | 예 | 바뀌는 때 |
| --- | --- | --- | --- |
| `source` | 대문자 코드 | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}` | 안 바뀜 |
| `doc_id` | 영문·숫자·`-`. `@`·공백·`/` 금지 | `MFDS-GMP-REG`, `21CFR211` | 안 바뀜(파일 이름 아님) |
| `site_code` | `PUB-{출처}-{nnn}`(받은 13 §3, D-016) | `PUB-LAW-001`, `PUB-OTH-AU-001` | 안 바뀜. `config/targets_public.csv` 행마다 다름 |
| `version_id` | `YYYY-MM-DD`, 조용한 정정 `.r2` | `2024-08-01`, `2024-08-01.r2` | 판마다. 임시 키(해시)는 영구 저장 금지 |
| `file_sha` | sha256 hex(접두사 없음) | `4be0…` | 파일 바이트가 바뀔 때 |
| `content_hash` | sha256 hex, 출처별 정규화 텍스트 | `41be…` | 정규화 본문이 바뀔 때 |
| `clause_key` | `{source}/{doc_id}/{조항 경로}`. 경로는 원문 표기 꼴(받은 12 #1) | `FDA/21CFR211/211.100(a)`, `MFDS/MFDS-GMP-REG/제12조의2`, `MFDS/MFDS-GMP-REG/부칙/제1조`, `MFDS/MFDS-GMP-REG/별표1` | 안 바뀜 |
| `clause_ver_id` | `{clause_key}@{version_id}` | `FDA/21CFR211/211.100(a)@2026-03-01` | 판마다 |
| `text_sha` | `sha256:` + hex | `sha256:9f2c…` | 본문이 바뀔 때(ID에 넣지 않음) |
| `parser_version` | `parse-{코드}+kordoc-{버전}+rules-{clause_rules 해시 8자}` — 열린 질문 OQ-1 | `parse-0.4.0+kordoc-4.25.0+rules-1a2b3c4d` | 파서·규칙이 바뀔 때 |
| `run_id` | 아래 코드 블록(제안, 원문 예 `collect-2026-12-10`) | `ingest-2026-12-10-2` | 실행마다 |
| 노드 ID | `Agency:{code}` · `Regulation:{doc_id}` · `RegulationVersion:{doc_id}@{version_id}` · `Clause:{clause_ver_id}` · `Topic:{slug}` · `ExternalRef:{sha256(정규화 인용)[:16]}` | `Agency:MFDS`, `Regulation:MFDS-GMP-REG`, `RegulationVersion:21CFR211@2026-03-01`, `Clause:FDA/21CFR211/211.100(a)@2026-03-01`, `Topic:contamination_control` | idRule로만(`kg/ids.py`) |
| 간선 ID | 아래 코드 블록(받은 08 §1 제안 채택) | `E:3fa1…` | 안 바뀜 |
| 조각 파일 | `{clause_ver_id의 / → _}` + `#p{n}`(나눈 경우) | `MFDS_…_별표1@2024-08-01#p2` | — |
| 레지스트리 키 | `DOC#{source}#{doc_id}` / `VER#{version_id}#{content_hash}` · `LATEST` · `DOC` · `RES#{run_id}#{site_code}` / `RUN#{run_id}`·`META` / `LOCK#INGEST`·`LOCK` | 3절 | — |

```text
run_id  = {collect|ingest|eval}-{YYYY-MM-DD}[-{n}]        매니페스트 패턴 ^[a-z]+-\d{4}-\d{2}-\d{2}(-\d+)?$ (받은 04 §1)
간선 ID = E:{sha256(label + "|" + src + "|" + dst + "|" + source)[:32]}    바뀌지 않는 컬럼만(그래프-R7), 접두·길이는 제안
```

- `clause_key` 둘째 마디는 레지스트리 `doc_id`와 같다. 원문 예 `MFDS/GMP고시/제12조의2`의 `GMP고시`는 쓰지 않는다(받은 03 §6, 07 §4).
- 점 문법(`211.100.a`)은 ID가 아니라 검색·평가용 정규화 값(`codes`)에만 쓴다(받은 12 #1).
- 조항 경로 문법(`부칙`·`별표{n}`·`Annex{n}` 마디, 번호 없음 `h.{순번}`, 2차 표 행 `r.{표}.{행}`)과 정규화 규칙은 `07-parse-ingest-kb.md`(받은 07 §4).
- `version_id`는 수집이 임시로 정하고(`version_id_provisional`·`version_basis_provisional`) 적재(Map A)가 본문 날짜로 확정한다(받은 06 §8).
- 수집일 기준 판: `version_id` = 수집일(KST) `YYYY-MM-DD` + `version_basis = collection`. 시점 질의에서 제외한다(받은 12 #19).
- 같은 문서·같은 날짜에 다른 `content_hash`가 오면 `.r2`, `.r3`…. [1차]는 자동으로 붙이고 `check_needed=same_date_review`, [2차] Q02부터는 검토 승인 뒤에만 붙인다(받은 06 §8).
- `content_hash`: 스캔본·텍스트 없음이면 `content_hash = file_sha`, `hash_basis = file`(받은 06 §4-3). 정규화 규칙은 `06-collect-dates.md`.
- `run_id`: 수집 실행 `collect-…` = SF 실행 이름(같은 이름 거부로 겹침 방지). 적재 실행은 `ingest-…`로 따로이고 매니페스트의 수집 `run_id`는 `manifest_run_id`로 들고 다닌다(받은 07 §8-1). Aurora의 `run_id` 컬럼은 마지막으로 쓴 적재 실행이다.
- 노드 ID는 idRule로만 만들고 모델이 ID를 만들지 않는다(그래프-R1). `source`는 간선 ID 해시에 들어가므로 1차·2차에 같은 값을 유지한다(받은 08 §2-2).
- `Agency`·`Topic`·`ExternalRef` 노드는 [2차] Q10.

## 8. 값 목록

받은 문서에 나온 값 그대로다. 여기에 없는 값은 만들지 않는다.

| 이름 | 값 | 쓰는 곳 | 근거 |
| --- | --- | --- | --- |
| `source` · `agency` | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}`. 이 리포 목록의 `{국가}`: `AU`·`CA`·`PH`·`SA`·`MX`·`MY`·`CN`·`ASEAN` | S3 경로, 레지스트리 PK, `clause_key`, KB `agency` | 받은 12 #2, 13 §3 |
| `stratum`(표본 층) | 기관 7개 + 기타 8곳은 `OTHER` 하나 | `sources.yaml`, 표본 | 받은 12 #2 |
| `doc_status` | `draft`·`final`·`superseded`·`withdrawn`·`invalid` | 레지스트리, `meta.clause`, `kg.node`, KB | 받은 03 §2.2 |
| `status`(판 항목) | `NEW`·`UNCHANGED`·`CHANGED`·`REVISED`·`EDITORIAL`·`REVIEW`·`FAILED`·`QUARANTINED`·`WITHDRAWN` (+ 결과 CSV용 `BLOCKED`·`NOT_FOUND`·`ERROR`, 수집-R15) | 판 항목 `status` | 받은 03 §2.2 |
| `row_status`(결과 CSV `status`) | `NEW`·`CHANGED`·`UNCHANGED`·`QUARANTINED`·`BLOCKED`·`NOT_FOUND`·`ERROR` | `RES#` 항목, CSV 12칸 | 받은 04 §5 |
| `version_basis` | `effective`·`issue`·`label`·`collection`(순위 순) | 판 항목, `meta.clause`, KB | 받은 06 §8 |
| `valid_from_basis` | `effective`·`issue`·`label` | 판 항목 | 받은 03 §2.2 |
| `window_state` | `closed`·`open`·`open_no_start`·`draft`·`conflict`·`same_date_review` | 판 항목, `meta.clause`, `kg.node` props, KB | 받은 03 §2.2, 08 §9 |
| `date_basis` | `api_field` → `text_effective` → `page_field` → `text` → `file_name` → `collection`(순위 순) | 판 항목, `RES#`, CSV 8칸 | 받은 06 §9-2 |
| `kind`(문서) | `regulation`·`list_page`·`not_a_regulation`·`version_of` | 판 항목, `DOC`, `RES#`, CSV 3칸 | 받은 03 §2.2 |
| `fetch`(입력 목록) | `api_law`·`api_admrul`·`http`·`hub_match`·`hub_search`·`browser`·`manual` | `config/targets_public.csv` | 받은 13 §3 |
| `trust` | `api_official`·`web_official`·`untrusted` | 판 항목, `DOC`, `meta.clause`, KB | 받은 03 §2.2 |
| `check_needed` | 빈 값 또는 `pattern_missing`·`crawl_suspect`·`collection_only`·`date_conflict`·`same_date_review`·`list_page`·`unsure` | 판 항목, `RES#`, CSV 16칸 | 받은 03 §2.2 |
| `result_code` | `OK`·`COLLECT_FAILED`·`LOAD_HELD`·`LOAD_FAILED`·`LOCKED` | `RUN#{run_id}` / `META` | 받은 03 §2.2(운영-R16) |
| `trigger` | `schedule`·`manual`·`backfill`·`reprocess`·`upload`·`email`. 1차는 `manual`·`backfill`·`reprocess` | 매니페스트, `.meta.json`, `RUN#` | 받은 04 §1 |
| `collector.stage` | `api`·`download`·`manual`·`playwright`(2차)·`harness`(2차) | `.meta.json` | 받은 06 §7 |
| `verdict` · `reason_verdict` | `CORRECT`·`WRONG`·`UNSURE` | `kg.judgement`, 판 항목(WRONG은 버림) | 받은 03 §3.5 |
| `kg.judgement.kind` | `ABOUT`·`REFERENCES`·`reason_summary` 등 | `kg.judgement` | 받은 03 §3.5 |
| `change_type` | `modified`·`added`·`deleted`·`renumbered` | `meta.clause_change` | 받은 03 §3.4 |
| `match_method` | `number`·`similarity`·`llm` | `meta.clause_change` | 받은 03 §3.4 |
| `change_class` | `substantive`·`editorial` | `meta.clause_change`, `revision_counts` | 받은 03 §3.4 |
| `kg.node.label` | `Agency`·`Regulation`·`RegulationVersion`·`Clause`·`Topic`·`ExternalRef` | `kg.node` | 받은 03 §3.5 |
| `kg.edge.label` | `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES` · [2차] `REPLACES`·`ISSUED_BY`·`REFERENCES`·`ABOUT` · [3차] `EQUIVALENT_TO` | `kg.edge` | 받은 08 §5 |
| `how` · 간선 `source` | `rule`·`llm` · `registry`·`clauses`·`cite_patterns`·`llm`(제안 값) | `kg.edge` | 받은 03 §3.5 |
| `l3_status` | `auto_verified` 등 | `kg.edge` | 받은 03 §3.5 |
| `decision` | `approve`·`reject`·`memo` | `review.decision` | 받은 03 §3.6 |
| `impact` | `high`·`medium`(`kind=impact`일 때) | `review.item` | 받은 03 §3.6 |
| `abort_reason` | `time_limit`·`token_budget`·`llm_calls` | `app.query_log` | 받은 03 §3.7 |
| `app.eval_run.kind` · `profile` | `qa`·`dates`·`parse` · `aws`·`hybrid-kb`·`local` | `app.eval_run` | 받은 03 §3.7 |
| `doc_type` · `language` | 6절 | KB, `sources.yaml` | 받은 03 §5 |

값에 딸린 규칙:

- `doc_status`: KB·`meta.clause`·그래프에서는 과거 판도 `final` 그대로 두고 `valid_to`로만 닫는다. `superseded`는 레지스트리 표시용이다(받은 12 #3 — 필터가 `doc_status = final`이라 과거 시점 질의가 막히지 않게).
- `doc_status`: 초안(FDA 초안 가이던스 등)은 `draft`, 폐지는 API 폐지일자로 `withdrawn`, 무효화는 `invalid`(받은 07 §2·§18).
- `status`: `REVISED`·`EDITORIAL`은 적재가 확정한다. 실질 변경 1개 이상 → `REVISED`, 편집만 → `EDITORIAL`, 0개 → `UNCHANGED`(받은 07 §16). 그 전에는 `CHANGED` 그대로.
- `status`: 레지스트리 `FAILED`는 결과 CSV에서 `ERROR`로 대응한다(제안, 받은 06 §5-2).
- `window_state`: [1차]는 4종(`closed`·`open`·`open_no_start`·`draft`), `conflict`·`same_date_review`는 [2차] Q10(받은 07 §10).
- `date_basis`의 `confidence` 시작값(추정): 0.95 · 0.95 · 0.9 · 0.8 · 0.7 · 0.3. `collection`이면 시행일 칸을 비우고 `collection_only`(받은 06 §9-2).
- `kind`·`fetch`·`dup_of`의 입력 목록 값은 초안이다. 실제 응답으로 판정한 값이 다르면 실제 값을 쓰고 `docs/worklog.md`에 남긴다(받은 13 §3).

## 9. 유효 구간 규칙 요약

받은 07 §10, 받은 08 §7·§9. 계산 절차는 `07-parse-ingest-kb.md`, 6종 상태와 어긋남 검사는 `08-graph.md`.

| 항목 | 규칙 |
| --- | --- |
| 구간 | 반열림 `valid_from ≤ as_of < valid_to`. 현행은 `valid_to = 99991231` |
| `valid_from`(판) | 시행일 → 발행일 → 판 날짜(`version_basis=label`). 수집일은 쓰지 않는다. 근거는 `valid_from_basis` |
| `valid_from`(조항) | `effective_override`가 있으면 그 날짜, 아니면 판 값 |
| `valid_to` | 같은 문서의 다음 `final` 판 `valid_from`. 폐지는 폐지일 + `doc_status = withdrawn` |
| 초안 | `doc_status = draft`, 구간 계산에서 뺀다 |
| 정렬 | 판 날짜(`valid_from`) 순, 같은 날짜면 `.rN` 순. 들어온 순서가 아니다 |
| as_of 지정 질의 | `window_state ∈ (closed, open)` + `version_basis ≠ collection`만. `open_no_start`는 오늘 기준 질의에서만 쓴다. `conflict`는 구간을 쓰지 않고 검토 |
| 그날 판 없음 | 가장 가까운 앞 판 + `version_not_found` + 후보 |
| 공통 조건 | 모든 그래프·메타 SQL에 `doc_status = 'final' AND in_source AND valid_from <= :as_of AND valid_to > :as_of`(검색-R6) |
| 사라진 행 | 지우지 않고 `in_source = false` + `valid_to`로 닫는다([2차] Q10) |

`open_no_start` 판의 `valid_from`에 넣을 값은 받은 문서에 없다 — 열린 질문 OQ-7.

## 10. 순서별 한눈에

받은 03 §7, 받은 14 §1. [3차]는 이름만 있다.

| 저장소 | [1차] P00~P08 | [2차] Q01~Q19에 더하는 것 | [3차] R01~R18에 더하는 것 |
| --- | --- | --- | --- |
| S3 | `raw/`·`manifests/`·`parsed/`(blocks·clauses·report)·`staging/`(parse·review·crawl·load)·`curated/kb/`·`kg/presence.json`·`eval/`·`glue-assets/` | `_ocr/`(Q06), `staging/change/`(Q08), `kg/staging/`·`kg/proposals/`(Q08·Q10), `export/`(Q18) | `upload/`(R13), `staging/athena/`(R03), S3 Tables `crawl_history`·`parse_snapshot`(R03) |
| 레지스트리 | `VER`·`LATEST`·`DOC`·`RES`·`RUN`·`LOCK` 항목, 날짜·근거 속성, GSI1·GSI2 | `ATT`·`HOST` 항목(Q02), `reason_summary`·`reason_quote`·`reason_verdict`(Q01), `revision_counts`(Q08), `notified_at`(Q09), `last_checked_at`(Q04) | 호스트 상태의 재시도 시각(R04) |
| Aurora | 모든 테이블 생성. 채움: `meta.clause`, `kg.node`, `kg.edge`(3종), `review.item`, `app.query_log`, `app.eval_run`·`app.eval_item`, `bedrock_kb` | 채움: `meta.clause_change`(Q08), `kg.judgement`(Q01·Q10), `review.decision`(Q15), `kg.edge` 나머지(Q08·Q10) | `meta.source_candidate`(R01), `EQUIVALENT_TO` 간선(R09), 적재 지문 `fingerprint`(R03) |
| KB | 메인 1개, 사이드카 15필드 + `trust` | `codes`·`dup_group`(Q11) | 비교 KB `rqa-kb-compare`(S3 Vectors, R07) |
| Git | `config/sources.yaml`·`config/clause_rules.yaml`·`contracts/`·`kg/ids.py` | `kg/kg_schema.yaml`·`kg/reg_vocab.yaml`·`kg/topics.yaml`·`kg/cite_patterns.yaml`(Q10) | `sources.yaml`의 `discovery` 칸(R01) |

- 1차 쪽 임시 예외는 해당 Q에서 2차 형태로 바꾸고, 바꿀 때 계약은 덧붙이기만 한다(받은 13 §4). 데이터 모델에 걸리는 것: Runtime의 시크릿 2개(받은 12 #13 → Q13), 건수 게이트(받은 12 #6 → Q09. `LOAD_HELD` 값은 1차부터 목록에 있다).
- 받은 03 §7의 "edge 나머지 6종"은 판 → 판 `SUPERSEDES`·`REPLACES`·`ISSUED_BY`·`REFERENCES`·`ABOUT`(2차)와 `EQUIVALENT_TO`(3차)다(받은 08 §5).
- R05(개정 중요도)·R10(되돌리기)·R17(로컬 어댑터 `pgvector`·`minio`)·R18(반출·재현)의 저장 이름은 받은 14에 없다. 그 작업을 시작할 때 덧붙이는 이름으로 정한다.

## 11. 열린 질문

받은 문서끼리 어긋나는데 우선순위로도 정해지지 않거나 답이 없는 것. 이 문서는 정하지 않았다. 정해지면 D-번호로 기록하고 본문을 고친다.

| # | 질문 | 어긋난 곳 | 필요한 때 |
| --- | --- | --- | --- |
| OQ-1 | `parser_version` 꼴. S3 불변 경로에 들어가므로 먼저 정해야 한다 | 받은 03 §6: `parse-{코드}+kordoc-{버전}+rules-{h8}` / 받은 07 §7: `+pdfplumber-{v}` 포함, 2차에 `+textractor-{v}` 추가, `h8`은 `clause_rules.yaml` + 출처 `parse` 블록 해시. 우선순위로는 03이지만 07·02가 pdfplumber 포함을 전제로 한다 | P04 전 |
| OQ-2 | 무효화(레지스트리 `invalid`·LATEST 재계산·curated 삭제)를 어느 작업에서 만드나 | 받은 03 §2.3·01 F4-06은 [1차] / 브리프 §3·받은 07 §18·P05·P10 Q09는 2차 | P05 전 |
| OQ-3 | "판 표기 같고 본문만 바뀜"의 새 본문을 둘 곳 | 받은 06 §15는 `review/`에 보관 / 받은 03 §1 접두사 목록에 `review/` 없음 | Q02 전 |
| OQ-4 | `check_needed` 코드가 여러 개일 때 표현 | 받은 03 §2.2 타입 S·받은 04 §5 enum 단일 값 / 받은 06 §9-6 목록 저장·§10-1 `;`로 잇기(제안) | P03 전 |
| OQ-5 | `export/` 수명 주기 | 받은 03 §1은 행사 날짜 뒤 삭제. 이 리포는 날짜가 없어 기준이 없다 | Q18 |
| OQ-6 | KB 사이드카 2차 추가 필드에 `rules_reviewed`를 넣나 | 받은 03 §5·01 §3은 `codes`·`dup_group`만 / 받은 07 §11-4는 `rules_reviewed`도 | Q06·Q11 |
| OQ-7 | `open_no_start` 판의 `valid_from` 값 | 받은 03 §3.3은 `NOT NULL` / 받은 07 §10은 수집일을 쓰지 않음 / 받은 08 §9는 오늘 기준 질의에서 유효 | P05 전 |
| OQ-8 | `review.item`의 `impact`·`revision` 항목을 누가 INSERT하나 | 받은 09의 2차 `review` 노드(에이전트)가 등록 / 받은 03 §3.1·§4는 `review.item` 쓰기를 `rqa_etl`에만 주고 Runtime은 `rqa_logwriter`(`app` INSERT만) | Q12 전 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 기준 목록 코드 | `REF…` 꼴 | `PUB-{출처}-{nnn}` | 받은 13 §3, D-016 |
| `ref_enfc`·`diff_vs_ref` | 받은 03 §2.2: 평가 스크립트가 로컬에서 CSV에 붙임 | 항상 빈 값, 저장 안 함 | 받은 13 §1, D-016 |
| 입력 CSV | `1차 수집 대상.csv` | `config/targets_public.csv`·`config/s1_sample.csv` | 받은 13 §3 |
| 날짜 표기 | "12/7 확인", "12/11 반출 대상", "12/11 뒤 삭제", 마이그레이션 예 파일 이름의 날짜 | "해당 작업 단계에서 확인", 날짜는 뺌(`export/`는 OQ-5) | 받은 13 §1, `AGENTS.md` 4절 |
| 3차 표기 | "3차(이름만)" | R번호를 붙임 | 받은 14 §1 |
| 매니페스트 쓰는 주체 | 받은 03 §1: 수집 SF(`rqa-sfn-collect`) | 수집 finalize Lambda | 받은 12 #8 |
| `RES#` 키의 "(제안)" | 받은 03 §2.1 제안 | 확정으로 적음 | 받은 12 #4 |
| KB `agency` 값 | 받은 03 §5 (확인 필요) | 받은 12 #2 목록 | 받은 12 #2 |
| 검토 kind 이름 | 받은 07 §14 `ocr_confidence` | `ocr_low_conf` | 받은 03 §3.6이 정본(받은 07 §6) |
| curated 예의 문서 칸 | 받은 03 §1 예 `MFDS_GMP고시_별표1…` | `MFDS_MFDS-GMP-REG_별표1…`(받은 07 §11-1) | 둘째 마디 = `doc_id`(받은 12 #1) |
| `doc_id` 허용 문자 | 받은 06 §1-2 정규식은 `.`·`_`도 허용 | 받은 03 §6(영문·숫자·`-`) | 우선순위 03 → 06. P02에서 스키마로 맞춤 |
| 문서·산출물 위치 | `docs/design/`, `aidlc-docs/` | `docs/inputs/design/`, `aidlc/` | `docs/inputs/README.md` 2절 |
| 보강 제안(결정 필요) | `LATEST` 항목 속성 표 없음 | 바꾸지 않음. 표를 두자는 의견 | 수집이 `etag`·`last_modified`·`content_hash`·`version_id`를 `LATEST`에서 읽는다 |
| 보강 제안(결정 필요) | LATEST 조건 `version_id < :new`(문자열 비교) | 바꾸지 않음. 비교용 속성을 두자는 의견 | `.r10`이 `.r2`보다 앞으로 정렬된다 |
| 보강 제안(결정 필요) | `date_snippet` 상한: 받은 03 300자(저장) · 받은 06 §9-1 200자(모듈 반환) | 받은 03 그대로. 하나로 맞추자는 의견 | 두 값이 달라도 동작하지만 테스트 기준이 둘이 된다 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 사이드카 파일 이름 `X.txt.metadata.json` | P05 | Bedrock KB 문서 대조 + 표본 1건 수집 통계 |
| `bedrock_integration` 컬럼 이름·KB 필드 매핑 속성 이름 | P01·P05 | AWS "Aurora를 KB 벡터 저장소로 준비" 문서와 한 줄씩 대조 |
| KB 숫자 필터 + HYBRID 동시 동작 | P05·P06 | Retrieve 1회. 안 되면 도구 후처리 |
| `(제안)` 항목 전부(추가 컬럼, `RES#`·`DOC` 항목, GSI2, DB 사용자 이름, `ATT`·`HOST` 키) | P01·P02·Q02 | 구현 PR에서 확정하고 바뀌면 이 문서를 고침 |
| `LATEST` 항목 속성 목록 | P02 | 받은 06 §4-3·§5가 읽는 값으로 표를 만들어 3.3절에 반영 |
| 수명 주기 일수(7일·30일·90일)와 PITR | P01 | CDK context 값으로 두고 `13-infra-security-ops.md`와 맞춤 |
| `status` 값 `REVIEW`를 쓰는 조건 | P02·Q08 | 받은 03·06·07에 조건 설명이 없음. 쓰는 곳이 생기면 8절에 적음 |
| `kg/presence.json`의 `run_id`(받은 08 §10-1 예는 `collect-…`, 쓰는 주체는 적재) | P05 | 적재 실행 ID로 쓰는지 정하고 `08-graph.md`와 맞춤 |
| `Clause` 노드 `props.title`의 원천(받은 07 §5-1은 조항 제목을 `section_path` 마지막 마디에 둠) | P05 | `glue/abox_load.py` 빌더 테스트로 고정 |
| `guardrails`(G3) 검토 항목을 만드는 작업 ID | Q06~Q14 | `14-delivery-plan.md`에서 정함 |
| 이 리포 목록의 `source` 건수·코드가 값 목록과 같은지 | P02 | `config/targets_public.csv` 247행을 `sources.yaml` 스키마로 검사 |

## 수용 기준

[1차]

- [ ] (P00·P02) 경로·키 생성 함수의 단위 테스트가 2절·3절·7절의 예를 글자 그대로 재현한다.
- [ ] (P01) `cdk synth` 결과에 버킷 이름 규칙 `rqa-data-{account}`, 테이블 `rqa-registry`(PK·SK, GSI1·GSI2), 시크릿 `rqa/aurora-kb`·`-etl`·`-app`·`-logwriter`·`-readonly`가 있고 실제 계정 ID·리소스 이름이 커밋에 없다.
- [ ] (P01) `db/migrations/`에 스키마 6개와 4.2절의 [1차]·[1차 생성/2차 채움] 테이블이 전부 있고 `_rollback.sql` 짝이 있다. 컬럼 이름이 받은 03 §3과 같다(대조 테스트).
- [ ] (P01) GRANT가 5절과 같다: `rqa_etl`에 DELETE 없음, `rqa_logwriter`는 INSERT만, `rqa_readonly`는 `meta`·`kg` SELECT만.
- [ ] (P02) 같은 입력으로 수집을 두 번 돌려도 `VER#` 항목 수가 그대로이고 입력 행마다 `RES#{run_id}#{site_code}`가 있다. GSI1에는 `VER#` 항목만 들어간다(mock 테스트).
- [ ] (P03) 레지스트리·결과 CSV 어디에도 `ref_enfc`·`diff_vs_ref` 값이 없다.
- [ ] (P05) 사이드카가 15필드 + `trust`이고 `valid_from`·`valid_to`·`published_at`이 `YYYYMMDD` 정수다. 과거 판의 `doc_status`가 `final`이다.
- [ ] (P05) 같은 문서 판 구간이 겹치지 않고 현행(`valid_to = 99991231`)이 문서마다 1개다.
- [ ] (P05) 노드·간선 ID가 7절 규칙으로 다시 만든 값과 모두 같다.

[2차]

- [ ] (Q01~Q19) 테이블·컬럼·키·필드를 고치지 않고 행·값·항목·필드만 더했다(마이그레이션은 추가만).
- [ ] (Q08) `meta.clause_change`가 PK (`clause_key`, `from_ver`, `to_ver`)로 upsert되고 판 판정이 레지스트리 `status`에 있다.
- [ ] (Q11) `codes`·`dup_group`를 더한 뒤에도 15필드 + `trust`가 그대로다.
- [ ] (Q13) `rqa-qa-runtime`이 `rqa/aurora-readonly`를 읽지 않는다.

[3차]

- [ ] (R01·R03·R07·R13) 새 테이블·접두사·KB를 10절의 이름으로 더했고 기존 계약을 바꾸지 않았다.

공통

- [ ] 열린 질문(11절)이 정해지면 D-번호로 기록하고 이 문서의 해당 줄을 고쳤다.
