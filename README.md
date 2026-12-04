# aidlc_workshop

AI-DLC(AI-Driven Development Life Cycle) **v2**를 VS Code + Claude Code로 돌려 개발하는 개인 프로젝트.

> **다음에 할 일 → [`HANDOFF.md`](HANDOFF.md)** · 정할 것 → [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)

## 한눈에

| 항목 | 값 |
| --- | --- |
| 방법론 | AI-DLC 2.11.3 (copy-runtime, Claude Code용), MCP 끔 |
| 도구 | VS Code + Claude Code 확장, bun |
| 브랜치 | `main`(릴리즈) · `develop`(통합, 기본) + 작업 브랜치 `<종류>/<이름>` |
| 흐름 | AI-DLC intent 하나 = 작업 브랜치 하나 = PR 하나, 게이트 승인마다 1커밋 |
| 머지 | 작업 브랜치 → `develop` **Squash** · `develop` → `main` **Merge commit** |
| 커밋 | Conventional Commits + 한글 요약 |
| 기술 스택 | AI-DLC 워크플로에서 결정 |

## 지금 상태

- 리포 규칙·CI·GitHub 설정·AI-DLC 2.11.3 런타임(`.claude/`, `aidlc/`)까지 준비됨. 소스는 아직 없음.
- 다음: 내 PC에서 clone·훅 켜기 → VS Code에서 훅 승인 → 설계 문서를 `docs/inputs/design/`에 → `/aidlc`로 시작.

## 자주 쓰는 명령

```bash
git config core.hooksPath .githooks   # clone마다 한 번: 커밋 전 검사 훅
bash scripts/check-policy.sh          # 비밀·.env·Action SHA 고정·승인 우회 변수
bash scripts/lint-md.sh               # 문서 Markdown 검사 (Node 필요, --fix 로 자동 수정)
bun .claude/tools/aidlc.ts --doctor   # AI-DLC 설치 상태 (설치 뒤)
```

## 문서

| 문서 | 내용 |
| --- | --- |
| [`HANDOFF.md`](HANDOFF.md) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md) | 확인할 것 · 정할 것 |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | 브랜치·커밋·push·PR·머지·릴리즈·CI 규칙 |
| [`docs/guide/aidlc-setup.md`](docs/guide/aidlc-setup.md) | AI-DLC v2 설치·사용·버전 올리기 |
| [`docs/guide/github-settings.md`](docs/guide/github-settings.md) | GitHub 리포 설정 |
| [`docs/guide/git-commands.md`](docs/guide/git-commands.md) | 따라 치는 git 명령 |
| [`docs/inputs/`](docs/inputs/README.md) | AI-DLC에 넣을 설계 문서 |
| [`SECURITY.md`](SECURITY.md) · [`CHANGELOG.md`](CHANGELOG.md) | 비밀 노출 대응 · 릴리즈별 변경 |
| [`docs/STRUCTURE.md`](docs/STRUCTURE.md) | 문서·폴더 지도 |
| [`archive/`](archive/README.md) | 지난 안(4인 협업·AI-DLC v1·Kiro 운영안 등) |
| [`AGENTS.md`](AGENTS.md) · [`agent-docs/`](agent-docs/INDEX.md) | AI 에이전트 지침·상태·결정 (사람은 안 봐도 됨) |
