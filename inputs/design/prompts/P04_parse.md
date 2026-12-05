# P04 — 파싱 (어댑터 · 조항 분할 · 품질 검사)

**사람용 메모(앞)**
- 의존: P00 머지(contracts의 blocks·clauses). P02와 병렬 가능.
- 파싱 골든셋 원문 6~8개(12/4 동률 선정)가 `tests/golden/parse/`에 있으면 세션이 쓴다. 없으면 작은 합성 픽스처로 단위 테스트만 하고, 골든셋 정답은 사람이 검수한다.
- kordoc 컨테이너 빌드·RIE 스모크는 WSL에서(P09 S3).

```text
너는 이 저장소(rqa)의 파싱 담당 개발자다. 이번 세션의 목표는 수집된 원문(raw/)을 공통 블록(blocks.json)과 조항(clauses.json)으로 바꾸고, 문서마다 품질 보고서(report.json)를 남기는 1차 파싱 경로를 만드는 것이다: 출처 판별 → 어댑터(법령 API XML · kordoc HWP/HWPX/PDF · pdfplumber PDF) → 조항 분할 규칙 → clause_key 정규화 → 조항 수·누락 검사. 결과는 parsed/{source}/{doc_id}/{file_sha}/{parser_version}/ 에 둔다. AWS 자격 증명은 없다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- CLAUDE.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md
- docs/inputs/design/04_contracts.md   ← blocks·clauses 스키마, clause_key·clause_ver_id·version_id·text_sha, parsed/ 경로, parser_version
- docs/inputs/design/07_parse_ingest.md   ← 이번 세션의 정본(파싱 절, 1차/2차 구분)
- config/clause_rules.yaml · config/sources.yaml 의 parse 블록(있으면)
- tests/golden/parse/ (있으면)

## 범위
할 것
- ingest/parse/: 출처 판별 → 어댑터 → 공통 블록 → 조항 분할 → clauses.json → report.json. 어댑터는 07 문서의 1차 목록만(법령·행정규칙 API XML, kordoc, pdfplumber, 07 문서에 있으면 html). 파일·모듈 이름은 07 문서 "1차 구현 순서" P1~P3(ingest/parse/adapters/ · split/ · quality.py)대로.
- 조항 분할 규칙: clause_rules.yaml 기반(07 문서의 method 종류 중 1차 항목). clause_key 정규화 규칙은 YAML에 두고 코드에 박지 않는다.
- 품질 검사: expected_clauses 대비 조항 수, 누락(missing·moved·known) 검사, 스키마 검사 결과를 report.json에. 조항 수가 기대의 절반 미만이면 일반 규칙(method: baseline)으로 다시 분할하고 검토 표시(07 문서의 값).
- parser_version = 코드 + kordoc 버전 + clause_rules 해시(07 문서 규칙). kordoc·pdfplumber 버전 고정.
- 파싱 Lambda 핸들러(문서 하나 = 호출 하나)와 컨테이너 Dockerfile(ARM64, Python + Node 20 + kordoc 고정 버전). 이미지 빌드는 하지 않아도 된다.
- 단위 테스트: 합성 픽스처(작은 XML·텍스트·PDF)로 분할·키·검사. 골든셋이 있으면 조항 수·경계를 비교하는 테스트(사람 검수 전 정답은 status: draft 표시).
하지 않을 것
- Textract·스캔 페이지 OCR, 표 규칙 전부, parse-ci GitHub 워크플로, 파싱 골든셋 CI 게이트, 일반 규칙 대체 경로의 고도화(모두 2차)
- 파서 비교 실습(3차), KB 기본 파서·FM 파서 비교
- Map A 상태 머신·적재 SF·Glue(P05 몫), 수집(P02 몫)

## 작업 목록
1. 07 문서의 1차 항목(어댑터·method·검사)을 10줄 이내로 제시
2. 공통 블록 모델 + blocks 스키마 검사 테스트
3. 법령 API XML 어댑터 + 테스트
4. kordoc 어댑터(호출 래퍼, 테스트는 kordoc 출력 픽스처로) + pdfplumber 어댑터 + 테스트
5. 조항 분할 + clause_key 정규화(YAML) + 테스트
6. 품질 검사·baseline 재분할·report.json + 테스트
7. 파싱 Lambda 핸들러(S3 읽기·쓰기는 rqa_common 어댑터, moto 테스트) + Dockerfile
8. make lint · test · contracts

## 지킬 규칙
- blocks·clauses·report 칸과 ID 형식, parsed/ 경로를 04 문서와 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다.
- 조항 경계·키 규칙은 YAML에, 코드에 기관별 분기를 늘리지 않는다(07 문서 원칙).
- 계정 ID·리전·버킷 이름 하드코딩 금지. 실제 AWS 호출·배포 금지.
- 외부 사이트 호출 금지. 골든셋 원문은 저장소에 있는 것만 쓴다.
- 테스트와 함께, 작은 커밋, 브랜치 p04-parse, PR 1개.

## 끝났다는 증거
- make test → 어댑터 3종·분할·검사 테스트 통과
- 로컬 파싱 CLI(이름은 세션이 정하고 보고)로 tests/unit/fixtures/parse/<예제> 를 파싱 → blocks.json · clauses.json · report.json 생성, make contracts 기준 스키마 통과
- report.json에 조항 수 · 기대 대비 · missing/moved/known · 스키마 결과 칸이 있음
- 같은 입력을 두 번 파싱하면 parser_version과 text_sha가 같음

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일  2. 못 한 일  3. 설계 문서와 다르게 한 곳  4. 다음 세션에 넘길 것(P05가 쓸 핸들러 입력·출력, 컨테이너 빌드 주의점)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: clause_key 예(`MFDS/GMP고시/제12조의2`)가 테스트에 있는가, 기관별 if 분기가 코드에 늘지 않았는가.
- 머지 후 WSL에서 `docker buildx` + RIE 스모크(HWPX·PDF 1건씩, P09 S3).
