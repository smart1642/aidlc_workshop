# P02 — 수집 (sources.yaml · 표본 · 수집 Lambda · 판정 · 레지스트리 · 수집 SF)

**사람용 메모(앞)**
- 의존: P01 머지. P04와 병렬 가능(폴더가 다름). `infra/cdk/app.py`는 이 세션이 IngestStack을 처음 등록한다 — P05가 같은 스택에 덧붙인다.
- 실제 표본 목록 `config/s1_sample.csv`는 입력 CSV가 있는 동률 PC에서 뽑는다(`eval/sample_s1.py`). 저장소 커밋 여부는 동률 확인.
- 실제 사이트 호출은 `tests/live`에서 동률이 수동으로 한다.

```text
너는 이 저장소(rqa)의 수집 담당 개발자다. 이번 세션의 목표는 1차 범위의 규칙 수집 경로를 만드는 것이다: sources.yaml 형식과 로더, 기관별 균등 표본 추출 스크립트, 문서 하나를 받는 수집 Lambda(API·HTTP), 내용 해시로 변경 판정, DynamoDB 레지스트리 기록, raw/ 저장, 매니페스트, 그리고 수집 Step Functions(Map) 정의를 IngestStack에 넣는 것. AWS 자격 증명이 없으므로 배포·실제 호출은 하지 않는다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- CLAUDE.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md
- docs/inputs/design/04_contracts.md   ← raw/ 키, .meta.json, manifests/{run_id}.json, 레지스트리 항목, status 값
- docs/inputs/design/06_collect.md   ← 이번 세션의 정본(1차/2차 구분, 파일·함수 이름, "1차 구현 순서" C1~C9 중 C1·C2·C4~C8이 이번 몫. C3 dates.py·C9 collect_result.py는 P03)
- docs/inputs/design/03_data_model.md (레지스트리)
- docs/inputs/design/05_iac_cdk.md (IngestStack 규칙)
- config/sources.yaml 초안(있으면)

## 범위
할 것
- config/sources.yaml 스키마(JSON Schema 또는 pydantic)와 로더·검증. 초안이 있으면 그 행을 쓰고, 없으면 형식만 만들고 실제 URL은 넣지 않는다(지어내지 않음).
- eval/sample_s1.py: 06 문서의 표본 규칙(기관 8개 층, 층별 건수, site_code 순 등간격, 고정 시작점, --per-site 인자)으로 입력 CSV → config/s1_sample.csv. 입력 CSV는 저장소에 없다고 가정하고 테스트는 가짜 CSV로.
- ingest/collect/: 문서 하나 = 호출 하나인 수집 Lambda 핸들러. 출처별 fetch(API·HTTP), 요청 간격·robots 준수(06 문서의 1차 규칙), 내용 해시 정규화, 판정(NEW · CHANGED · UNCHANGED · BLOCKED · NOT_FOUND · ERROR 등 04 문서의 값), raw/{source}/{doc_id}/{file_sha}.{ext} + .meta.json 저장, 레지스트리 갱신. 06 문서가 1차로 정한 차단·실패 규칙만 넣는다.
- ingest/collect/manual_put.py: 브라우저가 필요한 사이트의 파일을 다운로드 Lambda와 같은 함수로 검사·판정해 raw/와 레지스트리에 넣음(06 문서 11절).
- 매니페스트: manifests/{run_id}.json 생성(04 스키마로 검증).
- 수집 SF rqa-collect 정의(Map, 문서별 Lambda, 동시 실행 수는 context map_concurrency)와 IngestStack(RqaIngest, 1차: 수집 Lambda + 수집 SF + 최소 권한). 핸들러의 날짜 식별 단계는 자리만 두고 P03이 연결한다. 실행 방법(s1_sample.csv → manifests/input/ → rqa-collect manual)은 06 문서대로.
- 단위 테스트: 저장된 HTML·JSON 픽스처로 판정·해시·키·매니페스트 검사. 네트워크는 막는다.
하지 않을 것
- Playwright Lambda, AgentCore Browser·Harness 수집 에이전트, EventBridge Scheduler, 247건 전체 실행, 후보 탐색(S3 단계), A2A
- "가짜 개정·차단 대응 전부"(06 문서의 2차 칸), SQS·Pipes·SNS 알림, S3 Tables 실행 이력
- 날짜 식별·결과 CSV(P03 몫), 파싱(P04 몫), 적재 SF(P05 몫)

## 작업 목록
1. 06 문서의 1차 항목을 10줄 이내로 정리해 제시
2. sources.yaml 스키마·로더·검증 + 테스트
3. sample_s1.py + 결정적(같은 입력 → 같은 목록) 테스트
4. 해시 정규화·판정 함수 + 테스트(같음·바뀜·차단·없음·오류)
5. 수집 Lambda 핸들러(레지스트리·S3는 rqa_common 어댑터, 테스트는 moto)
6. manual_put.py + 테스트
7. 매니페스트 생성 + 스키마 검사
8. IngestStack(수집 부분) + SF 정의 + CDK assertions 테스트 + 실행 CLI
9. tests/live/에 실사이트 1건씩 받는 수동 스크립트(기본 실행에서 제외, 표시만)
10. make lint · test · contracts · synth

## 지킬 규칙
- 계약(raw/ 키, .meta.json 칸, 매니페스트, 레지스트리 키·status 값)을 04 문서와 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다.
- 계정 ID·리전·버킷 이름·테이블 이름을 하드코딩하지 않는다(환경 변수·스택 출력).
- 실제 AWS 호출·배포를 하지 않는다.
- 외부 규제 사이트를 대량으로 호출하지 않는다. 이 세션에서는 아예 호출하지 않고 픽스처만 쓴다.
- User-Agent·요청 간격·robots는 sources.yaml 값으로만.
- 테스트와 함께, 작은 커밋, 브랜치 p02-collect, PR 1개.

## 끝났다는 증거
- make test → 판정·해시·키·매니페스트·표본 추출 테스트 통과, 네트워크 호출 0
- python eval/sample_s1.py --in tests/unit/fixtures/fake_targets.csv --per-site 6 를 두 번 돌려 같은 결과, 층별 건수가 06 문서 규칙과 같음
- make contracts → 만든 예제 매니페스트·.meta.json이 스키마 통과
- make synth → IngestStack 포함 합성 성공

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일  2. 못 한 일  3. 설계 문서와 다르게 한 곳  4. 다음 세션에 넘길 것(P03이 읽을 레지스트리 필드, P05가 읽을 매니페스트)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: status 값·raw/ 키가 브리프 4절과 같은가, 해시 정규화가 출처별 설정으로 빠져 있는가, 테스트가 네트워크를 막는가.
- 머지 후 WSL에서 `tests/live`로 기관별 1건씩 시험(P09 S1).
