# DECISIONS — 결정 기록

> 번호는 재사용하지 않는다. 본문은 당시 기록이라 고치지 않고, 뒤 결정으로 바뀐 것은 **상태** 칸에 `대체(D-nnn)`·`보정(D-nnn)`으로 표시. 사람이 정할 것은 [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md)에서 정해진 뒤 옮긴다.
> 출처: **사람** = 동률 지시, **초안** = 옛 초안 브랜치 `claude/gallant-allen-profey`, **형제** = aidlc-poc·agent-dev 규칙, **에이전트** = 애매해서 최신 관행으로 정함(사람 반대 시 바꿈).
> D-001~D-012는 이 세션 첫 판(4인 협업 전제, 커밋 `b6f3ce9`)에서 정했고 D-013으로 1인·v2 전제에 맞게 보정했다. 4인 안 전체는 [`archive/team-plan-aidlc-v1-kiro.md`](../archive/team-plan-aidlc-v1-kiro.md).

## 주제별 색인

| 주제 | D-번호 |
| --- | --- |
| 프로젝트 전제(1인·AI-DLC v2·Claude Code) | **013**, 001, 004 |
| 제품(rqa)·받은 설계 묶음 | **015**, 016 |
| 설계 기준선(`agent-docs/design/`) | **018** |
| 브랜치·머지·보호 | 002, 005, 006 |
| 커밋·PR | 003 |
| CI·검사·Dependabot | 007, 008, 009, 011 |
| 보안·공개 리포 | 010, 014, **016**, **017** |
| 문서 구조 | 012 |

## 결정

