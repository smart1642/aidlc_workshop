# 작업 규칙 (CONTRIBUTING)

> 1인 개인 프로젝트(동률) + AI 에이전트(Claude Code) 기준. **브랜치·커밋·PR·머지·릴리즈 규칙의 원천**. 다른 문서는 여기를 가리키기만 한다.
> 기계가 검사하는 것: 커밋 메시지(`commit-msg` 훅), 비밀·금지 파일(`pre-commit` 훅), 브랜치 이름·PR 대상·PR 제목·문서 형식(CI). 훅 켜기는 [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번).

## 0. 한눈에

| 항목 | 규칙 |
| --- | --- |
| 상시 브랜치 | `main`(릴리즈) · `develop`(통합, 기본 브랜치) |
| 작업 | 기능·여러 파일 → 작업 브랜치 → PR → `develop`. 문서만·작은 수정 → `develop` 직접 push 가능 |
| 작업 흐름 | PR 하나 = 작업 카드 하나 이상(D-111). 계획 승인 → 구현 지시 → PR → 머지 지시([`AGENTS.md`](AGENTS.md) 6절, D-106). AI-DLC는 쓰지 않는다(b 리포 `rqa-aidlc`, D-105) |
| 커밋 | Conventional Commits, 요약은 **한글** — `feat(p02-collect): 수집 Lambda 추가` |
| 머지 | 전부 **Merge commit**(작업 브랜치 → `develop`, `develop` → `main`). 커밋은 자잘하게, PR은 카드 하나 이상 묶어서(D-111) |
| 버전 | SemVer 태그 `vX.Y.Z`, `CHANGELOG.md` |

## 1. 브랜치

### 1.1 상시 브랜치

| 브랜치 | 용도 | 직접 push |
| --- | --- | --- |
| `main` | 릴리즈. 머지 하나 = 릴리즈 하나, 태그 `vX.Y.Z`. CI/CD(`cd.yml`) 배포는 여기서만. 사람의 로컬 확인 배포는 `develop`에서도 한다(D-102) | 금지(PR만) |
| `develop` | 개발 통합. GitHub 기본 브랜치. 항상 CI 통과 상태 | 문서만·작은 수정만(2.3) |

### 1.2 작업 브랜치

이름은 `<종류>/<이름>`, **영문 소문자·숫자·`-`·`.`**. 한 브랜치 = 한 가지 일, 짧게. 머지 뒤 원격에서 자동 삭제.

| 종류 | 용도 | 따는 곳 → PR 대상 | 예 |
| --- | --- | --- | --- |
| `feat/` | 기능(rqa 작업 단위) | develop → develop | `feat/p02-collect` |
| `fix/` | 버그 수정 | develop → develop | `fix/login-timeout` |
| `design/` | 기능 변화 없는 화면·디자인(PR에 "기능 변화 없음") | develop → develop | `design/list-layout` |
| `refactor/` · `test/` | 동작 변화 없는 코드 개선 · 테스트만 | develop → develop | `refactor/order-repo` |
| `cr/` | 정해진 요구사항의 변경 요청 | develop → develop | `cr/cr-001-export-csv` |
| `adopt/` | 외부 자료·샘플 반영(출처는 PR 본문) | develop → develop | `adopt/aws-sample-auth` |
| `docs/` · `chore/` | 문서만 · 설정·CI·의존성·릴리즈 준비 | develop → develop | `chore/deps-bump` |
| `hotfix/` | `main` 긴급 수정 | main → main, 이어서 `main` → `develop` PR | `hotfix/api-500` |

- rqa 작업 단위의 브랜치는 이름 앞에 작업 ID를 붙인다: `feat/p02-collect` · `feat/q10-graph-tbox`. 커밋 scope는 `/` 뒤와 같게(`p02-collect`) (D-020).
- 클라우드 세션이 정해 주는 `claude/…`, Dependabot의 `dependabot/…`는 이름 그대로(대상 `develop`). 종류는 PR 제목 접두사로.
- `main`으로 PR할 수 있는 것: `develop`(릴리즈), `hotfix/…`.
- 여러 날·여러 대화에 걸치는 일은 같은 브랜치에서 잇는다.

## 2. 커밋·push

### 2.1 형식 ([Conventional Commits](https://www.conventionalcommits.org/ko/v1.0.0/))

```text
<type>(<scope>): <요약>

<본문 — 선택. 무엇을·왜>

<꼬리 — 선택. Refs: #12 / BREAKING CHANGE: … / Co-Authored-By: …>
```

- 요약: **한글**, 50자 안팎, 마침표 없음. Dependabot·GitHub가 만든 제목은 그대로.
- `scope`(선택): 작업 라벨(브랜치 `/` 뒤, 예 `p02-collect`) 또는 영역 — `ci`, `deps`, `design`.
- 호환이 깨지는 변경: `type!:` 또는 꼬리에 `BREAKING CHANGE:`.

| type | 용도 |
| --- | --- |
| `feat` · `fix` | 기능 추가 · 버그 수정 |
| `docs` · `design` | 그 밖의 문서 · 기능 변화 없는 화면 |
| `refactor` · `perf` · `test` | 동작 변화 없는 개선 · 성능 · 테스트 |
| `build` · `ci` · `chore` | 빌드·의존성 · CI · 기타 설정 |
| `revert` · `release` | 되돌리기 · 릴리즈 PR(`release: v0.1.0`) |

```text
feat(p02-collect): 수집 Lambda와 판정 추가
test(p02-collect): 판정 경계 테스트 추가
chore(deps): Actions 버전 올림
```

