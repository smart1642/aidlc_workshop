# GitHub 리포 설정

> 리포: `smart1642/aidlc_workshop` (Public → 무료로 ruleset·Secret scanning·Actions 무제한). 1인이라 리뷰 승인은 요구하지 않는다.
> 한 번만 한다(클라우드 세션은 설정을 바꿀 수 없어 직접). 끝나면 [`HANDOFF.md`](../../HANDOFF.md) H-03 · H-04 · H-05에 체크.

## 1. 브랜치 — 끝남

- 기본 브랜치 `develop`, 머지 뒤 브랜치 자동 삭제 켜짐(H-01 확인).
- 다 쓴 브랜치 정리는 H-05: Code → Branches에서 `main`·`develop`과 진행 중 브랜치만 남긴다.

## 2. 머지 옵션

Settings → General → Pull Requests

- [ ] **Allow merge commits**: 켬 (`develop` → `main`, hotfix 반영)
- [ ] **Allow squash merging**: 켬 — Default commit message: **Pull request title and description**
- [ ] **Allow rebase merging**: **끔** (지금 켜져 있음)
- [ ] **Allow auto-merge**: **켬** (지금 꺼져 있음. CI가 끝나면 자동 머지 예약)
- [ ] **Automatically delete head branches**: 켬 (켜져 있음)

## 3. Ruleset (브랜치 보호)

Settings → Rules → Rulesets → **New branch ruleset**. 두 개를 만든다(지금 없음).

| 항목 | `protect-main` | `protect-develop` |
| --- | --- | --- |
| Enforcement status | Active | Active |
| Target branches | `main` | `develop` |
| Bypass list | 비움 | 비움 |
| Restrict deletions | 켬 | 켬 |
| Block force pushes | 켬 | 켬 |
| Require a pull request before merging | 켬 — Required approvals **0**, Allowed merge methods **Merge** | 끔 (문서·작은 수정은 직접 push, [`CONTRIBUTING.md`](../../CONTRIBUTING.md) 2.3) |
| Require status checks to pass | 켬: `policy`, `pr-rules` (CI가 한 번 돈 뒤 목록에 나타남) | 끔 |

- 필수 체크는 작업이 진행되며 늘린다(H-18): P00 뒤 `build-test`·`py39`(지금 `ci.yml`에 있음, P00 PR에서 한 번 돈 뒤 목록에 나타남) → P01 뒤 `pg` → P07 뒤 `web`. `parse-ci`(Q07)는 경로 조건 워크플로라 넣지 않는다.
- `protect-main`의 필수 체크는 P00 머지 뒤 `policy`, `pr-rules`, `build-test`, `py39` 4개다.

## 4. 보안·Actions

Settings → Code security

- [ ] **Private vulnerability reporting**: Enable
- [ ] **Dependency graph** · **Dependabot alerts** · **Dependabot security updates**: Enable
- [x] **Secret scanning** · **Push protection**: Enabled (확인됨)

Settings → Actions → General

- [ ] Actions permissions: **Allow all actions and reusable workflows** (Action은 SHA로 고정돼 있음)
- [ ] Workflow permissions: **Read repository contents**

- 2차 Q17에서 OIDC 배포·평가 역할과 승인 환경을 더한다(H-48). 장기 키는 넣지 않는다.

## 5. 확인

- [ ] `main`에 직접 push → 거절됨
- [ ] 잘못된 브랜치 이름(`test123`)으로 PR → `pr-rules` 실패
- [ ] 형식이 틀린 PR 제목(`작업함`) → `pr-rules` 실패, 제목을 고치면 다시 돌아 초록
