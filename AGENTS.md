# AGENTS.md — aidlc_workshop 개발 지침

이 리포에서 일하는 AI 에이전트(Claude Code)와 사람이 따르는 지침. **에이전트 지침은 이 파일 한 곳**(`CLAUDE.md`가 import).

- 무엇: 동률의 **1인 개인 프로젝트**. **AI-DLC 없이** Claude Code(클라우드 세션·로컬)로 개발하는 리포다(D-105). AI-DLC로 같은 제품을 만드는 쪽은 별도 비공개 리포 `smart1642/rqa-aidlc`(b)이고, 이 리포(a)와 산출물을 섞지 않는다. 리포 이름의 `aidlc`는 옛 이름이 남은 것이다.
- 제품: **rqa — 외부 규제 문서 Q&A**(규제 사이트 수집 → 날짜·개정 이력 → 조항 파싱 → 검색·그래프 → 에이전트 → 웹 채팅 → 평가). 받은 설계 묶음 원본은 `inputs/`(보존, D-104), 사람용 요약은 `docs/overview.md`, 규칙은 7절 (D-015).
- **작업 규칙(브랜치·커밋·PR·머지·릴리즈)의 원천은 [`CONTRIBUTING.md`](CONTRIBUTING.md)**. 여기에 다시 쓰지 않는다.
- 이어서 작업할 때 읽는 순서: 이 파일 → [`agent-docs/PROGRESS.md`](agent-docs/PROGRESS.md)(현재 상태) → [`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md) 맨 위 "현재 전제"와 색인 → 설계·구현 일이면 [`agent-docs/design/README.md`](agent-docs/design/README.md)(설계 기준선, D-018 · D-019)와 [`00-conventions.md`](agent-docs/design/00-conventions.md)(ID·이름 규칙, D-020), 받은 원문은 [`inputs/README.md`](inputs/README.md) → 필요하면 [`agent-docs/INDEX.md`](agent-docs/INDEX.md)(문서·코드 지도).

## 1. 리포 분리와 설계 고정 (D-105)

| 항목 | 내용 |
| --- | --- |
| 출발점 | 두 리포 모두 `develop` 커밋 `ed4c28f`(설계 기준선 확정 + 문서 정리, 태그 `design-baseline-v1`)에서 갈라졌다 |
| a (이 리포) | AI-DLC 없음. 설계 기준선(`agent-docs/design/`)이 **유일한 정본**. 작업 흐름은 6절 |
| b (`rqa-aidlc`) | AI-DLC v2로 개발. 그 리포의 규칙을 따른다. 이 리포에서 b를 고치지 않는다 |
| 설계 고정 | 기능·계약·범위·순서·스택 등 **전체 방향은 두 리포 모두 기준선 그대로**. 리포마다 다른 것은 환경(AWS 계정·개발 도구·진행 방식)뿐이고, 그건 각 리포 결정으로 덧붙인다 |
| 서로 옮기기 | 한쪽에서 찾은 수정을 다른 쪽에 자동으로 옮기지 않는다. 옮길 때는 사람이 정한다 |
| AWS | 두 리포는 AWS 계정을 따로 쓴다. 리전은 둘 다 서울(리랭크만 도쿄), 이름 규칙은 기준선 그대로 |

## 2. 원칙

- 기술 스택은 **확정됐다**(D-021: Python·uv·AWS CDK(Python)·서울 리전 서버리스, 값은 `agent-docs/design/03-architecture.md` 2절). 빌드 바닥은 P00이 만들었다: 루트 `pyproject.toml`(uv 작업 공간)·`uv.lock`·`Makefile`·`common/`(`rqa_common`)·`contracts/`·CI 잡 `build-test`·`py39`. 버전 핀은 `03-architecture.md` 2.3절, 바꿀 때는 `uv.lock`·`common/constraints-glue.txt`·그 표를 같은 PR에서(D-109).
- 설정은 주입한다(하드코딩 금지, `03-architecture.md` 4.2절): 리소스 이름·ARN은 `rqa_common.config.settings()`, 숫자 기준은 `config/thresholds.yaml`(`thresholds()`, 모르는 키는 `ConfigError`), 번들 안 파일은 `bundle_path()`, 어댑터는 `ports.runtime()`. 계정 ID·리전·ARN·버킷/테이블/시크릿 이름·모델 ID를 코드에 쓰지 않는다.
- 정해진 설계 값은 `agent-docs/DECISIONS.md`(D-022~)와 기준선 문서에 있다. 문서가 답한 것은 다시 묻지 않고, 바꾸려면 새 D-번호로.
- 사용자 식별·권한·비밀 처리처럼 안전에 걸리는 규칙은 코드 한 곳에만(모듈·어댑터 하나).
- 파일 경로를 입력으로 받는 코드는 작업 폴더 안인지 검증한다.

### 2.1 Node.js (쓰게 되면)

`node2shell`(CVE-2026-111497) 때문에 형제 리포와 같은 기준: Node **24.22.2** 고정(`.nvmrc`, Dockerfile `node:X.Y.Z`, CI `node-version-file`), 하한 24.22.1, npm **12.2.1 이상**. 떠다니는 태그(`24`, `lts`) 금지. 설치 스크립트가 필요한 의존성은 `package.json` `allowScripts`에 사람 확인 뒤 승인.

## 3. 금지 사항

- **이 리포는 Public**: 회사 정보, 사내 시스템명·URL·계정, 실데이터를 코드·문서·커밋에 넣지 않는다. 데이터·예시는 전부 가짜.
- `.env`·API 키·AWS 키·토큰 커밋 금지(`.env.example`만). AWS 계정 ID는 예시 `111111111111`·`123456789012`만. `bash scripts/check-policy.sh`와 CI gitleaks가 검사.
- 비밀값을 코드·로그·테스트에 넣지 않는다(테스트는 가짜 값). 에이전트는 `.env*` 파일을 읽지 않는다.
- 쓰지 않는 것(`03-architecture.md` 2.4절): NAT·IGW·인터페이스 엔드포인트 · OpenSearch · Neptune · Aurora DSQL · ECS/Fargate · ALB · BDA · LibreOffice · PyMuPDF(AGPL) · HWPX XML 직접 파싱 · 장기 액세스 키 · Bedrock Prompt Management. GPL·AGPL 의존성은 `make audit`(`scripts/check_deps.py`)가 막는다.
- **사람 승인을 건너뛰지 않는다**: 6절의 계획 승인·구현 지시 없이 코드를 쓰거나 PR을 머지하지 않고, 승인 메시지를 만들어 넣지 않는다. 개발 에이전트를 전체 자동 승인 모드(`--dangerously-skip-permissions` 등)로 돌리지 않는다.
- `main` 직접 push 금지, 모든 공유 브랜치 force push 금지.
- 생성·테스트 코드에서 허가 없는 외부 호스트를 부르지 않는다(공식 예제는 근거를 문서에 적고 예외).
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
| 처음·의존성 바뀐 뒤 | `make sync`(= `uv sync --locked --all-groups`) |
| 커밋 | `pre-commit`(비밀·금지 파일)·`commit-msg`(형식) 훅 — clone마다 `git config core.hooksPath .githooks` |
| push 전 | `make check`(= `lint` · `typecheck` · `test`(커버리지 80%) · `contracts` · `synth` · `check-policy` · `lint-md`). `common/`·`glue/`·`kg/`를 고쳤으면 `make test-py39`도 |
| 의존성을 바꾼 PR | `make audit`(`pip-audit` + 라이선스, 네트워크 필요) |
| PR | CI `policy`·`pr-rules`·`build-test`·`py39` 초록 |

- 대상 목록은 `make help`. 정본은 `03-architecture.md` 7.3절.

- 안전 규칙(비밀 패턴·브랜치 규칙)을 바꾸면 `scripts/` 검사도 함께 고치고, 일부러 어긴 예로 실패하는지 확인한다.
- 비용이 드는 모델·클라우드 호출 테스트보다 mock 테스트 우선.
- 테스트에 `.only(`·조건 없는 `.skip(` 금지.

## 6. 작업 흐름 (D-106 · D-108)

> **지금은 상시 승인(D-108)**: 사람이 "순서대로 개발, PR·머지까지 자동"을 지시했으므로 ②·③·⑤는 그 지시로 갈음한다. 계획은 PR 본문에 적는다. 커밋은 자잘하게, PR은 카드 하나 이상 묶어서, 머지는 Merge commit(D-111). 계약·범위 변경, 새 사람 결정, H-번호 확인·승인 값, 배포·실제 실행은 여전히 사람 몫이다.

작업 카드(`agent-docs/design/14-delivery-plan.md`의 P·Q·R·X) 하나를 아래 순서로 진행한다. **사람 승인은 ②·③ 두 곳**이고, 그 전에는 다음 단계로 가지 않는다.

| # | 누가 | 할 일 | 끝나는 조건 |
| --- | --- | --- | --- |
| ① | 에이전트 | 카드·기준선·관련 D-번호를 읽고 **계획**을 사람에게 보인다: 목표 · 바꿀/만들 파일 · 테스트(무엇을 어떻게 증명하는지) · 기준선과 다르게 할 곳(있으면 이유) · 사람이 정할 것 · 사람이 할 일(배포·실행 등) | 계획을 보임. 코드는 쓰지 않음 |
| ② | 사람 | 계획을 승인하거나 고칠 곳을 말한다 | "승인" |
| ③ | 사람 | 구현을 지시한다(②와 같은 메시지여도 됨) | "구현해" 등 명시 지시 |
| ④ | 에이전트 | 작업 브랜치(`<종류>/<작업 ID>-<이름>`, 클라우드 세션은 세션 브랜치)에서 구현 + 테스트 → 5절 검사 → PR(`develop` 대상) | CI 초록, 보고 4칸 |
| ⑤ | 에이전트(사람 지시) | 사람이 머지를 지시하면 Merge commit으로 머지(D-111) | `develop`에 반영 |
| ⑥ | 사람 | 구현 결과 **실행**(로컬 실행·배포·배포 확인)은 사람이 한다. 에이전트가 배포·실제 AWS 실행을 어디까지 할지는 DN-73(정해지기 전에는 7절 "AWS" 그대로) | `HANDOFF.md`에 결과 |

- 계획이 기준선과 어긋나야 하면(계약·범위 변경) 구현하지 말고 묻는다(7절 "계약").
- 진행 중 사람이 정해야 할 것이 생기면 멈추고 묻는다. 답을 추측해 진행하지 않는다.
- 세션이 정해 준 `claude/…` 브랜치를 그대로 쓴다(PR 제목 접두사로 종류). 여러 대화에 걸친 일은 같은 브랜치에서 잇는다.
- 문서만·작은 수정은 `CONTRIBUTING.md` 2.3 절차로 `develop`에 직접 push할 수 있다. 사람이 "push는 확인 후"라고 하면 따른다.
- 거절되면 멈추고 사람에게 알린다. 코드가 든 브랜치는 사람이 정하기 전에 지우지 않는다.

## 7. rqa 프로젝트 규칙

받은 `kickoff/CLAUDE_draft.md`와 `design/13_personal_overrides.md` 2절을 이 리포 정책에 맞춰 옮긴 것.

| 주제 | 규칙 |
| --- | --- |
| 설계 근거 | `agent-docs/design/`(설계 기준선, D-018, **유일한 정본**) → `inputs/design/` 13 → 14 → `DECISIONS_FOR_DONGRYUL.md` 0절 → `12_rulings.md` → 03·04·05 → 나머지. 받은 문서는 참고, 계약 본문(DDL·JSON Schema)은 받은 03·04 그대로. 기준선과 다르게 정해지면 새 D-번호와 함께 같은 PR에서 기준선을 고친다 |
| 범위 | 1차 + 2차 전부(P00~P09 → Q01~Q19), 그다음 3차(R01~R19), 실험 X는 Q19 뒤 선택(`agent-docs/design/17-experiments.md`). 1차·2차는 만드는 순서 |
| 계약 | ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸은 덧붙이기만. 레지스트리 키·Aurora 테이블·컬럼·KB 메타데이터 필드도 계약이다. 새 필드는 선택 필드로 더하고 `schema_version` MINOR를 올린다(`05-contracts.md` 10·11절). 바꿔야 하면 코드를 쓰지 말고 묻는다 |
| 값 만들기 | LLM은 날짜·ID·SQL을 만들지 않는다. 시간·상태 필터는 도구 코드가 강제한다. 설계와 코드가 다르면 먼저 묻는다. (확인 필요)인 AWS 속성은 추측하지 않고 `TODO(확인 필요)` + 설정값. 시작값(`thresholds.yaml`)을 바꾸면 `docs/worklog.md`에 값과 이유 |
| 테스트 폴더 | `rqa_common`·`ingest`·`tools`·`agent`·`glue`·`eval` 테스트는 `tests/unit/`, 패키지별 테스트는 그 폴더(`kg/tests/` · `web/api/tests/` · `infra/cdk/tests/`). 3.9에서도 돌 테스트는 `pytestmark = pytest.mark.py39`. 실사이트·실AWS는 `tests/live`(수동) |
| 공개 리포 | 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일·비밀값·조직 이름·비공개 데이터 금지. `cdk.context.json`·`cdk-outputs.json`·`*.local.json` 커밋 금지. 수집 원문은 S3에만, 픽스처는 짧은 발췌 |
| AWS | 에이전트는 호출·배포하지 않음(코드·단위 테스트·`cdk synth`까지). 배포는 사람이 로컬(WSL). Actions에는 OIDC만 |
| 외부 사이트 | 규제 사이트는 자동 테스트에서 부르지 않음(`tests/live`는 수동). robots Disallow는 막음(예외는 Q02 이후 사유를 적어 PR로만) |
| 진행 | 작업 카드 하나 = `<종류>/<작업 ID 소문자>-<이름>` 브랜치 하나(예 `feat/p02-collect`) = PR 하나(`develop` 대상). 흐름은 6절 |
| 보고 | 답·PR 본문은 한국어, 결론 먼저, 확인한 사실과 추정을 나눠 적는다. 보고 4칸: 한 일 / 못 한 일 / 설계와 다르게 한 곳 / 다음에 넘길 것 |

## 8. 코드·테스트 규칙 (D-107)

AI-DLC 규칙 파일(옛 `aidlc/spaces/default/memory/`)에 있던 것 중 이 리포에 필요한 것을 옮겼다. 테스트 세부는 `agent-docs/design/15-test-strategy.md`.

| 주제 | 규칙 |
| --- | --- |
| 방법론 | test-after: 한 층을 구현한 뒤 그 층의 테스트를 쓰고 돌린다. 테스트는 모든 작업의 산출물이다 |
| 기준 | 줄 커버리지 80% 이상, CI 통과 뒤 머지. 통과시키려고 기준을 낮추지 않는다. `fix/`·`hotfix/`는 그 결함을 재현하는 회귀 테스트를 더하고 기존 테스트는 계속 초록 |
| 테스트 | 정상 경로 + 오류·경계 2개 이상. 구현과 무관하게 항상 통과하는 테스트(`assert True` 같은 것) 금지. 문서에 적은 준비 말고 손으로 할 준비 없이 돌아야 한다 |
| 완결성 | 돌아가는 완전한 파일만. 빈 stub·부분 구현 금지(꼭 필요하면 `TODO`와 이유). 깨진 import·없는 타입·끊긴 참조 금지 |
| 오류 처리 | 경계(API·DB·파일·외부 서비스)마다 처리. 조용히 삼키지 않고 호출자에게 올리거나 로그. 재시도할 오류와 바로 실패할 오류를 나눈다 |
| 보안 | 비밀은 환경 변수·SSM·Secrets Manager로만. 경계 입력은 검증. 인증·권한을 건너뛰는 코드는 표시하고 묻는다 |
| 스타일 | 포매터·린터는 리포 설정(`ruff`·`mypy`, P00)을 따른다. 이름은 언어 관례(Python snake_case, TS camelCase) |
| 공통 코드 | `common/rqa_common` 하나. Lambda·Runtime·Glue마다 사본을 만들지 않는다(휠로 넣는다). `rqa_common`은 앱 패키지를 import하지 않는다(`lint-imports`) |
| 파이썬 버전 | 3.12. `common/`·`glue/`·`kg/`는 3.9 문법: 첫 줄 `from __future__ import annotations`, 모델 칸은 `Optional`·`Union`, `match`·`StrEnum`·`dataclass(slots=True)`·`tomllib`·`datetime.UTC`·`zip(strict=)` 금지(`03-architecture.md` 2.5절) |
| 응답·오류 | 도구·API는 봉투(`rqa_common.envelope`)와 오류 코드 8종만. 0건은 오류가 아니라 `items=[]` + `not_confirmed=true`. 원문 예외는 로그에만. 도구 핸들러 순서: 모르는 인자 버림 → 한도 → 시간·상태 필터 강제 → 실행 → 크기 상한 |
| 로그·데이터 | 로그는 JSON 한 줄(`rqa_common.logging`, URL 비밀 쿼리·비밀 필드 가림). Aurora는 Data API만(`rqa_common.aurora`). DB 변경은 `db/migrations/` `.sql` + `_rollback.sql` 짝. 리소스 이름은 `rqa-` 접두사와 공통 태그(`03-architecture.md` 4.1절) |
