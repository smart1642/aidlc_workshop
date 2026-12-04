# 13 인프라·보안·운영

> 목적: CDK 앱 구조·스택별 리소스·context·IAM 역할·배포와 삭제 절차(사람)·공개 리포 보안 규칙·관찰·CI/CD·비용·운영 멈춤 장치·production 확장 값을 한 곳에 정한다.
>
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| `infra/cdk/` 구조, 스택 7개(+선택 `RqaAccess`)의 리소스, 스택 의존과 넘기는 값, context 키·`phase`·`features`, IAM 역할 목록과 최소 권한 요약, 배포·삭제 순서와 명령(사람), removal policy, 공개 리포 보안 규칙·비밀 처리, 관찰·알람 시작값, CI/CD 워크플로 구성, 비용 규칙, 운영 멈춤 장치·작업 로그·DB 변경 절차, `profile=prodlike` 값, AWS 준비 순서 | 리소스 안 코드(→ `06-collect-dates.md` · `07-parse-ingest-kb.md` · `09-retrieval-agent.md` · `11-web.md`) · 데이터 스키마·DDL(→ `04-data-model.md`) · 계약·오류 코드·API(→ `05-contracts.md`) · Cedar 정책 본문(→ `09-retrieval-agent.md`) · 평가 지표·게이트 계산(→ `12-eval.md`) · 작업 순서(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) |

근거: 받은 05 §0~§8 · 받은 `setup/aws_setup.md` §1~§9 · 받은 12 #6·#7·#13~#15 · 받은 13 §1·§2·§4·§8 · 받은 14 §1(R16~R18) · 받은 P01 · 받은 P09(0절·S0~S9) · 받은 P10 Q17·Q18 · 받은 11 §9·§12·§14·§15 · 받은 02 §2·§5 · 받은 03 §4 · 받은 판단 목록 0절·B4~B7·B16·C1~C9 · `AGENTS.md` 2·2.1·3·5·7절 · `CONTRIBUTING.md` 4·5·6·7절 · `SECURITY.md` · `.github/workflows/ci.yml` · `.github/dependabot.yml` · D-015~D-018

## 0. 한눈에

| 항목 | 기준선 |
| --- | --- |
| 스택 | CDK(Python) 앱 1개. `RqaSecurity → RqaNetwork → RqaData → RqaAgent → RqaIngest → RqaWeb → RqaObservability`[2차] 7개 + 선택 `RqaAccess`. 삭제는 역순 |
| 1차 | Observability 없이 6개, 각 스택 안에서도 1차 리소스만. Budgets는 스택 밖(콘솔) |
| 켜기 | 계정·리전·환경·기능은 전부 context. 코드에 계정 ID·리전 문자열 금지. `allowed_accounts` 밖이면 synth 실패 |
| 누가 | 에이전트(Claude)는 코드·단위 테스트·`cdk synth`까지. 배포·삭제·AWS 호출은 사람이 WSL에서 |
| 언제 | 쓰는 날만 배포, 끝나면 `cdk destroy`. Budgets 알람을 먼저 건다 |
| 로그인 | IAM Identity Center(SSO) 프로파일. 장기 액세스 키 없음. GitHub Actions는 OIDC만[2차 Q17] |
| 공개 리포 | 계정 ID·ARN·실제 이름·`cdk.context.json`·`cdk-outputs.json` 커밋 금지. gitleaks는 CI `policy`에 이미 있음(D-017) |
| 순서 | [1차] P01(Security·Network·Data 골격) → P05·P06·P07(Ingest·Agent·Web 덧붙임) → [2차] Q17(OIDC·CI/CD·cdk-nag·권한 경계) · Q18(Observability) → [3차] R16~R18 |

## 1. CDK 앱 구조

근거: 받은 05 §1·§1.1 · 받은 P01 · 받은 13 §2.

### 1.1 폴더

```text
infra/cdk/
├─ app.py                 # context 읽기 → 계정 검사 → 스택 생성
├─ cdk.json               # app 명령, 기본 context(계정 값 없음)
├─ pyproject.toml         # aws-cdk-lib, constructs, cdk-nag[2차], AgentCore L2 alpha 패키지(이름은 배포 때 문서 확인)
├─ rqa_cdk/
│  ├─ config.py           # Ctx 데이터클래스: context → 타입 있는 값, 기본값, 검증
│  ├─ naming.py           # name("data") → "rqa-data-{account}" 등 이름 규칙 한곳
│  ├─ tags.py             # project=rqa, layer=…, env=… 일괄 적용(layer 값: web·agent·data·ingest·parse·collect·eval·common)
│  ├─ stacks/             # security · network · data · agent · ingest · web · observability · access
│  ├─ constructs/         # py_lambda · image_lambda · aurora_ddl · kb_aurora · sfn_collect · sfn_ingest · roles
│  └─ nag.py              # cdk-nag 규칙·예외(예외는 코드 주석) [2차]
└─ tests/                 # synth 스냅샷·리소스 수·IAM 와일드카드 검사(AWS 없이)
```

`constructs/roles.py`는 IAM 역할 정의 한 곳(안전 규칙은 코드 한 곳 — `AGENTS.md` 2절). `aurora_ddl.py`는 `db/migrations` 실행 + DB 사용자 5개 GRANT(받은 03 §4), `sfn_*.py`의 ASL은 `ingest/` 쪽 JSON·코드에서 읽는다(받은 06·07).

### 1.2 `app.py` 뼈대 요지

| 순서 | 동작 |
| --- | --- |
| 1 | `Ctx.from_app(app)` — `account`·`region` 필수, 없으면 즉시 실패 |
| 2 | `ctx.assert_allowed_account()` — `allowed_accounts` 밖이면 synth 실패(적재-R19) |
| 3 | `RqaSecurity` 항상 생성 |
| 4 | `RqaNetwork`는 `ctx.on("aurora")`일 때, `RqaData`는 network를 받아 생성 |
| 5 | `RqaAgent`(`agent`) → `RqaIngest`(`ingest`, data·agent 받음) → `RqaWeb`(`web`) → `RqaObservability`(`obs`) → `RqaAccess`(`access`) |
| 6 | `apply_tags(app, ctx)` |

- `ctx.on(x)`는 `layers`에 x가 있는지, `ctx.feature(name)`은 스택 안 기능 스위치를 본다(2.2절).
- `fromLookup` 등 계정 조회를 쓰지 않는다(받은 P01). 계정·리전은 context만.

### 1.3 계정 가드와 커밋 금지

| 가드 | 어디서 | 동작 |
| --- | --- | --- |
| `allowed_accounts` | synth(`ctx.assert_allowed_account()`) | 대상 계정이 목록 밖이면 실패(받은 05 §0·§1.1) |
| `target_account` | 런타임: 수집 SF·적재 SF | 실행 입력의 값을 `sts:GetCallerIdentity`와 비교, 다르면 실패(`LOAD_FAILED`). 매니페스트 선택 필드(받은 06 §3 · 받은 07 §8 · `05-contracts.md`) |
| `make synth` | 로컬·CI | 자격 증명 없이 돎. `SYNTH_ACCOUNT`(테스트 전용 자리표시, 실제 계정 아님)를 `account`와 `allowed_accounts`에 같이 넘김(받은 P01) |
| 커밋 금지 | `cdk.context.json` · `cdk-outputs.json` · `*.local.json` | `.gitignore`와 `scripts/check-policy.sh`로 막음. 계정 값이 든 context는 PC에서만 |

## 2. context·phase·features

근거: 받은 05 §2·§2.2 · 받은 13 §4 · 받은 `aws_setup.md` §7.

### 2.1 기본 키

`cdk.json`에는 계정 값 없이 기본값만 둔다. 계정별 값은 `-c`로 넘기고(커밋 안 함) `cdk.context.json`은 커밋하지 않는다.

