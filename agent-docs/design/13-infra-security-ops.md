# 13 인프라·보안·운영

> 목적: CDK 앱 구조·스택별 리소스·context·IAM 역할·배포 수명(사람이 실행하는 `make` 대상)·공개 리포 보안 규칙·관찰·CI/CD·비용·운영 멈춤 장치·production 확장 값을 한 곳에 정한다.
>
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| `infra/cdk/` 구조, 스택 7개의 리소스, 스택 의존과 넘기는 값, SSM 인프라 키, context 키·`phase`·`layers`·`features`, IAM 역할 목록·최소 권한·와일드카드 검사·사람 권한 목록, 배포 수명 `make` 대상과 대상별로 지우는 것·남는 것, 상시 비용 추정, removal policy, 최소 반출·복원, 공개 리포 보안 규칙·비밀 처리, 관찰·알람 시작값, CI/CD 워크플로 구성, 운영 멈춤 장치·작업 로그·DB 변경 절차, `profile=prodlike` 값, AWS 준비 순서 | 리소스 안 코드(→ `06-collect-dates.md` · `07-parse-ingest-kb.md` · `09-retrieval-agent.md` · `11-web.md`) · 데이터 스키마·DDL(→ `04-data-model.md`) · 계약·오류 코드·API(→ `05-contracts.md`) · Cedar 정책 본문(→ `09-retrieval-agent.md`) · 평가 지표·게이트 계산(→ `12-eval.md`) · 작업 순서(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) · `make` 대상 전체 목록·환경 변수 이름(→ `03-architecture.md`) |

근거: 받은 05 §0~§8 · 받은 `setup/aws_setup.md` §1~§9 · 받은 12 #6·#7·#13~#15 · 받은 13 §1·§2·§4·§8 · 받은 14 §1(R16~R18) · 받은 P01 · 받은 P09(0절·S0~S9) · 받은 P10 Q17·Q18 · 받은 11 §9·§12·§14·§15 · 받은 02 §2·§5 · 받은 03 §4 · 받은 판단 B4~B7·B16·C1~C9 · `AGENTS.md` 2·2.1·3·5·7절 · `CONTRIBUTING.md` 4·5·6·7절 · `SECURITY.md` · `.github/workflows/ci.yml` · `scripts/check-policy.sh` · D-015~D-021 · 15절의 결정

## 0. 한눈에

| 항목 | 기준선 |
| --- | --- |
| 스택 | CDK(Python) 앱 1개. `RqaSecurity → RqaNetwork → RqaData → RqaAgent → RqaIngest → RqaWeb → RqaObservability`[2차] 7개. 선택 스택 `RqaAccess`는 만들지 않는다(D-103) |
| 1차 | `RqaObservability` 없이 6개, 각 스택 안에서도 1차 리소스만. Budgets는 스택 밖(콘솔) |
| 켜기 | 계정·리전·환경·기능은 전부 context. 코드에 계정 ID·리전 문자열 금지. `allowed_accounts` 밖이면 synth 실패 |
| 누가 | 에이전트(Claude)는 코드·단위 테스트·`cdk synth`까지. 배포·삭제·AWS 호출은 사람이 WSL에서 `make` 대상으로(D-093) |
| 배포 수명 | `make deploy` → 쓰는 동안 → 일과 뒤 **`make pause`**(Scheduler 끔·웹 Lambda 동시성 0·실행 중 SF 중지, 스택은 전부 남김) → 다음에 `make resume`. 오래 안 쓸 때 반출 뒤 `make down-all`(Data·Network까지). `make down`(Web·Ingest·Agent·Observability 삭제)은 고장·재설치용. `RqaSecurity`는 일상 삭제에서 뺀다(D-100) |
| 로그인 | IAM Identity Center(SSO) 프로파일. 장기 액세스 키 없음. GitHub Actions는 OIDC만[2차 Q17] |
| 공개 리포 | 계정 ID·ARN·실제 이름·`cdk.context.json`·`cdk-outputs.json` 커밋 금지. gitleaks는 CI `policy`에 이미 있음(D-017). 스크립트·CI의 값 원천은 SSM `/rqa/infra/*` |
| 순서 | [1차] P01(Security·Network·Data 골격) → P02·P05(Ingest) · P06(Cognito는 Data, Agent) · P07(Web) → [2차] Q17(OIDC 역할 2개·CI/CD) · Q18(Observability·전체 반출) → [3차] R16~R18 |

## 1. CDK 앱 구조

근거: 받은 05 §1·§1.1 · 받은 P01 · 받은 13 §2.

### 1.1 폴더

```text
infra/cdk/
├─ app.py                 # context 읽기 → 계정 검사 → 스택 생성
├─ cdk.json               # app 명령(`uv run --locked --project ../.. --group cdk python app.py`), 기본 context(계정·리전 값 없음)
├─ pyproject.toml         # aws-cdk-lib, constructs, cdk-nag, AgentCore L2 alpha 패키지(이름은 배포 때 문서 확인)
├─ package.json           # CDK CLI(aws-cdk) 정확한 버전 고정 + 잠금 파일. 실행은 npx cdk
├─ rqa_cdk/
│  ├─ config.py           # Ctx 데이터클래스: context → 타입 있는 값, 기본값, 검증(2.2절 규칙)
│  ├─ naming.py           # name("data") → "rqa-data-{account}" 등 이름 규칙 한곳
│  ├─ tags.py             # project=rqa, layer=…, env=… 일괄 적용(layer 값: web·agent·data·ingest·parse·collect·eval·common)
│  ├─ stacks/             # security · network · data · agent · ingest · web · observability
│  ├─ constructs/         # py_lambda · image_lambda · aurora_ddl · kb_aurora · sfn_collect · sfn_ingest · cognito_callback · roles
│  ├─ ddl/                # AuroraDdl 핸들러(handler.py)·마이그레이션 실행기(migrate.py). Lambda 번들에 그대로 들어간다(P01)
│  └─ nag.py              # cdk-nag 붙이기·경고만 래퍼·예외 함수(예외는 사유와 함께 그 construct 옆에)
└─ tests/                 # synth 스냅샷·리소스 수·IAM 와일드카드 검사·정책 불변식(AWS 없이)
```

- `constructs/roles.py`는 IAM 역할 정의 한 곳(안전 규칙은 코드 한 곳 — `AGENTS.md` 2절). 스택은 여기서 꺼내 쓴다.
- `aurora_ddl.py`는 `db/migrations` 실행 + DB 사용자 5개 GRANT(3.3절), `sfn_*.py`는 `ingest/sfn/collect.asl.json`·`ingest/sfn/ingest.asl.json`을 읽는다.
- CDK CLI는 전역 설치(`npm i -g aws-cdk@2`)를 쓰지 않는다. 떠다니는 버전이기 때문이다(`AGENTS.md` 2.1). Node는 24.22.2(D-041).
- cdk-nag는 P01부터 "경고만"으로 돈다(`nag_level=warn`). 2차에 처음 켜면 예외가 한꺼번에 쌓인다. cdk-nag 3.x는 `Validations.of(app).add_plugins(AwsSolutionsChecks())`로 붙고 위반이 있으면 synth가 실패하므로, `warn`은 결과를 출력만 하고 성공을 돌려주는 래퍼(`nag.WarnOnly`)로 감싼다. 예외는 `nag.acknowledge(construct, 사유, 규칙 ID…)`(`Validations.acknowledge`)로 그 construct 옆에 둔다(D-110).
- 태그의 `layer`(비용 태그 값)와 context `layers`(스택 스위치, 2절)와 받은 문서의 비용 레이어 `레이어 L0`~`L8`(R16)은 서로 다른 것이다.

### 1.2 `app.py` 뼈대 요지

| 순서 | 동작 |
| --- | --- |
| 1 | `Ctx.from_node(app.node)` — `account`·`allowed_accounts` 필수, 없으면 즉시 실패. 알 수 없는 `layers`·`features` 이름, 의존 위반도 여기서 실패(2.2절) |
| 2 | `ctx.assert_allowed_account()` — `allowed_accounts` 밖이면 synth 실패(받은 결정 적재-R19) |
| 3 | `RqaSecurity` 항상 생성 |
| 4 | `RqaNetwork`는 `ctx.on("aurora")`일 때, `RqaData`는 network를 받아 생성 |
| 5 | `RqaAgent`(`agent`) → `RqaIngest`(`ingest`, data·agent 받음) → `RqaWeb`(`web`) → `RqaObservability`(`obs`) |
| 6 | `apply_tags(app, ctx)` → `apply_nag(app, ctx)`. 권한 경계는 걸지 않는다(5.5절, D-103) |

- `ctx.on(x)`는 `layers`에 x가 있는지, `ctx.feature(name)`은 스택 안 기능 스위치를 본다.
- 스택 클래스는 그 스택을 처음 만드는 작업이 `app.py`에 더한다: P01(Security·Network·Data) → P02(Ingest) → P06(Agent) → P07(Web) → Q18(Observability). 그래서 P01의 `make synth`는 스택 3개를 합성한다. `RqaIngest`는 `RqaAgent`가 없으면 `agent=None`으로 받는다.
- `fromLookup` 등 계정 조회를 쓰지 않는다(받은 P01). 계정·리전은 context만.

### 1.3 계정 가드와 커밋 금지

| 가드 | 어디서 | 동작 |
| --- | --- | --- |
| `allowed_accounts` | synth(`ctx.assert_allowed_account()`) | 대상 계정이 목록 밖이면 실패(받은 05 §0·§1.1) |
| `target_account`(수집) | 런타임: Lambda `rqa-collect-targets` | 실행 입력의 값을 `sts:GetCallerIdentity`와 비교, 다르면 `COLLECT_FAILED`(`06-collect-dates.md`) |
| `target_account`(적재) | 런타임: 적재 SF `CheckAccount`(SDK 통합) | 매니페스트 값과 비교, 다르면 `LOAD_FAILED`(`07-parse-ingest-kb.md`). 매니페스트 선택 필드(`05-contracts.md`) |
| `make synth` | 로컬·CI | 자격 증명 없이 돎. `SYNTH_ACCOUNT`(테스트 전용 자리표시 `111111111111`, 실제 계정 아님)를 `account`와 `allowed_accounts`에 같이 넘김(받은 P01). `PHASE`(기본 `2` — Q01이 올림, D-102 · D-123. 1차 모양은 `PHASE=1`)를 `-c phase=`로 넘긴다. zip Lambda는 `make build-lambdas`가 만든 `build/lambda/<이름>`을 `Code.from_asset`으로 건다(`03-architecture.md` 3.3절 · 7.3절) |
| 커밋 금지 파일 | `cdk.context.json` · `cdk-outputs*.json` · `*.local.json` · `*.pem` | `.gitignore`에 있고, `scripts/check-policy.sh` 7번이 앞의 세 이름을 추적 파일에서 막는다(P01, 7.1절) |

- `sts:GetCallerIdentity`는 IAM 권한이 필요 없는 호출이라 역할 정책에 넣지 않는다.

## 2. context·phase·features

근거: 받은 05 §2·§2.2 · 받은 13 §4 · 받은 `aws_setup.md` §7.

### 2.1 기본 키

`cdk.json`에는 계정 값 없이 기본값만 둔다. 계정별 값은 `-c`로 넘기고(커밋 안 함) `cdk.context.json`은 커밋하지 않는다. 목록 값은 쉼표로 이은 문자열로 받는다(`-c layers=base,aurora`).

| 키 | 타입 | 기본값 | 쓰임 | 단계 |
| --- | --- | --- | --- | --- |
| `account` | str | 없음(필수) | 배포 계정 | [1차] |
| `region` | str | `ap-northeast-2` | 리전(받은 결정 인프라-R1). 기본값은 `Ctx` 한 곳에만 | [1차] |
| `allowed_accounts` | list[str] | 없음(필수) | 계정 보호(받은 결정 적재-R19). 개인 계정 1개 | [1차] |
| `env` | str | `dev` | 태그·profile 기본값 고르기. `dev`·`stg`·`prod` | [1차] |
| `profile` | str | `dev` | removal·백업·알람 묶음. `dev`·`prodlike`(6.4·12절). AWS CLI 프로파일(`AWS_PROFILE`)·R17의 런타임 프로필과 다른 것 | [1차] |
| `phase` | int | `2`(P00~P09는 `1`, Q01이 올림 — D-123) | 기능 묶음 프리셋. `1`·`2` | [1차] |
| `layers` | list[str] | phase 프리셋 | 스택·큰 묶음 켜고 끄기(2.2절) | [1차] |
| `features` | list[str] | phase 프리셋 | 프리셋에 더하거나(`+x`) 빼기(`-x`) | [1차] |
| `vector` | str | `aurora` | 메인 KB 벡터 저장소. `aurora`·`s3vectors`(`s3vectors`는 3차 R07) | [1차] |
| `rerank_region` | str | `ap-northeast-1` | 도쿄 Rerank IAM 조건 | [2차] |
| `guardrail_profile` | str | `apac.guardrail.v1:0` | Guardrails G1·G2 Standard tier 교차 리전 프로파일(꼴 `<접두>.guardrail.v<n>:<n>`) | [2차] Q14 |
| `memory_expiry_days` | int | `30` | AgentCore Memory 이벤트 보관 일수(7~365) | [2차] Q14 |
| `model_ids` | 경로 | `config/models.yaml` | 모델 ID의 정본. 배포 때 SSM `/rqa/models/*`를 이 값으로 만든다. 바꾸려면 `models.yaml`을 PR로(D-100, H-38). 모델 ID는 콘솔 확인값 | [1차] |
| `aurora_engine_version` | str | `16.6` | 0 ACU 자동 일시정지·Data API·pgvector HNSW를 지원하는 버전으로 P01에서 고정(지원 여부는 첫 배포에서 확인, H-57, D-110) | [1차] |
| `aurora_min_acu` · `aurora_max_acu` | float | `0` · `4`(시작값, 받은 판단 B16) | Serverless v2 용량 | [1차] |
| `aurora_auto_pause_seconds` | int | `300` | 연결이 없으면 일시정지까지 초(시작값) | [1차] |
| `aurora_final_snapshot` | bool | `false` | 삭제 때 스냅샷. `true`면 KMS 키 removal이 RETAIN이어야 한다(어긋나면 synth 실패, 6.4절) | [1차] |
| `web_reserved_concurrency` | int | `10` | FastAPI Lambda(받은 결정 웹-R6) | [1차] |
| `map_concurrency` | int | `5` | 적재 SF `MapA` 상한(받은 결정 적재-R10). 2차 Q04의 수집 Distributed Map 상한에도 쓴다. 수집 inline Map의 동시 수는 `06-collect-dates.md` | [1차] |
| `log_retention_days` | int | `14` | 로그 그룹 | [1차] |
| `s3_noncurrent_days` | int | `7` | 이전 버전 만료 | [1차] |
| `runtime_idle_seconds` · `runtime_max_lifetime_seconds` | int | `900` · `28800` | Runtime 세션(받은 결정 인프라-R9: 값 명시) | [1차] |
| `cognito_domain_prefix` | str | `rqa-{env}-{account 뒤 4자}` | Hosted UI. context로 덮을 수 있다 | [1차] |
| `collector_contact` | str | 없음 | 수집 User-Agent의 `{contact}`. 수집 Lambda 환경 변수로만 주입, 커밋 금지. 비면 이름·버전만(D-028, H-25) | [1차] |
| `harness_timeout_seconds` · `harness_max_iterations` | int | `600` · `30` | Harness `rqa_collect_harness` 한도. `60`~`900`(SF `invokeHarness` Task 15분 안) · `1`~`100`(`06-collect-dates.md` 14.4절, D-160) | [2차] Q05 |
| `browser_memory_mb` | int | `2048` | `rqa-collect-browser` 메모리. `2048`·`3008`·`4096`만. Chromium이 모자라면 4096(`06-collect-dates.md` 14.3절, D-139, H-131) | [2차] Q03 |
| `nag_level` | str | `warn` | cdk-nag. `warn`·`error`(prodlike) | [1차] |
| `web_origin` | str | 없음 | Cognito 콜백 폴백(3.6절). 커스텀 리소스가 안 될 때만 | [1차] |
| `alarm_email` | str | 없음 | 운영 SNS 구독. 값은 커밋 안 함 | [2차] |
| `github_repo` | str | 없음 | OIDC 신뢰 조건 sub(소유자/리포 꼴) | [2차] |
| `github_env` | str | `prod` | 배포 잡의 승인 환경 이름. cd 역할 sub `environment:{값}`. 계정 종류(`env`)와 무관한 이름이다 | [2차] |
| `github_oidc_provider_exists` | bool | `false` | 계정에 GitHub OIDC 공급자가 이미 있으면 새로 만들지 않고 가져온다(계정당 1개) | [2차] |
| `s3_export_expire_days` | int | `30` | `export/{export_id}/…` 만료(D-089) | [2차] Q18 |

- 12절의 prodlike 키(`aurora_backup_days` 등)는 이 표에 없고 만들지 않는다. 운영 전환 때 참고하는 표일 뿐이다(D-103).
- `model_ids`로 들어가는 값은 `config/models.yaml`에만 쓴다. 코드에 모델 ID 하드코딩 금지(받은 `aws_setup.md` §3).

### 2.2 `phase` 프리셋과 `layers`·`features`

`phase`는 P00~P09 동안 `1`, 처음 시작하는 Q PR이 `2`로 올린다(받은 13 §4, D-102). Q01이 기본을 `2`로 올렸다(D-123).

| layer | 켜는 것 | phase=1 | phase=2 |
| --- | --- | --- | --- |
| `base` | `RqaSecurity` + `RqaData`의 KMS·버킷·레지스트리·Secrets·SSM·Cognito | on | on |
| `aurora` | `RqaNetwork` + Aurora + `AuroraDdl` | on | on |
| `kb` | KB 메인(`aurora` 필요) | on | on |
| `agent` · `ingest` · `web` | 각 스택 | on | on |
| `obs` | `RqaObservability` | off | on |
| `harness` | Harness. 명시로만 켠다 | off | off |

