# Project-Level Rules

> Project-specific specialisation and corrections. Loaded after `org.md` and
> `team.md` as strict-additive guidance; contradictions with broader policy
> are rejected. Populated by practices-discovery and the self-learning loop.
>
> Use sparingly: most teams don't need a project layer. Reach for it
> only when this specific project needs stable, durable guidance beyond the
> team practice (for example, package-specific release checks or an additional
> regression suite for a legacy component).

## Way of Working

프로젝트: **rqa** — 외부 규제 문서 Q&A. 동률 1인 개인 프로젝트, 공개(public) 리포.

- 리포 운영(브랜치·커밋·PR·폴더·CI·문서)은 `AGENTS.md`·`CONTRIBUTING.md`를 따른다. 받은 설계 문서(`docs/inputs/`)와 다르면 리포 정책이 우선이다(차이표: `docs/inputs/README.md` 2절).
- 설계 근거 우선순위: `agent-docs/design/`(설계 기준선 — 받은 묶음을 이 리포 전제로 정리한 것, 먼저 읽는다. 목록은 `agent-docs/design/README.md`) → `docs/inputs/design/13_personal_overrides.md` → `14_phase3_and_experiments.md` → `DECISIONS_FOR_DONGRYUL.md` 0절 → `12_rulings.md` → `03`·`04`·`05` → 나머지. 문서가 이미 답한 것은 다시 묻지 않고, 문서에 없는 결정만 묻는다.
- 받은 문서는 다른 곳에서 만든 참고 자료다. 설계 단계 산출물(`aidlc/`)이 이 프로젝트의 정본 설계가 된다.
- 정해진 설계 값은 `agent-docs/DECISIONS.md`의 D-번호(D-019~D-103)와 기준선 문서가 정본이다. 다시 묻지 않고, 기준선과 다르게 정해지면 같은 PR에서 기준선 문서와 결정 기록을 고친다. 사람에게 남은 결정은 `DECISIONS-NEEDED.md`의 DN뿐이다(지금은 없음. 새로 생기면 거기 적힌 "정해지기 전 동작"대로).
- 번호·이름 규칙은 `agent-docs/design/00-conventions.md`를 따른다. requirements의 요구마다 기준선 ID(`F…`·`NFR-…`·`GR-…`)를 함께 적고, Unit은 기준선의 구현 조각(`CL-`·`PI-`·`KG-`·`AG-`·`WB-`·`EV-`)을 그대로 쓴다. intent 라벨은 브랜치 이름의 `/` 뒤와 같게 한다(예 `p02-collect`).
- 만드는 순서는 P00~P09(1차) → Q01~Q19(2차) → R01~R19(3차), 실험 X는 그 뒤다. 작업 카드와 의존은 `agent-docs/design/14-delivery-plan.md`.
- 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)은 덧붙이기만 한다. 바꿔야 하면 멈추고 묻는다.
- intent 하나 = 작업 브랜치 하나(`<종류>/<이름>`, `develop`에서 땀) = PR 하나(`develop` 대상), 게이트 승인마다 커밋 1개. Construction 워크트리의 기준·머지 대상은 그 intent 브랜치이고, `main`에 직접 머지하지 않는다.
- 산출물은 `aidlc/`에 쌓는다. 받은 문서의 `aidlc-docs/`는 쓰지 않는다.
- 공개 리포: 계정 ID(예시 `111111111111`·`123456789012`만)·ARN·실제 리소스 이름·Cognito ID·도메인·이메일·비밀값·조직 이름·비공개 데이터를 넣지 않는다. 수집한 원문은 S3에만, 테스트 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만.
- 에이전트는 AWS를 호출·배포하지 않는다(코드·단위 테스트·`cdk synth`까지). 배포는 사람이 로컬(WSL)에서. 외부 규제 사이트는 자동 테스트에서 부르지 않는다(`tests/live`는 수동).

## Walking Skeleton

<!-- Project-specific specialisation. Example: -->
<!-- The walking skeleton must exercise the legacy service adapter as well -->
<!-- as the new service boundary. -->

