# aidlc_workshop

**rqa — 외부 규제 문서 Q&A.** 공개 규제 사이트를 수집해 날짜·개정 이력을 정리하고, 조항을 검색·그래프로 묶어 에이전트가 근거와 함께 답하는 개인 프로젝트.
AI-DLC(AI-Driven Development Life Cycle) **v2**를 VS Code + Claude Code로 돌려 개발한다.

> **다음에 할 일 → [`HANDOFF.md`](HANDOFF.md)** · 정할 것 → [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)

## 한눈에

| 항목 | 값 |
| --- | --- |
| 방법론 | AI-DLC 2.11.3 (copy-runtime, Claude Code용), MCP 끔 |
| 도구 | VS Code + Claude Code 확장, bun |
| 브랜치 | `main`(릴리즈) · `develop`(통합, 기본) + 작업 브랜치 `<종류>/<이름>` |
| 흐름 | AI-DLC intent 하나 = 작업 브랜치 하나 = PR 하나, 게이트 승인마다 1커밋 |
| 머지 | 작업 브랜치 → `develop` **Squash** · `develop` → `main` **Merge commit** |
| 커밋 | Conventional Commits + 한글 요약 |
| 기술 스택 | 첫 작업(P00)에서 확정 (설계 기준선 추천: Python·uv·AWS CDK·서울 리전 서버리스) |

## 지금 상태

- 초기 세팅 끝: 리포 규칙·CI(gitleaks 포함)·AI-DLC 2.11.3 런타임, rqa 설계 묶음·골든셋(`docs/inputs/`)·수집 대상(`config/`).
- **설계 기준선 끝·결정 확정**: [`agent-docs/design/`](agent-docs/design/README.md) — 규칙·요구사항·아키텍처·데이터·계약·수집·파싱·그래프·에이전트·웹·평가·인프라·구현 계획·실험(문서 18개). 설계 결정 D-022~D-098 확정, 남은 결정 3건. 소스는 아직 없음.
- 다음: 내 PC에서 clone·훅 켜기 → VS Code에서 훅 승인 → [`HANDOFF.md`](HANDOFF.md) 0절 순서대로 → [`14-delivery-plan.md`](agent-docs/design/14-delivery-plan.md) 9절 문구로 `/aidlc --scope classic` 첫 작업(P00) 시작. 만드는 순서는 1차 P00~P09 → 2차 Q01~Q19 → 3차 R01~R19 → 실험 X.

## 자주 쓰는 명령

```bash
git config core.hooksPath .githooks   # clone마다 한 번: 커밋 전 검사 훅
bash scripts/check-policy.sh          # 비밀·.env·Action SHA 고정·승인 우회 변수
bash scripts/lint-md.sh               # 문서 Markdown 검사 (Node 필요, --fix 로 자동 수정)
bun .claude/tools/aidlc.ts --doctor   # AI-DLC 설치 상태 (설치 뒤)
```

## 문서

| 문서 | 내용 |
| --- | --- |
| [`HANDOFF.md`](HANDOFF.md) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md) | 확인할 것(H-번호) · 정할 것(DN-번호, 지금 없음) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | 브랜치·커밋·push·PR·머지·릴리즈·CI 규칙 |
| [`docs/guide/aidlc-setup.md`](docs/guide/aidlc-setup.md) | AI-DLC v2 설치·사용·버전 올리기 |
| [`docs/guide/github-settings.md`](docs/guide/github-settings.md) | GitHub 리포 설정 |
| [`docs/guide/git-commands.md`](docs/guide/git-commands.md) | 따라 치는 git 명령 |
| [`agent-docs/design/`](agent-docs/design/README.md) | **rqa 설계 기준선** — 요구사항부터 구현 계획·실험까지(받은 묶음을 이 리포 전제로 정리 + 전문가 검토 + 재검토). 번호 규칙은 [`00-conventions.md`](agent-docs/design/00-conventions.md) |
| [`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md) | 정해진 것(D-번호) — 주제별·작업별 색인 |
| [`docs/inputs/`](docs/inputs/README.md) | 받은 rqa 설계 묶음·골든셋(참고 자료), 리포 정책과 다른 곳, 설계 시작 문구 |
| [`config/`](config/targets_notes.md) | 수집 대상 247행 · 첫 실행 표본 50행 · 근거 |
| [`SECURITY.md`](SECURITY.md) · [`CHANGELOG.md`](CHANGELOG.md) | 비밀 노출 대응 · 릴리즈별 변경 |
| [`docs/STRUCTURE.md`](docs/STRUCTURE.md) | 문서·폴더 지도 |
| [`archive/`](archive/README.md) | 지난 안(4인 협업·AI-DLC v1·Kiro 운영안 등) |
| [`AGENTS.md`](AGENTS.md) · [`agent-docs/`](agent-docs/INDEX.md) | AI 에이전트 지침·상태·결정 (사람은 안 봐도 됨) |
