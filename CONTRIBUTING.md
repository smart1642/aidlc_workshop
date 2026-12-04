# 협업 규칙 (CONTRIBUTING)

> 사람·AI 에이전트 모두 따르는 **브랜치·커밋·PR·머지·릴리즈 규칙의 원천**. 다른 문서는 여기를 가리키기만 한다.
> 기계가 검사하는 것: 커밋 메시지(`commit-msg` 훅), 비밀·금지 파일(`pre-commit` 훅), 브랜치 이름·PR 대상·PR 제목·문서 형식(CI). 훅 켜기는 [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번).

## 0. 한눈에

| 항목 | 규칙 |
| --- | --- |
| 상시 브랜치 | `main`(릴리즈·배포) · `develop`(통합, 기본 브랜치). 둘 다 **직접 push 금지**, PR만 |
| 작업 브랜치 | `develop`에서 따서 `develop`으로 PR. `hotfix/`만 `main` |
| 커밋 | Conventional Commits, 요약은 **한글** — `feat(order): 주문 생성 API 추가` |
| PR 제목 | 커밋 형식과 같다(Squash 때 그대로 `develop` 커밋이 됨) |
| 머지 | 작업 브랜치 → `develop` **Squash** · `develop` → `main` **Merge commit** |
| 승인 | 리드(동률) 승인 필수(CODEOWNERS). 리드 본인 PR은 팀원 1명 리뷰 뒤 리드가 머지 |
| 버전 | SemVer 태그 `vX.Y.Z`, `CHANGELOG.md` |

## 1. 브랜치

### 1.1 상시 브랜치

| 브랜치 | 용도 | 직접 push |
| --- | --- | --- |
| `main` | 릴리즈. 머지 하나 = 릴리즈 하나, 태그 `vX.Y.Z`. AWS 배포는 여기서만 | 금지 |
| `develop` | 통합. GitHub 기본 브랜치. 항상 CI 통과 상태 | 금지 |

### 1.2 작업 브랜치

이름은 `<종류>/<이름>`, **영문 소문자·숫자·`-`·`.`**(kebab-case). 한 브랜치 = 한 가지 일, 짧게. 머지 뒤 자동 삭제.

| 종류 | 용도 | 따는 곳 → PR 대상 | 예 |
| --- | --- | --- | --- |
| `inception/` | 개인 Inception(`inception/<이름>`), 통합(`inception/merge`) | develop → develop | `inception/dongryul` |
| `feat/` | Unit Construction(`feat/<unit>`), Unit 밖 기능 | develop → develop | `feat/order-service` |
| `fix/` | 버그 수정 | develop → develop | `fix/login-timeout` |
| `design/` | 기능 변화 없는 화면·디자인 | develop → develop | `design/order-list-layout` |
| `refactor/` · `test/` | 동작 변화 없는 코드 개선 · 테스트만 | develop → develop | `refactor/order-repo` |
| `cr/` | 확정된 요구사항의 변경 요청(CR) | develop → develop | `cr/cr-001-export-csv` |
| `adopt/` | 외부 자료·샘플 반영(출처는 PR 본문) | develop → develop | `adopt/aws-sample-auth` |
| `docs/` · `chore/` | 문서만 · 설정·CI·의존성·릴리즈 준비 | develop → develop | `chore/release-v0.1.0` |
| `hotfix/` | 배포 뒤 긴급 수정 | main → main, 이어서 `main` → `develop` PR | `hotfix/api-500` |

- 예외: 클라우드 AI 세션이 정해 주는 `claude/…`, Dependabot의 `dependabot/…`는 이름 그대로(대상 `develop`). 종류는 PR 제목 접두사로 드러낸다.
- `main`으로 PR할 수 있는 것: `develop`(릴리즈), `hotfix/…`. `develop`으로는 위 표의 브랜치와 `main`(hotfix 반영)만.
- 여러 날 걸리는 일은 같은 브랜치에서 잇고, 하루 끝에는 push 해 둔다(유실 방지).

## 2. 커밋

