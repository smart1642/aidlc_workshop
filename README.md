# aidlc_workshop

**rqa — 외부 규제 문서 Q&A.** 공개 규제 사이트의 문서를 모아 날짜·개정 이력을 정리하고, 근거 조항과 함께 답하는 1인 개인 프로젝트. AI-DLC 없이 Claude Code 세션으로 개발한다(D-105). AI-DLC로 개발하는 쪽은 비공개 리포 `rqa-aidlc`(b).

> **다음에 할 일 → [배포 확인 순서표](docs/guide/deploy-check.md) · [`HANDOFF.md`](HANDOFF.md)** · 정할 것 → [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)(DN-73 · DN-74) · 무엇을 만드나 → [`docs/overview.md`](docs/overview.md)

## 지금 상태

| 항목 | 상태 |
| --- | --- |
| 설계 | **끝.** 설계 기준선 18개 문서([`agent-docs/design/`](agent-docs/design/README.md)), 설계 결정 D-022~D-103 확정, 남은 결정 없음 |
| 코드 | 1차 P00~P08 · 2차 Q01~Q19 전부 `develop`에 머지. AWS 배포는 아직 없음(배포 확인 S0~S9부터). 상세는 [`CHANGELOG.md`](CHANGELOG.md) |
| 리포·도구 | 규칙·CI(`policy`·`pr-rules`·`build-test`·`py39`, gitleaks 포함). AI-DLC는 쓰지 않음(D-105) |
| 다음 | 배포 확인 → `v0.2.0` ([배포 확인 순서표](docs/guide/deploy-check.md)) |

## 한눈에

| 항목 | 값 |
| --- | --- |
| 기술 스택 | Python 3.12 · uv · AWS CDK(Python) · 서울 리전 서버리스(확정, D-021) |
| 만드는 순서 | 1차 P00~P09 → 2차 Q01~Q19(첫 릴리즈 `v0.2.0`, D-173) → 3차 R01~R19 → 실험 X(선택) |
| 진행 방식 | 작업 하나 = 브랜치 `feat/<작업 ID>-<이름>` 하나 = PR 하나. 계획 보고 → 내 승인 → 구현 지시 → PR → 머지 지시(D-106) |
| 브랜치·머지 | `main`(릴리즈) · `develop`(통합, 기본). 작업 브랜치 → `develop`·`develop` → `main` 모두 **Merge commit** |
| 커밋 | Conventional Commits + 한글 요약 — `feat(p02-collect): 수집 Lambda 추가` |
| 배포 | 내 PC(WSL)에서만. 매일 끝나면 `make pause` |

## 자주 쓰는 명령

```bash
git config core.hooksPath .githooks   # clone마다 한 번: 커밋 전 검사 훅
make sync                             # 의존성 설치 (uv.lock 그대로)
make check                            # push 전: lint·타입·테스트·계약·정책·Markdown
make help                             # 대상 목록 (자세히: docs/guide/make.md)
```

## 문서

| 문서 | 내용 |
| --- | --- |
| [`HANDOFF.md`](HANDOFF.md) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md) | **매번 보는 2개**: 확인할 것(H-번호) · 정할 것(DN-번호, 지금 DN-73 · DN-74) |
| [`docs/overview.md`](docs/overview.md) | rqa 한눈에: 무엇을·어떻게·순서·내가 할 일·비용 |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | 브랜치·커밋·PR·머지·릴리즈·CI 규칙 |
| [`docs/guide/deploy-check.md`](docs/guide/deploy-check.md) | **배포 확인 순서표**: 처음부터 `v0.2.0`까지 위에서 아래로(H-번호 순서·명령·비용 주의) |
| [`docs/guide/`](docs/guide/github-settings.md) | 따라하기: [GitHub 설정](docs/guide/github-settings.md) · [git 명령](docs/guide/git-commands.md) · [make 명령](docs/guide/make.md) |
| [`docs/worklog.md`](docs/worklog.md) | 작업 로그: 측정값·시작값 변경·실험·배포 확인 수치(덧붙이기만) |
| [`docs/licenses.md`](docs/licenses.md) | 의존성 라이선스 표(GPL·AGPL·PyMuPDF 금지, 예외와 이유) |
| [`SECURITY.md`](SECURITY.md) · [`CHANGELOG.md`](CHANGELOG.md) | 비밀 노출 대응 · 바뀐 것 |
| [`docs/STRUCTURE.md`](docs/STRUCTURE.md) | 폴더·문서 지도 |
| [`infra/cdk/README.md`](infra/cdk/README.md) | CDK 앱: 배포 순서·첫 배포 확인·SSM 키·`pause`/`down`/`down-all` 차이 |
| [`agent-docs/design/`](agent-docs/design/README.md) · [`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md) | 설계 기준선(에이전트용, 자세함) · 정해진 것(D-번호) |
| [`inputs/`](inputs/README.md) | 처음 받은 설계 묶음·골든셋 원본(보존, 고치지 않음) |
| [`config/`](config/targets_notes.md) | 수집 대상 291행(확대 A 44 포함, D-174) · 첫 실행 표본 50행 · 근거 |
| [`docs/research/source-expansion.md`](docs/research/source-expansion.md) | 수집 대상 확대 조사: 추가 후보(중요도)·현재 목록 점검·접속 시험 |
| [`archive/`](archive/README.md) | 지난 안(4인 협업·AI-DLC v1·Kiro) · 분리 전 결정 기록 · AI-DLC 설치 안내 |
| [`AGENTS.md`](AGENTS.md) · [`agent-docs/`](agent-docs/INDEX.md) | AI 에이전트 지침·상태·지도 (사람은 안 봐도 됨) |