| feature | 들어가는 스택 | phase=1 | phase=2 |
| --- | --- | --- | --- |
| `kb_main` · `ddl` · `cognito` | `RqaData`(Cognito는 유지 스택에, D-100) | on | on |
| `runtime` · `ssm_models` | `RqaAgent` | on | on |
| `collect_sfn` · `ingest_sfn` · `glue_load` | `RqaIngest` | on | on(`glue_load`는 3종으로 분리 → `glue_split`) |
| `web_api` · `spa` | `RqaWeb` | on | on |
| `gateway` · `policy` · `tool_lambdas` | `RqaAgent` | off | on(Q13) |
| `memory` · `guardrails` | `RqaAgent` | off | on(Q14: Guardrails G1·G2·Memory) |
| `ingest_guard` | `RqaAgent`(+`RqaIngest` 사용) | off | on(Q09: Guardrails G3) |
| `harness` | `RqaAgent`(+`RqaIngest` 호출) | off | CDK 배포를 한 번 해 보고 되면 on(Q05, 받은 결정 수집-R3, H-42) |
| `playwright` · `scheduler` · `textract` · `map_b` · `glue_split` · `sns_revision` | `RqaIngest` | off | on |
| `oidc_ci` | `RqaSecurity` | off | on(Q17) |
| `rerank` | `RqaAgent`(Runtime 역할 권한·환경 변수 `RQA_RERANK_*`) | off | on(Q11, D-130) |
| `pretoken_lambda` | `RqaData`(User Pool 트리거라 풀과 같은 스택) | off | `cognito:groups`로 Cedar 비교가 되면 off, 안 되면 on(Q13 배포 확인, H-42) |
| `s3_tables` · `kb_compare`(S3 Vectors) | `RqaData`·`RqaIngest` | off | off(3차 R03·R07) |

해석 규칙:

1. 리소스는 그 layer와 그 feature가 **둘 다** 켜져 있을 때만 만든다. `kb`·`kb_main`, layer `harness`·feature `harness`는 같은 스위치의 두 이름이다.
2. `features` 문법: `+이름`은 프리셋에 더하고 `-이름`은 뺀다. 부호가 없으면 `+`로 읽는다.
3. 알 수 없는 layer·feature 이름은 synth 실패.
4. 의존: `policy` → `gateway` → `tool_lambdas` · `kb_main` → `ddl` → layer `aurora` · `scheduler` → `collect_sfn` · `map_b` → `ingest_guard` · `glue_split` → `glue_load` · `runtime` → `kb_main`(P06, Runtime 환경 변수가 KB ID를 받음, D-116) · `web_api` → `runtime`(P07, 웹 Lambda가 Runtime ARN을 받음, D-119) · `rerank` → `runtime`(Q11, D-130) · `guardrails`·`memory` → `runtime`(Q14, Runtime 환경 변수·역할에 붙음, D-144). 어기면 synth 실패. layer `web`에는 feature `cognito`도 있어야 한다(SPA 클라이언트·콜백).
5. 받은 05 §2.2의 `prompt_mgmt`는 쓰지 않는다. 프롬프트 정본은 Git이고 Bedrock Prompt Management를 만들지 않는다(D-060). 이름이 오면 3번 규칙으로 실패한다.
6. 규칙 2~4마다 `infra/cdk/tests`에 테스트 1개.
7. layer `base`는 끌 수 없다(`RqaSecurity`·`RqaData`가 늘 있으므로). `layers`에 `base`가 없으면 synth 실패(D-110).

## 3. 스택별 리소스

근거: 받은 05 §3.1~§3.8 · 받은 12 #7·#14 · 받은 03 §1·§4 · 받은 P01. 리소스 이름 규칙은 `03-architecture.md`(접두사 `rqa-`, S3는 `rqa-{용도}-{account}`, 시크릿 `rqa/{이름}`).

### 3.1 RqaSecurity — 처음 1회, 상시 유지

