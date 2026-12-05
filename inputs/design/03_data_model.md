# 03 데이터 모델

> 목적: 저장소(S3·DynamoDB·Aurora·KB)마다 무엇을, 어떤 키·컬럼으로, 누가 쓰고 읽는지 한 곳에 정한다. Claude Code는 이 문서로 DDL·DynamoDB 접근 코드·사이드카 생성 코드를 만든다.

| 이 문서로 정하는 것 | 정하지 않는 것 |
|---|---|
| S3 접두사 전체, 레지스트리 키·항목 종류·속성, Aurora 스키마별 DDL 초안, DB 사용자 5개와 GRANT, KB `.metadata.json` 필드, ID 규칙, 각 항목의 1차/2차 | JSON 계약 본문(→ `04_contracts.md`), 파싱 규칙·분할 규칙(→ `07_parse_ingest.md`), 그래프 TBox·간선 생성 규칙(→ `08_graph.md`), 도구 SQL(→ `09_tools_agent.md`), 리소스 생성 코드(→ `05_iac_cdk.md`) |

관련 결정: 수집-R2·R5·R6·R8·R13·R15 · 적재-R7·R11·R12·R13·R15·R17·R19 · 그래프-R4·R5·R6·R7 · 검색-R2·R6 · 권한-R4 · 운영-R10·R16 · 인프라-R2

표기: `[1차]` 1차에 만들고 쓴다 · `[1차 생성/2차 채움]` 테이블·필드는 1차에 만들지만 값은 2차부터 · `[2차]` 2차에 더한다 · `(제안)` 원문에 없어 이 문서가 정함 · `(확인 필요)` 배포·리허설 때 확인.

---

## 0. 저장소별 역할 (결론)

| 저장소 | 담는 것 | 왜 여기 | 단계 |
|---|---|---|---|
| S3 `rqa-data-{account}` | 원문·파싱 결과(불변)·KB 입력·매니페스트·중간 산출물 | 파일·불변 경로·계보 | [1차] |
| DynamoDB 레지스트리 `rqa-registry` | 문서·판 상태, 현행 포인터, 적재 잠금, 날짜·근거(결과 CSV 원천) | Aurora가 0 ACU여도 바로 읽고 씀(수집-R2) | [1차] |
| Aurora PostgreSQL Serverless v2 `rqa-aurora` | 조항 원문(`meta`), 그래프 ABOX(`kg`), 검토함(`review`), 질의·평가 기록(`app`), KB 벡터(`bedrock_integration`) | 조인·필터·pgvector HYBRID 한 곳(인프라-R2·운영-R10) | [1차] |
| Bedrock KB 메인 | 조각 임베딩(Titan V2 1024차원, 청킹 NONE, HYBRID) | 관리형 RAG(검색-R2) | [1차] |
| Git(`kg/`·`config/`·`contracts/`) | TBox·어휘·주제·인용 규칙, sources.yaml, 계약 스키마 | 정본은 파일(그래프-R1) | [1차] |
| S3 Tables `crawl_history`·`parse_snapshot` | 실행 이력 레이크 | 3차(브리프 범위)로 이동. 이름만 | 3차 |
| S3 Vectors 비교 KB | 비교 KB | 3차. 이름만 | 3차 |

---

## 1. S3 접두사 (`rqa-data-{account}`, 버킷 하나)

버킷: 퍼블릭 차단, TLS 강제, 기본 SSE-KMS(`alias/rqa-data`) + Bucket Key, 버전 관리 켬 + 이전 버전 7일 만료(원문). 접두사로 단계를 나눈다.

