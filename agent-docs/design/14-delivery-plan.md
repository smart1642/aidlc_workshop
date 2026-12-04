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
| P02 | 수집: `sources.yaml`·표본·수집 Lambda·판정·레지스트리·수집 SF | `feat/p02-collect` | P01 | `ingest/collect/` · `ingest/sfn/` · `config/` · `eval/sample_s1.py` · `infra/cdk/` · `tests/live/` | 06 · 04 · 05 · 13 | 판정·해시·키·매니페스트·표본 테스트 통과(네트워크 0), `sample_s1.py` 두 번 같은 결과, `make synth` IngestStack 포함 | 허브 처리 질문 답(13절) |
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
| Q02 | 가짜 개정·차단 대응 전부(급감 20%·조용한 정정 `.r2`·과거 해시 찾기·연속 실패 백오프) | `feat/q02-collect-guards` | P02 | `ingest/collect/` · `config/sources.yaml` | 06 | 규칙별 단위 테스트, 표본 재실행 시 가짜 새 판 0 | `.r2` 승인 경로 결정(13절), `robots_override` 예외 PR 판단 |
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

## 3. 의존과 병렬

### 3.1 의존 그래프 (1차 + 2차)

근거: 받은 prompts/README §1 · 받은 P10 · 받은 13 §4. 3차 R의 의존은 2.3절 표와 11절이다.

```mermaid
graph LR
  P00 --> P01
  P01 --> P02
  P02 --> P03
  P00 --> P04
  P01 --> P05
  P04 --> P05
  P05 --> P06
  P03 --> P07
  P06 --> P07
  P06 --> P08
  P03 -.-> P08
  P03 --> Q01
  P02 --> Q02
  P02 --> Q03
  P03 --> Q04
  Q02 --> Q04
  Q03 --> Q05
  P04 --> Q06
  P04 --> Q07
  P08 --> Q07
  P05 --> Q08
  Q08 --> Q09
  Q08 --> Q10
  P06 --> Q11
  P06 --> Q12
  Q11 --> Q12
  Q12 --> Q13
  Q10 --> Q13
  Q12 --> Q14
  P07 --> Q15
  Q08 --> Q15
  P08 --> Q16
  Q12 --> Q16
  Q07 --> Q17
  Q16 --> Q17
  P05 --> Q18
  P06 --> Q18
  Q15 --> Q19
```

그림과 같은 내용(글자 대체):

```text
[1차] P00 → P01 → P02 → P03 → P07
                          P00 → P04 → P05(P01도 필요) → P06 → P07(P03도 필요)
                                                         P06 → P08 (P03의 결과 CSV 함수를 씀, 점선)
      P02 ∥ P04, P07 ∥ P08 은 병렬 가능(폴더가 다를 때만)
[2차] Q01←P03   Q02←P02   Q03←P02   Q04←P03·Q02   Q05←Q03
      Q06←P04   Q07←P04·P08   Q08←P05   Q09←Q08   Q10←Q08
      Q11←P06   Q12←P06·Q11   Q13←Q12·Q10   Q14←Q12
      Q15←P07·Q08   Q16←P08·Q12   Q17←Q07·Q16   Q18←P05·P06   Q19←Q15
[3차] 순서 제안은 11.2절
```

### 3.2 병렬 규칙

| 규칙 | 내용 |
| --- | --- |
| 병렬 조건 | 다른 폴더만 건드리는 작업끼리만 병렬로 진행한다. 1차는 P02 ∥ P04, P07 ∥ P08(받은 prompts/README §1). (추정: 충돌을 줄이는 가장 단순한 규칙) |
| 같이 고치지 않는 파일 | `infra/cdk/app.py`와 `contracts/`는 두 작업이 동시에 고치지 않는다(받은 prompts/README §1). `infra/cdk/stacks/`의 같은 스택 파일도 마찬가지다(P02가 IngestStack을 처음 등록하고 P05가 같은 스택에 덧붙임, 받은 P02) |
| 병렬하지 않는 것 | 같은 intent 안의 단계, 서로 의존하는 작업, `db/migrations/`의 같은 번호 대역을 쓰는 작업, `config/sources.yaml`을 같이 고치는 작업(P02·Q02·Q19) |
| 합치는 법 | 먼저 머지된 쪽 위에 나머지가 `git fetch origin && git merge origin/develop` 하고 CI를 다시 통과시킨다(`CONTRIBUTING.md` 3). 충돌이 계약에 걸리면 멈추고 묻는다 |

### 3.3 2차 순서와 받은 판단 B17

| 항목 | 내용 |
| --- | --- |
| 기본 | 2차는 "의존이 우선, 그다음 받은 P10 표 순서(Q01 → Q19)"(받은 13 §4 · 받은 P10 첫 줄). 받은 P10 표는 위에서 아래로 가면 모든 의존이 먼저 끝나 있다 |
| 받은 판단 B17 | "평가 → 검색 → 적재 → 그래프 → 에이전트 → 안전 → 수집 → 웹 → 운영" 제안. 이유는 "재는 장치를 먼저". 0절은 "추천대로"다 |
| 충돌 | 받은 13 §4는 "Q01 → Q19 (의존 순서)". 우선순위 사슬상 13이 위이므로 기본은 Q01 → Q19(`02-resolutions.md` 9절 OQ-1) |
| 의존으로 본 B17의 한계(추정) | B17의 묶음을 Q로 옮기면 평가 = Q16(+Q07), 검색 = Q11, 적재 = Q06·Q08·Q09, 그래프 = Q10, 에이전트 = Q12·Q13, 안전 = Q14, 수집 = Q01~Q05, 웹 = Q15·Q19, 운영 = Q17·Q18이다. "평가를 맨 앞"으로 두면 Q16이 Q12보다 먼저가 되어 의존(P08·Q12)을 어긴다. Q07(P04·P08 의존)만 앞으로 올 수 있다 |
| 허용되는 재배열(추정) | 의존을 어기지 않는 범위의 재배열만 가능하다. 예: 수집 묶음(Q01~Q05)은 P02·P03 이후라면 뒤로 미룰 수 있다. 어느 순서로 갈지는 사람이 Q01 시작 전에 정한다(13절 OQ-1) |
| CDK phase | Q 항목을 시작하면 `-c phase=2`(받은 13 §4). 기능 스위치는 받은 05 §2.2(`13-infra-security-ops.md`) 그대로 |

## 4. 1차 작업 카드 P00~P08

모든 카드 공통(받은 prompts/README §3·§6 · 받은 P0N "지킬 규칙"):

| 규칙 | 내용 |
| --- | --- |
| 먼저 읽기 | 기준선 `README.md` → 카드의 문서 → 계약(`04`·`05`) → `15`. 받은 문서끼리 다르면 `02-resolutions.md`의 사슬. 다 읽기 전에는 코드를 쓰지 않고, 읽은 뒤 만들 파일 목록을 10줄 안으로 먼저 보인다 |
| 계약 | 이름·키·칸을 받은 04·03과 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다 |
| 하드코딩 금지 | 계정 ID·리전·ARN·시크릿·모델 ID·User Pool ID는 context·환경 변수·SSM·스택 출력으로 |
| 호출 금지 | 실제 AWS·모델 호출, 배포, 규제 사이트 호출을 하지 않는다. 테스트는 가짜 어댑터·moto·픽스처로 |
| 테스트 | 모든 코드에 테스트. 작은 커밋(게이트 승인마다 1개). `.only(`·조건 없는 `.skip(` 금지 |

### 4.1 P00 바닥

| 항목 | 내용 |
| --- | --- |
| 목표 | 다음 작업들이 계약을 깨지 않고 덧붙일 수 있는 바닥 |
| 할 것 | 스택 확정(P00 intent 설계 단계에서 사람이 게이트로, 추천은 `03-architecture.md` 2.1절) · 매니페스트·빌드 설정(루트 `pyproject.toml`·`uv.lock`·`Makefile`·ruff·pytest) · CI 빌드·테스트 잡(기존 `policy`·`pr-rules`는 그대로) · Dependabot 앱 생태계 · `.gitignore` 보강 · `.env.example` · 정본 폴더 골격(빈 폴더는 README 한 줄 또는 `.gitkeep`) · `rqa_common` 골격(`envelope`·`errors`·`models`(SSM 모델 설정 전용)·`schemas`(Pydantic 계약 모델)·`logging`·`codes`·`ports`·`adapters`) + ID 헬퍼(`clause_key`·`clause_ver_id`·`version_id` 형식 검사) + S3 키 빌더(`raw/`·`parsed/`·`curated/kb/`·`manifests/`·`staging/`·`kg/`) · `contracts/` 1차 스키마 전부 + `examples/` · `make` 대상 `lint`·`test`·`contracts`·`synth`(`infra/cdk`가 비면 "건너뜀"으로 성공) · `docs/worklog.md` 머리(위치는 `03-architecture.md` 10절 OQ-1 추천) |
| 하지 않을 것 | 기능 코드 · CDK 스택·Aurora DDL(P01) · `sources.yaml` 내용(P02) · 2차 요소(parse-ci·cdk-nag·OIDC 역할·배포·평가 워크플로·promptfoo·Gateway·Policy 파일) · 비공개 데이터·기존 시스템 코드 반입. 받은 P00의 AI-DLC 설치·`CLAUDE.md` 작성·gitleaks 워크플로 추가는 이미 되어 있어 뺀다(`docs/inputs/README.md` 2절, D-013·D-017). `CLAUDE.md`는 import만이라 고치지 않는다 |
| 먼저 읽을 것 | `01` · `03`(2·3·5·7절) · `04` · `05` · `15` · 받은 P00 · 받은 12 #9(`rqa_common.schemas`가 Pydantic 계약 모델, `models`는 SSM 설정 전용) |
| 산출물 | `03-architecture.md` 3절 트리에서 `[P00]`로 표시된 폴더·파일 · `contracts/*.schema.json`·`contracts/examples/` · `tests/unit/` |
| 끝났다는 증거 | `make lint` 오류 0 · `make test` 실패 0(ID·키 빌더 테스트 정상·오류 각 2개 이상) · `make contracts` 스키마 유효 + 예제 통과 · `make synth` 건너뜀 성공 · 폴더 목록이 3절 트리와 같음 · CI 빌드·테스트 잡 초록 |
| 다음에 넘길 것 | `make` 대상 이름 확정(받은 prompts/README §4는 제안, P00이 확정) · 스택 값과 버전 고정(`03-architecture.md` 2.3절) · 계약 원천 방향 한 줄(스키마 파일이 정본, 같은 문서 보강 제안 ②) · 폴더 경계 검사 여부(보강 제안 ③) |

