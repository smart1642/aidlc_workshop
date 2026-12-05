# P03 — 날짜 식별 · 근거 계층 · 결과 CSV

**사람용 메모(앞)**
- 의존: P02 머지(레지스트리·raw/·sources.yaml 로더).
- 날짜 패턴(`date_rules`)은 사람이 PR로 `approved: true`를 넣어야 쓰인다. 이 세션은 엔진만 만든다. 실제 패턴 초안은 WSL에서 화면을 보며 만들고 동률이 승인한다(P09 S2).
- 사유 요약(`reason_summary`·`reason_quote`)은 1차에서 비운다(2차).

```text
너는 이 저장소(rqa)의 수집 결과 담당 개발자다. 이번 세션의 목표는 수집된 문서에서 제정일·시행일·개정일을 코드 규칙으로 뽑고, 날짜마다 근거(date_basis)와 읽은 글(date_snippet)을 남기고, 결과 CSV(18칸)를 만드는 것이다. 날짜는 코드가 정하고 LLM은 쓰지 않는다. AWS 자격 증명은 없다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- CLAUDE.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md
- docs/inputs/design/04_contracts.md   ← 결과 CSV 18칸, collect_result.schema.json, date_basis·check_needed·kind·status 값
- docs/inputs/design/06_collect.md   ← 날짜 근거 계층·패턴 승인·결과 CSV 절
- config/sources.yaml (date_rules 형식)
- P02가 만든 ingest/collect/ 와 레지스트리 어댑터

## 범위
할 것
- common/rqa_common/dates.py(06 문서 9절, 수집 Lambda와 파싱 Lambda가 같이 씀): 승인된 date_rules만 실행하는 엔진. 근거 계층 api_field → text_effective → page_field → text → file_name → collection, confidence 시작값, check_needed 사유 코드(pattern_missing · crawl_suspect · collection_only · date_conflict · same_date_review · list_page · unsure).
- 날짜를 만들지 않는 규칙: 달력 검사, 06 문서의 연도 하한, 순서 모호한 꼴(일·월) 거부, 수집일보다 뒤 날짜 처리, 문서 날짜보다 앞선 시행 문구 처리 — 06 문서대로.
- kind 판정(regulation · list_page · not_a_regulation · version_of): 1차는 sources.yaml/입력 행에 적힌 값 우선, 06 문서가 정한 최소 규칙만.
- 결과 행을 레지스트리(06 문서 10절의 결과 행 키)에 저장하고, 요청 때 CSV를 만드는 common/rqa_common/collect_result.py(rows_for_run · to_csv, 06 문서 10-2절)와 로컬 확인용 얇은 CLI. UTF-8 BOM·CRLF·RFC 4180, 칸 순서는 04 문서 그대로. P02 핸들러의 날짜 단계 자리에 연결.
- reason_summary · reason_quote 칸은 빈 값으로 둔다. ref_enfc · diff_vs_ref 칸은 입력 파일이 주어질 때만 채우는 선택 인자로(파일은 저장소에 없음).
- 단위 테스트: 기관별 픽스처(API 응답 JSON, HTML 조각, PDF 텍스트 조각)로 근거 계층·confidence·check_needed·빈 값 처리. 날짜를 못 찾아도 다음 행을 계속 처리하는지.
하지 않을 것
- 사유 요약 LLM·인용 대조·별도 검증 호출(2차), 패턴 승인 화면(2차), 개정 중요도(3차)
- 247건 전체 실행 설정(2차; 엔진은 같지만 실행·검증은 표본만)
- 웹 API 경로 GET /api/collect/results.csv (P07 몫 — 이 세션은 함수만 제공)
- date_rules 실제 패턴을 지어내 approved: true로 넣는 것

## 작업 목록
1. 06 문서의 1차 항목과 CSV 칸을 표로 정리해 제시
2. 근거 계층·confidence·check_needed 모델(pydantic 등) + collect_result 스키마 검사 테스트
3. 규칙 엔진(정규식·필드·선택자 종류는 06 문서의 date_rules 형식만) + 테스트
4. "날짜를 만들지 않는" 검사들 + 테스트
5. kind 판정(1차 최소) + 테스트
6. 레지스트리 저장 + collect_result.py(rows_for_run · to_csv) + 테스트(BOM, 칸 순서, 빈 값)
7. 승인 안 된 출처는 pattern_missing으로 남는지 테스트
8. make lint · test · contracts

## 지킬 규칙
- CSV 칸 이름·순서·코드 값을 04 문서와 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다.
- LLM이 낸 날짜는 쓰지 않는다. 이 세션에는 LLM 호출이 없다.
- 계정 ID·리전·테이블 이름 하드코딩 금지. 실제 AWS 호출·배포 금지.
- 외부 사이트 호출 금지(픽스처만). 참조 목록 파일은 저장소에 넣지 않는다.
- 테스트와 함께, 작은 커밋, 브랜치 p03-dates-csv, PR 1개.

## 끝났다는 증거
- make test → 근거 계층 6단계 각각 1개 이상, check_needed 코드 각각 1개 이상 테스트 통과
- 픽스처 결과 행으로 to_csv를 부르는 CLI(이름은 세션이 정하고 보고) → 헤더 18칸이 04 문서 순서와 같고, 모든 행에 날짜 또는 check_needed가 있음, 파일 첫 바이트가 UTF-8 BOM
- tests/unit/test_dates.py가 06 문서 9-7절의 묶음을 모두 덮음
- make contracts → collect_result 예제 통과

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일  2. 못 한 일  3. 설계 문서와 다르게 한 곳  4. 다음 세션에 넘길 것(P07이 부를 함수 이름·인자, P08 날짜 평가가 읽을 필드)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: 수집일까지 내려간 행이 시행일 칸을 비우는가, confidence 값이 "시작값"으로 설정 파일에 있는가.
- 머지 후 WSL에서 기관별 `date_rules` 초안 → 화면 대조 → 승인 PR(동률) → 표본 CSV(P09 S2).
