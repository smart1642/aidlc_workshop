# P00 — 저장소 첫 세션 (골격·CLAUDE.md·공통 패키지·contracts·테스트)

**사람용 메모(앞)**
- 의존: 없음. 단, `docs/inputs/design/` 12개 문서가 main에 있어야 한다(README 2절).
- 12/3~4 초안(`config/*.yaml`, `kg/*.yaml`, `contracts/*.schema.json`)이 있으면 먼저 커밋해 둔다. 세션은 있으면 쓰고 없으면 골격만 만든다.
- 예상: 세션 1개, PR 1개. 이후 모든 세션이 이 PR의 `make` 대상과 CLAUDE.md를 전제로 한다.

```text
너는 이 저장소(rqa: 외부 규제 문서 Q&A)의 첫 개발 세션을 맡은 시니어 파이썬·AWS 개발자다. 이번 세션의 목표는 기능 코드가 아니라 "다음 세션들이 계약을 깨지 않고 덧붙일 수 있는 바닥"을 만드는 것이다: 정본 폴더 골격, CLAUDE.md, 공통 패키지 rqa_common 골격, contracts/ 스키마 파일, 테스트·lint·계약 검사·합성 명령. AWS 자격 증명은 없다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- docs/inputs/design/00_README.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md   ← 1차/2차/3차 구분
- docs/inputs/design/02_repo_and_conventions.md   ← 폴더 정본, CLAUDE.md 초안, 명령 규칙
- docs/inputs/design/03_data_model.md
- docs/inputs/design/04_contracts.md   ← ID·S3 경로·스키마·CSV 칸의 정본
- 저장소에 이미 있는 config/, kg/, contracts/ 초안(있으면)
읽은 뒤 "이번 세션에서 만들 파일 목록"을 10줄 이내로 먼저 보여 주고 시작한다.

## 범위
할 것
- 정본 폴더 골격: common/ kg/ tools/ agent/ ingest/ glue/ web/ contracts/ config/ infra/cdk/ db/migrations/ tests/{unit,golden,live}/ eval/ local/ docs/ aidlc-docs/ (빈 폴더는 README 한 줄 또는 .gitkeep)
- CLAUDE.md: 02_repo_and_conventions.md의 초안을 그대로 옮기고, 아래 "지킬 규칙"이 빠져 있으면 덧붙인다.
- common/rqa_common 패키지 골격: 02 문서가 정한 모듈 이름(envelope·errors·models(SSM 모델 설정 전용)·schemas(Pydantic 계약 모델)·logging·codes·ports·adapters 등)으로 빈 인터페이스와 최소 구현, 그리고 ID 헬퍼(clause_key·clause_ver_id·version_id 형식 검사)와 S3 키 빌더(raw/·parsed/·curated/kb/·manifests/·staging/·kg/)를 04_contracts.md 그대로 만든다.
- contracts/: 04_contracts.md에 나온 1차 스키마 파일 전부(manifest·blocks·clauses·report·collect_result·sse_events·compose_output·envelope·tool_outputs/{search_clauses,get_clause,revision_chain} 등 04 문서 목록 그대로)와 같은 이름의 Pydantic 모델(rqa_common.models). 초안이 있으면 그것을 쓰고, 없으면 문서대로 만든다. 각 스키마마다 예제 JSON 1개(contracts/examples/).
- 개발 도구: pyproject.toml(파이썬 버전·도구는 02 문서대로), ruff, pytest, jsonschema 검사, Makefile 대상 lint · test · contracts · synth(이번엔 infra/cdk가 비어 있으면 "건너뜀"을 출력하고 성공). 패키지 관리 도구는 02 문서대로(uv 제안).
- .gitignore(cdk.out, .env*, cdk-outputs.json, 비공개 데이터 파일 패턴), docs/worklog.md(4칸 머리만).
- GitHub Actions는 PR 검사 1개만: lint·test·contracts (AWS 역할 없이). 배포 워크플로는 만들지 않는다.
하지 않을 것
- 기능 코드(수집·파싱·적재·에이전트·웹), CDK 스택(P01 몫), Aurora DDL(P01 몫), sources.yaml 내용 채우기(P02 몫)
- 2차 요소: parse-ci 워크플로, cdk-nag 게이트, OIDC 역할, 배포·평가 워크플로, promptfoo, Gateway·Policy 관련 파일
- 기존 시스템 코드나 비공개 데이터 반입

## 작업 목록
1. 문서를 읽고 만들 파일 목록 제시
2. 폴더 골격 + 각 폴더 README 한 줄(무엇이 들어가나)
3. CLAUDE.md
4. pyproject.toml · ruff · pytest 설정 · Makefile(lint/test/contracts/synth)
5. rqa_common 골격 + ID 헬퍼 + S3 키 빌더 + 단위 테스트(정상·오류 예 각 2개 이상)
6. contracts/ 스키마 + examples/ + 스키마로 예제를 검사하는 테스트
7. .gitignore · docs/worklog.md · PR 검사 워크플로 1개
8. make lint · make test · make contracts · make synth 실행 결과 확인

## 지킬 규칙
- 계약(스키마·ID·S3 경로·API 경로·CSV 칸) 이름을 04_contracts.md와 다르게 만들지 않는다. 문서가 모호하거나 바꿔야 할 것 같으면 멈추고 질문한다.
- 계정 ID·리전·ARN·시크릿·모델 ID를 코드에 하드코딩하지 않는다(설정·context·환경 변수로).
- 실제 AWS 호출·배포를 하지 않는다(자격 증명 없음). 테스트는 가짜 어댑터·moto로.
- 외부 규제 사이트를 호출하지 않는다.
- 모든 코드에 테스트를 붙인다. 작은 커밋(작업 1~2개당 1개), 브랜치 p00-kickoff, PR 1개.

## 끝났다는 증거
- make lint → 오류 0
- make test → 실패 0 (rqa_common ID·키 빌더 테스트 포함)
- make contracts → 모든 contracts/*.schema.json이 유효하고 examples/ 예제가 통과
- make synth → "infra/cdk 없음, 건너뜀"으로 성공 종료
- tree -L 1 결과가 정본 폴더 목록과 같음

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일 (파일·명령 결과)
2. 못 한 일 (이유)
3. 설계 문서와 다르게 한 곳 (문서·절·이유)
4. 다음 세션에 넘길 것 (P01이 알아야 할 것 위주)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: `contracts/`의 이름이 `04_contracts.md`·브리프 4절과 글자까지 같은가, CLAUDE.md에 하드코딩 금지·계약 변경 금지가 있는가.
- 머지 후 `docs/worklog.md`에 P00 줄을 남긴다.
