# 05 IaC 설계 (CDK Python)

> 목적: CDK 앱의 구조·스택별 리소스·스택 사이 값·context 파라미터·IAM 역할·배포/삭제 절차를 정한다. 1차는 최소 스택으로 한 사이클을 돌리고, 2차와 production은 **context 값을 켜는 것만으로** 넓힌다.

| 이 문서로 정하는 것 | 정하지 않는 것 |
|---|---|
| `infra/cdk/` 폴더 구조, 스택 7개(+선택 RqaAccess)의 리소스와 1차/2차, 스택 의존·내보내는 값, context 키 표, IAM 역할 목록과 최소 권한 요약, 배포·삭제 순서와 명령, removal policy, 1차 최소 구성, production 확장 값, 리허설 확인 | 리소스 안 코드(Lambda·Glue·Runtime·SPA → 06~10), 데이터 스키마(→ 03), 계약(→ 04), Cedar 정책 본문(→ 09), GitHub Actions 워크플로 본문(→ 11) |

관련 결정: 인프라-R1·R2·R5·R6·R9 · 운영-R4·R5·R12·R16·R17·R18 · 권한-R2·R3·R4 · 에이전트-R13 · 웹-R2·R6 · 적재-R19 · 수집-R3

표기: `[1차]` · `[2차]` · 3차는 이름만 · `(제안)` · `(확인 필요)` · `(배포 때 문서 확인)` = 속성 이름이 원문에서 확인되지 않음.

---

## 0. 결론

- CDK(Python) 앱 하나, 스택 7개: `RqaSecurity → RqaNetwork → RqaData → RqaAgent → RqaIngest → RqaWeb → RqaObservability`. 삭제는 역순(운영-R12).
- 1차는 **Observability를 빼고 6개**, 각 스택 안에서도 1차 리소스만 켠다. Budgets는 스택 밖(콘솔).
- 계정·리전·환경·켤 기능은 전부 context. 코드에 계정 ID·리전 문자열 금지(운영-R18). `allowed_accounts` 밖 계정이면 synth 단계에서 실패.
- dev 기본: `RemovalPolicy.DESTROY` + `auto_delete_objects`, Aurora DESTROY, **KB 데이터 소스만 RETAIN**, 로그 그룹 14일·DESTROY.
- AgentCore: Runtime은 `AWS::BedrockAgentCore::Runtime`(CDK L2 있음, 원문 확인됨), Harness는 `CfnHarness`(원문). Gateway·Policy·Memory의 CDK 지원 범위는 SA #4 → (배포 때 문서 확인), 막히면 그 부분만 AgentCore CLI.

---

## 1. 앱 구조 (`infra/cdk/`)

```
infra/cdk/
├─ app.py                 # context 읽기 → 계정 검사 → 스택 생성 (아래 1.1)
├─ cdk.json               # app 명령, 기본 context(계정 값 없음)
├─ pyproject.toml         # aws-cdk-lib, constructs, cdk-nag(2차), AgentCore L2 alpha 패키지(이름 배포 때 문서 확인)
├─ rqa_cdk/
│  ├─ config.py           # Ctx 데이터클래스: context → 타입 있는 값, 기본값, 검증
│  ├─ naming.py           # name("data") → "rqa-data-{account}" 등 이름 규칙 한곳
│  ├─ tags.py             # project=rqa, layer=…, env=… 일괄 적용
│  ├─ stacks/
│  │  ├─ security.py  network.py  data.py  agent.py
│  │  ├─ ingest.py    web.py      observability.py  access.py   # access = 선택 RqaAccess
│  ├─ constructs/
│  │  ├─ py_lambda.py     # ARM64·로그 그룹 14일·예약 동시성·환경변수 공통
│  │  ├─ image_lambda.py  # 컨테이너 이미지 자산(arm64) Lambda (파싱·FastAPI)
│  │  ├─ aurora_ddl.py    # 커스텀 리소스: db/migrations 실행 + DB 사용자 5개 GRANT
│  │  ├─ kb_aurora.py     # Bedrock KB(Aurora pgvector, HYBRID) + S3 데이터 소스
│  │  ├─ sfn_collect.py   sfn_ingest.py   # ASL은 ingest/ 쪽 JSON/코드에서 읽음(06·07 문서)
│  │  └─ roles.py         # 역할 16개 정의 한곳(5절) — 스택은 여기서 꺼내 씀
│  └─ nag.py              # cdk-nag 규칙·예외(예외는 코드 주석, 운영-R12) [2차]
└─ tests/                 # synth 스냅샷·리소스 수·IAM 와일드카드 검사(AWS 없이)
```

### 1.1 `app.py` 뼈대 (원문 c8 예를 브리프 범위에 맞춤)

```python
app = cdk.App()
ctx = Ctx.from_app(app)                 # account/region 필수, 없으면 즉시 실패
ctx.assert_allowed_account()            # allowed_accounts 밖이면 실패 (적재-R19)
env = cdk.Environment(account=ctx.account, region=ctx.region)

sec  = SecurityStack(app, "RqaSecurity", ctx=ctx, env=env)
net  = NetworkStack(app, "RqaNetwork", ctx=ctx, env=env) if ctx.on("aurora") else None
data = DataStack(app, "RqaData", ctx=ctx, network=net, env=env)
agent = AgentStack(app, "RqaAgent", ctx=ctx, data=data, env=env) if ctx.on("agent") else None
if ctx.on("ingest"): IngestStack(app, "RqaIngest", ctx=ctx, data=data, agent=agent, env=env)
if ctx.on("web"):    WebStack(app, "RqaWeb", ctx=ctx, agent=agent, data=data, env=env)
if ctx.on("obs"):    ObservabilityStack(app, "RqaObservability", ctx=ctx, env=env)
if ctx.on("access"): AccessStack(app, "RqaAccess", ctx=ctx, network=net, env=env)
apply_tags(app, ctx)
```