### 4.2 P01 CDK 앱과 기반 스택

| 항목 | 내용 |
| --- | --- |
| 목표 | CDK(Python) 앱 골격 + 1차 최소 SecurityStack·NetworkStack·DataStack, `make synth` 통과 |
| 할 것 | `infra/cdk/` 앱(`app.py`·`cdk.json`·`config.py`의 `Ctx`·`stacks/`·`tests/`), 스택 이름 `RqaSecurity`·`RqaNetwork`·`RqaData`와 context 키 표 · 계정·`allowed_accounts`는 context로만 · Network: Aurora 전용 VPC·격리 서브넷 2개·S3 게이트웨이 엔드포인트·보안 그룹, NAT·IGW·퍼블릭 서브넷·인터페이스 엔드포인트 0 · Data: S3 버킷(SSE-KMS·Bucket Key), Aurora PostgreSQL Serverless v2(최소 0 ACU, Data API), DynamoDB 레지스트리, DB 사용자 시크릿, DDL 적용 커스텀 리소스 · `db/migrations/` 1차 스키마(`meta`·`kg`·`review`·`app`·`bedrock_integration`) + 짝 `_rollback.sql` · `make synth`가 테스트 전용 자리표시 값(`SYNTH_ACCOUNT`)을 넘김, `make outputs` 대상(실행은 사람) · `aws_cdk.assertions` 불변식 테스트 |
| 하지 않을 것 | AgentStack·IngestStack·WebStack(P02·P05·P06·P07) · ObservabilityStack(Q18) · Bedrock KB(P05) · S3 Vectors 비교 KB(R07) · S3 Tables(R03) · `RqaAccess` · OIDC 역할·권한 경계·cdk-nag·CI 배포(Q17) · WAF·Neptune·OpenSearch·Aurora DSQL·NAT · `fromLookup` |
| 먼저 읽을 것 | `03`(2·3절) · `04` · `13`(1~4·6절) · 받은 P01 · 받은 05 §1·§2·§3·§4 · 받은 03(Aurora·레지스트리) · `03-architecture.md` 10절 OQ-3(권한 경계 정책 생성 시점) |
| 산출물 | `infra/cdk/`(앱·3 스택·테스트·README에 배포 순서 3줄) · `db/migrations/*.sql`·`*_rollback.sql` |
| 끝났다는 증거 | `make synth` 3 스택 합성(`cdk.out`에 템플릿 3개) · `make test` 불변식 통과(NAT 0·IGW 0·Aurora 최소 0 ACU·Data API 켜짐·버킷 퍼블릭 차단·암호화) · 12자리 계정 값이 `infra/cdk`에 없음(테스트 자리표시 제외), 리전 문자열은 `Ctx` 기본값 한 곳 · 모든 `.sql`에 짝 `_rollback.sql` · 모든 리소스에 태그 `project=rqa` |
| 다음에 넘길 것 | 스택 출력 이름 · 커스텀 리소스 주의점 · 배포는 P09 S0(Security → Network → Data 순) |

### 4.3 P02 수집

| 항목 | 내용 |
| --- | --- |
| 목표 | 1차 범위의 규칙 수집 경로: `sources.yaml`·표본·수집 Lambda·판정·레지스트리·`raw/`·매니페스트·수집 SF |
| 할 것 | `config/sources.yaml` 스키마·로더·검증(없는 URL을 지어내지 않음) · `eval/sample_s1.py`(기관 8개 층, 층별 건수, `site_code` 순 등간격, 고정 시작점, `--per-site`)와 `config/s1_sample.csv` 대조 테스트 · `ingest/collect/` 수집 Lambda(출처별 fetch, 요청 간격·robots, 해시 정규화, 판정 `NEW`·`CHANGED`·`UNCHANGED`·`BLOCKED`·`NOT_FOUND`·`ERROR`, `raw/` + `.meta.json`, 레지스트리) · `manual_put.py` · 매니페스트 `manifests/{run_id}.json` · `rqa-collect`(Map) + IngestStack(수집 부분) + 실행 CLI · `tests/live/` 수동 스크립트(기본 실행 제외) · User-Agent·요청 간격·robots는 `sources.yaml` 값으로만 · 수집 상태 머신 실행 방법은 `06` 5절 |
| 하지 않을 것 | Playwright(Q03) · Harness(Q05) · Scheduler·247건 전체(Q04) · 가짜 개정·차단 대응 전부(Q02) · SQS·Pipes·SNS 알림 · S3 Tables 이력(R03) · 후보 탐색(R01) · A2A(R02) · 날짜 식별·결과 CSV(P03) · 파싱(P04) · 적재 SF(P05) |
| 먼저 읽을 것 | `06`(특히 16.1절 PR 단위 C1·C2·C4~C8, 17절 열린 질문) · `04` · `05` · `13`(IngestStack) · 받은 P02 · 받은 13 §3(입력 목록·`fetch` 값)·§6(A10·A11) · `config/targets_public.csv`·`s1_sample.csv`·`targets_notes.md` |
| 산출물 | `config/sources.yaml` · `ingest/collect/` · `ingest/sfn/` 수집 상태 머신 · `eval/sample_s1.py` · `infra/cdk/` IngestStack(수집) · `tests/live/` |
| 끝났다는 증거 | `make test` 판정·해시·키·매니페스트·표본 테스트 통과, 네트워크 호출 0 · `sample_s1.py`를 두 번 돌려 같은 결과, 층별 건수가 `06` 규칙과 같음 · `make contracts` 예제 통과 · `make synth` IngestStack 포함 |
| 다음에 넘길 것 | P03이 읽을 레지스트리 필드 · P05가 읽을 매니페스트 · `hub_match`·`hub_search` 처리 방침(13절 OQ-2) · 날짜 단계 자리 |

### 4.4 P03 날짜·결과 CSV

| 항목 | 내용 |
| --- | --- |
| 목표 | 제정일·시행일·개정일을 코드 규칙으로 뽑고 날짜마다 근거(`date_basis`)와 읽은 글(`date_snippet`)을 남겨 결과 CSV(18칸)를 만든다. LLM은 쓰지 않는다 |
| 할 것 | `common/rqa_common/dates.py`(승인된 `date_rules`만 실행, 근거 계층 `api_field` → `text_effective` → `page_field` → `text` → `file_name` → `collection`, confidence 시작값, `check_needed` 사유 코드 `pattern_missing`·`crawl_suspect`·`collection_only`·`date_conflict`·`same_date_review`·`list_page`·`unsure`) · 날짜를 만들지 않는 규칙(달력 검사·연도 하한·순서 모호한 꼴 거부·수집일보다 뒤 날짜·문서 날짜보다 앞선 시행 문구) · `kind` 판정 1차 최소(입력 행·`sources.yaml` 값 우선, `06` 최소 규칙만) · 날짜를 못 찾아도 다음 행을 계속 처리 · `collect_result.py`(`rows_for_run`·`to_csv`, UTF-8 BOM·CRLF·RFC 4180) + 얇은 CLI · `reason_summary`·`reason_quote`는 빈 값 · `ref_enfc`·`diff_vs_ref`는 항상 빈 값 |
| 하지 않을 것 | 사유 요약·인용 대조(Q01) · 패턴 승인 화면(Q19) · 개정 중요도(R05) · 247건 실행 설정(Q04) · `GET /api/collect/results.csv`(P07) · `date_rules` 실제 패턴을 지어내 `approved: true`로 넣기 |
| 먼저 읽을 것 | `06`(10절 날짜 식별 모듈·11절 결과 CSV) · `05`(결과 CSV 18칸·`collect_result` 스키마) · P02가 만든 `ingest/collect/` · 받은 P03 · 받은 13 §7 |
| 산출물 | `common/rqa_common/dates.py` · `common/rqa_common/collect_result.py` · `tests/unit/test_dates.py` · `date_rules` 초안(`approved: false`) |
| 끝났다는 증거 | `make test` 근거 계층 6단계·`check_needed` 코드 각 1개 이상 · CLI로 픽스처 행 CSV 생성 → 헤더 18칸 순서가 계약과 같고 모든 행에 날짜 또는 `check_needed`, 첫 바이트가 UTF-8 BOM · 승인 안 된 출처는 `pattern_missing` · `tests/unit/test_dates.py`가 `06` 10.7절 묶음을 모두 덮음 · `make contracts` 예제 통과 |
| 다음에 넘길 것 | P07이 부를 함수 이름·인자 · P08 날짜 평가가 읽을 필드 · `date_rules` 승인 대기 목록 |