| 접두사 | 내용 | 쓰는 주체(역할) | 읽는 주체 | 수명 주기 | 단계 |
|---|---|---|---|---|---|
| `raw/{source}/{doc_id}/{file_sha}.{ext}` | 원문(덮어쓰기 없음) | 수집 Lambda(`rqa-collect-lambda`) | 파싱 Lambda, 적재 SF(Textract 입력, 2차) | 30일 후 Intelligent-Tiering(원문) | [1차] |
| `raw/{source}/{doc_id}/{file_sha}.meta.json` | 메타 사이드카: url·final_url·http{status,content_type,etag,last_modified,length}·fetched_at·run_id·trigger·collector{stage,version,image}·ai_assisted·checks·version_provisional·license·attribution | 수집 Lambda | 파싱 Lambda, web-api(출처 링크) | 원문과 같음 | [1차] |
| `raw/_quarantine/{run_id}/…` | 격리 파일 + 이유 | 수집 Lambda | 사람 | 30일 뒤 삭제 | [1차] |
| `raw/{source}/{doc_id}/manual/…` | 브라우저가 필요한 사이트에서 손으로 받은 파일(제안: 파일명은 `{file_sha}.{ext}`로 맞춰 일반 경로에 두고 `.meta.json`에 `collector.stage=manual`만 표시. 이 하위 폴더는 쓰지 않는다) | 사람(CLI) | 수집 SF 해시 단계 | — | [1차] (제안) |
| `manifests/{run_id}.json` | 수집 → 적재 매니페스트(지우지 않음) | 수집 SF(`rqa-sfn-collect`), 사람(재처리·무효화) | 매니페스트 검사 Lambda, 적재 SF | 보관 | [1차] |
| `manifests/input/{파일명}.csv` | 입력 CSV(`1차 수집 대상.csv`, `config/s1_sample.csv` 사본) | 사람(CLI) | 수집 SF ① 대상 목록 | 보관 | [1차] |
| `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/blocks.json` | 공통 블록 | 파싱 Lambda(`rqa-parse-lambda`) | 파싱 Lambda(분할) | 불변. 미사용 parser_version 폴더는 이후 90일 삭제 규칙 | [1차] |
| `…/{parser_version}/clauses.json` | 조항 | 파싱 Lambda | Glue(`rqa-load`), Map B(2차) | 불변 | [1차] |
| `…/{parser_version}/report.json` | 품질 보고(조항 수·coverage·표·길이 분포·스키마 결과) | 파싱 Lambda | Glue, 사람, 평가 | 불변 | [1차] |
| `parsed/{source}/{doc_id}/{file_sha}/_ocr/textract.json` | Textract 결과(파일당 1번, 재사용) | 적재 SF(Textract OutputConfig) → 파싱 Lambda가 합침 | 파싱 Lambda | 불변(12/11 반출 대상) | [2차] |
| `staging/parse/run_id={run_id}/` | Map A ResultWriter 결과 | 적재 SF(`rqa-sfn-ingest`) | Glue | 며칠 뒤 삭제(제안: 7일) | [1차] |
| `staging/review/run_id={run_id}/*.jsonl` | 검토함 항목(Map A·B Lambda가 남김) | 파싱 Lambda(Map A·B) | Glue → `review.item` INSERT | 7일(제안) | [1차] |
| `staging/change/run_id={run_id}/` | Map B 조항 비교 결과 | Map B Lambda(파싱 역할) | Glue abox-load | 7일(제안) | [2차] |
| `staging/crawl/run_id={run_id}/` | 수집 Map ResultWriter 결과, 대상 목록 `targets.json`(06 문서) | 수집 SF, `rqa-collect-targets` | 수집 finalize Lambda(매니페스트 생성) | 7일(제안) | [1차] |
| `staging/load/run_id={run_id}/summary.json` | Glue 적재 요약(07 문서) | Glue | 적재 SF(건수 게이트) | 7일(제안) | [1차] |
| `staging/athena/` | Athena 결과 | 수집·적재 SF | — | 7일(제안) | 3차(S3 Tables와 함께) |
| `curated/kb/{doc_id}/{file_stem}.txt` + `.txt.metadata.json` | KB 입력: 맥락 헤더 + 조각 본문 + 사이드카 | Glue(`rqa-load`, 2차 `curated-build`) — 삭제 포함 | KB 데이터 소스(`rqa-kb-main`) | 무효화 판은 삭제 | [1차] |
| `kg/staging/`, `kg/proposals/` | ABOUT 제안·TBox diff | Glue kg-propose | 사람·abox-load | 보관 | [2차] |
| `kg/presence.json` | 라벨·간선별 행 수(존재표) | Glue(abox-load) | `tbox.py`(빌드 때 복사) | 덮어씀 | [1차] |
| `eval/goldenset/`, `eval/runs/{run_id}/` | 골든셋 사본·평가 결과 파일 | 평가 스크립트(사람 SSO, 2차는 `rqa-ci-github`) | 사람 | 보관 | [1차] |
| `export/` | 반출(Aurora → CSV/Parquet) | 반출 스크립트 | 사람 | 12/11 뒤 삭제 | [2차] |
| `glue-assets/` | Glue 스크립트·임시 | CDK 배포 | Glue | — | [1차] |
| `upload/` | 웹 업로드 | — | — | — | 3차·추가 실습(이름만) |

`.metadata.json` 파일 이름: 원문 예는 "같은 이름 + `.metadata.json`"(예 `…@2026-03-01.txt`의 짝). Bedrock KB S3 데이터 소스 규칙은 `{원본 파일 이름}.metadata.json`이다 → `X.txt`의 짝은 `X.txt.metadata.json` (확인 필요: KB 문서 대조).

`file_stem` 규칙(원문 예 기준): `clause_ver_id`의 `/`를 `_`로 바꾼 값. 조각이면 끝에 `#p{n}`. 예 `curated/kb/21CFR211/FDA_21CFR211_211.100(a)@2026-03-01.txt`, `curated/kb/…/MFDS_GMP고시_별표1@2024-08-01#p2.txt`. 나누지 않은 조항은 접미사 없음 + `piece_no=1` (제안: 원문 예가 이렇게 섞여 있어 규칙으로 정함).

---

## 2. DynamoDB 문서 레지스트리 (`rqa-registry`)

- 온디맨드, KMS(`alias/rqa-data`), PITR은 선택(dev 끔, production 켬 — 05 문서).
- 테이블 이름 `rqa-registry`는 원문 예시다. CDK가 이름을 고정해 만든다(제안).
- 키: `PK`(문자열) · `SK`(문자열). GSI1: 파티션 `status`, 정렬 `fetched_at`(원문). `VER#` 항목만 `status`를 갖고 LATEST·DOC·RES·RUN·LOCK 항목은 `status` 대신 다른 이름(`last_status` 등)을 써서 GSI1에서 빠지게 한다(희소 인덱스, 제안).

### 2.1 항목 종류

| 항목 | PK | SK | 쓰는 주체 | 단계 |
|---|---|---|---|---|
| 판(버전) | `DOC#{source}#{doc_id}` | `VER#{version_id}#{content_hash}` | 수집 Lambda(트랜잭션), Glue(판정·parsed_prefix), 적재 SF(ingested_at·notified_at) | [1차] |
| 현행 포인터 | `DOC#{source}#{doc_id}` | `LATEST` | 수집 Lambda(더 새 판일 때만, 조건부), Glue(판 날짜 순 재계산), 무효화 뒤 재계산 | [1차] |
| 문서 상태 | `DOC#{source}#{doc_id}` | `DOC` (제안) | 수집 Lambda(`last_status`·`last_checked_at`, 06 문서 "문서 항목") | [1차] (제안) |
| 결과 행 | `DOC#{source}#{doc_id}` | `RES#{run_id}#{site_code}` (제안, 06 문서 `RES#{run_id}`에 site_code를 더함) | 수집 Lambda(무조건 덮어쓰기) | [1차] |
| 실행 요약 | `RUN#{run_id}` | `META` | 수집 finalize Lambda(counts·result_code·finished_at, 06 문서 제안 채택) | [1차] |
| 최근 실행 | `RUN` | `LATEST` (속성 `run_id`) | 수집 finalize Lambda | [1차] |
| 적재 잠금 | `LOCK#INGEST` | `LOCK` | 적재 SF(조건부 PutItem·DeleteItem, 07 문서와 같음) | [1차] |
| 첨부 | `DOC#{source}#{doc_id}` | `ATT#{기관 파일 ID}` (원문 키 `{doc_id}#{기관 파일 ID}`를 SK로 옮김, 제안) | 수집 Lambda | [2차] |
| 호스트 상태 | `HOST#{host}` (제안) | `STATE` | 다운로드 Lambda(연속 실패 수) | [2차] |