`ctx.on(x)`는 `layers`에 x가 있는지 본다. 스택 안 기능 스위치는 `ctx.feature(name)`(2.2절).

---

## 2. context 파라미터

### 2.1 기본 키

`cdk.json`에는 계정 값 없이 기본값만 둔다. 계정별 값은 `-c` 또는 `cdk.context.json`(커밋 전 계정 값 삭제 — c8 원문).

| 키 | 타입 | 기본값 | 예 | 쓰임 | 단계 |
|---|---|---|---|---|---|
| `account` | str | 없음(필수) | `<12자리>` | 배포 계정 | [1차] |
| `region` | str | `ap-northeast-2` | | 리전(인프라-R1) | [1차] |
| `allowed_accounts` | list[str] | 없음(필수) | `["<리허설>","<현장>"]` | 계정 보호(적재-R19) | [1차] |
| `env` | str | `dev` | `dev`·`stg`·`prod` | 태그·profile 기본값 고르기 | [1차] |
| `profile` | str | `dev` | `dev`·`prodlike` | removal·백업·알람 묶음(7절) (제안) | [1차] |
| `phase` | int | `1` | `1`·`2` | 기능 묶음 프리셋(2.2절) (제안) | [1차] |
| `layers` | list[str] | 1차 프리셋 | `base,kb,agent,web,ingest,aurora` (+`harness`,`obs`,`access`) | 스택 켜고 끄기(원문 c8 값 그대로) | [1차] |
| `vector` | str | `aurora` | `aurora`·`s3vectors` | 메인 KB 벡터 저장소. 해커톤은 `aurora`. `s3vectors`는 이후(c8) | [1차] |
| `features` | list[str] | phase 프리셋 | `gateway,memory` | 프리셋에 더하거나(+) 빼기(-) (제안) | [1차] |
| `rerank_region` | str | `ap-northeast-1` | | 도쿄 Rerank IAM 조건 | [2차] |
| `model_ids` | 경로 | `config/models.yaml` | | SSM `/rqa/models/*` 기본값(모델 ID는 콘솔 확인값) | [1차] |
| `aurora_min_acu`·`aurora_max_acu` | float | `0`·`4`(최대는 제안) | | Serverless v2 용량 | [1차] |
| `web_reserved_concurrency` | int | `10` | | FastAPI Lambda(웹-R6) | [1차] |
| `map_concurrency` | int | `5` | | 수집·적재 Map 동시 수(적재-R10) | [1차] |
| `log_retention_days` | int | `14` | | 로그 그룹 | [1차] |
| `s3_noncurrent_days` | int | `7` | | 이전 버전 만료 | [1차] |
| `runtime_idle_seconds`·`runtime_max_lifetime_seconds` | int | `900`·`28800` | | Runtime 세션(인프라-R9: 값 명시) | [1차] |
| `cognito_domain_prefix` | str | `rqa-{env}-{account 뒤 4자}` (제안) | | Hosted UI | [1차] |
| `alarm_email` | str | 없음 | | 운영 SNS 구독(값은 커밋 안 함) | [2차] |
| `github_repo` | str | 없음 | `org/repo` | OIDC 신뢰 조건 sub | [2차] |
| `github_env` | str | `prod` | | cd 역할 sub `environment:{값}`(원문 예) | [2차] |

### 2.2 `phase` 프리셋과 `features` (제안)

| feature | 들어가는 스택 | phase=1 | phase=2 |
|---|---|---|---|
| `kb_main` | Data | on | on |
| `ddl` | Data | on | on |
| `cognito` · `runtime` · `ssm_models` | Agent | on | on |
| `collect_sfn` · `ingest_sfn` · `glue_load` | Ingest | on | on (`glue_load`는 3종으로 분리 → `glue_split`) |
| `web_api` · `spa` | Web | on | on |
| `gateway` · `policy` · `tool_lambdas` | Agent | off | on |
| `memory` · `guardrails` · `prompt_mgmt` | Agent | off | on |
| `harness` | Agent(+Ingest 호출) | off | on (12/9 결과, 수집-R3) |
| `playwright` · `scheduler` · `textract` · `map_b` · `glue_split` · `sns_revision` | Ingest | off | on |
| `oidc_ci` · `boundary_bootstrap` | Security | off | on |
| `obs` (layers) | Observability | off | on |
| `pretoken_lambda` | Agent | off | 12/8 확인 결과로 |
| `s3_tables` · `kb_compare`(S3 Vectors) | Data·Ingest | off | off (3차) |

---

## 3. 스택별 리소스

### 3.1 RqaSecurity — 처음 1회(로컬 SSO)

