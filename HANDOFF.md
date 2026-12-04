# HANDOFF — 내가 직접 확인·설정할 것

> 매번 보는 문서 2개 중 하나: 이 문서(**확인할 것**) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)(**정할 것**).
> 모양: `- [ ] **이름** — 할 일 → ✔ 이렇게 되면 체크`. 표기: `[x]` 확인됨 · `[~]` 일부만 · `[ ]` 아직. 끝나면 `[x]` 또는 지움.

## 1. 리포 시작 (순서대로)

- [~] **① 기본 브랜치 `develop`** — `develop`은 에이전트가 만듦(`main`과 같은 커밋에서). 남은 것: Settings → General → Default branch → `develop` (클라우드 세션은 리포 설정을 못 바꿈) → ✔ 리포 첫 화면이 `develop`
- [x] **② 이 설정을 `develop`에 반영** — 에이전트가 PR → Squash 머지 (결과는 PR 링크·`agent-docs/PROGRESS.md`)
- [ ] **③ 머지 옵션·ruleset** (클라우드 세션은 설정 변경이 막혀 직접) — [GitHub 설정 2·3절](docs/guide/github-settings.md#2-머지-옵션) → ✔ [5절 확인](docs/guide/github-settings.md#5-확인) 3줄 모두 예상대로
- [ ] **④ 보안 설정** — [GitHub 설정 4절](docs/guide/github-settings.md#4-보안actions) → ✔ Dependabot alerts·security updates·Private vulnerability reporting Enabled (Secret scanning·Push protection은 이미 Enabled 확인)
- [ ] **⑤ 옛 초안 브랜치 삭제** — `claude/gallant-allen-profey`는 [`archive/team-plan-aidlc-v1-kiro.md`](archive/team-plan-aidlc-v1-kiro.md)에 정리함(클라우드 세션은 삭제가 막힘) → GitHub → Branches → 휴지통 → ✔ 목록에서 사라짐

## 2. 내 PC 준비

- [ ] **⑥ 훅 켜기(clone마다)** — [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번) → ✔ `git config core.hooksPath` = `.githooks`, `git commit -m "test"`가 형식 오류로 막힘
- [x] **⑦ AI-DLC 2.11.3 설치** — 에이전트가 클라우드에서 설치·커밋(체크섬 OK, `--doctor` 0 problems). 내 PC에는 bun만 있으면 됨(`bun --version`)
- [ ] **⑧ VS Code에서 처음 켜기** — [AI-DLC 설치 4절](docs/guide/aidlc-setup.md#4-vs-code에서-처음-켜기) → ✔ 훅 승인·재시작 뒤 `/aidlc --doctor` 오류 0
- [ ] **⑨ 설계 문서 넣기** — 받은 문서를 `docs/inputs/design/`에 넣고 [`docs/inputs/README.md`](docs/inputs/README.md) 표에 한 줄 → ✔ 회사 내부 정보 없음, `check-policy: OK`