### 4.5 P04 파싱

| 항목 | 내용 |
| --- | --- |
| 목표 | 수집 원문(`raw/`)을 `blocks.json`·`clauses.json`·`report.json`으로 바꾼다. 결과는 `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/` |
| 할 것 | 출처 판별 → 어댑터(법령·행정규칙 API XML · kordoc HWP·HWPX·PDF · pdfplumber PDF · `html`) → 조항 분할(`clause_rules.yaml` 기반, `clause_key` 정규화는 YAML에 두고 코드에 기관별 분기를 늘리지 않음) → 품질 검사(기대 조항 수·누락 `missing`·`moved`·`known`·스키마, 조항 수가 기대의 절반 미만이면 검토 `rules_mismatch`로 두고 싣지 않음(`07` 7절). `method: baseline` 재분할을 1차에 넣을지는 13절 OQ-4) · `parser_version` = 코드 + kordoc 버전 + `clause_rules` 해시(버전 고정) · 파싱 Lambda(문서 하나 = 호출 하나) + 컨테이너 정의(ARM64, 이미지 빌드는 사람) · 모듈 이름은 `07` 19.1절 P1~P4(`ingest/parse/adapters/`·`split/`·`quality.py`) |
| 하지 않을 것 | Textract·스캔 OCR·표 규칙 전부·parse-ci·골든셋 CI 게이트·대체 경로 고도화(Q06·Q07) · 파서 비교(R06) · Map A 상태 머신·적재 SF·Glue(P05) · 수집(P02) |
| 먼저 읽을 것 | `07`(파싱 절, 19절, 20절 열린 질문) · `04` · `05` · 받은 P04 · `config/clause_rules.yaml`(있으면) · `tests/golden/parse/`(있으면) |
| 산출물 | `ingest/parse/` · `config/clause_rules.yaml` · 파싱 Lambda 핸들러·Dockerfile · 합성 픽스처 |
| 끝났다는 증거 | `make test` 어댑터 3종·분할·검사 통과 · 로컬 파싱 CLI(이름은 세션이 정해 보고)로 세 파일 생성, 스키마 통과 · `report.json`에 조항 수·기대 대비·`missing`·`moved`·`known`·스키마 결과 · 같은 입력 두 번 `parser_version`·`text_sha` 같음 |
| 다음에 넘길 것 | P05가 쓸 핸들러 입력·출력 · 컨테이너 빌드 주의점(WSL arm64 빌드, 20분 넘으면 arm64 러너 검토) · `baseline` 재분할의 1차·2차 귀속(13절 OQ-4) |

### 4.6 P05 적재·KB·그래프 최소

| 항목 | 내용 |
| --- | --- |
| 목표 | 1차 적재 경로: 적재 SF `rqa-ingest`(Map A 파싱) → Glue `rqa-load` → Bedrock KB 수집 1회. 그래프는 규칙 간선 3종(`HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`)만 |
| 할 것 | 적재 SF `rqa-ingest`(매니페스트 입력 → Map A 파싱 → Glue `rqa-load` → `StartIngestionJob` 1회 → 결과 코드) · `glue/load.py`(진입점) + `abox_load.py` + `curated_build.py`(`meta.clause` upsert(내용 해시가 같으면 다시 쓰지 않음), `kg.node`·`kg.edge`, `curated/kb/` 조항 파일 + 메타데이터 사이드카(`valid_from`·`valid_to`는 YYYYMMDD 정수, 현행 99991231), `kind = regulation`만) · 그래프 라벨·간선 이름은 설정에서 읽음 · `kg/ids.py`(모델이 ID를 만들지 않음) · 판 유효 구간(시작일 = 시행일 → 발행일 → 발행 기준 판 날짜, 수집일 안 씀, 반열림, 겹침 0·현행 판 1개) · `ingest/manifest/` 매니페스트 검사 Lambda · DataStack에 Bedrock KB(Aurora pgvector, HYBRID 가능, Titan V2) + 데이터 소스 · IngestStack에 파싱 Lambda·Glue·적재 SF · KB 수집 동시성(데이터 소스당 1개) · `eval/kb_smoke.py`(실행은 사람) |
| 하지 않을 것 | Map B·Glue 3종·적재 게이트 전부·알림·무효화(Q08·Q09) · YAML TBox·`tbox.py`·간선 4종·그래프 도구 5종(Q10·Q13) · S3 Tables·비교 KB(R03·R07) · 리랭크·번역 질의(P06·Q11) · 적재 게이트 전부 · Neptune·OpenSearch |
| 먼저 읽을 것 | `07`(19절·유효 구간·curated·KB) · `08`(13절 G1~G3, 15절 OQ-1·OQ-2) · `04`(`meta.clause`·`kg`·KB 메타데이터) · `10`(GR-01·GR-03·GR-16·GR-20) · `13`(Data·Ingest) · 받은 P05 |
| 산출물 | `glue/` · `kg/ids.py` · `ingest/manifest/` · `ingest/sfn/` 적재 SF · `eval/kb_smoke.py` · `infra/cdk/` Data(KB)·Ingest 덧붙임 |
| 끝났다는 증거 | `make test` 변환·구간·간선·사이드카·불변식(구간 겹침 0·현행 판 1개)·멱등(같은 매니페스트 두 번) · `make synth` DataStack에 KB·데이터 소스, IngestStack에 SF·Glue · 사이드카 예제가 메타데이터 칸을 모두 가짐(테스트) |
| 다음에 넘길 것 | P06이 쓸 KB ID 출력 이름·필터 키·`revision_chain`이 읽을 테이블 · 사이드카 이름 규칙·KB 숫자 필터 + HYBRID는 P09 S4에서 확인 · 1차 TBox 범위(13절 OQ-11) |

### 4.7 P06 에이전트

| 항목 | 내용 |
| --- | --- |
| 목표 | AgentCore Runtime 위 Strands 에이전트 1개: 질의 처리 → 도구 3개(`search_clauses`·`get_clause`·`revision_chain`, 프로세스 안 함수) → 답 조합 → 인용 검증(코드) → `compose_output` |
| 할 것 | `tools/`(시간·상태 필터는 도구 코드가 붙임, LLM은 허용된 인자만, 한·영 두 번 호출을 코드가 합침, 알 수 없는 인자 무시, 오류는 코드 + 다음 행동 힌트) · `agent/`(재검색·종료·도구 예산·인용 검증·시점 필터는 코드, 실패 인용은 버리고 근거 없으면 `cannot_answer`) · 모델 ID는 SSM `/rqa/models/*` 또는 `config/models.yaml`에서만 · 노드마다 `stage` 이벤트 콜백 · Runtime 진입점·컨테이너·로컬 CLI(가짜 모델·가짜 KB 모드) · AgentStack(Cognito·Runtime JWT 인바운드·SSM 모델 파라미터·최소 권한) · `app.query_log` 1행 · 모델은 SQL을 쓰지 않음(도구가 매개변수 SQL) · 1차 점검 질문 유형은 조항 검색·개정 이력·기관 비교(유형 수는 13절 OQ-5) |
| 하지 않을 것 | Strands Graph 6노드·호출 예산 고도화(Q12) · Gateway·Policy·도구 10종(Q13) · Guardrails·Memory(Q14) · 리랭크·중복 접기·`codes` 필터·번역 질의 튜닝(Q11) · 모델 비교·온라인 평가·A2A(R11·R12·R02) · 웹 코드(P07)·평가 스크립트(P08) |
| 먼저 읽을 것 | `09`(13절 A1~A8, 15절 열린 질문) · `08`(`revision_chain`) · `05`(`compose_output`·`tool_outputs`·`sse_events`) · `10`(GR-14~16·GR-23~26·GR-28~31·GR-37) · `13`(AgentStack) · 받은 P06 |
| 산출물 | `tools/search/impl.py`·`tools/graph/impl.py`·`tools/gateway_tools.json`(3종) · `agent/` · `config/models.yaml` · `infra/cdk/` AgentStack |
| 끝났다는 증거 | `make test` 도구 3개·인용 검증(통과·탈락·전부 탈락 → `cannot_answer`)·필터 강제·재검색 · 가짜 모드 CLI가 `compose_output` 통과 JSON과 노드 순서대로 `stage` 출력 · 코드에 모델 ID 문자열 없음(설정 파일 제외, grep) · `make synth` AgentStack 포함 |
| 다음에 넘길 것 | P07이 부를 Runtime 호출 방식·토큰 · P08이 쓸 CLI·결과 형식 · 인증 방식 현재 안 표시 · Strands·`mcp` 버전 고정은 해당 단계에서 확인(C6) · 기관 필터 완화 재검색·질문 유형 수(13절 OQ-5) |

