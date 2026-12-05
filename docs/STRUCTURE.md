# 문서·폴더 지도 (사람용)

> **매번 보는 문서는 2개**: [`HANDOFF.md`](../HANDOFF.md)(확인할 것) · [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md)(정할 것). 나머지는 필요할 때만.
> 문서를 추가·삭제·이동하면 이 파일과 README "문서" 절을 함께 고친다.

## 1. 하고 싶은 것 → 볼 문서

| 하고 싶은 것 | 볼 문서 |
| --- | --- |
| 확인·설정할 것 / 정할 것 | [`HANDOFF.md`](../HANDOFF.md) / [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md) |
| 브랜치·커밋·PR·머지·릴리즈 규칙 | [`CONTRIBUTING.md`](../CONTRIBUTING.md) |
| AI-DLC 설치·사용·버전 올리기 | [`guide/aidlc-setup.md`](guide/aidlc-setup.md) |
| 따라 치는 git 명령 | [`guide/git-commands.md`](guide/git-commands.md) |
| GitHub 리포 설정 | [`guide/github-settings.md`](guide/github-settings.md) |
| rqa 설계(이 리포 기준선) | [`../agent-docs/design/`](../agent-docs/design/README.md) (문서 목록·한눈에) |
| 작업 순서·AI-DLC 시작 문구 / 실험 | [`14-delivery-plan.md`](../agent-docs/design/14-delivery-plan.md) / [`17-experiments.md`](../agent-docs/design/17-experiments.md) |
| 번호(`D`·`DN`·`H`·작업 ID)가 무슨 뜻인지 | [`00-conventions.md`](../agent-docs/design/00-conventions.md) |
| 받은 rqa 설계 묶음(원문) | [`inputs/`](inputs/README.md) (리포 정책과 다른 곳 2절, 시작 문구 4절) |
| 수집 대상 목록 | [`../config/`](../config/targets_notes.md) |
| 비밀을 올렸다 | [`SECURITY.md`](../SECURITY.md) |
| 릴리즈마다 바뀐 것 | [`CHANGELOG.md`](../CHANGELOG.md) |
| 지난 안(4인 협업·AI-DLC v1·Kiro) | [`archive/team-plan-aidlc-v1-kiro.md`](../archive/team-plan-aidlc-v1-kiro.md) |
| 정해진 것 찾기 · 그때 왜 그렇게 했나 | [`agent-docs/DECISIONS.md`](../agent-docs/DECISIONS.md)(주제별·작업별 색인), [`archive/`](../archive/README.md) |

## 2. 폴더

```text
aidlc_workshop/
├── README.md · CONTRIBUTING.md · HANDOFF.md · DECISIONS-NEEDED.md · CHANGELOG.md · SECURITY.md   ← 사람용 루트
├── AGENTS.md · CLAUDE.md          ← AI 에이전트 지침 (CLAUDE.md는 AGENTS.md를 import)
├── docs/
│   ├── STRUCTURE.md               ← 이 지도
│   ├── inputs/                    ← 받은 rqa 설계 묶음 (참고 자료, 공개용 판)
│   │   ├── design/  (00~14, 판단 목록, prompts/ P00~P10)
│   │   ├── reference/ · setup/ · golden/v0.1/ · aidlc-v1/ · kickoff/
│   └── guide/                     ← 따라하기: AI-DLC 설치, GitHub 설정, git 명령
├── agent-docs/                    ← 에이전트용: 상태(PROGRESS), 결정(DECISIONS), 지도(INDEX)
│   └── design/                    ← rqa 설계 기준선 (README + 00 규칙 + 01~17, D-018 · D-019)
├── archive/                       ← 끝난·대체된 문서 (고치지 않음)
├── .claude/                       ← AI-DLC 런타임 (공식 릴리스 그대로)                    [설치 뒤]
├── aidlc/spaces/default/          ← memory/(프로젝트 규칙) · intents/(산출물)             [설치 뒤]
├── config/                        ← 수집 대상 247행 · 표본 50행 · 근거
├── <소스 폴더>                    ← 설계 단계에서 정함                                   [Construction 뒤]
├── scripts/                       ← 검사 스크립트 (정책·커밋 메시지·브랜치·Markdown)
├── .githooks/                     ← pre-commit, commit-msg (clone마다 켜기)
├── .vscode/extensions.json        ← 추천 확장 (Claude Code, EditorConfig, markdownlint)
└── .github/                       ← CI, Dependabot, PR 양식
```

## 3. 문서 종류

| 종류 | 어디 | 쓰는 법 |
| --- | --- | --- |
| 사람용 | 루트 `*.md`, `docs/` | 핵심 먼저, 표·짧은 문장, 번호 절차·명령 |
| 에이전트용 | `AGENTS.md`, `agent-docs/` | 표·목록, 근거(파일:행·D-번호) |
| AI-DLC | `.claude/`, `aidlc/` | AI-DLC가 만듦. 사람은 질문·게이트에 답하고 `memory/project.md`만 고침 |
| 기록 | `archive/` | 당시 그대로 |
