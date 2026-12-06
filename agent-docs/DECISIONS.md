# DECISIONS — 결정 기록

> **이 리포(a)는 2026-12-06 리포 분리(D-105)로 새로 쓴 결정 기록이다.** 분리 전 전체 기록(당시 그대로)은 [`archive/agent-docs/DECISIONS.md`](../archive/agent-docs/DECISIONS.md), AI-DLC로 개발하는 쪽은 비공개 리포 `smart1642/rqa-aidlc`(b)를 본다.
> 번호는 옛 기록과 이어 쓰고 재사용하지 않는다(기준선 문서가 `D-nnn`으로 가리키므로 번호를 바꾸지 않는다). 옛 기록에서 대체된 결정(D-001 · D-004 · D-006 · D-013)은 이 파일에 옮기지 않았다. 이 파일 안에서 뒤 결정으로 바뀐 것은 **상태** 칸에 `대체(D-nnn)`·`보정(D-nnn)`으로 표시한다. 사람이 정할 것은 [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md)에서 정해진 뒤 옮긴다. ID 규칙은 [`design/00-conventions.md`](design/00-conventions.md)(D-020).
> 출처: **사람** = 동률 지시, **초안** = 옛 초안 브랜치 `claude/gallant-allen-profey`, **형제** = aidlc-poc·agent-dev 규칙, **에이전트** = 애매해서 최신 관행으로 정함(사람 반대 시 바꿈).
> D-099~D-103은 2차 재검토(사람 지시 "전체 설계 리뷰, 꼭 정할 것만 빼고 추천대로")에서 정했다. D-099는 사람이 직접 고른 값이다.
> D-022~D-098은 사람 지시 "꼭 정할 것만 빼고 추천대로"(D-019)로 한 번에 확정한 **설계 결정**이다. 값의 정본은 "정본 문서" 칸의 기준선 문서이고, 이 표는 찾기용 한 줄이다. 다르게 하고 싶으면 D-번호로 알려 주면 새 D-번호로 바꾼다.

## 0. 현재 전제 (D-105~D-108 · D-111)

| D | 결정 | 이유 | 출처 | 상태 |
| --- | --- | --- | --- | --- |
| **D-105** | **리포 분리.** 같은 출발점(`develop` 커밋 `ed4c28f`, 태그 `design-baseline-v1`)에서 ① **a = 이 리포(`aidlc_workshop`, Public)**: AI-DLC 없이 Claude Code로 개발 ② **b = `smart1642/rqa-aidlc`(비공개, 기록 전체 복제)**: AI-DLC v2로 개발. a에서는 AI-DLC 런타임(`.claude/`·`aidlc/`)·설치 안내·intent·scope·게이트 규칙을 뺀다(설치 안내는 `archive/docs/guide/aidlc-setup.md`). **설계 고정**: 기능·계약·범위·순서·스택 등 전체 방향은 두 리포 모두 기준선 그대로, 리포마다 다른 것은 환경(AWS 계정·개발 도구·진행 방식)뿐이고 각 리포 결정으로 덧붙인다. 설계 기준선(`agent-docs/design/`)은 a의 **유일한 정본**(옛 "intent 설계 산출물이 정본" 규칙은 a에 없음). AWS 계정은 a·b 따로, 리전은 둘 다 서울(리랭크만 도쿄) 그대로 — 해외 리전은 국내 규제 사이트(법제처·식약처)가 해외 클라우드 IP를 막는 것으로 보이고(이 세션 미국 IP에서 연결 실패), 해외 전용 기능은 실험·이미 뺀 기능뿐이라 택하지 않음. 커밋 type에서 `aidlc`를 뺀다(12종). 두 리포의 비용·모델·품질을 견주지 않는다 | 같은 설계를 두 방식으로 따로 개발. 산출물이 섞이지 않게 | 사람 | |
| **D-106** | **a의 작업 흐름**: 카드 하나마다 ① 에이전트가 계획(목표·파일·테스트·기준선과 다른 곳·사람이 정할 것·사람이 할 일)을 보임 ② 사람 승인 ③ 사람이 구현 지시 ④ 에이전트 구현·테스트·PR ⑤ 사람이 지시하면 에이전트가 Squash 머지 ⑥ 실행(로컬 실행·배포·배포 확인)은 사람. 에이전트의 배포·실행 범위는 DN-73. 정본 `AGENTS.md` 6절 | AI-DLC 게이트 대신 사람 승인 지점 2곳(계획·구현 지시) | 사람 | |
| **D-107** | **코드·테스트 규칙을 `AGENTS.md` 8절로 옮김**(옛 AI-DLC `org.md` Testing Posture·`phases/construction.md`): test-after · 줄 커버리지 80%·CI 통과 · 정상 + 오류·경계 2개 이상 · `assert True` 금지 · 빈 stub 금지 · 경계 오류 처리 · 비밀은 환경 변수·SSM | 기준선(`15-test-strategy.md`)이 이 규칙을 AI-DLC 파일로 가리켰음 | 사람 | |
| **D-108** | **상시 승인(작업 흐름 D-106 보정).** 사람 지시 "계획에 따라 순서대로 개발, 단계별로 커밋을 묶어 PR 생성·머지까지, 내가 꼭 확인할 것 빼고 자동으로"로, 카드마다의 ② 계획 승인·③ 구현 지시·⑤ 머지 지시를 이 지시가 대신한다. 에이전트는 카드 순서(14-delivery-plan)대로 계획을 PR 본문에 적고 구현·테스트·PR·CI 초록 확인 뒤 Squash 머지한다. 그대로 사람 몫인 것: 계약 변경·기준선과 어긋나는 범위 변경(멈추고 물음), 새 사람 결정(DN), 사람 확인·승인 값(H-번호: `date_rules` 승인·골든셋 검수·이용 조건 등), 배포·실제 AWS·모델·규제 사이트 실행(DN-73 전까지 7절 "AWS" 그대로). 사람이 멈추라고 하면 원래 흐름(D-106)으로 돌아간다 | 1인 프로젝트에서 카드마다 승인 대기 없이 진행. 안전에 걸리는 지점은 남김 | 사람 | |
| **D-111** | **커밋은 자잘하게, PR은 묶어서, 머지는 Merge commit**(D-005 · D-106 보정). 한 커밋 = 한 가지 변경. PR 하나에 작업 카드 하나 이상(의존·병렬 규칙상 이어지는 카드는 묶을 수 있음, 예 P03 + P04 · P05 + P06 · P07 + P08). 작업 브랜치 → `develop`도 **Merge commit**(작은 커밋을 `develop`에 남겨 중간으로 되돌리기 쉽게). Squash는 쓰지 않음 | 한 PR = 한 커밋이면 커밋이 너무 커서 되돌리기 어렵고, PR이 너무 잘면 머지가 잦음 | 사람 | |

## 색인

### 주제별

| 주제 | D-번호 |
| --- | --- |
| 프로젝트 전제(리포 분리·작업 흐름·코드 규칙) | **105**, **106**, **107**, **108** |
| 제품(rqa)·받은 설계 묶음 | **015**, 016, 104 |
| 설계 기준선(`agent-docs/design/`)·일괄 확정·ID 규칙 | **018**, **019**, **020**, 102, 103 |
| 기술 스택·리포 뼈대·검사 | **021**, 022~027, 050, 109, 110, 112 |
| 브랜치·머지·보호 | 002, 005 |
| 커밋·PR | 003, 105 |
| CI·검사·Dependabot | 007, 008, 009, 011, 025, 087, 088 |
| 보안·공개 리포·권한 | 010, 014, **016**, **017**, 023, 053, 064, 065, 067, 079, 084, 086 |
| 문서 구조·기록 | 012, 020, 024, **104** |
| 계약(덧붙임) | 022, 027, 035, 038, 039, 043, 054, 055, 056, 061, 073, 074, 075, 082, 089, 095, **099**(값 규칙 변경) |
| 수집·날짜 | 028~038, 072, 073, 112 |
| 파싱·적재·KB | 039~050, 074~076, 099 |
| 그래프·GraphRAG 보강안 | 044~048, 077~081, 092 |
| 검색·에이전트 | 051~062, 082~084, 096 |
| 웹 | 063~066, 085, 090, 096 |
| 평가·수용 기준 | 036, 057, 067~070, 087, 094, 101 |
| 배포·비용·운영 | 037, 086, 088, 089, 093, **100** |
| 진행·순서·실험 | 071, 083, 091, 098, 106 |

### 작업별 (설계 결정이 처음 쓰이는 작업)