| 키 | 타입 | 기본값 | 쓰임 | 단계 |
| --- | --- | --- | --- | --- |
| `account` | str | 없음(필수) | 배포 계정 | [1차] |
| `region` | str | `ap-northeast-2` | 리전(인프라-R1). 기본값은 `Ctx` 한 곳에만 | [1차] |
| `allowed_accounts` | list[str] | 없음(필수) | 계정 보호(적재-R19). 개인 계정 1개 | [1차] |
| `env` | str | `dev` | 태그·profile 기본값 고르기. `dev`·`stg`·`prod` | [1차] |
| `profile` | str | `dev` | removal·백업·알람 묶음. `dev`·`prodlike`(12절) (제안) | [1차] |
| `phase` | int | `1` | 기능 묶음 프리셋. `1`·`2` (제안) | [1차] |
| `layers` | list[str] | 1차 프리셋 | 스택 켜고 끄기: `base,kb,agent,web,ingest,aurora` (+`harness`,`obs`,`access`) | [1차] |
| `vector` | str | `aurora` | 메인 KB 벡터 저장소. `aurora`·`s3vectors`(`s3vectors`는 3차 R07) | [1차] |
| `features` | list[str] | phase 프리셋 | 프리셋에 더하거나(+) 빼기(-) (제안) | [1차] |
| `rerank_region` | str | `ap-northeast-1` | 도쿄 Rerank IAM 조건 | [2차] |
| `model_ids` | 경로 | `config/models.yaml` | SSM `/rqa/models/*` 기본값. 모델 ID는 콘솔 확인값 | [1차] |
| `aurora_min_acu` · `aurora_max_acu` | float | `0` · `4`(최대는 제안, B16) | Serverless v2 용량 | [1차] |
| `web_reserved_concurrency` | int | `10` | FastAPI Lambda(웹-R6) | [1차] |
| `map_concurrency` | int | `5` | 수집·적재 Map 동시 수(적재-R10) | [1차] |
| `log_retention_days` | int | `14` | 로그 그룹 | [1차] |
| `s3_noncurrent_days` | int | `7` | 이전 버전 만료 | [1차] |
| `runtime_idle_seconds` · `runtime_max_lifetime_seconds` | int | `900` · `28800` | Runtime 세션(인프라-R9: 값 명시) | [1차] |
| `cognito_domain_prefix` | str | `rqa-{env}-{account 뒤 4자}` (제안) | Hosted UI | [1차] |
| `alarm_email` | str | 없음 | 운영 SNS 구독. 값은 커밋 안 함 | [2차] |
| `github_repo` | str | 없음 | OIDC 신뢰 조건 sub(소유자/리포 꼴) | [2차] |
| `github_env` | str | `prod` | cd 역할 sub `environment:{값}` | [2차] |

- 12절의 prodlike 키(`aurora_backup_days` 등)는 이 표에 없다. 해당 작업에서 덧붙이기만 한다.
- `model_ids`로 들어가는 값은 `config/models.yaml`에만 쓴다. 코드에 모델 ID 하드코딩 금지(받은 `aws_setup.md` §3).

### 2.2 `phase` 프리셋과 `features` (제안)

`phase`는 P01~P08 동안 `1`, Q 항목을 시작하면 `2`(받은 13 §4). Q05 Harness의 "배포 성공 시에만"은 "CDK 배포를 한 번 해 보고 되면"으로 읽는다.

| feature | 들어가는 스택 | phase=1 | phase=2 |
| --- | --- | --- | --- |
| `kb_main` · `ddl` | Data | on | on |
| `cognito` · `runtime` · `ssm_models` | Agent | on | on |
| `collect_sfn` · `ingest_sfn` · `glue_load` | Ingest | on | on(`glue_load`는 3종으로 분리 → `glue_split`) |
| `web_api` · `spa` | Web | on | on |
| `gateway` · `policy` · `tool_lambdas` | Agent | off | on |
| `memory` · `guardrails` · `prompt_mgmt` | Agent | off | on |
| `harness` | Agent(+Ingest 호출) | off | on(해 보고 되면, 수집-R3) |
| `playwright` · `scheduler` · `textract` · `map_b` · `glue_split` · `sns_revision` | Ingest | off | on |
| `oidc_ci` · `boundary_bootstrap` | Security | off | on |
| `obs`(layers) | Observability | off | on |
| `pretoken_lambda` | Agent | off | 확인 결과로(Q13 근처에서 `cognito:groups`로 Cedar 비교가 되면 생략) |
| `s3_tables` · `kb_compare`(S3 Vectors) | Data·Ingest | off | off(3차 R03·R07) |

## 3. 스택별 리소스

근거: 받은 05 §3.1~§3.8 · 받은 12 #7·#14 · 받은 03 §1·§4 · 받은 P01. 이름의 `(제안)`은 받은 문서 표기 그대로. 리소스 이름 규칙은 `03-architecture.md`(접두사 `rqa-`, S3는 `rqa-{용도}-{account}`, 시크릿 `rqa/{이름}`).

### 3.1 RqaSecurity — 처음 1회(로컬 SSO)