### 2.2 커밋 단위

- **자잘하게**: 한 커밋에 한 가지(모듈 하나 + 그 테스트, 설정 하나, 문서 하나). 각 커밋에서 테스트가 깨지지 않게(D-111).
- 이미 push한 커밋 제목은 고치지 않는다.
- AI 에이전트 커밋은 꼬리에 세션이 정한 `Co-Authored-By` 줄.

### 2.3 `develop` 직접 push

| 되는 것 | 안 되는 것(PR로) |
| --- | --- |
| 문서만 바뀐 변경, 한 가지 일의 작은 수정(`fix`·`chore` 성격) | 기능 구현(작업 카드), 여러 파일에 걸친 코드 변경 |

1. 세션·작업 브랜치에서 커밋
2. `git fetch origin develop && git merge origin/develop`
3. `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` (P00 뒤에는 `make check` 하나로)
4. `git push origin HEAD:develop` (작업 브랜치에도 push)

- force push 금지(모든 공유 브랜치). 거절되면 멈추고 원인부터 본다.

## 3. PR

- 올리기 전: `git fetch origin && git merge origin/develop` → 로컬 검사(2.3의 3번).
- 제목 = 커밋 형식(CI `pr-rules`가 검사, Merge commit 메시지 제목이 됨). 본문은 템플릿 칸만.
- 리뷰어가 없으므로 **스스로 볼 것**: diff 전체를 한 번 읽기, 범위 밖 파일 없음, AI가 만든 코드의 비밀·외부 호출.
- 머지 조건: CI 초록. 리뷰 승인은 요구하지 않는다.

## 4. 머지

| From → To | 방식 | 이유 |
| --- | --- | --- |
| 작업 브랜치 → `develop` | **Merge commit** | 작은 커밋을 `develop`에 남겨 중간으로 되돌리기 쉽게(D-111) |
| `develop` → `main` | **Merge commit** | Squash하면 두 브랜치 기록이 갈라져 다음 릴리즈 때 충돌 |
| `hotfix/…` → `main`, `main` → `develop` | **Merge commit** | 같음 |

- ruleset이 `main`은 Merge commit만 허용([GitHub 설정](docs/guide/github-settings.md) 3절). `develop`도 Merge commit.

## 5. 버전·릴리즈

[SemVer](https://semver.org/lang/ko/). 첫 배포 전은 `0.x`.

| 자리 | 올리는 경우 |
| --- | --- |
| MAJOR | 호환이 깨지는 변경(API·데이터 형식·설정) — `1.0.0`부터 |
| MINOR | 기능 추가(`feat`·`cr`·`adopt`가 든 릴리즈) |
| PATCH | `fix`·`hotfix`·`design`·`docs`만 든 릴리즈 |

- 작업 브랜치는 버전을 올리지 않고 `CHANGELOG.md` "미배포"에 한 줄(Added·Changed·Fixed·Removed + 결정 번호).
- 릴리즈: ① `chore/release-vX.Y.Z` — "미배포" → `## [X.Y.Z] - YYYY-MM-DD`(P00 뒤에는 매니페스트 버전도) → `develop` ② `develop` → `main` PR `release: vX.Y.Z`, Merge commit ③ `main` 머지 커밋에 태그 `vX.Y.Z` push → GitHub Release(자동 노트).
- 태그는 옮기거나 지우지 않는다(잘못 낸 릴리즈는 다음 PATCH). 사전 배포는 `X.Y.Z-rc.N`.

## 6. 비밀·공개 리포

이 리포는 **Public**이다.

- `.env`·API 키·AWS 키·토큰 커밋 금지(`.env.example`만). 키는 각자 PC의 환경·자격 증명 저장소에만.
- 회사 내부 정보(사내 시스템명·URL·계정·실데이터)를 코드·문서·커밋에 넣지 않는다. 예시 데이터는 모두 가짜.
- 사고가 나면 [`SECURITY.md`](SECURITY.md).

## 7. CI

`.github/workflows/ci.yml` — `develop`·`main` 대상 PR, `develop` push, 수동 실행. 공개 리포라 Actions 분 제한이 없다.

| Job | 내용 |
| --- | --- |
| `policy` | `scripts/check-policy.sh`(비밀·`.env`·AWS 계정 ID·Action SHA 고정) + gitleaks(전체 git 기록, v8.30.1 — 버전은 손으로 올림) + Markdown 검사 |
| `pr-rules` | 브랜치 이름·PR 대상, PR 제목 (PR만) |
| `build-test` | `make sync` → `make check`(lint·typecheck·test·contracts·synth·check-policy·lint-md) → `make audit`(`pip-audit`·라이선스). uv 0.11.32 고정 (P00, D-025 · D-109) |
| `py39` | `make test-py39`: `rqa_common` 휠을 Python 3.9 venv에 넣고 `py39` 마커 테스트 (P00) |
| 뒤에 더할 잡 | `pg`(P01) · `web`(P07). 새 잡을 필수 체크에 넣는 것은 사람(H-18) |
| 다른 워크플로 | `parse-ci.yml`(Q07, 경로 조건이라 필수 체크 아님) · `eval.yml`·`cd.yml`(Q17, **수동 실행만**, OIDC 역할, 머지 자동 배포 없음) (D-088) |

- Action은 전체 커밋 SHA로 고정(`uses: owner/action@<40자> # vN`), 권한은 `contents: read`만. Dependabot이 SHA를 올린다.
- `develop` CI가 빨가면 다른 일보다 먼저 `fix/`로 고친다.
