# 14 구현 계획·작업 단위

> 목적: 설계 기준선을 코드로 옮기는 순서. 작업 단위(P00~P08 → Q01~Q19 → R01~R18, 실험 X) 전체 표와 카드, 의존·병렬 규칙, 브랜치·PR 규칙, `/aidlc` 시작 문구, 사람이 할 일의 시점.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 작업 단위 전체 표(ID·목표·브랜치·의존·폴더·읽을 문서·증거·사람이 할 일) · 1차 카드 P00~P08 · 배포 확인 P09 요약 · 2차 Q01~Q19 카드 · 3차 R01~R18 표와 순서 · 실험 X 규칙 · 보강안 GR의 꽂을 작업 · 의존 그래프와 병렬 규칙 · 브랜치·PR·보고 규칙 · `/aidlc` 시작 문구 · 사람이 할 일의 시점 · 끝났는지 확인하는 법과 막혔을 때 규칙 | 요구·범위 본문(→ `01-requirements.md`) · 판정 통합과 임시 예외 해소 표(→ `02-resolutions.md`) · 스택·폴더 정본(→ `03-architecture.md`) · 계약(→ `04-data-model.md`·`05-contracts.md`) · 영역별 설계(→ `06-collect-dates.md`~`09-retrieval-agent.md`·`11-web.md`·`12-eval.md`) · 보강안 상세(→ `10-graphrag-review.md`) · 배포 명령·보안·비용(→ `13-infra-security-ops.md`) · 테스트 층과 픽스처(→ `15-test-strategy.md`) · 추적표(→ `16-traceability.md`) |