- 잠금: 원문은 SK `LOCK`만 정했다. 적재는 실행 단위로 겹치면 안 되므로(KB 수집은 데이터 소스당 1개) 문서별이 아니라 전역 1개 `PK=LOCK#INGEST, SK=LOCK`로 둔다(제안, 07 문서와 같음). 속성 `run_id`·`expires_at`(epoch 초, 시작값 2시간)·`acquired_at`. 조건 `attribute_not_exists(PK) OR expires_at < :now`.
- 결과 행: 결과 CSV는 "입력 행마다" 나와야 하는데 `list_page`·`not_a_regulation`·`BLOCKED`·`NOT_FOUND` 행은 판이 없다. 그래서 실행·입력 행 단위 항목을 둔다. 같은 규정이 다른 코드로 두 번 들어오면(그래프-R4 `source_keys[]`) `RES#` 두 개가 붙는다 — 그래서 SK에 `site_code`를 넣는다. sources.yaml에 문서 행이 없는 입력 행은 `doc_id = site_code`로 둔다(제안).
- 판 SK 고정: `VER#…`의 `version_id`는 수집 때 임시값이다. 적재가 확정해 바뀌어도 SK는 다시 쓰지 않고 `version_id` 속성만 고친다(06 문서 제안 채택). 판 순서는 SK가 아니라 `valid_from`·`version_id` 속성으로 정렬한다.
- GSI2 (제안): 파티션 `res_run_id`, 정렬 `site_code` — `RES#` 항목에만 두 속성을 넣는 희소 인덱스. `rows_for_run(run_id)`(06 문서)가 Query 1번으로 끝난다.

### 2.2 판 항목 속성 (`SK = VER#…`)

| 속성 | 타입 | 예 | 출처 | 단계 |
|---|---|---|---|---|
| `PK`·`SK` | S | `DOC#MFDS#MFDS-GMP-REG` · `VER#2024-08-01#41be…` | 원문 | [1차] |
| `source`·`doc_id` | S | `MFDS` · `MFDS-GMP-REG` | 원문(매니페스트) | [1차] |
| `file_sha`·`content_hash` | S | `9f2c…` · `41be…` | 원문 | [1차] |
| `version_id`·`version_basis`·`version_label` | S | `2024-08-01` · `effective` · `제2024-30호` | 원문 | [1차] |
| `published_at`·`effective_at` | S(ISO 날짜) | `2024-07-15` | 원문 | [1차] |
| `doc_status` | S | `draft`·`final`·`superseded`·`withdrawn`·`invalid` | 원문 | [1차] |
| `status` | S | `NEW`·`UNCHANGED`·`CHANGED`·`REVISED`·`EDITORIAL`·`REVIEW`·`FAILED`·`QUARANTINED`·`WITHDRAWN` (+ 결과 CSV용 `BLOCKED`·`NOT_FOUND`·`ERROR`, 수집-R15) | 원문 | [1차] |
| `valid_from`·`valid_to` | N(YYYYMMDD) | `20240801` · `99991231` | 원문(수집-R5 "함께 저장") | [1차] |
| `valid_from_basis` | S | `effective`·`issue`·`label` | 그래프-R5 | [1차] |
| `window_state` | S | `closed`·`open`·`open_no_start`·`draft`·`conflict`·`same_date_review` | 그래프-R5 | [1차] |
| `url`·`etag`·`last_modified` | S | | 원문 | [1차] |
| `s3_key`·`meta_key`·`run_id` | S | | 원문 | [1차] |
| `fetched_at`·`ingested_at`·`notified_at` | S(ISO 시각) | | 원문 | [1차] (notified_at은 [2차]) |
| `last_checked_at` | S(ISO 시각) | | 원문(수집 주기) | [2차] |
| `parsed_prefix` | S | `parsed/MFDS/MFDS-GMP-REG/9f2c…/parse-0.4.0+…/` | 원문(적재-R12) | [1차] |
| `parser_version` | S | | (제안: parsed_prefix에서 뽑아도 되지만 조회 편의로 둠) | [1차] |
| `reason` | S | 무효화·격리 사유 | 원문(적재-R17) | [1차] |
| `kind` | S | `regulation`·`list_page`·`not_a_regulation`·`version_of` | 원문(수집-R15) | [1차] |
| `trust` | S | `api_official`·`web_official`·`untrusted` | 원문(적재-R16, sources.yaml) | [1차] |
| `ai_assisted` | BOOL | | 원문 | [1차] |
| `enacted_date`·`effective_date`·`revised_date` | S(ISO 날짜, 빈 값 허용) | | 결과 CSV(수집-R15) | [1차] |
| `date_basis` | S | `api_field`·`text_effective`·`page_field`·`text`·`file_name`·`collection` | 수집-R13 | [1차] |
| `date_snippet` | S | 읽은 글(제안: 300자 상한) | 수집-R15 | [1차] |
| `confidence` | N | 0.95 | 수집-R13 | [1차] |
| `check_needed` | S | 빈 값 또는 `pattern_missing`·`crawl_suspect`·`collection_only`·`date_conflict`·`same_date_review`·`list_page`·`unsure` | 수집-R15 | [1차] |
| `reason_summary`·`reason_quote` | S | | 수집-R15 | [1차 생성/2차 채움] (1차는 빈 값) |
| `reason_verdict` | S | `CORRECT`·`UNSURE` (WRONG은 버림) | (제안: 검증 결과 보관) | [2차] |
| `revision_counts` | M | `{substantive: 3, editorial: 1}` | (제안: get_revision_history용 집계) | [2차] |
| `source_keys` | L | `[site_code…]` | 그래프-R4 | [1차] |

