# DECISIONS — 결정 기록

> 번호는 재사용하지 않는다. 본문은 당시 기록이라 고치지 않고, 뒤 결정으로 바뀐 것은 **상태** 칸에 `대체(D-nnn)`로 표시. 사람이 정할 것은 [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md)에서 정해진 뒤 옮긴다.
> 출처 표기: **초안** = 이전 세션 브랜치 `claude/gallant-allen-profey`(사람과 정한 팀 운영안), **형제** = aidlc-poc·agent-dev 리포 규칙, **에이전트** = 애매해서 최신 관행으로 정함(사람 반대 시 바꿈).

## 주제별 색인

| 주제 | D-번호 |
| --- | --- |
| 팀 진행·AI-DLC | 001, 004 |
| 브랜치·머지·보호 | 002, 005, 006 |
| 커밋·PR | 003 |
| CI·검사·Dependabot | 007, 008, 009, 011 |
| 보안·공개 리포 | 010 |
| 문서 구조 | 012 |

## 결정

| D | 결정 | 이유 | 출처 | 상태 |
| --- | --- | --- | --- | --- |
| D-001 | 팀 진행 = 개인 Inception ×4(`proposals/<이름>/`) → 통합 Inception(`aidlc-docs/`) → 1인 1 Unit 병렬 Construction → 리드 Build and Test → 릴리즈·수동 AWS 배포. 초안 문서 5개(팀 절차·AI-DLC 적용·GitHub 설정·입력 2개)를 경로만 바꿔 흡수 | AI-DLC v1은 1인 1세션 구조(상태 파일 1개)라 병렬 작업은 폴더 분리로 | 초안 | |
| D-002 | 브랜치: 상시 `main`·`develop`(기본). 작업 `<종류>/<kebab>` — 종류 `inception·feat·fix·design·refactor·test·cr·adopt·docs·chore`, `hotfix`는 main. `claude/`·`dependabot/`은 이름 그대로 허용. 초안의 `feature/`는 커밋 type과 맞춰 `feat/`로 | 형제 리포와 같은 접두사 + 커밋 type과 1:1. 4명 협업이라 `develop` 직접 push는 형제와 달리 **금지**(초안) | 초안·형제·에이전트 | |
| D-003 | 커밋: Conventional Commits, 한글 요약, type 13종(형제 7종 + 초안 `aidlc`·`ci` + `perf`·`build`·`revert`·`release`). AI-DLC 단계 승인마다 1커밋. `commit-msg` 훅 + CI가 PR 제목 검사 | Squash 머지라 PR 제목 = `develop` 커밋. 제목 검사가 최신 관행 | 초안·형제·에이전트 | |
| D-004 | AI-DLC v1.0.1, 확장 3개 전부 끔(`extensions/` 복사 안 함), Kiro Vibe 모드 | 초안 그대로. 버전은 사람 확인 대기(N-1) | 초안 | 확인 대기 |
| D-005 | 머지: 작업 → `develop` Squash, `develop` → `main`·hotfix Merge commit, rebase 끔, 자동 삭제·auto-merge 켬 | Squash로 `develop` 기록 정리, Merge commit으로 두 브랜치 기록이 갈라지지 않게 | 초안·에이전트 | |
| D-006 | 보호: 옛 branch protection 대신 **ruleset**. 승인 1 + Code Owner(리드) + stale 승인 해제 + 대화 해결 + 필수 체크 `policy`·`pr-rules`. 허용 방식 `main`=Merge, `develop`=Squash+Merge. Bypass = 관리자 "PR만" | ruleset이 현재 권장 방식이고 허용 머지 방식을 브랜치별로 묶을 수 있음. "PR만" 우회로 리드 본인 PR 머지 가능하면서 직접 push는 막음 | 초안·에이전트 | |
| D-007 | CI: 모든 PR(develop·main 대상)·두 브랜치 push·수동. paths 필터 없음. 잡 `policy`(정책+Markdown), `pr-rules`(브랜치·제목). 초안의 빈 `build-test` 자리 잡은 뺌(스택 확정 뒤 추가) | Public이라 Actions 무제한 → 형제의 분 절약 규칙 불필요. 필수 체크는 항상 보고해야 해서 paths 필터 금지 | 형제·에이전트 | |
| D-008 | Dependabot: github-actions만, `develop` 대상, 월요일 07:00 KST, minor·patch 묶음. 앱 생태계는 스택 확정 뒤 | 형제와 같은 조용한 설정 | 형제 | |
| D-009 | `scripts/check-policy.sh`(bash+git만): `.env`, 비밀 패턴(AWS·Anthropic·OpenAI·GitHub·Slack·JWT·개인 키·Kiro), 사내 폴더, AI-DLC 승인 우회 변수 대입, Action SHA 고정, write 권한. agent-dev의 `origin: internal`·semantic 검사는 뺌 | 스택 무관하게 지금부터 돌 수 있어야 함. 이 리포에 없는 형식은 뺌 | 형제 | |
| D-010 | Public 리포 운영: 회사 정보 금지, `SECURITY.md`(키 폐기 먼저), Secret scanning·Push protection·비공개 제보 켬, Issue 양식만 허용(빈 Issue 끔) | 이미 Public(설정 확인). 공개 범위는 사람 확인 대기(N-2) | 에이전트 | 확인 대기 |
| D-011 | `.nvmrc` 24.22.2(형제 node2shell 기준)를 지금 둠 — Markdown 검사가 Node를 씀. Markdown 검사는 `markdownlint-cli2@0.24.2`를 npx로(매니페스트 없이) | 스택 전 `package.json`을 만들지 않기 위해 | 형제·에이전트 | |
| D-012 | 문서: 사람용(루트·`docs/{inputs,team,guide}`) / 에이전트용(`AGENTS.md`·`agent-docs/`) / 기록(`archive/`). 협업 규칙 원천은 `CONTRIBUTING.md`(AGENTS는 가리키기만). 매번 보는 문서 `HANDOFF`·`DECISIONS-NEEDED`. 작업 관리는 GitHub Issue(양식·라벨) + `docs/team/units.md` — 형제의 `ideas.md`·`work-order.md`·`plans/`는 4인 팀이라 쓰지 않음 | 형제 문서 체계를 따르되 팀 협업은 GitHub 기본 기능으로 | 형제·에이전트 | |