### 4.8 P07 웹

| 항목 | 내용 |
| --- | --- |
| 목표 | FastAPI(`/api`)가 `POST /api/chat`을 SSE로 중계(`meta`·`stage`·`final`·`abort`·`error` + ping), 결과 CSV·인용 카드 API, Vite + React SPA 2개 화면(채팅 + 인용 카드, 결과 CSV 내려받기), Cognito 로그인, WebStack |
| 할 것 | `web/api/`(`/api/chat`(첫 바이트 즉시 + 주기적 ping, 답은 `final` 한 번)·`/api/chat/{session_id}/stop`(문서가 1차로 정했으면)·`/api/clauses`·`/api/collect/results.csv`(P03 함수), JWT 검증, 1차 역할 판정은 `cognito:groups` 직접 확인) · Lambda 스트리밍 어댑터(Function URL `RESPONSE_STREAM`) · SPA(fetch + ReadableStream, `EventSource` 안 씀, 단계 표시, `final`에서 답·인용 카드·확신도, "찾을 수 없음" 사유) · 보안(마크다운 HTML 끔, `dangerouslySetInnerHTML` 금지, `rel="noopener noreferrer"`, CSP·HSTS·nosniff) · 접근성(`aria-live="polite"`는 `final`에서만, 인용 `[n]`은 버튼, 확신도는 글자도) · WebStack(CloudFront + OAC, S3 SPA, Function URL `AWS_IAM` + 리소스 정책 두 권한, WAF 없음) |
| 하지 않을 것 | 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과 화면·관리 화면(Q15) · 업로드·모델 관리(R13·R14) · WAF·커스텀 도메인·토큰 단위 스트리밍 · 에이전트 로직 변경(P06, 필요하면 보고) |
| 먼저 읽을 것 | `11`(13절 W1~W8, 14절 테스트 포인트, 15절) · `05`(`sse_events`·`compose_output`·API 경로·CSV) · `06`(결과 CSV 절) · `13`(WebStack) · 받은 P07 |
| 산출물 | `web/api/` · `web/spa/` · `infra/cdk/` WebStack · `web/api/tests/`·`web/spa/tests/` |
| 끝났다는 증거 | `make test` SSE 순서(`meta` → `stage`… → `final`)·ping·401·CSV(헤더 18칸·BOM) · 로컬 `uvicorn` 가짜 모드에서 `curl -N -X POST …/api/chat` 출력 순서 · SPA 빌드 통과, 산출물에 `dangerouslySetInnerHTML` 없음(grep) · `make synth` WebStack 포함 |
| 다음에 넘길 것 | 배포 후 확인할 CloudFront·OAC 항목(POST 403이면 `x-amz-content-sha256`·리소스 정책 두 권한) · P09 S0·S8에서 확인 |

### 4.9 P08 평가

| 항목 | 내용 |
| --- | --- |
| 목표 | 골든셋 3종(Q&A·날짜·파싱) 형식·검사기, Q&A 실행기(r@5·인용 정확도), LLM 채점 1개(정확성·근거성 각 0~2), 날짜 골든셋 대조. 결과는 파일과 `app.eval_run`·`app.eval_item` |
| 할 것 | `tests/golden/qa/` 형식 + JSON Schema + 빈 틀(자리표시 1행, `status: draft`) · `tests/golden/check_gold.py`(정답 인용문이 원문에 있는지, 통과 문항만 점수) · `eval/run_qa.py`(엄격·관대(`alt_gold`) 두 점수, dev/test 분할, `--target local`) · `eval/judge.py`(모델 ID는 설정, 프롬프트는 `eval/prompts/`, 구조화 JSON) · `eval/run_dates.py` · 파싱 골든셋 형식·대조 함수 · 결과 저장(`eval/out/`(git 제외) + Aurora 어댑터) · `make eval-qa`·`eval-dates`·`check-gold` |
| 하지 않을 것 | 언어별·유형별 지표 전부·MRR·r@30 확장·신뢰구간·검정·promptfoo·CI 게이트·그래프 사용률(Q16·Q17) · 온라인 평가(R12) · 평가 대시보드(Q15) · 골든셋 문항·정답 지어내기 · 참조 목록 커밋 |
| 먼저 읽을 것 | `12`(11절·12절 열린 질문) · `15` · `05`(`compose_output`·결과 CSV) · `04`(`app.eval_run`) · P06의 `agent.cli` · P03 results 모듈 · P04 `report.json` · `docs/inputs/golden/v0.1/` · 받은 P08 |
| 산출물 | `tests/golden/{qa,dates,parse}/` 형식 · `tests/golden/check_gold.py` · `eval/` · `config/thresholds.yaml`(제안) |
| 끝났다는 증거 | `make test` 지표(손 계산 예와 일치)·`check_gold`·채점 파싱·날짜 대조 · `make check-gold GOLD=tests/unit/fixtures/qa_sample.jsonl`이 통과·탈락 목록 출력 · `make eval-qa … FAKE=1`이 r@5·인용 정확도(엄격·관대) 결과 JSON · `make eval-dates CSV=… GOLD=…`이 행별 일치표 |
| 다음에 넘길 것 | WSL에서 실제로 돌릴 명령 · 채점 비용 주의(실행 전 호출 수 표시 + `--yes`) · 골든셋 파일 형식 결정(13절 OQ-6) |

## 5. 배포 확인 P09 (사람, WSL)

P00~P08이 머지된 `develop`을 WSL에서 받아 S0 → S9 순서로 배포·확인한다. 명령 전체는 받은 P09와 `13-infra-security-ops.md` 6절이 정본이다(에이전트는 실행하지 않는다). 단계 증거는 `01-requirements.md` 7절의 1차 칸이다. 막히면 같은 단계 안에서 대응하고, 못 하면 내려놓은 것을 `docs/worklog.md`에 남긴다(시간 한도는 쓰지 않는다).

| 단계 | 하는 일 | 끝났다는 증거(1차) | 기록할 수치 |
| --- | --- | --- | --- |
| 사전 | AWS 계정·MFA·Budgets·SSO·Bedrock 모델·법령 API 키 준비(7절, `13` 13절) | `aws sts get-caller-identity`가 계정 반환 · 모델 호출 확인 | — |
| S0 계정·기반 | `cdk bootstrap` → `RqaSecurity` → `RqaNetwork` → `RqaData` (Web 골격 뒤 POST·SSE 왕복) | Haiku·Sonnet·Titan V2 각 1회 성공 · 스택별 배포 시간 · `allowed_accounts` 밖 계정에서 `cdk synth` 실패 | 스택별 배포 분 |
| S1 수집 | 표본 수집(API·HTTP) + 손으로 받은 파일 등록 | 기관 8개 층 모두 `raw/`에 1건 이상 · 행마다 `status` · 같은 매니페스트로 적재 2회 건수 동일 | 기관별 시간·`BLOCKED` 수 |
| S2 날짜·CSV | `date_rules` 초안 → 승인 PR → 날짜 식별 → CSV | 모든 행에 날짜 또는 `check_needed` · 18칸 순서 · 엑셀에서 한글 정상 | 기관별 추출률·`collection_only` 비율 |
| S3 파싱 | 컨테이너 빌드·RIE 스모크 → 표본 파싱 | 문서마다 `report.json`·스키마 통과 · 기대 조항 수 ±10% | 기대 대비 조항 수·`missing` 문서 수 |
| S4 적재·KB | 적재 SF → KB 수집 → 스모크 → 숫자 필터 + HYBRID Retrieve 1회 | 실패 문서 0 · 표본 조각 자기 1위 · 기관별 표본 질의 결과 있음 | 적재 시간·조항 수 |
| S5 그래프 | 간선 3종 확인 | `revision_chain`이 판 2개 이상 · 구간 겹침 0 · 현행 판 1개 | 간선 수 |
| S6 검색·도구 | `RqaAgent` 배포 → 도구 3개 단독 호출 | 도구마다 정상 1회·0건 1회(`not_confirmed=true`) | r@5·r@30 첫 측정 |
| S7 에이전트 | Runtime 질문 점검 | 유형 3종 각 인용 붙은 답 · 답 없음에 `cannot_answer=true` · `app.query_log` 행 · p95 60초 안 | 지연 p50·인용 탈락 수 |
| S8 웹 | `RqaWeb` 배포 → 브라우저 | 로그인 → 질문 1개 → 단계 → 답·인용 카드 · CSV 열림 · Function URL 직접 호출 403 · 첫 stage 5초 안 | 첫 stage까지 초 |
| S9 평가 | 골든셋 검수 → `make check-gold`·`eval-qa`·`eval-dates` | `app.eval_run`·`eval_item` 기록 · r@5·인용 정확도·LLM 채점·날짜 대조 · `check_gold` 통과 문항만 | 점수 전부 |

