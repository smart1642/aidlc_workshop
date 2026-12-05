# git 명령 모음

> 규칙은 [`CONTRIBUTING.md`](../../CONTRIBUTING.md). 여기는 따라 치는 명령만.

## 0. 처음 한 번

```bash
git clone https://github.com/smart1642/aidlc_workshop.git
cd aidlc_workshop
git config core.hooksPath .githooks     # 커밋 전 검사·커밋 메시지 형식 훅
git config pull.rebase false            # pull은 merge (기록을 다시 쓰지 않음)
```

- Node(`.nvmrc` 버전, 지금 24.22.2)가 있으면 `bash scripts/lint-md.sh`로 문서 검사를 로컬에서 할 수 있다. 없으면 CI가 대신 본다.
- Windows는 Git Bash에서 실행(훅이 bash 스크립트).
- 정상 신호: `git commit -m "test"` → `commit-msg: FAIL` 로 막힘.

## 1. 작업 시작

```bash
git switch develop && git pull
git switch -c feat/p00-kickoff          # <종류>/<작업 ID>-<이름> (CONTRIBUTING.md 1.2), 작업 하나당 하나
```

## 2. 커밋·push

```bash
git add <파일>
git commit -m "aidlc(p00-kickoff): requirements 승인"
git push -u origin HEAD                 # 처음 한 번, 그다음은 git push
```

## 3. PR 전에 develop 따라잡기

```bash
git fetch origin
git merge origin/develop                # 충돌 나면 해결 → git add → git commit
git diff --stat origin/develop          # 범위 밖 파일이 없는지
bash scripts/check-policy.sh            # P00 뒤에는 make check 하나로
bash scripts/lint-md.sh
```

- PR은 GitHub 화면에서(대상 `develop`, 제목은 커밋 형식). 아직이면 **Draft**.

## 4. 머지 뒤 정리

```bash
git switch develop && git pull
git branch -d feat/p00-kickoff          # 원격은 자동 삭제됨
git fetch --prune
```

## 5. develop에 직접 push (문서만·작은 수정)

```bash
git fetch origin develop && git merge origin/develop
bash scripts/check-policy.sh && bash scripts/lint-md.sh
git push origin HEAD:develop
```

- 기능·AI-DLC 작업은 PR로([`CONTRIBUTING.md`](../../CONTRIBUTING.md) 2.3). P00 뒤에는 두 검사 대신 `make check` 하나.

## 6. 릴리즈

```bash
git switch develop && git pull
git switch -c chore/release-v0.1.0      # CHANGELOG "미배포" → "## [0.1.0] - 날짜"
git commit -am "chore: v0.1.0 릴리즈 준비"
git push -u origin HEAD                 # → develop PR, Squash
```

1. GitHub에서 `develop` → `main` PR, 제목 `release: v0.1.0`, **Merge commit**
2. 태그:

   ```bash
   git switch main && git pull
   git tag -a v0.1.0 -m "v0.1.0"
   git push origin v0.1.0
   ```

3. GitHub Releases → 태그 선택 → Generate release notes

## 7. hotfix

```bash
git switch main && git pull
git switch -c hotfix/api-500
# 수정 → 커밋 → push → main PR (Merge commit) → PATCH 태그
```

- 그다음 `main` → `develop` PR(Merge commit)로 반영.

## 8. 실수했을 때

| 상황 | 명령 |
| --- | --- |
| 마지막 커밋 메시지만 고치기(아직 push 전) | `git commit --amend` |
| 커밋을 develop이 아니라 다른 브랜치에 해야 했음(push 전) | `git switch -c <새 브랜치>` → 원래 브랜치에서 `git reset --hard origin/<원래 브랜치>` |
| 이미 push한 커밋 되돌리기 | `git revert <커밋>` (기록을 다시 쓰지 않음) |
| 비밀을 커밋함 | [`SECURITY.md`](../../SECURITY.md) 2절 — **키 폐기가 먼저** |
