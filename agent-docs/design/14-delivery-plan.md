# 14 구현 계획·작업 단위

> 목적: 설계 기준선을 코드로 옮기는 순서. 작업 단위(P00~P09 → Q01~Q19 → R01~R19, 실험 X) 전체 표와 카드, 의존·병렬 규칙, 단계 S 확인, AI-DLC 진행 방식과 시작 문구, 사람이 할 일의 시점.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 작업 단위 전체 표(ID·목표·브랜치·scope·의존·Unit·증거·사람이 할 일) · 1차 카드 P00~P08 · 배포 확인 P09와 작업 → 단계 S 대응 · 2차 카드 Q01~Q19 · 3차 R01~R19 표와 순서 · 보강안 GR을 반영하는 작업 · 의존 그래프와 병렬 규칙 · AI-DLC scope 추천·시작 문구·`memory/project.md` 추천값 · 검증 명령과 막혔을 때 규칙 · 사람이 할 일의 시점 | 요구·범위 본문(→ `01-requirements.md`) · 판정 통합(→ `02-resolutions.md`) · 스택·폴더·`make` 대상 정본(→ `03-architecture.md`) · 계약(→ `04-data-model.md` · `05-contracts.md`) · 영역별 설계와 구현 조각(→ `06-collect-dates.md` ~ `09-retrieval-agent.md` · `11-web.md` · `12-eval.md`) · 보강안 상세(→ `10-graphrag-review.md`) · 배포 명령·보안·비용(→ `13-infra-security-ops.md`) · 테스트 층(→ `15-test-strategy.md`) · 추적표·위험(→ `16-traceability.md`) · 실험 X 전수 판단(→ `17-experiments.md`) · ID 규칙(→ `00-conventions.md`) |

근거: 받은 prompts/README §1·§3~§6 · 받은 P00~P10 · 받은 13 §4·§5·§7 · 받은 14 §0·§1·§3·§4 · 받은 판단 B17 · `AGENTS.md` 1·6·7 · `CONTRIBUTING.md` 0·1.2·2·3·4 · `docs/guide/aidlc-setup.md` 5절 · AI-DLC 2.11.3 설치본(`.claude/scopes/` · `.claude/tools/data/scope-grid.json` · `.claude/skills/aidlc/SKILL.md`) · D-013~D-098

## 0. 한눈에

| 항목 | 값 |
| --- | --- |
| 단위 | 작업 단위 하나 = AI-DLC intent 하나 = 브랜치 하나(`<종류>/<작업 ID>-<이름>`, `develop`에서 땀) = PR 하나(`develop` 대상, Squash). intent 라벨 = 브랜치의 `/` 뒤 |
| 순서 | [1차] P00 → P01 → P02 → (P03 ∥ P04) → P05 → P06 → P07 · P08 → P09(사람의 전체 재확인, `v0.1.0`) → [2차] Q01 → Q19(의존 우선, `v0.2.0`) → [3차] R(11.1절 순서) → [실험] X(`17-experiments.md`) |
| 직렬 | 1인 프로젝트라 기본은 직렬이다. P03 ∥ P04(둘 다 P02 뒤), P07 ∥ P08은 병렬이 가능한 조합일 뿐이다(3.2절, D-102) |
| 확인 | 머지한 작업의 단계 S를 다음 배포일에 확인한다. 배포일 묶음 추천은 P03·P05·P08 뒤, P09는 전체 재확인(D-037 보정 · D-102, 5.1절) |
| 사람 | `/aidlc`는 사람이 VS Code에서 연다. scope 선택·질문 답·게이트 승인은 사람이 한다. 클라우드 세션은 대신하지 않는다(`AGENTS.md` 6) |
| 에이전트 | 코드·단위 테스트·`cdk synth`까지. AWS 호출·배포·실제 모델 호출·규제 사이트 호출은 하지 않는다 |
| 끝 검사 | `make check`(10.1절) |

## 1. 진행 방식

### 1.1 한 작업을 돌리는 순서

| 단계 | 누가 | 무엇 |
| --- | --- | --- |
| 1 | 사람 | `develop`을 최신으로 받고 작업 브랜치를 딴다(`feat/p02-collect`). 훅은 clone마다 켠다(H-06) |
| 2 | 사람 | VS Code에서 9.2절 틀로 `/aidlc`를 연다. scope는 사람이 `--scope`로 적는다(추천은 9.1절). 적지 않으면 에이전트가 계획을 제안하고 사람이 고르는 질문이 뜬다 |
| 3 | 사람 + AI-DLC | 질문·게이트에 사람이 직접 답·승인한다. 기준선이 이미 답한 것은 다시 묻지 않고, 없거나 어긋난 것만 묻는다(H-17) |
| 4 | 에이전트(사람 요청) | 게이트 승인마다 커밋 1개(`aidlc(<label>): <단계> 승인`, 코드가 든 커밋은 `feat(<label>): …`). AI-DLC는 요청받을 때만 커밋하므로 이 규칙을 시작 문구에 넣는다(9.2절) |
| 5 | 에이전트 | 코드·단위 테스트·`cdk synth`까지 쓴다. `make check`가 통과해야 한다 |
| 6 | 사람 | PR 올리기 전에 `git fetch origin && git merge origin/develop`, diff 전체를 한 번 읽는다(`CONTRIBUTING.md` 3) |
| 7 | 사람 | PR 제목은 커밋 형식(`feat(p02-collect): 수집 경로 추가`). 본문은 템플릿 칸 + 12절 보고 4칸. CI `policy`·`pr-rules`와 빌드·테스트 잡이 초록이면 Squash 머지 |
| 8 | 사람 | 머지한 작업의 단계 S를 다음 배포일에 WSL에서 확인한다(5.1절, D-102). 수치는 `docs/worklog.md` |

### 1.2 이 기준선의 위치

| 규칙 | 내용 |
| --- | --- |
| 정본 | 이 기준선은 `/aidlc` 산출물이 아니다(intent·게이트·audit 없음). intent의 첫 입력이다 |
| intent 산출물 | `aidlc/`의 intent 설계 산출물이 그 intent의 정본이다. 기준선과 다르게 정해지면 같은 PR에서 기준선을 고친다(D-018) |
| 산출물 위치 | `aidlc/spaces/default/intents/<YYMMDD>-<label>/`. 받은 문서의 `aidlc-docs/`는 쓰지 않는다 |
| 브랜치 종류 | `CONTRIBUTING.md` 1.2 표. 코드가 드는 intent는 `feat/`, P09에서 찾은 결함은 `fix/`, 코드가 생기는 실험은 `feat/x07-…`(`00-conventions.md` 5절). `scripts/check-branch.sh`가 `feat/p00-kickoff` 꼴을 통과시킨다 |
| 설정·CI | 스택은 D-021로 확정됐다. P00이 매니페스트·CI 잡(`build-test`·`py39`)·Dependabot·`.gitignore`·`.env.example`을 함께 만든다(`AGENTS.md` 2, D-025) |
| 한 일 기록 | `CHANGELOG.md` "미배포" + `agent-docs/PROGRESS.md` "최근 변경" 10줄. 측정값·시작값 변경·실험 결과·배포 확인 수치는 `docs/worklog.md` 하나(D-024) |
| 문서 갱신 | 문서·폴더를 더하면 같은 PR에서 `agent-docs/INDEX.md`(코드 지도) 또는 `docs/STRUCTURE.md`와 README "문서" 절을 고친다(`AGENTS.md` 4) |
| 용어 | 작업 단위 = `P`·`Q`·`R`·`X`(= intent). Unit = AI-DLC가 Construction에서 나누는 묶음이고, 이 리포에서는 영역 문서의 구현 조각(`CL-01` 등)을 그대로 쓴다. 조각 ID가 없는 작업(P00·P01)은 카드의 `U1`~ |

## 2. 작업 단위 전체 표

브랜치 이름은 `00-conventions.md` 5절 규칙이다. scope는 추천이고 사람이 고른다(9.1절). 증거는 한 줄 요약이고 전체는 카드(4·6절)와 각 영역 문서의 "수용 기준"이다. 모든 작업은 먼저 `README.md` → `00-conventions.md` → 카드를 읽는다.

### 2.1 [1차] P00~P09

| ID | 목표 | 브랜치 | scope | 의존 | Unit | 끝났다는 증거 | 사람이 할 일 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P00 | 바닥: 매니페스트·빌드·폴더 골격·`rqa_common` 골격·`contracts/`·검사 명령·CI 잡 | `feat/p00-kickoff` | `classic` | 없음 | U1~U4(4.1절) | `make check` 통과, `make synth` 건너뜀 성공, CI `build-test`·`py39` 초록 | 게이트 승인·scope 확인(H-16) · 새 CI 잡을 필수 체크에(H-18) |
| P01 | CDK 앱 + `RqaSecurity`·`RqaNetwork`·`RqaData`(1차 최소) + 1차 DDL + 배포 수명 `make` 대상 | `feat/p01-infra-base` | `classic` | P00 | U1~U5(4.2절) | `make synth` 3스택, 불변식 테스트, 모든 `.sql`에 짝 `_rollback.sql`, CI `pg` 초록 | 계정 준비(H-19~H-23) · 단계 S0 |
| P02 | 수집: `sources.yaml`·표본·수집 Lambda·판정·레지스트리·수집 SF | `feat/p02-collect` | `classic` | P01 | CL-01 · CL-02 · CL-04~CL-08 | 판정·해시·키·매니페스트·표본 테스트(네트워크 0), `sample_s1.py`가 `s1_sample.csv`를 바이트까지 재현, `make synth`에 `RqaIngest` | `collector_contact`(H-25) · 표본 확인(H-26) · 손 파일(H-27) · 이용 조건(H-28) · `tests/live`(H-29) · 단계 S1 |
| P03 | 날짜 식별·근거 계층·결과 CSV 18칸 | `feat/p03-dates-csv` | `express` + `--plan-approval on` | P02 | CL-03 · CL-09 | 근거 계층 6단계·`check_needed` 우선순위 테스트, CSV 헤더 18칸·BOM·수식 주입 방어 | `date_rules` 승인(H-30) · 단계 S2 |
| P04 | 파싱: 어댑터·조항 분할·품질 검사·파싱 Lambda·컨테이너 정의 | `feat/p04-parse` | `classic` | P02 | PI-01~PI-04 | 어댑터·분할·검사·`clause_key` 스냅샷 테스트, 로컬 파싱 산출물 스키마 통과, 같은 입력 두 번 `parser_version`·`text_sha` 같음 | 컨테이너 빌드·RIE 스모크(H-31) · 단계 S3 |
| P05 | 적재 SF·Glue `rqa-load`·curated·KB·그래프 최소(간선 3종)·닫기·최소 반출 | `feat/p05-ingest-kb-graph` | `classic` | P01 · P02 · P04 | PI-05~PI-09 · KG-01~KG-03 | 변환·구간·간선·사이드카·닫기·멱등 테스트(시점 픽스처, `pg` 마커), `make synth`에 KB·SF·Glue | KB 스모크(H-32) · 재개 지연 측정(H-33) · 단계 S4·S5 |
| P06 | 에이전트: 도구 3개·Strands 에이전트·인용 검증·Runtime·`RqaAgent` | `feat/p06-agent` | `classic` | P05 | AG-01~AG-08 · KG-04 | 도구 3개·인용 검증·필터 강제·`cannot_answer`·주입 테스트, 가짜 모드 CLI가 `compose_output` 통과 JSON, `make synth`에 `RqaAgent` | 인증 방식 확인(H-34) · 단계 S6·S7 |
| P07 | 웹: FastAPI·SSE·SPA 최소·`RqaWeb` | `feat/p07-web` | `classic` | P03 · P06 | WB-01~WB-08 | SSE 순서·ping·401·CSV 테스트, SPA 빌드, `make synth`에 `RqaWeb`, CI `web` 초록 | 웹 배포 확인(H-35) · 단계 S8 |
| P08 | 평가: 골든셋 3종 형식·검사기·실행기·LLM 채점·날짜 대조 | `feat/p08-eval` | `classic` | P06 (P03 함수 사용) | EV-01~EV-08 | 지표·`check_gold`·채점 파싱·날짜 대조·평가기 메타 테스트, `make check-gold`·`eval-qa`·`eval-dates` 가짜 모드 | 골든셋 검수(H-36) · 평가 실행·기준선 커밋(H-37) · 조합 모델 비교와 `models.yaml` PR(H-38) · 단계 S9 |
| P09 | 사람의 전체 재확인(단계 S0~S9) + 1차 릴리즈 `v0.1.0` | 없음(사람, WSL) | — | P00~P08 머지 | CL-10 | 단계마다 증거, 수치를 `docs/worklog.md`에 | 전부(H-39~H-41, 5절) |

### 2.2 [2차] Q01~Q19

순서는 Q01 → Q19이고 의존이 우선이다(D-071). `PHASE` 기본을 2로 올리는 것은 처음 시작하는 Q PR이다(CDK `-c phase=2`, 받은 13 §4). 각 Q의 scope는 9.1절 표다.

| ID | 목표 | 브랜치 | scope | 의존 | Unit | 끝났다는 증거 | 사람이 할 일 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | 사유 요약: LLM 요약 + 인용 대조(8자 이상, 원문 글자 그대로) + 별도 검증 호출(CORRECT·WRONG·UNSURE) | `feat/q01-reason-summary` | `express` + `--plan-approval on` | P03 | CL-17 | 인용 대조 통과율 측정값, WRONG은 버려지고 UNSURE는 `check_needed = unsure` | 통과율 확인 |
| Q02 | 가짜 개정·차단 대응 전부(급감 20%·조용한 정정·과거 해시 찾기·연속 실패 백오프) + 허브 매칭 | `feat/q02-collect-guards` | `express` + `--plan-approval on` | P02 | CL-12 | 규칙별 단위 테스트, 표본 재실행 시 가짜 새 판 0 | `robots_override` 예외 PR 판단(H-28) |
| Q03 | Playwright Lambda(컨테이너, 폰트·`wait_for`) | `feat/q03-playwright` | `classic` | P02 | CL-13 | 브라우저 필요 기관 1건씩 자동 수집 | 컨테이너 빌드·실사이트 확인(H-42) |
| Q04 | 247건 전체 날짜 식별 + EventBridge Scheduler 일정 실행 | `feat/q04-collect-all` | `express` + `--plan-approval on` | P03 · Q02 | CL-11 · CL-15 | 247행 CSV, 기관별 추출률·걸린 시간 기록 | 비용을 잰 뒤 Scheduler 켜기(H-43) |
| Q05 | Harness 수집 에이전트(SF `invokeHarness`, 실패 시 AI 보완) | `feat/q05-harness` | `classic` | Q03 | CL-14 | CDK 한 번 배포해 보고 되면, 보완 결과가 `manual`과 구분 표시 | 배포 시험, 안 되면 제외(H-42) |
| Q06 | 파싱: 스캔 Textract(SF 비동기, `_ocr/` 재사용) · 표 규칙 전부 | `feat/q06-ocr-tables` | `classic` | P04 | PI-10 · PI-17 | 스캔 섞인 PDF 골든셋 통과, 스로틀 시 동시 수 낮춤 | Textract 한도 확인(H-21) |
| Q07 | parse-ci(GitHub Actions, AWS 없이 파싱 골든셋 회귀) + 일반 규칙 대체 경로 | `feat/q07-parse-ci` | `express` + `--plan-approval on` | P04 · P08 | PI-18 · EV-10 | 기준 미달 PR이 실패 | 파싱 골든셋 검수(H-44) · 발췌는 이용 조건을 확인한 출처만(H-28, D-101) |
| Q08 | 적재: Map B(조항 비교·`clause_change`) + Glue 분리(abox-load·curated-build) + 위치 번호형 키 짝 유사도 검사(GR-03) | `feat/q08-compare-glue` | `classic` | P05 | PI-12 · PI-13 | 판 2개 문서의 `change_type` 산출, `rqa-load`와 같은 결과(지문 대조) | 배포 확인 |
| Q09 | 적재 게이트 전부(10% 감소 보류·지문·일일 한도) + 적재 Guardrails G3 + 개정 알림 SNS + 무효화·다시 잇기 | `feat/q09-load-gates` | `classic` | Q08 | PI-11 · PI-14~PI-16 · EV-14 | 게이트별 테스트, 무효화 뒤 사슬이 다시 이어짐, 실질 변경 있을 때만 메일 | 알림 메일 1통 확인(H-45) |
| Q10 | 그래프: YAML TBox + `tbox.py` 지도, 간선 `ISSUED_BY`·`REPLACES`·`REFERENCES`·`ABOUT`, 판 유효 구간 전부 | `feat/q10-graph-tbox` | `classic` | Q08 | KG-05~KG-12(U1·U2·U3, 6.10절) | 적재 게이트 0건, `REFERENCES`·`ABOUT` 표본 정밀도 기록 | 표본 판정 · 포함 여부(H-45) |
| Q11 | 검색: 도쿄 Cohere 리랭크(폴백 포함) · 번역 질의 튜닝 · 기관 필터 완화 · 중복 접기 · `codes` 필터 | `feat/q11-retrieval` | `express` + `--plan-approval on` | P06 | AG-13 | 리랭크 앞뒤 r@5 비교, `rerank_fallback` 비율 기록 | 도쿄 모델 접근 확인(H-21) |
| Q12 | 에이전트: Strands Graph 6노드 + 호출 예산 | `feat/q12-agent-graph` | `classic` | P06 · Q11 | AG-12 | 질문 유형 3종 + 시점 질의 인용 답, 라우터 재현율 측정 | 질문 점검 |
| Q13 | 도구 10종 Lambda 2개 + Gateway(MCP) + Policy(Cedar) | `feat/q13-gateway-tools` | `classic` | Q12 · Q10(U1) | AG-09~AG-11 | 도구마다 정상·0건 1회, 허용·거부 시험, 영향도 질문 1건, `review` 등록 검증 | 배포 시험(H-42) |
| Q14 | Guardrails G1·G2(Standard) · Memory | `feat/q14-guardrails-memory` | `express` + `--plan-approval on` | Q12 | AG-14 · AG-15 | 골든셋 정상 질문 차단 0, 대화 이어가기 1회 | 배포 확인(H-42) |
| Q15 | 웹 2차: 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과·관리(보기만)·개정 현황 | `feat/q15-web-phase2` | `classic` | P07 · Q08 · Q13 | WB-09~WB-15 | 화면별 E2E 1회, 접근성 항목 확인 | 화면 확인(H-46) |
| Q16 | 평가 지표 전부(언어별·유형별·엄격/관대·MRR·후보 재현율·Wilson 구간·갈리는 문항 수) + promptfoo 인젝션 + 그래프 사용률 | `feat/q16-eval-full` | `classic` | P08 · Q12 | EV-09 · EV-12 | 보고서에 지표 전부, 인젝션 세트 20~30개 결과 | 실행·비용 승인(H-47) |
| Q17 | GitHub Actions CI/CD(OIDC 역할 2개, PR: synth + cdk-nag·parse-ci / 수동: 배포·평가 게이트) | `feat/q17-cicd` | `classic` | Q07 · Q16 | EV-11 | PR 검사 통과, 평가 기준 미달 시 평가 잡 실패 | OIDC·저장소 보안 설정(H-48) · 배포 후 평가(H-49) |
| Q18 | `RqaObservability`(대시보드·알람) + 운영 멈춤 장치(`result_code`·잠금·일일 상한) + 반출 전체형 | `feat/q18-observability` | `classic` | P05 · P06 · Q12 | EV-13 · CL-16 · AG-17 | 알람 1회 발생 시험, 반출 1회 실행 | 배포·알람·반출 시험(H-50) |
| Q19 | 패턴 승인 화면(`date_rules` 초안 검토). 2차 릴리즈 `v0.2.0`은 Q01~Q19 전부 머지 + H-50 뒤(3.3절) | `feat/q19-pattern-approval` | `express` + `--plan-approval on` | Q15 | WB-14 | 화면에서 승인 → 패치 글·링크·결정 기록 | PR로 `approved: true`(H-30) · 화면 확인(H-46) |