근거: 받은 prompts/README §1·§3~§6 · 받은 P00~P10 · 받은 13 §4·§5·§7 · 받은 14 §0·§1·§3·§4 · 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`) 0절·B17 · `AGENTS.md` 1·6·7 · `CONTRIBUTING.md` 0·1.2·2·3·4 · `docs/inputs/README.md` 2절 · `docs/guide/aidlc-setup.md` 5절 · D-013~D-018

## 0. 한눈에

| 항목 | 값 |
| --- | --- |
| 단위 | 작업 단위 하나 = AI-DLC intent 하나 = 브랜치 하나(`<종류>/<이름>`, `develop`에서 땀) = PR 하나(`develop` 대상, Squash) |
| 순서 | [1차] P00 → P01 → (P02 → P03) ∥ P04 → P05 → P06 → P07 · P08 → P09(사람의 배포 확인) → [2차] Q01 → Q19(의존 우선) → [3차] R01~R18 · 실험 X01~X40(선택) |
| 1차·2차 | 만드는 순서일 뿐이다. 최종 상태는 2차까지 다 들어간 것(받은 13 §4) |
| 사람 | `/aidlc`는 사람이 VS Code에서 연다. 질문·게이트 답과 승인은 사람이 한다. 클라우드 세션은 대신하지 않는다(`AGENTS.md` 6) |
| 에이전트 | 코드·단위 테스트·`cdk synth`까지. AWS 호출·배포·실제 모델 호출·규제 사이트 호출은 하지 않는다. 배포와 실제 호출은 사람이 로컬(WSL)에서 한다 |
| 계약 | ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸은 덧붙이기만. 바꿔야 하면 코드를 쓰지 않고 멈추고 묻는다 |
| 첫 입력 | `agent-docs/design/README.md` → 이 문서의 그 작업 카드 → 카드가 가리키는 영역 문서 → 계약 문서 → `15-test-strategy.md` |

## 1. 진행 방식

### 1.1 한 작업을 돌리는 순서

| 단계 | 누가 | 무엇 |
| --- | --- | --- |
| 1 | 사람 | `develop`을 최신으로 받고 작업 브랜치를 딴다(`feat/p02-collect` 꼴). 훅은 clone마다 켠다(`HANDOFF.md` ⑥) |
| 2 | 사람 | VS Code에서 9절 시작 문구로 `/aidlc`를 연다. 계획 크기(scope)는 AI-DLC가 고른다(9절) |
| 3 | 사람 + AI-DLC | 질문·게이트에 사람이 직접 답·승인한다. 기준선이 이미 답한 것은 다시 묻지 않고, 없거나 어긋난 것만 묻는다 |
| 4 | AI-DLC | 게이트 승인마다 커밋 1개(`aidlc(<label>): <단계> 승인`, 코드가 든 커밋은 `feat(<label>): …`)(`CONTRIBUTING.md` 2.1·2.2) |
| 5 | 에이전트 | 코드·단위 테스트·`cdk synth`까지 쓴다. 10절 검사 4개와 `bash scripts/check-policy.sh`·`bash scripts/lint-md.sh`가 통과해야 한다 |
| 6 | 사람 | PR 올리기 전에 `git fetch origin && git merge origin/develop`, diff 전체를 한 번 읽는다(리뷰어 없음, `CONTRIBUTING.md` 3) |
| 7 | 사람 | PR 제목은 커밋 형식(`feat(p02-collect): 수집 경로 추가`). 본문은 템플릿 칸 + 12절 보고 4칸. CI `policy`·`pr-rules` 초록이면 Squash 머지 |
| 8 | 사람 | 머지 뒤 `develop` 기준으로 다음 작업. 배포가 필요한 증거는 P09 순서로 사람이 WSL에서 확인한다 |

### 1.2 이 기준선의 위치

| 규칙 | 내용 |
| --- | --- |
| 정본 | 이 기준선은 `/aidlc` 산출물이 아니다(intent·게이트·audit 없음). intent의 첫 입력이다 |
| intent 산출물 | `aidlc/`의 intent 설계 산출물이 그 intent의 정본이다. 기준선과 다르게 정해지면 같은 PR에서 기준선을 고친다(`README.md` 2절, D-018) |
| 코드가 생기면 | `contracts/`·`db/migrations/` 코드가 정본, 받은 03·04는 참고(`02-resolutions.md` 1.2절) |
| 산출물 위치 | `aidlc/spaces/default/intents/<YYMMDD>-<label>/`. 받은 문서의 `aidlc-docs/`는 쓰지 않는다. P00은 `aidlc-docs/` 폴더를 만들지 않는다(받은 P00 폴더 목록에서 뺌) |
| 브랜치 종류 | `CONTRIBUTING.md` 1.2 표. AI-DLC intent는 `feat/`. 설정·CI만 바뀌는 일은 `chore/`지만, 아래 표는 코드가 함께 드는 intent라 `feat/`로 적는다. 종류는 PR 제목 접두사와 맞춘다 |
| 설정·CI 보강 | 스택이 정해지면 CI 빌드·테스트 잡·Dependabot·`.gitignore`·`.env.example`을 함께 맞춘다(`AGENTS.md` 2). P00이 한다(`03-architecture.md` 2.2절) |
| 한 일 기록 | `CHANGELOG.md` "미배포"(사람용) + `agent-docs/PROGRESS.md` "최근 변경" 10줄(`AGENTS.md` 4). 측정값·문턱값 변경·실험 결과는 `docs/worklog.md`(위치는 `03-architecture.md` 10절 OQ-1 추천, 결정 필요) |

## 2. 작업 단위 전체 표

브랜치 이름은 추천이다(영문 소문자·숫자·`-`·`.`). 읽을 기준선 문서는 번호만 적는다(`06` = `06-collect-dates.md`). 모든 작업은 먼저 `README.md`(기준선)와 `02`를 읽는다. 증거는 한 줄 요약이고 전체는 카드(4·6절)와 각 영역 문서의 "수용 기준"이다.

### 2.1 [1차] P00~P09

| ID | 목표 | 브랜치 | 의존 | 건드리는 폴더 | 읽을 기준선 문서 | 끝났다는 증거 | 사람이 할 일 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P00 | 바닥: 스택 확정·폴더 골격·공통 패키지·contracts·검사 명령·CI 빌드 잡 | `feat/p00-kickoff` | 없음 | 루트 · `common/` · `contracts/` · `tests/` · `docs/` · `.github/` | 01 · 03 · 04 · 05 · 15 | `make lint`·`test`·`contracts` 오류 0, `make synth` 건너뜀으로 성공 | 스택 확정 게이트 승인 · 계획 이름 확인 |
| P01 | CDK 앱 + Security·Network·Data(1차 최소) + 1차 DDL | `feat/p01-infra-base` | P00 | `infra/cdk/` · `db/migrations/` | 03 · 04 · 13 | `make synth` 3스택, 불변식 테스트(NAT 0·IGW 0·Aurora 최소 0 ACU), 모든 `.sql`에 짝 `_rollback.sql` | AWS 계정 준비 시작(7절) |
| P02 | 수집: `sources.yaml`·표본·수집 Lambda·판정·레지스트리·수집 SF | `feat/p02-collect` | P01 | `ingest/collect/` · `ingest/sfn/` · `config/` · `eval/sample_s1.py` · `infra/cdk/` · `tests/live/` | 06 · 04 · 05 · 13 | 판정·해시·키·매니페스트·표본 테스트 통과(네트워크 0), `sample_s1.py` 두 번 같은 결과, `make synth` IngestStack 포함 | 허브 처리 질문 답(12절) |
| P03 | 날짜 식별·근거 계층·결과 CSV 18칸 | `feat/p03-dates-csv` | P02 | `common/rqa_common/` · `ingest/collect/` | 06 · 05 | 근거 계층 6단계·`check_needed` 코드별 테스트, CSV 헤더 18칸·BOM, 날짜 또는 `check_needed` 없는 행 0 | `date_rules` 승인(PR 리뷰 때) |
| P04 | 파싱: 어댑터·조항 분할·품질 검사·파싱 Lambda·컨테이너 정의 | `feat/p04-parse` | P00 | `ingest/parse/` · `config/clause_rules.yaml` · `tests/golden/parse/` | 07 · 04 · 05 | 어댑터·분할·검사 테스트 통과, 로컬 파싱으로 `blocks`·`clauses`·`report` 생성·스키마 통과, 같은 입력 두 번 `parser_version`·`text_sha` 같음 | 파싱 골든셋 원문 구하기(있으면) |
| P05 | 적재 SF·Glue `rqa-load`·curated·KB·그래프 최소(간선 3종) | `feat/p05-ingest-kb-graph` | P01 · P04 | `glue/` · `kg/` · `ingest/manifest/` · `ingest/sfn/` · `infra/cdk/` · `eval/kb_smoke.py` | 07 · 08 · 04 · 10 · 13 | 변환·구간·간선·사이드카 테스트(구간 겹침 0·현행 판 1개), `make synth` KB·SF·Glue 포함 | 보강안 결정 반영(8절) |
| P06 | 에이전트: 도구 3개·Strands 에이전트·인용 검증·Runtime·AgentStack | `feat/p06-agent` | P05 | `tools/` · `agent/` · `config/models.yaml` · `infra/cdk/` | 09 · 08 · 05 · 10 | 도구 3개·인용 검증·필터 강제·`cannot_answer` 테스트, 가짜 모드 CLI가 `compose_output` 통과 JSON 출력, `make synth` AgentStack 포함 | 인증 방식 확인(Cognito + JWT) |
| P07 | 웹: FastAPI·SSE·SPA 최소·WebStack | `feat/p07-web` | P03 · P06 | `web/api/` · `web/spa/` · `infra/cdk/` | 11 · 05 · 06 | SSE 순서·ping·401·CSV(18칸·BOM) 테스트, SPA 빌드(`dangerouslySetInnerHTML` 0), `make synth` WebStack 포함 | — |
| P08 | 평가: 골든셋 3종 형식·검사기·실행기·LLM 채점·날짜 대조 | `feat/p08-eval` | P06 (P03 함수 사용) | `eval/` · `tests/golden/` · `config/` | 12 · 15 · 04 | 지표·`check_gold`·채점 파싱·날짜 대조 테스트, `make check-gold`·`eval-qa`·`eval-dates` 가짜 모드 | 골든셋 확인(7절) |
| P09 | 사람의 배포 확인(S0~S9) | 없음(사람, WSL) | P00~P08 머지 | 로컬(`cdk-outputs.json` 등 커밋 금지) | 13 6절 · 01 7절 | 단계마다 증거 확인, 수치를 `docs/worklog.md`에 | 전부(5절) |

### 2.2 [2차] Q01~Q19

의존이 우선이고, 그다음 받은 P10 표 순서다(3.3절). "받은 문서" 이름은 기준선 번호로 바꿨다(`06_collect` → `06`, `10_web` → `11`, `11_eval_ops` → `12`, `05_iac_cdk` → `13`·`03`, `04_contracts` → `05`).

| ID | 목표 | 브랜치 | 의존 | 건드리는 폴더 | 읽을 기준선 문서 | 끝났다는 증거 | 사람이 할 일 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | 사유 요약: LLM 요약 + 인용 대조(8자 이상, 원문 글자 그대로) + 별도 검증 호출(CORRECT·WRONG·UNSURE) | `feat/q01-reason-summary` | P03 | `ingest/collect/` · `common/` · `config/` | 06 · 05 | 인용 대조 통과율 측정값, WRONG은 버려지고 UNSURE는 `check_needed=unsure` | 통과율 확인 |
| Q02 | 가짜 개정·차단 대응 전부(급감 20%·조용한 정정 `.r2`·과거 해시 찾기·연속 실패 백오프) | `feat/q02-collect-guards` | P02 | `ingest/collect/` · `config/sources.yaml` | 06 | 규칙별 단위 테스트, 표본 재실행 시 가짜 새 판 0 | `.r2` 승인 경로 결정(12절), `robots_override` 예외 PR 판단 |
| Q03 | Playwright Lambda(컨테이너, 폰트·`wait_for`) | `feat/q03-playwright` | P02 | `ingest/collect/` · `infra/cdk/` | 06 · 13 | 브라우저 필요 기관 1건씩 자동 수집 | 컨테이너 빌드·실사이트 확인 |
| Q04 | 247건 전체 날짜 식별 + EventBridge Scheduler 일정 실행 | `feat/q04-collect-all` | P03 · Q02 | `ingest/collect/` · `ingest/sfn/` · `infra/cdk/` | 06 · 13 | 247행 CSV, 기관별 추출률·걸린 시간 기록 | 비용을 잰 뒤 Scheduler 켜기 |
| Q05 | Harness 수집 에이전트(SF `invokeHarness`, 실패 시 AI 보완) | `feat/q05-harness` | Q03 | `ingest/collect/` · `ingest/sfn/` · `infra/cdk/` | 06 · 09 · 13 | CDK 한 번 배포해 보고 되면, 보완 결과가 manual과 구분 표시 | 배포 시험(안 되면 제외) |
| Q06 | 파싱: 스캔 Textract(SF 비동기, `_ocr/` 재사용) · 표 규칙 전부 | `feat/q06-ocr-tables` | P04 | `ingest/parse/` · `ingest/sfn/` · `infra/cdk/` | 07 | 스캔 섞인 PDF 골든셋 통과, 스로틀 시 동시 수 낮춤 | Textract 한도 확인 |
| Q07 | parse-ci(GitHub Actions, AWS 없이 파싱 골든셋 회귀) + 일반 규칙 대체 경로 | `feat/q07-parse-ci` | P04 · P08 | `.github/workflows/` · `tests/golden/parse/` · `ingest/parse/` | 07 · 12 · 15 | 기준 미달 PR이 실패 | 파싱 골든셋 6~8개 정답 검수 |
| Q08 | 적재: Map B(조항 비교·`clause_change`) + Glue 3종 분리 | `feat/q08-compare-glue` | P05 | `ingest/compare/` · `glue/` · `db/migrations/` · `infra/cdk/` | 07 · 08 · 04 | 판 2개 문서의 `change_type` 산출, `rqa-load`와 같은 결과(지문 대조) | 배포 확인 |
| Q09 | 적재 게이트 전부(10% 감소 보류·지문·일일 한도) + 개정 알림 SNS + 무효화 | `feat/q09-load-gates` | Q08 | `ingest/sfn/` · `glue/` · `infra/cdk/` | 07 · 12 · 13 | 게이트별 테스트, 실질 변경 있을 때만 메일 | 알림 메일 1통 확인 |
| Q10 | 그래프: YAML TBox + `tbox.py` 지도, 간선 ISSUED_BY·REPLACES·REFERENCES·ABOUT, 판 유효 구간 전부 | `feat/q10-graph-tbox` | Q08 | `kg/` · `tools/graph/` · `db/migrations/` | 08 · 10 | 적재 게이트 0건, REFERENCES·ABOUT 표본 정밀도 기록 | 표본 20건 판정 · 포함 여부 결정 |
| Q11 | 검색: 도쿄 Cohere 리랭크(폴백 포함) · 번역 질의 튜닝 · 중복 접기 · `codes` 필터 | `feat/q11-retrieval` | P06 | `tools/search/` · `agent/` · `infra/cdk/` | 09 · 10 | 리랭크 앞뒤 r@5 비교, `rerank_fallback` 비율 기록 | 도쿄 모델 접근 확인 |
| Q12 | 에이전트: Strands Graph 6노드 + 호출 예산 | `feat/q12-agent-graph` | P06 · Q11 | `agent/` | 09 · 10 | 질문 유형 4종 각 1개 인용 답, 라우터 재현율 측정 | 질문 점검 |
| Q13 | 도구 10종 Lambda 2개 + Gateway(MCP) + Policy(Cedar) | `feat/q13-gateway-tools` | Q12 · Q10 | `tools/` · `agent/` · `infra/cdk/` | 09 · 13 | 도구마다 정상·0건 1회, 허용·거부 시험 기대대로 | 배포 시험(CDK 지원 확인) |
| Q14 | Guardrails(Standard) · Memory | `feat/q14-guardrails-memory` | Q12 | `agent/` · `infra/cdk/` | 09 · 10 | 골든셋 정상 질문 차단 0, 대화 이어가기 1회 | 배포 확인 |
| Q15 | 웹 2차: 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과·관리(보기만) | `feat/q15-web-phase2` | P07 · Q08 | `web/api/` · `web/spa/` · `infra/cdk/` | 11 | 화면별 E2E 1회, 접근성 메모 항목 확인 | 화면 확인 |
| Q16 | 평가 지표 전부(언어별·유형별·엄격/관대·MRR·r@30·신뢰구간·검정) + promptfoo 인젝션 + 그래프 사용률 | `feat/q16-eval-full` | P08 · Q12 | `eval/` · `tests/golden/` | 12 · 10 | 보고서에 지표 전부, 인젝션 세트 20~30개 결과 | 실행·비용 승인 |
| Q17 | GitHub Actions CI/CD(OIDC 역할, PR: gitleaks·synth+cdk-nag·parse-ci / main: 배포·평가 게이트) + 권한 경계 | `feat/q17-cicd` | Q07 · Q16 | `.github/workflows/` · `infra/cdk/` · `eval/` | 13 · 12 | PR 검사 통과, main 평가 기준 미달 시 릴리즈 멈춤 | 경계 부트스트랩 · 기준값 결정 |
| Q18 | ObservabilityStack(대시보드·알람) + 운영 멈춤 장치(`result_code`·잠금) + 반출 스크립트 | `feat/q18-observability` | P05 · P06 | `infra/cdk/` · `eval/` | 13 · 12 | 알람 1회 발생 시험, 반출 1회 실행 | 배포·알람 시험 |
| Q19 | 패턴 승인 화면(`date_rules` 초안 검토) | `feat/q19-pattern-approval` | Q15 | `web/` · `config/sources.yaml` | 06 · 11 | 화면에서 승인 → PR 후보 생성 | PR로 `approved: true` |

### 2.3 [3차] R01~R18

받은 14 §1의 작업이다. 읽을 문서와 폴더는 근거 열의 영역 문서로 읽는 이 기준선의 정리다(추정).

| ID | 목표 | 브랜치 | 의존 | 건드리는 폴더 | 읽을 기준선 문서 | 끝났다는 증거 | 사람이 할 일 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R01 | 후보 탐색(S3 단계): `discovery` 칸·`meta.source_candidate`·`topics.yaml` 관련도로 새 문서 후보 | `feat/r01-candidate-discovery` | Q05 · Q15 | `ingest/` · `config/` · `db/migrations/` | 06 · 08 · 04 | 후보 10건 이상이 검토함에 뜸, 승인 후보가 `sources.yaml` PR로 나감 | 후보 승인 |
| R02 | A2A: 수집 에이전트 ↔ Q&A 에이전트 | `feat/r02-a2a` | Q05 · Q13 | `agent/` · `ingest/collect/` · `infra/cdk/` | 09 · 06 | A2A 호출 1회 왕복, 권한은 Cedar로 제한 | 배포 시험 |
| R03 | 실행 이력 레이크: S3 Tables `crawl_history`·`parse_snapshot` + Athena + 적재 지문 | `feat/r03-history-lake` | Q09 | `infra/cdk/` · `glue/` | 04 · 07 · 13 | 과거 시점 조회 1회, 지문 대조로 적재 게이트 동작 | 서울 리전·요금 확인 |
| R04 | 막힌 호스트 시간 간격 재시도(6 → 12 → 24 → 48 → 72시간) | `feat/r04-host-retry` | Q02 · Q04 | `ingest/collect/` | 06 | 호스트 상태 표에 재시도 시각, 시험 입력으로 단계별 동작 | — |
| R05 | 개정 중요도: `clause_change`를 규칙 + LLM으로 높음·보통·낮음 분류 | `feat/r05-revision-importance` | Q08 · Q09 | `ingest/compare/` · `agent/` | 07 · 08 | 판정 근거(인용) 첨부, 표본 20건 사람 대조 정밀도 기록 | 표본 대조 |
| R06 | 파서 비교 실습: KB 기본 파서·FM 파서·Docling·로컬 파서를 파싱 골든셋으로 비교 | `feat/r06-parser-compare` | Q07 | `ingest/parse/` · `tests/golden/parse/` | 07 · 12 | 파서별 경계 F1·누락·표 불일치 표 1장 | 실행 |
| R07 | 비교 KB: S3 Vectors 기반 `rqa-kb-compare` + API `kb=compare` + 웹 토글 | `feat/r07-compare-kb` | Q11 | `infra/cdk/` · `tools/search/` · `web/` | 04 · 05 · 09 · 11 | 같은 골든셋을 main·compare로 돌린 r@5·비용 비교 | 배포·실행 |
| R08 | 임베딩·KB 비교: Titan V2 대 한국어 특화 모델(X06a·X06b·X25) | `feat/r08-embedding-compare` | R07 | `eval/` · `config/` | 09 · 12 | 언어별 r@5·MRR 표 | 모델 라이선스 확인 |
| R09 | `EQUIVALENT_TO` 간선(기관 간 같은 주제 규정, 규칙 + 사람) | `feat/r09-equivalent-edge` | Q10 | `kg/` | 08 | 표본 20쌍 정밀도 0.75 이상 기록 뒤 `enabled` 결정 | 표본 판정 |
| R10 | 그래프 되돌리기 + 무효화 정리 | `feat/r10-rollback-invalidate` | Q09 · Q10 | `glue/` · `kg/` · `ingest/compare/` | 07 · 08 | 일부러 넣은 잘못된 판을 무효화 → 사슬이 원래대로, 정정 메일 1통 | 시험 판 넣기 |
| R11 | 모델 비교: SSM `/rqa/models/{node}`만 바꿔 노드별 조합 비교 | `feat/r11-model-compare` | Q16 | `eval/` · `config/` | 09 · 12 | 조합별 점수·지연·비용 표 | 실행·비용 승인 |
| R12 | 온라인 평가: AgentCore Evaluations를 실제 질문 표본(10%)에 상시 적용 | `feat/r12-online-eval` | Q16 · Q18 | `infra/cdk/` · `eval/` | 12 · 13 | 대시보드에 일별 점수, 기준 미달 알람 1회 시험 | 서울 리전·요금 확인 |
| R13 | 업로드: PDF·HWPX → `upload/` → `trust=untrusted` → 같은 파이프라인 | `feat/r13-upload` | Q14 · Q15 | `web/` · `ingest/` | 11 · 04 · 13 | 업로드 1건이 검색·인용까지 | 시험 업로드 |
| R14 | 모델 관리 고도화: 관리 화면에서 모델 바꾸기(allowlist 검증, SSM 쓰기, 변경 이력) | `feat/r14-model-admin` | Q15 | `web/` · `config/` | 11 · 09 · 05 | 허용 목록 밖 모델 거부, 변경 기록 남음 | 허용 목록 결정 |
| R15 | 웹 날짜 선택·비교 보기: 기준 시점(`as_of`) 직접 고르기, 두 시점 답 나란히 | `feat/r15-asof-picker` | Q15 | `web/` | 11 · 09 | 같은 질문을 두 시점으로 물어 다른 인용이 나옴 | 화면 확인 |
| R16 | 비용 레이어 L0~L8(CDK context로 켜고 끄기, VPC 없는 서버리스) | `feat/r16-cost-layers` | Q18 | `infra/cdk/` | 13 | 레이어별 배포·삭제 시간과 하루 비용 기록 | 배포·비용 기록 |
| R17 | 로컬 구성: docker compose(core·app·batch), `llm-proxy`, `config/runtime.{local,hybrid-kb}.yaml`, 어댑터 | `feat/r17-local-stack` | R16 | `local/` · `config/` · `common/` | 03 · 13 | 같은 골든셋이 `aws`·`hybrid-kb`·`local` 3 프로필에서 돎 | 로컬 실행 |
| R18 | 반출·재현: Aurora·레지스트리·S3를 반출해 로컬에서 다시 띄우기 | `feat/r18-export-repro` | R17 | `local/` · `eval/` | 04 · 13 | 반출본으로 로컬 결과 CSV·답이 AWS판과 같음 | 반출 실행 |
