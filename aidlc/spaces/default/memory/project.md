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

- 배포는 사람이 로컬에서, 쓰는 날만. 끝나면 `cdk destroy`. AWS Budgets 알람을 먼저 건다(`docs/inputs/design/13_personal_overrides.md` 8절).
- GitHub Actions에는 장기 키를 넣지 않는다. 배포 워크플로는 OIDC 역할 + 수동 승인 환경.

## Code Style

<!-- Project-specific specialisation. -->

## Tech Stack

<!-- Technology choices locked for this project. -->
<!-- 아직 확정 전. 받은 설계의 제안: Python(uv)·AWS CDK(Python)·서울 리전 서버리스·Bedrock KB(Aurora pgvector)·Strands 에이전트(AgentCore). 설계 단계에서 확정하면 여기에 적는다. -->

## Decided

<!-- Decisions made in earlier stages that should not be re-asked. -->
<!-- Format: DECIDED: [decision] (Stage [slug], [date]) -->

## Scope Overrides

<!-- Custom scope rules for this project. -->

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