| 작업 | D-번호 |
| --- | --- |
| P00 | 021~027, 095, 097, 102, 103, 109 |
| P01 | 037, 050, 093, 100, 110 |
| P02 | 028~036, 038, 094, 112 |
| P03 | 094 |
| P04 | 039~041 |
| P05 | 042~049, 099 |
| P06 | 051~062, 096 |
| P07 | 063~065, 096 |
| P08 | 067~070, 094 |
| Q01~Q19 | 071(Q01) · 072·073(Q02) · 074(Q06) · 101(Q07) · 076(Q09) · 077~081(Q10) · 075·082(Q11) · 053·083(Q12) · 084(Q14) · 066·085(Q15) · 086~088(Q17) · 089(Q18) · 090(Q19) |
| R·X | 091, 098 |

## 1. 리포 운영 결정 (D-002~D-018 · D-104)

| D | 결정 | 이유 | 출처 | 상태 |
| --- | --- | --- | --- | --- |
| D-002 | 브랜치: `main`·`develop`(기본) + `<종류>/<kebab>`(`feat·fix·design·refactor·test·cr·adopt·docs·chore`, `hotfix`는 main). `claude/`·`dependabot/` 이름 그대로 | 형제와 같은 접두사 + 커밋 type과 1:1 | 형제·에이전트 | 보정(D-013: `inception/` 삭제, develop 직접 push 허용) |
| D-003 | 커밋: Conventional Commits, 한글 요약, type 13종(`feat fix aidlc docs design refactor perf test build ci chore revert release`). 게이트 승인마다 1커밋. `commit-msg` 훅 + CI가 PR 제목 검사 | Squash라 PR 제목 = `develop` 커밋 | 초안·형제·에이전트 | 보정(D-105: type `aidlc` 삭제, "게이트 승인마다 1커밋" 없음) |
| D-005 | 머지: 작업 → `develop` Squash, `develop` → `main`·hotfix Merge commit, rebase 끔, 자동 삭제·auto-merge 켬 | `develop` 기록 정리 + 두 브랜치 기록이 갈라지지 않게 | 초안·에이전트 | 보정(D-111: 작업 → `develop`도 Merge commit) |
| D-007 | CI: 모든 PR(develop·main 대상)·수동, paths 필터 없음. 잡 `policy`(정책+Markdown), `pr-rules`(브랜치·제목) | Public이라 Actions 무제한 → 형제의 분 절약 규칙 불필요. 필수 체크는 항상 보고해야 함 | 형제·에이전트 | 보정(D-013: push는 develop만) |
| D-008 | Dependabot: github-actions만, `develop` 대상, 월 07:00 KST, minor·patch 묶음. 앱 생태계는 스택 확정 뒤 | 형제와 같은 조용한 설정 | 형제 | |
| D-009 | `scripts/check-policy.sh`(bash+git): `.env`, 비밀 패턴, 사내 폴더, AI-DLC 승인 우회 변수 대입, Action SHA 고정, write 권한 | 스택 무관하게 지금부터 | 형제 | 보정(D-013: Kiro 키 패턴 삭제, `.claude/` 런타임은 우회 변수 검사만 제외) · 보정(D-105: AI-DLC 승인 우회 변수 검사 삭제) |
| D-010 | Public 운영: 회사 정보 금지, `SECURITY.md`(키 폐기 먼저), Secret scanning·Push protection·비공개 제보 | 이미 Public | 에이전트 | 확정(D-014) |
| D-011 | `.nvmrc` 24.22.2(형제 node2shell 기준), Markdown 검사는 `markdownlint-cli2@0.24.2`를 npx로 | 스택 전 `package.json`을 만들지 않기 위해 | 형제·에이전트 | |
| D-012 | 문서: 사람용(루트·`docs/`) / 에이전트용(`AGENTS.md`·`agent-docs/`) / 기록(`archive/`). 규칙 원천 `CONTRIBUTING.md`. 매번 보는 문서 `HANDOFF`·`DECISIONS-NEEDED` | 형제 문서 체계 | 형제 | 보정(D-013: Issue 양식·Unit 표 삭제) |
| D-014 | 리포는 **Public 유지**(N-2). 사람 지시로 에이전트가 첫 설정을 대신 함: AI-DLC 2.11.3 설치(aidlc-poc vendor 타르볼, 체크섬 고정값 대조), `develop` 생성(git push), 첫 PR Squash 머지. 옛 초안 브랜치 삭제는 프록시가 막아 사람이(HANDOFF ⑤). 리포 설정(기본 브랜치·머지 옵션·ruleset·보안)은 클라우드 프록시가 막아 사람이 직접(HANDOFF ①③④) | 무료로 ruleset·Secret scanning·Actions 무제한. 회사 정보 금지 규칙으로 위험 관리 | 사람·에이전트 | 보정(D-105: AI-DLC 런타임은 a에서 뺌, b에 있음) |
| **D-015** | 이 리포에서 **rqa(외부 규제 문서 Q&A)**를 개발한다. 받은 설계 묶음 v10·골든셋 v0.1·14번 문서는 **참고 자료**로 `docs/inputs/`(design·prompts·reference·setup·golden·aidlc-v1·kickoff)에, 수집 대상 CSV는 설계 위치 그대로 루트 `config/`에. 받은 문서와 리포 정책이 다르면 리포 정책(차이표 `docs/inputs/README.md` 2절: 브랜치 `<종류>/<이름>`, `memory/project.md`, 설치 생략, `/aidlc`는 VS Code에서). rqa 규칙은 `AGENTS.md` 7절 + `memory/project.md`. 설계는 다른 세션(사람이 VS Code `/aidlc`) | 사람 지시 | 사람 | 보정(D-018: 설계 기준선은 클라우드 세션이 문서로 작성) · 보정(D-104: 받은 묶음 위치 `inputs/`) |
| **D-016** | 받은 자료는 모두 공개 가능(사람 확인). 공개용 판으로 넣음: 기준 목록 코드는 `PUB-{출처}-{nnn}`로 통일(`config/targets_public.csv` 247행과 URL 1:1, 골든셋 생성 스크립트 재실행 결과 일치), 결과 CSV 17·18칸은 `ref_enfc`·`diff_vs_ref`, 옵션 `--ref-list`, 조직 내부를 가리키는 표현은 일반 용어로, 문서 속 경로는 `docs/inputs/…`로. 넣은 뒤로는 고치지 않음 | 사람 지시(공개용). 17·18칸 이름은 계약이지만 코드 전이라 지금 정함 | 사람·에이전트 | 보정(D-104: 위치 `inputs/`) |
| **D-017** | 비밀 검사 강화: CI `policy`에 **gitleaks v8.30.1**(Go 모듈 프록시 `go install`, Go 체크섬 DB로 검증, 전체 git 기록 검사), `check-policy.sh`에 AWS 계정 ID 검사(ARN·account 키, 예시 `111111111111`·`123456789012`만 허용). `.gitignore`에 `cdk.context.json`·`cdk-outputs.json`·`aidlc.settings.local.json` | 받은 설계 13 §2(gitleaks 처음부터, 계정 ID 금지). 서드파티 Action·라이선스 키 없이. 버전은 Dependabot이 못 올려 손으로 | 에이전트 | |
| **D-018** | **설계 기준선**을 `agent-docs/design/`(01~16 + README)에 둔다. 사람 지시로 클라우드 세션이 문서로 작성하고 `/aidlc`는 돌리지 않는다(intent·게이트·audit 없음, 사람 대신 답·승인 없음). 내용: 받은 묶음 v10을 판정 순서(리포 정책 → 13 → 14 → 판단 0절 → 12 → 03·04·05 → 나머지)로 풀어 이 리포 전제(1인·공개·AI-DLC v2·날짜 없음·1차+2차 → 3차)에 맞춘 것 + GraphRAG·에이전트 전문가 검토(보강안은 추천, 채택은 사람 — `DECISIONS-NEEDED.md`). 위상: intent를 시작할 때 첫 입력(받은 문서보다 먼저). 계약 본문(DDL·JSON Schema)은 받은 03·04 그대로. intent 산출물(`aidlc/`)이 그 intent의 정본이고 기준선과 다르게 정해지면 같은 PR에서 기준선을 고친다. 스택 전용 파일은 만들지 않는다(P00에서). 설계 단계별 PR 6개(요구사항·범위 → 아키텍처·데이터·계약 → 데이터 파이프라인 → GraphRAG·에이전트 → 웹·평가·인프라 → 구현 계획), 각각 `develop`에 Squash 머지 | 사람 지시("리포를 보고 전체 코드개발을 위한 설계, 설계 단계별 PR·머지"). 게이트를 대신 승인하지 않으면서 설계를 남기는 방법이고, `AGENTS.md` 4절이 설계를 에이전트용 문서(`agent-docs/`)에 두게 함 | 사람·에이전트 | 보정(D-019: 보강안·남은 결정을 일괄 확정, 문서 01~17 + `00-conventions.md`) · 보정(D-105: a에서는 기준선이 유일한 정본, `/aidlc` 언급은 b 몫) |
| D-104 | **받은 원본은 루트 `inputs/`에 보존**한다(옛 `docs/inputs/`에서 폴더째 `git mv`, 파일 내용은 그대로). `docs/`는 사람용 문서만, 사람용 rqa 요약 `docs/overview.md`를 둔다. 원본 안의 `docs/inputs/…` 경로는 `inputs/…`로 읽는다(`inputs/README.md` 0절) | 사람 지시 "처음 준 것 중 보존할 것은 폴더에 따로, 사람용 문서는 간결하게, 폴더·인덱스 정리". 받은 문서는 고치지 않으므로 안쪽 경로는 메모로 처리 | 사람 | |