`RES#{run_id}#{site_code}` 항목 속성(제안): 결과 CSV 18칸 중 `is_current`·`ref_*`를 뺀 값을 그대로(`site_code`·`url`·`kind`·`version_name`·`enacted_date`·`effective_date`·`revised_date`·`date_basis`·`date_snippet`·`confidence`·`row_status`(CSV `status` 칸 값. GSI1에 안 들어가게 이름만 다름)·`reason_summary`·`reason_quote`·`source_url`·`check_needed`) + `linked_sk`(그 행이 가리키는 판 SK, 없으면 빈 값) · `res_run_id` · `fetched_at`. 판 항목에도 같은 날짜 칸을 두는 이유는 판 이력 펼침(웹-R7)이 실행과 무관하게 판 단위로 읽기 때문이다.

`DOC` 항목 속성(제안): `title`·`kind`·`trust`·`source_keys`·`last_status`·`last_checked_at`·`last_run_id`.

`RUN#{run_id}/META` 속성: `counts{discovered,new,changed,unchanged,quarantined,blocked,not_found,error}`·`result_code`(`OK`·`COLLECT_FAILED`·`LOAD_HELD`·`LOAD_FAILED`·`LOCKED`, 운영-R16)·`started_at`·`finished_at`·`trigger`.

`is_current`는 저장하지 않는다. CSV를 만들 때 `LATEST`가 가리키는 판이고 `doc_status=final`이며 `valid_to=99991231`이면 `true`(제안, 적재-R11 "is_current 대신 valid_from·valid_to·doc_status").

`doc_status`의 `superseded`는 레지스트리 표시용이다. `meta.clause`·`kg.node`·KB 사이드카의 과거 판은 `final` 그대로 두고 `valid_to`로만 닫는다(07 문서 제안 채택 — 필터가 `doc_status = final`이라 과거 시점 질의가 막히지 않게).

`ref_enfc`·`diff_vs_ref`는 레지스트리에 저장하지 않는다. 비공개 데이터라 평가 스크립트가 로컬에서 CSV에 붙인다(제안, 수집-R15 "평가 때만 읽어요").

### 2.3 쓰기 규칙

| 동작 | 방법 | 단계 |
|---|---|---|
| 새 판 + LATEST | `TransactWriteItems` 1건: VER Put(`attribute_not_exists(SK)`) + LATEST Update(`attribute_not_exists(SK) OR version_id < :new`) | [1차] |
| 조건 실패 | 오류 아님 → 중복으로 기록 | [1차] |
| 체크포인트 | 적재 끝난 판에 `ingested_at` → 재실행 때 건너뜀 | [1차] |
| 무효화 | `doc_status=invalid` + `reason`, LATEST 재계산 | [1차] |
| 과거 해시 복귀 | 해시가 다르면 과거 판 중 같은 `content_hash`를 먼저 찾음(Query `begins_with(SK,'VER#')`) | [2차] |

---

## 3. Aurora 스키마와 DDL 초안

- PostgreSQL Serverless v2, 최소 0 ACU, Data API만(인프라-R2). 확장: `vector`(pgvector). `aws_s3` 확장은 반출·대량 적재용(2차, 선택).
- 데이터베이스 이름 `rqa`(제안). 마이그레이션 파일: `db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql` + 같은 이름 `_rollback.sql`(운영-R16, 번호 칸은 제안). DataStack 커스텀 리소스가 배포 때 번호 순서대로 실행한다(05 문서).
- 시험은 `rqa_test` 스키마에서만(운영-R16).
- 날짜 컬럼 규칙: 시점 필터에 쓰는 `valid_from`·`valid_to`는 KB와 같은 `int`(YYYYMMDD, 현행 99991231). 표시용 날짜는 `date`(제안).
- 원문에 있는 컬럼은 이름·순서를 그대로 둔다. `-- 제안`이 붙은 컬럼은 원문에 없어 이 문서가 더했다.

### 3.1 스키마 목록

| 스키마 | 테이블 | 쓰는 DB 사용자 | 읽는 DB 사용자 | 단계 |
|---|---|---|---|---|
| `meta` | `clause` | `rqa_etl` | `rqa_readonly`, `rqa_app` | [1차] |
| `meta` | `clause_change` | `rqa_etl` | `rqa_readonly`, `rqa_app` | [1차 생성/2차 채움] |
| `kg` | `node`, `edge` | `rqa_etl` | `rqa_readonly`, `rqa_app` | [1차] |
| `kg` | `judgement` | `rqa_etl` | `rqa_readonly`, `rqa_app` | [1차 생성/2차 채움] |
| `review` | `item` | `rqa_etl` | `rqa_app` | [1차] (화면은 2차) |
| `review` | `decision` (제안) | `rqa_app` | `rqa_app`, `rqa_etl` | [1차 생성/2차 채움] |
| `app` | `query_log` | `rqa_logwriter` | `rqa_app` | [1차] |
| `app` | `eval_run`, `eval_item` | `rqa_logwriter` | `rqa_app` | [1차] |
| `bedrock_integration` | `bedrock_kb` (제안 이름) | `rqa_kb`(KB 서비스) | `rqa_kb` | [1차] |
| `meta` | `source_candidate` | — | — | 3차(이름만) |

### 3.2 마이그레이션 0001 — 스키마·확장

```sql
-- db/migrations/20261207_0001_schemas.sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS meta;
CREATE SCHEMA IF NOT EXISTS kg;
CREATE SCHEMA IF NOT EXISTS review;
CREATE SCHEMA IF NOT EXISTS app;
CREATE SCHEMA IF NOT EXISTS bedrock_integration;
CREATE SCHEMA IF NOT EXISTS rqa_test;
-- rollback: DROP SCHEMA ... CASCADE 를 역순으로 (rqa_test, bedrock_integration 은 KB 삭제 뒤에만)
```

### 3.3 `meta.clause` [1차] — 조항 원문 (검색-R6)