## Testing Posture

<!-- Project-specific specialisation. -->

## Guard Policy

<!-- Project-specific. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

- 배포는 사람이 로컬에서, 쓰는 날만(`make deploy`). 끝나면 `make pause`(스택은 남기고 Scheduler·웹·실행 중 SF만 멈춤, D-100). 오래 안 쓰면 반출 뒤 `make down-all`, `make down`은 고장·재설치용. AWS Budgets 알람을 먼저 건다(`agent-docs/design/13-infra-security-ops.md`).
- staging 환경은 없고 머지 때 자동 배포하지 않는다. AI-DLC의 배포·관찰 단계는 "배포는 사람이 한다"를 사유로 건너뛴다.
- GitHub Actions에는 장기 키를 넣지 않는다. 배포 워크플로는 OIDC 역할 + 수동 승인 환경.

## Code Style

<!-- Project-specific specialisation. -->

## Tech Stack

<!-- Technology choices locked for this project. -->
확정(`agent-docs/DECISIONS.md` D-021, 값의 정본은 `agent-docs/design/03-architecture.md` 2절). 다시 묻지 않고, 버전 핀만 P00에서 정한다.

- 언어·도구: Python 3.12(공용 `common/`·`glue/`·`kg/`는 3.9 문법) · uv 작업 공간 · ruff · mypy · pytest · JSON Schema 2020-12 + Pydantic v2.
- 인프라: AWS CDK(Python) 앱 1개 · 서울 리전 서버리스(Step Functions · Lambda ARM64 · Glue Python Shell · S3 · DynamoDB · Aurora PostgreSQL Serverless v2 + pgvector · Bedrock Knowledge Bases).
- 에이전트: Strands Agents + AgentCore Runtime. 모델 ID는 SSM `/rqa/models/{node}`와 `config/models.yaml`에만 둔다.
- 웹: FastAPI(Lambda Web Adapter, SSE) + Vite · React · TypeScript. Node 24.22.2 고정(`AGENTS.md` 2.1).
- 쓰지 않는 것: NAT · 인터페이스 엔드포인트 · OpenSearch · Neptune · ECS · ALB · 장기 액세스 키.

## Decided

<!-- Decisions made in earlier stages that should not be re-asked. -->
<!-- Format: DECIDED: [decision] (Stage [slug], [date]) -->

- DECIDED: 범위와 순서는 1차 P00~P09 → 2차 Q01~Q19 → 3차 R01~R19, 실험 X는 선택 (D-015 · D-098)
- DECIDED: 기술 스택은 위 Tech Stack 절 (D-021)
- DECIDED: 사용자·승인자는 1인이다. 사용자 시나리오·화면은 `agent-docs/design/01-requirements.md`·`11-web.md`가 답한다 (D-013 · D-018)
- DECIDED: 그 밖의 설계 값은 `agent-docs/DECISIONS.md` D-022~D-103 (D-019)

## Scope Overrides

<!-- Custom scope rules for this project. -->

- scope는 사람이 `/aidlc --scope <이름>`으로 고른다. 작업 단위별 추천과 시작 문구는 `agent-docs/design/14-delivery-plan.md` 9절이다(추천: 새 설계가 드는 작업은 `classic`, 좁은 변경은 `express`에 계획 승인을 켬, 코드가 드는 실험은 `poc`).
- Construction은 직렬로 진행한다(1인). 게이트 승인마다 커밋 1개, 메시지 형식은 `CONTRIBUTING.md` 2절.

## Forbidden

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: NEVER [behavior] (affirmed [date]) -->
<!-- Example: NEVER throw exceptions across service layer boundaries (affirmed 2026-05-17) -->

## Mandated

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: ALWAYS [behavior] (affirmed [date]) -->
<!-- Example: ALWAYS use Result<T,E> for fallible operations in service layer (affirmed 2026-05-17) -->

## Corrections

<!-- Project-specific corrections from human feedback. -->
<!-- Format: NEVER/ALWAYS [behavior] (learned [date]) -->