## 2. 설계 방침 (D-019~D-021)

| D | 결정 | 이유 | 출처 | 상태 |
| --- | --- | --- | --- | --- |
| **D-019** | **설계 기준선을 처음부터 다시 검토하고, 사람이 꼭 정할 것만 빼고 전부 추천대로 확정한다.** ① 영역 10개를 다시 읽어 오류·빈칸·열린 항목을 전수 판정하고 문서를 고침 ② `DECISIONS-NEEDED.md`의 DN-01~DN-70과 문서별 열린 질문을 D-022~D-091로 확정(GraphRAG 보강안 GR-01~38 포함, 판정은 `10-graphrag-review.md`) ③ 재검토에서 새로 정한 것은 D-092~D-098 ④ 사람에게 남긴 것은 3건(DN-14 계약 값 규칙 변경 · DN-71 상시 비용 · DN-72 공개 범위)과 값·확인 작업(`HANDOFF.md` H-번호) ⑤ 개발 순서는 P(1차) → Q(2차) → R(3차), 실험 X는 Q19 뒤(D-098) ⑥ 숫자 기준은 "시작값"으로 확정하고 `config/thresholds.yaml`에서 바꾼다(바꾸면 `docs/worklog.md`에 기록) | 사람 지시("정말 꼭 정해야 할 것 빼고는 추천대로, 개발을 시작할 수 있을 만큼"). 계약 이름·타입을 바꾸는 것, 돈이 계속 드는 것, 공개 범위는 추천만으로 진행하지 않는다 | 사람·에이전트 | |
| **D-020** | **ID·이름·순서 규칙을 하나로 통일한다**(정본 [`design/00-conventions.md`](design/00-conventions.md)). 장부 ID 4종(`D-nnn` 결정 · `DN-nn` 사람이 정할 것 · `H-nn` 사람이 확인할 것 · `RISK-nn` 위험), 설계 ID(`F{영역}-{nn}` · `NFR-{분류}-{nn}` · 작업 `P·Q·R·X` + 두 자리 · 구현 조각 `CL·PI·KG·AG·WB·EV-{nn}` · 보강안 `GR-nn` · 단계 `S0~S9`), 받은 문서 번호는 접두(`받은 판단 B17`·`받은 12 #6`)를 붙임. 문서별 `OQ-n`·열린 질문 `#n`·원문자 ①~⑮는 없앰. 브랜치 `<종류>/<작업 ID 소문자>-<kebab>`, intent 라벨 = 브랜치 `/` 뒤. 정렬은 작업 순(P → Q → R → X), 그 안은 번호 순 | 같은 번호가 문서마다 다른 것을 가리켰다(문서별 `OQ-1`, 구현 조각 `C1`과 받은 판단 `C1`, 작업 `P04`와 조각 `P4`) | 사람·에이전트 | |
| **D-021** | **기술 스택 확정**: Python 3.12(공용 `common/`·`glue/`·`kg/`는 3.9 문법) · uv 작업 공간 · ruff · mypy · pytest · JSON Schema 2020-12 + Pydantic v2 · AWS CDK(Python) 앱 1개 · 서울 리전 서버리스(Step Functions · Lambda ARM64 · Glue Python Shell · S3 · DynamoDB · Aurora PostgreSQL Serverless v2 + pgvector · Bedrock Knowledge Bases) · Strands Agents + AgentCore Runtime · FastAPI(Lambda Web Adapter) + Vite·React·TypeScript · Node 24.22.2. 값의 정본은 `03-architecture.md` 2절. **P00은 스택을 다시 묻지 않고 매니페스트·CI 잡·Dependabot·`.gitignore`·`.env.example`을 만든다**(버전 핀은 P00에서 설치 시점 값으로). 스택 전용 파일은 여전히 P00 전에는 만들지 않는다 | 받은 설계의 제안과 기준선 추천이 같고 대안이 남아 있지 않다. `AGENTS.md` 2절의 "설계 단계에서 확정"을 이 결정으로 채운다 | 사람·에이전트 | |

## 3. 설계 결정 (D-022~D-103)

> 정렬: 처음 쓰이는 작업 순. "옛 ID"는 이 결정으로 닫힌 `DECISIONS-NEEDED.md` 항목(지금은 없는 번호)이다. `GR` = 보강안 판정, `재검토` = D-019 재검토에서 새로 정함.

