# 현장 AI-DLC v1 + Kiro 쓰는 법 (v10 · 2026-12-03)

결론
- 저장소 `main`은 이제 **v2(AI-DLC Workflows 2.0)** 이다. 팀은 v1만 쓰므로 **v1 브랜치 또는 v1.0.1 릴리스의 `aidlc-rules/`** 를 받아야 한다. README의 "AI-Assisted Setup" 프롬프트는 `releases/latest`(= v2)를 받으므로 쓰지 않는다. (확인: https://github.com/awslabs/aidlc-workflows — main README 배지 2.11.x, v1 브랜치 README 첫 절)
- Kiro에서는 규칙을 `.kiro/steering/aws-aidlc-rules/`, 상세 규칙을 `.kiro/aws-aidlc-rule-details/`에 둔다. Vibe 모드로 쓰고, spec 모드 권유에는 "No". (확인: https://github.com/awslabs/aidlc-workflows/tree/v1 README "Kiro")
- 시작은 채팅에 **"Using AI-DLC, ..."** 로 쓰고, 이 폴더 문서를 읽게 한다. 산출물은 `aidlc-docs/`에 쌓인다. (확인: v1 README "Usage")
- 단계마다 AI가 멈추고 사람 승인을 기다린다. 8~9시간 안에 끝내려면 **입력 문서를 충분히 주어 질문을 줄이고, 깊이를 minimal로, 필요 없는 조건부 단계는 Workflow Planning에서 뺀다.**

## 1. v1에서 확인한 사실

| 항목 | 내용 | 근거 |
|---|---|---|
| 버전 | v1 브랜치 `aidlc-rules/VERSION` = 1.0.1. 태그 v1.0.0·v1.0.1. v1.0.1 태그와 v1 브랜치 최신(2026-11-04 커밋)의 `aidlc-rules/` 내용은 같다 | (확인: https://github.com/awslabs/aidlc-workflows/tree/v1, 태그 v1.0.1 — 두 쪽을 받아 비교) |
| v1과 v2 | v2는 main에서 GA, 새 설치는 main을 쓰라고 안내. v1 브랜치는 기존 v1 설치·유지보수용. v2는 설치기(`aidlc config --harness kiro-ide`)와 `/aidlc` 호출, v1은 규칙 파일 복사와 "Using AI-DLC" | (확인: v1 README 첫 절, main README "Harnesses and invocation") |
| 받는 법 | 릴리스 zip `ai-dlc-rules-v<번호>.zip`을 프로젝트 **밖**에 풀면 `aidlc-rules/aws-aidlc-rules/`(핵심 규칙)와 `aidlc-rules/aws-aidlc-rule-details/`(상세 규칙)가 나온다 | (확인: v1 README "Common") · v1.0.1 zip의 정확한 파일명은 (확인 필요: 릴리스 페이지를 읽지 못함) |
| Kiro 배치 | `mkdir -p .kiro/steering` → `cp -R aidlc-rules/aws-aidlc-rules .kiro/steering/` → `cp -R aidlc-rules/aws-aidlc-rule-details .kiro/` | (확인: v1 README "Kiro") |
| 로드 확인 | Kiro IDE: Steering 패널의 Workspace 아래 `core-workflow`. Kiro CLI: `kiro-cli` → `/context show`에 `.kiro/steering/aws-aidlc-rules` | (확인: v1 README "Kiro") |
| 단계 | Inception: Workspace Detection(항상) · Reverse Engineering(기존 코드 있을 때) · Requirements Analysis(항상, 깊이 가변) · User Stories(조건) · Workflow Planning(항상) · Application Design(조건) · Units Generation(조건). Construction: 단위마다 Functional Design · NFR Requirements · NFR Design · Infrastructure Design(각 조건) · Code Generation(항상) → 모든 단위 뒤 Build and Test(항상). Operations: v1에서는 자리만 있음 | (확인: v1 `aidlc-rules/aws-aidlc-rules/core-workflow.md`) |
| 단위 진행 | "각 단위는 설계+코드를 끝낸 뒤 다음 단위로" — 단위는 차례로 돈다 | (확인: core-workflow.md Construction 절) |
| 승인 지점 | Requirements·Workflow Planning·Application Design·Units Generation·Reverse Engineering 끝에 명시 승인. Construction 각 단계는 "Request Changes / Continue to Next Stage" 2지선다. Workflow Planning에는 "Add Skipped Stages"도 있다 | (확인: core-workflow.md, `inception/workflow-planning.md`, `construction/code-generation.md`) |
| 질문 방식 | 질문은 채팅이 아니라 파일에, 객관식 A~E + `[Answer]:` 태그 | (확인: v1 README Key Features, `common/question-format-guide.md`) |
| 산출물 | `aidlc-docs/aidlc-state.md`(진행 상태) · `aidlc-docs/audit.md`(모든 입력·응답, 덧붙이기만) · `inception/` · `construction/{unit}/` · `construction/build-and-test/`. 코드는 저장소 루트, `aidlc-docs/`에는 문서만 | (확인: core-workflow.md Directory Structure, `docs/GENERATED_DOCS_REFERENCE.md`) |
| 입력 문서 | Vision(무엇·왜, MVP IN/OUT, 열린 질문) + Technical Environment(언어·프레임워크·클라우드 허용/금지·보안·테스트·예제 코드). 시작 문구 예: "I want to start a new project. Please read [vision] and [tech env], then begin the AIDLC workflow." | (확인: v1 `docs/writing-inputs/inputs-quickstart.md`, `docs/WORKING-WITH-AIDLC.md`) |
| 확장 | `aws-aidlc-rule-details/extensions/`의 `*.opt-in.md`를 Requirements 때 묻는다(security·testing·resiliency 기본 제공). opt-in 파일이 없는 확장은 항상 적용, 위반은 단계 차단 | (확인: v1 README "Extensions") |
| 컨텍스트 | 승인 지점마다 새 컨텍스트로 시작 권장, "compact"는 거절. 재개: "Go to aidlc-docs/aidlc-state.md, find the first unchecked item, then go to the corresponding plan file and resume from that point." | (확인: `docs/WORKING-WITH-AIDLC.md` Context Management) |
| 깊이 | 단계 실행 여부는 Workflow Planning이 정하고, 깊이(minimal·standard·comprehensive)는 요청으로 조절 가능 | (확인: `common/depth-levels.md`, WORKING-WITH-AIDLC "Depth Levels") |
| 보고서 | 사람용 보고서는 `aidlc-docs/`가 아니라 `reports/`에 | (확인: WORKING-WITH-AIDLC "Keeping Reports Out of aidlc-docs") |
| Kiro가 CLAUDE.md·AGENTS.md를 같이 읽는지 | — | (확인 필요) |
| 프로젝트 전용 steering 파일(예: 03_constraints)을 `.kiro/steering/`에 더 두면 매 단계 함께 읽히는지 | Kiro steering 동작에 달림 | (확인 필요 — 12/9 리허설에서 `/context show`로 확인) |

## 2. 준비물 (현장 전날까지)

| 준비물 | 내용 |
|---|---|
| Kiro | IDE(또는 CLI) 설치·로그인. 해커톤 계정 SSO 프로필 |
| v1 규칙 | `aidlc-rules/` (v1.0.1 zip 또는 v1 브랜치에서 복사본) — USB/개인 저장소에 미리 |
| 입력 문서 | 이 폴더 `01_vision.md`~`06_golden_set_template.md` |
| 설계 문서 | `docs/inputs/design/` 12개(가져갈 수 있으면) |
| 리허설 산출물 | 리허설 코드·결과 CSV·raw 사본·녹화본 — **반입 허용 범위는 SA 확인 대기(#6)** |
| WSL 도구 | Python·Node 20·Docker buildx·AWS CLI·CDK CLI (리허설과 같은 버전) |

## 3. 배치 (저장소 루트에서)

```bash
# aidlc-rules 를 ~/Downloads/aidlc-rules 에 풀었다고 가정 (확인: v1 README "Kiro")
mkdir -p .kiro/steering
cp -R ~/Downloads/aidlc-rules/aws-aidlc-rules .kiro/steering/
cp -R ~/Downloads/aidlc-rules/aws-aidlc-rule-details .kiro/
# 입력 문서 (위치는 제안 — 동률 확인)
mkdir -p docs/inputs/aidlc-v1 && cp <이 폴더>/0*.md docs/inputs/aidlc-v1/
# (선택) 제약을 매 단계 읽히게: steering 파일로 하나 더 (동작 확인 필요)
cp docs/inputs/aidlc-v1/03_constraints.md .kiro/steering/rqa-constraints.md
git add .kiro docs/inputs/aidlc-v1 && git commit -m "chore: AI-DLC v1 rules and inputs"
```
- Kiro IDE를 열어 Steering 패널에 `core-workflow`가 보이는지 확인한다.

## 4. 시작하는 말

```text
Using AI-DLC, 외부 규제 문서 Q&A 시스템(rqa)을 만든다.
먼저 docs/inputs/aidlc-v1/01_vision.md, 02_requirements.md, 03_constraints.md, 04_units.md, 05_acceptance.md, 06_golden_set_template.md 를 읽어라.
01·03이 Vision과 Technical Environment 문서다. 이 문서들이 답한 것은 다시 묻지 말고, 빠진 것만 질문 파일로 물어라.
모든 단계는 minimal depth로 진행한다. 범위는 01_vision.md의 "MVP IN"만이다.
03_constraints.md의 계약(ID·스키마·S3 경로·API 경로·CSV 칸)과 금지 항목은 바꾸지 않는다. 바꿔야 하면 멈추고 물어라.
사람용 보고서는 reports/ 에 쓰고 aidlc-docs/ 에 쓰지 않는다.
```
- 리허설 코드를 가져왔다면 위에 한 줄을 더한다: "기존 코드가 있다. docs/inputs/design/ 문서가 설계 정본이다. Reverse Engineering은 이 문서들을 근거로 짧게 하라."

## 5. 단계마다 사람이 승인할 것

| 단계(v1) | AI가 내는 것 | 사람이 볼 것 · 승인 기준 | 누가 |
|---|---|---|---|
| Workspace Detection | greenfield/brownfield 판정 | 판정이 맞나(리허설 코드 반입 여부와 일치) | 동률 |
| Reverse Engineering(코드 있을 때) | 아키텍처·코드 구조·API 문서 | `docs/inputs/design/`과 어긋난 곳만 지적. 길게 고치지 않음 | 동률 |
| Requirements Analysis | requirements.md + 질문 파일 | FR1~FR8·NFR1·Q&A 요구가 다 들어갔나, 2차 기능이 섞이지 않았나. 질문은 A~E로 짧게 답, "하지 않음"은 분명히 | 동률 + 기획자 |
| (선택 opt-in) 확장 질문 | security·testing·resiliency opt-in | 추천: security만 opt-in 여부를 동률이 결정(시간 비용) | 동률 |
| User Stories | stories.md·personas.md | 건너뛰기 권장(입력 문서가 이미 수용 기준을 줌) — Workflow Planning에서 SKIP 요청 | 동률 |
| Workflow Planning | execution-plan.md | 실행할 단계만 남았나. 권장: Application Design·Units Generation 실행, NFR Design 생략 | 동률 |
| Application Design | components·services 등 | 04_contracts의 이름과 같은가 | 동률 |
| Units Generation | unit-of-work·의존 | 04_units.md의 U1~U4와 같은가 | 동률 |
| 단위별 Functional Design | 비즈니스 규칙·도메인 | 계약·금지 항목 위반 없나 | 단위 담당 |
| 단위별 Infrastructure Design | 서비스 매핑 | 03_constraints의 허용·금지 서비스와 같나 | 동률 |
| 단위별 Code Generation | 계획(체크박스) → 코드·테스트 | 계획 승인 후 생성. PR 리뷰·테스트 통과 | 단위 담당 + 동률 |
| Build and Test | build-and-test/ 지시문 | 05_acceptance의 증거 명령이 들어 있나 | 동률 |
| Operations | (v1은 자리만) | 배포·평가는 P09 체크리스트로 사람이 | 동률 |

## 6. 이 폴더 문서를 언제 넣나

| 문서 | 언제 | 어떻게 |
|---|---|---|
| 01_vision · 03_constraints | 시작 문구에서 | AI-DLC 입력 2종(Vision·Technical Environment) 역할 |
| 02_requirements | 시작 문구에서 | Requirements Analysis의 1차 재료 |
| 04_units | 시작 때 함께 + Units Generation 직전 다시 | "Units는 04_units.md를 기준으로" |
| 05_acceptance | 시작 때 + Build and Test 직전 다시 | 증거 명령을 build-and-test 지시문에 넣게 |
| 06_golden_set_template | U3 Code Generation 직전 | 평가 코드가 이 형식을 쓰게 (WORKING-WITH-AIDLC의 "테스트 지시는 그때 넣기" 권장과 같음) |

## 7. 리허설 코드를 가져갈 수 있을 때 / 없을 때 (SA #6 대기)

| | 가져갈 수 있음 | 가져갈 수 없음 |
|---|---|---|
| 첫 1시간 | 저장소 clone → `cdk deploy` 먼저 걸어 둠(S0) → 그동안 AI-DLC 시작 | 빈 저장소 + v1 규칙 + 입력 문서로 AI-DLC 시작 |
| Workspace Detection | brownfield → Reverse Engineering 실행(시간 듦) | greenfield → 바로 Requirements |
| AI-DLC의 역할 | 리허설 코드를 1차 계약대로 "구체화"(현장 계정 설정, 빠진 1차 항목, 2차 "가능하면" 항목) | 1차 "필수"만 생성: U1 → U2 → U3 → U4 순 |
| 범위 | 1차 전부 + 리허설에서 한 번에 된 2차 항목 일부 | 1차 중 필수(수집 표본 → 파싱 → KB 검색 → 에이전트 최소 → 웹 최소 → 소규모 평가 → 결과 CSV) |
| 데이터 | 리허설 raw·레지스트리 사본으로 backfill 가능 | 현장 수집. 막히면 표본을 기관당 3건으로 |
| 실패 시 | 리허설 녹화본으로 시연 | API 화면(`/api/docs`)과 결과 CSV로 시연 |
| 시간 절약 팁 | (선택) 12/9에 Kiro로 Reverse Engineering까지 미리 돌려 `aidlc-docs/`를 커밋 — 이것도 반입 허용 범위에 달림 | 설계 문서·프롬프트·골든셋만은 반입 가능한지 SA에 함께 확인 |

## 8. 8~9시간 안에 끝내는 진행 요령

| 요령 | 왜 | 근거 |
|---|---|---|
| 입력 문서를 충분히 넣고 "문서가 답한 것은 다시 묻지 말라" | 질문 수 = 시간 | (확인: inputs-quickstart "The more you provide up front, the fewer questions") |
| minimal depth를 처음에 선언 | 산출물 길이 축소 | (확인: WORKING-WITH-AIDLC "Depth Levels") |
| Workflow Planning에서 User Stories·NFR Design 등 SKIP 요청 | 조건부 단계 생략 가능 | (확인: core-workflow "User Control") |
| 승인 지점마다 새 컨텍스트 + `aidlc-state.md` 재개 문구 | 긴 대화로 품질 저하 방지 | (확인: WORKING-WITH-AIDLC Context Management) |
| 승인 때마다 커밋·푸시 | 복구 지점 | (확인: 같은 문서 Tip) |
| 질문 답은 A~E 글자 + 한 줄 | 왕복 축소 | (확인: question-format-guide) |
| 단위는 차례로 돈다 → AI-DLC 운전은 동률 1명, 다른 팀원은 데이터·검증·리뷰를 병행 | v1은 단위 순차 | core-workflow(확인) · 역할 배분은 (추정) |
| 현장 확인 지점(1일차 점심 S0·S1, 오후 중간 S2·S4, 끝 S7, 2일차 오전 S8)에서 못 미치면 내려놓기 | 시연 가능한 상태 유지 | a9_09 현장 확인 지점 |
| 30분 넘게 막히면 "그래도 안 되면"으로 | 현장 막힘 기준 | a9_09 |
| 직접 코드 고치면 audit에 기록, 설계 문서 먼저 갱신 | "Never Vibe Code" | (확인: WORKING-WITH-AIDLC 4절) |
| 2일차 발표 1시간 전 개발 멈춤 | 발표 준비 | a9_09 |

시간 배분(추정, 주최 시간표 받으면 고침): Inception 1~1.5h → U1 2h → U2 1.5h → U3 2h → U4 1h → Build and Test·평가 1h.
