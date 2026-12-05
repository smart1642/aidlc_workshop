# aidlc_workshop

**rqa — 외부 규제 문서 Q&A.** 공개 규제 사이트의 문서를 모아 날짜·개정 이력을 정리하고, 근거 조항과 함께 답하는 1인 개인 프로젝트. AI-DLC **v2**(2.11.3)를 VS Code + Claude Code로 돌려 개발한다.

> **다음에 할 일 → [`HANDOFF.md`](HANDOFF.md)** · 정할 것 → [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)(지금 없음) · 무엇을 만드나 → [`docs/overview.md`](docs/overview.md)

## 지금 상태

| 항목 | 상태 |
| --- | --- |
| 설계 | **끝.** 설계 기준선 18개 문서([`agent-docs/design/`](agent-docs/design/README.md)), 설계 결정 D-022~D-103 확정, 남은 결정 없음 |
| 코드 | 아직 없음. 첫 작업 P00에서 만든다 |
| 리포·도구 | 규칙·CI(`policy`·`pr-rules`, gitleaks 포함)·AI-DLC 2.11.3 설치 끝 |
| 다음 | 내 PC 준비 → `/aidlc --scope classic`으로 P00 시작 ([`HANDOFF.md`](HANDOFF.md) 0절) |

## 한눈에

| 항목 | 값 |
| --- | --- |
| 기술 스택 | Python 3.12 · uv · AWS CDK(Python) · 서울 리전 서버리스(확정, D-021) |
| 만드는 순서 | 1차 P00~P09(`v0.1.0`) → 2차 Q01~Q19(`v0.2.0`) → 3차 R01~R19 → 실험 X(선택) |
| 진행 방식 | 작업 하나 = AI-DLC intent 하나 = 브랜치 `feat/<작업 ID>-<이름>` 하나 = PR 하나. 게이트 승인마다 1커밋 |
| 브랜치·머지 | `main`(릴리즈) · `develop`(통합, 기본). 작업 브랜치 → `develop` **Squash**, `develop` → `main` **Merge commit** |
| 커밋 | Conventional Commits + 한글 요약 — `feat(p02-collect): 수집 Lambda 추가` |
| 배포 | 내 PC(WSL)에서만. 매일 끝나면 `make pause` |

## 자주 쓰는 명령

```bash
git config core.hooksPath .githooks   # clone마다 한 번: 커밋 전 검사 훅
bash scripts/check-policy.sh          # 비밀·.env·계정 ID·Action SHA 고정·승인 우회 변수
bash scripts/lint-md.sh               # Markdown 검사 (Node 필요, --fix로 자동 수정)
bun .claude/tools/aidlc.ts --doctor   # AI-DLC 설치 상태
```

## 문서

| 문서 | 내용 |
| --- | --- |
| [`HANDOFF.md`](HANDOFF.md) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md) | **매번 보는 2개**: 확인할 것(H-번호) · 정할 것(DN-번호, 지금 없음) |
| [`docs/overview.md`](docs/overview.md) | rqa 한눈에: 무엇을·어떻게·순서·내가 할 일·비용 |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | 브랜치·커밋·PR·머지·릴리즈·CI 규칙 |
| [`docs/guide/`](docs/guide/aidlc-setup.md) | 따라하기: [AI-DLC](docs/guide/aidlc-setup.md) · [GitHub 설정](docs/guide/github-settings.md) · [git 명령](docs/guide/git-commands.md) |
| [`SECURITY.md`](SECURITY.md) · [`CHANGELOG.md`](CHANGELOG.md) | 비밀 노출 대응 · 바뀐 것 |
| [`docs/STRUCTURE.md`](docs/STRUCTURE.md) | 폴더·문서 지도 |
| [`agent-docs/design/`](agent-docs/design/README.md) · [`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md) | 설계 기준선(에이전트용, 자세함) · 정해진 것(D-번호) |
| [`inputs/`](inputs/README.md) | 처음 받은 설계 묶음·골든셋 원본(보존, 고치지 않음) |
| [`config/`](config/targets_notes.md) | 수집 대상 247행 · 첫 실행 표본 50행 · 근거 |
| [`archive/`](archive/README.md) | 지난 안(4인 협업·AI-DLC v1·Kiro) |
| [`AGENTS.md`](AGENTS.md) · [`agent-docs/`](agent-docs/INDEX.md) | AI 에이전트 지침·상태·지도 (사람은 안 봐도 됨) |