| D | 언제부터 | 결정 | 정본 문서(`agent-docs/design/`) | 옛 ID | 상태 |
| --- | --- | --- | --- | --- | --- |
| D-022 | P00 | 받은 04 목록 밖 스키마도 `contracts/`에 둔다(MINOR 덧붙임): `sources.schema.json`(P02) · `raw_meta.schema.json`(P02) · `query_plan.schema.json`(P06) · `clause_rules.schema.json`(P04) · `kb_metadata.schema.json`(P05). 골든셋 스키마는 `tests/golden/schema/` | `05-contracts.md` | DN-01 | |
| D-023 | P00 | Claude Code 권한 초안은 개인 `.claude/settings.local.json`에만(커밋 안 함). `.claude/settings.json`은 고치지 않는다. `cdk diff·deploy·destroy`·`aws`는 허용 목록에 넣지 않는다 | `03-architecture.md` | DN-02 | 보정(D-105: a에는 공식 `.claude/settings.json`이 없다. 공유 권한 설정이 필요하면 새 D-번호로) |
| D-024 | P00 | 운영 기록은 `docs/worklog.md` 하나(측정값·시작값 변경·실험 결과·배포 확인 수치). `metrics.md`·`playbook.md`는 만들지 않는다. 한 일은 `CHANGELOG.md`·`PROGRESS.md` | `14-delivery-plan.md` | DN-38 | |
| D-025 | P00 | `make` 대상(P00): `sync`·`lint`·`fmt`·`typecheck`·`test`·`test-py39`·`contracts`·`synth`·`check`(= 전부 + `check-policy` + `lint-md`). 뒤 작업: `outputs`·`env`(P01, 사람) · `build-lambdas`(P02) · `build-images`(P04, 사람) · `check-gold`·`eval-qa`·`eval-dates`(P08) · `golden`(Q07) · 배포 수명 대상은 D-093. pytest 마커: `live`·`aws`·`golden`·`pg`·`py39`. `make test` = `-m "not live and not aws and not golden and not pg"`. CI는 기존 `ci.yml`에 잡을 더한다(`pr.yml` 안 만듦): `build-test`·`py39`(P00) · `pg`(P01) · `web`(P07) · 워크플로 `parse-ci.yml`(Q07) · `eval.yml`·`cd.yml`(Q17). CI 잡 추가는 P00 PR(`feat/p00-kickoff`)에서 한다 | `03-architecture.md` · `15-test-strategy.md` | DN-39 | |
| D-026 | P00 | 넷 다 도입: ① 3.9 런타임 테스트 — uv 작업 공간 밖에서 `uv build --package rqa-common` → 3.9 venv + `common/constraints-glue.txt` → pytest(`make test-py39`, 잡 `py39`) ② 계약 원천은 스키마 파일(`contracts/*.schema.json`). 생성기는 두지 않고 스키마↔Pydantic 대조 테스트 4개 ③ `import-linter`로 폴더 import 방향 검사(`rqa_common` ← `kg` ← `tools`·`glue`·`ingest` ← `agent` ← `eval`, `web/api`는 `rqa_common`(+`tools` impl)) ④ `query_id`(FastAPI 발급)·`trace_id` 전파 | `03-architecture.md` · `15-test-strategy.md` | DN-40 | |
| D-027 | P00 | `make contracts`가 하위 호환(이전 예 통과·필수/enum 삭제 금지)과 도구 입력 스키마를 검사한다. 가짜 어댑터도 같은 계약 테스트 묶음을 통과한다. 전제: `schema_version`은 `^1\.[0-9]+$` 패턴(받은 `const "1.0"`을 넓힘, 읽는 쪽은 `1.x` 전부 받음) | `05-contracts.md` · `15-test-strategy.md` | DN-41 | 보정(D-103: 이력 검사기는 첫 MINOR 올림 PR) |
| D-028 | P02 | User-Agent 틀 `rqa-collector/{version} (+{contact})`. `{contact}`는 CDK context `collector_contact` → Lambda 환경 변수로만 주입(커밋 금지). 비면 이름·버전만 쓰고 실행 요약에 경고. 값 넣기는 사람(`H`) | `06-collect-dates.md` | DN-03 | |
| D-029 | P02 | 1차는 허브 로직 없음: `hub_match`·`hub_search`·`browser`·`manual` 행은 `skip: manual_required` → `BLOCKED`. 단 같은 `site_code`의 `docs[]` 행에 직접 문서 주소가 있으면 `http`로 자동 수집한다. 허브 매칭은 Q02, 브라우저는 Q03. 표본 50행 중 자동 28·수동 대상 22(실측)이고 MFDS·ICH 층은 전부 수동 대상이라, 1차 S1은 "자동 28행 + 직접 주소·`manual_put`으로 8개 층 충족"으로 읽는다(D-094) | `06-collect-dates.md` | DN-04 | |
| D-030 | P02 | `source`는 수집 목록 값 그대로(ID에 들어감). 관할 묶음은 설정 `config/agency_groups.yaml`(예 `KR: [LAW, MFDS]`)로 도구 코드가 넓힌다. 발행 기관은 `sources.yaml` 문서 행 선택 칸 `issuer`(기본 = `source`)로 두고 `ISSUED_BY`·Agency 노드는 `issuer`로 만든다(`Agency:LAW`는 만들지 않음) | `06-collect-dates.md` · `08-graph.md` | DN-05 | |
| D-031 | P02 | `config/s1_sample.csv`는 그대로(표본 대조 테스트의 기준). 골든셋 정답 문서 24행을 `config/golden_docs.csv`(받은 v0.1 `in_golden = Y`에서 결정적으로 생성, P02가 만듦)로 두고 **첫 실행 입력 = `s1_sample` ∪ `golden_docs`(64행)**. 규칙 문장은 "골든 정답 문서는 수집 입력 집합 안" | `06-collect-dates.md` · `12-eval.md` | DN-06 | |
| D-032 | P02 | 계약 이름은 그대로(입력 칸 `fetch`, 문서 행 `fetch.*`). 코드·문서 설명에서 입력 값은 `fetch_route`라 부른다 | `06-collect-dates.md` | DN-07 | |
| D-033 | P02 | `eval/sample_s1.py` 인자: `--input`(별칭 `--in`) · `--must config/s1_must.csv`(칸 `site_code, reason`) · `--swap`(칸 `out_site_code, in_site_code, reason`) · `--per-site`. 표본 알고리즘은 `s1_sample.csv`를 바이트까지 재현하는 규칙으로 확정(06) | `06-collect-dates.md` | DN-42 | |
| D-034 | P02 | `kind`는 입력·`docs[]` 값을 그대로 쓴다(응답으로 재분류하지 않음). `kind = list_page`면 `check_needed = list_page`. 재분류는 사람이 PR로 | `06-collect-dates.md` | DN-43 | |
| D-035 | P02 | `LATEST` 속성 표와 비교용 `version_ord`(N = 날짜 8자리 × 1000 + rN, 접미사 없으면 1)를 덧붙인다. `date_snippet` 상한 300자(코드포인트) | `04-data-model.md` | DN-44 | |
| D-036 | P02 | `changes_gold_v0.1.csv`는 평가 스크립트 없이 P02·Q02 단위 테스트 픽스처(직접 쓴 짧은 글)로 재현한다 | `15-test-strategy.md` | DN-45 | |
| D-037 | P02 뒤 | 작업을 머지하면 그 작업의 단계 S를 바로 배포 확인한다(P09는 전체 재확인). 대응: S0 = P01(+P07 POST·SSE) · S1 = P02 · S2 = P03 · S3 = P04(+P05) · S4·S5 = P05 · S6·S7 = P06 · S8 = P07 · S9 = P08 | `14-delivery-plan.md` | DN-46 | 보정(D-102: 언제부터 P01, 확인은 다음 배포일) |
| D-038 | P03 | `check_needed`는 한 값. 우선순위 `crawl_suspect` > `list_page` > `date_conflict` > `same_date_review` > `pattern_missing` > `collection_only` > `unsure`. 전체 목록은 레지스트리 덧붙임 속성 `check_codes`(L). 고르는 함수는 `rqa_common`의 `pick_check_needed()` | `05-contracts.md` · `06-collect-dates.md` | DN-08 | 보정(D-102: 언제부터 P02) |
| D-039 | P04 | `parser_version` 문법 = `parse-{semver}` + `+{부품}-{버전}` 0개 이상 + `+rules-{h8}`. 부품 마디는 Python 잠금 파일 밖 부품만(1차 `kordoc` 하나 → 받은 03 꼴 그대로). Python 의존성(pdfplumber·textractor 등)은 `parse-{semver}`에 귀속: 파싱 의존 그룹의 잠금이 바뀌면 semver를 올린다(테스트로 강제). Q06은 마디를 더하지 않는다. `h8` = sha256(`clause_rules.yaml` LF 바이트 + `\n` + 그 문서에 적용되는 `{parse, date_rules, expected_clauses}` 키 정렬 JSON) 앞 8자. 읽는 쪽은 문자열을 분해하지 않는다 | `04-data-model.md` · `07-parse-ingest-kb.md` | DN-09 | |
| D-040 | P04 | 조항 수 급감(`rules_mismatch`)은 1차에 재분할하지 않고 싣지 않는다. 장치: Glue 1단계가 `review_kinds`에 `rules_mismatch`가 있는 판을 빼고 `summary.json`의 `n_held`·`held[]`에 적는다. 대체 경로(`method: baseline`)는 Q07 | `07-parse-ingest-kb.md` | DN-10 | |
| D-041 | P04 | 파싱 컨테이너·SPA·CDK CLI의 Node는 24.22.2(`AGENTS.md` 2.1). kordoc이 안 돌면 멈추고 사람에게 묻는다 | `07-parse-ingest-kb.md` · `13-infra-security-ops.md` | DN-47 | |
| D-042 | P05 | 무효화(`action: invalidate`·`doc_status = invalid` 전환·curated 삭제)·`trigger = reprocess`·`force_reprocess`는 [2차] Q09. 1차 매니페스트에 `invalidate`가 오면 `LOAD_FAILED`(원인 `invalidate_not_supported`). 1차 복구는 재적재 또는 Data 재배포 | `07-parse-ingest-kb.md` | DN-11 | |
| D-043 | P05 | `open_no_start` 판의 `valid_from` = 센티널 **`10000101`**(문자열 `"1000-01-01"`, 상수 `VALID_FROM_UNKNOWN`. 현행 끝은 `VALID_TO_OPEN = 99991231`/`"9999-12-31"`). 딸린 규칙: 센티널 판의 정렬 키는 `version_id`(수집일) · 앞 판 `valid_to` = 그 판의 `version_id` 날짜 · 구간 불변식은 센티널을 `version_id` 날짜로 바꿔 계산 · 화면 표시는 "시작일 모름" · `valid_from_basis`는 생략 | `04-data-model.md` · `07-parse-ingest-kb.md` | DN-12 | |
| D-044 | P05 | GR-01 채택: P05 적재가 문서 단위로 다시 계산하고 목록에 없는 행을 닫는다(`kg`는 `in_source = false`, `meta.clause`는 `doc_status = 'invalid'`, curated는 차집합 삭제). 닫히는 행이 그 문서 현행 행의 50%를 넘으면 닫지 않고 검토 `rules_mismatch`(시작값) | `07-parse-ingest-kb.md` · `08-graph.md` | DN-13 | |
| D-045 | P05 | GR-05 **B안 채택**: `notices[]`·`replaces`·Regulation `props`로 폐지·대체를 안내한다. A안(폐지 판도 `final`로 두고 구간만 닫음 — 받은 03의 `withdrawn` 값 규칙을 바꿈)은 **DN-14로 남는다**. 정해지기 전 동작 = B안만, `doc_status`를 쓰는 곳은 함수 하나(`rqa_common`)로 격리 | `08-graph.md` · `10-graphrag-review.md` | DN-14 | 보정(D-099: A안도 채택) |
| D-046 | P05 | 1차 TBox는 `kg/ids.py` 라벨 상수 + 최소 검사 4항목(끊긴 간선·중복 ID·enum 밖·`evidence` 없음 = 0). YAML TBox 4종은 Q10 | `08-graph.md` | DN-15 | |
| D-047 | P05 | `presence.json`의 `run_id`는 적재 실행 ID(`ingest-…`) | `08-graph.md` | DN-48 | |
| D-048 | P05 | GR-03 채택(P05 최소형, Q08 본형): `clause_rules.yaml`의 `key_stability`(`law_kr`·`law_cfr` = `stable`, `numbered`·`h.`·`whole` = `positional`). `positional` 키의 규칙 짝은 본문 유사도(NFKC·공백 제거 뒤 글자 3-gram Jaccard)가 0.3 미만(시작값 `kg.pair_sim_min`)이면 `confidence = 0.6` + `props.sim` | `08-graph.md` · `10-graphrag-review.md` | DN-49 | 보정(D-103: 유사도 검사는 Q08) |
| D-049 | P05 | `force_reprocess`(Q09)는 "건너뛰기만 무시"(불변 `parsed/`는 다시 쓰지 않음). 조각 토큰 상한은 추정식(한글·한자 글자 수 + ceil(그 밖 글자 수 ÷ 4))을 정의로 고정하고, 실제 토큰은 사람이 돌리는 스모크에서 표본 비율만 잰다 | `07-parse-ingest-kb.md` | DN-50 | |
| D-050 | P05 | SQL 테스트는 PR CI의 PostgreSQL(pgvector) 서비스 컨테이너에서 돈다(마커 `pg`, AWS 호출 0, 어댑터 `rqa_common/adapters/pg_local.py`): 마이그레이션 적용·롤백(P01) · 그래프·`revision_chain` SQL(P05·P06·Q10). 사람 PC의 Aurora(`rqa_test`)는 배포 뒤 스모크만 | `15-test-strategy.md` | DN-51 | 보정(D-102: 언제부터 P01) |
| D-051 | P06 | 1차 S7 질문 유형은 3종(조항 검색·개정 이력·기관 비교) + `as_of` 질의 1건 | `09-retrieval-agent.md` | DN-16 | |
| D-052 | P06 | 기관 필터 완화 재검색은 Q11. 1차는 관할 묶음(D-030)으로 대신한다 | `09-retrieval-agent.md` | DN-17 | |
| D-053 | Q12 | `review` 노드는 `rqa_logwriter`에 `review.item` INSERT GRANT 1건(Q12 마이그레이션)으로 쓴다. `stage` 값은 5값 유지(review는 이벤트 없음). 내부 6노드 = `query`·`router`·`evaluate`·`compose`·`verify`·`review` | `09-retrieval-agent.md` | DN-18 | |
| D-054 | P06 | SSE `error.code`는 8종 유지. 웹 계층 오류는 8종으로 옮기는 표를 쓰고, 세부 사유는 선택 칸 `detail`(문자열) 덧붙임 | `05-contracts.md` · `11-web.md` | DN-19 | |
| D-055 | P06 | 현행 판의 `valid_to`: 도구 출력·`final.citations`는 문자열 `"9999-12-31"`, DB·KB 메타데이터는 정수 `99991231`. 카드는 "현행"으로 표시 | `05-contracts.md` · `09-retrieval-agent.md` | DN-20 | |
| D-056 | P06 | GR-28 채택: `meta` 선택 칸 `as_of_source`(`request`·`question`·`memory`·`default`, 우선순위 이 순서). `today`는 Asia/Seoul. 연도만 → 그 해 12-31, 연·월만 → 그 달 말일, 오늘을 넘으면 오늘, 미래 연도는 01-01. "개정 전"·"당시"는 `as_of`를 만들지 않는다(이력 도구) | `09-retrieval-agent.md` | DN-21 | |
| D-057 | P06 | 조합 노드 기본 모델은 Haiku 5.5로 시작한다. P08 골든셋에서 Sonnet 5.5와 1회 견줘 인용 탈락률 5%p 이상·정확성 0.05 이상·거짓 거절률 5%p 이상 중 하나라도 나쁘면 Sonnet으로 바꾸고 `docs/worklog.md`에 남긴다. 요청 수 일일 상한 시작값 `web.daily_requests_per_sub: 200`(Q18) | `09-retrieval-agent.md` · `12-eval.md` | DN-22 | |
| D-058 | P06 | 1차 `abort`는 `time_limit`만. LLM 호출 상한에 닿으면 조합으로 건너뛰고 근거 0이면 `final{cannot_answer, budget_exceeded}`. `token_budget`·`llm_calls` abort는 Q12부터 | `09-retrieval-agent.md` | DN-52 | |
| D-059 | P06 | `kb = compare`는 R07 전까지 `400 INVALID` | `09-retrieval-agent.md` · `11-web.md` | DN-53 | |
| D-060 | P06 | GR-15 최소형(P06: `search_clauses` 안 코드 조회 채널, 문서 단서가 있을 때만) → Q11 정식형(`match` 칸). GR-38: LiteLLM 계층은 R11, 모델 허용 목록 대조 코드는 P06(`rqa_common.models`, 목록 `config/models.yaml` `allowed[]`), 화면 바꾸기는 R14. 프롬프트 정본은 Git(Bedrock Prompt Management 안 만듦), 평가 기준선은 `eval/baselines/`에 커밋 | `09-retrieval-agent.md` · `10-graphrag-review.md` | DN-54 | |
| D-061 | P06 | `QueryPlan.sub_questions[]`에 선택 칸 `as_of`만 더한다 | `05-contracts.md` · `09-retrieval-agent.md` | DN-55 | |
| D-062 | P06 | 에이전트 안쪽 보강 채택(GR-18·23·25·26·30·31): 두 질의 합치기는 RRF(k = 60) · 출처별 문턱(`search.tau.rerank: 0.3`, `kb`·폴백은 τ 검사 없음) · 근거 묶음 단계 · 재시도 가능한 도구 오류는 `error`로 끝냄 · 한·영 두 번 조회는 Runtime 쪽 래퍼(도구 1회로 셈) · 같은 인자 재호출은 캐시 · 코드 검사는 기록 먼저 · 주입 방어(구분자 무해화·링크 끔·결정적 주입 테스트) | `09-retrieval-agent.md` · `10-graphrag-review.md` | DN-56 | |
| D-063 | P07 | `GET /api/clauses`는 1차 `?ver=`만. `?key=&as_of=`는 2차(Q15) | `11-web.md` | DN-23 | |
| D-064 | P07 | SPA 토큰은 Amplify v6 + `sessionStorage`(localStorage 금지). 수명 access·id 30분, refresh 8시간(Cognito 클라이언트 설정). 방어는 CSP·HTML 끔·짧은 수명 | `11-web.md` · `13-infra-security-ops.md` | DN-24 | |
| D-065 | P07 | `/stop` 소유 확인은 1차부터: Runtime 세션 헤더 값 = `sha256(sub + ":" + session_id)` hex. `final.citations[].n`에 없는 `[n]`은 버튼이 아니라 글자로 그린다 | `11-web.md` | DN-57 | |
| D-066 | Q15 | 관리 화면 모델은 2차에 보기만. `PUT /api/admin/models/{node}` 구현은 R14 | `11-web.md` | DN-58 | |
| D-067 | P08 | 골든셋 값은 공개 문서 원문으로만 만든 것만 커밋한다. 위치 `tests/golden/{qa,dates,parse}/`. `annotator`는 역할 값(`owner`)만. 이용 조건을 확인하지 못한 출처의 긴 원문은 넣지 않는다(파싱 골든 원문 범위는 DN-72) | `12-eval.md` | DN-25 | |
| D-068 | P08 | Q&A 골든셋 형식은 **JSONL** `tests/golden/qa/qa_gold.jsonl`(칸 이름은 받은 11, 한 줄 한 문항). 로더는 확장자로 YAML도 읽는다. 받은 11의 YAML 경로는 "위치(제안)"였고 v0.1·받은 P08 증거 명령이 JSONL이다 | `12-eval.md` | DN-59 | |
| D-069 | P08 | v0.1 대응: `number`·`definition`·`list` → `clause_search` · `compare` → `agency_compare` · `version` → `revision_history` · `refuse` → `no_answer`(골든 G18만) · 골든 G19 = `revision_history` + `subtype: false_premise`. 원래 값은 `subtype`. 건수는 파일 기준. 채점 프롬프트 `eval/prompts/grader.md`. 척도 0~2 유지. 변환 `eval/convert_v01.py`. gold 선택 칸 `locator: clause \| doc_meta` | `12-eval.md` | DN-60 | |
| D-070 | P08 | GR-27·34·35 채택: 골든 선택 칸 `expected_tools`·`expected_reason`·`expected_facts` · 거절 재현율과 거짓 거절률을 따로 잼 · 답 없음 문항 목표 6~8개(작성은 사람) · 날짜 골든 칸 단위 제외 `skip_fields` · 채점 JSON 실패는 1회 재시도 뒤 제외(`judge_errors`, 10% 넘으면 실행 실패) · 직전 실행 대비 `summary.delta`(같은 `golden_sha`) | `12-eval.md` | DN-61 | |
| D-071 | Q01 | 2차 순서는 Q01 → Q19(의존 우선). 의존을 어기지 않는 재배열은 결정 없이 가능 | `14-delivery-plan.md` | DN-62 | |
| D-072 | Q02 | Q02는 `same_label_policy`(`auto_r2`·`review`)를 둘 다 구현하고 기본은 `auto_r2`. Q15(검토함) PR에서 기본을 `review`로 바꾼다 | `06-collect-dates.md` | DN-26 | |
| D-073 | Q02 | S3 접두사 `review/`를 덧붙인다: `review/same_label/run_id={run_id}/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json`, 결정 뒤 90일 삭제 | `04-data-model.md` · `06-collect-dates.md` | DN-63 | |
| D-074 | Q06 | enum 값 추가는 MINOR 덧붙임(장부에 올림). 읽는 쪽은 모르는 enum 값에서 실패하지 않는다. `outline`·`parts_only`·`retrieve_more`·`review`는 쓰는 작업의 장부 행 | `05-contracts.md` | DN-27 | |
| D-075 | Q06 | KB 사이드카 2차 추가 칸은 `codes`·`dup_group`만 | `07-parse-ingest-kb.md` | DN-28 | 보정(D-102: 언제부터 Q11) |
| D-076 | Q09 | GR-09 채택: 무효화 뒤 "다시 잇기·구간 닫기"는 Q09에서 한다(R10에는 실행별 되돌리기·정정 알림만 남음). 줄어듦 가드는 직전 `presence.json` 대비 max(10%, 5행), 해제는 Glue 인자 `--allow_shrink "<사유>"` + 작업 로그 | `07-parse-ingest-kb.md` · `10-graphrag-review.md` | DN-29 | |
| D-077 | Q10 | GR-08 채택: `ABOUT` 판정은 같은 본문이면 승계, 판정 파일을 `kg/judgement/`에 남긴다. 모델: 제안 Haiku · 검증 Sonnet(SSM `/rqa/models/kg_propose`·`/rqa/models/kg_verify`) · Opus는 층별 50쌍 감사 1회(일치율 0.9 이상이면 유지, 미만이면 `UNSURE`만 Opus로 다시) | `08-graph.md` · `10-graphrag-review.md` | DN-30 | 보정(D-103: 샘플 범위만, Opus 감사는 X41) |
| D-078 | Q10 | 검토 "틀림" 간선은 지우지 않고 닫는다: `in_source = false` + `l3_status = human_rejected`(승인은 `human_verified`) + `kg.judgement`에 `WRONG` | `08-graph.md` | DN-31 | |
| D-079 | Q10 | GR-12 채택: `presence.json`은 S3에서 읽고 TTL 300초 캐시 + 번들 사본 폴백. 권한은 키 `kg/presence.json` 하나의 `s3:GetObject`. Q13 뒤 Runtime 권한은 뺀다 | `08-graph.md` · `10-graphrag-review.md` | DN-32 | |
| D-080 | Q10 | GR-04·06 채택: 시점 없는 노드는 `valid_from = 0`·`valid_to = 99991231`·`final`. 간선 TBox 키 `asOf` 4값(`both`·`src`·`dst`·`none`). `REFERENCES` 도착 판 = 인용 조항의 `valid_from`에 유효한 판 → 없으면 그 키의 가장 이른 판 → 없으면 ExternalRef(`props.dst_clause_key` 보존) | `08-graph.md` · `10-graphrag-review.md` | DN-64 | |
| D-081 | Q10 | `draft` 간선은 탐색·지도·존재표 수에서 뺀다(`edges_draft`로 수만) · `revision_chain`은 `in_source AND NOT draft`와 끝점 상태를 본다(1차부터) · `kg.judgement`는 `prompt_version`이 바뀌면 `UNSURE`·`WRONG`만 다시 판정 · 줄어듦 가드는 직전 존재표가 없거나 0이면 건너뜀 | `08-graph.md` · `10-graphrag-review.md` | DN-65 | |
| D-082 | Q11 | GR-21 채택: 중복 접기 기준을 글로 적고 `search_clauses` 선택 칸 `dup_members[]` | `09-retrieval-agent.md` · `10-graphrag-review.md` | DN-66 | |
| D-083 | Q12 | 순서는 Q12 → Q13. Q12 증거는 3종 + 시점 + 라우터 재현율로 하고, 영향도 1건과 `review` 등록 검증은 Q13 증거로 옮긴다 | `09-retrieval-agent.md` · `14-delivery-plan.md` | DN-67 | |
| D-084 | Q14 | GR-32 채택: Memory는 SUMMARIZATION을 끄고 답 본문을 저장하지 않는다. 평가·기계 클라이언트는 Memory를 건너뛴다 | `09-retrieval-agent.md` · `10-graphrag-review.md` | DN-33 | |
| D-085 | Q15 | 2차 화면은 받은 10 §8 표 기준 8개(Q15 7 + Q19 1) | `11-web.md` | DN-68 | |
| D-086 | Q17 | Trail 버킷은 2차 최종도 SSE-S3. 키 이동은 `profile = prodlike`일 때만. cdk-nag 예외에 사유 주석 | `13-infra-security-ops.md` | DN-34 | |
| D-087 | Q17 | CI 게이트(시작값, `eval.gate.*`): 같은 `golden_sha`의 직전 실행보다 r@5 적중 문항 2개 이상 감소 · 정답 인용률 < 0.7 · 거절 재현율 < 1.0 · 거짓 거절률 > 0.2 · promptfoo 실패 > 0 이면 실패. 인용 정확도 0.85·적절성 0.8은 기록만 | `12-eval.md` | DN-35 | 보정(D-102: 커밋한 기준선 파일 대비) |
| D-088 | Q17 | `cd.yml`·`eval.yml`은 수동 실행(`workflow_dispatch`, `main` ref)만. 배포 잡은 승인 환경, 평가 잡은 환경 없이. 머지 자동 배포는 없다 | `13-infra-security-ops.md` | DN-36 | |
| D-089 | Q18 | `export/{export_id}/…`는 30일 만료(context `s3_export_expire_days`) | `04-data-model.md` · `13-infra-security-ops.md` | DN-69 | |
| D-090 | Q19 | "화면에서 승인 → PR 후보"는 사람이 올릴 패치 글·링크와 결정 기록까지. 웹은 Git에 쓰지 않는다 | `11-web.md` | DN-37 | |
| D-091 | R | "검토함 버튼으로 실행"은 새 작업 **R19**(의존 Q09·Q15, `states:StartExecution` 한정) | `14-delivery-plan.md` | DN-70 | |
| D-092 | 각 작업 | DN에 없던 보강안도 채택한다: GR-02(조항 단위 유효 구간) · GR-11(조회 경로) · GR-16(검색 뒤 `meta.clause` 재확인) · GR-20(조각 머리 문장·헤더 제목) · GR-24(경로별 인용 검증) · GR-29(1차→2차 이음매) · GR-33(`sub`는 토큰에서만) · GR-36(구조 검사·순차 표본 판정) · GR-37(프롬프트 구조·일일 상한, 캐시는 실험) · GR-10. 유지: GR-13·22. 실험: GR-07 → X41 · GR-17 어휘 채널 → X42 · GR-19 → X43 · GR-27 도구 부분집합 → X44 | `10-graphrag-review.md` | GR | 보정(D-102: GR-37은 채택 + 실험 X19) |
| D-093 | P01 | 배포 수명: `make deploy`(순서대로 전부) · `make down`(Web·Ingest·Agent(+Observability)만 삭제, Security·Network·Data 유지) · `make down-all`(반출 뒤 Data·Network까지, Security는 전체 정리 때만) · `make pause`/`resume`(Scheduler 끔·웹 동시성 0·실행 중 SF 중지) · `make leftovers`(남은 리소스 조회) · `make user`(Cognito 첫 사용자). 전부 사람 실행. 일과 뒤 기본을 `down`으로 할지 `down-all`로 할지는 **DN-71**(정해지기 전 = `down`으로 설계하되 둘 다 구현) | `13-infra-security-ops.md` | 재검토 | 보정(D-100: 일과 뒤 기본 `make pause`, D-102: `export`·`restore` 포함) |
| D-094 | P02·P08 | 1차 수용 기준 보정: S1 = 자동 대상 성공 수 + 직접 주소·`manual_put`으로 8개 층 충족(수집 자동화율을 기록) · S2 = "`status`가 `NEW`·`CHANGED`·`UNCHANGED`인 행은 날짜 또는 `check_needed`" · r@5 분모 = 정답 문서가 적재된 검증 문항(분모 수를 함께 적고 10 미만이면 참고값) · KB 스모크 = 기관 층화 표본 20개 중 19개 이상 자기 1위 | `01-requirements.md` · `14-delivery-plan.md` | 재검토 | 보정(D-102: P03도 씀) |
| D-095 | P00~P05 | 재검토에서 채운 계약·데이터 세부(ID 정규식 한 모듈 `rqa_common.ids` · 조항 경로 문법 · `VER.status` 전이 · 레지스트리 트랜잭션 모양 · 마이그레이션 장부 `meta.schema_migration` · `doc_type` 5값 · CSV 표기 · 웹 오류 → 8종 표). 정본은 `04-data-model.md`·`05-contracts.md`·`07-parse-ingest-kb.md` | `04-data-model.md` · `05-contracts.md` · `07-parse-ingest-kb.md` | 재검토 | |
| D-096 | P06·P07 | 에이전트·웹 세부: LLM 호출에 `temperature`를 보내지 않는다(노드별 `effort` + 코드 검사) · 구조화 출력은 `LLM` 포트 `structured(schema)` 하나(강제 `tool_choice` 금지, jsonschema 검사 + 1회 재요청) · 상한 값(60초 · 라우터 마감 35초 · 도구 5회 · LLM 12회 등)은 `09-retrieval-agent.md` · Cognito 콜백 URL은 `RqaWeb`의 커스텀 리소스가 설정 · SPA 설정은 배포 때 만드는 `/config.json` · 화면 고정 문구(법률 자문 아님·수집 기준일) | `09-retrieval-agent.md` · `11-web.md` · `13-infra-security-ops.md` | 재검토 | |
| D-097 | 전 작업 | AI-DLC 진행 방식(작업별 scope 추천·시작 문구·`memory/project.md` 채움). 정본은 `14-delivery-plan.md` 9절 | `14-delivery-plan.md` | 재검토 | 대체(D-106: a의 진행은 `AGENTS.md` 6절. AI-DLC scope 추천은 b 몫) |
| D-098 | R·X | 실험·추가 작업 로드맵(X01~X40 판단, 새 실험 X41~, 새 작업 R19~, 릴리즈 구분 1차 끝 = `v0.1.0` · 2차 끝 = `v0.2.0`). 정본은 `14-delivery-plan.md` 11절·`17-experiments.md` | `14-delivery-plan.md` · `17-experiments.md` | 재검토 | 보정(D-103: X24는 합침, 채택 기준은 verified 30문항부터) |
| D-099 | P05 | **폐지된 규정도 폐지 전 시점 질의에 답한다**(옛 DN-14 (나), GR-05 A안). 폐지 문서의 판·조항은 KB 사이드카·`meta.clause`·`kg.node`에서 `doc_status = final` + `valid_to = 폐지일`로 구간만 닫는다. `withdrawn`은 레지스트리 DOC·LATEST(문서 상태)와 Regulation `props.lifecycle`에만. `notices[]`·`replaces`(D-045)는 함께 쓴다. 받은 03 `withdrawn` 값 규칙을 바꾸는 사람 승인 변경이라 `05-contracts.md` 덧붙이기 장부에 "값 규칙 변경" 행 | `07-parse-ingest-kb.md` · `08-graph.md` · `05-contracts.md` | DN-14 | |
| D-100 | P01 | **일과 뒤 기본은 `make pause`**(옛 DN-71 → (다), 사람 "추천대로"). 스택은 전부 남기고 Scheduler 끔·웹 동시성 0·실행 중 SF 중지. 오래 안 쓰면 반출 뒤 `make down-all`, `make down`은 고장·재설치용. 이유: `down`이 아끼는 돈은 거의 없고, 다시 만들면 Cognito `sub`·CloudFront 도메인·SSM 값이 바뀐다. 딸린 것: Cognito User Pool·그룹·앱 클라이언트는 `RqaData`로 · 모델 ID 정본은 `config/models.yaml`(SSM `/rqa/models/*`는 배포 때 생성, 바꾸려면 PR) · 쉬는 동안 상시 비용 월 4~8 USD 추정(H-41로 실측) | `13-infra-security-ops.md` · `03-architecture.md` | DN-71 | |
| D-101 | Q07 | **파싱 골든셋 원문**: H-28에서 이용 조건을 확인해 `sources.yaml` `license`에 적은 출처만 짧은 발췌, 그 밖(확인 전 포함)은 직접 쓴 합성 글(옛 DN-72 → 조건부 (나), 사람 "추천대로"). 이용 조건 판단 자체는 사람(H-28) | `12-eval.md` · `15-test-strategy.md` | DN-72 | |
| D-102 | 각 작업 | **정합성 보정(재검토 2)**: P04 의존 = P02(`P02 → (P03 ∥ P04)`) · Q18 의존 += Q12 · R01 의존 += Q10 · 배포 확인은 머지한 작업의 단계 S를 **다음 배포일**에(묶음 추천 P03·P05·P08 뒤) · 사람의 로컬 확인 배포는 `develop`에서도, `cd.yml` 배포는 `main`만 · 계약 값은 `04-data-model.md`(레지스트리 속성·clause_key·`.rN`·FAILED 주체)·오류 코드 표는 `05-contracts.md`가 정본 · CI 평가 게이트는 커밋한 `eval/baselines/qa_all.json` 대비 · Q09·R14·R19 scope `classic` · 구현 조각 PI-17(Q06)/PI-18(Q07) 분리 · 세부 96건은 각 영역 문서 "결정 반영" | 전 문서 | 재검토 2 | |
| D-103 | 각 작업 | **과도 정리(재검토 2)**, 범위는 그대로: 권한 경계 묶음·prodlike 키 대부분은 문서 표로만 · 2차 알람은 오류·실패·Budgets만(신선도 알람은 Scheduler 켤 때) · Q16 검정은 Wilson + 정확 McNemar만 · `app.feedback`·`RqaAccess` 삭제 · R12는 배포일 질문 전수 · ABOUT(Q10)은 샘플 범위만, 전체·Opus 감사는 X41 뒤 · Topic은 탐색 출발·도착만 · `budget_guard` 삭제 · 의미 기반 도구 검색은 X44 · 조건부 요청·재정규화는 Q04 · eCFR 어댑터는 입력 행이 생길 때 · GR-03 유사도 검사는 Q08 · 스키마 이력 검사기는 첫 MINOR PR · 실험 채택 기준은 verified 30문항부터 · X24는 합침(H-33) | 전 문서 · `17-experiments.md` | 재검토 2 | |