### 2.3 [3차] R01~R19

받은 14 §1의 작업 R01~R18과 새 작업 R19(D-091)다. 3차는 영역 문서에 요약만 있으므로 각 R의 설계는 그 intent의 설계 단계에서 하고(각 R은 9.1절 표의 scope대로), 새 계약은 덧붙이기로 `05-contracts.md` 장부에 올린다. 폴더·읽을 문서는 (추정)이다. 추천 순서는 11.1절.

| ID | 목표 | 브랜치 | scope | 의존 | 건드리는 폴더 | 읽을 기준선 문서 | 끝났다는 증거 | 사람이 할 일 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R01 | 후보 탐색 단계: `discovery` 칸·`meta.source_candidate`·`topics.yaml` 관련도로 새 문서 후보 | `feat/r01-candidate-discovery` | `classic` | Q05 · Q10(U3) · Q15 | `ingest/` · `config/` · `db/migrations/` | `06-collect-dates.md` · `08-graph.md` · `04-data-model.md` | 후보 10건 이상이 검토함에 뜸, 승인 후보가 `sources.yaml` 패치로 나감 | 후보 승인 |
| R02 | A2A: 수집 에이전트 ↔ Q&A 에이전트(로컬 HTTP 먼저) | `feat/r02-a2a` | `classic` | Q05 · Q13 | `agent/` · `ingest/collect/` · `infra/cdk/` | `09-retrieval-agent.md` · `06-collect-dates.md` | A2A 호출 1회 왕복, 권한은 Cedar로 제한 | 배포 시험 |
| R03 | 실행 이력 레이크: S3 Tables `crawl_history`·`parse_snapshot` + Athena. 2차의 `summary.json` 지문을 `parse_snapshot`으로 옮김 | `feat/r03-history-lake` | `classic` | Q09 | `infra/cdk/` · `glue/` | `04-data-model.md` · `07-parse-ingest-kb.md` · `13-infra-security-ops.md` | 과거 시점 조회 1회, 지문 대조로 적재 게이트 동작 | 서울 리전·요금 확인(H-51) |
| R04 | 막힌 호스트 시간 간격 재시도(6 → 12 → 24 → 48 → 72시간) | `feat/r04-host-retry` | `express` + `--plan-approval on` | Q02 · Q04 | `ingest/collect/` | `06-collect-dates.md` | 호스트 상태 표에 재시도 시각, 시험 입력으로 단계별 동작 | — |
| R05 | 개정 중요도: `clause_change`를 규칙 + LLM으로 높음·보통·낮음 분류 | `feat/r05-revision-importance` | `classic` | Q08 · Q09 | `ingest/compare/` · `agent/` | `07-parse-ingest-kb.md` · `08-graph.md` | 판정 근거(인용) 첨부, 표본 20건 사람 대조 정밀도 기록 | 표본 대조(H-45) |
| R06 | 파서 비교 실습: KB 기본 파서·FM 파서·Docling·로컬 파서를 파싱 골든셋으로 비교(X28 포함) | `feat/r06-parser-compare` | `classic` | Q07 | `ingest/parse/` · `tests/golden/parse/` | `07-parse-ingest-kb.md` · `12-eval.md` | 파서별 경계 F1·누락·표 불일치 표 1장 | 실행 |
| R07 | 비교 KB: S3 Vectors 기반 `rqa-kb-compare` + API `kb=compare` + 웹 토글 | `feat/r07-compare-kb` | `classic` | Q11 | `infra/cdk/` · `tools/search/` · `web/` | `04-data-model.md` · `05-contracts.md` · `09-retrieval-agent.md` · `11-web.md` | 같은 골든셋을 main·compare로 돌린 r@5·비용 비교 | 배포·실행 |
| R08 | 임베딩·KB 비교: Titan V2 대 한국어 특화 모델(X06a·X06b·X25) | `feat/r08-embedding-compare` | `classic` | R07 | `eval/` · `config/` | `09-retrieval-agent.md` · `12-eval.md` | 언어별 r@5·MRR 표 | 모델 라이선스 확인(H-51) |
| R09 | `EQUIVALENT_TO` 간선(기관 간 같은 주제 규정, 규칙 + 사람) | `feat/r09-equivalent-edge` | `express` + `--plan-approval on` | Q10 | `kg/` | `08-graph.md` | 표본 20쌍 정밀도 0.75 이상 기록 뒤 `enabled` 결정 | 표본 판정(H-45) |
| R10 | 그래프 실행별 되돌리기 + 정정 알림(다시 잇기·구간 닫기는 Q09로 옮김, D-076) | `feat/r10-rollback-invalidate` | `classic` | Q09 · Q10 | `glue/` · `kg/` · `ingest/compare/` | `07-parse-ingest-kb.md` · `08-graph.md` | 일부러 넣은 잘못된 실행을 되돌림 → 그래프가 직전 실행과 같음, 정정 메일 1통 | 시험 판 넣기 |
| R11 | 모델 비교: SSM `/rqa/models/{node}`만 바꿔 노드별 조합 비교 + LiteLLM 계층(AG-16) | `feat/r11-model-compare` | `classic` | Q16 | `eval/` · `config/` · `common/` | `09-retrieval-agent.md` · `12-eval.md` | 조합별 점수·지연·비용 표 | 실행·비용 승인(H-51) |
| R12 | 온라인 평가: AgentCore Evaluations로 배포일 질문 전수 채점(D-103) | `feat/r12-online-eval` | `classic` | Q16 · Q18 | `infra/cdk/` · `eval/` | `12-eval.md` · `13-infra-security-ops.md` | 배포일 질문 전수의 점수 표 1장 | 서울 리전·요금 확인(H-51) |
| R13 | 업로드: PDF·HWPX → `upload/` → `trust=untrusted` → 같은 파이프라인 | `feat/r13-upload` | `classic` | Q14 · Q15 | `web/` · `ingest/` | `11-web.md` · `04-data-model.md` · `13-infra-security-ops.md` | 업로드 1건이 검색·인용까지 | 시험 업로드 |
| R14 | 모델 관리: 관리 화면에서 모델 바꾸기(`PUT /api/admin/models/{node}`, 허용 목록 검증, SSM 쓰기, 변경 이력). 바꾼 값은 그날만이고 다음 배포에서 `config/models.yaml` 값으로 돌아간다(유지하려면 PR, D-100) | `feat/r14-model-admin` | `classic` | Q15 | `web/` · `config/` | `11-web.md` · `09-retrieval-agent.md` · `05-contracts.md` | 허용 목록 밖 모델 거부, 변경 기록 남음 | 허용 목록 확인 |
| R15 | 웹 날짜 선택·비교 보기: 기준 시점(`as_of`) 직접 고르기, 두 시점 답 나란히 | `feat/r15-asof-picker` | `express` + `--plan-approval on` | Q15 | `web/` | `11-web.md` · `09-retrieval-agent.md` | 같은 질문을 두 시점으로 물어 다른 인용이 나옴 | 화면 확인 |
| R16 | 비용 레이어 L0~L8(CDK context로 켜고 끄기) | `feat/r16-cost-layers` | `classic` | Q18 | `infra/cdk/` | `13-infra-security-ops.md` | 레이어별 배포·삭제 시간과 하루 비용 기록 | 배포·비용 기록 |
| R17 | 로컬 구성: docker compose(core·app·batch), `llm-proxy`, `config/runtime.{local,hybrid-kb}.yaml`, 어댑터 | `feat/r17-local-stack` | `classic` | R16 | `local/` · `config/` · `common/` | `03-architecture.md` · `13-infra-security-ops.md` | 같은 골든셋이 `aws`·`hybrid-kb`·`local` 3 프로필에서 돎 | 로컬 실행 |
| R18 | 반출·재현: Aurora·레지스트리·S3를 반출해 로컬에서 다시 띄우기 | `feat/r18-export-repro` | `classic` | R17 | `local/` · `eval/` | `04-data-model.md` · `13-infra-security-ops.md` | 반출본으로 로컬 결과 CSV·답이 AWS판과 같음 | 반출 실행 |
| R19 | 검토함 버튼으로 실행: 검토함에서 재수집·재적재 SF를 시작(`states:StartExecution` 한정, D-091) | `feat/r19-review-run` | `classic` | Q09 · Q15 | `web/` · `infra/cdk/` | `11-web.md` · `13-infra-security-ops.md` | 검토 항목에서 실행 1회, 허용된 상태 머신 밖 실행은 거부 | 화면 확인 |

## 3. 의존과 병렬

### 3.1 의존 그래프 (1차 + 2차)

근거: 받은 prompts/README §1 · 받은 P10 · 받은 13 §4. 받은 문서와 다른 간선은 P02 → P04 · P02 → P05 · Q13 → Q15 · Q12 → Q18 넷이다("받은 설계와 다른 곳", D-102). 3차 R의 의존은 2.3절 표다.

```mermaid
graph LR
  P00 --> P01
  P01 --> P02
  P02 --> P03
  P02 --> P04
  P01 --> P05
  P02 --> P05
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
  Q13 --> Q15
  P08 --> Q16
  Q12 --> Q16
  Q07 --> Q17
  Q16 --> Q17
  P05 --> Q18
  P06 --> Q18
  Q12 --> Q18
  Q15 --> Q19
```

그림과 같은 내용(글자 대체):

```text
[1차] P00 → P01 → P02 → P03 → P07
                  P02 → P04 → P05(P01도 필요) → P06 → P07(P03도 필요)
                                         P06 → P08 (P03의 결과 CSV 함수를 씀, 점선)
[2차] Q01←P03   Q02←P02   Q03←P02   Q04←P03·Q02   Q05←Q03
      Q06←P04   Q07←P04·P08   Q08←P05   Q09←Q08   Q10←Q08
      Q11←P06   Q12←P06·Q11   Q13←Q12·Q10(U1만)   Q14←Q12
      Q15←P07·Q08·Q13   Q16←P08·Q12   Q17←Q07·Q16   Q18←P05·P06·Q12   Q19←Q15
[3차] 2.3절 표, 순서는 11.1절
```

### 3.2 병렬 규칙

| 규칙 | 내용 |
| --- | --- |
| 기본 | 직렬이다. 1인이 게이트를 승인하므로 병렬의 이득이 작고 충돌 비용이 크다 |
| 병렬이 가능한 조합 | 다른 폴더만 건드리는 작업끼리만: P03 ∥ P04(둘 다 P02 뒤, D-102), P07 ∥ P08(받은 prompts/README §1) |
| 같이 고치지 않는 파일 | `infra/cdk/app.py` · `contracts/` · `infra/cdk/stacks/`의 같은 스택 파일(P02가 `RqaIngest`를 처음 등록하고 P05가 덧붙이므로 P05는 P02 머지 뒤) · `aidlc/spaces/default/intents/intents.json`(intent마다 행이 더해지는 커밋 파일이라 두 브랜치가 함께 고치면 충돌한다 — 엔진 코드 주석 기준, 파일 형식은 확인 필요) |
| 병렬하지 않는 것 | 같은 intent 안의 단계, 서로 의존하는 작업, `db/migrations/`의 같은 번호 대역을 쓰는 작업, `config/sources.yaml`을 같이 고치는 작업(P02·Q02·Q19) |
| 합치는 법 | 먼저 머지된 쪽 위에 나머지가 `git fetch origin && git merge origin/develop` 하고 CI를 다시 통과시킨다. `intents.json` 충돌은 두 행을 모두 남긴다. 충돌이 계약에 걸리면 멈추고 묻는다 |

### 3.3 2차 순서

| 항목 | 내용 |
| --- | --- |
| 순서 | Q01 → Q19. 받은 P10 표는 위에서 아래로 가면 모든 의존이 먼저 끝나 있다(D-071) |
| 받은 판단 B17 | "평가 → 검색 → 적재 → 그래프 → 에이전트 → 안전 → 수집 → 웹 → 운영"은 따르지 않는다. 평가(Q16)가 에이전트(Q12)에 의존해 맨 앞에 올 수 없고, 우선순위 사슬상 받은 13 §4가 위다 |
| 재배열 | 의존을 어기지 않는 재배열은 결정 없이 할 수 있다(예: 수집 묶음 Q01~Q05를 뒤로). 바꾸면 `agent-docs/PROGRESS.md`에 한 줄 |
| CDK phase | 처음 시작하는 Q PR이 `PHASE` 기본을 2로 올린다(`-c phase=2`). Q17에서 `oidc_ci`를 켜고 Q18에서 `RqaObservability`가 추가된다. 권한 경계는 만들지 않는다(D-103). `-c account=…`·`-c allowed_accounts=…`는 커밋하지 않는다 |
| 릴리즈 | `v0.2.0`은 Q01~Q19가 전부 머지되고 H-50(알람·반출 시험)이 끝난 뒤. 절차는 `CONTRIBUTING.md` 5절(`chore/release-v0.2.0` → `release: v0.2.0` → 태그) |

## 4. 1차 작업 카드 P00~P08

모든 카드 공통(받은 prompts/README §3·§6 · 받은 P0N "지킬 규칙"):

| 규칙 | 내용 |
| --- | --- |
| 먼저 읽기 | `README.md` → `00-conventions.md` → 카드 → 카드의 영역 문서 → 계약(`04-data-model.md`·`05-contracts.md`) → `15-test-strategy.md`. 다 읽기 전에는 코드를 쓰지 않고, 읽은 뒤 만들 파일 목록을 10줄 안으로 먼저 보인다 |
| Unit | 카드의 구현 조각 ID를 Unit으로 쓴다. 새 Unit을 지어내지 않는다. 순서는 영역 문서 "구현 순서" 절의 의존 |
| 계약 | 이름·키·칸을 `contracts/`·`04-data-model.md`(계약 정본)·`05-contracts.md`(장부·오류 코드 표 정본)와 다르게 만들지 않는다(D-102). 덧붙이면 같은 PR에서 스키마·예제·장부를 함께 고친다. 바꿔야 하면 멈추고 묻는다 |
| 하드코딩 금지 | 계정 ID·리전·ARN·시크릿·모델 ID·User Pool ID는 context·환경 변수·SSM(`/rqa/infra/{키}`·`/rqa/models/{node}`)으로 |
| 호출 금지 | 실제 AWS·모델 호출, 배포, 규제 사이트 호출을 하지 않는다. 테스트는 가짜 어댑터·moto·픽스처·CI의 PostgreSQL 컨테이너(`pg` 마커)로 |
| 테스트 | 모든 코드에 테스트(정상 1 + 오류·경계 2 이상). 줄 커버리지 80% 하한(`15-test-strategy.md`). `.only(`·조건 없는 `.skip(` 금지 |
| 요구 ID | requirements의 요구마다 기준선 ID(`F…`·`NFR-…`·`GR-…`)를 단다(`16-traceability.md` 2절) |
| 끝 | `make check` 통과 → 보고 4칸(12절) → `CHANGELOG.md`·`PROGRESS.md`·`INDEX.md` 갱신. 확인하지 못한 것은 `HANDOFF.md`로 넘긴다 |

### 4.1 P00 바닥

| 항목 | 내용 |
| --- | --- |
| 목표 | 다음 작업들이 계약을 깨지 않고 덧붙일 수 있는 바닥 |
| Unit | U1 빌드·검사 골격(루트 `pyproject.toml`·`uv.lock`·`Makefile`·ruff·mypy·pytest·`import-linter`·CI 잡) · U2 `rqa_common` 골격과 `rqa_common.ids`·S3 키 빌더 · U3 `contracts/` 1차 스키마·예제·`make contracts` · U4 폴더 골격·문서·정책 검사 보강 |
| 할 것 | 스택은 D-021로 확정됐다. 다시 묻지 않고 파일을 만들며, 설계 단계는 확정값 확인과 버전 핀(설치 시점 값)만 한다 · `make` 대상 `sync`·`lint`·`fmt`·`typecheck`·`test`·`test-py39`·`contracts`·`synth`·`check`(D-025). `synth`는 `infra/cdk`가 비면 "건너뜀"으로 성공 · pytest 마커 `live`·`aws`·`golden`·`pg`·`py39` · 기존 `ci.yml`에 잡 `build-test`·`py39` 추가(`policy`·`pr-rules`는 그대로) · Dependabot 앱 생태계 · `.gitignore` 보강 · `.env.example` · 정본 폴더 골격 · `rqa_common` 골격(`03-architecture.md` 모듈 표의 P00 몫: `envelope`·`errors`·`enums`·`ids`·`s3keys`·`schemas`(Pydantic 계약 모델)·`config`·`logging`·`ports`·`aurora`·`adapters/fake`. `models`(SSM 모델 설정)·`codes`는 P06) + ID 정규식 한 모듈 `rqa_common.ids`와 기준 벡터 `contracts/examples/ids.json`(D-095) + S3 키 빌더 · `contracts/` 1차 스키마 전부 + `examples/`, `schema_version` 패턴 `^1\.[0-9]+$`, 도구 입력 스키마 검사(D-027) · 스키마 ↔ Pydantic 대조 테스트(스키마 이력 하위 호환 검사기·자체 테스트·`x-schema-version`은 첫 MINOR 올림 PR에서, D-103), 3.9 런타임 테스트, import 방향 검사, `query_id`·`trace_id` 전파 자리(D-026) · `scripts/check-policy.sh`에 픽스처 크기·형식 검사 · 의존성 취약점·라이선스 게이트(`pip-audit`) · `config/thresholds.yaml` 파일과 로더 `rqa_common.config.thresholds()`·`bundle_path()`(키는 `aurora.*`만, 뒤 작업이 자기 영역 키를 더한다) · `config/targets_public.csv`·`s1_sample.csv` 칸 검사 테스트(내용은 바꾸지 않는다) · 폴더 골격 `.gitkeep` · `.editorconfig` 보강 · `docs/worklog.md` 머리와 한 줄 형식(4칸은 `13-infra-security-ops.md` 11절, 실험 표는 `17-experiments.md` 7절) |
| 하지 않을 것 | 기능 코드 · CDK 스택·Aurora DDL(P01) · `sources.yaml` 내용(P02) · 2차 요소(parse-ci·cdk-nag 게이트·OIDC 역할·배포·평가 워크플로·promptfoo·Gateway·Policy 파일) · 비공개 데이터·기존 시스템 코드 반입 · AI-DLC 설치·`CLAUDE.md` 작성·gitleaks 워크플로(이미 됨, D-013·D-017) · `.claude/settings.json` 수정(D-023) · `docs/metrics.md`·`docs/playbook.md`(D-024) |
| 먼저 읽을 것 | `01-requirements.md` · `03-architecture.md`(스택·폴더 트리·P00 산출물 표·`rqa_common`) · `04-data-model.md` · `05-contracts.md` · `15-test-strategy.md` · 받은 P00 · 받은 12 #9 |
| 산출물 | `03-architecture.md`의 P00 산출물 표 · `contracts/*.schema.json`·`contracts/examples/` · `common/rqa_common/` · `tests/unit/` · `.github/workflows/ci.yml` 잡 |
| 수용 기준·증거 명령 | `make check` 통과(lint 오류 0 · 테스트 실패 0 · 스키마·예제·Pydantic 대조 통과 · `synth` 건너뜀 성공 · `check-policy`·`lint-md` 통과) · `make test-py39` 통과 · ID·키 빌더 테스트가 정상·오류 각 2개 이상이고 `ids.json` 기준 벡터와 일치 · 폴더 목록이 `03-architecture.md` 트리와 같음 · CI `build-test`·`py39` 초록 |
| 다음에 넘길 것 | 핀으로 고정한 버전 목록 · `make` 대상 도움말 · 새 CI 잡을 필수 체크에 넣기(H-18) · P01이 쓸 `Ctx`·SSM 키 이름 자리 |

### 4.2 P01 CDK 앱과 기반 스택

