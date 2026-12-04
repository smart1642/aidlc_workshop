# HANDOFF — 내가 직접 확인·설정할 것

> 매번 보는 문서 2개 중 하나: 이 문서(**확인할 것**) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)(**정할 것**).
> 모양: `- [ ] **이름** — 할 일 → ✔ 이렇게 되면 체크`. 표기: `[x]` 확인됨 · `[~]` 일부만 · `[ ]` 아직. 끝나면 `[x]` 또는 지움.

## 1. 리포 시작 (순서대로)

- [ ] **① `develop` 만들기** — [GitHub 설정 1절](docs/guide/github-settings.md#1-브랜치) → ✔ `git ls-remote origin develop`에 한 줄, Settings 기본 브랜치 `develop`
- [ ] **② 이 설정을 `develop`에 반영** — 세션 브랜치 `claude/happy-heisenberg-q12eot` → `develop` PR, Squash → ✔ CI `policy`·`pr-rules` 초록(첫 CI 실행), `develop`에 `CONTRIBUTING.md`
- [ ] **③ 머지 옵션·ruleset** — [GitHub 설정 2·3절](docs/guide/github-settings.md#2-머지-옵션) → ✔ [5절 확인](docs/guide/github-settings.md#5-확인) 3줄 모두 예상대로
- [ ] **④ 보안 설정** — [GitHub 설정 4절](docs/guide/github-settings.md#4-보안actions) → ✔ Secret scanning·Push protection·Dependabot alerts가 Enabled
- [ ] **⑤ 옛 초안 브랜치 정리** — `claude/gallant-allen-profey`(4인 협업 초안, 문서만)는 [`archive/team-plan-aidlc-v1-kiro.md`](archive/team-plan-aidlc-v1-kiro.md)에 정리함 → ✔ 확인 뒤 GitHub Branches에서 삭제

## 2. 내 PC 준비

- [ ] **⑥ 훅 켜기(clone마다)** — [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번) → ✔ `git config core.hooksPath` = `.githooks`, `git commit -m "test"`가 형식 오류로 막힘
- [ ] **⑦ AI-DLC 2.11.3 설치** — [AI-DLC 설치 3절](docs/guide/aidlc-setup.md#3-설치-절차) → ✔ 체크섬 `OK`, `--doctor` `0 problems`, `check-policy: OK`, `git diff .gitignore`에 AI-DLC 블록만 추가됨
- [ ] **⑧ VS Code에서 처음 켜기** — [AI-DLC 설치 4절](docs/guide/aidlc-setup.md#4-vs-code에서-처음-켜기) → ✔ 훅 승인·재시작 뒤 `/aidlc --doctor` 오류 0
- [ ] **⑨ 설계 문서 넣기** — 받은 문서를 `docs/inputs/design/`에 넣고 [`docs/inputs/README.md`](docs/inputs/README.md) 표에 한 줄 → ✔ 회사 내부 정보 없음, `check-policy: OK`
