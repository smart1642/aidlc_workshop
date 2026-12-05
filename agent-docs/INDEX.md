# INDEX — 에이전트용 문서·코드 지도

> 지침 [`AGENTS.md`](../AGENTS.md), 상태 [`PROGRESS.md`](PROGRESS.md), 사람용 지도 [`docs/STRUCTURE.md`](../docs/STRUCTURE.md). 형식: `경로 — 역할 (D-ID)`.

## 1. 문서

| 경로 | 역할 |
| --- | --- |
| `CONTRIBUTING.md` | 브랜치·커밋·push·PR·머지·릴리즈·CI 규칙 — **원천** (D-002, D-003, D-005, D-013) |
| `AGENTS.md` · `CLAUDE.md` | 에이전트 지침 · import 한 줄 (Claude 런타임 설치는 AGENTS.md를 건드리지 않음, `.gitignore`에만 marker 블록) |
| `README.md` | 사람용 시작점: 지금 상태·한눈에·명령·문서 목록 |
| `HANDOFF.md` · `DECISIONS-NEEDED.md` | 사람 확인(`H-nn`, 작업 순) · 사람 결정(`DN-nn`, 지금 없음) |
| `docs/overview.md` | 사람용 rqa 요약(무엇을·구성·순서·내가 할 일·운영 비용·규칙). 기준선의 범위·순서·구성·운영 명령이 바뀌면 같은 PR에서 고침 (D-104) |
| `docs/STRUCTURE.md` | 사람용 폴더·문서 지도 |
| `SECURITY.md` · `CHANGELOG.md` | 비밀 노출 대응 (D-010) · Keep a Changelog "미배포" |
| `docs/guide/aidlc-setup.md` | AI-DLC VS Code 첫 실행(2절)·사용(3절)·버전 올리기(5절)·설치 절차(6절, 체크섬 `948a54b0…`, 출처 aidlc-poc `vendor/aidlc-template/README.md`) (D-013) |
| `docs/guide/github-settings.md` · `git-commands.md` | 머지 옵션(2절)·ruleset(3절)·보안(4절)·확인(5절) · 명령 |
| `inputs/README.md` | 받은 원본 폴더 안내: 정본 관계·경로 메모(0절)·파일별 상태(1절)·리포 정책과 다른 곳(2절)·바꾼 용어(3절)·읽는 순서(4절) (D-015 · D-016 · D-104) |
| `inputs/design/` | rqa 설계 v10 00~13, 14(3차·실험), `DECISIONS_FOR_DONGRYUL.md`, `_brief.md`, `prompts/` P00~P10 — 받은 원본(고치지 않음), 우선순위 13 → 14 → 판단 0절 → 12 → 03·04·05. 안쪽 `docs/inputs/…` 경로 = `inputs/…` |
| `inputs/{reference,setup,golden/v0.1,aidlc-v1,kickoff}/` | 아키텍처 HTML·비용 · AWS 설정 · 골든셋(`build_golden.py`로 재생성 가능) · v1 입력(참고) · 첫 세션 초안(대체됨) |
| `config/` | `targets_public.csv` 247행 · `s1_sample.csv` 50행 · `targets_notes.md` (설계 13 §3) |
| `agent-docs/PROGRESS.md` · `DECISIONS.md` | 상태 · 결정 기록(D-001~D-018 · D-104 리포 운영, D-019~D-021 설계 방침·스택, D-022~D-103 설계 결정 — 주제별·작업별 색인) |
| `agent-docs/design/README.md` · `NN-*.md` | **rqa 설계 기준선**(D-018 · D-019): 받은 묶음을 이 리포 전제로 정리 + GraphRAG·에이전트 전문가 검토 + 재검토·결정 확정. 설계·구현 일의 첫 입력. 문서 목록·위상·읽는 순서는 README |
| `agent-docs/design/00-conventions.md` | 번호·이름·순서·문서 틀 규칙의 정본(D-020): 장부 `D`·`DN`·`H`·`RISK`, 작업 `P·Q·R·X`, 구현 조각 `CL·PI·KG·AG·WB·EV`, 받은 번호 접두, 폐지한 ID 대응 |
| `agent-docs/design/14-delivery-plan.md` · `17-experiments.md` | 작업 카드·의존·AI-DLC scope 추천·시작 문구(D-097) · 실험 X01~X44 판단과 3차 순서(D-098) |
| `archive/README.md` · `archive/team-plan-aidlc-v1-kiro.md` | 보관 목록 · 4인·v1·Kiro 안 요약 |

## 2. 검사·자동화

| 경로 | 역할 |
| --- | --- |
| `scripts/check-policy.sh` | `.env`·비밀 패턴·사내 폴더·AI-DLC 승인 우회 변수 대입(`.claude/` 런타임은 이 항목만 제외, `settings*.json`은 검사)·Action SHA 고정·write 권한·AWS 계정 ID(예시 2개만). `--staged`는 훅용 (D-009, D-017) |
| `scripts/check-commit-msg.sh` | Conventional Commits 형식(type 13종), 끝 마침표, 72자 경고. `--text`는 PR 제목 (D-003) |
| `scripts/check-branch.sh` | 브랜치 이름·PR 대상(`main` ← develop·hotfix, `develop` ← 작업·`claude/`·`dependabot/`·main) (D-002) |
| `scripts/lint-md.sh` | `markdownlint-cli2@0.24.2` via npx, 설정 `.markdownlint-cli2.yaml`(`.claude/`·`aidlc/`·`inputs/*/**` 제외) |
| `.githooks/pre-commit` · `commit-msg` | 위 두 스크립트 호출 |
| `.github/workflows/ci.yml` | `policy`(+gitleaks v8.30.1 `go install`, `fetch-depth: 0`)·`pr-rules`. PR(develop·main 대상)·develop push·수동 (D-007, D-017) |
| `.github/dependabot.yml` · `pull_request_template.md` | github-actions만 (D-008) · PR 칸 |
| `.vscode/extensions.json` | 추천 확장: Claude Code, EditorConfig, markdownlint |
| `.nvmrc` | 24.22.2 (Markdown 검사용, D-011) |

## 3. 코드

아직 없음. 스택은 확정(D-021)이고 소스 폴더·매니페스트는 P00 intent에서 만든다(기준선: `agent-docs/design/03-architecture.md`의 P00 산출물 표, 받은 설계의 폴더 정본: `inputs/design/02_repo_and_conventions.md`).

## 4. AI-DLC (2.11.3, 공식 릴리스 그대로 — 고치지 않음)

| 경로 | 역할 |
| --- | --- |
| `.claude/` | 런타임: agents·hooks(bun)·skills(`/aidlc` 등)·tools(`aidlc.ts`)·rules·knowledge·sensors·scopes·`settings.json`·`CLAUDE.md` |
| `aidlc/spaces/default/memory/` | 프로젝트 규칙·메모. `project.md`: rqa 규칙(Way of Working·Deployment·Tech Stack·Decided·Scope Overrides. Forbidden·Mandated·Testing Posture는 P00 practices-discovery에서 사람이 확정) — AI-DLC가 `active-memory/`로 복사 (D-015) |
| `aidlc/spaces/default/intents/` | intent별 산출물(첫 `/aidlc` 뒤 생김) |
| `.gitignore` `BEGIN AI-DLC:gitignore` 블록 | 로컬 작업 파일 제외(`aidlc/active-memory/` 등) |
