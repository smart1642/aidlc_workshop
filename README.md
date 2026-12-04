# aidlc_workshop

AI-DLC(AI-Driven Development Life Cycle) **v1** 방법론으로 4명이 함께 개발하는 워크샵 리포지토리.

> **다음에 할 일 → [`HANDOFF.md`](HANDOFF.md)** · 정할 것 → [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)

## 한눈에

| 항목 | 결정 |
| --- | --- |
| 방법론 | AI-DLC v1.0.1 (Kiro steering 규칙), 확장 전부 끔 |
| 도구 | Kiro (Vibe 모드). 리포 운영 보조로 Claude Code |
| 진행 | 개인 Inception ×4 → 통합 Inception → Unit 병렬 Construction → Build and Test |
| 브랜치 | `main`(릴리즈·배포) · `develop`(통합, 기본) + 작업 브랜치 `<종류>/<이름>` |
| 머지 | 작업 브랜치 → `develop` **Squash** · `develop` → `main` **Merge commit** |
| 커밋 | Conventional Commits + 한글 요약, AI-DLC 단계 승인마다 1커밋 |
| 승인 | 리드(동률) 승인 필수 |
| 기술 스택 | AWS 기반, 상세는 AI-DLC Inception에서 결정 |
| 배포 | 워크샵용 AWS 계정, **사람이 직접** |

## 지금 상태

- 리포 규칙·CI·문서 뼈대만 있음. 소스·AI-DLC 규칙(`.kiro/`)·산출물(`aidlc-docs/`)은 아직 없음.
- 다음: GitHub 설정 → AI-DLC 규칙 적용 → 공통 입력(`docs/inputs/`) 작성 → 개인 Inception.

## 시작 순서

1. 리드: [`docs/guide/github-settings.md`](docs/guide/github-settings.md) 대로 리포 설정
2. 리드: [`docs/guide/aidlc-setup.md`](docs/guide/aidlc-setup.md) 대로 AI-DLC 규칙 적용 → `develop`
3. 전원: clone → [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번)(훅 켜기) → Kiro로 열어 규칙 로드 확인
4. 전원: [`docs/team/aidlc-team-workflow.md`](docs/team/aidlc-team-workflow.md) 순서대로

## 자주 쓰는 명령

```bash
git config core.hooksPath .githooks   # clone마다 한 번: 커밋 전 검사 훅
bash scripts/check-policy.sh          # 비밀·.env·Action SHA 고정·승인 우회 변수
bash scripts/lint-md.sh               # 문서 Markdown 검사 (Node 필요, --fix 로 자동 수정)
bash scripts/check-branch.sh "$(git branch --show-current)" develop   # 브랜치 이름·PR 대상
```

## 문서

| 문서 | 내용 | 대상 |
| --- | --- | --- |
| [`HANDOFF.md`](HANDOFF.md) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md) | 확인할 것 · 정할 것 | 리드 |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | 브랜치·커밋·Push·PR·머지·릴리즈·배포·CI 규칙 | 전원 |
| [`docs/team/aidlc-team-workflow.md`](docs/team/aidlc-team-workflow.md) | 개인 Inception → 통합 → Unit 병렬 Construction 절차 | 전원 |
| [`docs/team/units.md`](docs/team/units.md) | Unit 배정표(담당·소스 폴더·브랜치·상태) | 전원 |
| [`docs/inputs/`](docs/inputs/) | AI-DLC에 넣는 공통 입력(비전·기술 환경·받은 설계 문서) | 전원 |
| [`docs/guide/`](docs/guide/) | AI-DLC 적용, GitHub 설정, git 명령 | 전원 / 리드 |
| [`SECURITY.md`](SECURITY.md) | 비밀 노출·보안 제보 | 전원 |
| [`CHANGELOG.md`](CHANGELOG.md) | 릴리즈별 변경 | 전원 |
| [`docs/STRUCTURE.md`](docs/STRUCTURE.md) | 문서·폴더 지도 | 전원 |
| [`AGENTS.md`](AGENTS.md) · [`agent-docs/`](agent-docs/INDEX.md) | AI 에이전트 지침·상태·결정 (사람은 안 봐도 됨) | 에이전트 |
