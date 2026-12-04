# GitHub 리포 설정

> 리포: `smart1642/aidlc_workshop` (Public → 무료로 ruleset·Secret scanning·Actions 무제한). 1인 기준이라 리뷰 승인은 요구하지 않는다.
> 한 번만 한다. 끝나면 [`HANDOFF.md`](../../HANDOFF.md) 1절에 체크.

## 1. 브랜치

```bash
git fetch origin
git push origin origin/main:refs/heads/develop
```

- [ ] Settings → General → **Default branch** → `develop`
- [ ] 세션 브랜치 `claude/happy-heisenberg-q12eot` → `develop` PR을 만들어 Squash 머지(이 방침 반영)

## 2. 머지 옵션

Settings → General → Pull Requests

- [ ] **Allow merge commits**: 켬 (`develop` → `main`, hotfix 반영)
- [ ] **Allow squash merging**: 켬 — Default commit message: **Pull request title and description**
- [ ] **Allow rebase merging**: 끔
- [ ] **Allow auto-merge**: 켬 (CI가 끝나면 자동 머지 예약)
- [ ] **Automatically delete head branches**: 켬

## 3. Ruleset (브랜치 보호)

Settings → Rules → Rulesets → **New branch ruleset**. 두 개를 만든다.

| 항목 | `protect-main` | `protect-develop` |
| --- | --- | --- |
| Enforcement status | Active | Active |
| Target branches | `main` | `develop` |
| Bypass list | 비움 | 비움 |
| Restrict deletions | 켬 | 켬 |
| Block force pushes | 켬 | 켬 |
| Require a pull request before merging | 켬 — Required approvals **0**, Allowed merge methods **Merge** | 끔 (문서·작은 수정 직접 push, [`CONTRIBUTING.md`](../../CONTRIBUTING.md) 2.3) |
| Require status checks to pass | 켬: `policy`, `pr-rules` (CI가 한 번 돈 뒤 목록에 나타남). 잡이 늘면 더한다: `build-test`·`py39`(P00 뒤) · `pg`(P01 뒤) · `web`(P07 뒤) — `HANDOFF.md` H-18 | 끔 |

## 4. 보안·Actions

Settings → Code security

- [ ] **Private vulnerability reporting**: Enable
- [ ] **Dependency graph**·**Dependabot alerts**·**Dependabot security updates**: Enable
- [ ] **Secret scanning**·**Push protection**: Enable (비밀이 든 push를 GitHub이 막음)

Settings → Actions → General

- [ ] Actions permissions: **Allow all actions and reusable workflows** (Action은 SHA로 고정돼 있음)
- [ ] Workflow permissions: **Read repository contents**

## 5. 확인

- [ ] `main`에 직접 push → 거절됨
- [ ] 잘못된 브랜치 이름(`test123`)으로 PR → `pr-rules` 실패
- [ ] 형식이 틀린 PR 제목(`작업함`) → `pr-rules` 실패, 제목을 고치면 다시 돌아 초록