| D | 결정 | 이유 | 출처 | 상태 |
| --- | --- | --- | --- | --- |
| D-001 | 팀 진행 = 개인 Inception ×4 → 통합 → 1인 1 Unit 병렬 → Build and Test | AI-DLC v1 1인 1세션 구조 | 초안 | 대체(D-013) |
| D-002 | 브랜치: `main`·`develop`(기본) + `<종류>/<kebab>`(`feat·fix·design·refactor·test·cr·adopt·docs·chore`, `hotfix`는 main). `claude/`·`dependabot/` 이름 그대로 | 형제와 같은 접두사 + 커밋 type과 1:1 | 형제·에이전트 | 보정(D-013: `inception/` 삭제, develop 직접 push 허용) |
| D-003 | 커밋: Conventional Commits, 한글 요약, type 13종(`feat fix aidlc docs design refactor perf test build ci chore revert release`). 게이트 승인마다 1커밋. `commit-msg` 훅 + CI가 PR 제목 검사 | Squash라 PR 제목 = `develop` 커밋 | 초안·형제·에이전트 | |
| D-004 | AI-DLC v1.0.1, 확장 끔, Kiro Vibe | — | 초안 | 대체(D-013) |
| D-005 | 머지: 작업 → `develop` Squash, `develop` → `main`·hotfix Merge commit, rebase 끔, 자동 삭제·auto-merge 켬 | `develop` 기록 정리 + 두 브랜치 기록이 갈라지지 않게 | 초안·에이전트 | |
| D-006 | 보호: ruleset. 승인 1 + Code Owner + 필수 체크, 관리자 "PR만" 우회 | — | 초안·에이전트 | 대체(D-013) |
| D-007 | CI: 모든 PR(develop·main 대상)·수동, paths 필터 없음. 잡 `policy`(정책+Markdown), `pr-rules`(브랜치·제목) | Public이라 Actions 무제한 → 형제의 분 절약 규칙 불필요. 필수 체크는 항상 보고해야 함 | 형제·에이전트 | 보정(D-013: push는 develop만) |
| D-008 | Dependabot: github-actions만, `develop` 대상, 월 07:00 KST, minor·patch 묶음. 앱 생태계는 스택 확정 뒤 | 형제와 같은 조용한 설정 | 형제 | |
| D-009 | `scripts/check-policy.sh`(bash+git): `.env`, 비밀 패턴, 사내 폴더, AI-DLC 승인 우회 변수 대입, Action SHA 고정, write 권한 | 스택 무관하게 지금부터 | 형제 | 보정(D-013: Kiro 키 패턴 삭제, `.claude/` 런타임은 우회 변수 검사만 제외) |
| D-010 | Public 운영: 회사 정보 금지, `SECURITY.md`(키 폐기 먼저), Secret scanning·Push protection·비공개 제보 | 이미 Public | 에이전트 | 확정(D-014) |
| D-011 | `.nvmrc` 24.22.2(형제 node2shell 기준), Markdown 검사는 `markdownlint-cli2@0.24.2`를 npx로 | 스택 전 `package.json`을 만들지 않기 위해 | 형제·에이전트 | |
| D-012 | 문서: 사람용(루트·`docs/`) / 에이전트용(`AGENTS.md`·`agent-docs/`) / 기록(`archive/`). 규칙 원천 `CONTRIBUTING.md`. 매번 보는 문서 `HANDOFF`·`DECISIONS-NEEDED` | 형제 문서 체계 | 형제 | 보정(D-013: Issue 양식·Unit 표 삭제) |
| **D-013** | **1인 개인 프로젝트, AI-DLC v2(2.11.3, copy-runtime `runtime/claude`), VS Code + Claude Code, Kiro 안 씀.** 따라서: ① 협업 장치 삭제(CODEOWNERS·Issue 양식·Unit 표·`proposals/`·팀 절차·`merge=union`) ② `develop` 직접 push 허용(문서만·작은 수정, 형제 D-084 방식), 기능·intent는 PR ③ ruleset: `main` PR 필수(승인 0, Merge만, 필수 체크), `develop` 삭제·force push만 막음 ④ AI-DLC intent 하나 = 브랜치 하나 = PR 하나 ⑤ 런타임 `.claude/`는 공식 그대로 커밋, 산출물 `aidlc/spaces/default/intents/` 커밋, MCP 끔(`--mcp none`) ⑥ 4인 안은 `archive/team-plan-aidlc-v1-kiro.md` 한 장으로 | 사람 지시. 버전은 aidlc-poc와 같은 2.11.3(체크섬 고정). `--mcp none`은 외부 호출 금지 규칙과 맞춤 | 사람·형제·에이전트 | |
| D-014 | 리포는 **Public 유지**(N-2). 사람 지시로 에이전트가 첫 설정을 대신 함: AI-DLC 2.11.3 설치(aidlc-poc vendor 타르볼, 체크섬 고정값 대조), `develop` 생성(git push), 첫 PR Squash 머지. 옛 초안 브랜치 삭제는 프록시가 막아 사람이(HANDOFF ⑤). 리포 설정(기본 브랜치·머지 옵션·ruleset·보안)은 클라우드 프록시가 막아 사람이 직접(HANDOFF ①③④) | 무료로 ruleset·Secret scanning·Actions 무제한. 회사 정보 금지 규칙으로 위험 관리 | 사람·에이전트 | |
| **D-015** | 이 리포에서 **rqa(외부 규제 문서 Q&A)**를 개발한다. 받은 설계 묶음 v10·골든셋 v0.1·14번 문서는 **참고 자료**로 `docs/inputs/`(design·prompts·reference·setup·golden·aidlc-v1·kickoff)에, 수집 대상 CSV는 설계 위치 그대로 루트 `config/`에. 받은 문서와 리포 정책이 다르면 리포 정책(차이표 `docs/inputs/README.md` 2절: 브랜치 `<종류>/<이름>`, `memory/project.md`, 설치 생략, `/aidlc`는 VS Code에서). rqa 규칙은 `AGENTS.md` 7절 + `memory/project.md`. 설계는 다른 세션(사람이 VS Code `/aidlc`) | 사람 지시 | 사람 | 보정(D-018: 설계 기준선은 클라우드 세션이 문서로 작성) |
| **D-016** | 받은 자료는 모두 공개 가능(사람 확인). 공개용 판으로 넣음: 기준 목록 코드는 `PUB-{출처}-{nnn}`로 통일(`config/targets_public.csv` 247행과 URL 1:1, 골든셋 생성 스크립트 재실행 결과 일치), 결과 CSV 17·18칸은 `ref_enfc`·`diff_vs_ref`, 옵션 `--ref-list`, 조직 내부를 가리키는 표현은 일반 용어로, 문서 속 경로는 `docs/inputs/…`로. 넣은 뒤로는 고치지 않음 | 사람 지시(공개용). 17·18칸 이름은 계약이지만 코드 전이라 지금 정함 | 사람·에이전트 | |
| **D-017** | 비밀 검사 강화: CI `policy`에 **gitleaks v8.30.1**(Go 모듈 프록시 `go install`, Go 체크섬 DB로 검증, 전체 git 기록 검사), `check-policy.sh`에 AWS 계정 ID 검사(ARN·account 키, 예시 `111111111111`·`123456789012`만 허용). `.gitignore`에 `cdk.context.json`·`cdk-outputs.json`·`aidlc.settings.local.json` | 받은 설계 13 §2(gitleaks 처음부터, 계정 ID 금지). 서드파티 Action·라이선스 키 없이. 버전은 Dependabot이 못 올려 손으로 | 에이전트 | |
| **D-018** | **설계 기준선**을 `agent-docs/design/`(01~16 + README)에 둔다. 사람 지시로 클라우드 세션이 문서로 작성하고 `/aidlc`는 돌리지 않는다(intent·게이트·audit 없음, 사람 대신 답·승인 없음). 내용: 받은 묶음 v10을 판정 순서(리포 정책 → 13 → 14 → 판단 0절 → 12 → 03·04·05 → 나머지)로 풀어 이 리포 전제(1인·공개·AI-DLC v2·날짜 없음·1차+2차 → 3차)에 맞춘 것 + GraphRAG·에이전트 전문가 검토(보강안은 추천, 채택은 사람 — `DECISIONS-NEEDED.md`). 위상: intent를 시작할 때 첫 입력(받은 문서보다 먼저). 계약 본문(DDL·JSON Schema)은 받은 03·04 그대로. intent 산출물(`aidlc/`)이 그 intent의 정본이고 기준선과 다르게 정해지면 같은 PR에서 기준선을 고친다. 스택 전용 파일은 만들지 않는다(P00에서). 설계 단계별 PR 6개(요구사항·범위 → 아키텍처·데이터·계약 → 데이터 파이프라인 → GraphRAG·에이전트 → 웹·평가·인프라 → 구현 계획), 각각 `develop`에 Squash 머지 | 사람 지시("리포를 보고 전체 코드개발을 위한 설계, 설계 단계별 PR·머지"). 게이트를 대신 승인하지 않으면서 설계를 남기는 방법이고, `AGENTS.md` 4절이 설계를 에이전트용 문서(`agent-docs/`)에 두게 함 | 사람·에이전트 | |
