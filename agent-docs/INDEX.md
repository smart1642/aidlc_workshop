# INDEX — 에이전트용 문서·코드 지도

> 지침 [`AGENTS.md`](../AGENTS.md), 상태 [`PROGRESS.md`](PROGRESS.md), 사람용 지도 [`docs/STRUCTURE.md`](../docs/STRUCTURE.md). 형식: `경로 — 역할 (D-ID)`.

## 1. 문서

| 경로 | 역할 |
| --- | --- |
| `CONTRIBUTING.md` | 브랜치·커밋·PR·머지·릴리즈·배포·CI 규칙 — **원천** (D-002~D-008) |
| `AGENTS.md` · `CLAUDE.md` | 에이전트 지침 · import 한 줄 |
| `HANDOFF.md` · `DECISIONS-NEEDED.md` | 사람 확인 · 사람 결정 |
| `SECURITY.md` | 비밀 노출 대응·제보 (D-010) |
| `CHANGELOG.md` | Keep a Changelog, "미배포" |
| `docs/team/aidlc-team-workflow.md` | 개인 Inception → 통합 → Unit 병렬 → Build and Test → 릴리즈 (D-001) |
| `docs/team/units.md` | Unit 배정표·합의 인터페이스 |
| `docs/inputs/` | AI-DLC 공통 입력, `design/` 받은 설계 문서 원본 |
| `docs/guide/aidlc-setup.md` | AI-DLC v1.0.1 적용, 확장 끔 (D-004) |
| `docs/guide/github-settings.md` | 머지 옵션·ruleset·보안·라벨 (D-005, D-006) |
| `docs/guide/git-commands.md` | 따라 치는 명령 |
| `agent-docs/PROGRESS.md` · `DECISIONS.md` | 상태 · 결정 기록 |
| `archive/README.md` | 보관 목록 |

## 2. 검사·자동화

| 경로 | 역할 |
| --- | --- |
| `scripts/check-policy.sh` | `.env`·비밀 패턴·사내 폴더·AI-DLC 승인 우회 변수 대입·Action SHA 고정·write 권한. `--staged`는 훅용 (D-009) |
| `scripts/check-commit-msg.sh` | Conventional Commits 형식(type 13종), 끝 마침표, 72자 경고. `--text`는 PR 제목 (D-003) |
| `scripts/check-branch.sh` | 브랜치 이름·PR 대상(`main` ← develop·hotfix, `develop` ← 작업·`claude/`·`dependabot/`·main) (D-002) |
| `scripts/lint-md.sh` | `markdownlint-cli2@0.24.2` via npx, 설정 `.markdownlint-cli2.yaml`(aidlc-docs·proposals·.kiro 제외) |
| `.githooks/pre-commit` · `commit-msg` | 위 두 스크립트 호출 |
| `.github/workflows/ci.yml` | `policy`(정책+Markdown), `pr-rules`(브랜치·제목). 모든 PR, paths 필터 없음 (D-007) |
| `.github/dependabot.yml` | github-actions만, `develop` 대상, 주간 묶음 (D-008) |
| `.github/CODEOWNERS` · `pull_request_template.md` · `ISSUE_TEMPLATE/` | 리드 승인 · PR 칸 · 작업·버그 양식(빈 Issue 막음) |
| `.gitattributes` | LF 통일, `aidlc-docs/audit.md merge=union` |
| `.nvmrc` | 24.22.2 (Markdown 검사용, D-011) |

## 3. 코드

아직 없음. 스택·Unit 소스 폴더는 Inception에서 확정 → `docs/team/units.md`.