### 2.1 형식 ([Conventional Commits](https://www.conventionalcommits.org/ko/v1.0.0/))

```text
<type>(<scope>): <요약>

<본문 — 선택. 무엇을·왜. 72자 줄바꿈>

<꼬리 — 선택. Refs: #12 / BREAKING CHANGE: … / Co-Authored-By: …>
```

- 요약: **한글**, 50자 안팎, 마침표 없음, "~함/~추가" 같은 짧은 말. Dependabot·GitHub가 만든 제목은 그대로.
- `scope`(선택): Unit 이름 또는 영역 — `order-service`, `inception`, `ci`, `deps`.
- 호환이 깨지는 변경: `type!:` 또는 꼬리에 `BREAKING CHANGE:`.

| type | 용도 |
| --- | --- |
| `feat` | 기능 추가 |
| `fix` | 버그 수정 |
| `aidlc` | `aidlc-docs/`·`proposals/` 산출물(AI-DLC 단계 진행·승인) |
| `docs` | 그 밖의 문서 |
| `design` | 기능 변화 없는 화면·디자인 |
| `refactor` · `perf` · `test` | 동작 변화 없는 개선 · 성능 · 테스트 |
| `build` · `ci` · `chore` | 빌드·의존성 · CI · 기타 설정 |
| `revert` · `release` | 되돌리기 · 릴리즈 PR(`release: v0.1.0`) |

```text
aidlc(inception): requirements analysis 승인
aidlc(order-service): functional design 승인
feat(order-service): 주문 생성 API 구현
chore(deps): esbuild 0.25 반영
```

### 2.2 커밋 단위

- **AI-DLC 단계 하나를 승인할 때마다 1커밋**(산출물 + 그 단계 코드).
- 한 커밋에 한 가지. 여러 Unit을 섞지 않는다.
- 이미 push한 커밋 제목은 고치지 않는다(공유 브랜치 기록을 바꾸지 않음).
- AI 에이전트 커밋은 꼬리에 세션이 정한 `Co-Authored-By` 줄.

## 3. Push

- `main`·`develop` 직접 push 금지(ruleset이 막음). 공유 브랜치 force push 금지.
- 내 작업 브랜치에서만 `git push --force-with-lease` 허용(`--force` 금지). PR 리뷰가 시작된 뒤에는 쓰지 않는다.
- 비밀은 push 전에 훅이 막는다. 그래도 올라갔으면 [`SECURITY.md`](SECURITY.md) 2절.

## 4. PR

### 4.1 올리기 전