```sql
CREATE TABLE meta.clause (
  clause_ver_id      text PRIMARY KEY,          -- clause_key@version_id
  clause_key         text NOT NULL,
  doc_id             text NOT NULL,
  version_id         text NOT NULL,             -- YYYY-MM-DD 또는 YYYY-MM-DD.r2
  text               text NOT NULL,
  text_html          text,                      -- 표가 있으면 병합 셀 HTML
  text_sha           text NOT NULL,             -- sha256:…
  valid_from         int  NOT NULL,             -- YYYYMMDD (조항별 effective_override 반영값)
  valid_to           int  NOT NULL DEFAULT 99991231,
  doc_status         text NOT NULL,             -- draft·final·superseded·withdrawn·invalid
  effective_override date,                      -- 부칙 "다만" 조항별 시행일
  file_sha           text NOT NULL,
  parsed_prefix      text NOT NULL,
  -- 아래는 원문 목록에 없음. 인용 카드(sse citations[])·get_clause 반환에 필요해서 더함
  source             text NOT NULL,             -- 제안: agency 값(LAW·MFDS·FDA·EMA·ICH·WHO·EC·…)
  version_label      text,                      -- 제안: 제2024-30호, Rev.2
  version_basis      text NOT NULL,             -- 제안: effective·issue·label·collection
  published_at       date,                      -- 제안: 공포·발행일(표시용)
  window_state       text NOT NULL,             -- 제안: closed·open·open_no_start·draft·conflict·same_date_review
  section_path       text[] NOT NULL DEFAULT '{}', -- 제안: clauses.json section_path
  number             text,                      -- 제안: clauses.json number
  lang               text,                      -- 제안: ko·en
  source_url         text,                      -- 제안: 원문 meta.json url
  trust              text NOT NULL DEFAULT 'web_official', -- 제안: api_official·web_official·untrusted
  rules_reviewed     boolean,                   -- 제안: 적재-R18 v8 (2차부터 채움)
  run_id             text NOT NULL,             -- 제안: 마지막으로 쓴 적재 실행
  updated_at         timestamptz NOT NULL DEFAULT now() -- 제안
);
CREATE INDEX clause_key_idx      ON meta.clause (clause_key, valid_from);
CREATE INDEX clause_doc_ver_idx  ON meta.clause (doc_id, version_id);
CREATE INDEX clause_status_idx   ON meta.clause (doc_status);
```

### 3.4 `meta.clause_change` [1차 생성/2차 채움] — 조항 변경 기록 (적재-R13)

```sql
CREATE TABLE meta.clause_change (
  clause_key      text NOT NULL,
  from_ver        text NOT NULL DEFAULT '',     -- 추가된 조항은 빈 문자열(원문 "from 비어 있음"). PK에 쓰려고 NULL 대신 '' (제안)
  to_ver          text NOT NULL DEFAULT '',     -- 삭제된 조항은 빈 문자열 (제안)
  change_type     text NOT NULL,                -- modified·added·deleted·renumbered (규칙)
  match_method    text,                         -- number·similarity·llm
  match_score     real,
  change_class    text,                         -- substantive·editorial (LLM)
  summary         text,
  evidence_from   text,
  evidence_to     text,
  model           text,
  prompt_version  text,
  confidence      real,
  run_id          text NOT NULL,
  doc_id          text NOT NULL,                -- 제안: get_revision_history(doc_id) 집계용
  created_at      timestamptz NOT NULL DEFAULT now(), -- 제안
  PRIMARY KEY (clause_key, from_ver, to_ver)    -- 원문: 이 키로 upsert
);
CREATE INDEX clause_change_doc_idx ON meta.clause_change (doc_id, to_ver);
```

1차에는 Map B가 없어 비어 있다. 1차의 `revision_chain`은 `kg` SUPERSEDES 사슬과 `meta.clause.text_sha` 비교로 변경 여부만 낸다(제안, 09 문서와 맞춤).

### 3.5 `kg.node`·`kg.edge`·`kg.judgement` (그래프-R4·R6·R7)

```sql
CREATE TABLE kg.node (
  id            text PRIMARY KEY,               -- idRule로만 (예 Clause:{clause_key}@{version_id})
  label         text NOT NULL,                  -- Agency·Regulation·RegulationVersion·Clause·Topic·ExternalRef
  props         jsonb NOT NULL DEFAULT '{}',
  valid_from    int,
  valid_to      int,
  doc_status    text,
  in_source     bool NOT NULL DEFAULT true,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at  timestamptz NOT NULL DEFAULT now(),
  run_id        text NOT NULL
);
CREATE TABLE kg.edge (
  id            text PRIMARY KEY,               -- E:{sha256(label|src|dst|source)[:32]} — 바뀌지 않는 컬럼만(08 문서)
  label         text NOT NULL,                  -- HAS_VERSION·HAS_CLAUSE·SUPERSEDES·…
  src           text NOT NULL,
  dst           text NOT NULL,
  props         jsonb NOT NULL DEFAULT '{}',
  how           text,                           -- rule·llm (제안 값)
  source        text,                           -- registry·clauses·cite_patterns·llm (제안 값)
  confidence    real,
  evidence      text,
  draft         bool NOT NULL DEFAULT false,
  l3_status     text,                           -- auto_verified 등
  valid_from    int,
  valid_to      int,
  in_source     bool NOT NULL DEFAULT true,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at  timestamptz NOT NULL DEFAULT now(),
  run_id        text NOT NULL
);
-- 원문 인덱스
CREATE INDEX node_label_idx    ON kg.node (label);
CREATE INDEX edge_src_label    ON kg.edge (src, label);
CREATE INDEX edge_dst_label    ON kg.edge (dst, label);
CREATE INDEX node_props_gin    ON kg.node USING GIN (props);

CREATE TABLE kg.judgement (
  subject        text NOT NULL,
  object         text NOT NULL,
  kind           text NOT NULL,                 -- ABOUT·REFERENCES·reason_summary 등
  verdict        text NOT NULL,                 -- CORRECT·WRONG·UNSURE
  model          text,
  prompt_version text,
  run_id         text NOT NULL,
  ts             timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (subject, object, kind)           -- 제안: "같은 쌍을 다시 묻지 않음"을 키로 보장
);
```

1차에 쓰는 간선: `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`(조항→조항). 1차에 쓰는 노드: `Regulation`·`RegulationVersion`·`Clause`. `Agency`·`ISSUED_BY`·`REPLACES`·판→판 `SUPERSEDES`·`REFERENCES`·`ABOUT`·`Topic`·`ExternalRef`는 [2차] (브리프 범위). 테이블은 그대로라 2차는 행만 더한다.

