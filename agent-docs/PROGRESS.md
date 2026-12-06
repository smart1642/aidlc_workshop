# PROGRESS — 지금 상태 (단일 진실)

> 에이전트용. PR마다 갱신. "최근 변경"은 10줄만 유지(오래된 것은 지움, 기록은 CHANGELOG·git).

## 상태

| 항목 | 값 |
| --- | --- |
| 전제 | 1인 개인 프로젝트, **AI-DLC 없이** Claude Code(클라우드·로컬)로 개발하는 a 리포. AI-DLC 쪽은 비공개 b 리포 `smart1642/rqa-aidlc`(같은 출발점 `ed4c28f`에서 복제, D-105). 작업 흐름 `AGENTS.md` 6절(D-106), 코드·테스트 규칙 8절(D-107) |
| 제품 | rqa — 외부 규제 문서 Q&A (D-015). 받은 설계 묶음 v10·골든셋 v0.1 원본은 `inputs/`(보존, D-104), 대상 CSV는 `config/`. 사람용 요약 `docs/overview.md` |
| 순서 | 1차 P00~P09 → 2차 Q01~Q19 → 3차 R01~R19 → 실험 X01~X44(선택, `17-experiments.md`). 릴리즈 구분: 1차 끝 `v0.1.0` · 2차 끝 `v0.2.0` (D-098) |
| 단계 | 1차 구현 중. P00 머지(PR #13) · P01 머지(PR #14) · P02 머지(PR #15, D-112). **P03 날짜·결과 CSV(D-113) ∥ P04 파싱(D-114)** 병렬 구현 → 한 PR로 묶음: `rqa_common.dates`·`collect_result`(18칸 CSV)·`date_rules` 초안 / `ingest/parse/`(어댑터 4·분할 4방식·품질·`parser_version`·핸들러·Dockerfile). **P05 적재·KB·그래프 최소(D-115)** 구현: `ingest/manifest/`·`ingest/sfn/ingest.asl.json`·`glue/`(구간·행·그래프·curated·불변식·문서 쓰기·진입점)·`kg/ids.py`·KB·역할 5개·Glue 자산·`eval/kb_smoke.py`·`make export`·`restore`. 다음 카드 P06 |
| 리포 분리 | b 리포 생성·`main`·`develop` push 완료(이 세션). 태그 `design-baseline-v1` push·b 기본 브랜치 변경은 세션 프록시가 막아 사람이(H-52 · H-53). a용 AWS 계정은 H-54 |
| 스택 | 확정(D-021). P00이 만든 것: `pyproject.toml`·`uv.lock`·`Makefile`·CI `build-test`·`py39`. 핀은 `03-architecture.md` 2.3절(D-109). mypy 대상 3.10(D-109) |
| 릴리즈 | 없음 |
| 사람 할 일 | `HANDOFF.md` 0절 순서(H-52·53 → H-03·04·05 → H-06 → H-14), H-18(`pg` 필수 체크), 첫 배포 전 H-19~H-23, 첫 배포 S0 때 H-57~H-60, P02 PR 뒤 H-62, P02 배포 전 H-24·H-25·H-61, 배포 뒤 H-63 → H-27·H-29, P03 PR에서 H-65·H-30(초안 승인), P03 배포 뒤 H-64(단계 S2), P05 PR 뒤 H-75, P05 배포 전 H-70, 배포일 H-71 → H-72 → H-73 → H-32 → H-74 |

## 자동 검사 결과 (최신)

| 기준 | 명령 | 결과 |
| --- | --- | --- |
| 2026-12-06 P05, 클라우드 작업 트리(같은 도구 + 로컬 PostgreSQL 16, Docker 없음, AWS·모델·사이트 호출 0) | `make check` · `make test-py39` · `make test-pg`(DSN 로컬) · `make synth`(PHASE 1·2) | check: OK(테스트 1072개 통과·2개 건너뜀, 줄 커버리지 98.01%, 계약 136개, synth 스택 4개(`RqaData` KB·`RqaIngest` Glue·SF·Lambda 2개)·nag 경고 0, check-policy OK(430 파일), Markdown 0 issue) · py39: 389 통과·18 건너뜀(jsonschema 없는 계약 검사) · pg: 23 통과(92.37%) |
| 2026-12-06 P03, 클라우드(같은 도구, Docker 없음, 네트워크 호출 0) | `make check` · `make test-py39` · `python -m rqa_common.collect_result --rows tests/fixtures/collect_result/rows.json --out build/p03_rows.csv` | check: OK(테스트 760개 통과, 줄 커버리지 98.31%, 계약 124개, synth 스택 4개, check-policy OK(329 파일), Markdown 0 issue) · 3.9: 262 통과·4 건너뜀 · CLI: 5행, 종료 0, 첫 바이트 BOM·머리 18칸 계약 순서 |
| 2026-12-06 P04, 클라우드 작업 트리(같은 도구, Node 22.23.5 · npm 10.9.9, 네트워크 호출 0) | `make check` · `make test-py39` · `check-policy` · `lint-md` | check: OK(테스트 783개 통과·2개 건너뜀(엔진 스모크 2개, `KORDOC_CLI` 없음), 줄 커버리지 97.83%, synth 스택 4개) · py39: 191 통과·5 건너뜀 · check-policy OK(373 파일) · lint-md 0 issue. 로컬 Node 22에서 kordoc 실제 엔진으로 8개 영문 키 일치는 따로 봄 |
| 2026-12-06 P02, 클라우드(같은 도구 + 로컬 PostgreSQL 16, Docker 없음, 네트워크 호출 0 — 수집 테스트는 소켓 차단) | `make check` · `make test-py39` · `make test-pg` · `sample_s1.py` 재현 | check: OK(테스트 683개 통과, 줄 커버리지 98.43%, 계약 124개, synth 스택 4개·경고 0, check-policy OK, Markdown 0 issue) · 3.9: 190 통과·4 건너뜀 · pg: 4 통과(88.81%) · `s1_sample.csv`·`golden_docs.csv` 바이트 일치, `cli plan` 64행 = 자동 34 / 수동 30 |
| 2026-12-06 P01, 클라우드(같은 도구 + 로컬 PostgreSQL 16 · pgvector 0.6.0, Docker 없음) | `make check` · `make test-py39` · `make test-pg`(DSN 로컬) | check: OK(테스트 413개 통과, 줄 커버리지 99.30%, 계약 86개, synth 스택 3개·nag 경고 0, check-policy OK, Markdown 0 issue) · 3.9: 173 통과·2 건너뜀 · pg: 4 통과, `pg_local`·`migrate` 커버리지 88.81% |
| 2026-12-06 P00, 클라우드(uv 0.11.32 · CPython 3.12.13 · 3.9.25 · Node 22.23.5) | `make check` · `make test-py39` · `make audit` | check: OK(테스트 261개 통과, 줄 커버리지 99.86%, 계약 86개, synth 건너뜀, check-policy OK, Markdown 0 issue) · 3.9: 163 통과·1 건너뜀(jsonschema 없는 계약 모듈) · 취약점 0·check_deps OK |
| 2026-12-04 세션 브랜치, 클라우드(Node 24.22.3 · npm 12.2.1 · bun 1.4.4) | `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` | OK(33 파일) · 19 파일 0 issue |
| 같음, 임시 clone | 스크립트 자체 시험 + AI-DLC 2.11.3 시험 설치 | 아래 |
| 2026-12-04 rqa 초기 세팅, 클라우드 | `check-policy` · `lint-md` · gitleaks v8.30.1 `dir`·`git` · `aidlc --doctor` | OK(447 파일) · 20 파일 0 issue · no leaks(작업 트리, 기록 9커밋) · 0 problems(경고 2: 훅 미실행·aidlc/ 미커밋, 예상) |
| 2026-12-04 설계 기준선, 클라우드(Node 22.23.5 · npm 10.9.9) | `check-policy` · `lint-md` · 기준선 검사 스크립트(받은 문서 절 포인터·기준선 문서 사이 참조) | OK(463 파일) · 37 파일 0 issue · 포인터 오류 0(문서 16개). 단계별 PR 1~5 CI `policy`·`pr-rules` 초록 |
| 2026-12-05 설계 기준선 재검토, 클라우드 | `check-policy` · `lint-md` · 기준선 일관성 검사 스크립트(정의 안 된 `D`·`H` 참조, 닫힌 `DN` 참조, 남은 `OQ-`·옛 PR 단위·줄인 스택 이름, 깨진 링크·없는 문서 참조, 문서 사이 절 참조) | OK(466 파일) · 39 파일 0 issue · 실제 오류 0(남은 62건은 `변경 골든 C0n`·정규식·받은 문서 표시 설명 등 오탐) |

- 스크립트 자체 시험: 가짜 AWS 키·`.env`·`internal/`·승인 우회 대입·SHA 없는 Action·write 권한 → 모두 FAIL, 산문 속 변수 이름은 통과. 잘못된 PR 제목·브랜치(`inception/`·`feature/` 포함) FAIL.
- AI-DLC 2.11.3 시험 설치(임시 clone, aidlc-poc vendor 타르볼, 가이드 3절 순서): 체크섬 OK → `config --harness claude --mcp none` "configured … 2.11.3" → `--doctor` 0 problems·경고 2(훅 미실행·aidlc/ 미커밋, 예상) → `.gitignore`에 `BEGIN AI-DLC:gitignore` 블록만 추가, AGENTS.md 그대로 → `check-policy` OK(388 파일, 처음엔 런타임 문장 `sk-proj-management-dashboard` 오탐 → 패턴 40자 이상으로 고침) → Markdown 19 파일 0 issue. `.claude/settings*.json`의 `env`에 승인 우회 변수를 JSON으로 넣은 경우도 FAIL로 잡힘. VS Code에서 훅 승인·`/aidlc` 실행은 미확인(HANDOFF ⑧).
- 계정 ID 검사 자체 시험(임시 clone): ARN 안 실제 번호·JSON `accountId`·`AWS_ACCOUNT_ID=` → FAIL, 예시 2개·일반 12자리 숫자 → 통과.
- 골든셋 변환 검증: 바꾼 `build_golden.py`를 다시 돌리면 Q&A·날짜·변경 파일이 바이트까지 같고, 표본은 같은 행(코드 정렬 순서만 달라 재생성 순서로 저장). 내부 표현 점검 0건.
- CI: PR #2·`develop` 머지 뒤 `policy`(gitleaks 포함) 초록.

## 최근 변경

- P05(D-115): `common/rqa_common/lifecycle.py`·`thresholds.yaml` `load.*`·`kg.*`·`curated.*`·`ingest.*`·`kb.*` · `kg/ids.py`·`kg/schema/presence.schema.json`(kg 테스트 `kg/tests/`) · 계약 `kb_metadata` · `glue/`(windows·model·clause_rows·abox_load·curated_build·invariants·doc_load·load) + 시점 픽스처 10종 + pg 시험 · `ingest/manifest/handler.py`·`ingest/sfn/ingest.asl.json` · CDK KB(`constructs/kb.py`)·`sfn_ingest.py`·역할 5개·Glue 자산 `BucketDeployment`·`rqa-load`·파싱 이미지 Lambda·SSM 3개 · `build_lambdas.py` `manifest`·`build/glue` · `eval/kb_smoke.py`·`smoke_queries.yaml` · `scripts/ops/backup.py`·`make export`·`restore` · 기준선 03·04·07·13 보정 · H-70~H-75
- P03·P04 병합(D-114): `ingest/parse/pipeline.py` `final_dates`가 thresholds `dates.*`로 자르고 `limits`를 넘김(핸들러 1단계 포함, 상수 `TEXT_HEAD_CHARS`·`head_tail` 삭제) · `ingest/parse/__init__.py` `VERSION 0.2.0` + 잠금 지문 `aff6e67b0c888de4` · 파싱 테스트 기대값을 실제 날짜로(LAW_XML → `2024-07-01`·`effective`), 수집일 근거는 픽스처 `LAW_XML_UNDATED` · 기준선 07 §3 6단계 문구.
- P03(D-113): `common/rqa_common/dates.py`(일반 추출기 `GENERIC_RULES`·API 이름 표·`date_rules` 엔진·작은 CSS 선택자·`check_rules`·`explain`) · `common/rqa_common/collect_result.py`(`rows_for_run`·`to_csv`·`check_rows`·CLI `--rows`/`--run`) · `ingest/collect/pipeline.py`(본문 앞·끝을 `dates.*`로) · `ingest/collect/config.py`(로더가 `check_rules`) · `config/sources.yaml` `date_rules` 초안 6개(`approved: false`) · `config/thresholds.yaml` `dates.*` · 테스트 `tests/unit/test_dates.py`·`tests/unit/common/test_collect_result.py`·`tests/unit/ingest/test_dates_flow.py`, 픽스처 `tests/fixtures/collect_result/rows.json`. 기준선 보정: 06 10.1·10.2·10.4·10.5·11절.
- P04(D-114): `ingest/parse/`(어댑터·머리말·분할 4방식·키·품질·`parser_version`·파이프라인·CLI·핸들러·Dockerfile·`package-lock.json`) · `config/clause_rules.yaml`·`thresholds.yaml` `parse.*` · `eval/parse_report.py` · `docs/licenses.md` · CI 엔진 스모크 · 기준선 07·03·05 보정 · H-67~H-69
- P02(D-112): `config/sources.yaml`(15 출처)·`contracts/sources.schema.json`·`raw_meta.schema.json` · 매니페스트 `1.1`(첫 MINOR, history·`scripts/contract_compat.py`) · `eval/sample_s1.py`·`golden_docs.py`(바이트 재현) · `ingest/collect/`(core·store·robots·http·lawapi·targets·pipeline·handlers 4개·cli·manual_put) · `ingest/sfn/collect.asl.json` · `RqaIngest`(Lambda 4개·`rqa-collect`·역할 2개·SSM) · `make build-lambdas` · `rqa_common` S3·DynamoDB 어댑터 · `tests/live` 수동 스크립트 · `check-policy.sh` 8번. 기준선 보정: 06(스키마 버전·`api_not_configured`·`raw/` 대상·링크 규칙)·05 장부·03(zip 플랫폼·핀)·13(IAM).
- P01(D-110): `infra/cdk/`(Ctx·계정 가드·이름·태그·cdk-nag 경고만 래퍼·`roles.py`)·스택 `RqaSecurity`·`RqaNetwork`·`RqaData` · `AuroraDdl`(Provider + 핸들러, 번들은 synth 때) · `db/migrations/` 0001~0006·0009 + 롤백 · `rqa_common.adapters.pg_local` · `make synth`·`test-pg`·수명 대상 9개(`scripts/ops.sh`) · CI `pg` · Dependabot npm `/infra/cdk` · `check-policy.sh` 7번. 기준선 보정: 핀 표·SG 이름·라우팅 테이블·layer `base` 필수·nag 3.x 래퍼·수명 대상 시점(`03`·`13`).
- P00 바닥(D-109): uv 작업 공간·`Makefile`(sync·lint·fmt·typecheck·test·test-py39·contracts·synth·check·audit)·CI `build-test`·`py39`(setup-uv v9.0.0 SHA 고정)·Dependabot uv · `rqa_common` 11개 모듈(3.9 문법)·`config/thresholds.yaml` · 계약 스키마 11개 + 예제 21개 + `ids.json` · 폴더 골격 `.gitkeep` · `docs/worklog.md` · `check-policy.sh` 6번(픽스처) · `scripts/check_deps.py`. 기준선 보정: mypy 대상 3.10, P00 핀 표(`03-architecture.md` 2.1·2.3·2.4·7.3). 도구 입력 스키마 검사는 P06.
- 리포 분리(D-105~D-107): AI-DLC 쪽을 비공개 `rqa-aidlc`(b)로 복제(`main`·`develop`), 이 리포(a)에서 `.claude/`·`aidlc/` 삭제, 설치 안내·옛 결정 기록은 `archive/`로. `DECISIONS.md` 새로 씀(맨 위 현재 전제, 설계 D-번호는 그대로, 대체된 D-001·004·006·013 제외). `AGENTS.md`(1·6·8절)·`CONTRIBUTING.md`·기준선의 진행 방식 문장·사람용 문서·스크립트(type `aidlc`·우회 변수 검사 삭제)를 새 흐름에 맞춤. 리전은 서울 유지(해외 IP로 법제처·식약처 연결 실패 확인).
- 문서 정리(D-104): 받은 원본을 `docs/inputs/` → 루트 `inputs/`로 옮김(내용 그대로) · 사람용 문서를 설계 기준선에 맞춰 다시 씀(README·HANDOFF·DECISIONS-NEEDED·CONTRIBUTING·SECURITY·`docs/guide/` 3개·`docs/STRUCTURE.md`, 새 `docs/overview.md`) · 인덱스(INDEX·STRUCTURE·README·`inputs/README.md`)와 `AGENTS.md` 4절(문서 종류에 받은 원본) 정리. 리포 설정 상태를 GitHub API로 다시 봄: ruleset 없음·rebase 허용·auto-merge 꺼짐(H-03 그대로), 옛 초안 브랜치는 지워졌고 세션 브랜치 2개가 남음(H-05).
- 설계 기준선 2차 재검토(D-099~D-103): 6개 영역을 다시 읽어 문서 사이 모순·오류·빈칸 약 200건을 판정해 고침(정본 쪽으로 맞춤, D-102). 남은 사람 결정 3건 닫음 — DN-14 → D-099(폐지 규정도 과거 시점 질의에 답함, 사람 선택) · DN-71 → D-100(일과 뒤 `make pause`, Cognito User Pool은 `RqaData`) · DN-72 → D-101(이용 조건 확인된 출처만 발췌). 과도한 장치 정리(D-103: 권한 경계·prodlike·2차 알람·Q16 통계·`app.feedback`·`RqaAccess`·ABOUT 전체 실행 등).