| 리소스 | 내용 | 단계 |
| --- | --- | --- |
| CloudTrail 관리 이벤트 트레일 1개 + 로그 버킷 | 데이터 이벤트 끔. **버킷은 SSE-S3**(KMS 키 안 씀, 받은 12 #14) | [1차] (제안: 비용이 작아 1차부터) |
| IAM Access Analyzer | 계정 단위 외부 접근 | [1차] |
| 권한 경계 정책 `rqa-boundary` | `project` 태그 리소스만, IAM 사용자·Organizations·키 삭제 거부, 경계 자기 보호 | [2차] Q17(받은 12 #15 · 받은 판단 목록 B7, 다른 곳 표) |
| 배포 실행 정책 `rqa-deploy-policy` | 커스텀 부트스트랩용 | [2차] Q17 |
| `rqa-developer` · `rqa-readonly` AssumeRole 역할 | Identity Center 권한 세트가 안 될 때만 | [1차] 조건부 |
| GitHub OIDC 공급자 + `rqa-ci-github` · `rqa-cd-github` | 9절 | [2차] Q17 |

- KMS 키 `alias/rqa-data`는 `RqaData`에 둔다. CloudTrail이 같은 키를 쓰면 Security가 Data에 의존해 순서가 뒤집히므로 1차는 Trail 버킷만 SSE-S3. production에서 키를 Security 스택으로 옮긴다(받은 12 #14, 12절).

### 3.2 RqaNetwork — Aurora 전용 VPC(인프라-R5)

| 리소스 | 값 | 단계 |
| --- | --- | --- |
| VPC | `10.20.0.0/16`, DNS 호스트 이름 ON, Flow Logs 끔, NAT 0 · IGW 0 | [1차] |
| 격리 서브넷 2개 | `10.20.20.0/24`(2a) · `10.20.21.0/24`(2c), 라우팅 테이블 1개 | [1차] |
| S3 게이트웨이 엔드포인트 | 무료 | [1차] |
| 보안 그룹 `sg-aurora` | 인바운드·아웃바운드 없음 | [1차] |
| `sg-eice` · `sg-access` | 선택 `RqaAccess`가 만든다 | 선택 |

- 인터페이스 엔드포인트·퍼블릭 서브넷은 만들지 않는다.
- `ec2.Vpc` 기본값(NAT 1개)을 반드시 `nat_gateways=0` + `subnet_configuration=[PRIVATE_ISOLATED]`로 덮는다. 테스트가 "NAT 0 · IGW 0"을 검사한다(받은 P01).

### 3.3 RqaData

| 리소스 | 이름 | 핵심 설정 | 단계 |
| --- | --- | --- | --- |
| KMS 키 | `alias/rqa-data` | 자동 회전, 관리=Admin, 사용=역할별 `kms:ViaService`, CloudTrail 주체 문장 | [1차] |
| S3 데이터 버킷 | `rqa-data-{account}` | 퍼블릭 차단, TLS 강제, SSE-KMS + Bucket Key, 버전 관리, 이전 버전 7일 만료, 접두사별 수명 주기(받은 03 §1), 버킷 정책(받은 05 §3.3) | [1차] |
| DynamoDB | `rqa-registry` | PK·SK, GSI1(`status`, `fetched_at`), 온디맨드, KMS, PITR = profile. 결과 CSV용 GSI2는 `04-data-model.md` | [1차] |
| Aurora PostgreSQL Serverless v2 | `rqa-aurora` | 격리 서브넷, `sg-aurora`, 퍼블릭 접근 끔, Data API ON, 최소 0 ACU, 관리형 마스터 시크릿, 단일 writer, 자동 백업 1일 | [1차] |
| Secrets | `rqa/aurora-kb` · `-etl` · `-app` · `-logwriter` · `-readonly` · `rqa/law-api` | DB 사용자 5개 + 법령 API. 값은 CDK 생성(비밀번호) 또는 사람 입력(`rqa/law-api`) | [1차] |
| 커스텀 리소스 `AuroraDdl` | — | `db/migrations/*.sql` 순서 실행 + DB 사용자 생성·GRANT(받은 03 §4). 마스터 시크릿으로 Data API 호출. 배포 때만 | [1차] P01 |
| Bedrock KB 메인 | `rqa-kb-main` | Aurora pgvector, Titan V2 1024, 청킹 NONE, 데이터 소스 `curated/kb/`(RETAIN). HYBRID는 Retrieve 호출 쪽 설정. L1 리소스 이름·필드 매핑 속성 (확인 필요) | [1차] P05 |
| KB 서비스 역할 | `rqa-kb-main` | 5절 | [1차] P05 |
| SSM 파라미터 | `/rqa/infra/*` (제안) | 버킷·테이블·클러스터·KB ID를 이름으로 공개(Observability·스크립트가 읽음) | [1차] |
| S3 Vectors 인덱스 + KB 비교 | `rqa-kb-compare` | 3차 R07 | [3차] |
| S3 Tables 버킷·테이블 2개 | `crawl_history` · `parse_snapshot` | 3차 R03 | [3차] |

- DB 사용자 5개(`rqa_kb`·`rqa_etl`·`rqa_app`·`rqa_logwriter`·`rqa_readonly`)와 GRANT는 `04-data-model.md`가 정본이다(받은 03 §4).
- 스택 안 생성 순서: KMS → 버킷 → Aurora → Secrets → `AuroraDdl` → KB(`AuroraDdl`에 `node.add_dependency`). KB를 DDL보다 먼저 만들면 테이블이 없어 실패한다.
- P01 범위는 Security·Network·Data의 위 [1차] 항목까지. KB는 P05가 DataStack에 덧붙이고, P01은 KB가 쓸 `bedrock_integration` 스키마까지만 만든다(받은 P01).

### 3.4 RqaAgent

| 리소스 | 이름 | 핵심 설정 | 단계 |
| --- | --- | --- | --- |
| Cognito User Pool | `rqa-users` (제안) | 셀프 가입 끔, MFA 권장(prodlike는 필수), Hosted UI 도메인 | [1차] P06 |
| 앱 클라이언트 SPA | `rqa-spa` (제안) | 공개 클라이언트 + PKCE, 시크릿 없음 | [1차] |
| 그룹 | `user` · `reviewer` · `admin` · `dev` | `cognito:groups`(1차 역할 판정, 받은 12 #12) | [1차] |
| 앱 클라이언트 M2M·개발 도구 | `rqa-ci-m2m` · `rqa-devtools` (제안) | CI는 기밀 클라이언트(시크릿 `rqa/ci-cognito`) | [2차] |
| Pre-token Lambda | — | `rqa_role` 문자열 claim. `cognito:groups`로 Cedar 비교가 되면 생략 | [2차] 조건부 |
| ECR 이미지(자산) | Runtime 컨테이너(arm64) | CDK 이미지 자산(부트스트랩 ECR) | [1차] |
| AgentCore Runtime | `rqa-qa-runtime` (제안) | `AWS::BedrockAgentCore::Runtime`(L2). 퍼블릭 모드, JWT 인바운드(Cognito discovery URL, 허용 클라이언트 = SPA, 2차에 CI M2M 추가), Authorization 헤더 허용, 유휴 900초·최대 수명 28800초 값 명시. 속성 이름 (배포 때 문서 확인) | [1차] |
| SSM `/rqa/models/{query,router,evaluate,compose,grader}` | — | 값 `{provider, model_id}`, 기본값은 `config/models.yaml`. 2차 사유 요약용 `/rqa/models/reason`(B15) | [1차] |
| 도구 Lambda 2개 | `rqa-tools-search` · `rqa-tools-graph` | 이미지 또는 zip(ARM64). 리소스 정책: `bedrock-agentcore.amazonaws.com` + `aws:SourceArn`=Gateway ARN | [2차] Q13 |
| Gateway | `rqa-gw` (제안) | JWT 인바운드, semantic tool search ON(생성 때만), 타깃 2개 = Lambda | [2차] (배포 때 문서 확인) |
| Policy(Cedar) | — | P1~P5(`09-retrieval-agent.md`) | [2차] (배포 때 문서 확인) |
| Memory | — | USER_PREFERENCE + SUMMARIZATION | [2차] (배포 때 문서 확인) |
| Guardrails G1·G2 | `rqa-input-guard` · `rqa-output-guard` (제안) | Standard tier(`apac.guardrail.v1:0`) | [2차] Q14 |
| Guardrail G3 | `rqa-ingest-guard` | 프롬프트 공격 필터만. 적재가 쓰지만 Agent 스택에 둠 | [2차] |
| Prompt Management | — | 프롬프트 버전 ID | [2차] |
| Harness | `rqa-collect-harness` (제안) | `CfnHarness`, 역할 `rqa-collect-runtime`, 제한 시간 ≤ 15분 | [2차] 조건부 Q05 |

### 3.5 RqaIngest

| 리소스 | 이름 | 핵심 설정 | 단계 |
| --- | --- | --- | --- |
| 수집 Lambda 4개(Python zip, ARM64) | `rqa-collect-targets` · `-discover` · `-download` · `-finalize` | 역할 모두 `rqa-collect-lambda` | [1차] P02 |
| Playwright 컨테이너 Lambda | `rqa-collect-browser` (제안) | 같은 역할 | [2차] Q03 |
| 수집 SF | `rqa-collect` | 대상 목록 → 출처별 탐색 → 문서별 Map(동시 = `map_concurrency`) → finalize(매니페스트·실행 요약) → 적재 SF `StartExecution.sync` | [1차] |
| 매니페스트 검사 Lambda | `rqa-manifest-lambda` | 함수 이름 = 역할 이름(받은 07) | [1차] P05 |
| 파싱 Lambda(컨테이너, Python + Node + kordoc, arm64, `/tmp` 2~4GB) | `rqa-parse-lambda` | 함수 이름 = 역할 이름. Node 버전은 14절 OQ-2 | [1차] P04 |
| Glue Python Shell 작업 | `rqa-load` | 1차 Reduce 1개: meta·그래프·curated. 스크립트 `glue/load.py` | [1차] P05 |
| 적재 SF | `rqa-ingest` | 검사·잠금 → Map A(파싱) → `rqa-load`(`.sync`) → `StartIngestionJob` + Wait 루프 → 레지스트리 마무리(SF SDK 통합) → 잠금 해제. 마지막 상태 `result_code` | [1차] |
| 건수 게이트 | 적재 SF 안 | 10% 감소 시 KB 수집 보류. 1차는 스모크만(받은 12 #6) | [2차] |
| Map B Lambda | `rqa-compare-lambda` | 역할 `rqa-parse-lambda` | [2차] Q08 |
| Glue 3종 | `rqa-glue-kg-propose` · `rqa-glue-abox-load` · `rqa-glue-curated-build` | `rqa-load`를 나눔(같은 모듈 재사용) | [2차] |
| Textract 단계 | SF 내장 서비스 통합 | `StartDocumentAnalysis` + Wait | [2차] Q06 |
| EventBridge Scheduler | `rqa-collect-daily` | Asia/Seoul 새벽 1회, **기본 꺼짐**, 역할 `rqa-scheduler` | [2차] Q04 |
| SNS 개정 토픽 | `rqa-revision` | 게시 = `rqa-sfn-ingest`만 | [2차] |
| Athena 워크그룹 | — | S3 Tables와 함께 | [3차] R03 |

- 적재 마무리는 전용 Lambda 없이 SF SDK 통합(DynamoDB `UpdateItem`, `rqa-sfn-ingest` 권한)으로 한다(받은 12 #7). 받은 05 §3.5 표의 `rqa-ingest-finalize` Lambda 행은 이 판정으로 대체된다.

### 3.6 RqaWeb

| 리소스 | 이름 | 핵심 설정 | 단계 |
| --- | --- | --- | --- |
| S3 SPA 버킷 | `rqa-web-{account}` | OAC만 GetObject, TLS 강제 | [1차] P07 |
| FastAPI Lambda(컨테이너, LWA, arm64) | `rqa-web-api` | 제한 시간 120초, 예약 동시성 10, 환경 변수: Runtime ARN·Cognito 값·테이블·클러스터 | [1차] |
| Function URL | — | `AuthType=AWS_IAM`, `InvokeMode=RESPONSE_STREAM`, 리소스 정책 `lambda:InvokeFunctionUrl` + `lambda:InvokeFunction`(주체 `cloudfront.amazonaws.com`, `aws:SourceArn`=배포 ARN) | [1차] |
| CloudFront | — | 기본 동작 S3(OAC) + SPA 폴백 CloudFront Function(viewer-request). `/api/*` = CachingDisabled · AllViewerExceptHostHeader · 전체 메서드 · OAC always. 응답 헤더 정책(CSP·HSTS·nosniff). 사용자 지정 오류 응답 쓰지 않음 | [1차] |
| SPA 배포 | CLI `aws s3 sync` 또는 `BucketDeployment` | 1차는 CLI(`11-web.md`), 2차는 Actions | [1차] |
| WAF | — | 쓰지 않음(웹-R2). `profile=prodlike`에서 켬 | 12절 |

- POST 403이면 `x-amz-content-sha256` 헤더와 리소스 정책의 두 권한을 본다(웹-R6). 한 권한만 빼도 403이 난다.

### 3.7 RqaObservability [2차 Q18]

| 항목 | 내용 |
| --- | --- |
| 리소스 | CloudWatch 대시보드 1개 · 알람(8절) · 운영 SNS `rqa-ops`(이메일) |
| 참조 방식 | 다른 스택 리소스는 **이름 규칙 ARN·SSM `/rqa/infra/*`로만** 참조(출력 참조 없음) |
| 1차 | 이 스택 없음. CloudWatch 기본 로그만 |

### 3.8 RqaAccess (선택)

| 항목 | 내용 |
| --- | --- |
| 구성 | EIC Endpoint + 접속용 EC2(`t4g.nano`, 공인 IP·인스턴스 역할 없음, 평소 정지) + `sg-eice` · `sg-access`, `sg-aurora`에 5432 ← `sg-access` 규칙 추가 |
| 언제 | DBeaver가 필요할 때만. P01은 만들지 않는다 |

## 4. 스택 의존과 넘기는 값

근거: 받은 05 §4.

| 앞 스택 | 뒤 스택 | 넘기는 값(CDK props) | 방식 |
| --- | --- | --- | --- |
| Network | Data | `vpc` · `isolated_subnets` · `sg_aurora` | props(CFN export 생김) |
| Data | Agent | `bucket` · `kms_key` · `registry_table` · `aurora_cluster_arn` · `secret_arn`(readonly 또는 logwriter) · `kb_main_id/arn` | props |
| Data | Ingest | `bucket` · `kms_key` · `registry_table` · `aurora_cluster_arn` · `secret_arn`(etl) · `kb_main_id` · `kb_main_data_source_id` | props |
| Data | Web | `registry_table` · `aurora_cluster_arn` · `secret_arn`(app) | props |
| Agent | Web | `runtime_arn` · `user_pool_id` · `spa_client_id` · `cognito_domain` | props |
| Agent | Ingest | `harness_arn` [2차] | props |
| 모두 | Observability | 없음 — 이름 규칙 ARN·SSM `/rqa/infra/*` | 이름 |
| Security | 나머지 | 없음 — `rqa-boundary`는 이름 ARN으로 참조 | 이름 |

규칙(제안):

1. export를 만드는 값은 위 표로 한정한다.
2. 뒤 스택만 다시 배포하는 일이 잦으므로 앞 스택 값의 **이름을 바꾸지 않는다**(export 잠금 방지).
3. 사람·스크립트가 쓰는 값은 `CfnOutput` + SSM `/rqa/infra/{키}` 두 곳에 낸다. 출력 파일은 `cdk deploy --outputs-file cdk-outputs.json`(커밋 금지, `make outputs`는 사람이 실행).

## 5. IAM 역할

근거: 받은 05 §5.1~§5.3 · 받은 12 #7·#13 · 받은 03 §4. 역할 정의는 `constructs/roles.py` 한 곳. 이름은 받은 문서 그대로.

공통 규칙:

- 신뢰 정책에 서비스 주체 1개 + `aws:SourceAccount`(가능하면 `aws:SourceArn`).
- Aurora 시크릿은 역할당 1개.
- 모델은 글로벌 추론 프로파일 ARN + 서울 FM ARN + 리전 빈 FM ARN(`bedrock:InferenceProfileArn` 조건).
- 와일드카드는 로그 그룹과 `bedrock:Rerank`(리전 조건)만. synth 테스트가 그 밖의 `*`를 막는다.
- 서비스 역할에 `aws-marketplace:*`를 주지 않는다(모델 첫 호출 구독은 사람이 콘솔·CLI로).

### 5.1 1차 역할 9개

| 역할 | 주체 | 1차 핵심 권한 | 2차에 더함 |
| --- | --- | --- | --- |
| `rqa-web-api` | lambda | `rds-data:ExecuteStatement` + 시크릿 `rqa/aurora-app`, `dynamodb:Query/GetItem`(테이블 + 인덱스 ARN, 결과 CSV는 GSI2 Query), `ssm:GetParameter`(`/rqa/models/*`), `kms:Decrypt`(ViaService) | `ssm:PutParameter`(admin 화면). `bedrock-agentcore:StopRuntimeSession`은 Bearer 호출이라 IAM 불필요 |
| `rqa-qa-runtime` | bedrock-agentcore | `bedrock:InvokeModel`·`InvokeModelWithResponseStream`(Haiku·Sonnet 5.5), `ssm:GetParameter`, `rds-data` + 시크릿 `rqa/aurora-logwriter`, logs·xray·cloudwatch, ECR pull 1개. **1차 한정**: `bedrock:Retrieve`(KB 메인) + 시크릿 `rqa/aurora-readonly` | `bedrock:ApplyGuardrail`·`GetPrompt`, Memory API, Opus·비교 모델. Retrieve·readonly 시크릿은 **뺀다** |
| `rqa-sfn-collect` | states | 수집 Lambda `InvokeFunction`, `states:StartExecution/DescribeExecution/StopExecution`(자기 Map·적재 SF), `events:PutTargets/PutRule/DescribeRule`(`.sync`), `s3` `manifests/*`·`staging/crawl/*`, KMS | `bedrock-agentcore:InvokeHarness`·`InvokeAgentRuntime`, `sns:Publish`(운영), Athena·S3 Tables(3차) |
| `rqa-sfn-ingest` | states | 검사·파싱 Lambda `InvokeFunction`, `glue:StartJobRun/GetJobRun`(`rqa-load`), `bedrock:StartIngestionJob/GetIngestionJob`(KB 메인), `states:*Execution`(Map A), `s3` `manifests/*`·`staging/*`, `s3:ListBucket`(prefix 조건), `dynamodb:PutItem/DeleteItem/UpdateItem`(조건부 잠금·레지스트리 마무리), `sts:GetCallerIdentity`, KMS | `textract:Start/GetDocumentAnalysis` + `parsed/*/_ocr/*` 쓰기, Glue 3종, `sns:Publish`, `events:PutEvents` |
| `rqa-collect-lambda` | lambda | `s3` `raw/*`(+`_quarantine/`)·`staging/crawl/*`·`manifests/*` 읽기·쓰기, `manifests/input/*` 읽기, `dynamodb:TransactWriteItems/GetItem/Query/PutItem/UpdateItem`, 시크릿 `rqa/law-api`, KMS | 변화 없음(Playwright도 같은 역할) |
| `rqa-parse-lambda` | lambda | `s3:GetObject` `raw/*`·`parsed/*`, `s3:PutObject` `parsed/*`·`staging/review/*`(DeleteObject 없음), `dynamodb:GetItem/Query`, KMS | `bedrock:ApplyGuardrail`(G3), `bedrock:InvokeModel`(Haiku, Map B), `staging/change/*` 쓰기 |
| `rqa-manifest-lambda` | lambda | `s3:GetObject` `manifests/*`, `kms:Decrypt` | — |
| `rqa-glue` | glue | `s3:GetObject` `parsed/*`·`staging/*`, `s3:Put/DeleteObject` `curated/kb/*`, `s3:PutObject` `kg/*`·`glue-assets/*`, `dynamodb:GetItem/Query/UpdateItem`, `rds-data` + 시크릿 `rqa/aurora-etl`, KMS, `logs:*`(`/aws-glue/*`). `AWSGlueServiceRole` 안 붙임 | `bedrock:InvokeModel`(Haiku·Opus, kg-propose) |
| `rqa-kb-main` | bedrock(`aws:SourceArn`=KB ARN) | `s3:GetObject/ListBucket` `curated/kb/*`, `bedrock:InvokeModel`(Titan V2), `rds-data` + 시크릿 `rqa/aurora-kb`, KMS | — |

### 5.2 2차에 더하는 역할 6개와 3차·추가

| 역할 | 주체 | 핵심 권한 | 단계 |
| --- | --- | --- | --- |
| `rqa-gateway` | bedrock-agentcore(`SourceArn`=gateway/*) | `lambda:InvokeFunction`(도구 2개), `bedrock-agentcore:AuthorizeAction`·`PartiallyAuthorizeActions`·`GetPolicyEngine` | [2차] Q13 |
| `rqa-tool-lambda` | lambda | `bedrock:Retrieve`(KB), `bedrock:Rerank`(* + `aws:RequestedRegion=ap-northeast-1`), `bedrock:InvokeModel`(도쿄 rerank 모델·Haiku), `rds-data` + 시크릿 `rqa/aurora-readonly`, `dynamodb:GetItem/Query`, KMS | [2차] |
| `rqa-collect-runtime` | bedrock-agentcore | Browser 세션, Haiku. 쓰기 0 | [2차] 조건부 Q05 |
| `rqa-scheduler` | scheduler(`SourceArn`=스케줄) | `states:StartExecution`(수집 SF 1개) | [2차] Q04 |
| `rqa-ci-github` | GitHub OIDC(sub=`ref:refs/heads/main`) | 시크릿 `rqa/ci-cognito`·`rqa/aurora-logwriter`, `s3:PutObject` `eval/*`, `rds-data`, KMS | [2차] Q17 |
| `rqa-cd-github` | GitHub OIDC(sub=`environment:{github_env}`) | CDK 부트스트랩 역할 AssumeRole, `s3:PutObject`(`rqa-web`), `cloudfront:CreateInvalidation`, `access-analyzer:ValidatePolicy` | [2차] Q17 |
| `rqa-kb-compare` | bedrock | S3 Vectors 비교 KB | [3차] R07 |
| `rqa-pipes` · `rqa-firehose` | — | 추가 실습 | 이후 |

### 5.3 1차 원칙 예외와 해소 작업

| 예외 | 내용 | 해소 |
| --- | --- | --- |
| Runtime의 Aurora 시크릿 2개(받은 12 #13) | 1차는 도구 3개를 Runtime 안 함수로 돌려 `rqa-qa-runtime`이 `logwriter` + `readonly`를 읽음. "역할당 시크릿 1개"의 예외 | Q13에서 도구가 Lambda `rqa-tool-lambda`로 이동하며 해소(`rqa-qa-runtime`에서 `Retrieve`·`readonly` 제거) |
| 적재 마무리 | 전용 Lambda·역할 `rqa-ingest-finalize` 없음 — SF SDK 통합(받은 12 #7) | 해당 없음 |
| 함수 이름 = 역할 이름 | `rqa-parse-lambda`·`rqa-manifest-lambda`는 리소스 종류가 달라 충돌 없음 | 해당 없음 |
| 1차 권한 경계 | 1차는 기본 부트스트랩, 경계 부트스트랩은 2차(받은 12 #15) | Q17 |

## 6. 배포·삭제(사람)

근거: 받은 05 §6.1~§6.4 · 받은 `aws_setup.md` §7·§9 · 받은 P09 0절 · 받은 13 §8. 에이전트는 이 절의 AWS 명령을 실행하지 않는다. 계정 값은 변수로만 쓰고 파일·커밋에 남기지 않는다.

### 6.1 처음 한 번(WSL bash)

```bash
aws sso login --profile "$AWS_PROFILE"
export AWS_REGION=ap-northeast-2
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
cd infra/cdk && uv sync
cdk bootstrap aws://$ACCOUNT/ap-northeast-2        # 1차: 기본 부트스트랩(받은 12 #15)
CDK_CTX="-c account=$ACCOUNT -c allowed_accounts=$ACCOUNT -c env=dev -c phase=1"   # 커밋 금지
```

- 도쿄 부트스트랩은 도쿄 리랭크 IAM만 쓰면 생략할 수 있다(Q11 때 판단).
- 2차 경계 부트스트랩(Q17): `RqaSecurity`로 `rqa-boundary`·`rqa-deploy-policy`를 만든 뒤 `cdk bootstrap … --custom-permissions-boundary rqa-boundary --cloudformation-execution-policies <rqa-deploy-policy ARN>`로 다시 실행.
- 이미지 자산(파싱·FastAPI·Runtime)은 arm64. 1차 수동 배포는 WSL `docker buildx`(QEMU, 느림). 빌드가 20분을 넘으면 Actions arm64 runner(받은 C4, 해당 작업 단계 P04에서 확인).

### 6.2 배포 순서

```bash
cdk synth $CDK_CTX                                  # 먼저 synth: 계정 검사·IAM 와일드카드 테스트
for s in RqaSecurity RqaNetwork RqaData RqaAgent RqaIngest RqaWeb; do
  /usr/bin/time -f "$s %e s" cdk deploy $s $CDK_CTX --require-approval never --outputs-file ../../cdk-outputs.json
done
# 2차: RqaObservability 추가, -c phase=2.  한 번에: cdk deploy --all $CDK_CTX --concurrency 2 (시험 항목)
```

- `AuroraDdl`이 Data 배포 중 Aurora를 깨운다(0 ACU → 수십 초). 첫 호출 실패(DatabaseResumingException)는 백오프 후 재시도, 실패하면 Data만 다시.
- 한 스택 20분 초과 또는 같은 오류 2회 → 실패한 스택만 다시(받은 P09 S0). 스택별 시간을 `docs/worklog.md`에 기록.
- 모델 첫 호출(Marketplace 구독·Anthropic 사용 목적 양식)은 Admin이 콘솔·CLI로 한 번씩.

### 6.3 삭제 순서(역순)와 남는 것

```bash
# 2차: 먼저 Scheduler 끄기 → cdk destroy RqaObservability
for s in RqaWeb RqaIngest RqaAgent RqaData RqaNetwork RqaSecurity; do cdk destroy $s $CDK_CTX --force; done
aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=rqa --query 'length(ResourceTagMappingList)'   # 0이면 끝
```

| 남는 것 | 정리 |
| --- | --- |
| KB 데이터 소스(RETAIN) | 콘솔·CLI로 KB·데이터 소스 삭제 확인 |
| ECR 부트스트랩 저장소의 자산 이미지 · CloudTrail 버킷 · Runtime이 스스로 만든 로그 그룹 | 수동 |
| Secrets 삭제 예약 | 같은 이름 재배포가 막히면 `aws secretsmanager delete-secret --force-delete-without-recovery` |
| KMS 키 | 삭제 예약(7~30일) |

### 6.4 removal policy(`profile=dev`)

| 리소스 | dev | 이유 |
| --- | --- | --- |
| S3 버킷(data·web·CloudTrail) | DESTROY + `auto_delete_objects=True` | 받은 05 |
| Aurora | DESTROY(또는 의도한 스냅샷 1개) | 받은 05 |
| DynamoDB | DESTROY | 제안 |
| KMS 키 | DESTROY(= 삭제 예약, 최소 대기 7일) | 제안 |
| Secrets | DESTROY(복구 대기 7일, 제안) | 재배포 막힘 주의 |
| **KB 데이터 소스** | **RETAIN** | Aurora가 먼저 없어지면 KB 삭제가 `DELETE_UNSUCCESSFUL` |
| 로그 그룹 | CDK가 직접 생성, 14일, DESTROY | 받은 05 |
| ECR 자산 | CDK 밖, 수동 | 받은 05 |

### 6.5 배포 확인 절차(받은 P09 요약)

P00~P08 코드가 `develop`에 있는 상태에서 WSL이 최신 `develop`(또는 릴리즈한 `main`)을 받아 S0 → S9 순서로 배포·확인한다. 단계마다 증거를 확인하고 수치를 `docs/worklog.md`에 적는다. 한 단계에서 오래(예: 2시간) 막히면 받은 문서의 "그래도 안 되면" 대체안으로 넘어간다. 1차 범위만 확인(라우터·Gateway·Guardrails·리랭크는 2차). 시작 전 `make lint && make test && make synth`와 `aws sts get-caller-identity`로 계정이 `allowed_accounts`에 있는지 눈으로 확인한다.

| 단계 | 하는 일 | 끝났다는 증거 | 기록 수치 |
| --- | --- | --- | --- |
| S0 계정·기반 | 모델 호출 확인, 부트스트랩, Security → Network → Data, Web 골격 뒤 POST·SSE 왕복 | Haiku 5.5·Titan V2 각 1회 성공(2차: 도쿄 Rerank), 스택별 배포 시간, POST·SSE 1회 | 스택별 배포 분 |
| S1 수집 | 표본 수집 + 손으로 받은 파일 | 기관 8개 층 모두 `raw/` 1건 이상, 행마다 status | 기관별 시간, BLOCKED 수 |
| S2 날짜·결과 CSV | `date_rules` 승인 → 날짜 식별 → CSV | 표본 행 모두 날짜 또는 `check_needed`, 엑셀에서 한글 정상 | 기관별 추출률, `collection_only` 비율 |
| S3 파싱 | 컨테이너 빌드·RIE 스모크 → 표본 파싱 | 문서마다 `report.json`(조항 수·누락), 스키마 통과 | 기대 대비 조항 수, missing 문서 수 |
| S4 적재·KB · S5 그래프(최소) | 적재 SF → KB 수집 1회 → 간선 3종 | 수집 작업 실패 0, 숫자 필터 + HYBRID Retrieve 1회, 자기 조각 1위 스모크, 개정 사슬 1개 조회(`revision_chain`), 구간 겹침 0, 현행 판 1개 | 적재 시간, 조항 수, 간선 수 |
| S6 검색·도구 · S7 에이전트 | 도구 3개 단독 호출, Runtime 배포 | 도구마다 정상·0건 1회, 유형 3종(조항 검색·개정 이력·기관 비교)에 인용 붙은 답, `cannot_answer`, `app.query_log` 행 | r@5·r@30, 지연 p50, 인용 탈락 수 |
| S8 웹 | Web 배포, 브라우저 확인 | 질문 → 단계 표시 → 답, CSV 열림 | 첫 stage까지 초 |
| S9 평가 | 골든셋 검수 → 평가 | 수치 기록 틀 채움 | r@5, 인용 정확도, LLM 채점, 날짜 정확도 |

- Budgets 50 USD 알림이 오면 채점·일괄 평가를 멈춘다(받은 P09 S9).
- 마무리: 삭제 → 재배포 시간 측정, 6.3의 남는 것 정리, 태그 조회 0 확인. 받은 P09의 녹화·반출·준비물 항목은 해커톤 전제라 가져오지 않는다(반출은 Q18·R18).

## 7. 보안·공개 리포

근거: 받은 13 §2 · `AGENTS.md` 2·2.1·3·7절 · `SECURITY.md` · `CONTRIBUTING.md` 6·7절 · 받은 05 §3.1·§5 · 받은 `aws_setup.md` §5 · 받은 02 §5.

### 7.1 공개 리포 규칙

| # | 규칙 | 검사 |
| --- | --- | --- |
| 1 | 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일을 커밋하지 않는다. 예시 계정은 `111111111111`·`123456789012`만 | `scripts/check-policy.sh` · CI `policy` |
| 2 | `cdk.context.json` · `cdk-outputs.json` · `.env*` · `*.pem` · `*.local.json`(`.claude/settings.local.json` 포함) 커밋 금지 | `.gitignore` · `check-policy.sh` |
| 3 | gitleaks를 처음부터 돌린다 | CI `policy`에 이미 있음(전체 git 기록, v8.30.1, D-017) |
| 4 | 조직·고객 이름, 기존 시스템·테이블 이름, 비공개 데이터·코드 금지 | 리뷰 |
| 5 | 수집 원문(`raw/`·`parsed/`·`curated/`)은 S3에만. 픽스처는 직접 쓴 짧은 글·짧은 발췌 | 리뷰 |
| 6 | GitHub Actions에 장기 키 금지(OIDC만, Q17) | `check-policy.sh`(AWS 키 패턴) · 워크플로 리뷰 |

`AGENTS.md` 3절 추가: `.env`·API 키·AWS 키·토큰 커밋 금지(`.env.example`만) · AI-DLC 승인 우회 변수(`AIDLC_SKIP_*`·`AIDLC_DISABLE_*`·`AIDLC_UNATTENDED`) 설정 금지 · `main` 직접 push·공유 브랜치 force push 금지 · 허가 없는 외부 호스트 호출 금지 · 확인하지 않은 것을 "확인함"으로 쓰지 않음. 비밀이 올라갔으면 `SECURITY.md` 2절(키 폐기가 먼저, 히스토리 정리는 보통 안 함).

### 7.2 비밀 처리

| 항목 | 규칙 |
| --- | --- |
| 이름 | `rqa/{이름}`: `rqa/aurora-kb`·`-etl`·`-app`·`-logwriter`·`-readonly`, `rqa/law-api`, `rqa/ci-cognito`[2차] |
| 값의 출처 | DB 비밀번호는 CDK 생성. `rqa/law-api`·`rqa/ci-cognito`는 사람이 넣음 |
| 법령 API 키 | Data 스택 배포 뒤 `aws secretsmanager put-secret-value --secret-id rqa/law-api --secret-string '{"oc":"<OC 값>"}'`. 값은 코드·커밋·채팅에 남기지 않는다 |
| 읽기 | 코드는 `boto3`로 실행 때 읽음. 환경 변수·로그에 값 금지. 로그에 토큰·`Authorization`·법령 API `OC` 값(URL은 `mask_url`)·DB 비밀번호 금지 |
| 접근 | 역할마다 Aurora 시크릿 1개(1차 예외는 5.3) · KMS는 `kms:ViaService` 조건 |
| 모델 ID·리소스 이름 | SSM·환경 변수로만. 하드코딩 금지 |

### 7.3 장치와 경계

| 장치 | 내용 | 단계 |
| --- | --- | --- |
| 로그인 | SSO(장기 키 없음), Actions는 OIDC + 수동 승인 환경 | [1차] / [2차] |
| 계정 ID 검사 | `check-policy.sh`가 ARN 안·`account` 키 뒤의 12자리 계정 ID를 막음(예시 `111111111111`·`123456789012`만 허용). 코드 검사: `grep -rnE "[0-9]{12}" infra/cdk --include=*.py` 결과 없음(테스트 자리표시 제외, 받은 P01) | [1차] |
| 권한 경계 | `rqa-boundary`(`project` 태그 리소스만, IAM 사용자·Organizations·키 삭제 거부) + 경계 부트스트랩 | [2차] Q17 |
| cdk-nag | PR에서 `cdk synth` + cdk-nag **경고만**, 예외는 코드 주석. prodlike는 경고 → 오류(`nag_level`) | [2차] Q17 |
| IAM 와일드카드 | synth 테스트가 로그 그룹·`bedrock:Rerank` 외 `*`를 막음 | [1차] |
| 외부 사이트 | 자동 테스트에서 규제 사이트 호출 금지(`tests/live`는 수동). robots Disallow는 `BLOCKED(robots_disallow)`, 예외는 Q02 이후 PR로만 | [1차] |
| AWS 호출 | 에이전트는 호출·배포하지 않음. `cdk diff`·`deploy`·`destroy`·`aws`는 허용 목록에 넣지 않음(`03-architecture.md` OQ-2) | 상시 |
| Node(쓰게 되면) | CDK CLI·SPA 도구는 Node 24.22.2 고정, npm 12.2.1 이상(`AGENTS.md` 2.1). WSL 안내의 Node 22는 쓰지 않음 | 상시 |

### 7.4 데이터 신뢰 경계

| 경계 | 규칙 |
| --- | --- |
| 수집 원문 | 이용 조건을 확인 못 한 사이트의 원문은 S3에만 두고 저장소·화면 캡처로 내보내지 않는다. 로그인·CAPTCHA가 필요하면 받지 않는다(받은 13 §6) |
| 업로드[3차 R13] | `trust=untrusted`로 같은 파이프라인. G3 Guardrail(프롬프트 공격 필터) 적용 |
| 근거 블록 | 조항 본문 안의 지시문은 따르지 않는다. promptfoo 20~30개로 검증(`12-eval.md`) |
| 웹 | 응답 헤더 정책(CSP·HSTS·nosniff), 스크립트가 렌더되지 않음(`11-web.md`) |
| 로그 | 질문 원문은 CloudWatch 14일까지 허용(제안), 토큰·이메일 금지 |

## 8. 관찰

근거: 받은 02 §5 · 받은 11 §14 · 받은 05 §3.7 · 받은 13 §8.

### 8.1 1차

| 항목 | 값 |
| --- | --- |
| 로그 | CloudWatch 로그 그룹 14일(`log_retention_days`). 서비스 기본 경로(`/aws/lambda/rqa-*`, `/aws-glue/*`) |
| 형식 | 요청·문서 1건 = JSON 로그 한 줄. 지표는 같은 줄 또는 별도 EMF 줄, 네임스페이스 `RQA`(제안). 필드·EMF 지표 이름은 `03-architecture.md` |
| 비용 감시 | Budgets 월 20·50·100 USD 알람 3개(실제 + 예측) — 스택 밖, 콘솔 |
| 보는 법 | 알람·대시보드 없음. 로그와 SF 실행 기록의 `result_code`(11절) |

### 8.2 2차 Q18 — `RqaObservability`

시작값은 모두 (추정). 알람 → 운영 SNS `rqa-ops` → 이메일. 개정 알림 토픽 `rqa-revision`과 분리.

| 지표 | 출처 | 알람 |
| --- | --- | --- |
| 질문 수 | FastAPI 커스텀 지표 | — |
| 응답 지연 p50·p95 | AgentCore Observability | 선택 |
| 토큰 비용 | GenAI Observability | Budgets로 대신 |
| KB hit/miss · `rerank_fallback` | 도구 Lambda 지표 | — |
| Guardrails 차단 | Bedrock 지표 | 선택: 급증 |
| API·도구 오류 | Lambda Errors | `> 0`(5분) |
| Bedrock 스로틀 | InvocationThrottles | `> 0` |
| 수집 성공률·신선도·탐색량 | SF·EMF(받은 06 §17) | 실패 ≥ 1, 신선도 > 48h, 급감, 기대 미달 |
| 적재 실패·시간 초과·KB 수집 | SF·EMF | `> 0`, TimedOut ≥ 1 |
| `cannot_answer` 비율·검토 유입 | `app.query_log`, `review.item` | 대시보드만 |
| 예산 | Budgets(스택 밖) | 20·50·100 USD |

- 대시보드·알람은 Q18, 온라인 평가 알람은 [3차] R12. 알람 1회 발생 시험이 Q18의 증거.

## 9. CI/CD

근거: `CONTRIBUTING.md` 4·5·7절 · `.github/workflows/ci.yml` · `.github/dependabot.yml` · 받은 11 §12 · 받은 P00·P10 Q17 · D-017.

### 9.1 지금 있는 것과 더할 것

| 시점 | 워크플로·잡 | 내용 | AWS 역할 | 단계 |
| --- | --- | --- | --- | --- |
| 있음 | `ci.yml` `policy` | `check-policy.sh`(비밀·`.env`·계정 ID·Action SHA 고정·승인 우회 변수) + gitleaks + Markdown 검사 | 없음 | 지금 |
| 있음 | `ci.yml` `pr-rules` | 브랜치 이름·PR 대상, PR 제목 | 없음 | 지금 |
| 있음 | Dependabot `github-actions` | 주 1회 `develop` 대상, 마이너·패치는 묶음 1개 | — | 지금 |
| PR | 빌드·테스트 잡(`chore/ci-build-test`) | lint · test · contracts · synth(자격 증명 없이, `SYNTH_ACCOUNT`) | 없음 | [1차] P00(synth는 P01 뒤) |
| 스택 확정 | Dependabot 생태계 추가 | pip·npm·docker 등. `.gitignore`·`.env.example`도 함께 | — | [1차] P00 |
| PR | `pr.yml` | gitleaks · `cdk synth` + cdk-nag(경고만) · `tests/unit` · 조건부 parse-ci | 없음 | [2차] Q17 |
| PR | `parse-ci.yml` | 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/` 변경 PR에서 AWS 없이 파싱 골든셋 검사 | 없음 | [2차] Q07 근처 |
| 릴리즈 | `cd.yml` | CDK 배포(수동 승인 환경) → 이미지(arm64 runner) → SPA | `rqa-cd-github` | [2차] Q17 |
| 릴리즈·수동 | `eval.yml` | `run_qa.py --target runtime --split test`(M2M 토큰) + promptfoo | `rqa-ci-github` | [2차] Q17 |

- 동시 실행: concurrency group 1(실행당 예산). 평가 게이트 기준(시작값(추정), `12-eval.md`): test r@5가 직전 실행보다 0.1 넘게 떨어짐 · 인용 정확도 < 0.85 · `cannot_answer` 적절성 < 0.8 · promptfoo 실패 > 0 → 작업 실패 = 릴리즈 보류.
- OIDC 역할 2개: `rqa-ci-github`(sub = `main` ref, 평가용) · `rqa-cd-github`(sub = `environment:{github_env}`, 배포용). 신뢰 조건에 `github_repo`.
- 모든 Action은 전체 커밋 SHA로 고정(`uses: owner/action@<40자> # vN`), 권한은 `contents: read` 기본, 필요한 잡만 `id-token: write`. `persist-credentials: false`, 외부 입력은 `env`로만 넘긴다(현행 `ci.yml` 방식).
- 배포 워크플로는 OIDC 역할 + 수동 승인 환경(`AGENTS.md`·`project.md`). 에이전트는 이 워크플로를 만들되 실행·승인하지 않는다.

## 10. 비용

근거: 받은 13 §8 · 받은 `aws_setup.md` §1 · 받은 14 §1(R16~R18) · 받은 B16.

| 규칙 | 값 |
| --- | --- |
| 먼저 | Budgets 월 20·50·100 USD 알람 3개(실제 + 예측), Cost Explorer 켜기(데이터는 하루 뒤부터) |
| 배포 | 쓰는 날만 배포, 끝나면 `cdk destroy`(6.3) |
| 모델 | Haiku 위주. Sonnet은 조합 확인 때만, Opus 채점은 골든셋 실행 때만. 모델 ID는 `config/models.yaml`·SSM |
| Aurora | 최소 0 ACU(일시정지), 최대 ACU 4(시작값, B16) |
| 켜는 시점 | 247건 전체 수집(Q04)과 Scheduler는 비용을 잰 뒤 켠다. Scheduler 기본은 꺼짐 |
| 평가 | Budgets 50 USD 알림이 오면 채점·일괄 평가를 멈춘다 |
| 상시 비용 후보 | 배포 뒤 Cost Explorer로 확인: Aurora 저장소·KB, KMS 키, Secrets, CloudTrail 버킷 |
| 단가 | Claude 5.5 서울 단가는 확인 필요(받은 C9) |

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
| `result_code` | 수집·적재 SF 마지막 상태: `OK` · `COLLECT_FAILED` · `LOAD_HELD` · `LOAD_FAILED` · `LOCKED`. 지표·알람이 이 한 값을 본다 |
| 멈춰야 할 때 | 실행 겹침 = 잠금 · 건수 10% 감소 = KB 수집 보류(2차) · 그래프 줄어듦 가드 · 한도 초과 = 실행 실패 · 차단·급감 = 새 판 없음 |
| 알림 메일 | 실질 변경이 있을 때만. 묶음 순서 개정 → 검토 필요 → 목록 갱신, 머리 한 줄 `개정 N · 검토 N · 목록 N`. 제목·첫 줄은 ASCII로 시작, 본문 길이 제한 |
| 적재 지문 대조 | 두 실행 결과를 문서 단위로(`summary.json` 문서별 값) 비교한 표. 개인 프로젝트는 계정이 하나라 재배포 전후·로컬 재현(R18) 비교로 읽는다 |
| 작업 로그 | `docs/worklog.md`에 배경 · 작업 · 결과(수치) · 후속 4칸, 덧붙이기만(앞 기록 안 고침). 문턱값을 바꾸면 값과 이유를 적는다 |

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
| 2 | 먼저 `rqa_test` 스키마에 적용·되돌리기 시험 |
| 3 | 삭제는 ID를 정확히 열거(조건 삭제 금지) |
| 4 | 칸은 추가만. 바꾸려면 새 칸 + 옮기기 + 옛 칸 유지 |
| 5 | 적용은 `AuroraDdl` 커스텀 리소스 또는 Data API 스크립트, PR 승인 뒤 사람이 실행 |
| 6 | 작업 로그 1줄 |

## 12. production으로 넓힐 때 바꾸는 값

근거: 받은 05 §7 · 받은 B16. 원문 범위는 dev 하나이고 운영 배포는 아니다(운영-R18). `profile=prodlike`는 context로 켜는 값 목록이고 값은 모두 (제안). 아래 키는 2.1절 표에 없으며 해당 작업에서 덧붙이기만 한다.

| 영역 | dev(지금) | prodlike | context 키 |
| --- | --- | --- | --- |
| 환경 분리 | 계정 1개, `env=dev` | 환경마다 계정 분리(이름 규칙 그대로, `allowed_accounts`에 그 계정만) | `account` · `env` · `allowed_accounts` |
| 삭제 보호 | DESTROY | S3·DynamoDB·Aurora·KMS·Secrets RETAIN, Aurora `deletion_protection=True`, 스택 종료 보호 | `profile` |
| 백업 | Aurora 1일, PITR 끔, S3 이전 버전 7일 | Aurora 7~35일, DynamoDB PITR 켬, S3 이전 버전 30일, AWS Backup(선택) | `aurora_backup_days` · `ddb_pitr` · `s3_noncurrent_days` |
| 용량 | Aurora 0 ACU 일시정지 | 최소 0.5 ACU, 리더 1개(다른 AZ) | `aurora_min_acu` · `aurora_readers` |
| 알람 | 없음(1차) / Observability(2차) | Observability 필수, 알람 → 운영 SNS → 이메일·온콜 | `layers+=obs` · `alarm_email` |
| WAF | 없음(웹-R2) | CloudFront WAF(관리형 규칙 + 속도 제한) | `waf=on` |
| 권한 경계 | 1차 기본 부트스트랩 | 경계 부트스트랩 필수, cdk-nag 경고 → 오류 | `boundary_bootstrap` · `nag_level` |
| 키 위치 | KMS는 Data, Trail 버킷 SSE-S3 | KMS 키를 Security 스택으로, Trail도 같은 키(받은 12 #14) | `profile` |
| 비밀 교체 | 수동 | Aurora 사용자 시크릿 회전 Lambda(30일), CI 클라이언트 재발급 절차 | `secret_rotation_days` |
| 인증 | MFA 권장 | MFA 필수, 고급 보안(위험 기반) 검토 | `cognito_mfa=required` |
| 한도 | 웹 예약 동시성 10, Map 5 | 부하 시험으로 정함. Bedrock TPM·Textract TPS 상향 요청 | `web_reserved_concurrency` · `map_concurrency` |
| 로그 보존 | 14일 | 90일 이상, CloudTrail 데이터 이벤트(S3 `rqa-data`) 켬 | `log_retention_days` · `trail_data_events` |
| 관찰 | 기본 로그 | Transaction Search·Evaluations 온라인 표본 | `features+=obs_online` |
| 배포 | 수동(WSL) | GitHub Actions OIDC + 승인 환경만 | `oidc_ci` |
| 네트워크 | VPC 밖 실행 | 규정상 필요할 때만 인터페이스 엔드포인트·Runtime VPC 모드 | `vpc_mode` |

## 13. AWS 준비(사람)

근거: 받은 `aws_setup.md` §1~§8. 콘솔은 직접 누르고 명령은 WSL bash. 이메일·계정 값은 이 리포에 쓰지 않는다. 각 단계의 확인 신호가 나오면 다음으로 간다. (확인)은 받은 문서 기준, (확인 필요)는 화면에서 직접 본다.

| 순서 | 할 일 | 확인 신호 |
| --- | --- | --- |
| 1 | 루트 MFA 켜기(Security credentials → Assign MFA device) | MFA 장치가 목록에 보임 |
| 2 | 플랜 확인(Billing and Cost Management). 프리 플랜은 글로벌 추론 프로파일(Claude 5.5)을 못 쓸 수 있음(C1, 확인 필요). 크레딧은 유료 플랜에서도 먼저 쓰임 | 플랜 화면 |
| 3 | Budgets 월 20·50·100 USD 알람 3개(실제 + 예측), 이메일. Cost Explorer 켜기 | 알람 3개 존재 |
| 4 | 서울(`ap-northeast-2`)에서 IAM Identity Center 켜기 → 본인 사용자 → 권한 세트 `AdministratorAccess`(세션 8시간) → 계정에 사용자·권한 세트 할당 → 포털 URL 확인 | 포털 로그인 |
| 5 | `aws configure sso --profile rqa`(포털 URL, 리전 `ap-northeast-2`) → `aws sso login --profile rqa` → `export AWS_PROFILE=rqa AWS_REGION=ap-northeast-2` | `aws sts get-caller-identity`가 계정 반환 |
| 6 | Bedrock 모델(서울): Claude Haiku 5.5·Sonnet 5.5·Opus 5.5(글로벌 추론 프로파일), Titan Text Embeddings V2. Anthropic 첫 사용 목적 양식 1회(화면 문구 확인 필요). 도쿄 Cohere Rerank 3.5 가능 확인(Q11) | `aws bedrock list-inference-profiles --region ap-northeast-2`에 claude 프로파일, `bedrock-runtime converse` ping 성공 |
| 7 | 나온 모델 ID는 `config/models.yaml`에만 쓴다 | 코드에 ID 없음 |
| 8 | 서비스 한도(서울): Lambda 동시 실행(새 계정은 낮을 수 있음, 예약 동시성 10을 쓰려면 여유 필요, 낮으면 증가 요청), Bedrock 모델별 분당 토큰·요청, Textract 동시 작업(Q06) — 화면 값을 기록 | 값을 `docs/worklog.md`에 |
| 9 | 법령 Open API 키 신청(open.law.go.kr, 이메일 ID가 `OC` 값). 승인 뒤 `RqaData` 배포 후 `rqa/law-api`에 넣기(7.2) | 승인 메일, 시크릿 값 존재 |
| 10 | WSL 도구: AWS CLI v2 · Node(**24.22.2**, `AGENTS.md` 2.1) · `aws-cdk@2` · `uv` · Docker(WSL 연동) buildx arm64 | `aws --version; node -v; cdk --version; uv --version; docker buildx ls`에 arm64 |
| 11 | `cdk bootstrap aws://$ACCOUNT/ap-northeast-2` 1회(6.1) | 부트스트랩 스택 생성 |

arm64 빌드 준비 명령은 받은 `aws_setup.md` §6(`tonistiigi/binfmt`, `docker buildx create`)을 따른다.

## 14. 열린 질문

받은 문서끼리 어긋나는데 사슬이 정하지 못한 것은 이 문서가 정하지 않는다. 사슬이 정한 권한 경계 시점은 다른 곳 표에 있다.

| # | 질문 | 어긋남 | 추천(결정 필요) |
| --- | --- | --- | --- |
| OQ-2 | 파싱 컨테이너의 Node 버전 | 받은 05는 Node 20, `AGENTS.md` 2.1은 24.22.2 고정 | 24.22.2로 시작, kordoc이 안 돌면 P04에서 사람에게 묻는다(`03-architecture.md` OQ-4) |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 날짜·일정 표기 | "12/7 확인", "12/9 결과" | "해당 작업 단계에서 확인". 확인 시점은 작업 ID로 | 받은 13 §1 · `AGENTS.md` 4절 |
| 계정 수 | 리허설 계정 + 현장 계정 | 개인 계정 1개. `allowed_accounts`는 그 1개 | 받은 13 §1 |
| 해커톤 항목 | 현장 확인·준비물·녹화·적재 지문의 두 계정 대조 | 가져오지 않음. 지문 대조는 재배포·로컬 재현 비교로 읽음 | 해커톤 전제 |
| Node 버전 | WSL Node 22 | 24.22.2 고정, npm 12.2.1 이상 | `AGENTS.md` 2.1 |
| 적재 마무리 | 받은 05 §3.5 표에 Lambda `rqa-ingest-finalize` | SF SDK 통합, 전용 Lambda·역할 없음 | 받은 12 #7(12가 05보다 우선) |
| KMS·CloudTrail | 받은 05 §3.1 메모 "open question" | 키는 Data, Trail 버킷 SSE-S3, production에서 키를 Security로 | 받은 12 #14 |
| 건수 게이트 | 받은 05 §3.5 일부 "1차" 표시 | [2차], 1차는 스모크만 | 받은 12 #6 |
| Q05 Harness 조건 | "12/9 배포 성공 시에만" | "CDK 배포를 한 번 해 보고 되면" | 받은 13 §4 |
| 산출물·규칙 위치 | `aidlc-docs/`, `memory/rqa-project-rules.md` | `aidlc/`, `aidlc/spaces/default/memory/project.md`·`AGENTS.md` | `docs/inputs/README.md` 2절 |
| CI 잡 | P00이 PR 검사·gitleaks 워크플로 생성 | gitleaks는 CI `policy`에 이미 있음. P00은 빌드·테스트 잡만 더함 | D-017 |
| 계정·연락처 값 | 예: `alarm_email`·`github_repo` 값 | `-c`로만 넘기고 어떤 파일에도 쓰지 않음 | 공개 리포(받은 13 §2) |
| 보강 제안(결정 필요): CD 트리거 | "main 머지 시 배포"(받은 11 §12) | 이 리포는 `develop` 통합·`main` 릴리즈(`CONTRIBUTING.md` 4·5). 추천: `pr.yml`은 `develop`·`main` 대상 PR, `cd.yml`·`eval.yml`은 릴리즈 머지(`develop` → `main`)와 수동 실행에만. `develop` 머지마다 배포하지 않음. 승인 환경은 둔다 | 배포는 쓰는 날만(10절), 비용 통제 |
| 권한 경계 정책 `rqa-boundary` 생성 시점 | 받은 05 §3.1은 [1차] | [2차] Q17. P01은 만들지 않음 | 받은 12 #15 · 받은 판단 목록 B7 · 받은 P01 · 받은 P10 Q17(12가 05보다 우선) |

## 확인 필요

| 무엇 | 언제 | 어떻게 |
| --- | --- | --- |
| 유료 플랜에서 글로벌 추론 호출(C1) | 13절 2·6 | `converse` ping 성공 |
| KB 숫자 필터 + HYBRID 동시 동작, 사이드카 이름 `X.txt.metadata.json`(C2) | P05 배포 | Retrieve 1회. 안 되면 필터를 도구 후처리로 |
| Glue Python Shell Python 버전(C3) | P05 배포 | 콘솔·작업 로그. `common/`·`glue/`·`kg/`는 3.9 문법(B13) |
| WSL arm64 빌드 시간(C4), 파싱 이미지 크기·콜드 스타트 | P04 배포 | `docker buildx` 시간 측정. 20분 초과면 Actions arm64 runner |
| KB L1 리소스 이름·필드 매핑 속성, `AuroraDdl` → KB 순서 | P05 | 합성 후 배포 1회. 안 되면 KB만 콘솔로 만들고 ID를 context로(임시) |
| Runtime JWT 인바운드·Authorization 헤더 허용·유휴 900초 속성 이름 | P06 | 배포 때 문서 확인. 안 되면 그 부분만 AgentCore CLI |
| CloudFront → Function URL POST·SSE ping, 두 권한 중 하나 빼면 403 | P07 | 왕복 1회. 안 되면 오리진 요청 정책 조정(웹-R3) |
| Gateway·Policy·Memory CDK 지원(C8), Cedar 태그 비교 | Q13·Q14 | 문서·1회 합성. 안 되면 CLI, Pre-token Lambda |
| `CfnHarness` 1회 배포 | Q05 | 안 되면 Harness 제외(수집-R3) |
| 전체 삭제 → 재배포 시간, `--concurrency`, 태그 조회 0 | P09 배포 확인(6.5) | 6.3 명령 |
| Lambda 동시 실행·Bedrock·Textract 한도 | 13절 8 | Service Quotas 화면 |
| Claude 5.5 서울 단가(C9) | 13절 6 | 요금 페이지 |
| cdk-nag 규칙 묶음·예외 목록, prodlike 키 이름 | Q17 · 12절 해당 작업 | `cdk synth` 결과 |
| 상시 비용 후보 실제 금액 | 첫 `cdk destroy` 다음 날 | Cost Explorer |
| OQ-2 | 14절 | 사람이 정함 → `DECISIONS-NEEDED.md` |

## 수용 기준

- [ ] P01: `make synth`가 3개 스택(Security·Network·Data)을 합성하고 `cdk.out`에 템플릿 3개가 있다. 테스트가 NAT 0 · IGW 0 · Aurora 최소 0 ACU · Data API 켜짐 · 버킷 퍼블릭 차단·암호화를 검사한다.
- [ ] `grep -rnE "[0-9]{12}" infra/cdk --include=*.py`에 결과가 없고(테스트 자리표시 제외), 리전 문자열은 `Ctx` 기본값 한 곳에만 있다.
- [ ] `allowed_accounts` 밖 계정이나 `account` 누락이면 synth가 실패하는 테스트가 있다.
- [ ] `db/migrations`의 모든 `.sql`에 짝 `_rollback.sql`이 있다.
- [ ] `cdk.context.json`·`cdk-outputs.json`·`*.local.json`이 `.gitignore`에 있고 `bash scripts/check-policy.sh`가 통과한다.
- [ ] IAM 역할 정의가 `constructs/roles.py` 한 곳에 있고, 1차 역할 9개의 이름이 5.1절과 같다. 와일드카드 검사 테스트가 있다.
- [ ] 사람 배포(P09): S0~S9 증거가 6.5절대로 `docs/worklog.md`에 남고, 스택별 배포 시간이 기록된다.
- [ ] `cdk destroy`를 역순으로 돌린 뒤 `project=rqa` 태그 리소스 조회가 0이다(남는 것 정리 후).
- [ ] Budgets 알람 3개가 배포 전에 있다.
- [ ] [2차 Q17] PR 검사(gitleaks·synth + cdk-nag)가 통과하고, 배포·평가 워크플로가 OIDC 역할 + 수동 승인 환경으로만 돌며, 평가 기준 미달 실행이 작업 실패로 표시된다.
- [ ] [2차 Q18] 알람 1회 발생 시험과 반출 1회 실행이 기록된다. `result_code` 5종이 SF 마지막 상태로 나온다.
- [ ] 이 문서의 모든 이름이 받은 05·12·13과 글자 하나까지 같다(계약은 덧붙이기만).
