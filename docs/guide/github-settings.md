# GitHub 리포 설정 (리드)

> 리포: `smart1642/aidlc_workshop` (Public → 무료로 ruleset·Secret scanning·Actions 무제한).
> 한 번만 한다. 끝나면 [`HANDOFF.md`](../../HANDOFF.md) 1절에 체크.

## 1. 브랜치

```bash
git fetch origin
git push origin origin/main:refs/heads/develop
```

- [ ] Settings → General → **Default branch** → `develop` (PR 기본 대상이 develop이 됨)
- [ ] 세션 브랜치 `claude/happy-heisenberg-q12eot` → `develop` PR을 만들어 Squash 머지(리포 방침 반영)

## 2. 협업자

- [ ] Settings → Collaborators → 팀원 3명 초대, 권한 **Write**
- [ ] `.github/CODEOWNERS`의 `@smart1642`가 리드 계정인지 확인(다르면 PR로 수정)

## 3. 머지 옵션

Settings → General → Pull Requests

- [ ] **Allow merge commits**: 켬 (`develop` → `main`, hotfix 반영)
- [ ] **Allow squash merging**: 켬 — Default commit message: **Pull request title and description**
- [ ] **Allow rebase merging**: 끔
- [ ] **Always suggest updating pull request branches**: 켬
- [ ] **Allow auto-merge**: 켬 (승인·CI가 끝나면 자동 머지 예약)
- [ ] **Automatically delete head branches**: 켬

## 4. Ruleset (브랜치 보호)

Settings → Rules → Rulesets → **New branch ruleset**. 두 개를 만든다. (옛 "Branch protection rules" 대신 ruleset을 쓴다)

| 항목 | `protect-develop` | `protect-main` |
| --- | --- | --- |
| Enforcement status | Active | Active |
| Target branches | `develop` | `main` (Include default branch는 체크하지 않음) |
| Bypass list | Repository admin — **For pull requests only** | 같음 |
| Restrict deletions | 켬 | 켬 |
| Block force pushes | 켬 | 켬 |
| Require a pull request before merging | 켬 | 켬 |
| └ Required approvals | 1 | 1 |
| └ Dismiss stale approvals when new commits are pushed | 켬 | 켬 |
| └ Require review from Code Owners | 켬 | 켬 |
| └ Require conversation resolution | 켬 | 켬 |
| └ Allowed merge methods | **Squash, Merge** | **Merge** |
| Require status checks to pass | 켬: `policy`, `pr-rules` (CI가 한 번 돈 뒤 목록에 나타남) | 같음 |

- Bypass "For pull requests only": 리드도 직접 push는 못 하고, 본인 PR만 팀원 리뷰 뒤 승인 없이 머지할 수 있다(본인 PR은 본인이 승인할 수 없어서).

## 5. 보안·Actions

Settings → Code security

- [ ] **Private vulnerability reporting**: Enable ([`SECURITY.md`](../../SECURITY.md) 1절)
- [ ] **Dependency graph**·**Dependabot alerts**·**Dependabot security updates**: Enable
- [ ] **Secret scanning**·**Push protection**: Enable (비밀이 든 push를 GitHub이 막음)

Settings → Actions → General

- [ ] Actions permissions: **Allow all actions and reusable workflows** (Action은 SHA로 고정돼 있음)
- [ ] Workflow permissions: **Read repository contents** (기본 읽기 전용)

## 6. 확인

- [ ] 팀원 계정으로 `develop`에 직접 push → 거절됨
- [ ] 리드 승인 없이 PR 머지 버튼이 막힘
- [ ] 잘못된 브랜치 이름(`test123`)으로 PR → `pr-rules` 실패
- [ ] 형식이 틀린 PR 제목(`작업함`) → `pr-rules` 실패, 제목을 고치면 다시 돌아 초록

## 7. 라벨

`gh` CLI가 로그인된 PC에서 한 번(`--force`는 있으면 갱신).

```bash
R=smart1642/aidlc_workshop
gh label create "type: task"             -R $R --color 1D76DB --description "작업 (Issue 양식)" --force
gh label create "type: bug"              -R $R --color D73A4A --description "버그 (Issue 양식)" --force
gh label create "phase: inception"       -R $R --color 5319E7 --description "AI-DLC Inception" --force
gh label create "phase: construction"    -R $R --color 0E8A16 --description "AI-DLC Construction" --force
gh label create "phase: build-test"      -R $R --color FBCA04 --description "AI-DLC Build and Test" --force
gh label create "status: blocked"        -R $R --color B60205 --description "다른 일·결정 대기" --force
gh label create "status: needs-decision" -R $R --color E99695 --description "DECISIONS-NEEDED.md에 올림" --force
```

- Unit이 정해지면 `unit: <이름>` 라벨을 Unit마다 추가([`docs/team/units.md`](../team/units.md)).