## 4. 구현 결정 (D-109~)

작업 카드를 구현하며 기준선 값을 보정하거나 기준선이 비워 둔 구현 값을 정한 것. 출처 **에이전트**는 D-108(상시 승인) 아래에서 정했고, 사람이 반대하면 새 D-번호로 바꾼다.

| D | 작업 | 결정 | 이유 | 출처 | 상태 |
| --- | --- | --- | --- | --- | --- |
| D-109 | P00 | **P00 구현 값**: ① mypy `python_version = "3.10"`(기준선은 `"3.9"`). 3.9 문법은 ruff `per-file-target-version = "py39"`(`common/`·`glue/`·`kg/`·`tests/unit/common/`)과 `make test-py39`(3.9.25 venv에서 py39 마커 테스트)가 지킨다 ② 3.9 venv의 pytest는 `8.4.2`(`Makefile` `PY39_PYTEST`) ③ 버전 핀 표(`03-architecture.md` 2.3절) ④ `make audit`(`pip-audit --strict --require-hashes` + `scripts/check_deps.py` 라이선스·금지 패키지 검사, LGPL 허용) ⑤ 테스트 폴더는 ruff `S105`·`S106`(가짜 비밀 문자열)을 끈다 ⑥ `tests/unit/contracts`는 `jsonschema`가 없으면 모듈째 건너뛴다(3.9 venv에서 `pytest -m py39 tests/unit`이 모으기 단계에서 깨지지 않게) ⑦ 도구 입력 스키마 검사는 `05-contracts.md` 1.3절대로 P06(`tools/gateway_tools.json`이 생길 때)에 만든다 | mypy 2.4.1이 "Python 3.9 is not supported"로 실행을 거부함(이 세션에서 확인). pytest 9는 3.9를 지원하지 않음. 나머지는 기준선이 이름만 정하고 값을 비운 곳 | 에이전트 | |
| D-110 | P01 | **P01 구현 값**: ① 핀 — `aws-cdk-lib==2.278.0`·`constructs==10.8.1`·`cdk-nag==3.1.0`(멤버 `infra/cdk`, 루트 그룹 `cdk`), CDK CLI `aws-cdk` 2.1149.0(`package.json`+잠금 파일), `psycopg[binary]==3.3.9`(dev), CI `pg` 이미지 `pgvector/pgvector:0.8.7-pg16`(digest 고정), Aurora `aurora_engine_version` 기본 `16.6`(`03-architecture.md` 2.3절) ② CDK 앱 명령 `uv run --locked --project ../.. --group cdk python app.py`(멤버 폴더에서는 루트 그룹이 안 보여서) · `Ctx.from_node` ③ layer `base`는 끌 수 없다(없으면 synth 실패, 13 2.2절 규칙 7 — 기준선에 없던 규칙) ④ 네트워크 — 보안 그룹 실제 이름 `rqa-aurora`(AWS가 `sg-` 접두 이름을 거부), 라우팅 테이블은 서브넷마다 1개(L2 기본, 기준선은 1개), 서브넷 CIDR은 L2 값을 덮어씀, AZ는 context 리전 + `a`·`c`(`fromLookup` 없음), `restrict_default_security_group=False`(켜면 커스텀 리소스 Lambda·역할이 생김) ⑤ cdk-nag 3.x는 위반이 있으면 synth를 실패시키므로 `nag_level=warn`은 결과를 출력하고 성공을 돌려주는 래퍼(`nag.WarnOnly`). 예외는 `Validations.acknowledge`(사유 필수). DDL·Provider Lambda의 런타임 최신화 규칙(L1)은 Python 3.12 고정(2.3절)이라 예외로 둠 ⑥ `AuroraDdl` — Provider 프레임워크 + 핸들러 Lambda(Python 3.12·arm64·900초), 번들은 synth 때 `build/lambda/aurora-ddl/`에 만든다(Docker·pydantic 없이 `rqa_cdk`·`rqa_common` 일부·`db/migrations`). DB 사용자 5개는 핸들러가 시크릿 값으로 `CREATE/ALTER ROLE`(비밀번호는 `[A-Za-z0-9]{16,128}`만, 시크릿은 `exclude_punctuation`), GRANT는 마이그레이션 `0009_grants`. 마스터는 Aurora 관리형 시크릿(사용자 `rqa_master`) ⑦ 마이그레이션 파일 날짜 `20261206`, 번호 0001~0006·0009(0007·0008은 P04 몫으로 비움), 장부 행은 롤백 때 먼저 지운다(0001 롤백이 `meta`를 지우므로) ⑧ 배포 수명 대상 9개(`outputs`·`env`·`deploy`·`pause`·`resume`·`down`·`down-all`·`leftovers`·`user`)를 P01이 `scripts/ops.sh`로 모두 정의(기준선은 P02·P05·P06·P07에 나눔). 아직 없는 리소스는 건너뛰고, `down-all`은 `make export`(P05) 전에는 `NO_EXPORT=1`이 있어야 돈다 ⑨ mypy strict 대상에 `rqa_cdk` 추가 · `make test-pg`(커버리지 설정 `tests/pg.coveragerc`, `pg_local`·`migrate` 80%) · `check-policy.sh` 7번(`cdk.context.json`·`cdk-outputs*.json`·`*.local.json`) · CloudTrail 버킷 이름 `rqa-trail-{account}`(S3 이름 규칙대로, 기준선은 이름 없음) | 모두 이 세션에서 synth·테스트로 확인한 제약 또는 기준선이 값을 비운 곳. ①의 Aurora 버전 지원과 ⑥의 Data API·관리형 시크릿 조합은 배포 전 확인 못 함(H-57 · H-59) | 에이전트 | |
| D-112 | P02 | **P02 구현 값**(기준선이 값을 비웠거나 이 세션 테스트·synth로 확인한 제약): ① 매니페스트 — 항목 칸 덧붙임(D-102)으로 첫 MINOR 올림: `manifest.schema.json` `x-schema-version` `1.1`, finalize·`manual_put`이 쓰는 `schema_version`도 `1.1`(06 6.4절의 `"1.0"`을 고침), 옛 사본 `contracts/examples/history/manifest@1.0.*`과 검사기 `scripts/contract_compat.py`(05 1.3절) ② 법령 API — 주소는 `sources.yaml` `api.base_url`에서만(지어내지 않음, H-61). 비면 `BLOCKED`(`api_not_configured`, 덧붙인 reason). 판 쌍이 없고 같은 법령 ID의 판만 여럿이면 공포일이 가장 늦은 판, 서로 다른 ID가 여럿일 때만 `api_ambiguous`. 요청 파라미터·응답 이름은 `TODO(H-29)` ③ `raw/`·사이드카는 판 대상(`regulation`·`version_of`)의 `NEW`·`CHANGED`만. `list_page`·`not_a_regulation`은 `DOC` 비교 값만 ④ `link_rule_missing`은 링크 단계도 직접 주소도 없을 때만. 사람이 고른 본체(`docs[].url`)·링크 단계 본체가 HTML이면 8.1절 `html_disguise` 격리 ⑤ `sources.schema.json`은 모르는 키를 오류로(`additionalProperties: false`, 06 3.1절 — 05의 일반 읽기 규칙 예외) ⑥ 레지스트리 — `version_of` 행은 늘 과거 판 꼴. 중복 = 실패한 조건이 판 Put뿐(더 새 판 꼴은 이미 그 판을 가리키는 `LATEST` Put 포함)이고 판 Put이 `ConditionalCheckFailed` → `UNCHANGED`로 그 판을 가리킴. 그 밖의 취소는 `ERROR`(`registry_conflict`). `backfill.versions`는 스키마만 받고 P02에서 처리하지 않음 ⑦ zip 번들 — `scripts/build_lambdas.py`, 4개 함수가 같이 쓰는 `build/lambda/collect` 1개, 플랫폼 `aarch64-manylinux_2_28`(pillow에 manylinux2014 aarch64 휠이 없음, 03 3.3절 고침), `make deploy`도 먼저 `build-lambdas` ⑧ IAM — `TransactWriteItems`는 IAM 액션이 아니라 항목 작업(`GetItem`·`Query`·`PutItem`·`UpdateItem`·`ConditionCheckItem`)으로 주고, 없는 robots 사본의 404를 위해 `s3:ListBucket`(접두 `staging/crawl/*`). `rqa-sfn-collect`는 1차 inline Map이라 S3·KMS 없음(13 5.1절 고침). SF 로그·X-Ray는 Q18까지 끔(cdk-nag 예외, 사유 기록) ⑨ ASL — SF Catch가 돌려준 행은 finalize가 `ERROR`(`lambda_error`)로 레지스트리에 기록, `result_code = COLLECT_FAILED`면 실행도 `Fail`, `dup_of` 복사본은 매니페스트에 넣지 않음, CLI `plan --no-ingest`(`rqa-ingest`가 생기는 P05 전) ⑩ CDK context `map_concurrency`(1..40)·`collector_contact`(한 줄·괄호 없음·200자 이하)를 `Ctx`에. `RQA_COLLECTOR_CONTACT`는 값이 있을 때만 환경 변수로 ⑪ `manual_put` — 묶음 결과를 `staging/crawl/run_id=…/manual/`에 남겨 `--emit-manifest`가 묶음 매니페스트를 씀, 이미 있는 `--run-id`에는 더함, `--file`은 작업 폴더 안만 ⑫ `allowed_domains` 밖 호스트는 robots를 읽지 않고 다운로드가 `QUARANTINED`(`domain`) ⑬ `make test-py39`는 `tests/unit/ingest`를 모으지 않음(3.12 코드), `lint-md`는 `infra/cdk/cdk.out` 제외 | 기준선이 비운 값이거나, 기준선 값대로는 동작하지 않음을 이 세션에서 확인(⑦ 휠 없음 · ⑧ IAM 액션 없음). AWS 위의 동작(번들 import·IAM·`.sync`)은 배포 전 확인 못 함(H-62 · H-63) | 에이전트 | |