| 항목 | 내용 |
| --- | --- |
| 목표 | CDK(Python) 앱 골격 + 1차 최소 `RqaSecurity`·`RqaNetwork`·`RqaData`, `make synth` 통과, 배포 수명 `make` 대상 |
| Unit | U1 CDK 앱 골격(`app.py`·`cdk.json`·`config.py`의 `Ctx`·계정 가드·태그) · U2 `RqaSecurity` · U3 `RqaNetwork` · U4 `RqaData`(S3·Aurora·DynamoDB·시크릿·DDL 커스텀 리소스·SSM 인프라 키) · U5 `db/migrations/` 1차 스키마 + 장부 + CI `pg` 잡 + 배포 수명 `make` 대상 |
| 할 것 | 스택 이름·context 키 표 · 계정·`allowed_accounts`는 context로만, 허용 밖 계정이면 `cdk synth` 실패(가짜 context 값으로 단위 테스트) · Network: Aurora 전용 VPC·격리 서브넷 2개·S3 게이트웨이 엔드포인트·보안 그룹, NAT·IGW·퍼블릭 서브넷·인터페이스 엔드포인트 0 · Data: S3 버킷(SSE-KMS·Bucket Key), Aurora PostgreSQL Serverless v2(최소 0 ACU, Data API), DynamoDB 레지스트리, DB 사용자 시크릿, DDL 적용 커스텀 리소스 · 인프라 값은 SSM `/rqa/infra/{키}`로 내보냄(스크립트·CI는 `--outputs-file`에 기대지 않음) · `db/migrations/` 1차 스키마(`meta`·`kg`·`review`·`app`·`bedrock_integration`) + 짝 `_rollback.sql` + 마이그레이션 장부 `meta.schema_migration`(D-095) · CI `pg` 잡: PostgreSQL(pgvector) 서비스 컨테이너에서 마이그레이션 적용·롤백(D-050) · `make synth`가 테스트 전용 자리표시 값을 넘김 · `make outputs`·`env`와 배포 수명 대상 `deploy`·`down`·`down-all`·`pause`·`resume`·`leftovers`·`user`(전부 사람 실행, D-093) · cdk-nag는 "경고만"으로 켬 · `aws_cdk.assertions` 불변식 테스트 |
| 하지 않을 것 | `RqaAgent`·`RqaIngest`·`RqaWeb`(P02·P05·P06·P07) · `RqaObservability`(Q18) · Bedrock KB(P05) · S3 Vectors 비교 KB(R07) · S3 Tables(R03) · 선택 스택(`RqaAccess` 없음, Query Editor로 충분, D-103) · 권한 경계(만들지 않음, D-103) · OIDC 역할·cdk-nag 게이트·CI 배포(Q17) · WAF·Neptune·OpenSearch·Aurora DSQL·NAT · `fromLookup` · Budgets(스택 밖 콘솔, H-19) |
| 먼저 읽을 것 | `03-architecture.md`(스택·폴더·이름) · `04-data-model.md`(Aurora·레지스트리·마이그레이션 장부) · `13-infra-security-ops.md`(스택·context·배포 수명·removal policy) · `15-test-strategy.md` · 받은 P01 · 받은 05 §1~§4 |
| 산출물 | `infra/cdk/`(앱·3 스택·테스트·README에 배포 순서 3줄) · `db/migrations/*.sql`·`*_rollback.sql` · `Makefile` 대상 · `ci.yml`의 `pg` 잡 |
| 수용 기준·증거 명령 | `make check` 통과 · `make synth`가 3 스택 합성(`cdk.out`에 템플릿 3개) · 불변식(NAT 0·IGW 0·Aurora 최소 0 ACU·Data API 켜짐·버킷 퍼블릭 차단·암호화·태그 `project=rqa`) · 허용 밖 계정 context에서 합성 실패 테스트 · 12자리 계정 값이 `infra/cdk`에 없음(테스트 자리표시 제외) · 모든 `.sql`에 짝 `_rollback.sql` · `pytest -m pg`가 적용 → 롤백 → 재적용 통과 |
| 다음에 넘길 것 | SSM 인프라 키 목록 · 커스텀 리소스 주의점 · 배포 순서(`RqaSecurity` → `RqaNetwork` → `RqaData`)와 단계 S0 확인 명령 · `make pause`(일과 뒤 기본)·`make down`(고장·재설치)·`make down-all`(오래 안 쓸 때, 반출 뒤)의 차이(D-100) |

### 4.3 P02 수집

| 항목 | 내용 |
| --- | --- |
| 목표 | 1차 범위의 규칙 수집 경로: `sources.yaml`·표본·수집 Lambda·판정·레지스트리·`raw/`·매니페스트·수집 SF |
| Unit | CL-01(`sources.yaml` 골격·스키마·로더) · CL-02(`eval/sample_s1.py`) · CL-04(파일 검사·해시·판정 순수 함수) · CL-05(레지스트리·S3 기록) · CL-06(Lambda 핸들러) · CL-07(`rqa-collect` ASL + `RqaIngest` 수집 부분) · CL-08(`manual_put.py`) |
| 할 것 | `config/sources.yaml` 스키마(`contracts/sources.schema.json`)·로더·검증(없는 URL을 지어내지 않음), 정책 검사를 `scripts/check-policy.sh`에 · 사이드카 스키마 `contracts/raw_meta.schema.json`(D-022) · `eval/sample_s1.py`(인자 `--input`·`--must config/s1_must.csv`·`--swap`·`--per-site`, `config/s1_sample.csv`를 바이트까지 재현, D-033) · `config/golden_docs.csv`(받은 v0.1의 `in_golden = Y` 24행에서 결정적으로 생성). 첫 실행 입력 = `s1_sample` ∪ `golden_docs` 64행(D-031) · 수집 Lambda(출처별 fetch, robots, 해시 정규화 `hash_norm_version`·`hash_basis`, 판정 `NEW`·`CHANGED`·`UNCHANGED`·`BLOCKED`·`NOT_FOUND`·`ERROR`, `raw/` + `.meta.json`, 레지스트리 트랜잭션) · 1차는 허브 로직 없음: `hub_match`·`hub_search`·`browser`·`manual` 행은 `skip: manual_required` → `BLOCKED`, 같은 `site_code`에 직접 문서 주소가 있으면 `http`로 수집(D-029) · `kind`는 입력 값 그대로, `list_page`면 `check_needed = list_page`(D-034) · `LATEST` 속성과 `version_ord`(D-035) · User-Agent `rqa-collector/{version} (+{contact})`, `{contact}`는 context `collector_contact`로만(D-028) · 요청 간격은 SF `Wait` 상태로 · 매니페스트 `manifests/{run_id}.json` · 실행 요약 `staging/crawl/run_id=…/summary.{json,md}`(손으로 받을 행 목록 포함) · ASL `ingest/sfn/collect.asl.json` + 정의 정적 검증 테스트(상태 이름·`Next`·`Catch` 닫힘) · `make build-lambdas` · `tests/live/` 수동 스크립트(기본 실행 제외) · 변경 골든은 단위 테스트 픽스처로 재현(D-036) · `check_needed` 한 값을 고르는 `pick_check_needed()`(CL-04, D-038. 날짜 코드는 P03이 더함) · 날짜 자리 함수 `identify_dates`(P03이 채움) |
| 하지 않을 것 | 허브 매칭·가짜 개정·차단 대응 전부(Q02) · Playwright(Q03) · Harness(Q05) · Scheduler·247건 전체·Distributed Map·조건부 요청(ETag·If-Modified-Since)·`hash_norm_version`이 바뀔 때 옛 raw 재정규화(Q04, D-103) · SQS·Pipes·SNS 알림 · S3 Tables 이력(R03) · 후보 탐색(R01) · A2A(R02) · 날짜 식별·결과 CSV(P03) · 파싱(P04) · 적재 SF(P05) |
| 먼저 읽을 것 | `06-collect-dates.md`(구현 순서의 CL-01·CL-02·CL-04~CL-08) · `04-data-model.md`(레지스트리 접근 패턴) · `05-contracts.md` · `13-infra-security-ops.md`(`RqaIngest`) · 받은 P02 · 받은 13 §3·§6(받은 판단 A10·A11) · `config/targets_public.csv`·`s1_sample.csv`·`targets_notes.md` |
| 산출물 | `config/sources.yaml`·`s1_must.csv`·`golden_docs.csv` · `ingest/collect/` · `ingest/sfn/collect.asl.json` · `eval/sample_s1.py` · `infra/cdk/`의 `RqaIngest`(수집) · `tests/live/` |
| 수용 기준·증거 명령 | `make check` 통과(판정·해시·키·매니페스트·표본·ASL 검증, 네트워크 호출 0) · `python eval/sample_s1.py --input config/targets_public.csv …` 출력이 `config/s1_sample.csv`와 바이트까지 같음 · 골든 정답 문서 24행이 입력 집합 안 · `make contracts` 예제 통과 · `make synth`에 `RqaIngest` |
| 다음에 넘길 것 | P03이 읽을 레지스트리 필드 · P04가 읽을 `raw/`·`.meta.json`·레지스트리 판 항목 · P05가 읽을 매니페스트 · 손으로 받을 행 목록(MFDS·ICH 층은 전부 수동 대상, H-27) · P03이 채울 `identify_dates`·`pick_check_needed()` · 단계 S1 확인 명령 |

### 4.4 P03 날짜·결과 CSV

| 항목 | 내용 |
| --- | --- |
| 목표 | 제정일·시행일·개정일을 코드 규칙으로 뽑고 날짜마다 근거(`date_basis`)와 읽은 글(`date_snippet`)을 남겨 결과 CSV(18칸)를 만든다. LLM은 쓰지 않는다 |
| Unit | CL-03(`common/rqa_common/dates.py`) → CL-09(`common/rqa_common/collect_result.py`). `express`라 Unit 없이 한 계획이고 순서만 지킨다 |
| 할 것 | API 필드와 일반 추출기(본문·파일 이름)는 승인 없이 항상 돌고, 사이트별 `date_rules`만 승인(`approved: true`) 뒤 쓴다. 날짜를 못 찾았는데 승인된 규칙이 없으면 `pattern_missing`, 날짜 근거가 수집일뿐이면 `collection_only` · 근거 계층 `api_field` → `text_effective` → `page_field` → `text` → `file_name` → `collection`, `text_tail` 근거, confidence 시작값 · `DateResult`에 `repealed_date`(API 폐지일자 → `valid_to`, D-099) · `check_needed`는 한 값: P02가 만든 `pick_check_needed()`에 날짜 코드만 더하고(D-038), 우선순위 `crawl_suspect` > `list_page` > `date_conflict` > `same_date_review` > `pattern_missing` > `collection_only` > `unsure`로 고르고 전체는 레지스트리 `check_codes`(D-038) · 날짜를 만들지 않는 규칙(달력 검사·연도 하한·순서 모호한 꼴 거부·수집일보다 뒤 날짜·문서 날짜보다 앞선 시행 문구) · `candidates[]`에 버린 이유 + 설명 CLI · `date_snippet` 상한 300자(D-035) · 날짜를 못 찾아도 다음 행을 계속 처리 · `collect_result.py`(`rows_for_run`·`to_csv`, UTF-8 BOM·CRLF·RFC 4180, 수식 주입 방어: `=`·`+`·`-`·`@`로 시작하는 글 칸 앞에 `'`) + 얇은 CLI · `reason_summary`·`reason_quote`는 빈 값 · `ref_enfc`·`diff_vs_ref`는 항상 빈 값 |
| 하지 않을 것 | 사유 요약·인용 대조(Q01) · 패턴 승인 화면(Q19) · 개정 중요도(R05) · 247건 실행 설정(Q04) · `GET /api/collect/results.csv`(P07) · `date_rules` 실제 패턴을 지어내 `approved: true`로 넣기 |
| 먼저 읽을 것 | `06-collect-dates.md`(날짜 식별 모듈·결과 CSV·CL-03·CL-09) · `05-contracts.md`(결과 CSV 18칸·`collect_result` 스키마·CSV 표기) · P02가 만든 `ingest/collect/` · 받은 P03 · 받은 13 §7 |
| 산출물 | `common/rqa_common/dates.py` · `common/rqa_common/collect_result.py` · `tests/unit/test_dates.py` · `date_rules` 초안(`approved: false`) |
| 수용 기준·증거 명령 | `make check` 통과 · 근거 계층 6단계·`check_needed` 코드 각 1개 이상·우선순위 테스트 · CLI로 픽스처 행 CSV 생성 → 헤더 18칸 순서가 계약과 같고, `status`가 `NEW`·`CHANGED`·`UNCHANGED`인 행은 날짜 또는 `check_needed`가 있으며(D-094), 첫 바이트가 UTF-8 BOM · 날짜를 못 찾았고 승인된 규칙이 없는 출처는 `pattern_missing` · 수식 주입 방어 테스트 |
| 다음에 넘길 것 | P07이 부를 함수 이름·인자 · P08 날짜 평가가 읽을 필드 · `date_rules` 승인 대기 목록(H-30) · 단계 S2 확인 명령 |

### 4.5 P04 파싱

| 항목 | 내용 |
| --- | --- |
| 목표 | 수집 원문(`raw/`)을 `blocks.json`·`clauses.json`·`report.json`으로 바꾼다. 결과는 `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/` |
| Unit | PI-01~PI-03(어댑터 `ingest/parse/adapters/` · 분할 `ingest/parse/split/` + `config/clause_rules.yaml` · 품질 검사 `ingest/parse/quality.py`) · PI-04(파싱 Lambda 핸들러 + Dockerfile) |
| 할 것 | P02가 쓴 `raw/`·`.meta.json`·`sources.yaml`·레지스트리 판 항목을 읽는다(의존 P02, D-102). 날짜는 P02의 자리 함수 `identify_dates`를 쓴다(P03이 채움) · 출처 판별 → 어댑터(법령·행정규칙 API XML · kordoc HWP·HWPX·PDF · pdfplumber PDF · `html`. `law_cfr`는 enum 값과 합성 픽스처만, eCFR 어댑터는 입력에 21 CFR 본문 행이 생길 때 — 3차 후보, D-103) → 조항 분할(`clause_rules.yaml` 기반, 스키마 `contracts/clause_rules.schema.json`, `clause_key` 정규화는 YAML에 두고 코드에 기관별 분기를 늘리지 않음, `key_stability` 칸 포함) → 품질 검사(기대 조항 수·누락 `missing`·`moved`·`known`·스키마) · 조항 수가 기대의 절반 미만이면 검토 `rules_mismatch`로 두고 재분할하지 않는다(D-040) · `parser_version` = `parse-{semver}` + `+kordoc-{버전}` + `+rules-{h8}`, Python 의존성은 semver에 귀속하고 파싱 의존 잠금이 바뀌면 semver를 올리게 테스트로 강제(D-039) · 조각 머리 문장·헤더 제목에 쓸 값(GR-20) · `clause_key` 스냅샷 회귀 테스트 · `report.json` 집계 스크립트 · 파싱 Lambda(문서 하나 = 호출 하나) + 컨테이너 정의(ARM64, Node 24.22.2, 이미지 빌드는 사람 `make build-images`) |
| 하지 않을 것 | `method: baseline` 재분할·대체 경로(Q07) · Textract·스캔 OCR·표 규칙 전부(Q06) · parse-ci·골든셋 CI 게이트(Q07) · 파서 비교(R06) · Map A 상태 머신·적재 SF·Glue(P05) · `RqaIngest` 등록(P05) · 수집(P02) |
| 먼저 읽을 것 | `07-parse-ingest-kb.md`(파싱 절·PI-01~PI-04) · `04-data-model.md` · `05-contracts.md` · P02가 만든 `ingest/collect/`·`config/sources.yaml` · 받은 P04 |
| 산출물 | `ingest/parse/` · `config/clause_rules.yaml` · 파싱 Lambda 핸들러·Dockerfile · 합성 픽스처 |
| 수용 기준·증거 명령 | `make check` 통과(어댑터·분할·검사·스냅샷) · 로컬 파싱 CLI(이름은 세션이 정해 보고)로 세 파일 생성, 스키마 통과 · `report.json`에 조항 수·기대 대비·`missing`·`moved`·`known`·스키마 결과 · 같은 입력 두 번 `parser_version`·`text_sha` 같음 |
| 다음에 넘길 것 | P05가 쓸 핸들러 입력·출력 · 컨테이너 빌드 주의점(WSL arm64 빌드, kordoc이 Node 24.22.2에서 안 돌면 멈추고 묻는다, D-041) · 단계 S3 확인 명령(H-31) |

### 4.6 P05 적재·KB·그래프 최소

| 항목 | 내용 |
| --- | --- |
| 목표 | 1차 적재 경로: 적재 SF `rqa-ingest`(Map A 파싱) → Glue `rqa-load` → Bedrock KB 수집 1회. 그래프는 규칙 간선 3종(`HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`)과 닫기 |
| Unit | PI-05(`rqa-manifest-lambda`) · PI-06(적재 단계 연결, 그래프 쪽은 KG-02·KG-03을 가리키기만) · PI-07(`glue/curated_build.py`) · PI-08~PI-09(`glue/load.py` + `ingest/sfn/ingest.asl.json` → `eval/kb_smoke.py`) · KG-01(`kg/ids.py`) · KG-02(노드·간선 빌더, `glue/abox_load.py`) · KG-03(upsert·대조·닫기, `tests/fixtures/kg_temporal/`) · 반출 최소형(조각 ID 없음). `abox_load.py`·시점 픽스처·닫기는 KG-02·KG-03이 맡는다(D-102) |
| 할 것 | 적재 SF(매니페스트 입력 → inline Map A 파싱 → Glue `rqa-load` → `StartIngestionJob` 1회 → 결과 코드, KB 수집 통계를 SF 출력에) · `meta.clause` upsert(내용 해시가 같으면 다시 쓰지 않음), `kg.node`·`kg.edge`, `curated/kb/` 조항 파일 + 사이드카(`contracts/kb_metadata.schema.json`, `valid_from`·`valid_to`는 YYYYMMDD 정수, 현행 `99991231`, `kind = regulation`만) · 판 유효 구간(시작일 = 시행일 → 발행일 → 발행 기준 판 날짜, 수집일 안 씀, 반열림, 겹침 0·현행 판 1개) + 조항 단위 구간(GR-02) · `open_no_start` 판은 센티널 `VALID_FROM_UNKNOWN = 10000101`(D-043) · 문서 단위 재계산과 차집합 닫기, 닫히는 행이 현행의 50%를 넘으면 닫지 않고 `rules_mismatch`(GR-01, D-044) · `rules_mismatch` 판은 싣지 않고 `summary.json`의 `n_held`·`held[]`에(D-040) · 폐지 문서의 판·조항도 사이드카·`meta.clause`·`kg.node`(Version·Clause)에서 `doc_status = final`로 두고 `valid_to = 폐지일`로 구간만 닫는다. `withdrawn`은 레지스트리 DOC·LATEST와 Regulation `props.lifecycle`에만(D-099, 05 장부 "값 규칙 변경(사람 승인, D-099)" 행) · 폐지·대체 안내 `notices[]`·`replaces`는 그대로 함께 쓴다(D-045) · `doc_status`를 정하는 곳은 `rqa_common` 함수 하나 · 위치 번호형 키는 `key_stability` 표시만(짝 유사도 검사는 Q08, D-048 보정 · D-103) · 1차 TBox는 `kg/ids.py` 라벨 상수 + 최소 검사 4항목(D-046) · `presence.json`의 `run_id`는 적재 실행 ID(D-047) · 매니페스트에 `invalidate`가 오면 `LOAD_FAILED`(D-042) · `--dry_run` `plan.json` · 4중 집합 불변식 최소형 · `RqaData`에 Bedrock KB(Aurora pgvector, Titan V2) + 데이터 소스, `RqaIngest`에 파싱 Lambda·Glue·적재 SF · `eval/kb_smoke.py`(기관 층화 표본 20개, 검사 6개, 실행은 사람) · 시점 픽스처 `tests/fixtures/kg_temporal/` + 그래프 SQL 테스트(`pg` 마커) · 최소 반출·복원 스크립트(사람 실행) |
| 하지 않을 것 | Map B·Glue 분리·적재 게이트 전부·알림·무효화·`force_reprocess`(Q08·Q09) · YAML TBox·`tbox.py`·간선 4종·그래프 도구 5종(Q10·Q13) · S3 Tables·비교 KB(R03·R07) · 리랭크·번역 질의(P06·Q11) · Distributed Map·Textract(Q06) · Neptune·OpenSearch · 위치 번호형 키 짝 Jaccard 유사도 검사(Q08) |
| 먼저 읽을 것 | `07-parse-ingest-kb.md`(적재·유효 구간·curated·KB·PI-05~PI-09) · `08-graph.md`(KG-01~KG-03) · `04-data-model.md`(`meta.clause`·`kg`·KB 메타데이터·센티널) · `10-graphrag-review.md`(GR-01·02·05·16·20) · `13-infra-security-ops.md`(`RqaData`·`RqaIngest`·반출) · 받은 P05 |
| 산출물 | `glue/` · `kg/ids.py` · `ingest/manifest/` · `ingest/sfn/ingest.asl.json` · `eval/kb_smoke.py` · `infra/cdk/`의 `RqaData`(KB)·`RqaIngest` 덧붙임 · `tests/fixtures/kg_temporal/` |
| 수용 기준·증거 명령 | `make check` 통과(변환·구간·간선·사이드카·닫기·불변식·멱등: 같은 매니페스트 두 번) · `pytest -m pg`의 시점 픽스처(v1·v3 뒤 v2 삽입 뒤 사슬이 다시 이어짐 등) 통과 · `make synth`의 `RqaData`에 KB·데이터 소스, `RqaIngest`에 SF·Glue · 사이드카 예제가 메타데이터 칸을 모두 가짐 |
| 다음에 넘길 것 | P06이 쓸 KB ID SSM 키·필터 키·`revision_chain`이 읽을 테이블 · 사이드카 이름 규칙·KB 숫자 필터 + HYBRID는 단계 S4에서 확인(H-32) · 0 ACU 재개 지연 측정값(H-33, 실험 X24를 합침, D-103) · 표본에 개정 전후 판 쌍이 없으면 `SUPERSEDES`가 0이라는 보고 |