| 리소스 | 내용 | 단계 |
|---|---|---|
| KMS 고객 관리 키 `alias/rqa-data` | 자동 회전, 키 정책: 관리=Admin, 사용=역할별 `kms:ViaService`, CloudTrail 주체 문장(원문). 원문은 DataStack에 KMS를 둔다 → 키는 Data에 두고 Security는 참조만(아래 메모) | [1차] |
| CloudTrail 관리 이벤트 트레일 1개 + 로그 버킷 | 데이터 이벤트 끔 | [1차] (제안: 비용 작아 1차부터) |
| IAM Access Analyzer(계정 단위 외부 접근) | | [1차] |
| 권한 경계 정책 `rqa-boundary` | project 태그 리소스만, IAM 사용자·Organizations·키 삭제 거부, 경계 자기 보호 | [1차] |
| 배포 실행 정책 `rqa-deploy-policy` | 커스텀 부트스트랩용 | [2차] |
| `rqa-developer`·`rqa-readonly` AssumeRole 역할 | Identity Center 권한 세트가 안 될 때만(SA #16) | [1차] 조건부 |
| GitHub OIDC 공급자 + `rqa-ci-github`·`rqa-cd-github` | | [2차] |

메모: 원문 표는 KMS를 DataStack, CloudTrail·경계·OIDC를 SecurityStack에 둔다. CloudTrail 로그 암호화에 같은 키를 쓰면 Security가 Data에 의존해 순서가 뒤집힌다. 그래서 CloudTrail 버킷은 S3 관리형 암호화(SSE-S3)로 두고 키는 Data에 둔다(제안 — open question).

### 3.2 RqaNetwork — Aurora 전용 VPC (인프라-R5)

| 리소스 | 값 | 단계 |
|---|---|---|
| VPC | `10.20.0.0/16`, DNS 호스트 이름 ON, Flow Logs 끔, NAT 0 · IGW 0 | [1차] |
| 격리 서브넷 2개 | `10.20.20.0/24`(2a) · `10.20.21.0/24`(2c), 라우팅 테이블 1개 | [1차] |
| S3 게이트웨이 엔드포인트 | 무료 | [1차] |
| 보안 그룹 `sg-aurora` | 인바운드·아웃바운드 없음 | [1차] |
| `sg-eice`·`sg-access` | 선택 RqaAccess가 만든다 | 선택 |

인터페이스 엔드포인트는 만들지 않는다. cdk `ec2.Vpc`의 기본값(NAT 1개)을 반드시 `nat_gateways=0` + `subnet_configuration=[PRIVATE_ISOLATED]`로 덮는다.

### 3.3 RqaData

| 리소스 | 이름(제안 포함) | 내용 | 단계 |
|---|---|---|---|
| KMS 키 | `alias/rqa-data` | 위 메모 | [1차] |
| S3 데이터 버킷 | `rqa-data-{account}` | 퍼블릭 차단, TLS 강제, SSE-KMS + Bucket Key, 버전 관리, 이전 버전 7일 만료, 수명 주기(03 문서 1절), 버킷 정책(원문 정책 예 ③) | [1차] |
| DynamoDB | `rqa-registry` | PK·SK, GSI1(`status`,`fetched_at`), 온디맨드, KMS, PITR = profile | [1차] |
| Aurora PostgreSQL Serverless v2 | `rqa-aurora` | 격리 서브넷, `sg-aurora`, 퍼블릭 접근 끔, Data API ON, 최소 0 ACU, 관리형 마스터 시크릿, 단일 writer, 자동 백업 1일 | [1차] |
| Secrets | `rqa/aurora-kb`·`-etl`·`-app`·`-logwriter`·`-readonly`·`rqa/law-api` | DB 사용자 5개 + 법령 API. 값은 CDK 생성(비밀번호) 또는 사람 입력(law-api) | [1차] |
| 커스텀 리소스 `AuroraDdl` | | `db/migrations/*.sql` 순서 실행 + DB 사용자 생성·GRANT(03 문서 4절). 마스터 시크릿으로 Data API 호출. 배포 때만 | [1차] |
| Bedrock KB 메인 | `rqa-kb-main` | Aurora pgvector, Titan V2 1024, 검색 방식 HYBRID는 Retrieve 호출 쪽 설정, 청킹 NONE, 데이터 소스 `curated/kb/`(RETAIN). L1 리소스 이름·필드 매핑 속성 (확인 필요) | [1차] |
| KB 서비스 역할 | `rqa-kb-main` | 5절 | [1차] |
| SSM 파라미터 | `/rqa/infra/*` (제안) | 버킷·테이블·클러스터·KB ID를 이름으로 공개(Observability·스크립트가 읽음) | [1차] |
| S3 Vectors 인덱스 + KB 비교 `rqa-kb-compare` | | 3차 | 3차 |
| S3 Tables 버킷·테이블 2개 | `crawl_history`·`parse_snapshot` | 3차 | 3차 |

생성 순서(스택 안): KMS → 버킷 → Aurora → Secrets → `AuroraDdl` → KB(`AuroraDdl`에 `node.add_dependency`). KB를 DDL보다 먼저 만들면 테이블이 없어 실패한다(원문 a9_09 S0).

### 3.4 RqaAgent

| 리소스 | 이름 | 내용 | 단계 |
|---|---|---|---|
| Cognito User Pool | `rqa-users` (제안) | 셀프 가입 끔, MFA 권장(prodlike는 필수), Hosted UI 도메인 | [1차] |
| 앱 클라이언트 SPA | `rqa-spa` (제안) | 공개 클라이언트 + PKCE, 시크릿 없음 | [1차] |
| 그룹 | `user`·`reviewer`·`admin`·`dev` | `cognito:groups` (1차 역할 판정, 09·10 문서) | [1차] |
| 앱 클라이언트 M2M·개발 도구 | `rqa-ci-m2m`·`rqa-devtools` (제안) | CI는 기밀 클라이언트(`rqa/ci-cognito`) | [2차] |
| Pre-token Lambda | | `rqa_role` 문자열 claim. 12/8에 `cognito:groups`로 Cedar 비교가 되면 생략 | [2차] 조건부 |
| ECR 이미지(자산) | Runtime 컨테이너(arm64) | CDK 이미지 자산(부트스트랩 ECR) | [1차] |
| AgentCore Runtime | `rqa-qa-runtime` (제안: 역할과 같은 이름) | `AWS::BedrockAgentCore::Runtime`(L2). 퍼블릭 모드, JWT 인바운드(Cognito discovery URL, 허용 클라이언트 = SPA(+2차 CI M2M)), Authorization 헤더 허용, 유휴 900초·최대 수명 28800초 값 명시. 속성 이름 (배포 때 문서 확인) | [1차] |
| SSM `/rqa/models/{query,router,evaluate,compose,grader}` | | 값 `{provider, model_id}`, 기본값은 `config/models.yaml` | [1차] |
| 도구 Lambda 2개 | `rqa-tools-search`·`rqa-tools-graph` | 이미지 또는 zip(ARM64), 리소스 정책: `bedrock-agentcore.amazonaws.com` + `aws:SourceArn`=Gateway ARN | [2차] |
| Gateway | `rqa-gw` (제안) | JWT 인바운드, semantic tool search ON(생성 때만), 타깃 2개 = Lambda 이름 | [2차] (배포 때 문서 확인) |
| Policy(Cedar) | | P1~P5(09 문서) | [2차] (배포 때 문서 확인) |
| Memory | | USER_PREFERENCE + SUMMARIZATION | [2차] (배포 때 문서 확인) |
| Guardrails G1·G2 | `rqa-input-guard`·`rqa-output-guard` (제안 이름) | Standard tier(`apac.guardrail.v1:0`) | [2차] |
| Guardrail G3 | `rqa-ingest-guard` (원문) | 프롬프트 공격 필터만. 적재가 쓰지만 Agent 스택에 둔다(원문 Agent에 Guardrails) | [2차] |
| Prompt Management | | 프롬프트 버전 ID | [2차] |
| Harness | `rqa-collect-harness` (제안) | `CfnHarness`, 역할 `rqa-collect-runtime`, 제한 시간 ≤ 15분 | [2차] 조건부(12/9) |

### 3.5 RqaIngest

| 리소스 | 이름(제안) | 내용 | 단계 |
|---|---|---|---|
| 수집 Lambda 4개 (Python zip, ARM64) | `rqa-collect-targets`·`rqa-collect-discover`·`rqa-collect-download`·`rqa-collect-finalize` (06 문서 이름) | API·HTTP 경로, 대상 목록·탐색·받기·판정·레지스트리·매니페스트. 역할 모두 `rqa-collect-lambda` | [1차] |
| Playwright 컨테이너 Lambda | `rqa-collect-browser` (제안) | 같은 역할 | [2차] |
| 수집 SF | `rqa-collect` | 대상 목록 → 출처별 탐색 → 문서별 Map(동시 = `map_concurrency`) → finalize(매니페스트·실행 요약) → 적재 SF `StartExecution.sync` | [1차] |
| 매니페스트 검사 Lambda | `rqa-manifest-lambda` (07 문서: 함수 이름 = 역할 이름) | 역할 `rqa-manifest-lambda` | [1차] |
| 파싱 Lambda(컨테이너, Python + Node 20 + kordoc, arm64, /tmp 2~4GB) | `rqa-parse-lambda` (07 문서: 함수 이름 = 역할 이름) | 역할 `rqa-parse-lambda` | [1차] |
| 적재 마무리 Lambda | `rqa-ingest-finalize` (07 문서 제안) | 레지스트리 `ingested_at`·결과 코드. 역할은 아래 5.3 메모 | [1차] |
| Glue Python Shell 작업 | `rqa-load` | 1차 Reduce 1개: meta·그래프·curated(07 문서). 스크립트 `glue/load.py` | [1차] |
| 적재 SF | `rqa-ingest` | 검사·잠금 → Map A(파싱) → `rqa-load`(`.sync`) → 건수 게이트 → `StartIngestionJob` + Wait 루프 → 레지스트리 마무리 → 잠금 해제. 마지막 상태 `result_code` | [1차] |
| Map B Lambda | `rqa-compare-lambda` (07 문서) | 역할 `rqa-parse-lambda` | [2차] |
| Glue 3종 | `rqa-glue-kg-propose`·`rqa-glue-abox-load`·`rqa-glue-curated-build` | `rqa-load`를 나눔(같은 모듈 재사용) | [2차] |
| Textract 단계 | SF 내장 서비스 통합 | `StartDocumentAnalysis` + Wait | [2차] |
| EventBridge Scheduler | `rqa-collect-daily` | Asia/Seoul 새벽 1회, 기본 꺼짐, 역할 `rqa-scheduler` | [2차] |
| SNS 개정 토픽 | `rqa-revision` | 게시 = `rqa-sfn-ingest`만 | [2차] |
| Athena 워크그룹 | | S3 Tables와 함께 | 3차 |

### 3.6 RqaWeb

| 리소스 | 이름(제안) | 내용 | 단계 |
|---|---|---|---|
| S3 SPA 버킷 | `rqa-web-{account}` | OAC만 GetObject, TLS 강제 | [1차] |
| FastAPI Lambda(컨테이너, LWA, arm64) | `rqa-web-api` | 제한 시간 120초, 예약 동시성 10, 환경: Runtime ARN·Cognito 값·테이블·클러스터 | [1차] |
| Function URL | | `AuthType=AWS_IAM`, `InvokeMode=RESPONSE_STREAM`, 리소스 정책 `lambda:InvokeFunctionUrl` + `lambda:InvokeFunction`(주체 `cloudfront.amazonaws.com`, `aws:SourceArn`=배포 ARN) | [1차] |
| CloudFront | | 기본 동작 S3(OAC) + SPA 폴백 CloudFront Function(viewer-request), `/api/*` = CachingDisabled · AllViewerExceptHostHeader · 전체 메서드 · OAC always, 응답 헤더 정책(CSP·HSTS·nosniff). 사용자 지정 오류 응답 쓰지 않음 | [1차] |
| SPA 배포 | `BucketDeployment` 또는 CLI `aws s3 sync` | 1차는 CLI(10 문서), 2차는 Actions | [1차] |
| WAF | | 쓰지 않음(웹-R2). prodlike에서 켬 | 7절 |

### 3.7 RqaObservability [2차]

CloudWatch 대시보드 1개, 알람(API·도구 Errors > 0 / Bedrock 스로틀 > 0 / 수집 실패 ≥ 1 / 신선도 > 48h / 적재 실패 파일 > 0 / 적재 TimedOut ≥ 1 / KB 수집 실패), 운영 SNS `rqa-ops`(이메일). 다른 스택 리소스는 **이름 규칙 ARN·SSM `/rqa/infra/*`로만 참조**(원문: 순서만, 출력 참조 없음). 1차는 이 스택 없이 CloudWatch 기본 로그만 본다.

### 3.8 RqaAccess (선택)

EIC Endpoint + 접속용 EC2(t4g.nano, 공인 IP·인스턴스 역할 없음, 평소 정지) + `sg-eice`·`sg-access`, `sg-aurora`에 5432 ← `sg-access` 규칙 추가. DBeaver가 필요할 때만.

---

## 4. 스택 의존과 넘기는 값

| 앞 스택 | 뒤 스택 | 넘기는 값(CDK props) | 방식 |
|---|---|---|---|
| Network | Data | `vpc`, `isolated_subnets`, `sg_aurora` | props(CFN export 생김) |
| Data | Agent | `bucket`, `kms_key`, `registry_table`, `aurora_cluster_arn`, `secret_arn("readonly"|"logwriter")`, `kb_main_id/arn` | props |
| Data | Ingest | `bucket`, `kms_key`, `registry_table`, `aurora_cluster_arn`, `secret_arn("etl")`, `kb_main_id`, `kb_main_data_source_id` | props |
| Data | Web | `registry_table`, `aurora_cluster_arn`, `secret_arn("app")` | props |
| Agent | Web | `runtime_arn`, `user_pool_id`, `spa_client_id`, `cognito_domain` | props |
| Agent | Ingest | `harness_arn` [2차] | props |
| 모두 | Observability | 없음 — 이름 규칙 ARN·SSM `/rqa/infra/*` | 이름 |
| Security | 나머지 | 없음 — `rqa-boundary`는 이름 ARN으로 참조 | 이름 |

규칙(제안): ① export를 만드는 값은 위 표로 한정한다. ② 뒤 스택만 다시 배포하는 일이 잦으므로 앞 스택 값의 **이름을 바꾸지 않는다**(export 잠금 방지). ③ 사람·스크립트가 쓰는 값은 `CfnOutput` + SSM `/rqa/infra/{키}` 두 곳에 낸다.

---

## 5. IAM 역할 (권한-R4 — 원문 16개 + 추가 실습 2개)

공통: 신뢰 정책에 서비스 주체 1개 + `aws:SourceAccount`(가능하면 `aws:SourceArn`). Aurora 시크릿은 역할당 1개. 모델은 글로벌 추론 프로파일 ARN + 서울 FM ARN + 리전 빈 FM ARN(`bedrock:InferenceProfileArn` 조건). 와일드카드는 로그 그룹과 `bedrock:Rerank`(리전 조건)만. 이름은 원문 그대로.

### 5.1 1차에 만드는 역할 (9개)

| 역할 | 주체 | 1차 최소 권한 요약 | 2차에 더함 |
|---|---|---|---|
| `rqa-web-api` | lambda | `rds-data:ExecuteStatement`(클러스터) + 시크릿 `rqa/aurora-app`, `dynamodb:Query/GetItem`(레지스트리 테이블 + 인덱스 ARN — 결과 CSV는 GSI2 Query), `ssm:GetParameter`(/rqa/models/*), `kms:Decrypt`(ViaService) | `ssm:PutParameter`(admin 화면), `bedrock-agentcore:StopRuntimeSession`은 Bearer 호출이라 IAM 불필요(원문) |
| `rqa-qa-runtime` | bedrock-agentcore | `bedrock:InvokeModel`·`InvokeModelWithResponseStream`(Haiku·Sonnet 5.5 CRIS 3종), `ssm:GetParameter`, `rds-data` + 시크릿 `rqa/aurora-logwriter`, logs·xray·cloudwatch, ECR pull 1개. **1차 한정**: `bedrock:Retrieve`(KB 메인) + 시크릿 `rqa/aurora-readonly`(도구가 Runtime 안 함수라서) | `bedrock:ApplyGuardrail`, `bedrock:GetPrompt`, Memory API, Opus·비교 모델. 2차에 Retrieve·readonly 시크릿을 **뺀다**(도구가 Lambda로 이동) |
| `rqa-sfn-collect` | states | `lambda:InvokeFunction`(수집 함수), `states:StartExecution/DescribeExecution/StopExecution`(자기 Map 자식·적재 SF), `events:PutTargets/PutRule/DescribeRule`(.sync 규칙), `s3:Get/PutObject` `manifests/*`·`staging/crawl/*`, `kms:Decrypt/GenerateDataKey` | `bedrock-agentcore:InvokeHarness`+`InvokeAgentRuntime`, `sns:Publish`(운영), Athena·S3 Tables(3차) |
| `rqa-sfn-ingest` | states | `lambda:InvokeFunction`(검사·파싱·마무리), `glue:StartJobRun/GetJobRun`(`rqa-load`), `bedrock:StartIngestionJob/GetIngestionJob`(KB 메인), `states:*Execution`(Map A 자식), `s3:Get/PutObject` `manifests/*`·`staging/*`, `s3:ListBucket`(prefix 조건), `dynamodb:PutItem/DeleteItem/UpdateItem`(조건부, 잠금·레지스트리), `sts:GetCallerIdentity`, KMS | `textract:Start/GetDocumentAnalysis` + `parsed/*/_ocr/*` 쓰기, Glue 3종, `sns:Publish`(개정·운영), `events:PutEvents` |
| `rqa-collect-lambda` | lambda | `s3:Get/PutObject` `raw/*`(+`_quarantine/`), `s3:Get/PutObject` `staging/crawl/*`·`manifests/*`(06 문서: targets·finalize가 씀 — 원문은 SF가 매니페스트를 씀, 제안으로 추가), `s3:GetObject` `manifests/input/*`, `dynamodb:TransactWriteItems/GetItem/Query/PutItem/UpdateItem`(레지스트리), 시크릿 `rqa/law-api`, KMS | 변화 없음(Playwright도 같은 역할) |
| `rqa-parse-lambda` | lambda | `s3:GetObject` `raw/*`·`parsed/*`, `s3:PutObject` `parsed/*`·`staging/review/*`(DeleteObject 없음), `dynamodb:GetItem/Query`, KMS | `bedrock:ApplyGuardrail`(G3), `bedrock:InvokeModel`(Haiku, Map B), `staging/change/*` 쓰기 |
| `rqa-manifest-lambda` | lambda | `s3:GetObject` `manifests/*`, `kms:Decrypt` | — |
| `rqa-glue` | glue | `s3:GetObject` `parsed/*`·`staging/*`, `s3:Put/DeleteObject` `curated/kb/*`, `s3:PutObject` `kg/*`, `glue-assets/*`, `dynamodb:GetItem/Query/UpdateItem`, `rds-data` + 시크릿 `rqa/aurora-etl`, KMS, `logs:*`(`/aws-glue/*`). `AWSGlueServiceRole`은 붙이지 않음(원문) | `bedrock:InvokeModel`(Haiku·Opus, kg-propose) |
| `rqa-kb-main` | bedrock(`aws:SourceArn`=KB ARN) | `s3:GetObject/ListBucket` `curated/kb/*`, `bedrock:InvokeModel`(Titan V2), `rds-data` + 시크릿 `rqa/aurora-kb`, KMS | — |

### 5.2 2차에 더하는 역할 (6개) · 3차·추가 실습

| 역할 | 주체 | 요약 | 단계 |
|---|---|---|---|
| `rqa-gateway` | bedrock-agentcore(`SourceArn`=gateway/*) | `lambda:InvokeFunction`(도구 2개), `bedrock-agentcore:AuthorizeAction`·`PartiallyAuthorizeActions`·`GetPolicyEngine` | [2차] |
| `rqa-tool-lambda` | lambda | `bedrock:Retrieve`(KB), `bedrock:Rerank`(* + `aws:RequestedRegion=ap-northeast-1`), `bedrock:InvokeModel`(도쿄 rerank 모델·Haiku), `rds-data` + 시크릿 `rqa/aurora-readonly`, `dynamodb:GetItem/Query`, KMS | [2차] |
| `rqa-collect-runtime` | bedrock-agentcore | Browser 세션, Haiku. 쓰기 0 | [2차] 조건부 |
| `rqa-scheduler` | scheduler(`SourceArn`=스케줄) | `states:StartExecution`(수집 SF 1개) | [2차] |
| `rqa-ci-github` | GitHub OIDC(sub=`ref:refs/heads/main`) | 시크릿 `rqa/ci-cognito`·`rqa/aurora-logwriter`, `s3:PutObject` `eval/*`, `rds-data`, KMS | [2차] |
| `rqa-cd-github` | GitHub OIDC(sub=`environment:{github_env}`) | CDK 부트스트랩 역할 AssumeRole, `s3:PutObject`(rqa-web), `cloudfront:CreateInvalidation`, `access-analyzer:ValidatePolicy` | [2차] |
| `rqa-kb-compare` | bedrock | S3 Vectors 비교 KB | 3차 |
| `rqa-pipes`·`rqa-firehose` | | 추가 실습 | 이후 |

### 5.3 1차의 원칙 예외·메모

1. 1차는 도구 3개를 Runtime 안 함수로 돌린다(브리프). 그래서 `rqa-qa-runtime`이 Aurora 시크릿 2개(`logwriter` + `readonly`)를 읽는다. 원문 "역할당 시크릿 1개"의 예외이며 2차에 도구가 Lambda로 옮겨가면 해소된다. 대안은 `DECISIONS_FOR_DONGRYUL.md`·`12_rulings.md`.
2. `rqa-ingest-finalize`(07 문서 제안 Lambda)는 원문 역할 16개에 없다. 원문은 마무리를 SF SDK 통합(DynamoDB `UpdateItem`, `rqa-sfn-ingest` 권한)으로 한다. 역할 수를 늘리지 않으려면 SF SDK 통합으로 두는 것을 추천한다. Lambda로 가면 새 역할 `rqa-ingest-finalize`(레지스트리 `UpdateItem`만)를 만든다(제안 — open question).
3. 함수 이름: 06·07 문서는 일부 함수 이름을 역할 이름과 같게 썼다(`rqa-parse-lambda`·`rqa-manifest-lambda`). 이름이 같아도 리소스 종류가 달라 충돌은 없다. 이 문서는 06·07 이름을 따른다.

---

## 6. 배포·삭제

### 6.1 처음 한 번 (WSL bash, 리허설 계정)

```bash
# 0) 로그인 (장기 키 없음)
aws sso login --profile rqa
export AWS_PROFILE=rqa AWS_REGION=ap-northeast-2
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)

# 1) 의존성
cd ~/rqa/infra/cdk
uv sync                                  # 02 문서: uv 사용(제안)
npm i -g aws-cdk@2                       # CDK CLI (버전은 리허설 때 고정)

# 2) 부트스트랩 — 1차는 기본 부트스트랩 (제안)
cdk bootstrap aws://$ACCOUNT/ap-northeast-2
# 2차(경계 부트스트랩): RqaSecurity로 rqa-boundary·rqa-deploy-policy를 만든 뒤 다시 실행
# cdk bootstrap aws://$ACCOUNT/ap-northeast-2 \
#   --custom-permissions-boundary rqa-boundary \
#   --cloudformation-execution-policies arn:aws:iam::$ACCOUNT:policy/rqa-deploy-policy

# 3) 계정별 context (커밋 안 함)
CTX="-c account=$ACCOUNT -c allowed_accounts=$ACCOUNT -c env=dev -c phase=1"
```

이미지 자산(파싱·FastAPI·Runtime)은 arm64다. 1차 수동 배포는 WSL `docker buildx`(QEMU, 느림)로 빌드된다. 2차는 Actions `ubuntu-24.04-arm` runner(원문). 12/7 아침에 빌드 시간·이미지 크기를 잰다.

### 6.2 배포 순서

```bash
cdk synth $CTX                                   # 먼저 synth (계정 검사·IAM 와일드카드 테스트)
for s in RqaSecurity RqaNetwork RqaData RqaAgent RqaIngest RqaWeb; do
  /usr/bin/time -f "$s %e s" cdk deploy $s $CTX --require-approval never   # 스택별 시간 기록(12/9)
done
# 2차: RqaObservability 추가, -c phase=2
# 한 번에: cdk deploy --all $CTX --concurrency 2  (12/9 시험 항목)
```

- Data 배포 중 `AuroraDdl`이 Aurora를 깨운다(0 ACU → 수십 초). 실패하면 Data만 다시.
- 배포 뒤 확인(S0 증거, 01 문서): Haiku·Titan V2 각 1회 호출, KB 생성됨, CloudFront로 POST·SSE 1회 왕복.
- 모델 첫 호출(Marketplace 구독·Anthropic FTU)은 Admin이 콘솔·CLI로 한 번씩(권한-R4). 서비스 역할엔 `aws-marketplace:*`를 주지 않는다.

### 6.3 삭제 순서 (역순)

```bash
# 2차에만: Scheduler 먼저 끄기 → cdk destroy RqaObservability
for s in RqaWeb RqaIngest RqaAgent RqaData RqaNetwork RqaSecurity; do
  cdk destroy $s $CTX --force
done
# 남는 것 정리 (원문 표)
#  - KB 데이터 소스(RETAIN) → 콘솔/CLI로 KB·데이터 소스 삭제 확인
#  - ECR 부트스트랩 저장소의 자산 이미지, CloudTrail 버킷, Runtime이 스스로 만든 로그 그룹
#  - Secrets 삭제 예약(같은 이름 재배포가 막히면: aws secretsmanager delete-secret --force-delete-without-recovery)
#  - KMS 키는 삭제 예약(7~30일)
aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=rqa --query 'length(ResourceTagMappingList)'   # 0이면 끝
```

### 6.4 removal policy (dev = `profile=dev`)

| 리소스 | dev | 이유 |
|---|---|---|
| S3 버킷(data·web·CloudTrail) | DESTROY + `auto_delete_objects=True` | 원문 |
| Aurora | DESTROY (또는 의도한 스냅샷 1개) | 원문 |
| DynamoDB | DESTROY | 제안(원문 dev 기본값) |
| KMS 키 | DESTROY(=삭제 예약, 최소 대기 7일) | 제안 |
| Secrets | DESTROY(복구 대기 7일, 제안) | 재배포 막힘 주의 |
| **KB 데이터 소스** | **RETAIN** | Aurora가 먼저 없어지면 KB 삭제가 `DELETE_UNSUCCESSFUL`(원문) |
| 로그 그룹 | CDK가 직접 생성, 14일, DESTROY | 원문 |
| ECR 자산 | CDK 밖 — 수동 | 원문 |

---

## 7. production으로 넓힐 때 바꾸는 값 (`profile=prodlike`, 제안)

원문 범위는 dev 하나이고 운영 배포는 아니다(운영-R18). 아래는 "서버리스 구조를 나중에 production으로 넓힐 수 있게"(브리프) context 값 하나로 켜는 목록이다. 값은 모두 제안.

| 영역 | dev(지금) | prodlike | context 키 |
|---|---|---|---|
| 환경 분리 | 계정 1개, `env=dev` | **환경마다 계정 분리**(이름 규칙은 그대로, `allowed_accounts`에 그 계정만) | `account`·`env`·`allowed_accounts` |
| 삭제 보호 | DESTROY | S3·DynamoDB·Aurora·KMS·Secrets RETAIN, Aurora `deletion_protection=True`, 스택 종료 보호 | `profile` |
| 백업 | Aurora 1일, PITR 끔, S3 이전 버전 7일 | Aurora 7~35일, DynamoDB PITR 켬, S3 이전 버전 30일, AWS Backup 계획(선택) | `aurora_backup_days`·`ddb_pitr`·`s3_noncurrent_days` |
| 용량 | Aurora 0 ACU 일시정지 | 최소 0.5 ACU(첫 응답 지연 제거), 리더 1개(다른 AZ) | `aurora_min_acu`·`aurora_readers` |
| 알람 | 없음(1차) / Observability(2차) | Observability 필수, 알람 → 운영 SNS → 이메일·온콜 | `layers+=obs`·`alarm_email` |
| WAF | 없음(웹-R2) | CloudFront WAF(관리형 규칙 + 속도 제한) | `waf=on` |
| 권한 경계 | 1차 기본 부트스트랩 | 경계 부트스트랩 필수, cdk-nag 경고 → 오류 | `boundary_bootstrap`·`nag_level` |
| 비밀 교체 | 수동 | Aurora 사용자 시크릿 회전 Lambda(30일), CI 클라이언트 재발급 절차 | `secret_rotation_days` |
| 인증 | MFA 권장 | MFA 필수, 고급 보안(위험 기반) 검토 | `cognito_mfa=required` |
| 한도 | 웹 예약 동시성 10, Map 5 | 부하 시험으로 정함. Bedrock TPM·Textract TPS 상향 요청 | `web_reserved_concurrency`·`map_concurrency` |
| 로그 보존 | 14일 | 90일 이상, CloudTrail 데이터 이벤트(S3 rqa-data) 켬 | `log_retention_days`·`trail_data_events` |
| 관찰 | 기본 로그 | Transaction Search·Evaluations 온라인 표본 | `features+=obs_online` |
| 배포 | 수동(WSL) | GitHub Actions OIDC + 승인 환경만 | `oidc_ci` |
| 네트워크 | VPC 밖 실행 | 규정상 필요할 때만 인터페이스 엔드포인트·Runtime VPC 모드(원문 "3티어가 다시 필요해지는 경우") | `vpc_mode` |

---

## 8. 리허설에서 확인할 것 (IaC 관련)

| 날 | 확인 | 안 되면 |
|---|---|---|
| 12/7 | 기본 부트스트랩·스택 6개 배포 시간(스택별) | 실패 스택만 다시, 20분 넘으면 빼는 순서 |
| 12/7 | `AuroraDdl` → KB 생성 순서, KB 필드 매핑 속성 | KB만 콘솔로 만들고 ID를 context로(임시) |
| 12/7 | KB 숫자 필터 + HYBRID 동시 동작(Retrieve 1회) | 필터를 도구 후처리로 |
| 12/7 | CloudFront → Function URL POST(`x-amz-content-sha256`)·SSE ping, 두 권한 중 하나 빼면 403 | 오리진 요청 정책 바꿔 보기(웹-R3) |
| 12/7 | Runtime JWT 인바운드 + Authorization 헤더 허용 속성, 유휴 900초 반영 | 그 부분만 AgentCore CLI |
| 12/7 | 파싱 이미지 RIE 스모크·크기·콜드 스타트 | API XML + pdfplumber만 |
| 12/8 | [2차] Gateway·Policy·Memory CDK 지원(SA #4), Cedar 태그 비교 | CLI, Pre-token Lambda |
| 12/9 | 전체 삭제 → 재배포 시간, `--concurrency`, 태그 조회 0 | 남은 것 표대로 수동 정리 |
| 12/9 | [2차] Harness `CfnHarness` 1회 배포 | Harness 제외(수집-R3) |
| 현장 | 해커톤 계정 `allowed_accounts`·커스텀 부트스트랩·OIDC(SA #13) | 기본 부트스트랩 + 노트북 배포 |