| 리소스 | 내용 | 단계 |
| --- | --- | --- |
| CloudTrail 관리 이벤트 트레일 1개 + 로그 버킷 | 데이터 이벤트 끔. **버킷은 SSE-S3**(받은 12 #14). 2차 최종도 SSE-S3이고 키 이동은 운영 전환 때만(12절, D-086). 로그 90일 만료, 자동 비움 없음 | [1차] P01 |
| IAM Access Analyzer | 계정 단위 외부 접근 | [1차] P01 |
| GitHub OIDC 공급자 + `rqa-ci-github` · `rqa-cd-github` | 9절 | [2차] Q17 |

- **일상 삭제에서 뺀다.** `make down`·`make down-all`은 이 스택을 지우지 않는다. 감사 기록(CloudTrail)·Access Analyzer가 날마다 끊기지 않게 하기 위해서다. 지우는 것은 전체 정리 때만(6.3절).
- 권한 경계(`rqa-boundary`)·배포 실행 정책(`rqa-deploy-policy`)·경계 부트스트랩·`CliCredentialsStackSynthesizer`는 만들지 않는다. Q17은 OIDC 역할 2개와 sub 고정까지다(D-103). 경계는 5.5절 참고 표로만 둔다.
- KMS 키 `alias/rqa-data`는 `RqaData`에 둔다. CloudTrail이 같은 키를 쓰면 Security가 Data에 의존해 순서가 뒤집힌다(받은 12 #14).
- 받은 05의 `rqa-developer`·`rqa-readonly` AssumeRole 역할은 만들지 않는다. 1인이고 Identity Center 권한 세트를 쓴다. 사람이 직접 하는 일에 필요한 권한 목록은 5.4절.

### 3.2 RqaNetwork — Aurora 전용 VPC(받은 결정 인프라-R5)

| 리소스 | 값 | 단계 |
| --- | --- | --- |
| VPC | `10.20.0.0/16`, DNS 호스트 이름 ON, Flow Logs 끔, NAT 0 · IGW 0 | [1차] |
| 격리 서브넷 2개 | `10.20.20.0/24`(2a) · `10.20.21.0/24`(2c), 라우팅 테이블은 서브넷마다 1개(L2 `ec2.Vpc` 기본, 경로는 로컬 + S3 게이트웨이뿐, D-110) | [1차] |
| S3 게이트웨이 엔드포인트 | 무료 | [1차] |
| 보안 그룹 `sg-aurora` | 인바운드·아웃바운드 없음. 실제 그룹 이름은 `rqa-aurora`(AWS가 `sg-`로 시작하는 이름을 거부한다, D-110) | [1차] |

- 인터페이스 엔드포인트·퍼블릭 서브넷은 만들지 않는다. Aurora는 Data API로만 쓴다(Lambda·Glue·KB는 VPC 밖). SQL 확인은 콘솔 Query Editor(Data API)로 한다. 접속용 EC2·EIC Endpoint(받은 05의 선택 `RqaAccess`)는 만들지 않는다(D-103).
- `ec2.Vpc` 기본값(NAT 1개)을 반드시 `nat_gateways=0` + `subnet_configuration=[PRIVATE_ISOLATED]`로 덮는다. 테스트가 "NAT 0 · IGW 0"을 검사한다(받은 P01).
- AZ는 `fromLookup` 없이 context 리전에서 만든다(`{region}a`·`{region}c`). 서브넷 CIDR은 L2가 정하는 값을 위 표 값으로 덮는다. `restrict_default_security_group`은 끈다(켜면 기본 SG 규칙을 지우는 커스텀 리소스 Lambda·역할이 생긴다. 기본 SG는 어디에도 붙이지 않는다, D-110).

### 3.3 RqaData

| 리소스 | 이름 | 핵심 설정 | 단계 |
| --- | --- | --- | --- |
| KMS 키 | `alias/rqa-data` | 자동 회전, 관리=Admin, 사용=역할별 `kms:ViaService` | [1차] |
| S3 데이터 버킷 | `rqa-data-{account}` | 퍼블릭 차단, TLS 강제, SSE-KMS + Bucket Key, 버전 관리, 이전 버전 7일 만료, 접두사별 수명 주기(`04-data-model.md`. `export/`는 30일 — D-089), 버킷 정책(받은 05 §3.3) | [1차] |
| DynamoDB | `rqa-registry` | PK·SK, GSI1(`status`, `fetched_at`)·GSI2(`04-data-model.md`), 온디맨드, KMS, PITR = profile | [1차] |
| Aurora PostgreSQL Serverless v2 | `rqa-aurora` | 엔진 `aurora_engine_version`, DB 이름 `rqa`, 격리 서브넷, `sg-aurora`, 퍼블릭 접근 끔, Data API ON, 최소 0 ACU(자동 일시정지 `aurora_auto_pause_seconds`), 저장소 암호화 `alias/rqa-data`, 관리형 마스터 시크릿, 단일 writer, 자동 백업 1일 | [1차] |
| Secrets | `rqa/aurora-kb` · `-etl` · `-app` · `-logwriter` · `-readonly` · `rqa/law-api` | DB 사용자 5개 + 법령 API. Aurora 관리형 마스터 시크릿을 더해 1차 7개(D-102). 비밀번호는 CDK 생성, `rqa/law-api` 값은 사람 입력(H-24) | [1차] |
| 커스텀 리소스 `AuroraDdl` | 핸들러 역할 `rqa-ddl-lambda` | 아래 표 | [1차] P01 |
| Bedrock KB 메인 | `rqa-kb-main` | Aurora pgvector, Titan V2 1024, 청킹 NONE, 데이터 소스 `curated/kb/`. HYBRID는 Retrieve 호출 쪽 설정. L1 리소스 이름·필드 매핑 속성은 확인 필요 | [1차] P05 |
| KB 서비스 역할 | `rqa-kb-main` | 5절 | [1차] P05 |
| SSM 파라미터 | `/rqa/infra/*` | 4절 키 표 | [1차] |
| Cognito User Pool | `rqa-users` | 셀프 가입 끔, MFA는 TOTP 선택, SMS 끔, Hosted UI 도메인. 유지 스택에 두어 `make pause`·`make down` 뒤에도 사용자·`sub`가 남는다(D-100) | [1차] P06 |
| 앱 클라이언트 SPA | `rqa-spa` | 공개 클라이언트 + PKCE, 시크릿 없음. 토큰 수명 access·id 30분, refresh 8시간(D-064). 콜백·로그아웃 URL은 `http://localhost:5173/`만 두고 CloudFront 주소는 `RqaWeb`이 더한다(3.6절, D-096) | [1차] P06 |
| 그룹 | `user` · `reviewer` · `admin` · `dev` | `cognito:groups`(1차 역할 판정, 받은 12 #12). 순위는 `admin` > `dev` > `reviewer` > `user` | [1차] P06 |
| 앱 클라이언트 M2M·개발 도구 | `rqa-ci-m2m` · `rqa-devtools` | CI는 기밀 클라이언트(client credentials만, 리소스 서버 `rqa-api`의 범위 `rqa-api/invoke`, 액세스 토큰 60분). 클라이언트 시크릿은 CDK가 `rqa/ci-cognito`(`{client_id, client_secret, scope}`)에 넣는다(D-168, 배포 확인 H-183). `rqa-devtools`는 만들지 않음 | [2차] Q16·Q17 |
| Pre-token Lambda | — | `rqa_role` 문자열 claim. feature `pretoken_lambda`(2.2절) | [2차] 조건부 Q13 |
| S3 Vectors 인덱스 + KB 비교 | `rqa-kb-compare` | 3차 R07 | [3차] |
| S3 Tables 버킷·테이블 2개 | `crawl_history` · `parse_snapshot` | 3차 R03 | [3차] |

`AuroraDdl` 동작:

| 항목 | 규칙 |
| --- | --- |
| Create·Update | 마이그레이션 장부 `meta.schema_migration`(D-095, `04-data-model.md`)에 없는 `db/migrations/*.sql`만 이름 순서로 적용. 파일 1개 = 트랜잭션 1개. 장부의 해시와 파일 해시가 다르면 실패(적용한 파일은 고치지 않는다) |
| DB 사용자 | 5개(`rqa_kb`·`rqa_etl`·`rqa_app`·`rqa_logwriter`·`rqa_readonly`) 생성·GRANT. 비밀번호는 실행 때 시크릿에서 읽고 SQL 파일·로그에 남기지 않는다. 정본은 `04-data-model.md`(받은 03 §4) |
| Delete | 아무것도 하지 않는다. 롤백 SQL을 자동으로 돌리지 않는다 |
| 다시 도는 조건 | 커스텀 리소스 속성에 `db/migrations` 폴더 해시 |
| 깨어남 | Aurora가 0 ACU에서 깨는 동안의 실패(`DatabaseResumingException`)는 5회 재시도(2·4·8·16·32초). 핸들러 제한 시간 900초 |
| 테스트 | 핸들러 코드는 분리해 단위 테스트. SQL 자체는 PR CI의 PostgreSQL 서비스 컨테이너에서 적용·롤백(마커 `pg`, D-050) |

- KB 데이터 소스는 Bedrock 속성 `data_deletion_policy="RETAIN"`으로 만든다(벡터 저장소가 먼저 없어져도 데이터 소스 삭제가 `DELETE_UNSUCCESSFUL`로 막히지 않게 — 받은 05 §6.4의 이유). CloudFormation removal은 DESTROY다. 스택을 지우면 KB·데이터 소스도 함께 지워진다(확인 필요, H-41).
- 스택 안 생성 순서: KMS → 버킷 → Aurora → Secrets → `AuroraDdl` → KB(`AuroraDdl`에 `node.add_dependency`). KB를 DDL보다 먼저 만들면 테이블이 없어 실패한다.
- P01 범위는 Security·Network·Data의 위 [1차] 항목 가운데 P05·P06 표시가 없는 것까지. KB는 P05가, Cognito는 P06이 `RqaData`에 덧붙인다. P01은 KB가 쓸 `bedrock_integration` 스키마까지만 만든다(받은 P01).
- 물리 이름을 고정하므로(`rqa-registry`·`rqa-aurora`) 교체가 필요한 속성 변경은 CloudFormation이 거부한다. 그런 변경은 `make down-all` 뒤 다시 배포한다.

### 3.4 RqaAgent

Cognito(User Pool·그룹·앱 클라이언트·Pre-token Lambda)는 `RqaData`에 있다(3.3절, D-100). `RqaAgent`는 User Pool ID·SPA 클라이언트 ID를 props로 받아 Runtime JWT 인바운드에 쓴다.

| 리소스 | 이름 | 핵심 설정 | 단계 |
| --- | --- | --- | --- |
| ECR 이미지(자산) | Runtime 컨테이너(arm64) | CDK 이미지 자산(부트스트랩 ECR) | [1차] |
| AgentCore Runtime | `rqa_qa_runtime`(서비스 이름 규칙 `[a-zA-Z][a-zA-Z0-9_]{0,47}`, 역할은 `rqa-qa-runtime`, D-118) | `AWS::BedrockAgentCore::Runtime`(L2). 퍼블릭 모드, JWT 인바운드(Cognito discovery URL, 허용 클라이언트 = SPA, 2차에 CI M2M 추가), Authorization 헤더 허용, 유휴 900초·최대 수명 28800초 값 명시. 속성 이름은 배포 때 문서 확인(H-34) | [1차] |
| SSM `/rqa/models/{node}` | — | 값 `{provider, model_id}` + 선택 키 `effort`·`max_tokens`. 정본은 `config/models.yaml`이고 배포 때마다 그 값으로 만든다(D-100). 만드는 작업: `query`·`router`·`compose`·`grader`·`evaluate` P06(읽기 시작 `grader` P08 · `evaluate` Q12) · `reason` Q01 · `kg_propose`·`kg_verify` Q10(D-077). 값·작업의 정본은 `09-retrieval-agent.md` 모델 표 | [1차] P06 → 덧붙임 |
| 도구 Lambda 2개 | `rqa-tools-search` · `rqa-tools-graph` | zip(ARM64). 리소스 정책: `bedrock-agentcore.amazonaws.com` + `aws:SourceArn`=Gateway ARN | [2차] Q13 |
| Gateway | `rqa-gw` | MCP, Cognito JWT 인바운드(SPA 클라이언트 + `oidc_ci`면 평가 M2M `rqa-ci-m2m`과 Cedar P2, D-168), semantic tool search 끔(D-103, 켜려면 다시 생성), 타깃 2개 = Lambda, 정책 엔진 `rqa_gw_policies`(ENFORCE, D-163 ⑨), URL은 SSM `/rqa/infra/gateway_url` | [2차] Q13(배포 확인 H-177) |
| Policy(Cedar) | — | Cedar P1~P5(`09-retrieval-agent.md`) | [2차] Q13(배포 때 문서 확인) |
| Memory | `rqa_qa_memory`(서비스 이름 규칙은 Runtime과 같음) | `agentcore.Memory`(L2). USER_PREFERENCE만. SUMMARIZATION·SEMANTIC은 끄고 답 본문을 저장하지 않는다(D-084). 이벤트 보관 `memory_expiry_days`(30일) · Runtime 역할에 `CreateEvent`·단기 읽기(`ListEvents`·`GetEvent` 등)만, 장기 레코드 읽기·삭제 없음(D-144) | [2차] Q14(배포 때 문서 확인, H-136) |
| Guardrails G1·G2 | `rqa-input-guard` · `rqa-output-guard` | `CfnGuardrail` + `CfnGuardrailVersion`(Runtime은 고정 버전을 부름). Standard tier(`guardrail_profile`, `apac.guardrail.v1:0`). G1: 프롬프트 공격(입력 HIGH) · 이메일·전화 ANONYMIZE. G2: 근거 일치 GROUNDING(임계 `guardrails.grounding_min`, action `NONE` = 탐지만) · 거부 주제 "개별 환자 치료 조언" · 관리형 금칙어 PROFANITY(D-142 · D-144) | [2차] Q14(H-135 · H-137) |
| Guardrails G3 | `rqa-ingest-guard` | 프롬프트 공격 필터만. 적재가 쓰지만 `RqaAgent`에 둔다 | [2차] Q09 |
| Harness | `rqa_collect_harness`(서비스 이름 제약, D-160) | `CfnHarness`, 역할 `rqa-collect-runtime`, 제한 시간 context `harness_timeout_seconds`(≤ 15분), 모델 `config/models.yaml` `harness`, 도구 관리형 Browser 하나(`allowedTools: ["@browser"]`), 공용 네트워크·메모리 없음 | [2차] 조건부 Q05 |

### 3.5 RqaIngest

| 리소스 | 이름 | 핵심 설정 | 단계 |
| --- | --- | --- | --- |
| 수집 Lambda 4개(Python zip, ARM64) | `rqa-collect-targets` · `-discover` · `-download` · `-finalize` | 역할 모두 `rqa-collect-lambda`. `collector_contact`는 환경 변수 `RQA_COLLECTOR_CONTACT`로(D-028). 핸들러 `ingest.collect.handlers.<이름>.handler`(`03-architecture.md` 3.3절) | [1차] P02 |
| Playwright 컨테이너 Lambda | `rqa-collect-browser` | 같은 역할(`rqa-collect-lambda`, 역할에 덧붙인 권한 없음 — 렌더만 하고 쓰지 않는다). 이미지 `ingest/collect/browser/Dockerfile`(Playwright Chromium arm64 + 한글 폰트), 120초 · `/tmp` 1,024MB · 메모리 context `browser_memory_mb`. feature `playwright`가 켜지면 수집 Lambda에 `RQA_COLLECT_BROWSER=on`, 꺼지면 수집 SF에서 브라우저 상태를 잘라 낸다(`06-collect-dates.md` 14.3절, D-139) | [2차] Q03 |
| 수집 SF | `rqa-collect` | 대상 목록 → 출처별 탐색 → 문서별 Map(1차 inline) → finalize(매니페스트·실행 요약) → 적재 SF `StartExecution.sync`. ASL `ingest/sfn/collect.asl.json` | [1차] P02 |
| 매니페스트 검사 Lambda | `rqa-manifest-lambda` | 함수 이름 = 역할 이름(받은 07) | [1차] P05 |
| 파싱 Lambda(컨테이너, Python 3.12 + Node 24.22.2 + kordoc, arm64) | `rqa-parse-lambda` | 함수 이름 = 역할 이름. 메모리·제한 시간·`/tmp`는 `07-parse-ingest-kb.md`. kordoc이 Node 24.22.2에서 안 돌면 멈추고 사람에게 묻는다(D-041) | [1차] P04 |
| Glue Python Shell 작업 | `rqa-load` | 1차 Reduce 1개: meta·그래프·curated. 스크립트 `glue/load.py`. [2차] Q08이 아래 두 작업으로 바꿔 지움(D-129) | [1차] P05 |
| 적재 SF | `rqa-ingest` | 검사·잠금 → `MapA`(파싱, inline, `MaxConcurrency` = `map_concurrency`) → `rqa-load`(`.sync`. Q08부터 `MapB` → `rqa-glue-abox-load` → `rqa-glue-curated-build`) → `StartIngestionJob` + Wait 루프 → 레지스트리 마무리(SF SDK 통합) → 잠금 해제. Task마다 개별 Timeout + Catch, 전체 `TimeoutSeconds`는 단계 상한 합보다 크게(`07-parse-ingest-kb.md`, D-102). 마지막 상태 `result_code`. ASL `ingest/sfn/ingest.asl.json` | [1차] P05 |
| 건수 게이트 | 적재 SF 안 | 10% 감소 시 KB 수집 보류. 1차는 스모크만(받은 12 #6). Q09: curated-build가 `summary.json` `gate`에 판정을 쓰고 SF `IsHeld`가 `rqa-ops` 알림 → `LOAD_HELD`(D-149) | [2차] Q09 |
| 적재 가드 Lambda | `rqa-guard-lambda` | Guardrails G3. 역할 `rqa-parse-lambda`(+ `bedrock:ApplyGuardrail`). Python 3.12 zip · arm64 · 512 MB · 225초, 번들 `build/lambda/guard`. SF `GuardMap`(Map B 뒤, abox-load 앞)이 문서마다 부른다(D-150) | [2차] Q09 |
| Map B Lambda | `rqa-compare-lambda` | 역할 `rqa-parse-lambda`. Python 3.12 zip · arm64 · 1024 MB · 900초, 번들 `build/lambda/compare`(D-127) | [2차] Q08 |
| Glue 3종 | `rqa-glue-abox-load` · `rqa-glue-curated-build` · `rqa-glue-kg-propose` | `rqa-load`를 나눔(같은 모듈 재사용). 이름 규칙이 1차와 다른 것은 받은 문서 그대로. `rqa-glue-kg-propose`는 Q10 U3에서 만든다(D-102). Q08: 같은 스크립트·번들에 기본 인자 `--stage abox`(45분)·`--stage curated`(15분)(D-129) | [2차] Q08 · Q10 |
| Textract 단계 | SF 내장 서비스 통합 | `StartDocumentAnalysis` + Wait | [2차] Q06 |
| EventBridge Scheduler | `rqa-collect-daily` | Asia/Seoul 새벽 1회, **기본 꺼짐**, 역할 `rqa-scheduler` | [2차] Q04 |
| SNS 개정 토픽 | `rqa-revision` | 게시 = `rqa-sfn-ingest`만. feature `sns_revision`. 키 `aws/sns`·TLS만. 이메일 구독은 CDK에 두지 않고 사람이 단다(D-150, H-147) | [2차] Q09 |
| 사유 요약 Lambda | `rqa-collect-reason`(1024MB·120초, 수집 묶음 그대로, 역할 `rqa-collect-reason` — 5절, D-121) | 수집 SF의 날짜 단계 뒤 한 단계. 레지스트리·결과 CSV에만 쓰고 `kg.judgement`에는 쓰지 않는다(D-102). 모델은 SSM `/rqa/models/reason`(`06-collect-dates.md` 14.5절) | [2차] Q01 |
| Athena 워크그룹 | — | S3 Tables와 함께 | [3차] R03 |

- 적재 마무리는 전용 Lambda 없이 SF SDK 통합(DynamoDB `UpdateItem`, `rqa-sfn-ingest` 권한)으로 한다(받은 12 #7).
- SF 로깅은 1차에 끈다(실행 기록으로 본다). 켜는 것은 Q18. Q18 구현: 수준 `ALL`, 실행 데이터는 빼고(입력에 원문이 들 수 있음), X-Ray 켬, 로그 그룹 `/aws/vendedlogs/states/rqa-{collect,ingest}`(D-154).

### 3.6 RqaWeb

| 리소스 | 이름 | 핵심 설정 | 단계 |
| --- | --- | --- | --- |
| S3 SPA 버킷 | `rqa-web-{account}` | OAC만 GetObject, TLS 강제 | [1차] P07 |
| FastAPI Lambda(컨테이너, LWA, arm64) | `rqa-web-api` | 제한 시간 120초, 예약 동시성 `web_reserved_concurrency`, 환경 변수: Runtime ARN·Cognito 값·테이블·클러스터. `RQA_AUTH_MODE`는 넣지 않는다(CDK assertions로 검사, `11-web.md`) | [1차] |
| Function URL | — | `AuthType=AWS_IAM`, `InvokeMode=RESPONSE_STREAM`, 리소스 정책 `lambda:InvokeFunctionUrl` + `lambda:InvokeFunction`(주체 `cloudfront.amazonaws.com`, `aws:SourceArn`=배포 ARN) | [1차] |
| CloudFront | — | 기본 동작 S3(OAC) + SPA 폴백 CloudFront Function(viewer-request). `/api/*` = CachingDisabled · AllViewerExceptHostHeader · 전체 메서드 · OAC always. 응답 헤더 정책(CSP·HSTS·nosniff). 사용자 지정 오류 응답 쓰지 않음 | [1차] |
| SPA 배포·설정 | `BucketDeployment` 2개 | `SpaConfig` = `Source.jsonData`로 만든 `/config.json`(region·userPoolId·clientId·cognitoDomain, `Cache-Control: no-cache`, 지우기 없음) + `SpaAssets` = SPA 빌드 산출물(지우기 있음, `config.json` 제외). 빌드 산출물(`web/spa/dist/index.html`)이 없으면 `SpaAssets`를 만들지 않는다(synth가 SPA 빌드에 기대지 않게). 하나로 합치면 `no-cache`가 모든 파일에 붙거나 지우기가 `/config.json`을 지운다(D-119). CloudFront 무효화도 이것이 한다. 2차도 같은 방식이고 `aws s3 sync`는 쓰지 않는다(D-102). 리포에는 `config.example.json`만(D-096, `11-web.md`) | [1차] |
| 커스텀 리소스 `CognitoCallback` | 핸들러 Lambda `rqa-web-cfg`(Python 3.12 arm64, CDK Provider), 역할 `rqa-webcfg-lambda` | `rqa-spa` 클라이언트의 콜백·로그아웃 URL에 CloudFront 주소를 더한다(아래) | [1차] P07 |
| WAF | — | 쓰지 않음(받은 결정 웹-R2). 운영 전환 참고(12절) | — |

`CognitoCallback`(D-096):

- `RqaData`의 클라이언트는 CloudFront 도메인이 필요하고 `RqaWeb`은 클라이언트 ID가 필요해 스택 의존이 돈다. 그래서 주소를 더하는 일을 `RqaWeb`의 커스텀 리소스가 한다.
- Create·Update: `DescribeUserPoolClient`로 전체 속성을 읽어 콜백·로그아웃 URL에 `https://{CloudFront 도메인}/`만 더한 뒤 `UpdateUserPoolClient`로 **전체 속성을 다시 보낸다**(빠진 속성은 기본값으로 돌아가기 때문). Delete: 그 주소만 뺀다.
- 커스텀 리소스 속성에 `rqa-spa` 클라이언트 설정 해시를 넣는다. `RqaData`가 클라이언트를 고치면(콜백이 로컬 주소만으로 돌아감) `RqaWeb` 배포 때 다시 돈다. `make deploy`가 Data 뒤에 Web을 배포한다.
- 폴백: 커스텀 리소스가 안 되면 context `web_origin`으로 2회 통과(첫 배포 뒤 SSM `web_url`을 읽어 `-c web_origin=…`으로 `RqaData`를 다시 배포).
- `make pause`는 `RqaWeb`을 지우지 않으므로 CloudFront 도메인·콜백 URL이 그대로다. `make down`이 `RqaWeb`을 지우면 Delete가 그 주소를 빼고, 다음 배포에서 새 도메인을 더한다(D-100).
- POST 403이면 `x-amz-content-sha256` 헤더와 리소스 정책의 두 권한을 본다(받은 결정 웹-R6). 한 권한만 빼도 403이 난다. SPA → FastAPI의 토큰 헤더는 `X-Auth-Token`이다(`05-contracts.md`).

### 3.7 RqaObservability [2차 Q18]

| 항목 | 내용 |
| --- | --- |
| 리소스 | CloudWatch 대시보드 `rqa-ops` 1개 · 알람 4개(8.2절, D-154) · 운영 SNS `rqa-ops`(TLS 강제, 이메일 구독은 context `alarm_email`이 있을 때만) |
| 참조 방식 | 다른 스택 리소스는 **이름 규칙 ARN·SSM `/rqa/infra/*`로만** 참조(스택 출력 참조 없음) |
| 1차 | 이 스택 없음. CloudWatch 기본 로그만 |

## 4. 스택 의존과 넘기는 값

근거: 받은 05 §4.

| 앞 스택 | 뒤 스택 | 넘기는 값(CDK props) | 방식 |
| --- | --- | --- | --- |
| `RqaNetwork` | `RqaData` | `vpc` · `isolated_subnets` · `sg_aurora` | props(CFN export 생김) |
| `RqaData` | `RqaAgent` | `bucket` · `kms_key` · `registry_table` · `aurora_cluster_arn` · 시크릿 ARN 2개(1차 readonly·logwriter, Q13부터 logwriter만 — D-102) · `kb_main_id/arn` · `user_pool_id` · `spa_client_id`(JWT 인바운드) | props |
| `RqaData` | `RqaIngest` | `bucket` · `kms_key` · `registry_table` · `aurora_cluster_arn` · `secret_arn`(etl) · `kb_main_id` · `kb_main_data_source_id` | props |
| `RqaData` | `RqaWeb` | `registry_table` · `aurora_cluster_arn` · `secret_arn`(app) · `user_pool_id` · `spa_client_id` · `cognito_domain` · `spa_client_config_hash`(3.6절, D-100) | props |
| `RqaAgent` | `RqaWeb` | `runtime_arn` | props |
| `RqaAgent` | `RqaIngest` | `guardrail_ingest_id` · `guardrail_ingest_version` [2차 Q09] · `harness_arn` [2차 Q05] | props(`AgentStack` 하나를 넘기고 `RqaIngest`가 두 값을 읽음, D-160) |
| 모두 | `RqaObservability` | 없음 — 이름 규칙 ARN·SSM `/rqa/infra/*` | 이름 |

SSM 인프라 키(`/rqa/infra/{키}`, 키 = 환경 변수 이름에서 `RQA_`를 떼고 소문자):

| 키 | 내는 스택 | 단계 |
| --- | --- | --- |
| `data_bucket` · `registry_table` · `aurora_cluster_arn` · `aurora_database` | `RqaData` | [1차] P01 |
| `kb_id` · `kb_data_source_id` | `RqaData` | [1차] P05 |
| `cognito_user_pool_id` · `cognito_client_id` · `cognito_domain` | `RqaData` | [1차] P06 |
| `collect_sfn_arn` | `RqaIngest` | [1차] P02 |
| `ingest_sfn_arn` | `RqaIngest` | [1차] P05 |
| `runtime_arn` | `RqaAgent` | [1차] P06 |
| `web_url` | `RqaWeb` | [1차] P07 |

규칙:

1. export를 만드는 값은 위 props 표로 한정한다.
2. 뒤 스택만 다시 배포하는 일이 잦으므로 앞 스택 값의 **이름을 바꾸지 않는다**(export 잠금 방지).
3. 사람·스크립트·CI가 쓰는 값의 원천은 SSM `/rqa/infra/*` 하나다. `CfnOutput`은 만들지 않고 `--outputs-file`에 기대지 않는다. 스택별 배포가 출력 파일을 덮어쓰고, 공개 Actions 로그에 값이 찍히기 때문이다.
4. `make outputs`·`make env`(D-025, 사람 실행)는 SSM을 읽어 로컬 파일(`cdk-outputs.json`·`.env`, 커밋 금지)을 만든다.
5. 운영 SNS `rqa-ops`처럼 뒤에 배포되는 스택의 리소스를 앞 스택이 쓸 때는 이름 규칙 ARN으로 참조하고, 그 스택이 없으면 게시를 건너뛰게 한다.

## 5. IAM 역할

근거: 받은 05 §5.1~§5.3 · 받은 12 #7·#13 · 받은 03 §4. 역할 정의는 `constructs/roles.py` 한 곳. 이름은 받은 문서 그대로이고, 커스텀 리소스 핸들러 역할 2개(`rqa-ddl-lambda`·`rqa-webcfg-lambda`)는 덧붙임이다.

공통 규칙:

- 신뢰 정책에 서비스 주체 1개 + `aws:SourceAccount`(가능하면 `aws:SourceArn`).
- Aurora 시크릿은 역할당 1개(1차 예외는 5.3절).
- 모델은 글로벌 추론 프로파일 ARN + 서울 FM ARN + 리전 빈 FM ARN(`bedrock:InferenceProfileArn` 조건).
- 서비스 역할에 `aws-marketplace:*`를 주지 않는다(모델 첫 호출 구독은 사람이 콘솔·CLI로).
- 액션은 낱개로 적는다(`states:*Execution`·`logs:*` 같은 액션 와일드카드 금지).

와일드카드 검사(synth 테스트, P01):

| 항목 | 규칙 |
| --- | --- |
| 대상 | `roles.py`가 만든 `rqa-*` 역할의 모든 정책 문장 |
| 실패 | `Resource`가 정확히 `*`인 문장, `Action`에 `*`가 든 문장 |
| 허용(Resource `*`만 되는 액션) | `bedrock:Rerank`(조건 `aws:RequestedRegion` = `rerank_region`) · `ecr:GetAuthorizationToken` · `xray:PutTraceSegments`·`PutTelemetryRecords` · `cloudwatch:PutMetricData`(조건 `cloudwatch:namespace` = `bedrock-agentcore`) · `textract:StartDocumentAnalysis`·`GetDocumentAnalysis`. 목록은 테스트 코드 한 곳에 두고 늘릴 때 사유를 주석으로 |
| 허용(ARN 꼬리) | ARN 끝의 `/*`·`:*`(S3 접두사, 로그 스트림, 실행 ARN) |
| 제외 | CDK가 스스로 만드는 내부 역할(버킷 자동 비움·커스텀 리소스 Provider·`BucketDeployment`). 논리 ID 목록으로 제외하고 목록 밖의 새 역할이 생기면 실패 |

### 5.1 1차 역할 11개

| 역할 | 주체 | 1차 핵심 권한 | 2차·3차에 더함 |
| --- | --- | --- | --- |
| `rqa-web-api` | lambda | `rds-data:ExecuteStatement` + 시크릿 `rqa/aurora-app`, `dynamodb:Query/GetItem`(테이블 + 인덱스 ARN, 결과 CSV는 GSI2 Query), `ssm:GetParameter`(`/rqa/models/*`), `kms:Decrypt`(ViaService). S3 권한 없음 — 출처 링크는 Aurora 값(D-102). Runtime 호출은 Bearer라 IAM 권한이 없다 | [3차] `ssm:PutParameter`(`/rqa/models/*`, R14 — D-066. 다음 배포에서 `config/models.yaml` 값으로 돌아감, D-100) · `states:StartExecution`(수집·적재 SF, R19 — D-091) |
| `rqa-qa-runtime` | bedrock-agentcore | `bedrock:InvokeModel`·`InvokeModelWithResponseStream`(Haiku·Sonnet 5.5), `ssm:GetParameter`, `rds-data` + 시크릿 `rqa/aurora-logwriter`, 로그·xray·`cloudwatch:PutMetricData`, ECR pull 1개. **1차 한정**: `bedrock:Retrieve`(KB 메인) + 시크릿 `rqa/aurora-readonly` | `bedrock:Rerank`(도쿄 조건)·리랭크 모델 `bedrock:InvokeModel`(Q11, feature `rerank`, D-130 — 도구가 Runtime 안 함수인 동안), `bedrock:ApplyGuardrail`(가드 2개 ARN + 프로파일 ARN)·Memory `CreateEvent`·단기 읽기(Q14, D-144), Opus·비교 모델, `s3:GetObject` `kg/presence.json`(Q10, D-079). Q13에서 Retrieve·readonly 시크릿·`presence.json`·Rerank 권한을 **뺀다** |
| `rqa-sfn-collect` | states | 수집 Lambda `InvokeFunction`, 적재 SF `states:StartExecution` + 그 실행의 `DescribeExecution`·`StopExecution`, `events:PutTargets/PutRule/DescribeRule`(`.sync` 관리 규칙 1개). 1차는 inline Map이라 S3·KMS 없음(쓰기는 Lambda, D-112) | 자기 SF `StartExecution`·자기 실행 `DescribeExecution`·`StopExecution`(Distributed Map 자식·정기 시작 넘김), `ItemReader`·`ResultWriter`용 `s3:GetObject`·`PutObject`·`ListMultipartUploadParts`·`AbortMultipartUpload` `staging/crawl/*`와 KMS(S3 경유), `sns:Publish` `rqa-ops`(운영 알림, 없으면 건너뜀)(Q04, D-157), `bedrock-agentcore:InvokeHarness`·`InvokeAgentRuntime`(Q05), Athena·S3 Tables(R03) |
| `rqa-sfn-ingest` | states | 검사·파싱 Lambda `InvokeFunction`, `glue:StartJobRun/GetJobRun/GetJobRuns/BatchStopJobRun`(`rqa-load`), `bedrock:StartIngestionJob/GetIngestionJob`(KB 메인), `s3` `manifests/*`·`staging/*`, `s3:ListBucket`(prefix 조건), `dynamodb:PutItem/DeleteItem/UpdateItem`(조건부 잠금·레지스트리 마무리), KMS | `textract` 2개 + `parsed/*/_ocr/*` 쓰기(Q06), Glue 2종 `rqa-glue-abox-load`·`rqa-glue-curated-build` + Lambda `rqa-compare-lambda`(Q08 반영), kg-propose(Q10), `sns:Publish` `rqa-revision`·`rqa-ops`(Q09 반영, `events:PutEvents`는 받는 쪽이 없어 넣지 않음 — D-150) + Lambda `rqa-guard-lambda`(Q09 반영), 자기 Distributed Map 실행 권한(Q04·Q06) |
| `rqa-collect-lambda` | lambda | `s3` `raw/*`(+`_quarantine/`)·`staging/crawl/*`·`manifests/*` 읽기·쓰기, `manifests/input/*` 읽기, `s3:ListBucket`(접두 `staging/crawl/*` 조건 — 없는 robots 사본의 HeadObject가 404를 받게), 레지스트리 `dynamodb:GetItem/Query/PutItem/UpdateItem/ConditionCheckItem`(테이블 + 인덱스. `TransactWriteItems`는 IAM 액션이 아니고 항목 작업 권한으로 검사된다, D-112), 시크릿 `rqa/law-api`, KMS(`kms:ViaService` s3·dynamodb·secretsmanager) | `s3:PutObject` `review/same_label/*`(같은 판 표기 새 본문 보관, Q02 — D-073 · D-122, 기준선 `review/*`보다 좁힘. 구현됨). Playwright도 같은 역할 |
| `rqa-parse-lambda` | lambda | `s3:GetObject` `raw/*`·`parsed/*`, `s3:PutObject` `parsed/*`·`staging/review/*`(DeleteObject 없음), `s3:ListBucket`(prefix 조건 `parsed/`·`staging/review/`, D-115), `dynamodb:GetItem/Query`, KMS | Q08 반영: `s3:GetObject` `staging/parse/*` · `s3:PutObject` `staging/change/*` · `bedrock:InvokeModel`(노드 `compare` 모델만, `rqa_cdk.models.node_model_ids`) · `ssm:GetParameter` `/rqa/models/compare` · `rqa-compare-lambda` 로그 그룹(`roles.add_compare_permissions`). Q09 반영: `bedrock:ApplyGuardrail`(`rqa-ingest-guard` + 교차 리전 프로필) · `rqa-guard-lambda` 로그 그룹(`roles.add_guard_permissions`, D-150) |
| `rqa-manifest-lambda` | lambda | `s3:GetObject` `manifests/*`, `kms:Decrypt` | Q09 반영: `dynamodb:GetItem/Query`(무효화 대상 VER 항목 찾기, D-148) |
| `rqa-glue` | glue | `s3:GetObject` `parsed/*`·`staging/*`·`glue-assets/*`·`curated/kb/*`, `s3:ListBucket`(prefix 조건 `curated/kb/`·`staging/review/`·`parsed/`, D-115 · Q08 `staging/change/` · Q10 `kg/staging/`), Q10 `s3:GetObject` `kg/staging/*`(어휘 대기열) · `bedrock:InvokeModel`(`kg_propose`·`kg_verify` 모델만) · `ssm:GetParameter` `/rqa/models/kg_propose`·`kg_verify`(D-153 ⑦), `s3:Put/DeleteObject` `curated/kb/*`, `s3:PutObject` `kg/*`·`staging/load/*`(`plan.json`, D-102), `dynamodb:GetItem/Query/UpdateItem`, `rds-data` + 시크릿 `rqa/aurora-etl`, KMS, 로그 3개 액션(`/aws-glue/*`). `AWSGlueServiceRole` 안 붙임 | `bedrock:InvokeModel`(Haiku·Sonnet, kg-propose·kg-verify, Q10 — D-077) |
| `rqa-kb-main` | bedrock(`aws:SourceAccount` + `aws:SourceArn` 이 계정 `knowledge-base/*` — KB 자기 ARN은 순환이라, D-115) | `s3:GetObject/ListBucket` `curated/kb/*`, `bedrock:InvokeModel`(Titan V2), `rds-data` + `rds:DescribeDBClusters`(클러스터 1개) + 시크릿 `rqa/aurora-kb`, KMS | — |
| `rqa-ddl-lambda` | lambda | 마스터 시크릿·DB 사용자 시크릿 5개 `GetSecretValue`, `rds-data:ExecuteStatement/BatchExecuteStatement/BeginTransaction/CommitTransaction/RollbackTransaction`(클러스터 1개), KMS. 배포 때만 돈다 | — |
| `rqa-webcfg-lambda` | lambda | `cognito-idp:DescribeUserPoolClient`·`UpdateUserPoolClient`(User Pool 1개) | — |

- Glue 스크립트는 데이터 버킷 `glue-assets/`에 둔다(CDK 자산 버킷이 아니라). 그래야 `rqa-glue`가 부트스트랩 버킷 권한을 갖지 않는다. P05는 `BucketDeployment`로 `glue-assets/load/`에 `load.py`·`rqa_glue.zip`(`glue/`·`kg/`·`config/`)·`rqa_common` 휠을 올린다(D-115).

### 5.2 2차에 더하는 역할 7개와 3차·추가

| 역할 | 주체 | 핵심 권한 | 단계 |
| --- | --- | --- | --- |
| `rqa-collect-reason` | lambda | `s3:GetObject` `raw/*`, 레지스트리 `dynamodb:GetItem/UpdateItem`, SSM `/rqa/models/reason` 읽기, `bedrock:InvokeModel`(허용 모델), KMS(`kms:ViaService` s3·dynamodb), 로그. S3 쓰기·시크릿·Aurora 없음 | [2차] Q01(D-121, 구현됨) |
| `rqa-collect-runtime` | bedrock-agentcore | 관리형 Browser 세션(`StartBrowserSession` 등), `harness` 모델 `InvokeModel*`, 자기 로그·X-Ray·지표(네임스페이스 조건)·워크로드 토큰. 데이터 쓰기 0(S3·레지스트리 권한 없음, D-160) | [2차] 조건부 Q05 |
| `rqa-scheduler` | scheduler(`SourceArn`=스케줄) | `states:StartExecution`(수집 SF 1개) | [2차] Q04 |
| Gateway 서비스 역할(CDK L2가 만듦, 받은 이름 `rqa-gateway`는 쓰지 않음, D-163 ⑥) | bedrock-agentcore | `lambda:InvokeFunction`(도구 2개), 정책 엔진 권한은 L2가 붙임 | [2차] Q13 |
| `rqa-tool-lambda` | lambda | `bedrock:Retrieve`(KB), `bedrock:Rerank`(도쿄 조건, Q11), `bedrock:InvokeModel`(도쿄 rerank 모델만, Haiku 없음 D-163 ⑦), `rds-data` + 시크릿 `rqa/aurora-readonly`, `dynamodb:GetItem/Query`, `s3:GetObject` `kg/presence.json`(D-079), KMS | [2차] Q13 |
| `rqa-pretoken-lambda` | lambda | 로그만(Lambda `rqa-pretoken`, feature `pretoken_lambda`, D-163 ⑧) | [2차] 조건부 Q13 |
| `rqa-ci-github` | GitHub OIDC(sub = `repo:{github_repo}:ref:refs/heads/main`) | 평가용. `12-eval.md` 4.1절 단계(`check_gold --source aurora`·검색 평가·질의 처리·채점)가 CI에서 돌게: 시크릿 `rqa/ci-cognito`·`rqa/aurora-logwriter`·`rqa/aurora-readonly`, `rds-data`, `bedrock:Retrieve`(KB 메인), `bedrock:InvokeModel`(질의 처리 Haiku·채점 Opus), `bedrock:Rerank`·도쿄 rerank 모델(`rqa-tool-lambda`와 같은 조건, 검색 경로가 리랭크를 쓸 때), `ssm:GetParameter`(`/rqa/models/*`), `s3:PutObject` `eval/*`, KMS(D-102). Q17 구현에서 더함: 잡 환경을 읽는 `ssm:GetParameter*`(`/rqa/infra`·`/rqa/infra/*`)와 시크릿 `DescribeSecret`(D-166), `check_gold`가 원문을 보는 `s3:GetObject` `raw/*`, KMS는 별칭 `alias/rqa-data` 조건(D-168) | [2차] Q17 |
| `rqa-cd-github` | GitHub OIDC(sub = `repo:{github_repo}:environment:{github_env}`) | 배포용. CDK 부트스트랩 역할(deploy·file-publishing·image-publishing) AssumeRole, `ssm:GetParametersByPath`(`/rqa/infra/*`). SPA 업로드·CloudFront 무효화는 `BucketDeployment`가 하므로 S3·CloudFront 직접 권한 없음(D-102) | [2차] Q17 |
| `rqa-kb-compare` | bedrock | S3 Vectors 비교 KB | [3차] R07 |
| `rqa-pipes` · `rqa-firehose` | — | 추가 실습 | 이후 |

- 이름의 `ci`는 "평가"를 뜻한다(`rqa-ci-github`·`rqa-ci-m2m`·`rqa/ci-cognito`). 받은 이름이라 그대로 둔다.
- OIDC 신뢰 조건은 `aud = sts.amazonaws.com`과 sub **전체 문자열 일치**(`StringEquals`, 와일드카드 금지). 세션 3600초.

### 5.3 1차 원칙 예외와 해소 작업

| 예외 | 내용 | 해소 |
| --- | --- | --- |
| Runtime의 Aurora 시크릿 2개(받은 12 #13) | 1차는 도구 3개를 Runtime 안 함수로 돌려 `rqa-qa-runtime`이 `logwriter` + `readonly`를 읽음. "역할당 시크릿 1개"의 예외 | Q13에서 도구가 Lambda `rqa-tool-lambda`로 이동하며 해소 |
| 적재 마무리 | 전용 Lambda·역할 `rqa-ingest-finalize` 없음 — SF SDK 통합(받은 12 #7) | 해당 없음 |
| 함수 이름 = 역할 이름 | `rqa-parse-lambda`·`rqa-manifest-lambda`·`rqa-qa-runtime`·`rqa-kb-main`은 리소스 종류가 달라 충돌 없음 | 해당 없음 |
| 평가 역할의 Aurora 시크릿 2개 | `rqa-ci-github`는 읽기(`check_gold`·검색, readonly)와 결과 쓰기(`app.eval_*`, logwriter)를 한 잡에서 한다 | 해당 없음(평가 잡 1개) |

### 5.4 사람 권한(Identity Center)

`rqa-developer` 역할은 만들지 않는다. 사람이 직접 하는 일은 Identity Center 권한 세트로 한다(13절 4번, 지금은 `AdministratorAccess`). 권한 세트를 줄일 때 남길 최소 목록(D-102):

| 일 | 필요한 권한 |
| --- | --- |
| `make` 배포 대상(6.2절) | CDK 부트스트랩 역할 AssumeRole · `ssm:GetParameter*`(`/rqa/infra/*`·`/rqa/models/*`) · `ssm:PutParameter`(`/rqa/models/*`, 6.2절 되돌리기) · `lambda:PutFunctionConcurrency`·`DeleteFunctionConcurrency`(`rqa-web-api`) · `scheduler:UpdateSchedule`·`GetSchedule` · `states:ListExecutions`·`StopExecution` · `cognito-idp:AdminCreateUser`·`AdminAddUserToGroup` · `secretsmanager:PutSecretValue`(`rqa/law-api`)·`DeleteSecret`(`rqa/*`) |
| `make export`·`restore` | S3 읽기·쓰기(데이터 버킷), `dynamodb:Scan`·`BatchWriteItem`(`rqa-registry`), `rds-data`(+ 시크릿 `rqa/aurora-etl`), `bedrock:StartIngestionJob`, KMS |
| `manual_put.py`(`06-collect-dates.md`) | `rqa-collect-lambda`와 같은 S3(`raw/*`·`manifests/*`)·DynamoDB(`rqa-registry`)·KMS 권한. 실행 ID는 `collect-…` + `trigger = manual`(04 정규식 그대로, D-102) |
| `make leftovers` | `tag:GetResources`, 삭제 예약 KMS·시크릿 조회, `logs:PutRetentionPolicy`, ECR·자산 버킷 정리 |

- 계정 검사(`allowed_accounts`)는 `make` 대상·`manual_put.py`·CDK가 같은 곳(6.1절 `CDK_CTX`의 값)에서 읽는다(D-102).

### 5.5 권한 경계 — 구현하지 않음(운영 전환 참고, D-103)

권한 경계 정책·배포 실행 정책·경계 부트스트랩·`CliCredentialsStackSynthesizer`·자기 보호는 만들지 않는다. 운영 계정으로 옮길 때(12절) 참고할 규격만 둔다. 받은 05의 "`project` 태그 리소스만"은 태그 조건이 안 되는 리소스(파운데이션 모델·추론 프로파일·S3 객체)가 있어 그대로는 안 된다.

| 부분 | 참고 규격 |
| --- | --- |
| 허용 | 이 설계가 쓰는 서비스의 액션만 + `aws:RequestedRegion` ∈ {서울, 도쿄(bedrock만), us-east-1(CloudFront·IAM 등 전역)} |
| 이름 범위 | 접두 `rqa-*`·`rqa/*`·`/rqa/*`와 CDK 부트스트랩 리소스(`cdk-*`)만 |
| 명시 거부 | IAM 사용자·액세스 키 생성 · Organizations·Account · 경계 정책 수정·삭제·분리 · 경계 없는 `iam:CreateRole` · `rqa-*`·`cdk-*` 밖 `iam:PassRole` |

## 6. 배포 수명(사람)

근거: 받은 05 §6.1~§6.4 · 받은 `aws_setup.md` §7·§9 · 받은 P09 0절 · 받은 13 §8 · D-093. 에이전트는 이 절의 대상을 실행하지 않는다. `cdk diff`·`deploy`·`destroy`·`aws`는 에이전트 허용 목록에 넣지 않는다(D-023). 계정 값은 변수로만 쓰고 파일·커밋에 남기지 않는다.

### 6.1 처음 한 번(WSL bash)

```bash
aws sso login --profile "$AWS_PROFILE"
export AWS_REGION=ap-northeast-2
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
cd infra/cdk && uv sync && npm ci
npx cdk bootstrap aws://$ACCOUNT/ap-northeast-2        # 1차: 기본 부트스트랩(받은 12 #15)
export CDK_CTX="-c account=$ACCOUNT -c allowed_accounts=$ACCOUNT -c env=dev -c phase=1"   # 커밋 금지
```

- 도쿄 부트스트랩은 하지 않는다. 도쿄는 Rerank IAM 조건뿐이고 리소스가 없다.
- 2차에도 기본 부트스트랩 그대로다. 경계 부트스트랩은 하지 않는다(D-103).
- 이미지 자산(파싱·FastAPI·Runtime)은 arm64. 1차 수동 배포는 WSL `docker buildx`(QEMU, 느림). 빌드가 20분을 넘으면 Actions arm64 runner(받은 판단 C4, P04 배포에서 확인 — H-31).

### 6.2 `make` 대상(D-093)

전부 사람이 WSL에서 실행한다. 대상마다 먼저 `aws sts get-caller-identity`의 계정이 `allowed_accounts`에 있는지 검사하고, 아니면 멈춘다. 값은 SSM `/rqa/infra/*`에서 읽는다.

| 대상 | 하는 일 | 만드는 작업 |
| --- | --- | --- |
| `make deploy` | `make build-lambdas`(P02부터, D-112) → `cdk synth`(계정 검사·IAM 테스트) → `RqaSecurity → RqaNetwork → RqaData → RqaAgent → RqaIngest → RqaWeb`(phase 2는 `→ RqaObservability`) 순서로 스택별 배포, 스택별 시간 출력 → 드리프트 되돌리기(아래) → `make outputs`. `STACKS="RqaData RqaIngest"`로 일부만(순서는 유지). 이미 있는 스택은 변경분만 | P01(뒤 작업이 스택을 더함) |
| `make pause` | **일과 뒤 기본**(D-100). Scheduler 끔 · `rqa-web-api` 예약 동시성 0 · 실행 중인 수집·적재 SF 중지. 아무것도 지우지 않는다(스택 전부 유지). 비용이 튀거나 이상 동작일 때도 먼저 누르는 대상 | P02(웹 부분은 P07, Scheduler는 Q04) |
| `make resume` | 쓰기 시작할 때. `rqa-web-api` 예약 동시성을 `web_reserved_concurrency`로 되돌림. Scheduler는 `SCHEDULER=on`을 줄 때만 켠다(기본 꺼짐 유지) | P07 |
| `make down` | **고장·재설치용**(D-100). Scheduler 끔 → 실행 중 SF가 있으면 멈춤(없을 때만 진행, `FORCE=1`이면 중지) → `RqaObservability` → `RqaWeb` → `RqaIngest` → `RqaAgent` 삭제. `RqaSecurity`·`RqaNetwork`·`RqaData`(Cognito 포함)는 그대로 | P02 |
| `make down-all` | 오래 안 쓸 때(D-100). `make export`(6.7절, 필수) → `make down` → `RqaData` → `RqaNetwork` 삭제 → 남은 `rqa/*` 시크릿을 복구 대기 없이 즉시 삭제(`--force-delete-without-recovery`, D-102). `RqaSecurity`는 남긴다. `profile=prodlike`면 거부. 전체 정리는 `SECURITY=1`(아래) | P05 |
| `make leftovers` | 남은 리소스 조회(아래 표). `FIX=1`이면 정리까지 | P01 |
| `make user` | Cognito 첫 사용자(첫 배포와 `make down-all` 뒤에만 — User Pool은 `RqaData`라 `make down`에는 남는다): `admin-create-user` + `admin-add-user-to-group`. 이메일·그룹은 환경 변수 `RQA_USER_EMAIL`·`RQA_USER_GROUP`(기본 `admin`)로만 받고 파일·로그에 남기지 않는다. 임시 비밀번호는 Cognito가 메일로 보낸다 | P06 |
| `make export` · `make restore` | 최소 반출·복원(6.7절) | P05 뒤(전체형은 Q18) |
| `make export-full` | 반출 전체형: Aurora 테이블(CSV + JSONL)·레지스트리 → 데이터 버킷 `export/{export_id}/`, 30일 만료(6.7절, D-156) | Q18 |

- `make deploy`가 하는 일은 `npx cdk deploy <스택> $CDK_CTX --require-approval never`의 반복이다. `--outputs-file`은 쓰지 않는다(4절 규칙 3).
- `AuroraDdl`이 Data 배포 중 Aurora를 깨운다(0 ACU → 수십 초). 실패하면 `make deploy STACKS=RqaData`로 Data만 다시.
- 한 스택 20분 초과 또는 같은 오류 2회 → 실패한 스택만 다시(받은 P09 S0). 스택별 시간을 `docs/worklog.md`에 기록.
- 모델 첫 호출(Marketplace 구독·Anthropic 사용 목적 양식)은 Admin이 콘솔·CLI로 한 번씩(H-21).
- `make pause`와 R14의 모델 바꾸기는 CloudFormation 밖에서 값을 바꾼다(드리프트). CloudFormation은 템플릿이 그대로인 리소스를 다시 쓰지 않으므로, `make deploy`의 마지막 단계가 드리프트를 되돌린다: 웹 예약 동시성 복구(`make resume`과 같음) + SSM `/rqa/models/*`를 `config/models.yaml` 값으로 다시 쓰기. 그래서 R14로 바꾼 모델은 그날만이고 유지하려면 `models.yaml`을 PR로 고친다(D-100, H-38).

`make leftovers`가 보는 것:

| 대상 | 조회 | `FIX=1` |
| --- | --- | --- |
| `project=rqa` 태그 리소스 | `resourcegroupstaggingapi get-resources` 건수와 종류 | — |
| 삭제 예약 중인 KMS 키·시크릿 | 상태만(예약 기간에는 조회에 남는다, 추정) | 남은 `rqa/*` 시크릿을 `delete-secret --force-delete-without-recovery`(`make down-all`이 마지막에 하는 것과 같음) |
| 서비스가 스스로 만든 로그 그룹(Runtime·Glue 등) | 보존 기간이 없는 것 | 보존 14일 지정 |
| 부트스트랩 ECR 자산 이미지·자산 버킷 | 이미지 수·크기 | 최근 3개만 남기고 삭제, 자산 버킷 30일 넘은 객체 삭제 |
| KB·데이터 소스 | `RqaData`가 없는데 남은 것 | 삭제 |

### 6.3 대상별로 지우는 것·남는 것

| 상태 | 남는 것 | 사라지는 것 | 다시 쓰려면 |
| --- | --- | --- | --- |
| `make deploy` 뒤(쓰는 중) | 전부 | — | — |
| `make pause` 뒤(**일과 뒤 기본**, D-100) | 스택 전부와 그 안의 것: 데이터·Cognito 사용자와 `sub`·CloudFront 도메인·SSM 값. 웹은 호출이 막히고 Scheduler·SF는 멈춤 | 중지한 SF 실행의 진행분 | `make resume` |
| `make down` 뒤(고장·재설치용) | `RqaSecurity`(CloudTrail·Access Analyzer·2차 OIDC) · `RqaNetwork` · `RqaData`: S3 데이터(`raw/`·`parsed/`·`curated/`·`kg/`·`eval/`), 레지스트리, Aurora(조항·그래프·검토·`app.query_log`, 0 ACU 일시정지), KB와 벡터, Cognito User Pool·사용자·그룹 소속, 시크릿 7개(`rqa/law-api` 값 포함), KMS 키, SSM `/rqa/infra/*`의 Data 키 | SSM `/rqa/models/*`(다음 배포 때 `config/models.yaml` 값으로 다시 생김), Runtime 세션·[2차] Memory 내용·Guardrails·Gateway, SF 실행 이력, 로그 그룹, CloudFront 도메인(다음 배포 때 바뀜), [2차] 알람·대시보드·SNS 구독 | `make deploy` |
| `make down-all` 뒤(오래 안 쓸 때) | `RqaSecurity` · 부트스트랩(`CDKToolkit`: 자산 버킷·ECR) · 로컬 반출본 · 삭제 예약 중인 KMS 키 | 위 + 데이터 전부(S3·레지스트리·Aurora·KB 벡터), Cognito 사용자, `rqa/*` 시크릿(즉시 삭제)과 `rqa/law-api` 값 | `make deploy` → 법령 API 키 다시 넣기(H-24) → `make restore` → `make user` |
| 전체 정리(`make down-all SECURITY=1`) | 부트스트랩(손으로 지운다) | 위 + CloudTrail·로그 버킷, [2차] OIDC | 6.1절부터 |

- 일과 뒤 기본은 `make pause`다(D-100). `make down`이 아끼는 돈은 거의 없고(6.6절: Web·Ingest·Agent는 쓰지 않으면 0에 가깝다), 지우고 다시 만들면 CloudFront 도메인·손으로 바꾼 SSM 값이 바뀐다. 공개 끝점은 `make pause`가 웹 동시성 0으로 막는다.
- `make down`은 스택이 꼬였거나 다시 깔 때 쓴다. 오래 쓰지 않을 때는 반출 뒤 `make down-all`.
- 전체 정리 순서: CloudTrail 버킷을 비운다 → `RqaSecurity` 삭제.
- "끝났다"의 기준: `make leftovers`의 태그 조회가 0이거나, 남은 것이 삭제 예약 상태의 KMS 키뿐이다.

### 6.4 removal policy와 `profile`

| 리소스 | `profile=dev` | `profile=prodlike` | 이유 |
| --- | --- | --- | --- |
| S3 버킷(data·web) | DESTROY + `auto_delete_objects=True` | RETAIN | 받은 05 |
| CloudTrail 로그 버킷 | DESTROY, 자동 비움 없음(전체 정리 때 사람이 비움) | RETAIN | 상시 유지 스택이라 실수로 비워지지 않게 |
| Aurora | DESTROY, 스냅샷 없음(`aurora_final_snapshot=false`) | RETAIN + `deletion_protection=True` | dev의 보존은 논리 반출로 한다(6.7절) |
| Cognito User Pool | DESTROY | RETAIN | `RqaData`에 있어 `make down-all`에서만 지워진다(D-100) |
| DynamoDB | DESTROY | RETAIN | 받은 05 dev 기본값 |
| KMS 키 | DESTROY(= 삭제 예약, 최소 대기 7일) | RETAIN | `aurora_final_snapshot=true`면 dev에서도 RETAIN — 키가 지워지면 스냅샷을 못 쓴다 |
| Secrets | DESTROY | RETAIN | 스택 삭제는 복구 대기로 지우므로 `make down-all`이 마지막에 남은 `rqa/*`를 즉시 삭제한다(D-102) |
| KB·데이터 소스 | DESTROY(Bedrock `data_deletion_policy=RETAIN`, 3.3절) | 같음 | 받은 05 §6.4 |
| 로그 그룹 | CDK가 직접 생성, 14일, DESTROY | 90일 이상, RETAIN | 받은 05 |
| ECR 자산 | CDK 밖 — `make leftovers` | 같음 | 받은 05 |

- removal policy는 "그 스택을 지울 때" 무슨 일이 생기는지를 정한다. `make down`은 `RqaData`를 지우지 않으므로 dev의 DESTROY가 걸리는 것은 `make down-all`뿐이다.
- `profile=prodlike`에서는 `make down-all`이 거부되고 `make down`만 된다. 데이터 스택을 지우려면 사람이 삭제 보호를 풀어야 한다.
- 테스트: 템플릿의 `DeletionPolicy`가 profile 표와 같은지, `aurora_final_snapshot=true` + KMS DESTROY 조합이 synth에서 실패하는지.

### 6.5 배포 확인 절차(받은 P09 요약)

머지한 작업의 단계는 **다음 배포일에** 확인한다(D-037을 D-102로 보정): S0 = P01(+P07의 POST·SSE) · S1 = P02 · S2 = P03 · S3 = P04(+P05) · S4·S5 = P05 · S6·S7 = P06 · S8 = P07 · S9 = P08. 배포일 묶음 추천은 P03 뒤(S0~S2) · P05 뒤(S3~S5) · P08 뒤(S6~S9)이고, P09는 S0 → S9를 처음부터 다시 확인한다(H-40). 사람의 로컬 확인 배포는 `develop`에서 해도 되고, CI/CD(`cd.yml`) 배포는 `main`만이다(D-102). 단계마다 증거를 확인하고 수치를 `docs/worklog.md`에 적는다(D-024). 막히면 받은 문서의 "그래도 안 되면" 대체안으로 넘어가고 내려놓은 것을 작업 로그에 남긴다. 1차 범위만 확인(라우터·Gateway·Guardrails·리랭크는 2차). 계정 준비·Budgets(13절)는 P01 머지 뒤 첫 배포(단계 S0) 전에 끝낸다(H-19, D-102). 첫 배포 전 점검(H-39): `make check` · `make synth` · 계정이 `allowed_accounts`에 있는지 · Budgets 알람 3개. 증거의 정본은 `01-requirements.md` 7절이다.

| 단계 | 하는 일 | 끝났다는 증거 | 기록 수치 |
| --- | --- | --- | --- |
| S0 계정·기반 | 모델 호출 확인, 부트스트랩, Security → Network → Data, Web 골격 뒤 POST·SSE 왕복 | Haiku 5.5·Titan V2 각 1회 성공(2차: 도쿄 Rerank), POST·SSE 1회 | 스택별 배포 분 |
| S1 수집 | 표본 수집 + 직접 주소·손으로 받은 파일(`manual_put`) | 자동 대상이 수집되고, 직접 주소·`manual_put`을 더해 기관 8개 층 모두 `raw/` 1건 이상, 행마다 status(D-094) | 기관별 시간, BLOCKED 수, 수집 자동화율 |
| S2 날짜·결과 CSV | `date_rules` 승인 → 날짜 식별 → CSV | `status`가 `NEW`·`CHANGED`·`UNCHANGED`인 행은 모두 날짜 또는 `check_needed`, 엑셀에서 한글 정상(D-094) | 기관별 추출률, `collection_only` 비율 |
| S3 파싱 | 컨테이너 빌드·RIE 스모크 → 표본 파싱 | 문서마다 `report.json`(조항 수·누락), 스키마 통과 | 기대 대비 조항 수, missing 문서 수 |
| S4 적재·KB · S5 그래프(최소) | 적재 SF → KB 수집 1회 → 간선 3종 | 수집 작업 실패 0, 숫자 필터 + HYBRID Retrieve 1회, KB 스모크(기관 층화 표본 20개 중 19개 이상 자기 1위), 개정 사슬 1개 조회, 구간 겹침 0, 현행 판 1개 | 적재 시간, 조항 수, 간선 수 |
| S6 검색·도구 · S7 에이전트 | 도구 3개 단독 호출, Runtime 배포 | 도구마다 정상·0건 1회, 유형 3종(조항 검색·개정 이력·기관 비교)과 `as_of` 질의 1건에 인용 붙은 답(D-051), `cannot_answer`, `app.query_log` 행 | r@5(1차는 r@5만, D-102), 지연 p50, 인용 탈락 수, 0 ACU 재개 지연(H-33) |
| S8 웹 | Web 배포, `make user`, 브라우저 확인 | 로그인 → 질문 → 단계 표시 → 답, CSV 열림 | 첫 stage까지 초 |
| S9 평가 | 골든셋 검수 → 평가 | 수치 기록 틀 채움 | r@5(분모 수 함께), 인용 정확도, LLM 채점, 날짜 정확도 |

- Budgets 50 USD 알림이 오면 채점·일괄 평가를 멈춘다(받은 P09 S9).
- P09 마무리: `make down-all` → `make deploy` → `make restore` 시간 측정, `make leftovers` 확인, `make pause` 다음 날 Cost Explorer로 쉬는 동안의 상시 비용 확인(H-41). 받은 P09의 녹화·준비물 항목은 해커톤 전제라 가져오지 않는다.

### 6.6 상시 비용 추정

전부 (추정)이고 서울 요금 페이지와 Cost Explorer로 확인한다(H-41, 받은 판단 C9). 호출이 없을 때의 월 비용이다. 일과 뒤 기본 `make pause` 기준으로 쉬는 동안 **월 약 4~8 USD**다(D-100).

| 리소스 | 스택 | 월 비용(USD, 추정) | `pause` 뒤(기본) | `down` 뒤 | `down-all` 뒤 |
| --- | --- | --- | --- | --- | --- |
| KMS 키 `alias/rqa-data` | `RqaData` | 약 1 | 있음 | 있음 | 없음(삭제 예약 중 과금 없음) |
| Secrets 7개(DB 사용자 5 + 법령 API + 관리형 마스터) | `RqaData` | 약 2.8(개당 0.4) | 있음 | 있음 | 없음(즉시 삭제) |
| Aurora 저장소·백업(컴퓨트는 0 ACU 일시정지) | `RqaData` | GB당 약 0.1 — 수 GB면 1 미만 | 있음 | 있음 | 없음 |
| S3 데이터(이전 버전 7일 포함)·레지스트리 | `RqaData` | 1 미만 | 있음 | 있음 | 없음 |
| CloudTrail(관리 이벤트 첫 트레일 0) + 로그 버킷 | `RqaSecurity` | 0.1 미만 | 있음 | 있음 | 있음 |
| 부트스트랩 ECR 자산·자산 버킷 | `CDKToolkit` | GB당 약 0.1 — 이미지 3종이 쌓임 | 있음 | 있음 | 있음(`make leftovers FIX=1`로 줄임) |
| Cognito User Pool·사용자 | `RqaData` | 0에 가까움(사용자 1명) | 있음 | 있음 | 없음 |
| Lambda·SF·CloudFront·Runtime·SSM 모델 값 | Web·Ingest·Agent | 0에 가까움(호출당 과금) | 있음 | 없음 | 없음 |
| 로그 저장(14일) | 각 스택 | 0.1 미만 | 있음 | 없음 | 없음 |
| [2차] 알람(개당 약 0.1)·대시보드 1개 | `RqaObservability` | 1 안팎 | 있음 | 없음 | 없음 |
| [2차] Cognito M2M 클라이언트 | `RqaData` | 정액이 붙을 수 있음(확인 필요) | 있음 | 있음 | 없음 |
| **합계** | | | **약 4~8** | **약 4~8** | **0.5 미만** |

- 쓰는 동안의 변동비: Aurora가 깨어 있으면 ACU·시간 과금(최소 용량으로 시간당 약 0.1 USD, 추정), 모델 호출, Glue·Textract.
- 최악: Aurora가 일시정지하지 못하고 최대 4 ACU로 계속 돌면 월 수백 USD(추정). Budgets 알람과 `make pause`(실행 중 SF 중지·웹 동시성 0)가 이 경우의 장치다. 그래도 Aurora가 깨어 있으면 원인 연결을 찾는다.
- 재적재 비용(`down-all`을 고를 때): 재수집 시간 + Titan 임베딩 + 2차의 LLM 판정. `kg/judgement/`를 반출에 넣어 판정을 다시 사지 않는다(D-077).

### 6.7 반출·복원 최소형 [P05 뒤, 전체형은 Q18]

`make down-all` 전에 반드시 돈다. dev는 Aurora 스냅샷을 쓰지 않고 논리 반출을 쓴다(KMS 키가 지워져도 읽을 수 있다).

| 대상 | `make export` | `make restore` |
| --- | --- | --- |
| S3 `raw/`·`manifests/`·`parsed/`·`curated/`·`kg/`·`eval/` | 로컬 폴더로 `aws s3 sync` | 새 버킷으로 `aws s3 sync` |
| 레지스트리 `rqa-registry` | 전체 Scan → JSONL | `BatchWriteItem` |
| Aurora `meta`·`kg`·`review`·`app` | Data API SELECT → 테이블별 JSONL(작은 규모 전제). `app.query_log.question`도 들어간다(7.4절) | 마이그레이션 적용 뒤 Data API로 넣음(FK 순서) |
| KB 벡터(`bedrock_integration`) | 반출하지 않는다 | `curated/kb/`에서 `StartIngestionJob`으로 다시 만든다 |
| Cognito 사용자 | 반출하지 않는다 | `make user` |
| SSM `/rqa/models/*` | 반출하지 않는다(정본이 `config/models.yaml`, D-100) | 배포가 만든다 |

- 반출 위치: 리포 밖 로컬 폴더 `RQA_EXPORT_DIR`(기본 `~/rqa-export/{export_id}/`). 수집 원문이 들어 있으므로 리포에 넣지 않는다(7.4절).
- 끝 검사: 행 수·객체 수를 `manifest.json`에 적고 복원 뒤 같은지 대조한다.
- 스크립트 위치는 `scripts/ops/`(Python + boto3). 단위 테스트는 가짜 클라이언트로, 실행은 사람만.
- P05 구현(D-115): `scripts/ops/backup.py`를 `scripts/ops.sh`가 계정 검사 뒤 부른다. Aurora는 클러스터 관리형 마스터 시크릿으로 `to_jsonb(행)`을 테이블별 JSONL로 내보내고, 복원은 `jsonb_populate_record` INSERT(`ON CONFLICT DO NOTHING`)라 타입이 그대로다. 반출 폴더가 리포 안이면 거부한다. `down-all`은 `NO_EXPORT=1`이 없으면 늘 반출부터 한다.
- Q18 전체형(D-156): `make export-full` → 데이터 버킷 `export/{export_id}/`에 Aurora 테이블마다 `aurora/{table}.csv`·`aurora/{table}.jsonl`(로컬 반출과 같은 줄 — R18 로컬 재현과 같은 형식) · `registry.jsonl` · `manifest.json`(`kind: full`), 30일 만료(D-089). Parquet는 의존성이 없어 쓰지 않고 R18이 정한다. 버킷은 `make down-all`이 지우므로 긴 휴식의 백업은 여전히 로컬 `make export`다.

## 7. 보안·공개 리포

근거: 받은 13 §2 · `AGENTS.md` 2·2.1·3·7절 · `SECURITY.md` · `CONTRIBUTING.md` 6·7절 · 받은 05 §3.1·§5 · 받은 `aws_setup.md` §5 · 받은 02 §5.

### 7.1 공개 리포 규칙

| # | 규칙 | 검사 |
| --- | --- | --- |
| 1 | 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일을 커밋하지 않는다. 예시 계정은 `111111111111`·`123456789012`만 | `scripts/check-policy.sh`(ARN 안·`account` 키 뒤의 12자리) · CI `policy`. P01이 `rqa-{용도}-{12자리}` 꼴 이름 패턴을 더한다 |
| 2 | `cdk.context.json` · `cdk-outputs*.json` · `.env*` · `*.pem` · `*.local.json`(`.claude/settings.local.json` 포함) 커밋 금지 | `.gitignore` + P01이 `check-policy.sh`에 금지 파일 이름 규칙을 더한다(지금은 `.env`만 검사) |
| 3 | gitleaks를 처음부터 돌린다 | CI `policy`에 이미 있음(전체 git 기록, v8.30.1, D-017) |
| 4 | 조직·고객 이름, 기존 시스템·테이블 이름, 비공개 데이터·코드 금지 | 리뷰 |
| 5 | 수집 원문(`raw/`·`parsed/`·`curated/`)은 S3에만. 픽스처는 직접 쓴 짧은 글·짧은 발췌 | 리뷰 · 픽스처 크기 검사(`15-test-strategy.md`) |
| 6 | GitHub Actions에 장기 키 금지(OIDC만, Q17) | `check-policy.sh`(AWS 키 패턴) · 워크플로 리뷰 |
| 7 | 워크플로 권한: 쓰기 권한은 `cd.yml`·`eval.yml` 잡의 `id-token: write`만. `pull_request_target`·`workflow_run` 금지 | `check-policy.sh` 워크플로 규칙(스크립트 안 번호 4, Q17·D-168): 들여쓴 잡 수준 `id-token: write`만 두 파일에서 허용, `write-all`·두 트리거 금지 |

- `check-policy.sh`를 고칠 때마다 일부러 어긴 예로 실패하는지 확인한다(`AGENTS.md` 5절).
- `AGENTS.md` 3절: `.env`·API 키·AWS 키·토큰 커밋 금지(`.env.example`만) · 사람 승인(계획·구현 지시, 6절)을 건너뛰지 않음 · `main` 직접 push·공유 브랜치 force push 금지 · 허가 없는 외부 호스트 호출 금지 · 확인하지 않은 것을 "확인함"으로 쓰지 않음. 비밀이 올라갔으면 `SECURITY.md` 2절(키 폐기가 먼저).

### 7.2 비밀 처리

| 항목 | 규칙 |
| --- | --- |
| 이름 | `rqa/{이름}`: `rqa/aurora-kb`·`-etl`·`-app`·`-logwriter`·`-readonly`, `rqa/law-api`, `rqa/ci-cognito`[2차]. 1차 개수는 Aurora 관리형 마스터를 더해 7개(D-102) |
| 값의 출처 | DB 비밀번호와 `rqa/ci-cognito`는 CDK 생성. `rqa/law-api`만 사람이 넣는다 |
| 법령 API 키 | Data 스택 배포 뒤 `aws secretsmanager put-secret-value --secret-id rqa/law-api --secret-string '{"oc":"<OC 값>"}'`(H-24). 값은 코드·커밋·채팅에 남기지 않는다. `make down`으로는 지워지지 않고 `make down-all` 뒤에는 다시 넣는다 |
| 읽기 | 코드는 `boto3`로 실행 때 읽음. 환경 변수·로그에 값 금지. 로그에 토큰·`Authorization`·`X-Auth-Token`·법령 API `OC` 값(URL은 `mask_url`)·DB 비밀번호 금지 |
| 접근 | 역할마다 Aurora 시크릿 1개(1차 예외는 5.3절) · KMS는 `kms:ViaService` 조건 |
| 모델 ID·리소스 이름 | SSM·환경 변수로만. 하드코딩 금지 |
| 사람 값 | `collector_contact`·`alarm_email`·`github_repo`·`RQA_USER_EMAIL`은 `-c`·환경 변수로만 넘기고 어떤 파일에도 쓰지 않는다 |

### 7.3 장치와 경계

| 장치 | 내용 | 단계 |
| --- | --- | --- |
| 로그인 | SSO(장기 키 없음), Actions는 OIDC + 수동 승인 환경 | [1차] / [2차] |
| 계정 ID 검사 | `check-policy.sh`(7.1절 #1) + 코드 검사: `grep -rnE "[0-9]{12}" infra/cdk --include=*.py` 결과 없음(테스트 자리표시 제외, 받은 P01) | [1차] |
| 권한 경계 | 구현하지 않는다. 운영 전환 참고 규격만(5.5절, D-103) | — |
| cdk-nag | P01부터 `cdk synth`에서 **경고만**, 예외는 사유 주석과 함께 코드에(Trail 버킷 SSE-S3 등 — D-086). prodlike는 경고 → 오류(`nag_level`) | [1차] P01 |
| IAM 와일드카드 | 5절의 synth 테스트 | [1차] |
| 정책 불변식 테스트 | 모든 리소스에 `project` 태그 · 모든 버킷 TLS 강제·퍼블릭 차단 · Function URL `AWS_IAM` · 로그 그룹 보존 지정 · Lambda 전부 arm64 · removal이 profile 표와 같음 · 배포 Lambda에 `RQA_AUTH_MODE` 없음 | [1차] 각 스택 작업 |
| 외부 사이트 | 자동 테스트에서 규제 사이트 호출 금지(`tests/live`는 수동). robots Disallow는 `BLOCKED(robots_disallow)`, 예외는 Q02 이후 PR로만 | [1차] |
| AWS 호출 | 에이전트는 호출·배포하지 않음. `cdk diff`·`deploy`·`destroy`·`aws`는 허용 목록에 넣지 않는다. Claude Code 권한 초안은 개인 `.claude/settings.local.json`에만 둔다(D-023) | 상시 |
| Node | CDK CLI·SPA 도구·파싱 컨테이너는 Node 24.22.2 고정, npm 12.2.1 이상(`AGENTS.md` 2.1, D-041). 받은 WSL 안내의 Node 22·전역 CDK 설치는 쓰지 않는다 | 상시 |

GitHub 저장소 보안 설정(사람, Q17 전 — H-48):

| 설정 | 값 |
| --- | --- |
| Secret scanning + push protection | 켬 |
| 포크 PR 워크플로 | 모든 외부 기여자에게 승인 필요 |
| 기본 `GITHUB_TOKEN` 권한 | 읽기 전용 |
| `main` 브랜치 보호 | 필수 체크에 CI 잡(`policy`·`pr-rules`·`build-test` 등). `parse-ci`는 경로 조건 워크플로라 넣지 않는다(D-007 · D-102) |
| 환경 `{github_env}` | 필수 승인자 + 배포 브랜치 `main`만. 배포 역할 ARN·계정 ID·`-c` 값(9.1절)은 이 환경의 secret으로만 |
| 저장소 secret | 평가 역할(`rqa-ci-github`) ARN. 평가 잡은 환경을 쓰지 않아 환경 secret을 못 읽는다(D-102) |

### 7.4 데이터 신뢰 경계

| 경계 | 규칙 |
| --- | --- |
| 수집 원문 | 이용 조건을 확인 못 한 사이트의 원문은 S3(와 리포 밖 반출 폴더)에만 두고 저장소·화면 캡처로 내보내지 않는다. 로그인·CAPTCHA가 필요하면 받지 않는다(받은 13 §6) |
| 업로드[3차 R13] | `trust=untrusted`로 같은 파이프라인. Guardrails G3(프롬프트 공격 필터) 적용 |
| 근거 블록 | 조항 본문 안의 지시문은 따르지 않는다. promptfoo 20~30개로 검증(`12-eval.md`) |
| 웹 | 응답 헤더 정책(CSP·HSTS·nosniff), 스크립트가 렌더되지 않음(`11-web.md`) |
| 로그 | 토큰·이메일 금지. Bedrock 모델 호출 로깅은 켜지 않는다(13절). CloudWatch 14일 보존은 로그에만 걸린다 |
| 질문 원문 | `app.query_log.question`은 보존 기간 없이 둔다(사용자 본인 1인). 반출(6.7절)에 들어간다(D-102) |

## 8. 관찰

근거: 받은 02 §5 · 받은 11 §14 · 받은 05 §3.7 · 받은 13 §8.

### 8.1 1차

| 항목 | 값 |
| --- | --- |
| 로그 | CloudWatch 로그 그룹 14일(`log_retention_days`). 서비스 기본 경로(`/aws/lambda/rqa-*`, `/aws-glue/*`) |
| 형식 | 요청·문서 1건 = JSON 로그 한 줄. 지표는 같은 줄 또는 별도 EMF 줄, 네임스페이스 `RQA`. 필드·EMF 지표 이름은 `03-architecture.md` |
| 비용 감시 | Budgets 예산 3개(월 20·50·100 USD, 시작값). 예산마다 실제 100% + 예측 100% 알림. **비용 유형에서 크레딧·환불을 뺀다** — 크레딧이 있으면 순비용이 0이라 알림이 오지 않는다. 예측 알림은 사용 이력이 쌓이기 전에는 오지 않으므로 첫 달은 실제값 알림을 본다. 스택 밖, 콘솔(H-19) |
| 이상 감지 | Cost Anomaly Detection 모니터 1개(무료, 콘솔 — H-19) |
| 보는 법 | 알람·대시보드 없음. 로그와 SF 실행 기록의 `result_code`(11절) |

### 8.2 2차 Q18 — `RqaObservability`

알람 → 운영 SNS `rqa-ops` → 이메일. 개정 알림 토픽 `rqa-revision`과 분리. 2차 알람은 Lambda Errors · SF 실패 · Budgets만이다(D-103). 숫자는 시작값이고 `config/thresholds.yaml`의 `ops.alarm.*` 키에 둔다. Q18 구현은 알람 4개다: `rqa-alarm-lambda-errors`(차원 없는 계정 전체 Lambda `Errors` — a 계정은 rqa 전용) · `rqa-alarm-collect-failed` · `rqa-alarm-load-failed` · `rqa-alarm-load-timed-out`(SF는 이름 규칙 ARN), 5분·데이터 없음은 정상(D-154).

| 지표 | 출처 | 알람(시작값 · 키) |
| --- | --- | --- |
| 질문 수 | FastAPI 커스텀 지표 | — |
| 응답 지연 p50·p95 | AgentCore Observability | 대시보드만 |
| 토큰 비용 | GenAI Observability | Budgets로 대신 |
| KB hit/miss · `rerank_fallback` | 도구 Lambda 지표 | — |
| Guardrails 차단 | Bedrock 지표 | 대시보드만 |
| API·도구 오류 | Lambda Errors | `> 0`(5분) · `ops.alarm.lambda_errors` |
| Bedrock 스로틀 | InvocationThrottles | 대시보드만(D-103) |
| 수집 성공률 | SF 실패(받은 06 §17) | 실패 ≥ 1 · `ops.alarm.collect_failed` |
| 신선도·탐색 수 감소·AI 보완 연속 | EMF(조건의 정본은 `06-collect-dates.md` 14.6절) | Scheduler를 켤 때(H-43)만 만든다(D-103). 그 전에는 대시보드만 |
| 적재 실패·시간 초과·KB 수집 | SF·EMF | `> 0` · `ops.alarm.load_failed`, TimedOut ≥ 1 |
| `cannot_answer` 비율·검토 유입 | `app.query_log`, `review.item` | 대시보드만 |
| 사용자별 일일 요청 수 | FastAPI(`app.query_log` 행 수, `11-web.md` 11절) | 상한 `web.daily_requests_per_sub: 200`(D-057). 넘으면 거절, 집계가 실패하면 503(D-154). 일일 한도는 이것 하나(D-103) |
| 예산 | Budgets(스택 밖) | 20·50·100 USD |

- 대시보드·알람은 Q18. [3차] R12는 상시 온라인 평가가 아니라 배포일 질문 전수 채점이다(`12-eval.md`, D-103). 알람 1회 발생 시험이 Q18의 증거다(H-50).

## 9. CI/CD

근거: `CONTRIBUTING.md` 4·5·7절 · `.github/workflows/ci.yml` · `.github/dependabot.yml` · 받은 11 §12 · 받은 P00·P10 Q17 · D-017 · D-025 · D-087 · D-088.

### 9.1 지금 있는 것과 더할 것

PR 검사는 기존 `ci.yml`에 잡을 더한다. `pr.yml`은 만들지 않는다(D-025).

| 시점 | 워크플로·잡 | 내용 | AWS 역할 | 단계 |
| --- | --- | --- | --- | --- |
| 있음 | `ci.yml` `policy` | `check-policy.sh`(비밀·`.env`·계정 ID·Action SHA 고정) + gitleaks + Markdown 검사 | 없음 | 지금 |
| 있음 | `ci.yml` `pr-rules` | 브랜치 이름·PR 대상, PR 제목 | 없음 | 지금 |
| 있음 | Dependabot `github-actions` | 주 1회 `develop` 대상, 마이너·패치는 묶음 1개 | — | 지금 |
| PR | `ci.yml` `build-test` · `py39` | 단계 목록의 정본은 `03-architecture.md`(audit 포함). synth는 `infra/cdk`에서 `npm ci` 뒤 `make synth`(= `npx cdk synth`, 자격 증명 없이 `SYNTH_ACCOUNT`) + cdk-nag 경고. `py39`는 3.9 런타임 테스트. synth는 P01 뒤부터 실제로 돈다(D-102) | 없음 | [1차] P00 |
| PR | `ci.yml` `pg` | PostgreSQL(pgvector) 서비스 컨테이너에서 마이그레이션 적용·롤백, 그래프 SQL(D-050) | 없음 | [1차] P01 |
| PR | `ci.yml` `web` | SPA만(lint·test·빌드). FastAPI 테스트는 `build-test`(03 정본, D-102) | 없음 | [1차] P07 |
| P00 | Dependabot 생태계 추가 | pip(uv)·npm·docker. `.gitignore`·`.env.example`도 함께 | — | [1차] P00 |
| PR | `parse-ci.yml` | 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/` 변경 PR에서 AWS 없이 파싱 골든셋 검사. 경로 조건 워크플로라 필수 체크에 넣지 않는다(D-102) | 없음 | [2차] Q07 |
| 수동 | `cd.yml` | `workflow_dispatch`(`main` ref)만. arm64 runner에서 SPA 빌드 → `cdk deploy`(승인 환경 `{github_env}`). 이미지 자산·`BucketDeployment`·CloudFront 무효화가 모두 이 안에서 돈다. `aws s3 sync`는 쓰지 않는다(D-102) | `rqa-cd-github` | [2차] Q17 |
| 수동 | `eval.yml` | `workflow_dispatch`(`main` ref)만, 환경 없이. `eval.ci_env`(SSM `/rqa/infra/*`, D-166) → `run_qa.py --target runtime --split all --save all`(M2M 토큰) → 인젝션 세트(결정적 방어층, D-167) → `eval.gate`(`12-eval.md` 9.3절 정본) | `rqa-ci-github` | [2차] Q17 |

- 머지 자동 배포는 없다(D-088). 배포는 쓰는 날 사람이 고르고, 평소에는 `make pause` 상태다(D-100). 릴리즈 전에 사람이 `cd.yml` → `eval.yml`을 수동으로 돌리고(H-49) 결과를 릴리즈 PR에 적는다.
- 배포 잡만 승인 환경을 쓴다. 잡에 `environment:`를 쓰면 OIDC sub가 `environment:` 꼴로 바뀌므로, 환경 없는 평가 잡은 `ref:refs/heads/main` 꼴의 `rqa-ci-github`를 쓴다(5.2절).
- 평가 게이트(시작값, `config/thresholds.yaml`의 `eval.gate.*`, D-087): 커밋한 기준선 `eval/baselines/qa_all.json`(같은 `golden_sha`)보다 r@5 적중 문항이 2개 이상 줄어듦 · 정답 인용률 < 0.7 · 거절 재현율 < 1.0 · 거짓 거절률 > 0.2 · promptfoo 실패 > 0 → 작업 실패 = 릴리즈 보류(D-087을 D-102로 보정). 인용 정확도 0.85·적절성 0.8은 기록만. 계산·null·참고값 처리는 `12-eval.md` 9.3절.
- 동시 실행: concurrency group 1(실행당 예산).
- 모든 Action은 전체 커밋 SHA로 고정(`uses: owner/action@<40자> # vN`), 권한은 `contents: read` 기본, `cd.yml`·`eval.yml`의 잡만 `id-token: write`. `persist-credentials: false`, 외부 입력은 `env`로만 넘긴다(현행 `ci.yml` 방식). Q17은 7.1절 #7대로 `check-policy.sh`를 함께 고친다.
- 공개 리포의 Actions 로그는 공개다. 역할 ARN·계정 ID는 secret으로만 넣고(워크플로 YAML에 쓰지 않음) 자격 증명 단계에서 계정 ID 마스킹을 켠다. 배포 역할 ARN은 환경 secret, 평가 역할 ARN은 저장소 secret이다(평가 잡은 환경이 없다, D-102). 값은 SSM에서 읽고 로그에 찍지 않는다(4절 규칙 3).
- `cd.yml`이 `-c`로 넘기는 context(D-102): `account` · `allowed_accounts` · `collector_contact` · `alarm_email` · `github_repo`는 환경 secret에서, `phase=2` · `github_env`는 워크플로에 값으로. 로컬 `CDK_CTX`(6.1절)와 같은 키다.
- Q17 구현 값(D-168): 승인 환경 이름 `rqa-deploy`(context `github_env` 기본값). 환경 secret 이름은 `AWS_ROLE_ARN`·`AWS_ACCOUNT`·`ALLOWED_ACCOUNTS`·`COLLECTOR_CONTACT`·`ALARM_EMAIL`·`RQA_GITHUB_REPO`(GitHub가 `GITHUB_` 접두사를 막음), 저장소 secret은 `AWS_EVAL_ROLE_ARN`. 계정에 GitHub OIDC 공급자가 이미 있으면 `-c github_oidc_provider_arn=…`로 재사용(계정당 URL 하나). `cd.yml`은 `cdk deploy --all` 앞에 호출자 계정이 `AWS_ACCOUNT`이고 `ALLOWED_ACCOUNTS` 안인지 본다. `make pause` 뒤의 웹 동시성은 CloudFormation이 되돌리지 않으므로 배포 뒤 사람이 `make resume`. `make synth PHASE=2`는 가짜 `SYNTH_GITHUB_REPO`를 넘긴다.
- 에이전트는 이 워크플로를 만들되 실행·승인하지 않는다.

## 10. 비용

근거: 받은 13 §8 · 받은 `aws_setup.md` §1 · 받은 14 §1(R16~R18) · 받은 판단 B16.

| 규칙 | 값 |
| --- | --- |
| 먼저 | Budgets 예산 3개(8.1절)와 Cost Anomaly Detection, Cost Explorer 켜기(데이터는 하루 뒤부터) — H-19 |
| 배포 수명 | 쓰는 날 `make resume`(코드가 바뀌었으면 `make deploy`), 일과 뒤 `make pause`, 오래 안 쓸 때 반출 뒤 `make down-all`(6.3절, D-100) |
| 급할 때 | `make pause`(6.2절) |
| 모델 | Haiku 위주. 조합 노드 기본도 Haiku 5.5로 시작(D-057). Opus는 골든셋 채점·감사 때만. 모델 ID는 `config/models.yaml`·SSM |
| Aurora | 최소 0 ACU(일시정지 300초), 최대 ACU 4(시작값, 받은 판단 B16) |
| 켜는 시점 | 247건 전체 수집(Q04)과 Scheduler는 비용을 잰 뒤 켠다. Scheduler 기본은 꺼짐(H-43) |
| 평가 | Budgets 50 USD 알림이 오면 채점·일괄 평가를 멈춘다 |
| 상시 비용 | 6.6절 표(`make pause` 기준 월 약 4~8 USD, 추정). 실제 금액은 첫 `make pause` 다음 날 Cost Explorer로 확인(H-41, D-100) |
| 단가 | Claude 5.5 서울 단가는 확인 필요(받은 판단 C9) |

3차(이름과 증거만, 설계는 해당 작업에서):

| 작업 | 이름 | 증거 |
| --- | --- | --- |
| R16 | 비용 레이어 L0~L8을 CDK context로 켜고 끄기(옵션 B: VPC 없는 서버리스) | 레이어별 배포·삭제 시간과 하루 비용 기록 |
| R17 | 로컬 구성(docker compose, `config/runtime.{local,hybrid-kb}.yaml`, 어댑터) | 같은 골든셋이 aws·hybrid-kb·local 3 프로필에서 돎 |
| R18 | 반출·재현: Aurora·레지스트리·S3를 반출해 로컬에서 다시 띄움 | 반출본으로 로컬 결과 CSV·답이 AWS판과 같음 |

## 11. 운영 멈춤 장치·작업 로그·DB 변경

근거: 받은 11 §15·§15-1·§15-2 · 받은 06 §3-3 · 받은 07 §8. 값은 1차부터 내고 장치 전부는 [2차] Q18.

| 장치 | 규칙 |
| --- | --- |
| `result_code` | 수집·적재 SF 마지막 상태: `OK` · `COLLECT_FAILED` · `LOAD_HELD` · `LOAD_FAILED` · `LOCKED`. 지표·알람이 이 한 값을 본다. 잠금을 못 얻은 적재 실행도 `RUN#…`/`META`에 `LOCKED`를 남긴다(Q18, D-154) |
| 멈춰야 할 때 | 실행 겹침 = 잠금 · 건수 10% 감소 = KB 수집 보류(2차) · 그래프 줄어듦 가드 · 한도 초과 = 실행 실패 · 차단·급감 = 새 판 없음 |
| 사람이 멈춤 | `make pause`(6.2절). 1차부터 있다 |
| 알림 메일 | 실질 변경이 있을 때만. 묶음 순서 개정 → 검토 필요 → 목록 갱신, 머리 한 줄 `개정 N · 검토 N · 목록 N`. 제목·첫 줄은 ASCII로 시작, 본문 길이 제한 |
| 적재 지문 대조 | [3차] R03. 두 실행 결과를 문서 단위로(`summary.json` 문서별 값) 비교한 표. 계정이 하나라 재배포·복원 전후와 로컬 재현(R18) 비교로 쓴다. Q09는 알림 메일 형식 검사만(`12-eval.md` EV-14, D-102) |
| 작업 로그 | `docs/worklog.md` 하나(D-024)에 배경 · 작업 · 결과(수치) · 후속 4칸, 덧붙이기만(앞 기록 안 고침). 시작값을 바꾸면 값과 이유를 적는다. 실험은 같은 파일의 "실험" 표에 실행 한 번 = 한 줄(`17-experiments.md` 7절) |

작업 로그 한 건 형식(제목 줄의 날짜·시각은 실행한 때, 단계 코드는 S0~S9):

```markdown
## YYYY-MM-DD HH:MM · S4
- 배경: KB 숫자 필터 + HYBRID 0건
- 작업: 필터를 도구 후처리로, 후보 30 → 60
- 결과: 자기 검색 통과 수, 기관별 질의 통과 수(수치로)
- 후속: thresholds.yaml search.retrieve_n = 60
```

DB 변경 절차(받은 11 §15-2):

| # | 규칙 |
| --- | --- |
| 1 | `db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql` + `…_rollback.sql` 짝(받은 02 §3). 모든 `.sql`에 짝이 있는지 검사 |
| 2 | 먼저 PR CI의 PostgreSQL 서비스 컨테이너에서 적용·되돌리기 시험(잡 `pg`, D-050). 배포 뒤 스모크는 Aurora의 `rqa_test` 스키마에서만 |
| 3 | 삭제는 ID를 정확히 열거(조건 삭제 금지) |
| 4 | 칸은 추가만. 바꾸려면 새 칸 + 옮기기 + 옛 칸 유지 |
| 5 | 적용은 `AuroraDdl` 커스텀 리소스(장부 `meta.schema_migration`에 없는 것만), PR 승인 뒤 사람이 `make deploy STACKS=RqaData`. 적용한 파일은 고치지 않는다 |
| 6 | 작업 로그 1줄 |

## 12. production으로 넓힐 때 바꾸는 값

근거: 받은 05 §7 · 받은 판단 B16. 받은 범위는 dev 하나이고 운영 배포는 아니다(받은 결정 운영-R18). 이 리포가 구현하는 것은 `profile` 하나다: removal 정책·Aurora `deletion_protection`·`make down-all` 거부(6.4절). synth 테스트까지만 한다. 아래 표의 나머지 값과 2.1절 표에 없는 키(`aurora_backup_days`·`ddb_pitr`·`aurora_readers`·`waf`·`boundary_bootstrap`·`secret_rotation_days`·`cognito_mfa`·`trail_data_events`·`obs_online`·`vpc_mode`)는 **운영 전환 때 참고**로만 두고 만들지 않는다(D-103).

| 영역 | dev(지금) | 운영 전환 참고 | context 키(참고) |
| --- | --- | --- | --- |
| 환경 분리 | 계정 1개, `env=dev` | 환경마다 계정 분리(이름 규칙 그대로, `allowed_accounts`에 그 계정만) | `account` · `env` · `allowed_accounts` |
| 삭제 보호 | DESTROY(6.4절) | S3·DynamoDB·Aurora·KMS·Secrets RETAIN, Aurora `deletion_protection=True`, 스택 종료 보호, `make down-all` 거부 | `profile` |
| 백업 | Aurora 1일, PITR 끔, S3 이전 버전 7일, 스냅샷 없음 | Aurora 7~35일, 삭제 때 스냅샷, DynamoDB PITR 켬, S3 이전 버전 30일, AWS Backup(선택) | `aurora_backup_days` · `aurora_final_snapshot` · `ddb_pitr` · `s3_noncurrent_days` |
| 용량 | Aurora 0 ACU 일시정지 | 최소 0.5 ACU, 리더 1개(다른 AZ) | `aurora_min_acu` · `aurora_readers` |
| 알람 | 없음(1차) / Observability(2차) | Observability 필수, 알람 → 운영 SNS → 이메일·온콜 | `layers+=obs` · `alarm_email` |
| WAF | 없음(받은 결정 웹-R2) | CloudFront WAF(관리형 규칙 + 속도 제한) | `waf=on` |
| 권한 경계 | 기본 부트스트랩(경계 없음, D-103) | 경계 부트스트랩 필수(5.5절 참고 규격), cdk-nag 경고 → 오류 | `boundary_bootstrap` · `nag_level` |
| 키 위치 | KMS는 Data, Trail 버킷 SSE-S3 | KMS 키를 `RqaSecurity`로, Trail도 같은 키(받은 12 #14, D-086) | `profile` |
| 비밀 교체 | 수동 | Aurora 사용자 시크릿 회전 Lambda(30일), CI 클라이언트 재발급 절차 | `secret_rotation_days` |
| 인증 | MFA 선택(TOTP) | MFA 필수, 고급 보안(위험 기반) 검토 | `cognito_mfa=required` |
| 한도 | 웹 예약 동시성 10, Map 5 | 부하 시험으로 정함. Bedrock TPM·Textract TPS 상향 요청 | `web_reserved_concurrency` · `map_concurrency` |
| 로그 보존 | 14일 | 90일 이상, CloudTrail 데이터 이벤트(S3 `rqa-data`) 켬 | `log_retention_days` · `trail_data_events` |
| 관찰 | 기본 로그 | Transaction Search·Evaluations 온라인 표본 | `features+=obs_online` |
| 배포 | 수동(WSL `make`) | GitHub Actions OIDC + 승인 환경만 | `oidc_ci` |
| 네트워크 | VPC 밖 실행 | 규정상 필요할 때만 인터페이스 엔드포인트·Runtime VPC 모드 | `vpc_mode` |

## 13. AWS 준비(사람)

근거: 받은 `aws_setup.md` §1~§8. 시점은 P01 머지 뒤, 첫 배포(단계 S0) 전이다(H-19, D-102). 콘솔은 직접 누르고 명령은 WSL bash. 이메일·계정 값은 이 리포에 쓰지 않는다. 각 단계의 확인 신호가 나오면 다음으로 간다.

| 순서 | 할 일 | 확인 신호 | H |
| --- | --- | --- | --- |
| 1 | 루트 MFA 켜기(Security credentials → Assign MFA device). 루트 액세스 키가 없는지 확인 | MFA 장치가 목록에 보임, 루트 키 0개 | H-19 · H-23 |
| 2 | 플랜 확인(Billing and Cost Management). 프리 플랜은 글로벌 추론 프로파일(Claude 5.5)을 못 쓸 수 있다(받은 판단 C1, 확인 필요). 4번의 Identity Center는 Organizations가 필요하고, 프리 플랜 계정은 그때 유료 플랜으로 바뀔 수 있다(추정). 그래서 플랜을 **4번 전에** 정한다. 크레딧은 유료 플랜에서도 먼저 쓰인다 | 플랜 화면 | H-19 |
| 3 | Budgets 예산 3개(월 20·50·100 USD, 실제 + 예측, **크레딧·환불 제외**, 이메일) · Cost Anomaly Detection 모니터 1개 · Cost Explorer 켜기 | 예산 3개 존재, 비용 유형에 크레딧이 빠져 있음 | H-19 |
| 4 | 서울(`ap-northeast-2`)에서 IAM Identity Center 켜기 → 본인 사용자 → 권한 세트 `AdministratorAccess`(세션 8시간, 줄일 때의 최소 목록은 5.4절) → 계정에 사용자·권한 세트 할당 → 포털 URL 확인 | 포털 로그인 | H-20 |
| 5 | `aws configure sso --profile rqa`(포털 URL, 리전 `ap-northeast-2`) → `aws sso login --profile rqa` → `export AWS_PROFILE=rqa AWS_REGION=ap-northeast-2` | `aws sts get-caller-identity`가 계정 반환 | H-20 |
| 6 | 계정 수준 가드: S3 계정 퍼블릭 액세스 차단 켜기 · Bedrock 모델 호출 로깅이 꺼져 있는지 확인(질문 원문이 따로 쌓이지 않게) | 설정 화면 | H-23 |
| 7 | Bedrock 모델(서울): Claude Haiku 5.5·Sonnet 5.5·Opus 5.5(글로벌 추론 프로파일), Titan Text Embeddings V2. Anthropic 첫 사용 목적 양식 1회(화면 문구 확인 필요). 도쿄 Cohere Rerank 3.5 가능 확인(Q11). 나온 모델 ID는 `config/models.yaml`에만 쓴다 | `aws bedrock list-inference-profiles --region ap-northeast-2`에 claude 프로파일, `bedrock-runtime converse` ping 성공 | H-21 |
| 8 | 서비스 한도(서울): Lambda 동시 실행(새 계정은 낮을 수 있음, 예약 동시성 10을 쓰려면 여유 필요, 낮으면 증가 요청), Bedrock 모델별 분당 토큰·요청, Textract 동시 작업(Q06) — 화면 값을 기록 | 값을 `docs/worklog.md`에 | H-21 |
| 9 | 법령 Open API 키 신청(open.law.go.kr, 이메일 ID가 `OC` 값). 승인 뒤 `RqaData` 배포 후 `rqa/law-api`에 넣기(7.2절) | 승인 메일, 시크릿 값 존재 | H-24 |
| 10 | WSL 도구: AWS CLI v2 · Node **24.22.2**(`.nvmrc`) · `uv` · Docker(WSL 연동) buildx arm64. CDK CLI는 `infra/cdk`에서 `npm ci`로 받는다 | `aws --version; node -v; npx cdk --version; uv --version; docker buildx ls`에 arm64 | H-22 |
| 11 | `npx cdk bootstrap aws://$ACCOUNT/ap-northeast-2` 1회(6.1절) | 부트스트랩 스택 생성 | H-22 |

arm64 빌드 준비 명령은 받은 `aws_setup.md` §6(`tonistiigi/binfmt`, `docker buildx create`)을 따른다. Node 설치는 그 절의 `setup_22.x`가 아니라 `.nvmrc`를 읽는 방식으로 한다.

## 14. 구현 순서

| 작업 | 이 문서에서 만드는 것 | 증거 |
| --- | --- | --- |
| P00 | `ci.yml`에 `build-test`·`py39` 잡, Dependabot 생태계 | `make synth`는 "건너뜀"으로 성공 |
| P01 | `infra/cdk/` 골격(`Ctx`·`naming`·`tags`·`roles`·`nag`) · `RqaSecurity`(1차)·`RqaNetwork`·`RqaData`(KB 제외) · `AuroraDdl` + `rqa-ddl-lambda` · SSM Data 키 · 와일드카드·정책 불변식·context 규칙 테스트 · `ci.yml` `pg` 잡 · `make deploy`·`leftovers`·`outputs`·`env` · `.gitignore`·`check-policy.sh` 보강(7.1절 #1·#2) | `make synth` 3스택, 테스트 통과, 일부러 어긴 예가 `check-policy.sh`에서 실패 |
| P02 | `RqaIngest`(수집 Lambda 4개·수집 SF·역할 2개) · `make down`·`pause`(수집 부분) · SSM `collect_sfn_arn` | synth에 `RqaIngest` 포함 |
| P04 | 파싱 Lambda(컨테이너) · `rqa-parse-lambda` | synth, 이미지 빌드는 사람(H-31) |
| P05 | KB 메인·`rqa-kb-main` · 적재 SF·Glue·역할 3개 · SSM `kb_id`·`kb_data_source_id`·`ingest_sfn_arn` · 그 뒤 최소 반출·복원(`make export`·`restore`·`down-all`, 6.7절) | synth에 KB·SF·Glue 포함, 반출·복원 단위 테스트 |
| P06 | `RqaData`에 Cognito(D-100) · `RqaAgent`(Runtime·SSM 모델) · `make user` · SSM Cognito·Agent 키 | synth에 Cognito(`RqaData`)와 `RqaAgent` 포함 |
| P07 | `RqaWeb`(SPA 버킷·FastAPI·Function URL·CloudFront·`BucketDeployment`·`CognitoCallback` + `rqa-webcfg-lambda`) · `make resume`·`pause`(웹 부분) · SSM `web_url` · `ci.yml` `web` 잡 | synth에 `RqaWeb` 포함 |
| Q03~Q14 | 각 작업이 2.2절 feature를 켜고 3절의 [2차] 리소스·5절의 권한을 더한다 | 작업 카드(`14-delivery-plan.md`) |
| Q17 | OIDC 공급자·역할 2개(sub 고정) · `cd.yml`·`eval.yml` · `check-policy.sh` 규칙 5 고침. 권한 경계는 만들지 않는다(D-103) | 9절 수용 기준 |
| Q18 | `RqaObservability` · 알람(Lambda Errors·SF 실패, D-103)·대시보드 · 일일 요청 상한 · 전체형 반출(`export/`) | 알람 1회 발생 시험 · 반출 1회 실행(H-50) |
| R16~R18 | 10절 표 | 10절 표 |

## 15. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-019 | 재검토에서 채운 인프라 세부 | `RqaSecurity` 상시 유지 · Aurora 엔진·일시정지·암호화 · `AuroraDdl` 동작과 `rqa-ddl-lambda` · `layers`·`features` 해석 규칙 · 와일드카드 허용 목록 · `rqa-boundary` 규격(D-103으로 참고만) · OIDC 세부 · Budgets 설정 · 상시 비용 표 | 2.2 · 3.1 · 3.3 · 5 · 5.5 · 6.6 · 8.1 · 9 |
| D-021 | 기술 스택 | CDK(Python) · 서울 리전 서버리스 · Node 24.22.2 | 1 · 7.3 |
| D-023 | Claude Code 권한 초안 | 개인 `.claude/settings.local.json`에만. `cdk diff·deploy·destroy`·`aws`는 허용하지 않음 | 6 · 7.3 |
| D-024 | 운영 기록 | `docs/worklog.md` 하나 | 6.5 · 11 |
| D-025 | CI 잡·`make` 대상 | `ci.yml`에 잡 추가(`pr.yml` 없음) · `make outputs`·`env` | 4 · 9.1 |
| D-028 | 수집 연락처 | context `collector_contact` → 환경 변수 | 2.1 · 3.5 · 7.2 |
| D-112 | P02 구현 값 | `rqa-collect-lambda` 레지스트리 권한은 항목 작업 · `rqa-sfn-collect` 1차는 S3·KMS 없음 · SF 로그·X-Ray는 Q18(cdk-nag 예외) · `make deploy`가 먼저 `make build-lambdas` | 3.5 · 5.1 · 6.2 |
| D-037 | 배포 확인 시점 | 머지한 작업의 단계를 다음 배포일에(D-102 보정), P09는 전체 재확인 | 6.5 |
| D-041 | Node 버전 | 24.22.2(파싱 컨테이너·SPA·CDK CLI) | 1.1 · 3.5 · 7.3 · 13 |
| D-050 | SQL 테스트 장소 | PR CI의 PostgreSQL 서비스 컨테이너(잡 `pg`) | 3.3 · 9.1 · 11 |
| D-051 · D-094 | 1차 단계 증거 | S1·S2·S7·KB 스모크 기준 보정 | 6.5 |
| D-057 | 조합 모델·일일 상한 | Haiku 5.5로 시작 · `web.daily_requests_per_sub: 200` | 8.2 · 10 |
| D-060 | 프롬프트·기준선 | Prompt Management 안 만듦 · 기준선은 `eval/baselines/` | 2.2 · 9.1 |
| D-064 | SPA 토큰 수명 | access·id 30분, refresh 8시간 | 3.3 |
| D-066 · D-091 | 웹 역할의 3차 권한 | 모델 바꾸기 R14 · 검토함 실행 R19 | 5.1 |
| D-077 · D-079 | 그래프 모델·존재표 권한 | SSM `kg_propose`·`kg_verify` · `kg/presence.json` 읽기 | 3.4 · 5.1 · 5.2 |
| D-084 | Memory | SUMMARIZATION 끔 | 3.4 |
| D-086 | Trail 버킷 암호화 | 2차 최종도 SSE-S3, 키 이동은 prodlike만 | 3.1 · 12 |
| D-087 | CI 게이트 | `eval.gate.*` 시작값 5개, 기준선은 커밋한 `eval/baselines/qa_all.json`(D-102 보정) | 9.1 |
| D-088 | CD 트리거 | `cd.yml`·`eval.yml` 수동 실행만, 배포 잡만 승인 환경 | 5.2 · 9.1 |
| D-089 | `export/` 수명 | 30일(`s3_export_expire_days`) | 2.1 · 3.3 · 6.7 |
| D-093 | 배포 수명 | `make deploy`·`down`·`down-all`·`pause`·`resume`·`leftovers`·`user` | 6.2~6.7 |
| D-095 | 마이그레이션 장부 | `meta.schema_migration` | 3.3 · 11 |
| D-096 | Cognito 콜백·SPA 설정 | `RqaWeb` 커스텀 리소스 · `/config.json` | 3.3 · 3.6 |
| D-100 | 일과 뒤 기본(DN-71) | `make pause`(스택 전부 유지) · `make down`은 고장·재설치용 · 오래 안 쓸 때 반출 뒤 `make down-all` · Cognito를 `RqaData`로 · 모델 ID 정본은 `config/models.yaml`, SSM은 배포 때 그 값으로(R14 변경은 다음 배포에서 되돌아감) · 쉬는 동안 월 4~8 USD 추정 | 0 · 2 · 3.3 · 3.4 · 3.6 · 4 · 6.2~6.7 · 10 · 14 |
| D-102 | 정합성 보정 | 배포 확인은 다음 배포일에 · 로컬 확인 배포는 `develop`도 됨, `cd.yml`은 `main`만 · `PHASE=2`는 처음 Q PR · Secrets 7개 · Agent props 시크릿 2개 → Q13부터 1개 · `eval.yml` `--split all --save all` · 평가 역할 권한·저장소 secret · `cd.yml` `-c` 목록 · SPA는 `BucketDeployment`만 · `down-all`이 시크릿 즉시 삭제 · `web` 잡 = SPA · parse-ci 필수 체크 아님 · Glue `staging/load/*`·`curated/kb/*` · 웹 S3 권한 없음 · 사람 권한 목록 · 질문 원문 보존 | 1.3 · 2.2 · 3.3 · 3.5 · 4 · 5 · 6 · 7 · 9 · 11 |
| D-103 | 과도 정리 | 권한 경계 묶음 구현 안 함(Q17은 OIDC 역할 2개 + sub 고정) · prodlike는 `profile` 하나만 구현, 나머지는 참고 표 · 2차 알람은 Lambda Errors·SF 실패·Budgets · `RqaAccess` 삭제 · 일일 한도는 웹 하나 | 0 · 1 · 3 · 5.5 · 7.3 · 8.2 · 12 · 14 |
| D-154 | Q18 관찰·멈춤 장치 | 알람 4개(계정 전체 Lambda `Errors` · SF 실패 2 · 시간 초과) · SNS TLS만 · SF 로그 `ALL`·실행 데이터 뺌·X-Ray · 잠금 거부도 `LOCKED` 기록 · 일일 상한 집계 실패는 503 | 3.5 · 3.7 · 8.2 · 11 |
| D-156 | 반출 전체형 | `make export-full` → `export/{export_id}/` CSV + JSONL · Parquet 안 씀 · Glue 보안 구성은 운영 전환 때 | 6.2 · 6.7 |
| D-130 | Q11 리랭크 권한 | feature `rerank`(2차 on) · Ctx `rerank_region` · `rqa-qa-runtime`에 `bedrock:Rerank`(도쿄 조건)·리랭크 모델 InvokeModel, Q13에서 도구 Lambda로 옮김 | 2.2 · 5.1 |
| D-144 | Q14 Guardrails·Memory 리소스 | feature `guardrails`·`memory`(2차 on, `runtime`에 기댐) · Ctx `guardrail_profile`·`memory_expiry_days` · 가드 2개 + 버전 · Memory USER_PREFERENCE만 · Runtime 환경 변수 6개 | 2.1 · 2.2 · 3.4 · 5.1 |

- 남은 사람 결정: 없음.

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 날짜·일정 표기 | "12/7 확인", "12/9 결과" | 확인 시점은 작업 ID·단계로 | 받은 13 §1 · `AGENTS.md` 4절 |
| 계정 수 | 리허설 계정 + 현장 계정 | 개인 계정 1개. `allowed_accounts`는 그 1개 | 받은 13 §1 |
| 해커톤 항목 | 현장 확인·준비물·녹화·적재 지문의 두 계정 대조 | 가져오지 않음. 지문 대조는 재배포·복원·로컬 재현 비교로 | 해커톤 전제 |
| 삭제 | 끝나면 스택 6개를 역순으로 전부 `cdk destroy` | 일과 뒤 `make pause`(지우지 않음). `make down`(Web·Ingest·Agent·Observability)은 고장·재설치용, `make down-all`(반출 뒤 Data·Network까지)은 오래 안 쓸 때. `RqaSecurity`는 상시 유지 | 지우고 다시 만들면 수집 원문·개정 이력·사용자·도메인이 바뀌고 아끼는 돈은 월 수 USD(D-093 · D-100) |
| Aurora 스냅샷 | dev "DESTROY(또는 의도한 스냅샷 1개)" | dev는 스냅샷 없이 논리 반출. 스냅샷을 켜면 KMS 키 RETAIN 강제 | 키가 삭제 예약되면 스냅샷을 못 쓴다(D-019) |
| KB 데이터 소스 RETAIN | removal policy 표에 RETAIN, 남는 것 목록 | Bedrock `data_deletion_policy=RETAIN` + CloudFormation DESTROY | 받은 이유(삭제 실패 방지)는 앞의 것으로 풀리고 고아 리소스가 안 남는다(D-019) |
| 스택 출력 | `CfnOutput` + SSM 두 곳, `--outputs-file` | SSM `/rqa/infra/*`만 | 스택별 배포가 출력 파일을 덮어쓰고 공개 Actions 로그에 값이 찍힌다(D-025) |
| Cognito 콜백 | 언급 없음(스택 의존이 돈다) | `RqaWeb`의 커스텀 리소스가 더함 | D-096 |
| SPA 배포 | 1차 CLI `aws s3 sync`, 2차 CD가 업로드·무효화 | 1차·2차 모두 `BucketDeployment` + `/config.json`, `cd.yml`은 `cdk deploy`만 | D-096 · D-102 |
| 권한 경계 | 받은 05 §3.1 [1차] `project` 태그 리소스만 · 받은 12 #15 2차 | 구현하지 않음. 운영 전환 참고 규격(5.5절)만 | 1인 개인 계정에 비해 장치가 크다(D-103) |
| Cognito 위치 | 받은 05 §3.4 `RqaAgent` | `RqaData`(유지 스택) | 지우고 다시 만들면 사용자·`sub`가 바뀐다(D-100) |
| 선택 스택 `RqaAccess` | 받은 05 §3.8 EIC Endpoint + 접속용 EC2(선택) | 만들지 않음. SQL은 Query Editor(Data API) | D-103 |
| prodlike 키 | context 키 약 15개 | `profile` 하나만 구현, 나머지는 참고 표 | D-103 |
| 2차 알람 | 신선도·탐색 수·AI 보완 연속·스로틀 등 | Lambda Errors·SF 실패·Budgets. 수집 운영 알람은 Scheduler를 켤 때 | D-103 |
| 와일드카드 규칙 | 로그 그룹과 `bedrock:Rerank`만 | 5절 허용 목록 | 표의 권한 가운데 Resource `*`만 되는 액션이 더 있다(D-019) |
| 1차 SF 권한 | "자기 Map" 실행 권한이 1차 | Q04·Q06에 더함 | 1차 Map은 inline(`06-collect-dates.md`·`07-parse-ingest-kb.md`) |
| `rqa-developer`·`rqa-readonly` | [1차] 조건부 | 만들지 않음 | 1인·Identity Center(D-019) |
| Prompt Management | [2차] 리소스·feature `prompt_mgmt` | 만들지 않음 | D-060 |
| Memory 전략 | USER_PREFERENCE + SUMMARIZATION | USER_PREFERENCE만 | D-084 |
| Guardrails 시점 | 전부 [2차] | Guardrails G1·G2 = Q14, G3 = Q09 | `14-delivery-plan.md` |
| 적재 마무리 | 받은 05 §3.5 표에 Lambda `rqa-ingest-finalize` | SF SDK 통합, 전용 Lambda·역할 없음 | 받은 12 #7 |
| KMS·CloudTrail | 받은 05 §3.1 메모가 미정 | 키는 Data, Trail 버킷 SSE-S3, 2차 최종도 유지 | 받은 12 #14 · D-086 |
| 건수 게이트 | 받은 05 §3.5 일부 "1차" 표시 | [2차], 1차는 스모크만 | 받은 12 #6 |
| Q05 Harness 조건 | "12/9 배포 성공 시에만" | "CDK 배포를 한 번 해 보고 되면" | 받은 13 §4 |
| Node·CDK CLI | WSL Node 22, 파싱 컨테이너 Node 20, `npm i -g aws-cdk@2` | Node 24.22.2 고정, CDK CLI는 잠금 파일로 고정 | `AGENTS.md` 2.1 · D-041 |
| 도쿄 부트스트랩 | "생략 가능(Q11 때 판단)" | 하지 않음 | 도쿄에는 리소스가 없다(D-019) |
| CI 워크플로 | P00이 PR 검사·gitleaks 워크플로 생성, Q17이 `pr.yml` | gitleaks는 `ci.yml` `policy`에 이미 있음. 잡은 `ci.yml`에 더함 | D-017 · D-025 |
| CD·평가 트리거 | "main 머지 시 배포·평가"(받은 11 §12) | 수동 실행만. 배포 잡만 승인 환경 | D-088 |
| CI 게이트 값 | r@5 0.1 하락 · 인용 정확도 0.85 · 적절성 0.8 | D-087의 5개. 0.85·0.8은 기록만 | D-087 |
| Budgets | 알람 3개(실제 + 예측) | 같은 금액 + 크레딧·환불 제외 + Cost Anomaly Detection | 크레딧이 있으면 알림이 안 온다(D-019) |
| 산출물·규칙 위치 | `aidlc-docs/`, `memory/rqa-project-rules.md` | `agent-docs/design/`(기준선), `AGENTS.md` | `inputs/README.md` 2절 |
| 계정·연락처 값 | 예: `alarm_email`·`github_repo` 값 | `-c`·환경 변수로만 넘기고 어떤 파일에도 쓰지 않음 | 공개 리포(받은 13 §2) |

## 확인 필요

배포·설치해 봐야 아는 사실만 둔다. 틀려도 되게 폴백을 적는다.

| 무엇 | 언제 | 어떻게 · 안 되면 |
| --- | --- | --- |
| 플랜에서 글로벌 추론 호출(받은 판단 C1), Identity Center를 켤 때 플랜이 바뀌는지 | 13절 2·4·7 | `converse` ping. 안 되면 유료 플랜(H-19) |
| Aurora 16 계열 고정 마이너가 서울에서 0 ACU 자동 일시정지·Data API·pgvector HNSW를 지원하는지, 재개 지연 | P01 배포(S0) · P06 | 콘솔·배포 1회. 안 되면 지원 버전으로 `aurora_engine_version`만 바꿈(H-33) |
| KB 숫자 필터 + HYBRID 동시 동작, 사이드카 이름 `X.txt.metadata.json`(받은 판단 C2) | P05 배포(S4) | Retrieve 1회. 안 되면 필터를 도구 후처리로(H-32) |
| KB L1 리소스 이름·필드 매핑 속성, `AuroraDdl` → KB 순서, `data_deletion_policy=RETAIN`으로 스택 삭제가 깨끗한지 | P05 배포 · 첫 `make down-all` | 배포·삭제 1회. 안 되면 KB만 콘솔로 만들고 ID를 context로(H-32 · H-41) |
| Glue Python Shell Python 버전(받은 판단 C3) | P05 배포 | 콘솔·작업 로그. `common/`·`glue/`·`kg/`는 3.9 문법 |
| WSL arm64 빌드 시간(받은 판단 C4), 파싱 이미지 크기·콜드 스타트, kordoc이 Node 24.22.2에서 도는지 | P04 배포(S3) | `docker buildx` 시간 측정. 20분 초과면 Actions arm64 runner(H-31) |
| Runtime JWT 인바운드·Authorization 헤더 허용·유휴 900초 속성 이름, Runtime 역할의 워크로드 자격 권한 | P06 배포 | 배포 때 문서 확인. 안 되면 그 부분만 AgentCore CLI(H-34) |
| CloudFront → Function URL POST·SSE ping, 두 권한 중 하나 빼면 403, `CognitoCallback`이 전체 속성을 보존하는지 | P07 배포(S0·S8) | 왕복 1회·로그인 1회. 안 되면 오리진 요청 정책 조정(받은 결정 웹-R3), 콜백은 `web_origin` 폴백(H-35) |
| `make down-all`의 시크릿 즉시 삭제 뒤 같은 이름 재배포가 되는지, 삭제 예약 KMS 키가 태그 조회에 남는지 | 첫 `make down-all` | `make leftovers`(H-41) |
| 쉬는 동안(`make pause`) 상시 비용 실제 금액(6.6절 표, 월 4~8 USD 추정), Claude 5.5 서울 단가(받은 판단 C9) | 첫 `make pause` 다음 날 | Cost Explorer·요금 페이지(H-41) |
| 전체 삭제 → 재배포 → 복원 시간, 스택 동시 배포(`--concurrency`) | P09 | 6.5절 마무리(H-40) |
| Lambda 동시 실행·Bedrock·Textract 한도 | 13절 8 | Service Quotas 화면(H-21) |
| `CfnHarness` 1회 배포 · Gateway·Policy·Memory의 CDK 지원(받은 판단 C8) · Cedar에서 `cognito:groups` 비교 | Q05 · Q13 · Q14 | 문서·1회 합성·배포. 안 되면 Harness 제외(받은 결정 수집-R3), CLI, Pre-token Lambda(H-42) |
| Cognito M2M 클라이언트 요금, 클라이언트 시크릿을 CDK가 `rqa/ci-cognito`에 넣을 수 있는지 | Q16·Q17 | 요금 페이지·배포 1회. 안 되면 사람이 넣음 |
| 계정에 GitHub OIDC 공급자가 이미 있는지, 승인 환경·마스킹 동작, `cd.yml`의 `cdk deploy`가 `BucketDeployment` 무효화까지 끝내는지 | Q17 | 콘솔·`cd.yml` 1회(H-48) |
| cdk-nag 규칙 묶음·예외 목록, prodlike 키 이름 | P01 · 12절 해당 작업 | `cdk synth` 결과 |

## 수용 기준

- [ ] P01: `make synth`가 3개 스택(`RqaSecurity`·`RqaNetwork`·`RqaData`)을 합성하고 `cdk.out`에 템플릿 3개가 있다. 테스트가 NAT 0 · IGW 0 · Aurora 최소 0 ACU · Data API 켜짐 · 저장소 암호화 · 버킷 퍼블릭 차단·암호화·TLS 강제를 검사한다.
- [ ] `grep -rnE "[0-9]{12}" infra/cdk --include=*.py`에 결과가 없고(테스트 자리표시 제외), 리전 문자열은 `Ctx` 기본값 한 곳에만 있다.
- [ ] `allowed_accounts` 밖 계정, `account` 누락, 알 수 없는 layer·feature, 의존 위반마다 synth가 실패하는 테스트가 있다.
- [ ] `db/migrations`의 모든 `.sql`에 짝 `_rollback.sql`이 있고, CI `pg` 잡이 적용·롤백을 통과한다.
- [ ] `cdk.context.json`·`cdk-outputs*.json`·`*.local.json`·`*.pem`이 `.gitignore`에 있고, 그 이름의 파일과 `rqa-{용도}-{12자리}` 꼴 이름을 일부러 넣으면 `bash scripts/check-policy.sh`가 실패한다.
- [ ] IAM 역할 정의가 `constructs/roles.py` 한 곳에 있고, 1차 역할 11개의 이름이 5.1절과 같다. 와일드카드 검사 테스트가 5절 표대로 있고 허용 목록 밖의 `*`를 넣으면 실패한다.
- [ ] `make down`·`make down-all`이 `RqaSecurity`를 지우지 않는다. 권한 경계·배포 실행 정책 리소스가 템플릿에 없다(D-103).
- [ ] Cognito User Pool·그룹·앱 클라이언트가 `RqaData` 템플릿에 있고 `RqaAgent`·`RqaWeb`은 props로 참조만 한다(D-100).
- [ ] 템플릿의 `DeletionPolicy`가 6.4절 profile 표와 같고, `aurora_final_snapshot=true` + KMS DESTROY는 synth에서 실패한다.
- [ ] 스택에 `CfnOutput`이 없고 4절 SSM 키가 표의 스택에서 나온다.
- [ ] `make deploy`·`down`·`down-all`·`pause`·`resume`·`leftovers`·`user`·`export`·`restore`가 6.2절 표대로 있고, 계정이 `allowed_accounts` 밖이면 멈춘다. `profile=prodlike`에서 `make down-all`은 거부된다.
- [ ] 사람 배포: 작업마다 그 단계 증거가, P09에서 S0~S9 증거가 6.5절대로 `docs/worklog.md`에 남고 스택별 배포 시간이 기록된다.
- [ ] `make pause` 뒤 웹 호출이 막히고 실행 중 SF가 없으며 스택이 그대로이고, `make resume`만으로 같은 사용자가 질문에 답한다(D-100).
- [ ] `make down` 뒤 `RqaData`의 데이터(S3·레지스트리·Aurora·KB)와 Cognito 사용자가 남아 있고, `make deploy`만으로 질문에 답한다. `make deploy`가 SSM `/rqa/models/*`를 `config/models.yaml` 값으로 되돌린다.
- [ ] `make down-all` → `make deploy` → `make restore` 뒤 객체 수·행 수가 반출 `manifest.json`과 같다. `make leftovers`의 태그 조회가 0이거나 삭제 예약 상태만 남는다.
- [ ] Budgets 예산 3개가 배포 전에 있고 비용 유형에서 크레딧·환불이 빠져 있다.
- [ ] [2차 Q17] `ci.yml`의 PR 검사가 통과하고, `cd.yml`·`eval.yml`이 수동 실행으로만 돌며 배포 잡은 OIDC 역할 + 승인 환경, 평가 잡은 `main` ref 역할(ARN은 저장소 secret)을 쓴다. `cd.yml`은 `cdk deploy`만 한다. 게이트 기준 미달 실행이 작업 실패로 표시된다. `check-policy.sh`가 `id-token: write` 밖의 쓰기 권한과 `pull_request_target`을 막는다.
- [ ] [2차 Q18] 알람 1회 발생 시험과 전체형 반출 1회 실행이 기록된다. `result_code` 5종이 SF 마지막 상태로 나온다.
- [ ] 이 문서의 리소스·역할·시크릿 이름이 받은 05·12·13과 글자 하나까지 같다(덧붙인 이름은 `rqa-ddl-lambda`·`rqa-webcfg-lambda`뿐). 계약은 덧붙이기만.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