### 4.7 P06 에이전트

| 항목 | 내용 |
| --- | --- |
| 목표 | AgentCore Runtime 위 Strands 에이전트 1개: 질의 처리 → 도구 3개(`search_clauses`·`get_clause`·`revision_chain`, 프로세스 안 함수) → 답 조합 → 인용 검증(코드) → `compose_output` |
| Unit | AG-01(`rqa_common` 채움) · AG-02(`tools/search/impl.py` + `tools/gateway_tools.json` 3종) · AG-03 + KG-04(`tools/graph/impl.py`의 `revision_chain` + `pg` 테스트) · AG-04(인용 검증 `agent/verify.py`) · AG-05(질의 처리·조합 노드) · AG-06(라우터) · AG-07(진입점 `agent/app.py`·`query_log`·로컬 실행) · AG-08(`RqaAgent` 스택 `cdk synth`) |
| 할 것 | 도구(시간·상태 필터는 도구 코드가 붙임, LLM은 허용된 인자만, 알 수 없는 인자 무시, 오류는 코드 + 다음 행동 힌트) · 관할 묶음 `config/agency_groups.yaml`로 기관 필터를 넓힘(D-030, D-052) · `search_clauses` 안 코드 조회 채널 최소형(D-060) · 검색 뒤 `meta.clause` 재확인(GR-16) · 한·영 두 번 조회는 Runtime 쪽 래퍼, 합치기는 RRF(k = 60), 근거 묶음 단계, 재시도 가능한 도구 오류는 `error`로 끝냄, 같은 인자 재호출은 캐시, 주입 방어(D-062) · 경로별 인용 검증(GR-24), 실패 인용은 버리고 근거 없으면 `cannot_answer` · 1차 `abort`는 `time_limit`만(D-058) · `meta.as_of_source`와 날짜 규칙(D-056) · `QueryPlan` 스키마 `contracts/query_plan.schema.json`, `sub_questions[]` 선택 칸 `as_of`(D-061) · `error.code` 8종 + 선택 칸 `detail`(D-054) · 현행 판 `valid_to`는 출력에서 `"9999-12-31"`(D-055) · `kb = compare`는 `400 INVALID`(D-059) · `rqa_common.models`(SSM 모델 설정)·`rqa_common.codes`(조항번호 추출)는 이 작업에서 만든다 · 모델 ID의 정본은 `config/models.yaml`이고 SSM `/rqa/models/{query,router,evaluate,compose,grader}`는 배포 때 그 값으로 만든다(D-100). 코드는 SSM에서만 읽고 허용 목록(`allowed[]`)과 대조, 조합 노드 기본은 Haiku(D-057) · LLM 호출에 `temperature`를 보내지 않고 구조화 출력은 `LLM` 포트 `structured(schema)` 하나(D-096) · 노드마다 `stage` 이벤트 · Runtime 진입점·컨테이너·로컬 CLI(가짜 모델·가짜 KB 모드, `--record`·`--replay`) · SSE 시퀀스 픽스처 `contracts/examples/sse/` · 프롬프트 버전 잠금 `agent/prompts/versions.lock` · `RqaAgent`(Runtime JWT 인바운드·SSM 모델 파라미터·최소 권한) · Cognito User Pool·그룹·앱 클라이언트는 `RqaData`(유지 스택)에 더하고 `RqaAgent`·`RqaWeb`은 참조만, 처음 콜백은 `http://localhost:5173/`만(D-100) · `sub`는 토큰에서만(GR-33) · `app.query_log` 1행 · 모델은 SQL을 쓰지 않음 · 1차 점검 질문은 3종 + `as_of` 1건(D-051) |
| 하지 않을 것 | Strands Graph 6노드·`token_budget`·`llm_calls` abort(Q12) · Gateway·Policy·도구 10종(Q13) · Guardrails·Memory(Q14) · 리랭크·기관 필터 완화 재검색·중복 접기·`codes` 필터·`match` 칸(Q11) · LiteLLM 계층·모델 비교(R11)·화면에서 모델 바꾸기(R14) · 온라인 평가·A2A(R12·R02) · 웹 코드(P07)·평가 스크립트(P08) |
| 먼저 읽을 것 | `09-retrieval-agent.md`(AG-01~AG-08, 상한 값) · `08-graph.md`(`revision_chain`·KG-04) · `05-contracts.md`(`compose_output`·`tool_outputs`·`sse_events`) · `10-graphrag-review.md`(GR-11·14~16·18·23~26·28~31·33·37·38) · `13-infra-security-ops.md`(`RqaAgent`) · 받은 P06 |
| 산출물 | `tools/search/impl.py`·`tools/graph/impl.py`·`tools/gateway_tools.json`(3종) · `agent/` · `config/models.yaml`·`agency_groups.yaml` · `infra/cdk/`의 `RqaAgent`와 `RqaData`(Cognito) 덧붙임 |
| 수용 기준·증거 명령 | `make check` 통과(도구 3개·인용 검증 통과·탈락·전부 탈락 → `cannot_answer`·필터 강제·결정적 주입 테스트·`revision_chain` `pg` 테스트) · `python -m agent.cli ask "<질문>" --fake`가 `compose_output` 통과 JSON과 노드 순서대로 `stage` 출력(CLI 이름은 받은 P09 기준, 다르면 보고) · 코드에 모델 ID 문자열 없음(설정 파일 제외, grep) · `make synth`에 `RqaAgent`, `RqaData`에 Cognito |
| 다음에 넘길 것 | P07이 부를 Runtime 호출 방식·토큰·세션 헤더 · P08이 쓸 CLI·결과 형식·`--replay` · 검색 함수 `retrieve_for_plan(plan, trace)`(서명·위치는 `09-retrieval-agent.md` 2절. P08 평가와 Q12 재검색이 같은 함수를 부른다, D-070) · Strands·`mcp` 버전 핀(받은 판단 C6) · Q12·Q13으로 가는 이음매(GR-29) · 단계 S6·S7 확인 명령(H-34) |

### 4.8 P07 웹

| 항목 | 내용 |
| --- | --- |
| 목표 | FastAPI(`/api`)가 `POST /api/chat`을 SSE로 중계(`meta`·`stage`·`final`·`abort`·`error` + ping), 결과 CSV·인용 카드 API, Vite + React SPA 2개 화면(채팅 + 인용 카드, 결과 CSV 내려받기), Cognito 로그인, `RqaWeb` |
| Unit | WB-01(FastAPI 골격·Dockerfile) · WB-02(`auth.py`·`require_role()`) · WB-03(`runtime.py`·`sse.py`·`/api/chat`·`/stop`) · WB-04(`/api/collect/results.csv`) · WB-05(`/api/clauses?ver=`) · WB-06(SPA 골격) · WB-07(채팅 화면) · WB-08(CSV 내려받기 화면) |
| 할 것 | `/api/chat`(첫 바이트 즉시 + 주기적 ping, 답은 `final` 한 번, `query_id` 발급과 응답 헤더 `X-Query-Id`) · `/api/chat/{session_id}/stop`, 소유 확인은 Runtime 세션 헤더 값 `sha256(sub + ":" + session_id)`(D-065) · `/api/clauses`는 `?ver=`만(D-063) · `/api/collect/results.csv`(P03 함수) · JWT 검증, 역할은 `require_role()`(`rqa_role` claim이 있으면 그것, 없으면 `cognito:groups`) · 웹 계층 오류는 8종으로 옮기는 표(D-054) · Lambda 스트리밍 어댑터(Function URL `RESPONSE_STREAM`) · SPA(fetch + ReadableStream, `EventSource` 안 씀, 단계 표시, `final`에서 답·인용 카드·확신도, "찾을 수 없음" 사유, `citations[].n`에 없는 `[n]`은 글자로) · 토큰은 Amplify v6 + `sessionStorage`(D-064) · 보안(마크다운 HTML 끔, `dangerouslySetInnerHTML` 금지, `rel="noopener noreferrer"`, CSP·HSTS·nosniff) · 접근성(`aria-live="polite"`는 `final`에서만, 인용 `[n]`은 버튼, 확신도는 글자도) + 자동 검사 · 화면 고정 문구(법률 자문 아님·수집 기준일) · `RqaWeb`(CloudFront + OAC, S3 SPA, Function URL `AWS_IAM` + 리소스 정책 두 권한, WAF 없음, Cognito는 `RqaData`의 것을 참조하고 콜백은 `RqaWeb`의 커스텀 리소스가 CloudFront 도메인을 더함(D-100), SPA 설정은 배포 때 만드는 `/config.json`, D-096) · `RQA_AUTH_MODE=fake`는 `RQA_ENV=local`일 때만 · CI `web` 잡 |
| 하지 않을 것 | 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과 화면·관리 화면(Q15) · 답변 피드백 API(만들지 않음, D-103) · `?key=&as_of=` 조회(Q15) · 업로드·모델 관리(R13·R14) · WAF·커스텀 도메인·토큰 단위 스트리밍 · 에이전트 로직 변경(P06, 필요하면 보고) |
| 먼저 읽을 것 | `11-web.md`(WB-01~WB-08, 테스트 포인트) · `05-contracts.md`(`sse_events`·`compose_output`·API 경로·CSV) · `06-collect-dates.md`(결과 CSV) · `13-infra-security-ops.md`(`RqaWeb`) · `contracts/examples/sse/` · 받은 P07 |
| 산출물 | `web/api/` · `web/spa/` · `infra/cdk/`의 `RqaWeb` · `web/api/tests/`·`web/spa/tests/` |
| 수용 기준·증거 명령 | `make check` 통과(SSE 순서 `: ping` → `stage`(`query`, `start`) → `meta` → `stage`… → `final`·ping·401·`/stop` 소유 확인·CSV 헤더 18칸·BOM) · 로컬 `uvicorn` 가짜 모드에서 `curl -N -X POST …/api/chat` 출력 순서 · SPA 빌드와 vitest 통과, 산출물에 `dangerouslySetInnerHTML` 없음(grep) · 배포 Lambda에 `RQA_AUTH_MODE`가 없음(assertions) · `make synth`에 `RqaWeb` · CI `web` 초록 |
| 다음에 넘길 것 | 배포 후 확인할 CloudFront·OAC 항목(POST 403이면 `x-amz-content-sha256`·리소스 정책 두 권한) · 단계 S8과 S0의 POST·SSE 왕복 확인 명령(H-35) · `make user`로 첫 사용자 만들기 |

### 4.9 P08 평가

| 항목 | 내용 |
| --- | --- |
| 목표 | 골든셋 3종(Q&A·날짜·파싱) 형식·검사기, Q&A 실행기(r@5·인용 정확도), LLM 채점 1개(정확성·근거성 각 0~2), 날짜 골든셋 대조. 결과는 파일과 `app.eval_run`·`app.eval_item` |
| Unit | EV-01(골든셋 형식 + `check_gold.py`) · EV-02(`eval/run_qa.py` 검색 평가) · EV-03(답 평가·인용 정확도·적절성) · EV-04(LLM 채점) · EV-05(결과 저장) · EV-06(`eval/run_dates.py`) · EV-07(`config/thresholds.yaml`의 평가 키·기록 틀. 파일·로더는 P00) · EV-08(`eval/invariants.py`) |
| 할 것 | Q&A 골든셋은 JSONL `tests/golden/qa/qa_gold.jsonl`(한 줄 한 문항, 로더는 확장자로 YAML도 읽음, D-068) + 스키마 `tests/golden/schema/` + 빈 틀 · v0.1 변환 `eval/convert_v01.py`와 `type` 대응(D-069) · 골든 선택 칸 `expected_tools`·`expected_reason`·`expected_facts`·`skip_fields`(D-070) · `tests/golden/check_gold.py`(정답 인용문이 원문에 있는지, 통과 문항만 점수, 신선도 `stale[]`) · `eval/run_qa.py`(엄격·관대(`alt_gold`) 두 점수, dev/test 분할, `--target local`, `--replay`, `golden_sha`, 직전 실행 대비 `summary.delta`) · r@5 분모 = 정답 문서가 적재된 검증 문항, 분모 수를 함께 적고 10 미만이면 참고값(D-094) · 거절 재현율과 거짓 거절률을 따로 잼 · 결정적 사실 일치 채점(`expected_facts`) · `eval/judge.py`(모델 ID는 설정, 프롬프트 `eval/prompts/grader.md`, 구조화 JSON, 실패는 1회 재시도 뒤 제외, 10% 넘으면 실행 실패) · `eval/run_dates.py` · 파싱 골든셋 형식·대조 함수 · 결과 저장(`eval/out/`(git 제외) + Aurora 어댑터) · 평가 기준선: 사람이 `run_qa.py --split all` 결과를 `eval/baselines/qa_all.json`으로 커밋한다(Q17 게이트가 이 파일과 견줌, D-087 보정 · D-102) · 측정 항목: SEMANTIC 대 HYBRID의 r@5와 상위 30 겹침률(GR-17) · 기관 필터 손실률(GR-14) · 평가기 메타 테스트(가짜 에이전트 4종: 항상 답함·항상 거절 등이 지표에서 구별됨) · `make check-gold`·`eval-qa`·`eval-dates` · 조합 모델 Haiku 대 Sonnet 1회 비교 절차(D-057, 실행은 사람). 결과로 기본을 바꾸면 `config/models.yaml`을 PR로 고친다(H-38, D-100) |
| 하지 않을 것 | 언어별·유형별 지표 전부·MRR·후보 재현율·Wilson 구간·promptfoo·CI 게이트·그래프 사용률(Q16·Q17) · 파싱 골든셋 문서·parse-ci(Q07) · 온라인 평가(R12) · 평가 대시보드(Q15) · 골든셋 문항·정답 지어내기 · 이용 조건을 확인하지 못한 출처의 긴 원문 커밋(D-067) |
| 먼저 읽을 것 | `12-eval.md`(EV-01~EV-08) · `15-test-strategy.md` · `05-contracts.md`(`compose_output`·결과 CSV) · `04-data-model.md`(`app.eval_run`) · P06의 `agent.cli` · P03 results 모듈 · P04 `report.json` · `docs/inputs/golden/v0.1/` · 받은 P08 |
| 산출물 | `tests/golden/{qa,dates,parse}/`·`tests/golden/schema/` · `tests/golden/check_gold.py` · `eval/` · `config/thresholds.yaml`의 `eval.*` 키 |
| 수용 기준·증거 명령 | `make check` 통과(지표가 손 계산 예와 일치·`check_gold`·채점 파싱·날짜 대조·메타 테스트) · `make check-gold GOLD=tests/unit/fixtures/qa_sample.jsonl`이 통과·탈락 목록 출력 · `make eval-qa GOLD=… FAKE=1`이 r@5·인용 정확도(엄격·관대)·거절 지표 결과 JSON · `make eval-dates CSV=… GOLD=…`이 행별 일치표 |
| 다음에 넘길 것 | WSL에서 실제로 돌릴 명령 · 채점 비용 주의(실행 전 호출 수 표시 + `--yes`, H-37) · 골든셋 검수·답 없음 문항 보완(최소 3 · 목표 6~8, H-36) · 기준선 `eval/baselines/qa_all.json` 커밋 · GR-17·GR-14 측정값 · 단계 S9 확인 명령 |

## 5. 배포 확인: 단계 S0~S9와 P09 (사람, WSL)

배포·실제 호출은 사람이 WSL에서 한다(에이전트는 실행하지 않는다). 명령 전체는 받은 P09와 `13-infra-security-ops.md`의 배포 절이 정본이고, 단계 증거의 정본은 `01-requirements.md` 7절이다. 사람의 로컬 확인 배포는 `develop`에서 해도 되고, CI/CD(`cd.yml`) 배포는 `main`만이다(D-102, `CONTRIBUTING.md` 1.1). 막히면 같은 단계 안에서 대응하고, 못 하면 내려놓은 것을 `docs/worklog.md`에 남긴다.

### 5.1 작업 → 단계 S 증거 (D-037 · D-102)

머지한 작업의 단계 S를 다음 배포일에 확인한다(D-037 보정, D-102). P09는 전체 재확인이다.

| 머지한 작업 | 다음 배포일에 확인하는 단계·증거 | 뒤 작업이 머지돼야 닫히는 증거 |
| --- | --- | --- |
| P01 | S0: `cdk bootstrap` → `RqaSecurity` → `RqaNetwork` → `RqaData` 배포, 모델 호출 1회씩, 스택별 배포 시간 | S0의 POST·SSE 왕복(P07) |
| P02 | S1: 표본 수집 + 손으로 받은 파일 등록, 행마다 `status`, 실행 요약 | S1의 "같은 매니페스트로 두 번 실행해 건수 동일"(P05) |
| P03 | S2: `date_rules` 승인 PR → 수집 재실행 → 결과 CSV | — |
| P04 | S3: 컨테이너 빌드·RIE 스모크, 로컬 파싱 | S3의 표본 전체 파싱(P05의 적재 SF) |
| P05 | S4: 적재 SF → KB 수집 → 스모크 · S5: 간선 3종을 SQL로 확인(사슬·구간 겹침 0·현행 판 1개) | S5의 `revision_chain` 도구 호출(P06) |
| P06 | S6: `RqaAgent` 배포, 도구 3개 단독 호출 · S7: Runtime 질문 점검 | S6의 r@5 측정(P08) |
| P07 | S8: `RqaWeb` 배포, 브라우저 확인 | — |
| P08 | S9: 골든셋 검수 → 평가 | — |

- 배포일 묶음(추천): P03 뒤(S0~S2) · P05 뒤(S3~S5) · P08 뒤(S6~S9). 배포 횟수를 줄인다.
- 일과 뒤 기본은 `make pause`다(Scheduler 끔 · 웹 Lambda 동시성 0 · 실행 중 SF 중지, 스택은 전부 남김). 서버리스라 쉬는 동안 과금이 거의 없고(월 4~8 USD 추정, H-41로 실측), 지우고 다시 만들면 Cognito 사용자·`sub`·CloudFront 도메인·손으로 바꾼 SSM 값이 바뀐다(D-100).
- 오래 안 쓸 때는 반출 뒤 `make down-all`. `make down`(`RqaWeb`·`RqaIngest`·`RqaAgent`·`RqaObservability` 삭제)은 고장·재설치용이다(D-100).