- 마무리는 역순 삭제(`RqaWeb` → `RqaIngest` → `RqaAgent` → `RqaData` → `RqaNetwork` → `RqaSecurity`), 남는 것 정리, `project=rqa` 태그 리소스 0개 확인(`13` 6.3절). Budgets 50 USD 알림이 오면 채점·일괄 평가를 멈춘다.

## 6. 2차 작업 카드 Q01~Q19

목표·읽을 문서·증거·의존은 2.2절 표가 정본이다. 여기에는 해소하는 1차 임시 예외(`02-resolutions.md` 5절)와 CDK·계약·결정 주의를 적는다. 모든 계약 변경은 덧붙이기만이고, 채택된 덧붙임은 그 작업 PR에서 `05-contracts.md` 덧붙이기 장부에 올린다.

### 6.1 CDK phase를 2로 올리는 시점

Q 항목을 시작하면 `-c phase=2`(P01~P08 동안은 `1`, 받은 13 §4). 기능 스위치는 받은 05 §2.2 그대로(`13-infra-security-ops.md` 2절). Q17에서 `oidc_ci`·`boundary_bootstrap`을 켜고 Q18에서 `RqaObservability`가 추가된다. `-c account=…`·`-c allowed_accounts=…`는 커밋하지 않는다.

### 6.2 카드 요약

| ID | 해소하는 1차 임시 예외 | CDK·계약·결정 주의 |
| --- | --- | --- |
| Q01 | 없음(2차 추가). `reason_summary`·`reason_quote`를 빈 값에서 채움 | 새 SSM 키 `/rqa/models/reason`(받은 판단 B15). 대조 통과율 70% 이상이 S2 2차 증거(시작값) |
| Q02 | 받은 판단 B10: `.r2` 자동 부여 → 새 본문을 `review/`에 보관 + `same_label_changed`. 승인은 Q15 이후 | `.r2` 승인 경로가 생기기 전의 처리는 사람이 정한다(13절 OQ-3). `robots_override` 예외는 사유를 적은 PR로만 |
| Q03 | 없음. 1차에서 `BLOCKED`·`manual`이던 `fetch=browser` 행을 자동화 | Playwright 컨테이너(arm64). 손으로 받는 파일(A10)은 `fetch=manual`만 남음 |
| Q04 | 수집 다운로드 inline Map·수동 시작·50건 → Distributed Map + `ResultWriter`, Scheduler(기본 꺼짐), 247건 | 비용을 잰 뒤 Scheduler를 켠다(받은 13 §8) |
| Q05 | 없음 | CDK 지원은 한 번 배포해 보고 안 되면 제외(C8) |
| Q06 | 파싱 Map A inline → Distributed Map + Textract 분기 + `_ocr/` 재사용 | `parser_version`에 `+textractor-{v}`. `method` enum `outline`·`parts_only`는 덧붙이기로 확인(`07` 확인 필요) |
| Q07 | `baseline` 재분할의 1차 형태 → 일반 규칙 대체 경로 | parse-ci는 AWS 없이. 파싱 골든셋 정답은 사람이 검수 |
| Q08 | Glue `rqa-load` 1개 → 3종(코드 그대로) | Map B 짝 `SUPERSEDES`(`how = llm`) · 지문 대조 |
| Q09 | 받은 12 #6·B4: 건수 게이트(KB 적재 후 스모크만 → 10% 감소 시 `StartIngestionJob` 보류, `LOAD_HELD`) | 지문·일일 한도·SNS·무효화 포함. 다시 잇기를 Q09로 당기는 안은 GR-09(8절) |
| Q10 | 그래프 SQL의 도구 함수 안 고정 문자열 → `graph_sql.py`(추정) | 간선 `enabled` 기준 REFERENCES 0.9·ABOUT 0.8(시작값). 표본 판정은 사람. TBox 범위(13절 OQ-11) |
| Q11 | 번역 질의(한·영 두 번 호출) → 튜닝·도쿄 리랭크·중복 접기·`codes` 필터 | 도쿄 IAM(부트스트랩 필요 여부를 이때 판단). 기관 필터 완화 재검색의 귀속(13절 OQ-5) |
| Q12 | 1차 에이전트 1개 → Graph 6노드(`02` 목록 밖) | `stage` 값·노드 구성은 열린 질문(`09` 15절 OQ-3). Q13과의 선후(13절 OQ-7) |
| Q13 | 받은 12 #12·B5(역할 판정을 Pre-token Lambda 또는 Cedar로), #13·B6(Runtime에서 `Retrieve`·`readonly` 시크릿 제거) | Gateway·Policy·Memory CDK 지원 확인(C8). 도구가 Lambda 2개로 이동 |
| Q14 | 없음 | Memory에서 SEMANTIC 제외. 전략 변경(GR-32)은 사람 결정 |
| Q15 | 받은 판단 B18: 관리 화면은 보기만(바꾸기는 R14). 웹의 `rqa_role` 전환·라우트 가드(추정) | `PUT /api/admin/models/{node}`는 계약으로 유지, 구현은 R14 |
| Q16 | 평가 지표 일부만 있던 1차 → 전부(채점 척도 0~2는 유지) | 거절 재현율·거짓 거절률 분리(GR-34)는 채택 시. promptfoo 20~30개 |
| Q17 | 받은 12 #15·#14 일부(경계 부트스트랩), 받은 12 #21·B12(`--target local` → `--target runtime`·`eval.yml`) | OIDC 역할 + 수동 승인 환경. 게이트 기준값은 시작값(13절 OQ-8). KMS·CloudTrail 키 이동은 풀 작업 없음(13절 OQ-9) |
| Q18 | 없음 | `RqaObservability` 추가. 반출 스크립트 위치는 이 작업에서 정한다 |
| Q19 | 없음 | 웹은 Git에 쓰지 않는다. "PR 후보"는 사람이 올릴 패치·링크까지(13절 OQ-10) |

## 7. 사람이 할 일의 시점

코드로 못 만드는 것이다. 전부 사람(1인)이 한다. 단계 기준은 작업 ID이고 날짜는 없다(`02-resolutions.md` 7절).

| 할 일 | 언제(작업 ID) | 어떻게·확인 신호 | 없으면 |
| --- | --- | --- | --- |
| 리포·PC 준비(훅 켜기·VS Code에서 `/aidlc --doctor`·넣은 자료 훑기) | 첫 intent(P00) 전 | `HANDOFF.md` ⑥~⑫ · 신호: 훅이 형식 오류를 막고 `--doctor` 오류 0 | `/aidlc`를 열 수 없다 |
| 스택 확정 게이트 승인 · 계획(scope) 이름 확인 | P00 설계 단계 | VS Code `/aidlc`에서 직접 답·승인 · `.claude/scopes/` 확인 | 스택 전용 파일을 만들 수 없다(`AGENTS.md` 2) |
| 열린 질문 결정(13절) | 각 "필요한 때" 전 | `DECISIONS-NEEDED.md`에 올려 정하면 `agent-docs/DECISIONS.md`에 D-번호 | 임시 읽기로 진행하거나 멈춘다 |
| 보강안 결정(8절) | P05 시작 전(GR-01·03·04·05·06·09~10 등)부터 해당 작업 전 | `10-graphrag-review.md` 5절 표 → `DECISIONS-NEEDED.md` | 받은 설계 그대로 진행 |
| AWS 계정 준비(프리 플랜의 글로벌 추론 프로파일(Claude 5.5) 호출 가능 여부·서울 단가는 C1·C9, 확인 필요): 루트 MFA·플랜·Budgets 월 20·50·100 USD 알람·SSO·Bedrock 모델·서비스 한도·WSL 도구·`cdk bootstrap` | P09 배포 전(P01 머지 뒤 아무 때나) | `13` 13절 · `docs/inputs/setup/aws_setup.md` · 신호: `aws sts get-caller-identity`가 계정 반환, 알람 3개 | 배포 확인(P09)을 못 한다 |
| 법령 Open API 키 신청 → `RqaData` 배포 후 시크릿에 넣기 | P09 S1 전 | `13` 13절 9번 · 신호: 승인 메일, 시크릿 값 존재 | 법령 API 행이 수집되지 않는다 |
| 손으로 받는 파일(`fetch=manual`과 Q03 전의 `fetch=browser`) | P02 배포 뒤(S1) | `manual_put.py`로 등록. 로그인·CAPTCHA가 필요하면 받지 않는다. 이용 조건을 확인 못 한 원문은 S3에만 | 그 행은 `BLOCKED`로 남는다 |
| `date_rules` 승인 | P03 PR 리뷰 때 → S2 결과 CSV를 보고 | Claude 초안(`approved: false`) → 사람이 PR로 `true`. API 필드는 승인 없이 | 해당 출처는 `pattern_missing`으로 남는다 |
| 컨테이너 빌드·RIE 스모크 | P04 머지 뒤(S3) | WSL `docker buildx` arm64 · 20분을 넘으면 arm64 러너 검토 | 파싱 Lambda 배포 불가 |
| Q&A 골든셋 10~20문항 · 날짜 골든셋 20건 · 파싱 골든셋 6~8개 정답 검수 | P08 실행 전(S9) · 파싱은 Q07 | 날짜 골든셋 `verified=draft` 2건(`PUB-LAW-015`·`PUB-MFDS-012`)은 브라우저로 채우고 기준일 2026-12-04 이후 날짜 재확인(`HANDOFF.md` ⑬) | P08은 형식·검사·스크립트만, 수치는 골든셋이 생긴 뒤. 커밋 범위는 13절 OQ-13 |
| 인증 방식(Cognito + Runtime JWT 인바운드) 확인 | P06 | 확정 전이면 `09`의 현재 안대로 만들고 보고에 표시 | 현재 안 유지 |
| 배포 확인 S0~S9 | P00~P08 머지 뒤(5절) | 받은 P09 · `13` 6절 | 증거 없음 |
| 비용을 잰 뒤 Scheduler·247건 전체 켜기 | Q04 | Cost Explorer(데이터는 하루 뒤부터) | 기본 꺼짐 유지 |
| Gateway·Policy·Memory·Harness CDK 배포 시험 | Q05 · Q13 · Q14 | 한 번 배포해 보고 안 되면 제외(C8) | 해당 기능 제외 |
| 경계 부트스트랩 · 게이트 기준값 결정 | Q17 | `13` 6.1절 · 시작값(추정)을 확인 | 기본 부트스트랩 유지 |
| 표본 20건·20쌍 정밀도 판정 | Q10 · R05 · R09 | 원문과 대조 → 포함 여부(`enabled`)를 `docs/worklog.md`에 | 해당 간선은 숨김 |
| 실험 X 시작 전 리전·요금·라이선스 확인 | 각 실험 전 | 공식 페이지를 직접 본다. 서울에 없으면 도쿄에서 실험만 | 실험 보류 |

