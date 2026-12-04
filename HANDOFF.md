# HANDOFF — 내가 직접 확인·설정할 것

> 매번 보는 문서 2개 중 하나: 이 문서(**확인할 것**) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)(**정할 것**).
> 모양: `- [ ] **이름** — 할 일 → ✔ 이렇게 되면 체크`. 표기: `[x]` 확인됨 · `[~]` 일부만 · `[ ]` 아직. 끝나면 `[x]` 또는 지움.

## 1. 리포 시작 (리드, 순서대로)

- [ ] **① `develop` 만들기** — [GitHub 설정 1절](docs/guide/github-settings.md#1-브랜치) → ✔ `git ls-remote origin develop`에 한 줄, Settings 기본 브랜치 `develop`
- [ ] **② 이 설정을 `develop`에 반영** — 세션 브랜치 `claude/happy-heisenberg-q12eot` → `develop` PR, **Squash** → ✔ CI `policy`·`pr-rules` 초록, `develop`에 `CONTRIBUTING.md`가 보임
- [ ] **③ 머지 옵션·ruleset** — [GitHub 설정 3·4절](docs/guide/github-settings.md#3-머지-옵션) → ✔ [6절 확인](docs/guide/github-settings.md#6-확인) 4줄 모두 예상대로
- [ ] **④ 보안 설정** — [GitHub 설정 5절](docs/guide/github-settings.md#5-보안actions) → ✔ Secret scanning·Push protection·Dependabot alerts가 Enabled
- [ ] **⑤ 라벨** — [GitHub 설정 7절](docs/guide/github-settings.md#7-라벨) 명령 1회 → ✔ Issues → Labels에 `type:`·`phase:`·`status:` 라벨
- [ ] **⑥ 팀원 초대** — [GitHub 설정 2절](docs/guide/github-settings.md#2-협업자) → ✔ 3명 Write 권한, 초대 수락
- [ ] **⑦ 옛 초안 브랜치 정리** — `claude/gallant-allen-profey`(이전 세션 초안, 문서만)의 내용은 이번 설정에 모두 옮김([`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md) D-001) → ✔ 확인 뒤 GitHub Branches에서 삭제

## 2. 팀 준비

- [ ] **⑧ 훅 켜기(전원, clone마다)** — [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번) → ✔ `git config core.hooksPath` = `.githooks`, `git commit -m "test"`가 형식 오류로 막힘
- [ ] **⑨ AI-DLC 규칙 적용(리드)** — [AI-DLC 적용 3절](docs/guide/aidlc-setup.md#3-적용-절차-리드) → ✔ Kiro Steering 목록에 `core-workflow`, `.kiro/aws-aidlc-rule-details/extensions/` 없음
- [ ] **⑩ 공통 입력 작성(전원)** — [`docs/inputs/vision.md`](docs/inputs/vision.md)·[`technical-environment.md`](docs/inputs/technical-environment.md) 채우고, 받은 설계 문서를 `docs/inputs/`에 넣음 → ✔ `develop`에 반영, "(작성)" 칸 없음