### 5.2 단계 증거(1차)

| 단계 | 하는 일 | 끝났다는 증거(1차) | 기록할 수치 |
| --- | --- | --- | --- |
| 사전(P01 머지 뒤, 첫 배포 S0 전) | AWS 계정·MFA·Budgets 알람 3개·SSO·Bedrock 모델·WSL 도구·계정 수준 가드·법령 API 키(H-19~H-24) | `aws sts get-caller-identity`가 계정 반환 · 알람 3개 존재 · 모델 호출 확인 | — |
| S0 계정·기반 | `make deploy`의 앞 3스택 (`RqaWeb` 뒤 POST·SSE 왕복) | Haiku·Sonnet·Titan V2 각 1회 성공 · 스택별 배포 시간 | 스택별 배포 분 |
| S1 수집 | 입력 64행(`s1_sample` ∪ `golden_docs`) 수집 + 직접 주소·`manual_put` | 자동 대상 성공 수 기록 + 직접 주소·`manual_put`으로 기관 8개 층 모두 `raw/`에 1건 이상(D-094) · 행마다 `status` | 수집 자동화율 · 기관별 시간·`BLOCKED` 수 |
| S2 날짜·CSV | `date_rules` 초안 → 승인 PR → 날짜 식별 → CSV | `status`가 `NEW`·`CHANGED`·`UNCHANGED`인 행은 날짜 또는 `check_needed` · 18칸 순서 · 엑셀에서 한글 정상 | 기관별 추출률·`collection_only` 비율 |
| S3 파싱 | 컨테이너 빌드·RIE 스모크 → 표본 파싱 | 문서마다 `report.json`·스키마 통과 · 기대 조항 수 ±10% | 기대 대비 조항 수·`missing` 문서 수 |
| S4 적재·KB | 적재 SF → KB 수집 → `eval/kb_smoke.py` | 실패 문서 0 · 기관 층화 표본 20개 중 19개 이상 자기 1위 · 스모크 검사 6개 통과(숫자 필터 + HYBRID 포함) | 적재 시간·조항 수·0 ACU 재개 지연 |
| S5 그래프 | 간선 3종 확인 | 사슬에 판 2개 이상 · 구간 겹침 0 · 현행 판 1개(표본에 개정 쌍이 없으면 픽스처 문서로) | 간선 수 |
| S6 검색·도구 | `RqaAgent` 배포 → 도구 3개 단독 호출 | 도구마다 정상 1회·0건 1회(`not_confirmed=true`) | r@5 첫 측정(P08 뒤, 분모 수 함께) |
| S7 에이전트 | Runtime 질문 점검 | 유형 3종 + `as_of` 질의 1건에 인용 붙은 답 · 답 없음에 `cannot_answer=true` · `app.query_log` 행 · 점검 질문 전부 60초 안 | 지연·인용 탈락 수 |
| S8 웹 | `RqaWeb` 배포 → 브라우저 | 로그인 → 질문 1개 → 단계 → 답·인용 카드 · CSV 열림 · Function URL 직접 호출 403 · 첫 `stage` 5초 안(웜 기준 = 직전 질문 뒤 5분 안, NFR-PERF-02) | 첫 `stage`까지 초 |
| S9 평가 | 골든셋 검수 → `make check-gold`·`eval-qa`·`eval-dates` | `app.eval_run`·`eval_item` 기록 · r@5·인용 정확도·LLM 채점·거절 지표·날짜 대조 · `check_gold` 통과 문항만 | 점수 전부 · 조합 모델 비교(H-38) |

### 5.3 P09 전체 재확인과 마무리

- P00~P08이 머지된 `develop`에서 S0 → S9를 한 번에 다시 확인한다(H-39·H-40). 표본 실행 결과 정리(CL-10)를 `docs/worklog.md`에 남긴다.
- 끝나면 `CONTRIBUTING.md` 5절 절차로 `v0.1.0`을 낸다(`chore/release-v0.1.0` → `develop` → `main` PR `release: v0.1.0` → 태그).
- 마무리는 `make pause`(기본, D-100). 쉬는 동안 상시 비용을 실측한다(H-41). 오래 안 쓸 때만 반출 뒤 `make down-all` → `make leftovers`. Budgets 50 USD 알림이 오면 채점·일괄 평가를 멈춘다.

## 6. 2차 작업 카드 Q01~Q19

목표·scope·의존·사람이 할 일은 2.2절 표가 정본이다. 4절의 공통 규칙이 그대로 적용된다. 계약 변경은 덧붙이기만이고 그 작업 PR에서 `05-contracts.md` 장부에 올린다. "예외 해소"는 `02-resolutions.md`의 1차 임시 예외를 2차 형태로 바꾸는 일이다. 모든 카드의 증거 명령에는 `make check` 통과가 포함된다.

### 6.1 Q01 사유 요약

| 항목 | 내용 |
| --- | --- |
| Unit | CL-17 |
| 할 것 | 개정 사유 LLM 요약 → 인용 대조(8자 이상, 원문 글자 그대로) → 별도 검증 호출(CORRECT·WRONG·UNSURE) → `reason_summary`·`reason_quote`를 채움 · 요약 Lambda는 collect SF의 날짜 단계 뒤에 돌고 레지스트리·결과 CSV에만 쓴다(`kg.judgement`에 쓰지 않음, D-102) · 모델은 SSM `/rqa/models/reason` |
| 하지 않을 것 | 결과 CSV 칸 추가·순서 변경 · 개정 중요도 분류(R05) · 날짜를 LLM으로 만들기 |
| 먼저 읽을 것 | `06-collect-dates.md`(CL-17) · `05-contracts.md` · 받은 P10 Q01 |
| 수용 기준·증거 명령 | 인용 대조·검증 분기 단위 테스트(가짜 모델) · WRONG은 버려지고 UNSURE는 `check_needed = unsure` · 사람이 잰 대조 통과율(시작값 70% 이상)을 `docs/worklog.md`에 |
| 다음에 넘길 것 | 통과율·비용 실측 · Q04의 247건 실행 때 호출 수 |

### 6.2 Q02 가짜 개정·차단 대응

| 항목 | 내용 |
| --- | --- |
| Unit | CL-12 |
| 할 것 | 규칙을 하나씩: 차단 급감 20% → 해시 되돌림(과거 해시 찾기) → 같은 라벨 다른 본문 → 호스트 상태·연속 실패 백오프 → `robots_override` → 허브 매칭·첨부 · `same_label_policy`(`auto_r2`·`review`)를 둘 다 구현하고 기본은 `auto_r2`(D-072) · S3 접두사 `review/same_label/…`를 덧붙이고 결정 뒤 90일 삭제(D-073) · 변경 골든은 단위 테스트 픽스처로(D-036) |
| 하지 않을 것 | Playwright(Q03) · 시간 간격 재시도(R04) · 검토함 화면(Q15) · robots Disallow 무시(예외는 `robots_override: true` + `reason`을 PR로만) |
| 먼저 읽을 것 | `06-collect-dates.md`(CL-12) · `04-data-model.md`(S3 접두사·호스트 상태) · 받은 P10 Q02 |
| 수용 기준·증거 명령 | 규칙별 단위 테스트 · 같은 픽스처로 두 번 실행해 가짜 새 판 0 · `same_label_policy` 두 값의 분기 테스트 |
| 다음에 넘길 것 | Q15가 기본을 `review`로 바꿀 자리 · 허브 매칭으로 자동이 된 행 수(사람이 표본 재실행으로 확인) |

### 6.3 Q03 Playwright Lambda

| 항목 | 내용 |
| --- | --- |
| Unit | CL-13 |
| 할 것 | Playwright Lambda 컨테이너(arm64, 한글 폰트, `wait_for`) + `sources.yaml`의 `fetch`·`match` 칸 · 1차에서 `BLOCKED`이던 `browser` 행을 자동화 |
| 하지 않을 것 | 로그인·CAPTCHA 우회 · Harness(Q05) · `manual` 행 자동화 |
| 먼저 읽을 것 | `06-collect-dates.md`(CL-13) · `13-infra-security-ops.md`(`RqaIngest`·컨테이너) · 받은 P10 Q03 |
| 수용 기준·증거 명령 | 핸들러 단위 테스트(가짜 브라우저 포트) · `make synth`에 컨테이너 함수 · 사람이 브라우저 필요 기관 1건씩 자동 수집 확인(H-42) |
| 다음에 넘길 것 | 빌드 시간·메모리 실측(2GB → 4GB 여부) · Q05가 쓸 호출 계약 |

### 6.4 Q04 247건 전체와 일정 실행

| 항목 | 내용 |
| --- | --- |
| Unit | CL-11 · CL-15 |
| 할 것 | 예외 해소: 수집 다운로드 inline Map·수동 시작·표본 → Distributed Map + `ItemBatcher` + `ResultWriter`, 247건 · EventBridge Scheduler(기본 꺼짐) + `cycle` 거름 + SNS 운영 알림 · 조건부 요청(ETag·If-Modified-Since)과 `hash_norm_version`이 바뀔 때 옛 raw 재정규화(1차에서 옮김, D-103) |
| 하지 않을 것 | Scheduler를 켠 채 배포하기(비용을 잰 뒤 사람이 켬, 받은 13 §8) · EMF 지표·알람(CL-16은 Q18) |
| 먼저 읽을 것 | `06-collect-dates.md`(CL-11·CL-15) · `13-infra-security-ops.md` · 받은 P10 Q04 |
| 수용 기준·증거 명령 | ASL 정적 검증 · Scheduler 기본 꺼짐 불변식(assertions) · 사람이 247행 CSV와 기관별 추출률·걸린 시간을 `docs/worklog.md`에(H-43) |
| 다음에 넘길 것 | 1회 실행 비용 실측 · `BLOCKED` 행 목록 |

### 6.5 Q05 Harness 수집 에이전트

| 항목 | 내용 |
| --- | --- |
| Unit | CL-14 |
| 할 것 | Harness 수집 에이전트 + SF `invokeHarness` 분기(규칙 수집 실패 시 AI 보완) · 보완 결과는 `manual`과 구분 표시 |
| 하지 않을 것 | 규칙 수집 경로 대체 · A2A(R02) · 후보 탐색(R01) |
| 먼저 읽을 것 | `06-collect-dates.md`(CL-14) · `09-retrieval-agent.md` · `13-infra-security-ops.md` · 받은 P10 Q05 |
| 수용 기준·증거 명령 | 분기 단위 테스트 · `make synth` 통과 · 사람이 CDK로 한 번 배포해 보고 안 되면 기능을 끄고 제외한다(받은 판단 C8, H-42) |
| 다음에 넘길 것 | 포함·제외 결과(R01·R02의 전제) |

### 6.6 Q06 스캔 OCR·표 규칙

| 항목 | 내용 |
| --- | --- |
| Unit | PI-10 · PI-17(`07-parse-ingest-kb.md` §14 보강 규칙) |
| 할 것 | 예외 해소: 파싱 Map A inline → Distributed Map + Textract 분기(SF 비동기) + `_ocr/` 재사용 · 표 규칙 전부·대비표·`parts_only` · `method` enum 값 추가는 MINOR 덧붙임으로 장부에(D-074) · `parser_version`에 마디를 더하지 않고 semver를 올림(D-039) |
| 하지 않을 것 | 대체 경로·parse-ci(Q07) · 파서 교체(R06) · GPU·Lambda 제한 시간 변경(실험 X17) |
| 먼저 읽을 것 | `07-parse-ingest-kb.md`(PI-10 · PI-17) · `05-contracts.md`(장부) · 받은 P10 Q06 |
| 수용 기준·증거 명령 | 표 규칙·OCR 분기 단위 테스트(가짜 Textract) · 모르는 enum 값을 읽는 쪽이 실패하지 않음 · 사람이 스캔 섞인 PDF로 확인, 스로틀 시 동시 수 낮춤 |
| 다음에 넘길 것 | Textract 쪽수·비용 실측 · Q07 파싱 골든셋에 넣을 스캔 사례 |

### 6.7 Q07 parse-ci와 대체 경로

