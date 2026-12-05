# AGENTS.md — aidlc_workshop 개발 지침

이 리포에서 일하는 AI 에이전트(Claude Code)와 사람이 따르는 지침. **에이전트 지침은 이 파일 한 곳**(`CLAUDE.md`가 import).

- 무엇: 동률의 **1인 개인 프로젝트**. AI-DLC **v2(2.11.3)**를 **VS Code + Claude Code**로 돌려 개발한다. 협업자 없음, Kiro 안 씀.
- 제품: **rqa — 외부 규제 문서 Q&A**(규제 사이트 수집 → 날짜·개정 이력 → 조항 파싱 → 검색·그래프 → 에이전트 → 웹 채팅 → 평가). 받은 설계 묶음 원본은 `inputs/`(보존, D-104), 사람용 요약은 `docs/overview.md`, 규칙은 7절 (D-015).
- **작업 규칙(브랜치·커밋·PR·머지·릴리즈)의 원천은 [`CONTRIBUTING.md`](CONTRIBUTING.md)**. 여기에 다시 쓰지 않는다.
- 이어서 작업할 때 읽는 순서: 이 파일 → [`agent-docs/PROGRESS.md`](agent-docs/PROGRESS.md)(현재 상태) → [`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md) 맨 위 색인 → 설계·구현 일이면 [`agent-docs/design/README.md`](agent-docs/design/README.md)(설계 기준선, D-018 · D-019)와 [`00-conventions.md`](agent-docs/design/00-conventions.md)(ID·이름 규칙, D-020), 받은 원문은 [`inputs/README.md`](inputs/README.md) → 필요하면 [`agent-docs/INDEX.md`](agent-docs/INDEX.md)(문서·코드 지도).
- AI-DLC 설치가 `.gitignore`에 `BEGIN AI-DLC` 블록을 붙인다. 표시(marker) 블록 안은 AI-DLC 것이라 고치지 않는다.

## 1. AI-DLC와 이 지침의 관계

| 상황 | 따를 것 |
| --- | --- |
| `/aidlc` 워크플로 진행 중 | AI-DLC 규칙(`.claude/`, `aidlc/spaces/default/memory/`)이 우선. 단계·스코프·게이트를 이 리포가 따로 정의하지 않는다 |
| 리포 운영(문서·CI·설정·브랜치) | 이 파일 + `CONTRIBUTING.md` |
| 설치·사용·버전 올리기 | [`docs/guide/aidlc-setup.md`](docs/guide/aidlc-setup.md) |

- AI-DLC 런타임(`.claude/`의 agents·hooks·skills·tools·rules·knowledge·sensors·scopes, `.claude/CLAUDE.md`, `.claude/settings.json`)은 **공식 릴리스 그대로** 두고 고치지 않는다. 버전 교체는 `chore/aidlc-<버전>` PR로만.
- 프로젝트 규칙·메모는 `aidlc/spaces/default/memory/project.md`(AI-DLC가 매 단계 읽음). 리포 운영 규칙은 거기 말고 여기.
- 산출물은 `aidlc/spaces/default/intents/<YYMMDD>-<label>/`(`aidlc-state.md`, `audit/`, `<phase>/<stage>/`). 사람 답·승인 기록이라 손으로 고치지 않는다.
- 받은 설계 문서는 `inputs/`(공개용 판, D-016). 넣은 뒤로는 고치지 않는다. 받은 문서와 이 리포 정책이 다르면 이 리포 정책(차이표 `inputs/README.md` 2절).

## 2. 원칙

- 기술 스택은 **확정됐다**(D-021: Python·uv·AWS CDK(Python)·서울 리전 서버리스, 값은 `agent-docs/design/03-architecture.md` 2절). 스택 전용 파일(매니페스트·빌드 설정)은 **P00 intent에서 만든다** — 그 전에는 만들지 않는다. P00에서 CI 빌드 잡·Dependabot·`.gitignore`·`.env.example`을 함께 맞춘다.
- 정해진 설계 값은 `agent-docs/DECISIONS.md`(D-022~)와 기준선 문서에 있다. 문서가 답한 것은 다시 묻지 않고, 바꾸려면 새 D-번호로.
- 사용자 식별·권한·비밀 처리처럼 안전에 걸리는 규칙은 코드 한 곳에만(모듈·어댑터 하나).
- 파일 경로를 입력으로 받는 코드는 작업 폴더 안인지 검증한다.

### 2.1 Node.js (쓰게 되면)

`node2shell`(CVE-2026-111497) 때문에 형제 리포와 같은 기준: Node **24.22.2** 고정(`.nvmrc`, Dockerfile `node:X.Y.Z`, CI `node-version-file`), 하한 24.22.1, npm **12.2.1 이상**. 떠다니는 태그(`24`, `lts`) 금지. 설치 스크립트가 필요한 의존성은 `package.json` `allowScripts`에 사람 확인 뒤 승인.

## 3. 금지 사항

- **이 리포는 Public**: 회사 정보, 사내 시스템명·URL·계정, 실데이터를 코드·문서·커밋에 넣지 않는다. 데이터·예시는 전부 가짜.
- `.env`·API 키·AWS 키·토큰 커밋 금지(`.env.example`만). AWS 계정 ID는 예시 `111111111111`·`123456789012`만. `bash scripts/check-policy.sh`와 CI gitleaks가 검사.
- **사람 승인 장치를 우회하지 않는다**: AI-DLC 질문·게이트에 사람 대신 답하거나 승인하지 않고, 승인 메시지를 만들어 넣지 않는다. 승인 우회 변수(`AIDLC_SKIP_*`, `AIDLC_DISABLE_*`, `AIDLC_UNATTENDED`)를 설정하지 않는다(`.claude/settings*.json`의 `env` 포함). AI-DLC 훅을 끄지 않는다. 개발 에이전트를 전체 자동 승인 모드(`--dangerously-skip-permissions` 등)로 돌리지 않는다.
- `main` 직접 push 금지, 모든 공유 브랜치 force push 금지.
- 생성·테스트 코드에서 허가 없는 외부 호스트를 부르지 않는다(공식 예제는 근거를 문서에 적고 예외). AI-DLC MCP 서버는 꺼 둔 상태(`--mcp none`)가 기본.
- 이 세션에서 확인하지 않은 것을 "확인함"이라 쓰지 않는다. 미확인은 `HANDOFF.md`에 "할 일 → 체크 조건" 한 줄.

## 4. 문서 규칙

| | 사람용 | 에이전트용 | 받은 원본 | 기록용 |
| --- | --- | --- | --- | --- |
| 위치 | 루트 `README`·`CONTRIBUTING`·`HANDOFF`·`DECISIONS-NEEDED`·`CHANGELOG`·`SECURITY`, `docs/`(사람용만: `overview`·`STRUCTURE`·`guide/`) | `AGENTS.md`, `agent-docs/` | `inputs/` (D-104) | `archive/` |
| 넣는 것 | 확인·결정·실행·따라하기·요약 | 현재 상태·결정·설계·코드 지도 | 처음 받은 설계 묶음·골든셋 | 끝난 계획·리뷰·대체된 문서 |
| 쓰는 법 | 핵심 먼저, 표·짧은 문장, 번호 절차·명령·정상 신호. 내용은 빠뜨리지 않는다. 설명은 필요할 때만 | 토큰 적게: 표·목록, 한 곳만 원천, 근거(파일:행·D-번호)는 정확히 | 고치지 않음(새 판은 `_MMDD`로 추가) | 당시 상태 그대로(고치지 않음) |

- **사람이 매번 보는 문서는 루트 2개**: `HANDOFF.md`(확인할 것)·`DECISIONS-NEEDED.md`(정할 것: 선택지·추천·이유·결정 칸). 다른 문서에서 생긴 확인·결정은 이 둘에 올리고 원래 문서는 가리키기만. 정해지면 `agent-docs/DECISIONS.md`에 D-번호로 기록하고 행을 지운다.
- 사람이 채울 칸이 있는 문서는 맨 위에 "✍️ 직접 채울 항목".
- 번호 규칙은 [`agent-docs/design/00-conventions.md`](agent-docs/design/00-conventions.md) 하나: 결정 `D-nnn` · 사람이 정할 것 `DN-nn` · 사람이 확인할 것 `H-nn` · 위험 `RISK-nn` · 작업 `P·Q·R·X`. 문서별 번호(`OQ-1` 등)를 새로 만들지 않고, 새 항목은 그 문서 9절대로 번호를 받는다.
- 문서를 추가·삭제·이동하면 `docs/STRUCTURE.md`(사람용) · `agent-docs/INDEX.md`(에이전트용) · README "문서" 절을 함께 고친다.
- 설계 기준선의 범위·순서·구성·운영 명령이 바뀌면 사람용 요약 `docs/overview.md`도 같은 PR에서 고친다.
- 끝난·대체된 문서는 지우지 않고 **옛 경로 앞에 `archive/`를 붙인 자리로 `git mv`**, `archive/README.md`에 한 줄.
- 한 일은 `CHANGELOG.md` "미배포"(사람용)와 `agent-docs/PROGRESS.md`("최근 변경" 10줄만 유지)에.
- 날짜·일정은 쓰지 않는다(지난 실행 날짜·문서 기준일은 됨).
- 코드 식별자·주석은 영어, 문서는 한국어.

## 5. 검사

| 시점 | 명령 |
| --- | --- |
| 커밋 | `pre-commit`(비밀·금지 파일)·`commit-msg`(형식) 훅 — clone마다 `git config core.hooksPath .githooks` |
| push 전 | `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` (+ P00 뒤에는 `make check`, AI-DLC는 `bun .claude/tools/aidlc.ts --doctor`) |
| PR | CI `policy`·`pr-rules` 초록 |

- 안전 규칙(비밀 패턴·승인 우회 변수·브랜치 규칙)을 바꾸면 `scripts/` 검사도 함께 고치고, 일부러 어긴 예로 실패하는지 확인한다.
- 비용이 드는 모델·클라우드 호출 테스트보다 mock 테스트 우선.
- 테스트에 `.only(`·조건 없는 `.skip(` 금지.

## 6. 클라우드 세션 에이전트

- 세션이 정해 준 `claude/…` 브랜치를 그대로 쓴다(PR 제목 접두사로 종류). 여러 대화에 걸친 일은 같은 브랜치에서 잇는다.
- 문서만·작은 수정은 `CONTRIBUTING.md` 2.3 절차로 `develop`에 직접 push할 수 있다. 사람이 "push는 확인 후"라고 하면 따른다. 기능은 PR(사람이 요청할 때 만든다).
- 거절되면 멈추고 사람에게 알린다. 코드가 든 브랜치는 사람이 정하기 전에 지우지 않는다.
- 클라우드 세션은 `/aidlc` 워크플로를 사람 대신 진행하지 않는다(질문·게이트는 VS Code에서 사람이).

## 7. rqa 프로젝트 규칙

받은 `kickoff/CLAUDE_draft.md`와 `design/13_personal_overrides.md` 2절을 이 리포 정책에 맞춰 옮긴 것. AI-DLC용 같은 내용은 `aidlc/spaces/default/memory/project.md`.

| 주제 | 규칙 |
| --- | --- |
| 설계 근거 | `agent-docs/design/`(설계 기준선, D-018) → `inputs/design/` 13 → 14 → `DECISIONS_FOR_DONGRYUL.md` 0절 → `12_rulings.md` → 03·04·05 → 나머지. 받은 문서는 참고, 계약 본문(DDL·JSON Schema)은 받은 03·04 그대로. intent의 설계 단계 산출물(`aidlc/`)이 그 intent의 정본이고, 기준선과 다르게 정해지면 같은 PR에서 기준선을 고친다 |
| 범위 | 1차 + 2차 전부(P00~P09 → Q01~Q19), 그다음 3차(R01~R19), 실험 X는 Q19 뒤 선택(`agent-docs/design/17-experiments.md`). 1차·2차는 만드는 순서 |
| 계약 | ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸은 덧붙이기만. 바꿔야 하면 코드를 쓰지 말고 묻는다 |
| 공개 리포 | 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일·비밀값·조직 이름·비공개 데이터 금지. `cdk.context.json`·`cdk-outputs.json`·`*.local.json` 커밋 금지. 수집 원문은 S3에만, 픽스처는 짧은 발췌 |
| AWS | 에이전트는 호출·배포하지 않음(코드·단위 테스트·`cdk synth`까지). 배포는 사람이 로컬(WSL). Actions에는 OIDC만 |
| 외부 사이트 | 규제 사이트는 자동 테스트에서 부르지 않음(`tests/live`는 수동). robots Disallow는 막음(예외는 Q02 이후 사유를 적어 PR로만) |
| 진행 | intent 하나 = `<종류>/<작업 ID 소문자>-<이름>` 브랜치 하나(예 `feat/p02-collect`) = PR 하나(`develop` 대상). `/aidlc --scope …`는 사람이 VS Code에서(scope 추천·시작 문구는 `agent-docs/design/14-delivery-plan.md` 9절) |
| 보고 | 답·PR 본문은 한국어, 결론 먼저, 확인한 사실과 추정을 나눠 적는다. 보고 4칸: 한 일 / 못 한 일 / 설계와 다르게 한 곳 / 다음에 넘길 것 |