### 3.6 `review.item`·`review.decision` (제안 DDL — 원문은 필드 이름만)

```sql
CREATE TABLE review.item (
  id           text PRIMARY KEY,                -- 제안: sha256(kind|target_key|run_id) 앞 16자 → 재실행 멱등
  kind         text NOT NULL,                   -- 아래 kind 표
  doc_id       text,                            -- 원문: target(doc_id·version_id·clause_ver_id)
  version_id   text,
  clause_ver_id text,
  reason       text NOT NULL,                   -- 원문
  evidence     text,                            -- 원문
  run_id       text NOT NULL,                   -- 원문
  source_url   text,                            -- 원문
  confidence   real,                            -- 제안: 검토함 화면 "확신도"
  impact       text,                            -- 제안: high·medium (kind=impact일 때)
  payload      jsonb NOT NULL DEFAULT '{}',     -- 제안: 재처리 매니페스트 재료 등
  created_at   timestamptz NOT NULL DEFAULT now() -- 제안
);
CREATE INDEX review_item_kind_idx ON review.item (kind, created_at DESC);

CREATE TABLE review.decision (                   -- 제안 테이블: 웹은 item을 고치지 않고 결정만 쌓음
  item_id     text NOT NULL REFERENCES review.item(id),
  decision    text NOT NULL,                    -- approve·reject·memo
  memo        text,
  pr_url      text,                             -- TBox·topics 승인 = PR 링크
  user_sub    text NOT NULL,
  ts          timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (item_id, ts)
);
```

`review.item.kind` 값 (원문 이름이 있는 것은 그대로, 나머지는 제안 이름):

| kind | 뜻 | 원천 | 단계 |
|---|---|---|---|
| `parse_below` | 파싱 미달(coverage missing>0 등) | 원문 | [1차] |
| `rules_mismatch` | 조항 수 < expected 절반 → baseline 재파싱 | 원문 | [1차] |
| `format_changed` | 앞 판과 형식이 바뀜 (제안 이름) | 적재-R8 | [1차] |
| `table_mismatch` | 표 행·열 불일치 (제안 이름) | 적재-R15 | [1차] |
| `effective_parse_fail` | 부칙 시행일 해석 실패 (제안 이름) | 적재-R11 | [1차] |
| `collection_basis` | 수집일 기준 판 (제안 이름) | 수집-R5 | [1차] |
| `same_label_changed` | 표기 같고 본문만 바뀜 | 원문 | [2차] |
| `hub_mapping_missing` | 허브 매칭 0건 | 원문 | [2차] |
| `ocr_low_conf` | OCR 신뢰도 낮음 (제안 이름) | 적재-R9 | [2차] |
| `guardrails` | G3 탐지 (제안 이름) | 적재-R16 | [2차] |
| `tbox_violation` | TBox 게이트 위반 (제안 이름) | 그래프-R7 | [1차] (게이트는 1차부터) |
| `about_rejected` | ABOUT 검증 탈락·UNSURE (제안 이름) | 그래프-R3·R6 | [2차] |
| `change_low_conf` | Map B 분류 낮은 신뢰도 (제안 이름) | 적재-R10 | [2차] |
| `window_conflict` | `window_state=conflict` (제안 이름) | 그래프-R5 | [1차] |
| `impact` | 영향도 높음 질문(에이전트 사람 확인) | 원문 | [2차] |
| `revision` | 개정 판단 확인 | 원문 | [2차] |

원문 웹 탭은 "kind 11종"이라고 적었지만 수집·적재 탭에 더 많은 사유가 흩어져 있다. 위 표로 합친다(제안).

### 3.7 `app.query_log`·`app.eval_run`·`app.eval_item` (운영-R10)

```sql
CREATE TABLE app.query_log (
  id                   text PRIMARY KEY,        -- 원문 id. 제안: query_id(UUID)를 그대로 → 시퀀스 권한 불필요
  ts                   timestamptz NOT NULL DEFAULT now(),
  session_id           text NOT NULL,
  user_sub             text NOT NULL,
  q_type               text,
  tools                jsonb,
  n_tool_calls         int,
  n_llm_calls          int,
  latency_ms           int,
  tokens               jsonb,
  cannot_answer        bool,
  cannot_answer_reason text,
  citations            jsonb,
  model_cfg            jsonb,
  trace_id             text,
  -- 제안 (에이전트-R18 로그 항목 보관)
  question             text,                    -- 제안: "무엇을 물었나"(운영-R10 목적)를 보려면 필요
  intent               jsonb,                   -- 제안
  answer_basis         jsonb,                   -- 제안
  abort_reason         text                     -- 제안: time_limit·token_budget·llm_calls
);
CREATE INDEX query_log_ts_idx ON app.query_log (ts DESC);

CREATE TABLE app.eval_run (
  run_id     text PRIMARY KEY,
  ts         timestamptz NOT NULL DEFAULT now(),
  git_sha    text,
  profile    text,                              -- runtime 프로필(aws·hybrid-kb·local)
  models     jsonb,
  prompt_ver text,
  -- 제안
  kind       text NOT NULL DEFAULT 'qa',        -- 제안: qa·dates·parse
  parser_version text,                          -- 제안 (적재-R14 "parser_version과 함께")
  summary    jsonb                              -- 제안: r@5·r@30·MRR·doc@5 등 집계
);
CREATE TABLE app.eval_item (
  run_id             text NOT NULL REFERENCES app.eval_run(run_id),
  q_id               text NOT NULL,
  q_type             text,
  expected           jsonb,
  actual             jsonb,
  scores             jsonb,
  router_ok          bool,
  all_agencies_cited bool,
  passed             bool,
  PRIMARY KEY (run_id, q_id)                    -- 제안
);
```

### 3.8 `bedrock_integration` — KB 벡터 저장 [1차]

