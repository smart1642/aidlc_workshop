# 문서·폴더 지도 (사람용)

> **매번 보는 문서는 2개**: [`HANDOFF.md`](../HANDOFF.md)(확인할 것) · [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md)(정할 것). 나머지는 필요할 때만.
> 문서를 추가·삭제·이동하면 이 파일과 README "문서" 절을 함께 고친다.

## 1. 하고 싶은 것 → 볼 문서

| 하고 싶은 것 | 볼 문서 |
| --- | --- |
| 확인·설정할 것 / 정할 것 | [`HANDOFF.md`](../HANDOFF.md) / [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md) |
| 브랜치·커밋·PR·머지·릴리즈 규칙 | [`CONTRIBUTING.md`](../CONTRIBUTING.md) |
| 따라 치는 git 명령 | [`guide/git-commands.md`](guide/git-commands.md) |
| GitHub 리포 설정(리드) | [`guide/github-settings.md`](guide/github-settings.md) |
| AI-DLC 규칙 적용(리드) | [`guide/aidlc-setup.md`](guide/aidlc-setup.md) |
| 팀 진행 순서(Inception → Construction) | [`team/aidlc-team-workflow.md`](team/aidlc-team-workflow.md) |
| 누가 어느 Unit을 맡나 | [`team/units.md`](team/units.md) |
| AI-DLC에 넣을 입력·받은 설계 문서 | [`inputs/`](inputs/README.md) |
| 비밀을 올렸다 / 보안 문제 | [`SECURITY.md`](../SECURITY.md) |
| 릴리즈마다 바뀐 것 | [`CHANGELOG.md`](../CHANGELOG.md) |
| 그때 왜 그렇게 했나 | [`agent-docs/DECISIONS.md`](../agent-docs/DECISIONS.md), [`archive/`](../archive/README.md) |

## 2. 폴더

```text
aidlc_workshop/
├── README.md · CONTRIBUTING.md · HANDOFF.md · DECISIONS-NEEDED.md · CHANGELOG.md · SECURITY.md   ← 사람용 루트
├── AGENTS.md · CLAUDE.md          ← AI 에이전트 지침 (CLAUDE.md는 AGENTS.md를 import)
├── docs/                          ← 사람용 문서
│   ├── STRUCTURE.md               ← 이 지도
│   ├── inputs/                    ← AI-DLC 공통 입력 (vision, technical-environment, design/ 받은 설계 문서)
│   ├── team/                      ← 팀 진행 절차, Unit 배정표
│   └── guide/                     ← 따라하기: AI-DLC 적용, GitHub 설정, git 명령 (배포 절차는 확정 뒤 추가)
├── agent-docs/                    ← 에이전트용: 상태(PROGRESS), 결정(DECISIONS), 지도(INDEX) — 사람은 안 봐도 됨
├── archive/                       ← 끝난·대체된 문서 (고치지 않음)
├── .kiro/                         ← AI-DLC 규칙 (리드가 적용, 고치지 않음)          [적용 전]
├── aidlc-docs/                    ← AI-DLC 산출물, 팀 공식본                         [통합 Inception 뒤]
├── proposals/<이름>/              ← 개인 Inception 결과 (기록용)
├── <Unit 소스 폴더>/              ← Inception에서 확정 → team/units.md               [Construction 뒤]
├── scripts/                       ← 검사 스크립트 (정책·커밋 메시지·브랜치·Markdown)
├── .githooks/                     ← pre-commit, commit-msg (clone마다 켜기)
└── .github/                       ← CI, Dependabot, CODEOWNERS, PR·Issue 양식
```

## 3. 문서 종류

| 종류 | 어디 | 쓰는 법 |
| --- | --- | --- |
| 사람용 | 루트 `*.md`, `docs/` | 핵심 먼저, 표·짧은 문장, 번호 절차·명령. 사람이 채울 칸은 맨 위 "✍️ 직접 채울 항목" |
| 에이전트용 | `AGENTS.md`, `agent-docs/` | 표·목록, 근거(파일:행·D-번호) |
| AI-DLC 산출물 | `aidlc-docs/`, `proposals/` | AI-DLC가 만듦. 사람은 `[Answer]:` 칸만 |
| 기록 | `archive/` | 당시 그대로 |