1. 최신 `develop` 반영: `git fetch origin && git merge origin/develop` (rebase 대신 merge — 공용 AI-DLC 파일 자동 병합 때문, [팀 진행 절차 5절](docs/team/aidlc-team-workflow.md#5-공용-파일-충돌-처리))
2. 충돌은 로컬에서 해결
3. 내 Unit·주제 밖 파일이 바뀌지 않았는지 `git diff --stat origin/develop`
4. 로컬 검사: `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` (스택이 정해지면 빌드·테스트 명령 추가)

### 4.2 규칙

- 제목 = 커밋 형식(CI `pr-rules`가 검사). 본문은 템플릿 칸만 채운다.
- 작게: 1 PR = 1 Unit 단계 묶음 또는 1 주제. 400줄을 넘기면 나눌 수 있는지 먼저 본다(AI-DLC 산출물 제외).
- 관련 Issue가 있으면 본문에 `Closes #번호`.
- 아직 리뷰받을 상태가 아니면 **Draft PR**로 올린다.
- 머지 조건: CI 통과 + 리드 승인 + 리뷰 대화 모두 해결.
- 리뷰 응답은 1영업일 안. 리뷰 코멘트 접두사: `[필수]` 고쳐야 머지 · `[제안]` 선택 · `[질문]` 답만.

## 5. 머지

| From → To | 방식 | 이유 |
| --- | --- | --- |
| 작업 브랜치 → `develop` | **Squash** | `develop` 기록을 PR 하나 = 커밋 하나로 |
| `develop` → `main` | **Merge commit** | Squash하면 두 브랜치 기록이 갈라져 다음 릴리즈 때 충돌 |
| `hotfix/…` → `main`, `main` → `develop` | **Merge commit** | 같음 |

- ruleset이 허용 방식을 묶어 둔다: `main`은 Merge commit만, `develop`은 Squash + Merge commit(hotfix 반영용)([GitHub 설정](docs/guide/github-settings.md) 4절). `develop`에서 작업 브랜치는 반드시 Squash — 머지하는 사람(리드)이 버튼을 확인한다.
- 머지한 브랜치는 원격에서 자동 삭제.

## 6. 버전·릴리즈

[SemVer](https://semver.org/lang/ko/). 첫 배포 전은 `0.x`, 워크샵 최종 결과물이 `1.0.0`.

| 자리 | 올리는 경우 |
| --- | --- |
| MAJOR | 호환이 깨지는 변경(API·데이터 형식·설정) — `1.0.0`부터 |
| MINOR | 기능 추가(`feat`·`cr`·`adopt`가 든 릴리즈) |
| PATCH | `fix`·`hotfix`·`design`·`docs`만 든 릴리즈 |

- 작업 PR은 버전을 올리지 않고 `CHANGELOG.md` "미배포"에 한 줄(Added·Changed·Fixed·Removed + Issue·결정 번호).
- 릴리즈 순서
  1. `chore/release-vX.Y.Z`(develop에서) — "미배포"를 `## [X.Y.Z] - YYYY-MM-DD`로 옮김(스택이 정해지면 매니페스트 버전도) → `develop` Squash
  2. `develop` → `main` PR, 제목 `release: vX.Y.Z`, Merge commit
  3. `main` 머지 커밋에 태그: `git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin vX.Y.Z` → GitHub Release 작성(자동 생성 노트)
- 태그는 옮기거나 지우지 않는다(잘못 낸 릴리즈는 다음 PATCH). 사전 배포는 `X.Y.Z-rc.N`.

## 7. 배포 (AWS, 수동)

- 대상: 워크샵용 AWS 계정. **`main`(또는 태그) 기준으로만**, 사람이 직접.
- 담당: 리드 또는 리드가 지정한 1명(동시 배포 금지).
- 절차·명령: AI-DLC Construction의 Infrastructure Design·Build and Test 산출물로 확정되면 `docs/guide/`에 따라하기 문서로 추가.
- 배포 뒤 팀 채널에 공유: 태그·커밋 해시·시각·결과.

## 8. 비밀·공개 리포

이 리포는 **Public**이다.

- `.env`·AWS 키·토큰·비밀번호 커밋 금지(`.env.example`만). AWS 인증은 각자 로컬 AWS CLI 프로파일·SSO로만.
- 회사 내부 정보(사내 시스템명·URL·계정·실데이터·고객 정보)를 코드·문서·Issue·PR에 넣지 않는다. 예시 데이터는 모두 가짜.
- 사고가 나면 [`SECURITY.md`](SECURITY.md).

## 9. CI

`.github/workflows/ci.yml` — `develop`·`main` 대상 PR, 두 브랜치 push, 수동 실행. 공개 리포라 Actions 분 제한이 없어 모든 PR에서 돈다.

| Job | 내용 | 필수 체크 |
| --- | --- | --- |
| `policy` | `scripts/check-policy.sh`(비밀·`.env`·Action SHA 고정·승인 우회 변수) + Markdown 검사(`scripts/lint-md.sh`) | O |
| `pr-rules` | 브랜치 이름·PR 대상(`scripts/check-branch.sh`), PR 제목(`scripts/check-commit-msg.sh`) | O (PR만) |
| 빌드·테스트 | **스택이 정해지면 추가**(`chore/ci-build-test`) | 추가 후 O |

- Action은 전체 커밋 SHA로 고정(`uses: owner/action@<40자> # vN`), 권한은 `contents: read`만. Dependabot이 SHA를 올린다.
- `develop` CI가 빨가면 다른 일보다 먼저 `fix/`로 고친다.