원문 확인 사항: `vector(1024)` 테이블 · HNSW 인덱스 · `to_tsvector('simple', chunks)` GIN 인덱스 · `custom_metadata jsonb` + GIN. 컬럼 이름(`id`·`embedding`·`chunks`·`metadata`·`custom_metadata`)과 KB 필드 매핑은 AWS의 "Aurora를 KB 벡터 저장소로 준비" 문서 예를 따른다(확인 필요: 배포 때 문서와 한 줄씩 대조).

```sql
CREATE TABLE bedrock_integration.bedrock_kb (   -- 테이블 이름 제안
  id              uuid PRIMARY KEY,
  embedding       vector(1024),
  chunks          text,
  metadata        json,
  custom_metadata jsonb
);
CREATE INDEX bedrock_kb_embedding_hnsw ON bedrock_integration.bedrock_kb
  USING hnsw (embedding vector_cosine_ops);
CREATE INDEX bedrock_kb_chunks_gin ON bedrock_integration.bedrock_kb
  USING gin (to_tsvector('simple', chunks));
CREATE INDEX bedrock_kb_custom_md_gin ON bedrock_integration.bedrock_kb
  USING gin (custom_metadata);
```

KB 설정 필드 매핑(KB 생성 때): primaryKeyField=`id`, vectorField=`embedding`, textField=`chunks`, metadataField=`metadata`, customMetadataField=`custom_metadata` (속성 이름 확인 필요).

---

## 4. DB 사용자 5개와 GRANT (권한-R4)

- 마스터: Aurora 관리형 마스터 시크릿. DDL·GRANT 커스텀 리소스만 쓴다(서비스 역할 접근 없음).
- 사용자 이름은 제안(`rqa_` + 역할). 시크릿 이름은 원문 그대로.
- 역할마다 `secretsmanager:GetSecretValue`는 Aurora 시크릿 1개만(원문). 1차 예외는 05 문서 5.3절.

| DB 사용자 (제안) | 시크릿 | IAM 역할 | 권한 | 단계 |
|---|---|---|---|---|
| `rqa_kb` | `rqa/aurora-kb` | `rqa-kb-main` | `bedrock_integration` 스키마만 | [1차] |
| `rqa_etl` | `rqa/aurora-etl` | `rqa-glue` | `meta.*`·`kg.*` 읽기·쓰기 + `review.item` INSERT | [1차] |
| `rqa_app` | `rqa/aurora-app` | `rqa-web-api` | `meta`·`kg`·`app`·`review` 읽기 + `review.decision` INSERT | [1차] |
| `rqa_logwriter` | `rqa/aurora-logwriter` | `rqa-qa-runtime`, `rqa-ci-github`(2차) | `app.query_log`·`app.eval_run`·`app.eval_item` INSERT만 | [1차] |
| `rqa_readonly` | `rqa/aurora-readonly` | `rqa-tool-lambda`(2차), 1차는 `rqa-qa-runtime`(05 문서 5.3) | `meta`·`kg` SELECT만 | [1차] |

```sql
-- db/migrations/20261207_0009_grants.sql (비밀번호는 커스텀 리소스가 시크릿에서 넣음. 파일에 값 없음)
-- 공통
REVOKE ALL ON SCHEMA public FROM PUBLIC;

-- rqa_kb
GRANT USAGE ON SCHEMA bedrock_integration TO rqa_kb;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA bedrock_integration TO rqa_kb;

-- rqa_etl (DELETE 없음: 사라진 행은 닫기만 — 그래프-R7)
GRANT USAGE ON SCHEMA meta, kg, review TO rqa_etl;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA meta, kg TO rqa_etl;
GRANT SELECT, INSERT ON review.item TO rqa_etl;          -- SELECT는 멱등 확인용(제안)
GRANT SELECT ON review.decision TO rqa_etl;              -- 제안: 재검증 모드가 결정을 읽음

-- rqa_app
GRANT USAGE ON SCHEMA meta, kg, app, review TO rqa_app;
GRANT SELECT ON ALL TABLES IN SCHEMA meta, kg, app, review TO rqa_app;
GRANT INSERT ON review.decision TO rqa_app;

-- rqa_logwriter
GRANT USAGE ON SCHEMA app TO rqa_logwriter;
GRANT INSERT ON app.query_log, app.eval_run, app.eval_item TO rqa_logwriter;

-- rqa_readonly
GRANT USAGE ON SCHEMA meta, kg TO rqa_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA meta, kg TO rqa_readonly;

-- 새 테이블에도 같은 권한 (스키마별 ALTER DEFAULT PRIVILEGES — 마스터가 만든 테이블 기준)
ALTER DEFAULT PRIVILEGES IN SCHEMA meta, kg GRANT SELECT ON TABLES TO rqa_readonly, rqa_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA meta, kg GRANT SELECT, INSERT, UPDATE ON TABLES TO rqa_etl;
ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT SELECT ON TABLES TO rqa_app;
```

`ON CONFLICT … DO UPDATE`(upsert)는 INSERT+UPDATE 권한이면 된다. 시험 스키마 `rqa_test`는 `rqa_etl`에만 ALL(제안).

---

## 5. KB `.metadata.json` 필드 (적재-R3·R11, 인프라 탭 #2)

```json
{
  "metadataAttributes": {
    "agency": "FDA",
    "doc_type": "regulation",
    "doc_id": "21CFR211",
    "version": "2026-03-01",
    "valid_from": 20260301,
    "valid_to": 99991231,
    "doc_status": "final",
    "published_at": 20251215,
    "version_basis": "effective",
    "window_state": "open",
    "language": "en",
    "clause_key": "FDA/21CFR211/211.100(a)",
    "clause_ver_id": "FDA/21CFR211/211.100(a)@2026-03-01",
    "piece_no": 1,
    "file_sha": "4be0…"
  }
}
```