## 8. GraphRAG·에이전트 보강안의 꽂을 작업

`10-graphrag-review.md` 3절의 38건을 작업별로 모았다(꽂을 작업 열 기준, 첫 번째가 설계를 고정할 작업). 이 문서는 채택하지 않는다. 채택은 사람이 `DECISIONS-NEEDED.md`에서 정하고(결정 번호는 `10` 5절), 정해지면 그 작업 intent의 입력으로 준다. 덧붙임이 있는 보강안은 그 작업 PR에서 `05-contracts.md` 장부에 올린다.

| 작업 | 걸리는 GR | 메모 |
| --- | --- | --- |
| P04 | GR-20 | 조각 머리 문장·헤더 제목 |
| P05 | GR-01 · 02 · 03 · 05 · 16 · 20 · 22 | 1·3·5는 사람 결정 필요(#1·#2·#4). 22는 유지 |
| P06 | GR-11 · 14 · 15 · 16 · 18 · 23 · 24 · 25 · 26 · 28 · 29 · 30 · 31 · 33 · 37 · 38 | 결정 #10·#11·#13~#15·#18·#19. 33은 일부 미룸 |
| P07 | GR-28 · 29 · 31 | `as_of` 출처·주입 방어 |
| P08 | GR-02 · 16 · 17 · 25 · 27 · 30 · 34 · 35 · 36 · 38 | 17·27은 실험. 결정 #17 |
| Q08 | GR-03 · 09 | 본형은 Q08 |
| Q09 | GR-09 · 22 | 다시 잇기를 Q09로 당길지는 #7 |
| Q10 | GR-01 · 02 · 04 · 05 · 06 · 07 · 08 · 10 · 11 · 12 · 13 · 14 · 36 | 결정 #3·#5·#6·#8·#9. 07은 실험, 13은 유지 |
| Q11 | GR-05 · 14 · 15 · 17 · 18 · 19 · 21 · 26 · 35 | 결정 #12. 17·19는 실험 |
| Q12 | GR-05 · 18 · 19 · 23 · 24 · 25 · 26 · 27 · 29 · 37 · 38 | |
| Q13 | GR-04 · 06 · 11 · 12 · 23 · 29 · 33 | |
| Q14 | GR-28 · 30 · 32 | 결정 #16 |
| Q15 | GR-10 | 반려 표현 #8 |
| Q16 | GR-07 · 14 · 17 · 19 · 27 · 31 · 32 · 34 · 35 · 36 | 실험은 결과가 나온 뒤 따로 올린다 |
| Q17 | GR-34 | 게이트를 거절 재현율·거짓 거절률로 나눔 |
| Q18 | GR-08 · 25 · 37 | 일일 상한 |
| R07 · R10 · R14 | GR-33 · GR-09 · GR-38 | 각각 토큰 claim·무효화 정리·모델 관리 |

- 사람 결정 19건: #1 GR-01 · #2 GR-03 · #3 GR-04 · #4 GR-05 · #5 GR-06 · #6 GR-08 · #7 GR-09 · #8 GR-10 · #9 GR-12 · #10 GR-14 · #11 GR-15 · #12 GR-21 · #13 GR-24·26 · #14 GR-28 · #15 GR-29 · #16 GR-32 · #17 GR-27·34·35 · #18 GR-37 · #19 GR-38. 정하지 않으면 받은 설계 그대로 진행하고 나중 작업에서 반영한다.

## 9. `/aidlc` 시작 문구

받은 13 §5 틀을 리포 정책으로 고친 것이다(설계 근거는 기준선 먼저, 브랜치 `<종류>/<이름>`, PR 대상 `develop`, 보고 4칸). 사람이 VS Code에서 `/aidlc` 뒤에 붙여 넣는다. `{…}`는 채운다.

### 9.1 틀

```text
/aidlc 저장소 rqa의 {작업 ID} {이름}을 구현한다.
입력: agent-docs/design/README.md를 먼저 읽고, agent-docs/design/14-delivery-plan.md의 {작업 ID} 카드와 카드가 가리키는 기준선 문서를 읽는다.
설계는 이미 끝났다: 근거 순서는 리포 정책(AGENTS.md, CONTRIBUTING.md) → agent-docs/design/ → docs/inputs/design/13_personal_overrides.md → 14 → DECISIONS_FOR_DONGRYUL.md 0절 → 12_rulings.md → 03·04·05 → 나머지다. 받은 문서(docs/inputs/)는 참고 자료다.
설계 단계는 이 문서들을 근거로 짧게 하고, 문서에 없거나 서로 다른 결정만 나에게 묻는다. 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)은 덧붙이기만 하고, 바꿔야 하면 멈춘다.
AWS 호출·배포·규제 사이트 호출은 하지 않는다(코드·단위 테스트·cdk synth까지).
브랜치는 {종류}/{이름}(develop에서 땀). 끝나면 develop 대상 PR을 열고 보고 4칸(한 일·못 한 일·설계와 다르게 한 곳·다음에 넘길 것)을 붙인다.
```

### 9.2 P00 예시

```text
/aidlc 저장소 rqa의 P00 kickoff를 구현한다.
입력: agent-docs/design/README.md를 먼저 읽고, agent-docs/design/14-delivery-plan.md의 P00 카드와 카드가 가리키는 기준선 문서(01·03·04·05·15)를 읽는다. 받은 프롬프트는 docs/inputs/design/prompts/P00_kickoff.md이고, AI-DLC 설치·CLAUDE.md 작성·gitleaks 워크플로는 이미 되어 있으니 뺀다(docs/inputs/README.md 2절).
설계는 이미 끝났다: 근거 순서는 리포 정책 → agent-docs/design/ → docs/inputs/design/13 → 14 → DECISIONS_FOR_DONGRYUL.md 0절 → 12_rulings.md → 03·04·05 → 나머지다.
설계 단계는 이 문서들을 근거로 짧게 하되, 스택 확정(AGENTS.md 2절)은 나에게 묻는다. 계약은 덧붙이기만 하고, 바꿔야 하면 멈춘다.
AWS 호출·배포는 하지 않는다.
브랜치는 feat/p00-kickoff(develop에서 땀). 끝나면 develop 대상 PR을 열고 보고 4칸을 붙인다.
```

### 9.3 3차·실험에 더하는 한 줄

받은 14 §4를 리포 정책으로 고쳤다.

```text
범위에 agent-docs/design/14-delivery-plan.md의 R 표(2.3절)와 실험 규칙(11.2절), docs/inputs/design/14_phase3_and_experiments.md 2절의 실험 메뉴를 더한다. 3차 작업은 R번호, 실험은 X번호로 부른다.
이번 세션은 {R 또는 X 번호}만 한다. 실험은 본 구성을 바꾸지 않고 설정·어댑터 하나만 바꾸며, 결과는 docs/worklog.md에 한 줄로 남긴다.
```

### 9.4 계획 크기(scope)

| 항목 | 내용 |
| --- | --- |
| 이름 | 설치본 `.claude/scopes/`의 파일 이름 목록(이 세션에서 `ls`로 본 것): `bugfix`·`classic`·`enterprise`·`express`·`feature`·`infra`·`mvp`·`poc`·`refactor`·`security-patch`·`workshop`. `express` 머리글은 "Lightest run: requirements to deploy, no design pass, no reviewers"(깊이 Minimal), `feature`는 깊이 Standard(머리글 앞부분만 읽음) |
| 권장 | 설계가 기준선에 있으니 짧은 계획(`express`)을 권한다. 받은 13 §5의 말이고 (추정)이다. 계획 이름·단계 구성은 첫 intent(P00)에서 `/aidlc --help`와 `.claude/scopes/`로 확인한다 |
| 지정 | `/aidlc --scope <이름> <설명>`(`docs/guide/aidlc-setup.md` 5절). 지정하지 않으면 AI-DLC가 고른다 |
| 주의 | `express`는 요구사항 → 코드 → 테스트 → 배포 직선이다(머리글). 이 리포에서 배포는 사람의 몫이라 배포 단계는 에이전트가 하지 않는다(`AGENTS.md` 7). 인프라 작업(P01·Q17·Q18)에 `infra` 계획이 맞는지는 첫 intent에서 사람이 판단한다(추정) |

## 10. 끝났는지 확인하는 법과 막혔을 때

### 10.1 검사 명령

`make` 대상 이름은 받은 prompts/README §4의 제안이고 P00이 확정한다. 확정된 이름이 다르면 P00 PR이 이 표를 고친다.

| 확인 | 명령(리포 루트) | 기대 |
| --- | --- | --- |
| lint | `make lint` | 오류 0 |
| 단위 테스트 | `make test` | 실패 0, AWS 호출 0, 외부 호출 0 |
| 계약 검사 | `make contracts` | 스키마·예제 검증 통과 |
| CDK 합성 | `make synth` | 오류 0(경고는 PR에 적음). `infra/cdk`가 비어 있으면 "건너뜀" |
| 리포 검사 | `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` | 통과(`AGENTS.md` 5) |
| AI-DLC | `bun .claude/tools/aidlc.ts --doctor` | 오류 0 |
| PR | CI `policy`·`pr-rules`(+ P00 이후 빌드·테스트 잡) | 초록 |
| 세션별 증거 | 4·6절 카드의 "끝났다는 증거" | 명시된 결과 |
| 범위 | PR diff | 카드의 "하지 않을 것"에 적힌 이름이 diff에 없음 |

- 평가 실행(`make eval-qa` 등)은 P08에서 정한 대상이다. 실제 모델 호출 평가는 사람이 WSL에서 한다(`12` 11.2절).

### 10.2 막혔을 때 규칙

| 상황 | 규칙 |
| --- | --- |
| 계약(스키마·ID·S3 경로·API 경로·CSV 칸)을 바꿔야 할 것 같다 | 코드를 쓰지 않고 멈추고 묻는다. 사람이 받은 04·`05`를 먼저 고친 뒤 이어 간다(`DECISIONS-NEEDED.md`) |
| 문서끼리 어긋난다 | `02-resolutions.md`의 우선순위 사슬을 따르고 보고의 "설계와 다르게 한 곳"에 적는다. 사슬로도 안 정해지면 스스로 정하지 않고 13절처럼 열린 질문으로 남긴다 |
| AWS 호출·배포·실제 모델 호출을 하려 한다 | 중단하고 5절 P09(사람의 배포 확인)로 넘긴다 |
| 규제 사이트를 부르려 한다 | 하지 않는다. 자동 테스트는 픽스처만, 실사이트는 `tests/live`를 사람이 수동으로 |
| 문턱값(10% 감소·2,000자 20%·연속 2회 등)을 바꿔야 한다 | 시작값(추정)이다. 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다 |
| 같은 오류가 반복된다 | 그 작업을 "못 한 일"로 보고하고 나머지를 끝낸다. 얼마나 막히면 넘길지는 사람이 정한다 |

## 11. 3차 R01~R18과 실험 X

R 표(목표·의존·증거)는 2.3절이다. 3차는 받은 13 §1이 "설계가 없으므로 다 끝난 뒤 새로 정한다"고 했고 받은 14가 작업 목록으로 바꿨다. 각 R의 새 계약은 그 작업의 설계 단계에서 덧붙이기로 정하고 `05-contracts.md` 장부에 올린다.

### 11.1 순서 제안

받은 14 §3의 제안이다. Q19를 끝낸 뒤에 시작하고, 아래는 의존(2.3절)을 어기지 않는다. 비용부터 잡고 나머지는 싸게 한다는 취지다.

```text
Q19 끝
 ├ R16 비용 레이어 → R17 로컬 → R18 반출·재현
 ├ R03 이력 레이크(+X20·X04) → R04 재시도 → R01 후보 탐색(+X05) → R02 A2A
 ├ R07 비교 KB → R08 임베딩 비교(+X06) → R06 파서 비교
 ├ R05 개정 중요도 → R09 EQUIVALENT_TO → R10 되돌리기·무효화 정리
 └ R11 모델 비교(+X18·X09) → R12 온라인 평가 → R13 업로드 → R14 모델 관리 → R15 날짜 선택
실험 X는 위 단계 사이에 하나씩(먼저 해 볼 10개 X01~X10부터)
```

### 11.2 실험 X 규칙

받은 14 §0·§5 기준이다. X 번호·내용은 받은 14 §2 표가 정본이고, 여기서는 규칙만 둔다.

| 규칙 | 내용 |
| --- | --- |
| 한 번에 하나 | 한 번에 하나만 켠다. 본 구성은 그대로 두고 어댑터·설정 하나만 바꾼다 |
| 같은 기준 | 같은 골든셋·같은 스크립트로 기준선과 비교한다 |
| 결과 기록 | `docs/worklog.md`에 한 줄: 실행한 날짜·바꾼 것·버전·점수·비용(실측과 추정을 나눔)·메모 |
| 프리뷰 | 프리뷰 기능은 서울 리전 제공·요금·한국어 품질을 실습 전에 공식 페이지로 다시 확인한다(받은 14 §5, X05 요금은 받은 14 안에서도 조사마다 다름). 서울에 없으면 도쿄에서 실험만 하고 본 구성에는 넣지 않는다 |
| 라이선스·이용 조건 | 모델 라이선스(X06a·X06b·X18 등)와 사이트 이용 조건은 본인 판단 |

## 12. 보고 4칸과 PR 본문

| 칸 | 쓸 것 |
| --- | --- |
| 한 일 | 파일·명령 결과(10.1절 검사 4개의 출력) |
| 못 한 일 | 이유와 함께. 에이전트가 할 수 없는 배포·실호출은 "P09로 넘김"이라 적는다 |
| 설계와 다르게 한 곳 | 문서·절·이유. 사슬로 정해진 어긋남과 기준선을 고친 곳 |
| 다음에 넘길 것 | 카드의 "다음에 넘길 것"에 적힌 항목을 채운다 |

| 규칙 | 내용 |
| --- | --- |
| 언어 | 답·PR 본문은 한국어, 결론 먼저, 확인한 사실과 추정을 나눈다(`AGENTS.md` 7) |
| PR 본문 | `.github/pull_request_template.md` 칸(요약·종류·연결·확인)을 채우고, 요약 아래에 보고 4칸을 붙인다. 연결에 intent 경로(`aidlc/spaces/default/intents/<YYMMDD>-<label>`)와 결정 번호 |
| PR 제목 | 커밋 형식, 요약은 한글(`feat(p02-collect): 수집 경로 추가`). Squash 때 그대로 `develop` 커밋이 된다 |
| 기록 | `CHANGELOG.md` "미배포"에 한 줄 · `agent-docs/PROGRESS.md` "최근 변경" 10줄 · 확인하지 못한 것은 `HANDOFF.md`에 "할 일 → 체크 조건" |

## 13. 열린 질문

받은 문서끼리 어긋나거나 답이 없는데 사슬로도 정해지지 않은 것이다. 스스로 정하지 않았다. "임시 읽기"는 사람이 정하기 전의 작업 방식일 뿐이다. 정할 것은 `DECISIONS-NEEDED.md`에 올린다.

| # | 질문 | 어긋난 곳 | 임시 읽기 | 필요한 때 |
| --- | --- | --- | --- | --- |
| OQ-1 | Q 작업 순서를 받은 판단 B17로 하나, Q01 → Q19로 하나 | 받은 판단 0절 B17 / 받은 13 §4·받은 P10(`02` 9절 OQ-1) | Q01 → Q19. 3.3절의 재배열은 사람이 | Q01 전 |
| OQ-2 | `hub_match`(표본 10)·`hub_search`(표본 6) 행을 P02에서 처리하나 | 받은 06 §4-2·§15, 받은 P02(`06` 17절 #1) | 사람이 정할 때까지 최소 처리 여부를 묻는다 | P02 전 |
| OQ-3 | `.r2` 자동 부여를 Q02에서 끄면 Q15 전까지 승인 경로가 없다 | 받은 06 §8·§15, 받은 P10(`02` 9절 OQ-3) | Q02는 `review/` 보관·`same_label_changed` 기록까지 | Q02 전 |
| OQ-4 | 조항 수 급감 때 `baseline` 재분할이 1차인가 2차인가 | 받은 P04 / 받은 07 §6·§15(`07` 20절 #4) | 사람이 정한다 | P04 전 |
| OQ-5 | 기관 필터 완화 재검색을 1차에 넣나 · 1차 증거의 질문 유형이 3종인가 2종인가 | 받은 P06 / 받은 01 F6-21·받은 09 §15 · 받은 01 S7·받은 P06 / 받은 09·받은 11(`09` 15절 OQ-1·OQ-2) | 사람이 정한다 | P06 전 |
| OQ-6 | Q&A 골든셋 파일 형식(YAML 또는 JSONL)과 날짜 골든셋 위치 | 받은 11 §1·받은 P08·골든셋 v0.1(`12` 12절 OQ-1·OQ-2) | 사람이 정한다. 형식은 제안으로 둠 | P08 전 |
| OQ-7 | Q12(Graph)와 Q13(도구 10종·Gateway) 선후, Graph 노드 구성과 `stage` 값 | 받은 P10 Q13이 Q12에 의존 / 받은 09 2차 순서 A9~A11이 A12 앞(`09` 15절 OQ-3·OQ-4) | 받은 P10 순서(Q12 → Q13) | Q12 전 |
| OQ-8 | CI 게이트 기준값(r@5 하락 0.1·인용 정확도 0.85·적절성 0.8·promptfoo 0) | 받은 11 §12 "값은 확인"(`02` 9절 OQ-6) | 시작값(추정)으로 구현, 바꾸면 `docs/worklog.md` | Q17 전 |
| OQ-9 | 받은 12 #14(Trail 버킷 SSE-S3, production에서 키 이동)를 풀 작업 | 받은 05 §3.1·§7, 받은 P10에 해당 Q 없음(`02` 9절 OQ-2) | 2차 최종에서도 SSE-S3 유지 | Q17 전 |
| OQ-10 | Q19 "화면에서 승인 → PR 후보 생성"과 "웹은 Git에 쓰지 않음" | 받은 P10 Q19 / 받은 10 §8(`02` 9절 OQ-4) | PR 후보 = 사람이 올릴 패치·링크까지 | Q19 전 |
| OQ-11 | 1차 TBox 범위(`kg_schema.yaml` 최소본을 1차에 두나) | 받은 01 F5-02·F5-21 / 받은 08 §1·§3·받은 P05(`08` 15절 OQ-1) | 받은 P05대로 YAML TBox는 Q10 | P05 전 |
| OQ-12 | `docs/worklog.md`·`docs/metrics.md`·`docs/playbook.md` 위치 | 받은 문서 / `AGENTS.md` 4절(`03` 10절 OQ-1) | `docs/worklog.md` 하나를 사람용 운영 기록으로 | P00 |
| OQ-13 | 사람이 만든 날짜·Q&A 골든셋 값을 공개 리포에 커밋하나 | 받은 11 §1 / 받은 P08(`02` 9절 OQ-5) | 공개 문서 원문으로만 만든 값만 커밋(추정), 아니면 로컬 | P08 실행 전 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 브랜치 이름 | 받은 prompts/README §3 · 받은 P0N: `p0N-<짧은이름>` | `<종류>/<이름>`(`feat/p02-collect` 꼴), PR 대상 `develop` | `docs/inputs/README.md` 2절, `CONTRIBUTING.md` 1.2 |
| 세션 단위 | 클라우드 세션 1개 = PR 1개, 코드 블록을 새 세션에 붙여 넣기 | intent 1개 = 브랜치 1개 = PR 1개, `/aidlc`는 사람이 VS Code에서 | `AGENTS.md` 6 · 7 |
| 머지 | 받은 prompts/README §3: 머지는 사람만 | 사람이 요청하면 에이전트가 Squash 머지 | D-014 |
| P00 범위 | AI-DLC 설치·`CLAUDE.md` 작성·gitleaks PR 검사 워크플로·`aidlc-docs/` 폴더 | 뺌. 스택 확정과 매니페스트·CI 빌드·테스트 잡·Dependabot·`.gitignore`·`.env.example`을 넣음 | `docs/inputs/README.md` 2절, `AGENTS.md` 2, D-013·D-017 |
| Pydantic 모델 위치 | 받은 P00·P01~P08 본문의 `rqa_common.models` | `rqa_common.schemas`(`models`는 SSM 모델 설정 전용) | 받은 12 #9 |
| 결과 CSV 함수 이름 | 받은 P07: "P03의 `build_results_csv`" | `collect_result.py`의 `rows_for_run`·`to_csv` | 받은 P03 · `06` 16.1절 C9 |
| 평가 출력 폴더 | 받은 P08: `eval/results/` | `eval/out/` | `12` 다른 곳 표 · 받은 prompts/README §4 |
| 일지·측정값 파일 | 받은 prompts/README §3: `docs/worklog.md`에 다음 세션에 넘길 것까지 | 한 일은 `CHANGELOG.md`·`PROGRESS.md`, 측정값·문턱값 변경·실험은 `docs/worklog.md`(추천, 결정 필요) | `AGENTS.md` 4, `03` 10절 OQ-1 |
| 시간 규칙 | 리허설 2시간·현장 30분·클라우드 세션 30분 | 싣지 않음. 막히면 "못 한 일"로 보고, 사람이 정함 | 받은 13 §1, `02` 7절 |
| 일정·녹화 | 받은 P09: 마무리 날짜·녹화본·반출·준비물, 받은 P10 Q05: 날짜가 붙은 배포 성공 조건 | 날짜 없음, 녹화 증거 뺌, Q05는 "CDK 한 번 배포해 보고 되면" | 받은 13 §1·§4 |
| 사전 준비 | 받은 prompts/README §2: 비공개 저장소 만들기·설계 문서 넣기·클라우드 세션 연결 | 이미 됨(공개 리포, `docs/inputs/`) | `HANDOFF.md` ⑨ · D-015·D-016 |
| 보강 제안(결정 필요) | 받은 P09: P00~P08 머지 뒤 S0~S9를 한 번에 | 작업 머지 직후 해당 S 단계를 바로 확인(예 P02 → S1)하자는 의견 | 어긋남이 늦게 드러나는 것을 줄인다. 계약 변경 없음 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 계획(scope) 이름과 `express` 권장의 적합성(받은 13 §5 추정) | P00 | `.claude/scopes/` 파일 이름은 이 세션에서 봤고 내용은 머리글 일부만 읽음. `/aidlc --help`로 확인 |
| `make` 대상 이름 | P00 | P00 PR이 확정하고 10.1절을 고친다 |
| CI `pr-rules`가 `feat/p00-kickoff` 같은 이름을 통과시키는지 | P00 PR | `CONTRIBUTING.md` 1.2 표 근거. 이 세션에서 `pr-rules` 코드는 읽지 않았다 |
| `/aidlc`의 active intent가 하나뿐이라 번갈아 열기가 되는지 | 두 번째 intent | `aidlc/spaces/default/intents/active-intent`와 `/aidlc --status`로 확인(추정) |
| Strands·`mcp` 버전 고정, KB 숫자 필터 + HYBRID·사이드카 이름, Glue Python 버전, WSL arm64 빌드 시간, 법령 API 필드(C2~C6) | P06 · P05 · P04 · P02·P03 | 사람이 WSL에서 확인(P09 S3·S4). 받은 문서 기준이다 |
| Gateway·Policy·Memory·Harness의 CDK 지원(C8) | Q05 · Q13 · Q14 | `cdk synth`까지 에이전트, 배포는 사람이 한 번 해 보고 안 되면 제외 |
| 실험·3차 서비스의 서울 제공·요금·한국어 품질 | 각 R·X 시작 전 | 공식 페이지를 본다. 받은 14는 2026-12-03·04 조사 기준 |

## 수용 기준

- [ ] 2.1~2.3절 표가 P00~P09, Q01~Q19, R01~R18을 하나도 빼지 않고 담고, 모든 행에 브랜치·의존·폴더·읽을 문서·증거·사람이 할 일이 있다.
- [ ] 2.1~2.3절의 의존이 받은 prompts/README §1·받은 P10·받은 14 §1 표와 같고, 3.1절 Mermaid와 글자 대체가 같은 의존을 말하며, 3.3절이 받은 판단 B17과의 관계를 적었다.
- [ ] 4절에 P00~P08 카드 9장이 있고, 카드마다 목표·할 것·하지 않을 것·먼저 읽을 것·산출물·끝났다는 증거·다음에 넘길 것이 있다. P00 카드에 설치·`CLAUDE.md`·gitleaks가 없고 스택 확정·CI 잡·Dependabot·`.gitignore`·`.env.example`이 있다.
- [ ] 5절이 S0~S9 증거를, 6절이 Q01~Q19의 해소 예외와 phase 시점을, 8절이 보강안 GR-01~38의 꽂을 작업(채택은 사람 결정)을 적었다.
- [ ] 9절 시작 문구가 `text` 블록으로 있고 scope 이름은 `.claude/scopes/`에서 본 것만 쓴다. "짧은 계획 권장"에 (추정)이 있다.
- [ ] 계약 이름(`PUB-{출처}-{nnn}`·`ref_enfc`·`diff_vs_ref`·`rqa_common.schemas`·`collect_result.py`·스택 이름)이 받은 문서와 같고, 일정 약속·실제 계정 ID·`REF…`·해커톤·Kiro·AI-DLC v1 전제가 없다.
- [ ] `npx --yes markdownlint-cli2@0.24.2 "agent-docs/design/14-delivery-plan.md"` 오류 0.
