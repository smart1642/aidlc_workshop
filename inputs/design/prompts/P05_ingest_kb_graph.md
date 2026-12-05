# P05 — 적재 SF · Glue `rqa-load` · curated · KB · 그래프 최소

**사람용 메모(앞)**
- 의존: P01(DataStack·DDL), P04(파싱 핸들러). P02의 IngestStack에 덧붙인다.
- KB 생성은 "Aurora 스키마 준비 뒤"여야 한다(배포 순서). 실제 KB 수집·Retrieve는 WSL(P09 S4·S5).

```text
너는 이 저장소(rqa)의 적재·검색 데이터 담당 개발자다. 이번 세션의 목표는 1차 적재 경로를 만드는 것이다: 적재 Step Functions rqa-ingest(Map A: 문서별 파싱 Lambda) → Glue Python Shell 작업 1개 rqa-load(진입점 glue/load.py → abox_load.py · curated_build.py 함수, meta.clause upsert · 그래프 노드/간선 · curated/kb/ 조항 파일 + 메타데이터 사이드카) → Bedrock KB 수집 작업 1회. 그리고 DataStack에 Bedrock KB(Aurora pgvector, HYBRID 가능한 구성)를 덧붙인다. 그래프는 규칙 간선 3종(HAS_VERSION · HAS_CLAUSE · SUPERSEDES)만. AWS 자격 증명은 없다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- CLAUDE.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md
- docs/inputs/design/03_data_model.md   ← meta.clause, kg.node·kg.edge, 판 유효 구간(valid_from·valid_to)
- docs/inputs/design/04_contracts.md   ← curated/kb/ 경로, KB 메타데이터 칸, 필터 규칙
- docs/inputs/design/07_parse_ingest.md   ← 적재 절(1차/2차 구분)
- docs/inputs/design/08_graph.md   ← 1차 간선 3종·노드 ID 규칙
- docs/inputs/design/05_iac_cdk.md (DataStack·IngestStack)
- P02·P04가 만든 ingest/ 코드

## 범위
할 것
- 적재 SF 정의: 매니페스트 입력 → Map A(문서별 파싱 Lambda, 동시 실행 수 설정값) → Glue rqa-load → StartIngestionJob 1회 → 결과 코드. IngestStack에 파싱 Lambda(컨테이너 자산)·Glue 작업·SF·최소 권한.
- glue/load.py + glue/abox_load.py + glue/curated_build.py(07 문서 9절): parsed/의 clauses.json을 읽어 meta.clause upsert(Data API, 내용 해시가 같으면 다시 쓰지 않음), kg.node·kg.edge에 HAS_VERSION · HAS_CLAUSE · SUPERSEDES, curated/kb/에 조항 파일 + .metadata.json 사이드카(04 문서의 KB 메타데이터 칸 전부, valid_from·valid_to는 YYYYMMDD 정수, 현행 99991231). kind = regulation만 적재.
- 판 유효 구간: 시작일 = 시행일 → 발행일 → 발행 기준 판 날짜(수집일 안 씀), 반열림 구간 — 03·08 문서대로. 구간 겹침 0 · 현행 판 1개 검사.
- DataStack에 Bedrock KB + 데이터 소스(curated/kb/), 임베딩 Titan V2, Aurora 벡터 저장소 연결 — 05 문서의 구성대로. KB 수집 동시성(데이터 소스당 1개)을 SF에서 지킨다.
- 적재 게이트는 07 문서가 1차로 정한 것만.
- 실행은 07 문서대로(aws stepfunctions start-execution --input '{"manifest_key": ...}'), 편의 CLI가 필요하면 얇게.
- 단위 테스트: rqa_load의 변환 함수(조항 → 행, 간선, 사이드카)를 순수 함수로 분리해 테스트. Data API는 가짜 어댑터. CDK assertions로 KB·SF·Glue 존재 확인.
하지 않을 것
- Map B(조항 비교·clause_change), Glue 3종 분리(kg-propose·abox-load·curated-build), 적재 게이트 전부, 개정 알림 SNS, 무효화(모두 2차)
- YAML TBox·tbox.py 그래프 지도, 간선 ISSUED_BY · REPLACES · REFERENCES · ABOUT, 그래프 도구 5종(2차)
- S3 Tables 이력, 비교 KB(S3 Vectors)(3차)
- 도쿄 리랭크·번역 질의(검색 도구는 P06 몫), Neptune·OpenSearch

## 작업 목록
1. 07·08 문서의 1차 항목을 10줄 이내로 제시
2. 조항 → meta.clause 행 변환 + 판 유효 구간 계산 + 불변식 검사 + 테스트
3. 간선 3종 생성(노드 ID는 08 문서 규칙 — kg/ids.py, 모델이 ID를 만들지 않음) + 테스트
4. curated/kb/ 조항 파일 + .metadata.json 사이드카 + 테스트(칸 누락 0)
5. glue/load.py 조립(입출력만 얇게) + Data API 어댑터 사용 + eval/kb_smoke.py(07 문서 13절, 실행은 사람이)
6. DataStack: Bedrock KB·데이터 소스 + 테스트
7. IngestStack: 파싱 Lambda·Glue·적재 SF + 테스트 + 실행 CLI
8. make lint · test · contracts · synth

## 지킬 규칙
- meta.clause 칸, kg 테이블, curated/ 경로, KB 메타데이터 키 이름을 03·04 문서와 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다.
- 그래프 라벨·간선 이름은 설정에서 읽고 코드에 흩어 두지 않는다.
- 계정 ID·리전·ARN·모델 ID 하드코딩 금지(모델은 설정·context).
- 실제 AWS 호출·배포 금지. 외부 사이트 호출 금지.
- 테스트와 함께, 작은 커밋, 브랜치 p05-ingest-kb-graph, PR 1개.

## 끝났다는 증거
- make test → 변환·구간·간선·사이드카 테스트 통과, 불변식(구간 겹침 0 · 현행 판 1개) 테스트 포함
- make synth → DataStack에 KB·데이터 소스, IngestStack에 적재 SF·Glue 작업 포함
- 사이드카 예제가 04 문서의 KB 메타데이터 칸을 모두 가짐(테스트로 확인)

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일  2. 못 한 일  3. 설계 문서와 다르게 한 곳  4. 다음 세션에 넘길 것(P06이 쓸 KB ID 출력 이름·필터 키·revision_chain이 읽을 테이블)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: 사이드카 값 형식(정수 날짜), 수집일이 시작일로 쓰이지 않는가, KB가 Aurora DDL 뒤에 만들어지게 의존이 걸렸는가.
- 머지 후 WSL에서 표본 적재 → KB 수집 → 숫자 필터 + HYBRID Retrieve 1회(P09 S4).