| 항목 | 내용 |
| --- | --- |
| Unit | PI-18(`07-parse-ingest-kb.md` §15 일반 규칙 대체 경로) · EV-10 |
| 할 것 | 파싱 골든셋(`tests/golden/parse/`, 마커 없음) + 워크플로 `parse-ci.yml`(AWS 없이 회귀, 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/`을 바꾸는 PR에서 발동) + `make golden` = `pytest tests/golden/parse`(`testpaths`가 `tests/golden`을 빼므로 `make test`에서는 안 돎) · 골든 원문은 H-28에서 이용 조건을 확인해 `sources.yaml` `license`에 적은 출처만 짧은 발췌, 그 밖(확인 전 포함)은 구조만 흉내 낸 직접 쓴 합성 글(D-101) · 예외 해소: 조항 수 급감 때 일반 규칙 대체 경로 `method: baseline`(D-040) |
| 하지 않을 것 | 이용 조건을 확인하지 못한 출처의 발췌 커밋(D-101) · 배포·평가 워크플로(Q17) |
| 먼저 읽을 것 | `07-parse-ingest-kb.md`(PI-18) · `12-eval.md`(EV-10, 파싱 골든셋 기준) · `15-test-strategy.md` · 받은 P10 Q07 |
| 수용 기준·증거 명령 | 기준 미달 픽스처로 `make golden`이 실패 · 대체 경로 전환 테스트 · PR에서 `parse-ci` 잡이 도는 것 |
| 다음에 넘길 것 | 골든 사례 목록과 검수 상태(H-44) · `parse-ci`는 경로 조건 워크플로라 필수 체크에 넣지 않는다(D-007) |

### 6.8 Q08 조항 비교와 Glue 분리

| 항목 | 내용 |
| --- | --- |
| Unit | PI-12 · PI-13 |
| 할 것 | Map B `rqa-compare-lambda` + `meta.clause_change`(`change_type`) · 예외 해소: Glue `rqa-load` 1개 → abox-load·curated-build(코드 그대로. `rqa-glue-kg-propose`는 Q10 U3에서 만든다, D-102) · 위치 번호형 키 짝의 Jaccard 유사도 검사(`kg.pair_sim_min`, GR-03, P05에서 옮김, D-048 보정 · D-103) · 지문은 `summary.json`의 문서별 `{file_sha, n_clauses, content_hash}` |
| 하지 않을 것 | 적재 게이트·알림·무효화(Q09) · 개정 중요도(R05) · S3 Tables 지문(R03) |
| 먼저 읽을 것 | `07-parse-ingest-kb.md`(PI-12·PI-13) · `08-graph.md` · `04-data-model.md` · 받은 P10 Q08 |
| 수용 기준·증거 명령 | 판 2개 픽스처의 `change_type` 테스트 · 분리 전후 지문이 같음(테스트) · 짝 유사도 검사 테스트 · `pytest -m pg` |
| 다음에 넘길 것 | Q09·Q10·Q15가 읽을 `clause_change` 칸 · Glue 작업 이름 |

### 6.9 Q09 적재 게이트·알림·무효화

| 항목 | 내용 |
| --- | --- |
| Unit | PI-11 · PI-14~PI-16 · EV-14 |
| 할 것 | 예외 해소(받은 12 #6·받은 판단 B4): 건수 게이트(10% 감소면 `StartIngestionJob` 보류, `LOAD_HELD`)·지문·일일 한도 · 적재 Guardrails G3(`rqa-ingest-guard`, 프롬프트 공격 필터만) · 개정 알림 SNS · EV-14는 알림 메일 형식 검사만(적재 지문 대조는 R03, D-102) · 무효화(`action: invalidate`·`doc_status = invalid`·curated 삭제)·`trigger = reprocess`·`force_reprocess`("건너뛰기만 무시", D-042·D-049) · 무효화 뒤 다시 잇기·구간 닫기와 줄어듦 가드(max(10%, 5행), 해제는 `--allow_shrink "<사유>"`, GR-09, D-076) |
| 하지 않을 것 | 실행별 되돌리기·정정 알림(R10) · Guardrails G1·G2(Q14) · 이력 레이크·적재 지문 대조(R03) |
| 먼저 읽을 것 | `07-parse-ingest-kb.md`(PI-11·PI-14~PI-16) · `12-eval.md`(EV-14) · `13-infra-security-ops.md` · `10-graphrag-review.md`(GR-09·22) · 받은 P10 Q09 |
| 수용 기준·증거 명령 | 게이트별 테스트 · 시점 픽스처에서 무효화 뒤 사슬이 다시 이어짐(`pytest -m pg`) · 실질 변경이 없으면 알림을 만들지 않음 · 사람이 메일 1통 확인(H-45) |
| 다음에 넘길 것 | R10에 남는 범위 · R19가 부를 상태 머신 입력 |

### 6.10 Q10 그래프 TBox와 간선 4종

| 항목 | 내용 |
| --- | --- |
| Unit | U1 = KG-05·KG-06·KG-07·KG-08·KG-09·KG-12(TBox·`graph_sql`·규칙 간선·게이트·구간) · U2 = KG-10(`REFERENCES`) · U3 = KG-11(`ABOUT` 표본 범위 + `rqa-glue-kg-propose` Glue 잡). Q13은 U1에만 의존한다 |
| 할 것 | YAML TBox 4종 + `tbox.py` 지도, `python -m kg.lint` · 예외 해소: 그래프 SQL을 `kg/graph_sql.py`로 옮김(`revision_chain` 포함, 깊이 상한 `revisionMaxDepth: 20`) · Agency는 `issuer`로(D-030) · 시점 없는 노드 값과 간선 `asOf` 4값, `REFERENCES` 도착 판 규칙(D-080) · `draft` 간선 제외·재판정 조건·가드 예외(D-081) · `ABOUT`은 표본 범위만(전체 적용은 X41 결과 뒤): Haiku 제안 + Sonnet 검증 + 사람 표본 확인(H-45), 판정 승계와 판정 파일 `kg/judgement/`, 모델 SSM `/rqa/models/kg_propose`·`kg_verify`. Opus 감사·재판정·재검증 모드는 X41로 옮긴다(D-077 보정 · D-103) · `rqa-glue-kg-propose` Glue 잡은 U3에서 만든다(D-102) · Topic은 X41 전까지 탐색의 출발·도착으로만 쓰고 지나가기 규칙은 두지 않는다(D-103) · "틀림" 간선은 닫기(D-078) · `presence.json` 읽기(TTL 300초 캐시, `degree_max`, D-079) · 조회 경로(GR-11) · 구조 검사와 순차 표본 판정(GR-36) · 그래프 스냅샷 반출 `kg/export/run_id={id}/` · 포함 기준 시작값 `REFERENCES` 0.9·`ABOUT` 0.8 |
| 하지 않을 것 | `EQUIVALENT_TO`(R09) · 그래프 도구 Lambda·Gateway(Q13) · Neptune·그래프 검색 대안(실험 X29) · `ABOUT` 전체 적용·Opus 감사·Topic 지나가기·경로 비교(실험 X41) |
| 먼저 읽을 것 | `08-graph.md`(KG-05~KG-12) · `10-graphrag-review.md`(GR-01·02·04~08·10~14·36) · `04-data-model.md` · 받은 P10 Q10 |
| 수용 기준·증거 명령 | `python -m kg.lint` 통과 · 게이트 테스트 0건 · 시점 픽스처 전부(`pytest -m pg`) · 사람이 `REFERENCES`·`ABOUT` 표본 정밀도를 판정해 `enabled`를 정하고 `docs/worklog.md`에(H-45) |
| 다음에 넘길 것 | Q13이 쓸 `graph_sql` 함수와 지도 · 간선별 `enabled` 결과 · `ABOUT` 표본의 주제별 간선 수 분포(X41 입력) |

### 6.11 Q11 검색 품질

| 항목 | 내용 |
| --- | --- |
| Unit | AG-13 |
| 할 것 | 예외 해소: 한·영 두 번 조회 → 번역 질의 튜닝 · 도쿄 Cohere 리랭크와 폴백(`rerank_fallback`), 문턱 `search.tau.rerank: 0.3`(D-062) · 기관 필터 완화 재검색(D-052) · 코드 조회 채널 정식형 `match` 칸(D-060) · 중복 접기 기준과 선택 칸 `dup_members[]`(D-082) · `codes` 필터: `meta.clause.codes text[]` + GIN 덧붙임(D-060) · KB 사이드카 추가 칸은 `codes`·`dup_group`만(D-075, Q06에서 옮김, D-102) · 문서당 상한 |
| 하지 않을 것 | 임베딩 교체(R08) · 어휘(BM25) 채널(실험 X42) · 1홉 그래프 확장(실험 X43) · Graph 6노드(Q12) |
| 먼저 읽을 것 | `09-retrieval-agent.md`(AG-13) · `10-graphrag-review.md`(GR-05·14·15·18·21·26·35) · `13-infra-security-ops.md`(도쿄 IAM) · 받은 P10 Q11 |
| 수용 기준·증거 명령 | 리랭크 폴백·필터 완화·중복 접기 단위 테스트(가짜 리랭커) · 사람이 리랭크 앞뒤 r@5와 `rerank_fallback` 비율을 `docs/worklog.md`에 |
| 다음에 넘길 것 | τ 시작값의 실측 · Q12가 쓸 검색 래퍼 인자 |

### 6.12 Q12 Strands Graph 6노드

| 항목 | 내용 |
| --- | --- |
| Unit | AG-12 |
| 할 것 | 예외 해소: 1차 에이전트 1개 → Graph 6노드 `query`·`router`·`evaluate`·`compose`·`verify`·`review` + 평가 코드 검사 + 재검색 · `stage` 값은 5값 유지(review는 이벤트 없음), `review` 노드는 `rqa_logwriter`에 `review.item` INSERT GRANT 1건(Q12 마이그레이션, D-053) · `token_budget`·`llm_calls` abort(D-058). LLM 호출 예산 12는 노드별 상한(`09-retrieval-agent.md` 상한 표, evaluate 포함), 재검색 최대 2회이고 마지막 재검색 뒤에는 evaluate 없이 compose(D-102) · SSM `/rqa/models/evaluate` 읽기 시작 |
| 하지 않을 것 | Gateway·도구 10종(Q13) · 영향도 질문·`review` 등록 검증(Q13 증거, D-083) · Guardrails·Memory(Q14) · 도구 부분집합·코드 선행 검색(실험 X44) |
| 먼저 읽을 것 | `09-retrieval-agent.md`(AG-12, 상한 값) · `10-graphrag-review.md`(GR-05·18·19·23~27·29·37·38) · 받은 P10 Q12 |
| 수용 기준·증거 명령 | 노드 순서·예산·재검색 단위 테스트(`--replay`) · 사람이 질문 유형 3종 + 시점 질의에 인용 답, 라우터 재현율을 `docs/worklog.md`에 |
| 다음에 넘길 것 | Q13이 MCP 클라이언트로 바꿀 도구 호출 자리 · 예산 시작값의 실측 |

### 6.13 Q13 도구 10종·Gateway·Policy

| 항목 | 내용 |
| --- | --- |
| Unit | AG-09(도구 Lambda 2개 + 나머지 7종 + `gateway_tools.json` 10종) · AG-10(Gateway·타깃·Cedar P1~P5 + 허용·거부 시험) · AG-11(Runtime에서 도구를 MCP 클라이언트로 전환) |
| 할 것 | 예외 해소(받은 12 #12·#13·받은 판단 B5·B6): 역할 판정을 Pre-token Lambda의 `rqa_role` claim + Cedar로, Runtime에서 `bedrock:Retrieve`·`readonly` 시크릿과 `presence.json` 읽기 권한을 뺌(D-079) · 호출자 claim 전달과 `sub`는 토큰에서만(GR-33) · `mcp` 버전 핀과 서버 클래스 확인 |
| 하지 않을 것 | Q10의 U2·U3에 기대는 도구 동작(없으면 0건 응답) · Step Functions를 도구로(실험 X15) · A2A(R02) |
| 먼저 읽을 것 | `09-retrieval-agent.md`(AG-09~AG-11) · `08-graph.md`(그래프 도구) · `05-contracts.md`(`tool_outputs`) · `13-infra-security-ops.md` · 받은 P10 Q13 |
| 수용 기준·증거 명령 | 도구마다 정상·0건 테스트 · Cedar 정책 단위 검증 · `make synth` 통과 · 사람이 허용·거부 시험, 영향도 질문 1건, `review` 등록을 확인(D-083). CDK로 안 되면 CLI·Pre-token Lambda로 대체(받은 판단 C8, H-42) |
| 다음에 넘길 것 | Q15가 쓸 `rqa_role` claim · R07·R19가 쓸 Cedar 정책 자리 |

### 6.14 Q14 Guardrails·Memory

| 항목 | 내용 |
| --- | --- |
| Unit | AG-14(Guardrails G1 `rqa-input-guard`·Guardrails G2 `rqa-output-guard`) · AG-15(Memory) |
| 할 것 | 입력·출력 `ApplyGuardrail`(Standard), 근거 일치 임계 시작값 0.7 · Memory는 SUMMARIZATION을 끄고 답 본문을 저장하지 않음, 평가·기계 클라이언트는 Memory를 건너뜀(GR-32, D-084) · `as_of_source = memory` 경로(GR-28) |
| 하지 않을 것 | 적재 Guardrails G3(Q09) · 장기 기억에 규제 사실 저장 · 주장 단위 검증(실험 X08a) |
| 먼저 읽을 것 | `09-retrieval-agent.md`(AG-14·AG-15) · `10-graphrag-review.md`(GR-28·30·32) · 받은 P10 Q14 |
| 수용 기준·증거 명령 | 가드 차단이 `final{cannot_answer…}`로 가는 테스트 · 평가 경로가 Memory를 건너뛰는 테스트 · 사람이 골든셋 정상 질문 차단 0, 대화 이어가기 1회 확인(H-42) |
| 다음에 넘길 것 | 임계값 실측 · R13 업로드가 쓸 가드 자리 |

### 6.15 Q15 웹 2차

| 항목 | 내용 |
| --- | --- |
| Unit | WB-09(`rqa_role` 전환 + 라우트 가드) · WB-10(수집 결과 화면) · WB-11(조항 뷰어·DIFF) · WB-12(검토함) · WB-13(평가 대시보드) · WB-14(관리 보기) · WB-15(개정 현황) |
| 할 것 | 2차 화면 7개(D-085) · `GET /api/clauses`의 `?key=&as_of=`(D-063) · 관리 화면 모델은 보기만(받은 판단 B18, D-066) · 검토함이 생기므로 `same_label_policy` 기본을 `review`로 바꿈(D-072) · 검토 "틀림"은 닫기 표현(GR-10, D-078) · 답 품질 메모는 `docs/worklog.md`(피드백 테이블·API는 만들지 않음, 3차 후보, D-103) · Q02가 `staging/crawl/run_id=…/review.jsonl`에 쌓은 수집 쪽 검토 줄을 `review.item`에 싣는 경로를 잇는다(쓰는 계정은 `rqa_etl`, 방법은 이 작업의 설계 단계에서 — `06-collect-dates.md` 14.2절) |
| 하지 않을 것 | `PUT /api/admin/models/{node}` 구현(R14) · 패턴 승인 화면(Q19) · 업로드(R13) · 날짜 선택·비교 보기(R15) · 검토함에서 SF 실행(R19) · 웹이 Git에 쓰기 |
| 먼저 읽을 것 | `11-web.md`(WB-09~WB-15) · `05-contracts.md`(API 경로 장부) · 받은 P10 Q15 |
| 수용 기준·증거 명령 | 역할별 403 테스트 · 화면별 vitest · 접근성 자동 검사 · 사람이 화면별 E2E 1회(H-46) |
| 다음에 넘길 것 | Q19가 얹을 관리 화면 자리 · R13~R15·R19의 화면 자리 |

### 6.16 Q16 평가 지표 전부

| 항목 | 내용 |
| --- | --- |
| Unit | EV-09(지표 전부 + Wilson 구간 + 갈리는 문항 수) · EV-12(promptfoo 세트) |
| 할 것 | 예외 해소: 1차의 일부 지표 → 언어별·유형별·엄격/관대·MRR·후보 재현율·그래프 사용률(채점 척도 0~2 유지) · 통계는 Wilson 구간 + 갈리는 문항 수(정확 McNemar)만, 언어 4칸 표는 문항 50개 이상일 때(D-103) · promptfoo 인젝션 세트 20~30개(`eval/promptfoo-injection.yaml`, `rqa_test` 전용 KB 소스) · 받은 14의 X31 가운데 promptfoo는 이 작업에 포함 |
| 하지 않을 것 | CI 게이트 연결(Q17) · 온라인 평가(R12) · 프롬프트 자동 최적화(실험 X32) · permutation·부트스트랩 검정(D-103) · 시점 부분집합 자동 생성(실험 X44) |
| 먼저 읽을 것 | `12-eval.md`(EV-09·EV-12) · `10-graphrag-review.md`(GR-07·14·17·19·27·31·32·34~36) · 받은 P10 Q16 |
| 수용 기준·증거 명령 | 지표별 손 계산 예 테스트 · 보고서에 지표 전부 · 사람이 인젝션 세트 실행(H-47)과 dev·test 지표를 `docs/worklog.md`에 |
| 다음에 넘길 것 | Q17 게이트가 읽을 요약 키 · 실험 X가 견줄 기준 실행(`eval/baselines/`) |

### 6.17 Q17 CI/CD

| 항목 | 내용 |
| --- | --- |
| Unit | EV-11 |
| 할 것 | 예외 해소(받은 12 #14·#15·#21·받은 판단 B12): OIDC 역할 2개(배포 `rqa-cd-github`·평가 `rqa-ci-github`) + `sub` 고정까지. 권한 경계 묶음(`rqa-boundary`·경계 부트스트랩 등)은 만들지 않고 `profile = prodlike` 문서 표로만 둔다(D-103) · 평가 역할에 readonly 시크릿·`bedrock:Retrieve`·`bedrock:InvokeModel`·`ssm:GetParameter /rqa/models/*`, 평가 역할 ARN은 저장소 secret(배포 역할 ARN은 환경 secret, D-102) · `eval.yml`은 `--split all --save all` · `--target local` → `--target runtime`(M2M 토큰) · `cd.yml`·`eval.yml`은 수동 실행(`workflow_dispatch`, `main` ref)만, 배포 잡은 승인 환경(D-088) · PR 검사에 synth + cdk-nag 게이트·parse-ci · 평가 게이트 시작값 `eval.gate.*`: 커밋한 기준선 파일 `eval/baselines/qa_all.json`보다(D-087 보정 · D-102) r@5 적중 문항 2개 이상 감소 · 정답 인용률 0.7 미만 · 거절 재현율 1.0 미만 · 거짓 거절률 0.2 초과 · promptfoo 실패 1 이상이면 실패(D-087). 지표가 null이면 실패(골든셋 구성 오류), `reference_only`(분모 < 10) 지표는 게이트에서 빼고 경고만 · Trail 버킷은 SSE-S3 유지, cdk-nag 예외에 사유 주석(D-086) · 부트스트랩 자산 정리 |
| 하지 않을 것 | 머지 자동 배포 · Actions에 장기 키 · `pr.yml` 새로 만들기(기존 `ci.yml`에 잡을 더함, D-025) |
| 먼저 읽을 것 | `13-infra-security-ops.md`(CI/CD) · `12-eval.md`(EV-11) · 받은 P10 Q17 |
| 수용 기준·증거 명령 | 게이트 판정 단위 테스트(기준 미달 요약이 실패) · `make synth`가 cdk-nag 게이트 통과 · 사람이 OIDC·저장소 보안 설정(H-48), 배포 후 평가 1회(H-49) |
| 다음에 넘길 것 | 게이트 값 조정 이력 자리(`docs/worklog.md`) · 릴리즈 절차(`CONTRIBUTING.md` 5절) |

### 6.18 Q18 관찰·멈춤 장치·반출

| 항목 | 내용 |
| --- | --- |
| Unit | EV-13(대시보드·알람) · CL-16(수집 EMF 지표·알람) · AG-17(에이전트 로그 필드 보강 `intent`·`tool_why`·`answer_basis`) |
| 할 것 | `RqaObservability` 추가 · 2차 알람은 Lambda Errors·SF 실패·Budgets만. 신선도·탐색 수·AI 보완 연속 알람은 Scheduler를 켤 때(H-43)만 만든다(D-103) · 운영 멈춤 장치(`result_code`·잠금) · 요청 수 일일 상한은 `web.daily_requests_per_sub` 하나, 시작값 200(D-057. `budget_guard`는 두지 않는다, D-103) · 반출 전체형 `export/{export_id}/…`, 30일 만료(D-089) |
| 하지 않을 것 | 온라인 평가(R12) · 비용 레이어(R16) · 로컬 재현(R18) |
| 먼저 읽을 것 | `13-infra-security-ops.md`(관찰·반출) · `12-eval.md`(EV-13) · `06-collect-dates.md`(CL-16) · `09-retrieval-agent.md`(AG-17) · 받은 P10 Q18 |
| 수용 기준·증거 명령 | 알람 정의 assertions · 일일 상한 테스트 · 사람이 알람 1회 발생 시험과 반출 1회 실행(H-50) |
| 다음에 넘길 것 | R12·R16이 쓸 지표 이름 · 반출본 형식(R18) |

### 6.19 Q19 패턴 승인 화면

| 항목 | 내용 |
| --- | --- |
| Unit | WB-14(패턴 승인 보기) |
| 할 것 | `date_rules` 초안 검토 화면(2차 화면의 여덟 번째, D-085). 경로는 `GET /api/admin/sources/date-rules`(reviewer 이상, 덧붙임. `GET /api/admin/sources`는 admin만, D-102) · 승인하면 사람이 올릴 패치 글·링크와 결정 기록을 만든다. 웹은 Git에 쓰지 않는다(D-090) |
| 하지 않을 것 | 웹이 PR을 만들기 · `approved: true` 자동 반영 |
| 먼저 읽을 것 | `11-web.md`(WB-14) · `06-collect-dates.md`(`date_rules` 승인) · 받은 P10 Q19 |
| 수용 기준·증거 명령 | 패치 글 생성 테스트 · 사람이 화면에서 승인 → 패치를 PR로 올려 `approved: true`(H-30·H-46) · Q01~Q19 전부 머지 + H-50 뒤 릴리즈 `v0.2.0`(3.3절) |
| 다음에 넘길 것 | 3차 진입 점검 입력(`17-experiments.md` 6절) |

## 7. 사람이 할 일의 시점

코드로 못 만드는 것이다. 전부 사람(1인)이 한다. 시점은 작업 ID이고 날짜는 없다. 정본은 `HANDOFF.md`이고 여기는 시점 색인이다.

| 할 일 | 언제(작업 ID) | H | 없으면 |
| --- | --- | --- | --- |
| 리포·PC 준비(훅·VS Code `/aidlc --doctor`·넣은 자료와 기준선 훑기) | 첫 intent(P00) 전 | H-06~H-15 | `/aidlc`를 열 수 없다 |
| 게이트 승인·scope 확인 · Guard Policy 확인(`/aidlc --status`, 9.1절) · 새 CI 잡을 필수 체크에 | P00 | H-16 · H-18 | 다음 작업이 검사 없이 머지된다 |
| 작업마다 질문·게이트·PR | 모든 작업 | H-17 | 진행 불가 |
| AWS 계정 준비: 루트 MFA·플랜·Budgets 월 20·50·100 USD 알람(금액은 사람이 확인)·SSO·Bedrock 모델·한도·WSL 도구·`cdk bootstrap`·계정 수준 가드 | P01 머지 뒤, 첫 배포(단계 S0) 전 | H-19~H-23 | 배포 확인을 못 한다 |
| 법령 Open API 키 · `collector_contact` 값 | 단계 S1 전 | H-24 · H-25 | 법령 API 행이 수집되지 않는다 · User-Agent에 연락처 없음 |
| 표본 쏠림 확인 · 손으로 받는 파일과 직접 주소(MFDS·ICH·골든 문서 우선) · 출처별 이용 조건 · `tests/live` | P02 전후(단계 S1) | H-26~H-29 | 그 행은 `BLOCKED`로 남는다 |
| `date_rules` 승인 | P03 PR 리뷰 → 단계 S2 | H-30 | 해당 출처는 `pattern_missing` |
| 컨테이너 빌드·RIE 스모크 | P04 머지 뒤(단계 S3) | H-31 | 파싱 Lambda 배포 불가 |
| KB 스모크·숫자 필터 + HYBRID · 0 ACU 재개 지연 측정 | P05 머지 뒤(단계 S4) | H-32 · H-33 | 필터를 도구 후처리로 바꿀지 판단 못 함 |
| 인증 방식(Cognito + Runtime JWT 인바운드) 배포 확인 | P06(단계 S6) | H-34 | 현재 안 유지 |
| 웹 배포 확인 | P07(단계 S8) | H-35 | 증거 없음 |
| 골든셋 검수·보완 · 평가 실행·비용·기준선 `eval/baselines/qa_all.json` 커밋 · 조합 모델 비교(기본을 바꾸면 `config/models.yaml` PR, D-100) | P08(단계 S9) | H-36~H-38 | P08은 형식·검사·스크립트만, 수치 없음 |
| 배포 전 점검(`make check` + 계정 확인) | 배포할 때마다 | H-39 | 배포하지 않는다 |
| 전체 재확인·`v0.1.0` · 쉬는 동안(`make pause`) 상시 비용 확인 | P09 | H-40 · H-41 | 1차 증거 없음 |
| Playwright·Harness·Gateway·Policy·Memory 배포 시험 | Q03 · Q05 · Q13 · Q14 | H-42 | 안 되면 해당 기능 제외(받은 판단 C8) |
| 비용을 잰 뒤 Scheduler·247건 전체 켜기 | Q04 | H-43 | 기본 꺼짐 유지 |
| 파싱 골든셋 검수(발췌는 H-28에서 이용 조건을 확인한 출처만) | Q07 | H-44 | 합성 사례만(D-101) |
| 알림 메일·표본 20건·20쌍 정밀도 판정 | Q09 · Q10 · R05 · R09 | H-45 | 해당 간선은 숨김 |
| 2차 화면 확인 · promptfoo 실행 | Q15 · Q19 · Q16 | H-46 · H-47 | 증거 없음 |
| OIDC·저장소 보안 설정 · 배포 후 평가 | Q17 | H-48 · H-49 | CI 배포·평가 없음(로컬 배포만) |
| 알람·반출 시험 | Q18 | H-50 | 증거 없음, `v0.2.0`을 내지 않는다 |
| R·X 전 리전·요금·라이선스 확인 | 각 R·X 전 | H-51 | 실험 보류 |

## 8. 보강안 반영

`10-graphrag-review.md`의 보강안 38건은 채택 35 · 실험만 1(GR-19 → X43) · 유지 2(GR-13·22)로 확정됐다(채택 가운데 일부를 실험으로 넘긴 것 4: GR-07 → X41 · GR-17 → X42 · GR-27 → X44 · GR-37 → X19, D-092). 아래는 작업별로 반영할 GR이다. GR별 결정 번호와 증거는 `16-traceability.md` 1.4절이 정본이다. 덧붙임이 있는 보강안은 그 작업 PR에서 `05-contracts.md` 장부에 올린다.

| 작업 | 반영할 GR | 결정 |
| --- | --- | --- |
| P04 | GR-20 | D-092 |
| P05 | GR-01 · 02 · 05(A안 + B안) · 16 · 20 · 22(유지). GR-03은 `key_stability` 표시만 | D-044 · D-092 · D-099 · D-045 |
| P06 | GR-11 · 14 · 15(최소형) · 16 · 18 · 23 · 24 · 25 · 26 · 28 · 29 · 30 · 31 · 33 · 37 · 38 | D-030 · D-060 · D-062 · D-056 · D-057 · D-061 · D-092 |
| P07 | GR-28 · 29 · 31 · 33(세션 헤더 묶기·`/stop` 소유 확인) | D-056 · D-062 · D-065 · D-092 |
| P08 | GR-02 · 14(필터 손실률 측정) · 16 · 17(SEMANTIC 대 HYBRID r@5·상위 30 겹침) · 25 · 27 · 30 · 34 · 35 · 36 · 38 | D-070 · D-060 · D-092 |
| Q08 | GR-03(짝 Jaccard 유사도 검사, P05에서 옮김) · 09 | D-048 · D-103 · D-076 |
| Q09 | GR-09 · 22(유지) | D-076 |
| Q10 | GR-01 · 02 · 04 · 05 · 06 · 07(KG-11 표본 분포, 경로 비교는 X41) · 08 · 10 · 11 · 12 · 13(유지) · 14 · 36 | D-080 · D-077 · D-078 · D-079 · D-081 · D-092 |
| Q11 | GR-05 · 14 · 15(정식형) · 18 · 21 · 26 · 35 | D-060 · D-062 · D-082 |
| Q12 | GR-05 · 18 · 23 · 24 · 25 · 26 · 29 · 37 · 38 | D-053 · D-058 · D-062 |
| Q13 | GR-04 · 06 · 11 · 12 · 23 · 29 · 33 | D-079 · D-080 · D-092 |
| Q14 | GR-28 · 30 · 32 | D-084 |
| Q15 | GR-10 | D-078 |
| Q16 | GR-14 · 31 · 32 · 34 · 35 · 36 | D-070 |
| Q17 | GR-34 | D-087 |
| Q18 | GR-08 · 25 · 37 | D-057 · D-077 |
| R07 · R10 · R11 · R14 | GR-33 · GR-09(잔여) · GR-38(LiteLLM) · GR-38(화면) | D-060 · D-076 |
| 실험 | GR-07 → X41 · GR-17 어휘 채널 → X42 · GR-19 → X43 · GR-27 도구 부분집합 → X44 · GR-37 프롬프트 캐시 → X19 | D-092 · D-098 |

- GR-05는 A안(폐지 문서의 판도 `final`로 두고 `valid_to = 폐지일`로 구간만 닫음, D-099)과 B안(`notices[]`·`replaces`, D-045)을 P05에서 함께 구현한다. 남은 사람 결정은 없다.
- 보강안 판단에 필요한 측정(예: 0 ACU 재개 지연 = X24를 P05에 합침, 키워드 다리 절제 측정·필터 손실률 = P08)은 실험이 아니라 해당 작업 카드의 측정 항목이다(`17-experiments.md` 1절, D-103).

## 9. AI-DLC 진행 (D-097)

AI-DLC 2.11.3 설치본을 읽고 정한 진행 방식이다. scope 선택·질문 답·게이트 승인은 사람이 한다. 아래 표와 문구는 추천이다.

### 9.1 scope 추천

| 작업 | scope | 이유 |
| --- | --- | --- |
| P00 | `classic` | greenfield. 스택은 D-021로 확정됐으므로 설계 단계는 확정값 확인과 버전 핀만. practices-discovery 게이트에서 `team.md`·`project.md` 추천값(9.5절)을 사람이 확정한다 |
| P01 · P02 · P04 · P05 · P06 · P07 · P08 | `classic` | 모듈이 여럿이다. Unit = 영역 문서의 구현 조각. Unit별 코드 계획 승인, operation 단계 없음 |
| P03 · Q01 · Q02 · Q04 · Q07 · Q11 · Q14 · Q19 · R04 · R09 · R15 | `express` + `--plan-approval on` | 좁은 변경. `express`는 계획 승인·센서·리뷰가 기본 off라 계획 승인만 켠다. 카드의 조각 ID는 계획 안 순서 표시일 뿐 Unit이 아니다 |
| Q03 · Q05 · Q06 · Q08 · Q09 · Q10 · Q12 · Q13 · Q15 · Q16 · Q17 · Q18 · R14 · R19 · 나머지 R | `classic` | 새 설계·새 스택. Q09는 Unit 5개(SNS·무효화 등), R14·R19는 보안 경계(SSM 쓰기·SF 시작)라 `classic`(D-102) |
| 실험 X(코드가 생김) | `poc` | 브랜치 `feat/x07-…`. `poc`는 `skeleton: on`이지만 Unit DAG가 없어 skeleton 의식이 생략된다(`org.md`) |
| 실험 X(측정·콘솔만) | intent 없음 | `docs/worklog.md` 한 줄 |
| P09에서 찾은 결함 · 구조 정리 · CVE | `bugfix` · `refactor` · `security-patch` | 브랜치 `fix/…` · `refactor/…` |
| 쓰지 않음 | `infra` · `mvp` · `feature` · `workshop` · `enterprise` | `infra`는 code-generation·build-and-test가 없고 배포·프로비저닝 단계만 돈다(CDK 코드도 코드다). 나머지는 walking skeleton이 켜져 있거나 operation 단계를 실행한다 |

| 사실(설치본에서 읽음) | 진행에 주는 영향 |
| --- | --- |
| 설명만 주면 에이전트가 계획을 제안하고 사람이 고르는 질문이 뜬다. 암묵 기본은 `classic`. scope의 `keywords`는 제안 힌트다 | 시작 문구에 `--scope`를 항상 적는다 |
| intent 폴더는 `<YYMMDD>-<label>`(UTC)이고 라벨은 진행자가 `--label`로 넘긴다(24자 안) | 시작 문구에 라벨을 못 박는다 |
| AI-DLC는 요청받거나 memory가 말할 때만 브랜치를 만들고 커밋한다 | "브랜치는 이미 땄다"와 커밋 규칙을 시작 문구에 적는다 |
| P01 이후는 기존 코드가 있어 Reverse Engineering이 intent마다 돈다 | P01에서 한 번 만들고 이후에는 최신이면 재사용을 고른다(선택은 사람) |
| `express`의 배포 꼬리(deployment-pipeline·deployment-execution·observability-setup)는 조건부 단계다 | "배포는 사람이 한다"를 사유로 건너뛴다 |
| 워크트리 머지 커밋의 기본 메시지는 `Bolt <slug>`라 이 리포의 커밋 형식과 다르다 | Construction은 직렬로 하고 워크트리·swarm을 쓰지 않는다 |
| `classic`은 nfr-requirements·infrastructure-design 같은 조건부 설계 단계를 스스로 고른다 | 기준선이 답한 단계는 "기준선에 있음"으로 짧게 하거나 사람이 건너뛰자고 말한다 |
| `classic`·`express`·`poc`는 Guard Policy 기본 `off`다: 바뀐 입력은 기록·알림만 하고 plan approval·review freeze·state transition·reviewer read scope를 낮춘다. human presence는 남는다 | 에이전트는 Guard Policy를 바꾸지 않는다. 사람이 P00 첫 실행에서 `/aidlc --status`로 보고 기본(`off`) 유지 또는 `--guard-policy strict`를 고른다("확인 필요") |

### 9.2 시작 문구 틀

사람이 VS Code에서 붙여 넣는다. `{…}`는 채운다. 받은 13 §5 틀을 리포 정책과 설치본 사실로 고쳤다.

```text
/aidlc --scope {classic 또는 express} {express면 --plan-approval on} 저장소 rqa의 {작업 ID} {이름}을 구현한다. intent 라벨은 {브랜치의 / 뒤}.
입력: agent-docs/design/README.md → 00-conventions.md → 14-delivery-plan.md의 {작업 ID} 카드 → 카드가 가리키는 기준선 문서를 읽는다.
설계는 끝났고 결정은 agent-docs/DECISIONS.md의 D-번호로 확정돼 있다. 근거 순서는 리포 정책(AGENTS.md, CONTRIBUTING.md) → agent-docs/design/ → docs/inputs/design/(참고 자료)이다.
설계 단계는 이 문서들을 근거로 짧게 하고, 문서에 없거나 서로 다른 것만 나에게 묻는다. 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)은 덧붙이기만 하고, 바꿔야 하면 멈춘다.
Unit은 카드의 구현 조각({조각 ID})을 그대로 쓴다(express면 조각은 계획 안 순서 표시일 뿐 Unit이 아니다). requirements의 요구마다 기준선 ID(F·NFR·GR)를 단다.
AWS 호출·배포·규제 사이트 호출은 하지 않는다(코드·단위 테스트·cdk synth까지). 배포·관찰 단계는 "배포는 사람이 한다"를 사유로 건너뛴다. Construction은 직렬로 한다.
브랜치 {종류}/{이름}은 이미 땄다. 게이트를 승인하면 그때마다 커밋 1개(aidlc({라벨}): {단계} 승인, 코드가 들면 feat({라벨}): …).
끝나면 make check를 통과시키고 보고 4칸(한 일·못 한 일·설계와 다르게 한 곳·다음에 넘길 것)을 낸다.
```

### 9.3 예시 P00·P01·P02

```text
/aidlc --scope classic 저장소 rqa의 P00 kickoff를 구현한다. intent 라벨은 p00-kickoff. 새 프로젝트(greenfield)다.
입력: agent-docs/design/README.md → 00-conventions.md → 14-delivery-plan.md의 P00 카드 → 01-requirements.md·03-architecture.md·04-data-model.md·05-contracts.md·15-test-strategy.md를 읽는다. 받은 프롬프트는 docs/inputs/design/prompts/P00_kickoff.md이고, AI-DLC 설치·CLAUDE.md 작성·gitleaks 워크플로는 이미 되어 있으니 뺀다.
설계는 끝났고 기술 스택은 D-021로 확정돼 있다. 스택은 다시 묻지 않고, 설계 단계는 확정값 확인과 버전 핀만 한다. practices-discovery에서는 14-delivery-plan.md 9.5절의 추천값을 내게 보여 주고 확정받는다.
계약은 덧붙이기만 하고, 바꿔야 하면 멈춘다. Unit은 카드의 U1~U4를 그대로 쓴다. requirements의 요구마다 기준선 ID를 단다.
AWS 호출·배포는 하지 않는다. Construction은 직렬로 한다.
브랜치 feat/p00-kickoff는 이미 땄다. 게이트를 승인하면 그때마다 커밋 1개(aidlc(p00-kickoff): {단계} 승인, 코드가 들면 feat(p00-kickoff): …).
끝나면 make check를 통과시키고 보고 4칸을 낸다.
```

```text
/aidlc --scope classic 저장소 rqa의 P01 infra-base를 구현한다. intent 라벨은 p01-infra-base. scope는 classic이다(infra scope는 쓰지 않는다).
입력: agent-docs/design/README.md → 00-conventions.md → 14-delivery-plan.md의 P01 카드 → 03-architecture.md·04-data-model.md·13-infra-security-ops.md·15-test-strategy.md를 읽는다.
설계는 끝났고 결정은 D-번호로 확정돼 있다. 설계 단계는 짧게 하고, 문서에 없거나 서로 다른 것만 나에게 묻는다. 계약은 덧붙이기만 한다.
Unit은 카드의 U1~U5를 그대로 쓴다. requirements의 요구마다 기준선 ID를 단다.
AWS 호출·배포는 하지 않는다(cdk synth와 PostgreSQL 컨테이너 테스트까지). cdk deploy·diff·bootstrap·destroy와 aws 명령은 내가 WSL에서 한다. Construction은 직렬로 한다.
브랜치 feat/p01-infra-base는 이미 땄다. 게이트를 승인하면 그때마다 커밋 1개.
끝나면 make check를 통과시키고 보고 4칸을 낸다.
```

```text
/aidlc --scope classic 저장소 rqa의 P02 collect를 구현한다. intent 라벨은 p02-collect.
입력: agent-docs/design/README.md → 00-conventions.md → 14-delivery-plan.md의 P02 카드 → 06-collect-dates.md·04-data-model.md·05-contracts.md·13-infra-security-ops.md·15-test-strategy.md와 config/targets_public.csv·s1_sample.csv·targets_notes.md를 읽는다.
설계는 끝났고 결정은 D-번호로 확정돼 있다(허브 로직은 1차에 없음: D-029, 첫 실행 입력 64행: D-031). 문서에 없거나 서로 다른 것만 나에게 묻는다. 계약은 덧붙이기만 한다.
Unit은 구현 조각 CL-01·CL-02·CL-04·CL-05·CL-06·CL-07·CL-08을 그대로 쓴다. requirements의 요구마다 기준선 ID를 단다.
AWS 호출·배포·규제 사이트 호출은 하지 않는다. 자동 테스트는 픽스처와 moto만 쓰고 tests/live는 내가 수동으로 돌린다. Construction은 직렬로 한다.
브랜치 feat/p02-collect는 이미 땄다. 게이트를 승인하면 그때마다 커밋 1개.
끝나면 make check를 통과시키고 보고 4칸을 낸다.
```

### 9.4 3차·실험에 더하는 줄

```text
범위에 agent-docs/design/14-delivery-plan.md의 R 표(2.3절)와 17-experiments.md를 더한다. 3차 작업은 R번호, 실험은 X번호로 부른다.
이번 세션은 {R 또는 X 번호}만 한다. 실험은 본 구성을 바꾸지 않고 설정·어댑터 하나만 바꾸며, 같은 골든셋 판(golden_sha)으로 견주고 결과는 docs/worklog.md에 한 줄로 남긴다.
```

### 9.5 `memory/project.md`에 넣을 추천값

`aidlc/spaces/default/memory/project.md`는 Way of Working·Deployment·Tech Stack·Decided·Scope Overrides가 이미 채워져 있다. 이미 있는 절은 그대로 두고, 아래는 비어 있는 Walking Skeleton·Testing Posture·Forbidden·Mandated에 넣을 줄만이다. **P00의 practices-discovery 게이트에서 사람이 확정할 추천값**이고, 에이전트가 사람 대신 확정하지 않는다. Guard Policy 절은 사람이 직접 정한다(9.1절).

```markdown
## Walking Skeleton
- 워킹 스켈레톤 의식은 하지 않는다. 에이전트는 배포·실제 호출을 못 해 실제 end-to-end를 Construction 안에서 보일 수 없다. 통합 확인은 사람이 작업 머지 뒤 단계 S0~S9로 한다(agent-docs/design/14-delivery-plan.md 5절).
- Construction Verification Command 추천: make check. 고르고 승인하는 것은 사람이다.

## Testing Posture
- **Methodology**: test-after
- **Ordering**: 순수 함수(계약 모델·ID·키·판정·날짜·분할·간선·인용 검증) → 어댑터·핸들러 → CDK. 층마다 구현 뒤 그 층 테스트를 쓰고 돌린다.
- make test는 live·aws·golden·pg 마커를 뺀 것만 돌린다. AWS 호출 0·외부 호스트 호출 0. AWS는 moto 또는 rqa_common.adapters.fake, SQL은 CI의 PostgreSQL 컨테이너(pg 마커).
- Python 줄 커버리지 80% 하한(scope와 무관): make test에서 재고, pg 전용 모듈은 pg 잡에서 따로 80%. SPA는 vitest.
- CDK는 aws_cdk.assertions 불변식 + make synth. 실제 AWS·모델·규제 사이트 시험은 사람이 WSL에서 한다.
- 상세는 agent-docs/design/15-test-strategy.md.

## Forbidden
- NEVER AWS를 호출·배포한다(cdk deploy·diff·bootstrap·destroy, aws 명령). 코드·단위 테스트·cdk synth까지.
- NEVER 자동 테스트에서 규제 사이트·실제 모델·실제 AWS를 부른다.
- NEVER 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)의 이름·타입·순서를 바꾸거나 지운다. 필요하면 멈추고 묻는다.
- NEVER 계정 ID·리전·ARN·모델 ID·시크릿을 코드에 적는다.
- NEVER LLM이 날짜·ID·SQL을 만들게 한다.
- NEVER date_rules를 approved: true로 넣거나 골든셋 정답·URL을 지어낸다.
- NEVER .claude/ 런타임과 docs/inputs/를 고친다.
- NEVER 사람 대신 질문에 답하거나 게이트를 승인한다.
- NEVER 사람이 요청하지 않았는데 Guard Policy를 바꾼다.
- NEVER Construction에서 워크트리·swarm을 쓴다(직렬).

## Mandated
- ALWAYS 기준선 README → 00-conventions.md → 14의 해당 카드 → 카드가 가리키는 문서 → 04·05 → 15를 먼저 읽고, 문서와 D-번호가 답한 것은 묻지 않는다.
- ALWAYS requirements의 요구마다 기준선 ID(F·NFR·GR)를 단다.
- ALWAYS 계약을 덧붙이면 같은 PR에서 contracts/·예제·05-contracts.md 장부를 함께 고친다.
- ALWAYS 기준선과 다르게 정하면 같은 PR에서 기준선 문서를 고친다.
- ALWAYS 게이트 승인마다 커밋 1개: aidlc(<label>): <단계> 승인, 코드가 들면 feat(<label>): ….
- ALWAYS 끝내기 전에 make check를 통과시킨다.
- ALWAYS 보고는 한국어 4칸, 확인과 추정을 나눈다.
- ALWAYS 같은 원인의 수정이 3회 실패하면 멈추고 "못 한 일"로 넘긴다.
```

- practices-discovery가 승인되면 엔진이 `team.md`의 다섯 절을 쓰고 `project.md`의 Mandated·Forbidden에 덧붙인다. 그 전에 사람이 `project.md`를 직접 고쳐도 된다(`docs/guide/aidlc-setup.md` 4절).
- scope 고르기·배포 단계 건너뛰기·Unit = 구현 조각·intent 라벨은 `project.md`의 Way of Working·Deployment·Scope Overrides에 이미 있어 다시 넣지 않는다.
- 대화 언어는 한국어 시작 문구가 정한다. 언어 규칙을 memory에 직접 적지 않는다(`org.md`).

## 10. 끝났는지 확인하는 법과 막혔을 때

### 10.1 검증 명령

`make` 대상의 정본은 `03-architecture.md`다(D-025). 끝 검사는 `make check` 하나다.

| 확인 | 명령(리포 루트) | 기대 |
| --- | --- | --- |
| 전부 | `make check` | 아래 `lint`·`typecheck`·`test`·`contracts`·`synth` + `bash scripts/check-policy.sh` + `bash scripts/lint-md.sh`가 모두 통과(`test-py39`는 들지 않는다, `03-architecture.md` 정본) |
| lint·타입 | `make lint` · `make typecheck` | 오류 0(`ruff`·`import-linter`·`mypy`) |
| 단위 테스트 | `make test` | 실패 0, AWS 호출 0, 외부 호출 0(`-m "not live and not aws and not golden and not pg"`) |
| 3.9 런타임 | `make test-py39` | `rqa_common` 휠을 3.9 환경에서 테스트 |
| SQL | `pytest -m pg`(CI 잡 `pg`) | 마이그레이션·그래프 SQL 통과(P01부터) |
| 계약 | `make contracts` | 스키마·예제·Pydantic 대조·도구 입력 스키마 통과. 스키마 이력 하위 호환 검사는 첫 MINOR 올림 PR부터(D-103) |
| CDK 합성 | `make synth` | 오류 0(경고는 PR에 적음). `infra/cdk`가 비어 있으면 "건너뜀" |
| 평가(P08부터) | `make check-gold` · `make eval-qa` · `make eval-dates` | 가짜 모드 통과. 실제 호출 평가는 사람이 WSL에서 |
| 파싱 골든(Q07부터) | `make golden`(= `pytest tests/golden/parse`, 마커 없음) | 합성 골든 대조 통과. `parse-ci`와 같은 명령 |
| AI-DLC | `bun .claude/tools/aidlc.ts --doctor` | 오류 0 |
| PR | CI `policy`·`pr-rules`·`build-test`·`py39`(+ `pg`·`web`) | 초록 |
| 범위 | PR diff | 카드의 "하지 않을 것"에 적힌 이름이 diff에 없음 |

- Construction Verification Command 추천은 `make check`다. 고르고 승인하는 것은 사람이다.
- 배포 수명 대상(`deploy`·`down`·`down-all`·`pause`·`resume`·`leftovers`·`user`)과 `outputs`·`env`·`build-images`는 사람만 실행한다(D-093).

### 10.2 막혔을 때 규칙

| 상황 | 규칙 |
| --- | --- |
| 계약(스키마·ID·S3 경로·API 경로·CSV 칸)을 바꿔야 할 것 같다 | 코드를 쓰지 않고 멈추고 묻는다 → `DECISIONS-NEEDED.md`의 다음 `DN-nn` |
| 문서끼리 어긋난다 | 결정 기록(`D-nnn`) → `02-resolutions.md`의 우선순위 사슬 순으로 따르고 보고의 "설계와 다르게 한 곳"에 적는다. 그래도 안 정해지면 멈추고 묻는다 |
| AWS 호출·배포·실제 모델 호출을 하려 한다 | 중단하고 그 작업의 단계 S 확인(5.1절)으로 넘긴다 |
| 규제 사이트를 부르려 한다 | 하지 않는다. 자동 테스트는 픽스처만, 실사이트는 `tests/live`를 사람이 수동으로 |
| 시작값(10% 감소·0.3·0.7·70% 등)을 바꿔야 한다 | `config/thresholds.yaml`의 키를 바꾸고 값과 이유를 `docs/worklog.md`에 한 줄 |
| 같은 오류가 반복된다 | 같은 원인의 수정이 3회 실패하면 멈추고 그 작업을 "못 한 일"로 보고한 뒤 나머지를 끝낸다 |

## 11. 3차 R01~R19와 실험 X (요약)

R 표(목표·의존·증거)는 2.3절, 실험 X의 전수 판단·규칙·기록 양식은 `17-experiments.md`가 정본이다(D-098).

### 11.1 3차 순서

Q19와 `v0.2.0` 뒤에 시작한다. 번호는 그대로이고 아래는 의존(2.3절)을 어기지 않는 추천 순서다. 시작 전에 2차 실측으로 다시 확인한다(`17-experiments.md` 6절의 3차 진입 점검 1회).

```text
R15 → R04 → R16 → R17 → R18 → R11 → R07 → R08 → R06 → R05 → R09 → R10 → (X39) → R03 → R01 → R14 → R19 → R13 → R02 → R12
```

| 묶음 | 이유 |
| --- | --- |
| R15 · R04 먼저 | 작고 2차에만 의존한다. 시점 고르기는 제품의 핵심 차별점이다 |
| R16 → R17 → R18 | 비용부터 잡고 로컬 구성을 만든다. 로컬 구성이 실험 대부분의 전제다. R16은 레이어 스위치만 작게 한다 |
| R11 → R07 → R08 → R06 | 비교 실습. 평가 도구(Q16)와 로컬 구성 위에서 싸게 돈다 |
| R05 → R09 → R10 | 개정·그래프 정확도. R10은 Q09로 옮긴 부분을 뺀 잔여만 |
| R03 앞에 X39 | 로컬 이력 레이크로 조회 가치를 먼저 보고 R03(상시 비용)을 판단한다 |
| R01 · R02 | Q05(Harness)가 제외되면 R01은 출처별 목록 화면 경로로 하고 R02는 보류한다 |
| R12 마지막 | 실제 트래픽이 없어 배포일 질문 전수 채점으로 줄였다(D-103). 선택이다 |

### 11.2 실험 X 요약

| 규칙 | 내용 |
| --- | --- |
| 시점 | Q19 뒤가 기본이다. 보강안 판단에 필요한 측정은 실험이 아니라 해당 작업 카드의 측정 항목이다 |
| 한 번에 하나 | 본 구성은 그대로 두고 어댑터·설정 하나만 바꾼다. 같은 골든셋 판(`golden_sha`)으로 견준다 |
| 기록 | `docs/worklog.md` 한 줄(실행일·ID·바꾼 것·커밋·골든셋 판·지표·비용 실측/추정·판정·메모) |
| 번호 | X01~X40은 받은 14, X41~X44는 보강안에서 온 새 실험이다. X08은 X08a~X08d로 나눈다 |
| 먼저 해 볼 10개 | X10 → X33 → X19 → X07 → X08a → X08b → X27 → R08 묶음(X06a·X06b·X25) → X39 → X09. X24는 P05 측정으로 합쳤고(H-33), X41~X44는 10개 밖에서 3차 진입 점검 때 순위를 정한다(D-103) |
| 확인 | 프리뷰 기능의 서울 제공·요금·한국어 품질, 모델 라이선스는 실험 전에 사람이 확인한다(H-51) |

## 12. 보고 4칸과 PR 본문

| 칸 | 쓸 것 |
| --- | --- |
| 한 일 | 파일·명령 결과(`make check`의 출력 요약, 카드의 증거 명령) |
| 못 한 일 | 이유와 함께. 에이전트가 할 수 없는 배포·실호출은 "단계 S{n}로 넘김"이라 적는다 |
| 설계와 다르게 한 곳 | 문서·절·이유. 기준선을 고친 곳 |
| 다음에 넘길 것 | 카드의 "다음에 넘길 것"에 적힌 항목을 채운다 |

| 규칙 | 내용 |
| --- | --- |
| 언어 | 답·PR 본문은 한국어, 결론 먼저, 확인한 사실과 추정을 나눈다(`AGENTS.md` 7) |
| PR 본문 | `.github/pull_request_template.md` 칸(요약·종류·연결·확인)을 채우고, 요약 아래에 보고 4칸을 붙인다. 연결에 intent 경로(`aidlc/spaces/default/intents/<YYMMDD>-<label>`)와 결정 번호 |
| PR 제목 | 커밋 형식, 요약은 한글(`feat(p02-collect): 수집 경로 추가`). Squash 때 그대로 `develop` 커밋이 된다 |
| 기록 | `CHANGELOG.md` "미배포"에 한 줄 · `agent-docs/PROGRESS.md` "최근 변경" 10줄 · 확인하지 못한 것은 `HANDOFF.md`에 "할 일 → 체크 조건" |

## 13. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-021 | 기술 스택 | 확정. P00은 다시 묻지 않고 파일을 만든다 | 4.1 · 9.3 |
| D-024 | 운영 기록 | `docs/worklog.md` 하나 | 1.2 |
| D-025 · D-026 · D-027 | `make` 대상·CI 잡·P00 검사 장치 | `check` 등 9개 대상, 잡 `build-test`·`py39`·`pg`·`web` | 4.1 · 4.2 · 10.1 |
| D-029 · D-031 · D-033 · D-034 | 허브 행·골든 정답 문서·표본 인자·`kind` | 1차는 허브 로직 없음 · 첫 실행 입력 64행 · 표본 바이트 재현 · 입력 값 그대로 | 4.3 · 5.2 |
| D-037 | 머지 뒤 단계 S 확인 | 채택. 대응표와 배포일 묶음(시점은 D-102로 보정) | 0 · 5.1 |
| D-038 | `check_needed` 한 값 | 우선순위 7단계, `pick_check_needed()`는 P02(CL-04), 날짜 코드는 P03 | 4.3 · 4.4 |
| D-039 · D-040 | `parser_version`·조항 수 급감 | 문법 확정 · 1차는 재분할 없이 싣지 않음, 대체 경로는 Q07 | 4.5 · 6.7 |
| D-042~D-050 | 적재·그래프 최소·SQL 테스트 | 무효화는 Q09 · 센티널 · 닫기 · B안 · 1차 TBox · `pg` 마커 | 4.6 |
| D-051 · D-052 · D-054~D-062 | 에이전트 1차 세부 | 유형 3종 + `as_of` · 필터 완화는 Q11 · 조합 기본 Haiku 등 | 4.7 |
| D-063~D-065 | 웹 1차 세부 | `?ver=`만 · `sessionStorage` · `/stop` 소유 확인 | 4.8 |
| D-067~D-070 | 평가 1차 세부 | 골든셋 커밋 범위 · JSONL · v0.1 대응 · 거절 지표 분리 | 4.9 |
| D-071 | 2차 순서 | Q01 → Q19, 의존을 어기지 않는 재배열은 자유 | 2.2 · 3.3 |
| D-072~D-090 | 2차 작업 세부 | 각 Q 카드의 "할 것" | 6.1~6.19 |
| D-083 | Q12·Q13 선후와 증거 | Q12 → Q13, 영향도 1건·`review` 검증은 Q13 | 2.2 · 6.12 · 6.13 |
| D-091 | 검토함 버튼 실행 | 새 작업 R19(의존 Q09·Q15) | 2.3 |
| D-092 | DN에 없던 보강안 | 채택·유지·실험 구분 | 8 |
| D-093 | 배포 수명 | `make deploy`·`down`·`down-all` 등, 사람 실행 | 4.2 · 5 · 10.1 |
| D-094 | 1차 수용 기준 보정 | S1·S2·r@5 분모·KB 스모크 | 4.3 · 4.4 · 4.9 · 5.2 |
| D-097 | AI-DLC 진행 방식 | scope 추천·시작 문구·`project.md` 추천값 | 9 |
| D-098 | 실험·추가 작업 로드맵·릴리즈 구분 | R 순서 · X 요약 · `v0.1.0`·`v0.2.0` | 0 · 3.3 · 5.3 · 11 |
| D-099 | 폐지 문서의 판·조항(DN-14) | 판·조항은 `doc_status = final` + `valid_to = 폐지일`, `withdrawn`은 DOC·LATEST·Regulation `props.lifecycle`만. `notices[]`·`replaces` 함께. P05부터 | 2.1 · 4.4 · 4.6 · 8 |
| D-100 | 일과 뒤 기본(DN-71) | `make pause`. 오래 안 쓰면 반출 뒤 `make down-all`, `make down`은 고장·재설치용 · Cognito는 `RqaData` · 모델 ID 정본 `config/models.yaml`(바꾸려면 PR, H-38) | 2.1 · 2.3 · 4.2 · 4.7~4.9 · 5 · 7 |
| D-101 | 파싱 골든셋 원문(DN-72) | H-28에서 이용 조건을 확인한 출처만 짧은 발췌, 그 밖은 직접 쓴 합성 글. Q07부터 | 2.2 · 6.7 · 7 |
| D-102 | 정합성 보정 | P04 의존 P02 · Q18 의존 += Q12 · R01 의존 += Q10(U3) · 다음 배포일 확인 · 로컬 확인 배포는 `develop`도 · 계약 정본 04 · 게이트 기준선 `eval/baselines/qa_all.json` · Q09·R14·R19 `classic` · PI-17/PI-18 · D-075는 Q11 | 0 · 1.1 · 2 · 3 · 4 · 5 · 6 · 8 · 9 |
| D-103 | 과도 정리 | 권한 경계·`RqaAccess`·`app.feedback`·`budget_guard`·permutation·부트스트랩 검정 없음 · 2차 알람 3종 · `ABOUT` 표본 범위만 · GR-03은 Q08 · 스키마 이력 검사기는 첫 MINOR PR · `law_cfr` 어댑터 보류 · 조건부 요청은 Q04 · R12 배포일 전수 채점 · X24 합침 | 2 · 4 · 6 · 8 · 10 · 11 |

- 남은 사람 결정: 없음(DN-14 → D-099 · DN-71 → D-100 · DN-72 → D-101).

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 브랜치 이름 | 받은 prompts/README §3 · 받은 P0N: `p0N-<짧은이름>` | `<종류>/<작업 ID>-<이름>`, PR 대상 `develop` | `CONTRIBUTING.md` 1.2 · D-020 |
| 세션 단위 | 클라우드 세션 1개 = PR 1개, 코드 블록을 새 세션에 붙여 넣기 | intent 1개 = 브랜치 1개 = PR 1개, `/aidlc`는 사람이 VS Code에서 | `AGENTS.md` 6 · 7 |
| 계획 크기 | 받은 13 §5: AI-DLC가 고르게 두되 짧은 계획(`express`) 권장(추정) | 사람이 `--scope`를 적는다. 큰 작업은 `classic`, 좁은 작업만 `express` + 계획 승인, `infra`는 쓰지 않음 | 설치본의 scope 구성(D-097) |
| P04 의존 | 받은 prompts/README §1: P00 | P02 | P04가 P02의 `raw/`·`.meta.json`·`sources.yaml`·레지스트리 판 항목을 읽는다(D-102) |
| P05 의존 | 받은 prompts/README §1: P01·P04 | P01·P02·P04 | P02가 `RqaIngest`와 `ingest/sfn/`을 처음 만들고 P05가 덧붙인다 |
| Q15 의존 | 받은 P10: P07·Q08 | P07·Q08·Q13 | `rqa_role` 전환(WB-09)이 Q13의 claim에 의존한다 |
| Q12 증거 | 받은 P10: 질문 유형 4종 | 3종 + 시점 질의. 영향도 1건은 Q13 | D-083 |
| Q18 의존 | 받은 P10: P05·P06 | P05·P06·Q12 | AG-17이 AG-12(Graph 노드)에 기댄다(D-102) |
| Q17 권한 경계 | 받은 P10 Q17: OIDC 역할 + 권한 경계 부트스트랩 | OIDC 역할 2개 + `sub` 고정까지. 경계는 `profile = prodlike` 문서 표로만 | 1인·쓰는 날만 배포라 장치가 과하다(D-103) |
| R12 범위 | 받은 14 §1: 실제 질문 10% 상시 + 일별 점수 | 배포일 질문 전수 채점 | 실제 트래픽이 없다(D-103) |
| R10 범위 | 받은 14 §1: 다시 잇기·구간 닫기 포함 | 실행별 되돌리기·정정 알림만. 나머지는 Q09 | D-076 |
| R19 | 받은 14 R01~R18에 없음(받은 10 3차에 이름만) | 새 작업 R19 | D-091 |
| 3차 순서 | 받은 14 §3: R16부터 다섯 갈래 | 11.1절 한 줄 순서, 진입 전 점검 | D-098 |
| 실험 | 받은 14: R 사이 아무 때나, 먼저 해 볼 10개 X01~X10 | Q19 뒤, 10개 재선정, X41~X44 추가 | D-098 · `17-experiments.md` |
| 배포 확인 시점 | 받은 P09: P00~P08 머지 뒤 S0~S9를 한 번에 | 머지한 작업의 단계를 다음 배포일에 확인 + P09 전체 재확인 | D-037 · D-102 |
| 마무리 삭제 | 받은 P09: 6개 스택 역순 삭제 | 기본 `make pause`(스택 전부 남김). 오래 안 쓰면 반출 뒤 `make down-all`, `make down`은 고장·재설치용 | D-093 · D-100 |
| 머지 | 받은 prompts/README §3: 머지는 사람만(방식 없음) | 사람이 머지(1.1절 7단계). 작업 브랜치 → `develop` Squash, `develop` → `main` Merge commit | `CONTRIBUTING.md` 4절 |
| P00 범위 | AI-DLC 설치·`CLAUDE.md` 작성·gitleaks 워크플로·`aidlc-docs/` 폴더, 스택은 제안 | 뺌. 스택은 확정(D-021), CI 잡·Dependabot·검사 장치를 넣음 | `AGENTS.md` 2 · D-013·D-017·D-025~D-027 |
| Pydantic 모델 위치 | 받은 P00·P01~P08 본문의 `rqa_common.models` | `rqa_common.schemas`(`models`는 SSM 모델 설정 전용) | 받은 12 #9 |
| 결과 CSV 함수 이름 | 받은 P07: "P03의 `build_results_csv`" | `collect_result.py`의 `rows_for_run`·`to_csv` | 받은 P03 · CL-09 |
| 평가 출력 폴더 | 받은 P08: `eval/results/` | `eval/out/` | `12-eval.md` |
| 일지 | 받은 prompts/README §3: `docs/worklog.md`에 다음 세션에 넘길 것까지 | 한 일은 `CHANGELOG.md`·`PROGRESS.md`, 측정값·실험은 `docs/worklog.md` | `AGENTS.md` 4 · D-024 |
| 시간·일정 | 리허설 2시간·현장 30분·날짜가 붙은 성공 조건·녹화본 | 싣지 않음. 같은 원인 3회 실패면 "못 한 일" | 받은 13 §1·§4 · `AGENTS.md` 4 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 여러 줄 설명을 `--scope` 뒤에 붙인 시작 문구가 그대로 통하는지, 조건부 설계 단계가 얼마나 도는지 | P00 | 첫 `/aidlc` 실행에서 확인하고 다르면 9.2절 틀을 고친다(H-16) |
| Guard Policy 현재 값(scope 기본 `off`)과 어디서 왔는지 | P00 첫 실행 | 사람이 `/aidlc --status`로 보고 기본 유지 또는 `--guard-policy strict`를 고른다(9.1절). 에이전트는 바꾸지 않는다 |
| `intents.json`의 파일 형식과 두 브랜치 병합 때 충돌 모양 | 두 번째 intent | 파일을 열어 보고 3.2절 규칙을 맞춘다 |
| Reverse Engineering 산출물(codekb) 재사용 선택이 뜨는지 | P02 | `/aidlc` 진행 중 확인 |
| Strands·`mcp` 버전 핀, KB 숫자 필터 + HYBRID·사이드카 이름, Glue Python 버전, WSL arm64 빌드 시간, 법령 API 필드(받은 판단 C2~C6) | P02~P06 | 사람이 단계 S1~S6에서 확인(H-29·H-31·H-32) |
| Gateway·Policy·Memory·Harness의 CDK 지원(받은 판단 C8) | Q05 · Q13 · Q14 | `cdk synth`까지 에이전트, 배포는 사람이 한 번 해 보고 안 되면 제외(H-42) |
| 표본에 같은 문서의 개정 전후 판 쌍이 있는지 | P05(단계 S5) | 없으면 픽스처 문서로 증거를 대신하고 `HANDOFF.md`에 올린다 |
| 실험·3차 서비스의 서울 제공·요금·한국어 품질 | 각 R·X 시작 전 | 공식 페이지를 본다. 받은 14는 2026-12-03·04 조사 기준(H-51) |

## 수용 기준

- [ ] 2.1~2.3절 표가 P00~P09, Q01~Q19, R01~R19를 하나도 빼지 않고 담고, 모든 행에 브랜치·scope·의존·Unit(R은 폴더·읽을 문서)·증거·사람이 할 일이 있다.
- [ ] 3.1절 Mermaid와 글자 대체가 같은 의존을 말하고, P02 → P04·P02 → P05·Q13 → Q15·Q12 → Q18이 들어 있다. 2.1~2.3절 의존 칸·0절 순서·3.2절 병렬 규칙과 같다.
- [ ] 4절에 P00~P08 카드 9장, 6절에 Q01~Q19 카드 19장이 있고 카드마다 Unit·할 것·하지 않을 것·먼저 읽을 것·수용 기준·증거 명령·다음에 넘길 것이 있다.
- [ ] 카드의 Unit이 영역 문서의 구현 조각 ID(`CL`·`PI`·`KG`·`AG`·`WB`·`EV`)와 맞고, 주인 없는 조각이 없다(CL-10은 P09, AG-16은 R11·R14).
- [ ] 5.1절이 작업 → 단계 S 증거와 뒤 작업이 머지돼야 닫히는 증거를 나눠 적었다.
- [ ] 9절의 scope 이름이 `.claude/scopes/`에 있는 것뿐이고, 시작 문구에 `--scope`·라벨·커밋 규칙·배포 단계 건너뜀·`make check`가 있다. scope·`project.md` 값에 "추천"이라 적혀 있다.
- [ ] 남은 사람 결정(DN)이 없고, 옛 DN-14·DN-71·DN-72 자리에 D-099~D-101 값이 들어 있다.
- [ ] 본문에 로컬 질문 번호·접두 없는 받은 번호·옛 PR 단위 이름·`AgentStack` 꼴 스택 이름이 없고, 일정 약속·실제 계정 ID가 없다.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