| 필드 | 타입 | 값 | 쓰임 | 단계 |
|---|---|---|---|---|
| `agency` | string | 원문 목록 `WHO`·`EMA`·`FDA`·`MFDS`·`LAW` (+ `ICH`·`EC`·기타 8곳 코드 — 확인 필요, 아래 메모) | 필터 | [1차] |
| `doc_type` | string | `regulation`·`guidance`·`guideline`·`annex`… (제안 값 목록, sources.yaml과 같게) | 필터 | [1차] |
| `doc_id` | string | 레지스트리 doc_id | 필터·표시 | [1차] |
| `version` | string | `version_id` | 표시 | [1차] |
| `valid_from`·`valid_to` | number(YYYYMMDD) | 현행 `99991231`, 폐지 = 폐지일 | 시점 필터 | [1차] |
| `doc_status` | string | `final`·`draft`·`withdrawn`(무효화 판은 파일 삭제) | 필터 | [1차] |
| `published_at` | number(YYYYMMDD) | | 표시용(필터 아님) | [1차] |
| `version_basis` | string | `effective`·`issue`·`label`·`collection` | as_of 질의에서 `collection` 제외 | [1차] |
| `window_state` | string | `closed`·`open`·`open_no_start`·… | as_of 질의 `closed`·`open`만 | [1차] |
| `language` | string | `ko`·`en` | 필터·측정 | [1차] |
| `clause_key`·`clause_ver_id` | string | | 묶기·인용 | [1차] |
| `piece_no` | number | 1부터 | 조각 묶기 | [1차] |
| `file_sha` | string | | 원문 추적 | [1차] |
| `codes` | string list | 조항번호·코드(rqa_common.codes) | 목록 필터(되면) | [2차] |
| `dup_group` | string | 근접 중복 묶음 | 리랭크 뒤 접기 | [2차] |
| `trust` | string | `api_official`·`web_official`·`untrusted` | 배지(제안: 도구 반환에 필요) | [1차] (제안) |

필터식(도구가 강제, LLM은 못 바꿈): `valid_from ≤ as_of < valid_to AND doc_status = final`. as_of를 지정한 질의는 `version_basis ≠ collection AND window_state ∈ (closed, open)` 추가(검색-R6·그래프-R5). KB 숫자 필터 + HYBRID 동시 동작은 12/7 확인 항목(안 되면 도구 후처리).

---

## 6. ID 규칙 (모든 문서 공통, 적재-R7·그래프-R4)

| ID | 형식 | 예 | 바뀌는 때 |
|---|---|---|---|
| `source` | 대문자 코드 | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}`(제안) | 안 바뀜 |
| `doc_id` | 영문·숫자·`-`, `@`·공백·`/` 금지 | `MFDS-GMP-REG`, `21CFR211` | 안 바뀜(파일 이름 아님) |
| `version_id` | `YYYY-MM-DD`, 조용한 정정 `.r2` | `2024-08-01`, `2024-08-01.r2` | 판마다. 임시 키(해시)는 영구 저장 금지 |
| `file_sha` | sha256 hex(접두사 없음) | `4be0…` | 파일 바이트가 바뀔 때 |
| `content_hash` | sha256 hex, 출처별 정규화 텍스트 | `41be…` | 정규화 본문이 바뀔 때 |
| `clause_key` | `{source}/{doc_id}/{조항 경로}` | `FDA/21CFR211/211.100(a)`, `MFDS/{doc_id}/부칙/제1조`, `…/별표1` | 안 바뀜 |
| `clause_ver_id` | `{clause_key}@{version_id}` | `FDA/21CFR211/211.100(a)@2026-03-01` | 판마다 |
| `text_sha` | `sha256:` + hex | `sha256:9f2c…` | 본문이 바뀔 때(ID에 넣지 않음) |
| `parser_version` | `parse-{코드}+kordoc-{버전}+rules-{clause_rules 해시 8자}` | `parse-0.4.0+kordoc-4.25.0+rules-1a2b3c4d` | 파서·규칙이 바뀔 때 |
| `run_id` | `{collect|ingest|eval}-{YYYY-MM-DD}[-{n}]` (제안, 원문 예 `collect-2026-12-10`) | `ingest-2026-12-10-2` | 실행마다 |
| 노드 ID | `Agency:{code}` · `Regulation:{doc_id}` · `RegulationVersion:{doc_id}@{version_id}` · `Clause:{clause_ver_id}` · `Topic:{slug}` · `ExternalRef:{sha256(정규화 인용)[:16]}` (08 문서) | `Clause:FDA/21CFR211/211.100(a)@2026-03-01` | idRule로만(`kg/ids.py`) |
| 간선 ID | `E:` + `sha256(label|src|dst|source)[:32]` (08 문서 제안 채택) | `E:3fa1…` | 안 바뀜 |
| 조각 파일 | `{clause_ver_id의 / → _}` + `#p{n}`(나눈 경우) | `MFDS_…_별표1@2024-08-01#p2` | — |
| 레지스트리 키 | `DOC#{source}#{doc_id}` / `VER#{version_id}#{content_hash}` · `LATEST` · `DOC` · `RES#{run_id}#{site_code}` / `RUN#{run_id}`·`META` / `LOCK#INGEST`·`LOCK` | | — |

`clause_key`의 문서 칸: 원문 예 `MFDS/GMP고시/제12조의2`는 레지스트리 `doc_id`(`MFDS-GMP-REG`)와 다르다. 조인·계보를 위해 `clause_key`의 둘째 칸은 레지스트리 `doc_id`와 같게 한다(제안 — `DECISIONS_FOR_DONGRYUL.md`·`12_rulings.md`).

---

## 7. 1차/2차 한눈에

| 항목 | 1차 | 2차에 더하는 것 |
|---|---|---|
| S3 | raw·manifests·parsed(blocks/clauses/report)·staging(parse·review·crawl)·curated/kb·kg/presence.json·eval | `_ocr/`, staging/change, kg/staging·proposals, export |
| 레지스트리 | VER·LATEST·DOC·RES·RUN·LOCK 항목, 날짜·근거 속성, GSI1·GSI2 | ATT·HOST 항목, reason_summary/quote/verdict, revision_counts, notified_at·last_checked_at |
| Aurora | 모든 테이블 생성. 채움: clause, node, edge(3종), review.item, query_log, eval_* , bedrock_kb | 채움: clause_change, judgement, review.decision, edge 나머지 6종 |
| KB | 메인 1개, 사이드카 15필드 + trust | codes·dup_group, 비교 KB는 3차 |
