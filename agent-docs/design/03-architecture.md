# 03 아키텍처·기술 스택·리포 구조

> 목적: rqa의 전체 구성·데이터 흐름, 기술 스택, 리포 폴더, 이름·설정 규칙, 공통 패키지 `rqa_common`, 오류·로그 규약을 한 곳에 정해 모든 작업 단위가 같은 바닥에서 시작하게 한다.
>
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 전체 구성·데이터 흐름, 구성 요소와 CDK 스택 대응, 기술 스택(추천)·확정 절차·버전 고정, 리포 폴더 정본 트리, 이름·태그·설정 주입, `rqa_common` 모듈 책임, 오류 코드 8종·로그 필드, 언어·도구·테스트 폴더 규칙·`make` 대상, 인증 사슬·신뢰 경계 요약, 받은 `CLAUDE.md` 초안과 `AGENTS.md` 대조 | 요구사항·범위(→ `01-requirements.md`) · 판정 통합(→ `02-resolutions.md`) · S3·레지스트리·Aurora·KB 필드와 ID(→ `04-data-model.md`) · JSON 계약·API·도구 인자(→ `05-contracts.md`) · 기능 로직(→ `06-collect-dates.md`~`12-eval.md`) · CDK 리소스 속성·context 키·IAM·배포·비용(→ `13-infra-security-ops.md`) · 작업 순서(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) |

근거: 받은 02 §1~§6 · 받은 05 §0~§5 · 받은 01 §3 · 받은 12 #6·#7·#9·#12~#16 · 받은 13 §1·§2·§4·§5 · 받은 판단 목록 0절·B13·B15 · 받은 P00·P01 · 받은 03 §0·§1·§5 · 받은 09 §0·§6~§8·§11~§13 · 받은 10 §0·§4~§6 · 받은 11 §8·§9-1 · 받은 브리프(`_brief.md`) §1·§4 · `AGENTS.md` 2·2.1·4·5·7절 · `CONTRIBUTING.md` 7절 · `docs/inputs/README.md` 2절 · D-015~D-018

## 0. 한눈에

| 항목 | 기준선 |
| --- | --- |
| 구조 | 서울(`ap-northeast-2`) 서버리스. 리랭크만 도쿄(`ap-northeast-1`) [2차 Q11]. CDK(Python) 앱 1개 · 스택 7개(+선택 `RqaAccess`) |
| 흐름 | 수집 SF `rqa-collect` → 날짜·결과 행 → 적재 SF `rqa-ingest`(Map A 파싱 → Glue `rqa-load` → KB 수집) → AgentCore Runtime(Strands) → FastAPI·SPA → 평가 |
| 저장소 | S3 `rqa-data-{account}` · DynamoDB `rqa-registry` · Aurora `rqa-aurora`(Data API만) · Bedrock KB 메인 |
| 스택(추천) | Python 3.12(`common/`·`glue/`·`kg/`는 3.9 문법) · `uv` · `ruff` · `pytest` · CDK(Python) · Strands + AgentCore · Claude 5.5 글로벌 추론 프로파일 · Titan V2 |
| 코드 위치 | 정본 폴더 이름 고정(3절). 공통 코드는 `common/rqa_common` 하나 |
| 규약 | 하드코딩 금지 · 오류 코드 8종 · 0건은 오류 아님 · 요청 1건 = JSON 로그 한 줄 |
| 확정 | 스택 전용 파일은 P00 intent에서 만든다(`AGENTS.md` 2절). 그 전에는 이 문서가 추천안 |
| 순서 | [1차] P00~P08 → [2차] Q01~Q19 → [3차] R01~R18. 1차·2차는 만드는 순서이고 최종 상태는 2차 |

## 1. 전체 구성과 데이터 흐름

근거: 받은 브리프 §1·§3 · 받은 05 §0·§3·§4 · 받은 03 §0 · 받은 09 §0 · 받은 10 §0.

### 1.1 그림

```mermaid
flowchart TB
  IN["입력: config/s1_sample.csv · 규제 사이트 · 국가법령 Open API · 사람 manual_put.py"]
  USER["브라우저"]
  EVAL["eval/ 평가 스크립트 (사람이 로컬 실행)"]
  subgraph INGEST["RqaIngest (실행)"]
    SFC["Step Functions rqa-collect"]
    LC["Lambda rqa-collect-targets · discover · download · finalize"]
    SFI["Step Functions rqa-ingest"]
    LP["Lambda rqa-manifest-lambda · rqa-parse-lambda (Map A)"]
    GL["Glue Python Shell rqa-load"]
  end
  subgraph DATA["RqaData (저장소)"]
    S3["S3 rqa-data-{account}"]
    DDB["DynamoDB rqa-registry"]
    AUR["Aurora rqa-aurora: meta · kg · review · app · bedrock_integration"]
    KB["Bedrock KB 메인"]
  end
  subgraph AGENT["RqaAgent"]
    COG["Cognito rqa-users"]
    RT["AgentCore Runtime rqa-qa-runtime (Strands)"]
    GW["2차: Gateway rqa-gw + Lambda rqa-tools-search · rqa-tools-graph"]
    RR["2차: 도쿄 Cohere Rerank 3.5"]
  end
  subgraph WEB["RqaWeb"]
    CF["CloudFront"]
    SPA["S3 rqa-web-{account} (SPA)"]
    API["Lambda rqa-web-api (FastAPI, Function URL)"]
  end
  IN --> SFC --> LC
  LC -->|"raw/ · manifests/"| S3
  LC -->|"VER · LATEST · RES · RUN"| DDB
  SFC -->|"StartExecution.sync"| SFI
  SFI --> LP
  LP -->|"parsed/ · staging/"| S3
  SFI --> GL
  GL -->|"meta.clause · kg · review.item"| AUR
  GL -->|"curated/kb/ · kg/presence.json"| S3
  GL -->|"판 확정"| DDB
  SFI -->|"StartIngestionJob"| KB
  S3 -->|"curated/kb/"| KB
  KB -->|"벡터"| AUR
  USER -->|"로그인"| COG
  USER --> CF
  CF --> SPA
  CF -->|"/api/* (OAC)"| API
  API -->|"결과 CSV"| DDB
  API -->|"조항 원문"| AUR
  API -->|"Bearer 액세스 토큰, SSE"| RT
  RT -->|"1차: Retrieve HYBRID"| KB
  RT -->|"query_log (1차는 조회도)"| AUR
  RT -.->|"2차: MCP"| GW
  GW -.-> KB
  GW -.-> AUR
  GW -.-> RR
  EVAL -->|"1차: agent/ 코드 로컬 실행 · 2차: Runtime 호출"| RT
  EVAL -->|"app.eval_run · app.eval_item"| AUR
```

```text
입력(config/s1_sample.csv · 규제 사이트 · 국가법령 Open API · 사람 manual_put.py)
  → [RqaIngest] SF rqa-collect → Lambda rqa-collect-targets · discover · download · finalize
       → S3 raw/ · manifests/ , DynamoDB VER · LATEST · RES · RUN (날짜·결과 행 포함)
  → (StartExecution.sync) SF rqa-ingest → Lambda rqa-manifest-lambda → Map A rqa-parse-lambda → S3 parsed/ · staging/
       → Glue rqa-load → Aurora meta.clause · kg · review.item , S3 curated/kb/ · kg/presence.json , DynamoDB 판 확정
       → StartIngestionJob → Bedrock KB 메인(S3 curated/kb/ 를 읽어 Aurora bedrock_integration 에 벡터)
브라우저 → Cognito rqa-users (로그인)
브라우저 → [RqaWeb] CloudFront → S3 rqa-web-{account} (SPA)
                             → /api/* (OAC) → Lambda rqa-web-api (FastAPI, Function URL)
                                  → DynamoDB(결과 CSV) · Aurora(조항 원문)
                                  → (Bearer 액세스 토큰, SSE) [RqaAgent] AgentCore Runtime rqa-qa-runtime (Strands)
                                       1차: 프로세스 안 도구 → KB Retrieve HYBRID · Aurora 조회, query_log 기록
                                       2차: Gateway rqa-gw (MCP) → Lambda rqa-tools-search · rqa-tools-graph → KB · Aurora · 도쿄 Cohere Rerank 3.5
eval/ 평가 스크립트(사람이 로컬 실행) → 1차 agent/ 코드 로컬 실행 · 2차 Runtime 호출 → Aurora app.eval_run · app.eval_item
```

### 1.2 구성 요소

| 요소 | AWS 서비스 · 리소스 이름 | CDK 스택 | 순서 | 기준선 문서 |
| --- | --- | --- | --- | --- |
| 보안 기반 | CloudTrail 관리 이벤트 트레일(버킷 SSE-S3, 받은 12 #14) · IAM Access Analyzer · 권한 경계 정책 `rqa-boundary`([2차] Q17 — 받은 12 #15, 10절 OQ-3) | `RqaSecurity` | [1차] P01 | `13-infra-security-ops.md` |
| CI/CD 신뢰 | GitHub OIDC 공급자 + 역할 `rqa-ci-github`·`rqa-cd-github` · 정책 `rqa-deploy-policy` · 경계 부트스트랩(받은 12 #15) | `RqaSecurity` | [2차] Q17 | `13-infra-security-ops.md` |
| 네트워크 | Aurora 전용 VPC: 격리 서브넷 2개 · S3 게이트웨이 엔드포인트 · `sg-aurora`. NAT 0 · IGW 0 · 인터페이스 엔드포인트 0 | `RqaNetwork` | [1차] P01 | `13-infra-security-ops.md` |
| 저장소 | KMS `alias/rqa-data` · S3 `rqa-data-{account}` · DynamoDB `rqa-registry` · Aurora PostgreSQL Serverless v2 `rqa-aurora`(Data API, 최소 0 ACU) · Secrets `rqa/aurora-kb`·`-etl`·`-app`·`-logwriter`·`-readonly`·`rqa/law-api` · 커스텀 리소스 `AuroraDdl` · SSM `/rqa/infra/*`(제안) | `RqaData` | [1차] P01 | `04-data-model.md` |
| 벡터 검색 | Bedrock KB 메인(역할 `rqa-kb-main`): Aurora pgvector, Titan V2 1024차원, 청킹 NONE, 데이터 소스 `curated/kb/`(RETAIN) | `RqaData` | [1차] P05 | `07-parse-ingest-kb.md` |
| 수집 | Step Functions `rqa-collect` + Lambda `rqa-collect-targets`·`rqa-collect-discover`·`rqa-collect-download`·`rqa-collect-finalize`(Python zip, ARM64) | `RqaIngest` | [1차] P02 · 날짜·결과 행 P03 | `06-collect-dates.md` |
| 수집 보강 | Playwright 컨테이너 Lambda `rqa-collect-browser`(제안) · EventBridge Scheduler `rqa-collect-daily`(기본 꺼짐) · Harness `rqa-collect-harness`(제안, 리소스는 `RqaAgent`) | `RqaIngest` | [2차] Q03 · Q04 · Q05 | `06-collect-dates.md` |
| 파싱·적재 | Step Functions `rqa-ingest` + Lambda `rqa-manifest-lambda`·`rqa-parse-lambda`(컨테이너) + Glue Python Shell `rqa-load`. 마무리는 SF SDK 통합(전용 Lambda 없음, 받은 12 #7) | `RqaIngest` | [1차] 파싱 코드 P04 · 스택·적재 P05 | `07-parse-ingest-kb.md` · `08-graph.md` |
| 적재 보강 | Textract(SF 서비스 통합) · Map B `rqa-compare-lambda` · Glue `rqa-glue-kg-propose`·`rqa-glue-abox-load`·`rqa-glue-curated-build` · SNS `rqa-revision` · 건수 게이트(받은 12 #6) | `RqaIngest` | [2차] Q06 · Q08 · Q09 | `07-parse-ingest-kb.md` |
| 인증 | Cognito User Pool `rqa-users`(제안) · 앱 클라이언트 `rqa-spa`(제안) · 그룹 `user`·`reviewer`·`admin`·`dev`. 2차: `rqa-ci-m2m`·`rqa-devtools`(제안), Pre-token Lambda(조건부) | `RqaAgent` | [1차] P06 · [2차] Q13·Q17(추정) | `11-web.md` · `13-infra-security-ops.md` |
| 에이전트 | AgentCore Runtime `rqa-qa-runtime`(제안, 컨테이너 ARM64) + SSM `/rqa/models/{query,router,evaluate,compose,grader}` | `RqaAgent` | [1차] P06 → Graph 6노드 [2차] Q12 | `09-retrieval-agent.md` |
| 도구 계층 | AgentCore Gateway `rqa-gw`(제안) + Policy(Cedar) + 도구 Lambda `rqa-tools-search`·`rqa-tools-graph` · 도쿄 Rerank | `RqaAgent` | [2차] Q13 · 리랭크 Q11 | `09-retrieval-agent.md` |
| 안전·기억 | Guardrails `rqa-input-guard`·`rqa-output-guard`(제안 이름)·`rqa-ingest-guard` · Memory · Prompt Management | `RqaAgent` | [2차] Q14(Prompt Management 배정은 `14-delivery-plan.md`) | `09-retrieval-agent.md` |
| 웹 | CloudFront + S3 `rqa-web-{account}`(OAC) + Lambda `rqa-web-api`(FastAPI 컨테이너, LWA, Function URL `RESPONSE_STREAM`). WAF 없음 | `RqaWeb` | [1차] P07 → 화면 [2차] Q15 · Q19 | `11-web.md` |
| 평가 | `eval/` 스크립트(사람이 로컬 실행) → Aurora `app.eval_run`·`app.eval_item`, S3 `eval/` | 스택 없음 | [1차] P08 → [2차] Q16 · Q17 | `12-eval.md` |
| 관찰 | 1차: CloudWatch 기본 로그 14일 + EMF. 2차: 대시보드·알람·SNS `rqa-ops` | `RqaObservability` | [2차] Q18 | `13-infra-security-ops.md` |
| 선택·이후 | `RqaAccess`(EIC Endpoint + 접속용 EC2) · S3 Vectors `rqa-kb-compare` · S3 Tables `crawl_history`·`parse_snapshot` | `RqaAccess` · `RqaData` | 선택 · [3차] R07 · R03 | `13-infra-security-ops.md` |

- 배포 순서 `RqaSecurity → RqaNetwork → RqaData → RqaAgent → RqaIngest → RqaWeb → RqaObservability`, 삭제는 역순. 1차는 Observability를 뺀 6개, Budgets는 스택 밖(콘솔) — 받은 05 §0.
- 스택 사이 값은 CDK props로만 넘긴다. Observability·Security는 이름 규칙 ARN·SSM `/rqa/infra/*`로만 참조. 앞 스택 값의 이름은 바꾸지 않는다 — 받은 05 §4.
- CDK `phase` context는 P01~P08 동안 `1`, Q 항목을 시작하면 `2` — 받은 13 §4. 기능 스위치(받은 05 §2.2)는 `13-infra-security-ops.md`.
- 2차에 구조가 바뀌는 곳은 하나: 도구가 Runtime 안 함수에서 Gateway 뒤 Lambda 2개로 옮겨 간다(같은 `impl.py`, Q13). 나머지는 덧붙이기.

1차 임시 예외와 2차 해소(받은 13 §4 · 받은 12 #6·#12~#15 · 받은 판단 목록 B4~B7). 바꿀 때 계약은 덧붙이기만 한다.

| 1차 임시 예외 | 2차 형태 | 해소 작업 |
| --- | --- | --- |
| 건수 게이트 없음, KB 적재 후 스모크만(받은 12 #6) | 10% 감소 시 KB 수집 보류 | [2차] Q09 |
| 역할 판정 = FastAPI가 `cognito:groups` 직접 확인(받은 12 #12) | Pre-token Lambda `rqa_role`(Cedar를 쓰는 때부터) | [2차] Q13 |
| Runtime이 Aurora 시크릿 2개(`logwriter`·`readonly`)와 `bedrock:Retrieve`를 가짐(받은 12 #13) | 도구 Lambda 2개로 옮기며 해소 | [2차] Q13 |
| CloudTrail 버킷 SSE-S3, KMS 키는 `RqaData`(받은 12 #14) | production에서 키를 `RqaSecurity`로(받은 05 §3.1) | `13-infra-security-ops.md`에서 정함 |
| 기본 부트스트랩, 권한 경계 없음(받은 12 #15) | 경계 부트스트랩(`rqa-boundary`·`rqa-deploy-policy`) | [2차] Q17 (OQ-3 참고) |

## 2. 기술 스택

### 2.1 스택 표 (추천)

근거: 받은 02 §3 · 받은 05 §1 · 받은 07 §1·§7·§12 · 받은 08 §0 · 받은 09 §6~§8·§15 · 받은 10 §5·§6 · 받은 12 #9·#16·#20 · `AGENTS.md` 2.1.

| 영역 | 선택 | 표시 |
| --- | --- | --- |
| 언어(백엔드) | Python **3.12** — Lambda·Runtime·웹 API·CDK | (제안) |
| 3.9 문법 폴더 | `common/`·`glue/`·`kg/` — Glue Python Shell 지원 버전이 3.9로 알려져 있어서(받은 판단 목록 B13). 규칙은 표 아래 | (제안) · (확인 필요) |
| 패키지 관리 | `uv` 작업 공간(루트 `pyproject.toml` + 멤버 `common`·`infra/cdk`·`web/api`…), `uv.lock` 커밋. Lambda·Glue 산출물은 `uv build`로 만든 `rqa_common` 휠 | (제안) |
| lint·format | `ruff check` + `ruff format`(줄 길이 100). `common/`·`glue/`·`kg/`는 `target-version = "py39"`, 나머지 `py312`. SPA는 `eslint` + `prettier` | (제안) |
| 타입 | `mypy --strict`는 `common/`만. 나머지는 권장 | (제안) |
| 테스트 | `pytest`. 마커 `unit`(기본) · `golden` · `live`(수동, 기본 제외) · `aws`(실AWS, 기본 제외). AWS 흉내는 `moto` 또는 `rqa_common.adapters.fake`. SPA는 vitest | |
| 계약 | JSON Schema(draft 2020-12, 제안) `contracts/*.schema.json` + `jsonschema` 검사 + Pydantic 모델 `rqa_common.schemas`(받은 12 #9) | |
| IaC | AWS CDK(Python) 앱 1개 `infra/cdk/`: `aws-cdk-lib`·`constructs`, cdk-nag [2차 Q17], AgentCore L2 alpha 패키지 | 패키지 이름 (배포 때 문서 확인) |
| 실행 | Step Functions + Lambda(Python zip 또는 컨테이너, ARM64) + Glue Python Shell(Data API만, Glue Connection 없음) | |
| 에이전트 | Strands(`strands-agents`) + Bedrock AgentCore Runtime(`BedrockAgentCoreApp`, 컨테이너 ARM64) [1차 P06] → Strands Graph 6노드 [2차 Q12] · Gateway(MCP) + Policy(Cedar) [2차 Q13] · Guardrails·Memory [2차 Q14] | 버전 고정은 2.3절 |
| 모델 | Claude 5.5 Haiku·Sonnet·Opus(글로벌 추론 프로파일). 노드 시작값: `query`·`router` Haiku, `compose` Sonnet, `grader` Opus, `evaluate` Haiku [2차]. ID는 코드에 없고 SSM `/rqa/models/{node}`(기본값 `config/models.yaml`) | 프로파일 ID (확인 필요) |
| 임베딩·검색 | Titan Text Embeddings V2 1024차원 · Bedrock KB + Aurora pgvector · HYBRID · 청킹 NONE | |
| 리랭크 | 도쿄 Cohere Rerank 3.5(`bedrock-agent-runtime:Rerank`, `region_name="ap-northeast-1"`) [2차 Q11] | |
| LLM 접근 | 1차는 `provider = bedrock`만(Strands `BedrockModel`). 2차에 LiteLLM 계층 + 모델 allowlist | (제안) |
| 그래프 | Aurora `kg.node`·`kg.edge` + 재귀 CTE로 직접 구현. Neptune·KB GraphRAG·OWL 안 씀 | 받은 문서 기준 (확인) |
| 파싱 | 법령·행정규칙 API XML · eCFR XML · kordoc(HWP5·HWPX·PDF, Node 필요) · pdfplumber · `html` 어댑터(받은 12 #20) · Textract [2차 Q06] | |
| MCP | MCP Python SDK(`mcp`) 버전 고정. 2.x면 `from mcp.server.mcpserver import MCPServer` — 받은 문서의 "FastMCP"는 이 클래스를 뜻한다(받은 12 #16) | 받은 문서 기준 (확인) |
| 웹 API | FastAPI(prefix `/api`) 컨테이너 + Lambda Web Adapter(LWA) + Function URL `RESPONSE_STREAM` | |
| SPA | Vite + React + TypeScript · TanStack Query · React Router · Amplify Auth(추천) · 마크다운(HTML 끔) + DOMPurify(표만) · `json-schema-to-typescript`(제안) | |
| Node | **24.22.2 고정**(`.nvmrc`·Dockerfile `node:X.Y.Z`·CI `node-version-file`), 하한 24.22.1, npm 12.2.1 이상, 떠다니는 태그 금지, 설치 스크립트 의존성은 `allowScripts`에 사람 승인. 쓰는 곳: SPA 빌드 · CDK CLI · 파싱 컨테이너(kordoc) · Markdown 검사 | 받은 문서와 다름(아래 표) |
| 관찰 | CloudWatch Logs 14일 + EMF 지표(네임스페이스 `RQA`, 제안) · trace는 OTEL(있으면) | |
| 로컬 | docker compose · `llm-proxy` · 어댑터 `anthropic_api`·`subscription`·`pgvector`·`minio` [3차 R17] | |

3.9 문법 규칙(`common/`·`glue/`·`kg/`, 제안):

- 모든 파일 첫 줄 `from __future__ import annotations`.
- `match` 금지, 런타임 `X | Y` 타입 검사 금지.

### 2.2 확정 절차

이 기준선의 스택 = 받은 설계의 제안(받은 02 §3 등) + 받은 13의 답이다. 확정은 `AGENTS.md` 2절대로 P00 intent의 설계 단계에서 사람이 게이트로 한다. 그 전에는 스택 전용 파일을 만들지 않는다. P00에서 함께 만드는 것: 매니페스트·빌드 설정(루트 `pyproject.toml`·`uv.lock`·`Makefile`·ruff·pytest 설정) · CI 빌드·테스트 잡(기존 `ci.yml`의 `policy`·`pr-rules`는 그대로, `CONTRIBUTING.md` 7절) · Dependabot 앱 생태계(D-008) · `.gitignore` 보강 · `.env.example`. P00에서 값이 다르게 정해지면 같은 PR에서 이 문서를 고친다(D-018).

### 2.3 버전 고정과 확인 시점

| 대상 | 고정 방법 | 확인 시점 | 근거 |
| --- | --- | --- | --- |
| Python 3.12 | `pyproject.toml`, Lambda 런타임·컨테이너 베이스 | P00 | 받은 02 §3 |
| Glue Python Shell의 Python 버전 | 3.9 문법으로 써 두고 실제 버전 확인 | P05 배포 | 받은 02 §3 · 받은 판단 목록 C3 |
| `strands-agents==1.x.y` | `uv.lock` | P06 | 받은 02 §3 · 받은 09 §8 |
| `mcp` | 고정. 2.x면 `MCPServer` | P06(고정) · 사용은 Q13·R17 | 받은 12 #16 |
| kordoc · pdfplumber · amazon-textract-textractor | `ingest/parse/requirements.lock`·`package-lock.json`. 값이 `parser_version`에 들어간다 | P04 · textractor는 Q06 | 받은 02 §3 · 받은 07 §7 |
| AWS CDK CLI | 버전 고정 | P01 | 받은 02 §3 · 받은 05 §6.1 |
| AgentCore L2 alpha 패키지 | 이름·버전 (배포 때 문서 확인) | P06 | 받은 05 §1 |
| Node 24.22.2 · npm 12.2.1 이상 | `.nvmrc`·Dockerfile·CI | P00(CI) · P04(파싱 이미지) · P07(SPA) | `AGENTS.md` 2.1 |
| 모델 ID(글로벌 추론 프로파일) | `config/models.yaml` + SSM. 콘솔에서 확인한 값만 | P06 배포 전 | 받은 09 §7 |
| GitHub Action | 전체 커밋 SHA | P00 | `CONTRIBUTING.md` 7절 |

### 2.4 쓰지 않는 것

NAT Gateway·IGW·인터페이스 엔드포인트 · OpenSearch · Neptune · Aurora DSQL · ECS/Fargate · ALB · WAF(dev에서는 안 씀, `prodlike`에서 켬 — 받은 05 §7) · BDA · LibreOffice · PyMuPDF(AGPL) · HWPX XML 직접 파싱 · 장기 액세스 키(IAM 사용자) — 받은 02 §6.

## 3. 리포 폴더 정본 트리

근거: 받은 02 §1 · 받은 01 §3 · 받은 13 §5 · `docs/inputs/README.md` 2절. 받은 트리의 폴더 이름은 그대로이고 계약이다(이름을 바꾸지 않는다). `[ ]` 안은 내용을 처음 채우는 작업이고, 빈 골격(README 한 줄 또는 `.gitkeep`)은 모두 P00이 만든다(받은 P00).

```text
aidlc_workshop/                  # 받은 문서의 rqa/ 자리(D-015)
├─ common/                       # 패키지 rqa_common(5절) [P00 골격·ids·s3keys·schemas → P03 dates·collect_result → P06 실사용]
│  ├─ pyproject.toml
│  └─ rqa_common/                # envelope · errors · aurora · models · logging · codes · ports.py · adapters/
│                                # + ids · s3keys · enums · schemas · config(제안) · dates · collect_result(받은 06)
├─ kg/                           # kg_schema.yaml · reg_vocab.yaml · topics.yaml · cite_patterns.yaml + ids.py(받은 08 §1) · tbox.py
│                                # · graph_sql.py · presence.json(적재가 만듦) · tests/ [1차 최소 P05 → 2차 채움 Q10]
├─ tools/
│  ├─ search/                    # impl.py + handler.py(Lambda) + mcp.py [1차 impl.py P06 → 2차 Q11 · handler·mcp Q13]
│  ├─ graph/                     # 같은 구조 [1차 revision_chain만 P06 → 2차 Q13]
│  └─ gateway_tools.json         # 도구 스키마·설명문 정본 [1차 3종 P06 → 2차 10종 Q13]
├─ agent/                        # Strands: graph.py · nodes/ · prompts/ [1차 에이전트 1개 P06 → 2차 Graph 6노드 Q12 · Q14]
├─ ingest/
│  ├─ collect/                   # 수집 Lambda 4개 + manual_put.py [P02 → Q02 · Q03 · Q04 · Q05]
│  ├─ manifest/                  # 매니페스트 검사 Lambda [P05, 받은 07 §8-2]
│  ├─ parse/                     # 파싱 컨테이너(Dockerfile: Python + Node + kordoc) [P04 → Q06 · Q07]
│  ├─ compare/                   # Map B [2차 Q08]
│  └─ sfn/                       # 상태 머신 정의(ASL JSON 또는 CDK 코드가 읽는 파일)(제안) [P02 수집 · P05 적재]
├─ glue/                         # load.py(1차 진입점) · abox_load.py · curated_build.py · kg_propose.py(2차) [P05 → Q08]
├─ web/
│  ├─ api/                       # FastAPI(prefix /api), Dockerfile(LWA) [P07 → Q15 · Q19]
│  └─ spa/                       # Vite + React + TypeScript [1차 채팅·CSV P07 → 2차 화면 Q15 · Q19]
├─ contracts/                    # *.schema.json · tool_outputs/*.schema.json · examples/ [P00, 이후 MINOR 추가만]
├─ config/                       # 있음(D-015): targets_public.csv · s1_sample.csv · targets_notes.md
│                                # + sources.yaml[P02] · clause_rules.yaml[P04] · models.yaml[P06] · thresholds.yaml(제안, 받은 11 §9-1)
│                                # · runtime.{local,hybrid-kb,aws}.yaml [1차 aws / 3차 local·hybrid-kb R17]
├─ infra/cdk/                    # CDK 앱 [P01 Security·Network·Data → P02 Ingest → P05 KB·적재 → P06 Agent → P07 Web → Q18 Observability]
├─ db/migrations/                # {YYYYMMDD}_{NNNN}_{이름}.sql + _rollback.sql [P01에 모든 테이블, 이후 컬럼 추가만]
├─ tests/
│  ├─ unit/                      # AWS 없이(가짜 어댑터·moto). PR CI [P00부터 모든 작업]
│  ├─ golden/                    # parse/ · qa/ · dates/ (정답 + check_gold.py) [1차 qa·dates P08 / 2차 parse CI Q07]
│  └─ live/                      # 실사이트·실AWS, 수동만 [P02부터]
├─ eval/                         # 골든셋 실행기 [P08] · sample_s1.py[P02] · kb_smoke.py[P05] · promptfoo-injection.yaml[2차 Q16]
├─ local/                        # llm-proxy · pipeline(로컬 SF 대체) [3차 R17]
├─ docs/                         # 있음. 사람용: STRUCTURE.md · guide/ · inputs/(받은 설계 묶음, 참고)
├─ agent-docs/                   # 있음. 에이전트용: PROGRESS · DECISIONS · INDEX · design/(이 기준선)
├─ aidlc/                        # 있음. AI-DLC 규칙(spaces/default/memory/)·산출물(spaces/default/intents/)
├─ archive/ · scripts/ · .githooks/ · .github/ · .claude/ · .vscode/    # 있음. 리포 운영·AI-DLC 런타임(공식 그대로)
├─ Makefile · pyproject.toml(작업 공간 루트) · uv.lock · .env.example  # [P00]
└─ compose.yaml · compose.gpu.yaml(이후)                               # [3차 R17]
```

- 공통 코드는 `common/rqa_common` 하나. Lambda·Runtime·Glue마다 사본을 만들지 않는다. 이미지·zip에는 빌드 때 휠로 넣는다.
- `kg/`도 빌드 때 복사한다(CDK 자산).
- 도구 함수 하나 = 진입점 둘(`handler.py` Lambda, `mcp.py`). 1차는 Runtime이 `impl.py`를 직접 import한다.
- 패키지별 테스트는 그 폴더에 둔다: `kg/tests/` · `web/api/tests/` · `web/spa/tests/` · `infra/cdk/tests/`(받은 11 §8 · 받은 05 §1).
- 비공개 데이터·기존 시스템 코드는 넣지 않는다. 수집 원문(`raw/`·`parsed/`·`curated/`)은 S3에만, 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만(받은 13 §2).
- `.gitignore` P00 보강 후보(받은 kickoff `gitignore_draft.txt` 중 리포에 아직 없는 것과 스택 산출물): `*수집 대상*.csv` · `*ref*list*.csv` · 평가 결과 폴더 `eval/out/`(받은 11 §0. 받은 P08의 `eval/results/`와 다르면 설계 문서 우선 — 받은 prompts README §4) · 도구 캐시.
- 2차 워크플로 파일(parse-ci · `cd.yml` · `eval.yml`, 받은 11 §12)은 Q07·Q17에서 `.github/workflows/`에 더한다.

## 4. 이름·태그·설정 주입

근거: 받은 02 §2.1~§2.3 · 받은 05 §2·§4·§5.3 · 받은 판단 목록 B15.

### 4.1 리소스 이름

| 대상 | 규칙 | 예 |
| --- | --- | --- |
| AWS 리소스 | 접두사 `rqa-`, 소문자·하이픈 | `rqa-registry`, `rqa-parse-lambda` |
| 전역 유일 이름(S3) | `rqa-{용도}-{account}` | `rqa-data-{account}`, `rqa-web-{account}` |
| CDK 스택 | `Rqa{이름}` | `RqaData` |
| IAM 역할 | 받은 05 §5 이름 그대로 | `rqa-tool-lambda` |
| 시크릿 | `rqa/{이름}` | `rqa/aurora-etl` |
| SSM | `/rqa/{영역}/{키}` | `/rqa/models/compose`, `/rqa/infra/data_bucket`(제안) |
| 로그 그룹 | 서비스 기본 경로(`/aws/lambda/rqa-*`, `/aws-glue/*`) | |
| CloudWatch 지표 네임스페이스 | `RQA` (제안) | |
| DB 사용자 | `rqa_{역할}` (받은 03 §4) | `rqa_readonly` |
| 환경 변수 | `RQA_` + 대문자 | `RQA_DATA_BUCKET` |

- 이름 규칙은 CDK `rqa_cdk/naming.py` 한 곳, 태그는 `rqa_cdk/tags.py` 한 곳에서 만든다(받은 05 §1).
- 함수 이름과 역할 이름이 같은 것(`rqa-parse-lambda`·`rqa-manifest-lambda`)은 리소스 종류가 달라 충돌하지 않는다(받은 05 §5.3).
- 사람·스크립트가 쓰는 값은 `CfnOutput` + SSM `/rqa/infra/{키}` 두 곳에 낸다(제안, 받은 05 §4).
- 실제 계정 ID·버킷·도메인 값은 리포에 쓰지 않는다. `{account}`는 자리표시이고 예시 계정은 `111111111111`만 쓴다.

태그(모든 리소스, CDK `Tags.of(app)`):

- `project` = `rqa` — 권한 경계·비용 할당·정리 확인의 기준.
- `layer` = `web`·`agent`·`data`·`ingest`·`parse`·`collect`·`eval`·`common`.
- `env` = `dev` 등 (제안).

### 4.2 설정값 주입 (하드코딩 금지)

| 값 | 어디서 | 코드에서 읽는 법 |
| --- | --- | --- |
| 계정·리전·환경·켤 기능 | CDK context(받은 05 §2) | CDK만 |
| 리소스 이름·ARN(버킷·테이블·클러스터·시크릿·KB·Runtime) | CDK가 Lambda·Runtime·Glue 환경 변수(Glue는 작업 인자)로 주입 | `rqa_common.config.settings()` |
| 모델 ID | SSM `/rqa/models/{node}` (기본값 `config/models.yaml`) | `rqa_common.models.get_model(node)` |
| 수집 대상·날짜 패턴·파싱 규칙 | `config/sources.yaml`·`clause_rules.yaml`(Git, 배포 번들) | 각 모듈 로더 |
| 비밀값(법령 API 키·DB 비밀번호·M2M 시크릿) | Secrets Manager | `boto3`로 실행 때 읽음. 환경 변수·로그에 값 금지 |
| 로컬·하이브리드 전환 | `config/runtime.{profile}.yaml` + `RQA_RUNTIME_PROFILE` | `rqa_common.ports.runtime()` |
| 숫자 기준(문턱값) | `config/thresholds.yaml` 한 곳(제안, 받은 11 §9-1) | 각 모듈 로더 |

- 코드에 쓰지 않는 것: 계정 ID · 리전 · ARN · 버킷·테이블·시크릿 이름 · 모델 ID. 리전 문자열은 CDK `Ctx` 기본값 한 곳에만(받은 P01).
- `allowed_accounts` 밖 계정이면 synth 단계에서 실패한다. `cdk.json`에는 계정 값을 두지 않는다(받은 05 §0·§2.1).
- 받은 문서에 (확인 필요)인 AWS 속성 이름은 추측하지 않고 `TODO(확인 필요)` 주석 + 설정값으로 뺀다(받은 02 §6).
- 2차 사유 요약 모델은 새 SSM 키 `/rqa/models/reason`을 덧붙인다(받은 판단 목록 B15, Q01).

### 4.3 환경 변수 (제안, 쓰는 곳만 주입)

| 변수 | 값 | 쓰는 곳 |
| --- | --- | --- |
| `RQA_ENV` | `dev` | 전부 |
| `RQA_REGION` | `ap-northeast-2` | 전부 |
| `RQA_DATA_BUCKET` | `rqa-data-{account}` | 수집·파싱·Glue·웹 |
| `RQA_REGISTRY_TABLE` | `rqa-registry` | 수집·파싱·Glue·웹·도구 |
| `RQA_AURORA_CLUSTER_ARN` | 클러스터 ARN | Glue·웹·Runtime·도구 |
| `RQA_AURORA_SECRET_ARN` | 그 역할의 시크릿 1개 ARN | 위와 같음 |
| `RQA_AURORA_READONLY_SECRET_ARN` | 1차 Runtime만(받은 05 §5.3, 받은 12 #13) | Runtime |
| `RQA_AURORA_DATABASE` | `rqa` (제안: 클러스터 기본 DB 이름) | Aurora 쓰는 곳 |
| `RQA_KB_ID` | KB 메인 ID | Runtime(1차)·도구(2차) |
| `RQA_RUNTIME_ARN` | Runtime ARN | 웹 |
| `RQA_COGNITO_USER_POOL_ID`·`RQA_COGNITO_CLIENT_ID` | | 웹 |
| `RQA_RUNTIME_PROFILE` | `aws` | 전부 |
| `RQA_LOG_LEVEL` | `INFO` | 전부 |

## 5. 공통 패키지 `rqa_common`

근거: 받은 02 §4.1~§4.9(시그니처 전문) · 받은 12 #9 · 받은 04 §0·§8 · 받은 06 §9-1·§10-2. 모듈 이름과 공개 함수는 계약이다(받은 01 §3). 전부 3.9 문법.

| 모듈 | 책임 | 공개 이름 | 순서 | 시그니처 |
| --- | --- | --- | --- | --- |
| `envelope` | 응답 봉투 | `ok` · `err` · `wrap` | [1차] | 받은 02 §4.1 |
| `errors` | 오류 계층 | `RqaError` · `InvalidError` · `NotFoundError` · `UnavailableError` · `ForbiddenError` · `BudgetError` · `ThrottledError` · `QuotaExceededDailyError` · `ConfigError` · `RETRYABLE` · `from_boto` | [1차] | 받은 02 §4.2 |
| `aurora` | Data API 래퍼 | `DataApi`(`query` · `execute` · `batch` · `transaction`) · `to_sql_params` | [1차] | 받은 02 §4.4 |
| `models` | SSM 모델 설정 **전용**(계약 모델이 아님) | `ModelCfg` · `get_model` · `NODES` | [1차] | 받은 02 §4.5 |
| `logging` | JSON 로그·EMF | `get_logger` · `RqaLogger`(`bind` · `event` · `metrics`) · `mask_url` | [1차] | 받은 02 §4.6 |
| `codes` | 조항번호·코드 추출 정규식 | `extract_codes` · `normalize_code` | [1차] | 받은 02 §4.7 |
| `ids` (제안) | ID 헬퍼 | `make_clause_key` · `make_clause_ver_id` · `split_clause_ver_id` · `check_version_id` · `text_sha` · `file_sha` · `safe_name` · `ymd_int` · `CURRENT` | [1차] P00 | 받은 02 §4.8 |
| `s3keys` (제안) | S3 키 빌더 | `raw_key` · `raw_meta_key` · `quarantine_prefix` · `parsed_prefix` · `ocr_key`[2차] · `manifest_key` · `staging_prefix` · `curated_key` · `curated_meta_key` · `PRESENCE_KEY` | [1차] P00 | 받은 02 §4.8 |
| `enums` (제안) | enum 값 정본(str Enum) | `Agency` · `DocStatus` · `VersionBasis` · `WindowState` · `DateBasis` · `CheckNeeded` · `RegistryStatus` · `CollectStatus` · `Kind` · `Trust` · `CannotAnswerReason` · `ErrorCode` · `ReviewKind` · `ResultCode` · `ChangeType` | [1차] P00 | 받은 02 §4.8 |
| `schemas` (제안) | 계약마다 Pydantic 모델 1개(받은 12 #9) | `Manifest` · `BlocksFile` · `ClausesFile` · `Report` · `CollectResultRow` · `SseMeta` · `SseStage` · `SseFinal` · `SseAbort` · `SseError` · `ComposeOutput` · `Envelope` · `SearchClausesResult` · `GetClauseResult` · `RevisionChainResult` | [1차] P00 | 받은 02 §4.8 |
| `config` (제안) | 환경 변수(4.3절) → 타입 있는 값 | `settings` — 누락이면 `ConfigError` | [1차] P00 | 받은 02 §4.8 |
| `ports` | 포트(Protocol) | `LLM` · `VectorSearch` · `Rerank`[2차] · `ObjectStore` · `Registry` · `Sql` · `runtime` | [1차 일부] | 받은 02 §4.9 |
| `adapters/` | 포트 구현 | 아래 표 | [1차 일부] | 받은 02 §4.9 |
| `dates` | 날짜 식별(수집·파싱이 같은 코드) | `identify_dates` · `DateResult` | [1차] P03 | 받은 06 §9-1 |
| `collect_result` (제안) | 결과 CSV(웹 API·평가가 같은 코드) | `rows_for_run` · `to_csv` | [1차] P03 | 받은 06 §10-2 |

동작 규칙(값은 받은 02 §4 그대로):

- `envelope.wrap`: `request_id` 발급 → 실행 → `ok()`. `RqaError` → `err()`, 그 밖 예외 → `err(UNAVAILABLE)`. 원문 예외 메시지는 로그에만 남기고 봉투에 넣지 않는다. `err`의 `retryable=None`이면 `errors.RETRYABLE[code]`.
- `aurora.DataApi`: `formatRecordsAs=JSON`, `:name` 파라미터만, 문자열을 이어 붙인 SQL 금지. `database` 기본 `rqa`, `batch` 묶음 500. `DatabaseResumingException`이면 지수 백오프 최대 3회(약 20초) → `UnavailableError`. 결과 크기 제한(1MB)은 나눠 읽는다(확인 필요). `to_sql_params`는 int·str·bool·None·dict(jsonb)·list(text[])를 바꾼다.
- `models.get_model(node)`: SSM `/rqa/models/{node}`, 30초 캐시. 실패 → 마지막 값 → `config/models.yaml` 기본값 → `ConfigError`. `NODES = ("query", "router", "evaluate", "compose", "grader")`.
- `logging`: `event`는 JSON 한 줄, `metrics`는 EMF 한 줄(네임스페이스 `RQA`), `mask_url`은 `OC=…` 같은 키 쿼리 값을 `***`로 바꾼다.
- `codes`: 질의 처리와 curated-build가 같은 함수를 쓴다. 정규식 원천은 `kg/cite_patterns.yaml`·`config/clause_rules.yaml`이고 코드에 정규식 목록을 따로 두지 않는다(제안).
- `ids`: `check_version_id`는 `^\d{4}-\d{2}-\d{2}(\.r\d+)?$`가 아니면 `InvalidError`. `text_sha`는 `"sha256:"` + hex(정규화 규칙은 `07-parse-ingest-kb.md`), `file_sha`는 hex, `ymd_int`는 `2026-03-01` → `20260301`, `CURRENT = 99991231`. 그래프 노드·간선 ID는 `kg/ids.py`가 정본이고 여기에 사본을 두지 않는다.
- `s3keys`: 결과가 받은 03 §1 경로와 글자까지 같아야 한다. `staging_prefix`의 `kind`는 `parse`·`review`·`change`·`crawl`·`load`. `curated_meta_key`의 사이드카 이름은 (확인 필요, 받은 03 §1). `PRESENCE_KEY = "kg/presence.json"`.
- `schemas`·`enums`: `contracts/*.schema.json`과 같음을 테스트로 확인한다. enum 값 목록은 `enums`가 정본이고 스키마 생성 스크립트 `contracts/gen.py`(제안)가 같은 목록을 쓴다(받은 04 §0).

| 어댑터 | 포트 | 순서 |
| --- | --- | --- |
| `adapters/bedrock.py` | `LLM`(Converse, LiteLLM 경유 가능) | [1차] |
| `adapters/bedrock_kb.py` | `VectorSearch`(Retrieve, HYBRID, 필터) | [1차] |
| `adapters/s3.py` | `ObjectStore` | [1차] |
| `adapters/dynamodb.py` (제안) | `Registry` | [1차] |
| `adapters/aurora_sql.py` (제안: `aurora.DataApi` 감싸기) | `Sql` | [1차] |
| `adapters/fake.py` (제안) | 전부(메모리 안) | [1차] 테스트용 |
| `adapters/rerank_bedrock.py` (제안 이름) | `Rerank`(도쿄) | [2차] Q11 |
| `adapters/anthropic_api.py`·`subscription.py`·`pgvector.py`·`minio.py` | 로컬·이후 | [3차] R17 |

## 6. 오류 코드와 로그 규약

### 6.1 오류 코드 8종

근거: 받은 02 §4.3 · 받은 04 §8. 코드 이름·개수는 계약이다.

| 코드 | 뜻 | retryable | HTTP(FastAPI) | 힌트 예 | SSE `error.code` |
| --- | --- | --- | --- | --- | --- |
| `INVALID` | 인자·입력 형식 틀림, 한도 초과(top_k > 10 등) | false | 400 | "top_k는 10 이하" | 같음 |
| `NOT_FOUND` | ID·문서 없음 | false | 404 | "find_anchor로 ID를 먼저" | 같음 |
| `UNAVAILABLE` | 의존 서비스 일시 실패, Aurora 깨어남 백오프 소진 | true | 503 | "잠시 후 다시" | 같음 |
| `FORBIDDEN` | 권한·정책 거부(Cedar·IAM·역할) | false | 403 | "비교 KB는 dev·admin만" | 같음 |
| `BUDGET` | 요청당 호출·토큰·시간 상한 도달 | false | 200 + `abort` 이벤트 | — | (abort로 보냄) |
| `THROTTLED` | 스로틀(재시도 가능) | true | 429 | "백오프 후 재시도" | 같음 |
| `QUOTA_EXCEEDED_DAILY` | 일일 한도 초과(재시도 안 함, 실행 실패) | false | 429 | "내일 다시 / 한도 상향" | 같음 |
| `CONFIG_ERROR` | 설정·SSM·환경 변수 누락 | false | 500 | "SSM /rqa/models/{node} 확인" | 같음 |

- 0건은 오류가 아니다: `ok(result)` + `result.not_confirmed = true`(NOT_CONFIRMED, "이번 조회로는 확인되지 않음").
- 봉투 모양은 `{status, request_id, result, error{code, message, retryable, hint}}` — 스키마는 `05-contracts.md`.
- 도구 핸들러 순서: 모르는 인자 버림 → 한도 검사 → 시간·상태 필터 강제 → 실행 → 크기 상한(`truncated`·`next_offset`).

### 6.2 로그 필드

근거: 받은 02 §5. 요청·문서 1건 = JSON 로그 한 줄. 지표는 같은 줄 또는 별도 EMF 줄.

| 필드 | 필수 | 뜻 |
| --- | --- | --- |
| `ts` | 필수 | ISO 8601 UTC |
| `level` | 필수 | INFO·WARN·ERROR |
| `app` | 필수 | `rqa` |
| `component` | 필수 | `collect.download`·`parse`·`glue.load`·`agent`·`web.api`·`tool.search` 등 |
| `env` | 필수 | `dev` |
| `event` | 필수 | 짧은 이벤트 이름(`doc_done`·`request_done`·`tool_call`) |
| `run_id` | 파이프라인 | 수집·적재 실행 |
| `request_id`·`query_id` | 웹·에이전트 | 요청 |
| `trace_id` | 있으면 | OTEL |
| `user_sub` | 웹·에이전트 | Cognito sub(토큰·이메일은 금지) |
| `source`·`doc_id`·`file_sha`·`stage`·`status`·`reason`·`ms` | 수집·파싱 | 수집 로그 칸 |
| `parser_version` | 파싱·적재 | |
| `node`·`model_id`·`prompt_version` | 에이전트 | 노드별 |
| `tool`·`tool_why`·`tool_result{rows, top}` | 에이전트 | 도구 호출마다 |
| `n_tool_calls`·`n_llm_calls`·`tokens{in,out,explore,write}`·`latency_ms` | 에이전트 | 요청 끝 |
| `cannot_answer_reason`·`rerank_fallback`·`abort_reason` | 에이전트 | |
| `error_code` | 오류 때 | 6.1절 코드 |

- 금지: 비밀값 · 토큰 · `Authorization` 헤더 · 법령 API `OC` 값(URL은 `mask_url`) · DB 비밀번호.
- 질문 원문은 CloudWatch(14일)에 남겨도 된다(제안 — 받은 문서의 전제는 소수 사용자 dev).
- EMF 지표 이름(제안, 네임스페이스 `RQA`): 수집 `discovered`·`new`·`changed`·`unchanged`·`failed`·`quarantined`·`ai_assisted`·`download_ms`·`bytes`·`freshness_hours`(차원 `source`) · 적재 `parse_failed`·`review_items`(차원 `kind`)·`kb_files_written` · 에이전트 `requests`·`latency_ms`·`tool_calls`·`llm_calls`·`tokens_in`·`tokens_out`·`cannot_answer`(차원 `reason`)·`rerank_fallback`·`zero_result_calls` · 웹 `api_errors`.

## 7. 언어·도구 규칙과 테스트 폴더

근거: 받은 02 §3·§3.1·§6 · 받은 11 §8·§15-2 · 받은 P00·P01·P08 · 받은 prompts README §4 · `AGENTS.md` 2·4·5절.

| 주제 | 규칙 |
| --- | --- |
| 표기 | 코드 식별자·주석은 영어, 문서는 한국어 |
| LLM이 만들지 않는 것 | 날짜·ID·SQL. 날짜는 규칙 코드, ID는 `rqa_common.ids`·`kg/ids.py`, SQL은 매개변수 SQL만 |
| 필터 | 시간·상태 필터(`valid_from ≤ as_of < valid_to AND doc_status = final`)는 도구 코드가 강제. LLM 인자로 끄지 못한다 |
| Aurora | Data API(`rqa_common.aurora.DataApi`)만. 역할마다 시크릿 1개 |
| DB 변경 | `db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql` + `_rollback.sql` 짝. 삭제는 ID를 정확히 열거. 칸은 추가만. 시험은 `rqa_test` 스키마에서만 |
| 안전 규칙 | 사용자 식별·권한·비밀 처리는 코드 한 곳에만. 파일 경로 입력은 작업 폴더 안인지 검증 |
| 테스트 작성 | 새 코드에 단위 테스트를 같이 쓴다. 비용이 드는 모델·클라우드 호출보다 mock 우선. `.only(`·조건 없는 `.skip(` 금지 |
| 외부 호출 | 자동 테스트는 AWS·규제 사이트를 부르지 않는다. `tests/live`는 사람이 수동으로만 |

테스트 폴더와 불변식(상세는 `15-test-strategy.md`):

| 폴더 | 무엇 | 실행 | 순서 |
| --- | --- | --- | --- |
| `tests/unit/` | 순수 함수, `moto`·가짜 어댑터·가짜 JWKS | 로컬 · PR CI(AWS 없이) | [1차] P00부터 |
| `tests/golden/` | `parse/`·`qa/`·`dates/` 정답 + `check_gold.py`. 정답 인용문은 `check_gold.py` 통과분만 점수에 | 로컬 수동 → CI는 2차 | [1차] P08 · [2차] Q07·Q17 |
| `tests/live/` | 실사이트 수집 1건씩, 실제 KB Retrieve 1회 | 수동만 | [1차] P02부터 |
| `kg/tests/` · `web/api/tests/` · `web/spa/tests/` · `infra/cdk/tests/` | 패키지별(그래프 SQL · FastAPI · SPA · synth 스냅샷·IAM 와일드카드 검사) | PR CI | 그 패키지를 만드는 작업 |

`tests/unit`에 두는 불변식(받은 02 §3.1):

1. 같은 문서의 판 구간 겹침 0.
2. 현행 판 1개.
3. 레지스트리 판 수 = `parsed` 폴더 수(가짜 데이터로).
4. ID 헬퍼 왕복(`clause_ver_id` ↔ `clause_key` + `version_id`).
5. S3 키 빌더가 받은 03 §1 경로와 같음.

받은 11 §8은 불변식 1~3을 적재 뒤 스크립트 `eval/invariants.py`(제안, [1차])로도 두는 것으로 적는다. 단위 테스트(가짜 데이터)와 스크립트(적재 결과)는 역할이 달라 둘 다 둔다.

`make` 대상(이름은 제안이고 P00이 확정한다 — 받은 prompts README §4):

| 대상 | 내용 | 처음 만드는 작업 |
| --- | --- | --- |
| `lint` | `ruff check` + `ruff format --check` (+ `eslint`: `web/spa`) | P00 |
| `test` | `pytest -m "not live and not aws"` | P00 |
| `contracts` | 스키마 자체 검사 + examples 검사 + `schemas.py`와 일치 | P00 |
| `synth` | `cd infra/cdk && cdk synth -c account=111111111111 -c allowed_accounts=111111111111 -c phase=1`(가짜 계정 값). `infra/cdk`가 비어 있으면 "건너뜀"을 출력하고 성공 | P00(건너뜀) → P01 |
| `golden` · `build-images` | 골든셋(파싱·날짜·QA 형식 검사) · arm64 이미지. 받은 02 §3에는 있고 받은 P00 목록에는 없다 | P00이 자리를 둘지 확정 |
| `outputs` | `cdk deploy --outputs-file cdk-outputs.json`(실행은 사람) | P01 |
| `eval-qa` · `eval-dates` · `check-gold` | 평가 | P08 |

- 의존성 설치는 `uv sync`. 리포 검사 `bash scripts/check-policy.sh`·`bash scripts/lint-md.sh`는 그대로 둔다(`AGENTS.md` 5절).

## 8. 인증 사슬·신뢰 경계·데이터 신뢰 표시

근거: 받은 05 §3.2·§3.4·§3.6·§5.3 · 받은 10 §4·§5 · 받은 09 §3-2·§6·§12·§13 · 받은 12 #12·#13 · 받은 01 §3. 인증 사슬은 계약이다(1차부터 고정, 2차에 Gateway가 같은 토큰을 쓴다).

| 구간 | 자격·규칙 | 순서 |
| --- | --- | --- |
| 브라우저 → Cognito | Hosted UI, OAuth 코드 + PKCE, 앱 클라이언트 `rqa-spa`(시크릿 없음) | [1차] P06·P07 |
| SPA → CloudFront → Function URL | 헤더 `X-Auth-Token: <Cognito 액세스 토큰>`(OAC가 `Authorization`을 SigV4로 덮어쓰기 때문), POST·PUT은 `x-amz-content-sha256: <본문 SHA-256 hex>`. Function URL은 `AuthType=AWS_IAM` + 리소스 정책 `lambda:InvokeFunctionUrl`·`lambda:InvokeFunction`(주체 `cloudfront.amazonaws.com`) → 직접 호출은 403 | [1차] P07 |
| FastAPI 검증 | JWKS(캐시) 서명 · 만료 · `token_use = access` · `client_id` = `rqa-spa`. `aud`로 검증하지 않는다. 역할은 1차 `cognito:groups` 직접 확인(받은 12 #12), 2차 `rqa_role`(Pre-token Lambda, Cedar를 쓸 때부터) | [1차] P07 · [2차] Q13 |
| FastAPI → Runtime | 같은 액세스 토큰을 `Authorization: Bearer`로. Runtime은 JWT 인바운드(Cognito discovery URL, 허용 클라이언트 = SPA + 2차 CI M2M). `rqa-web-api` 역할에는 `InvokeAgentRuntime` 권한이 없다 | [1차] P06·P07 |
| Runtime → 도구 | 1차: 프로세스 안 함수. Runtime 역할이 `bedrock:Retrieve` + Aurora 시크릿 2개(`logwriter`·`readonly`)를 갖는 임시 예외(받은 12 #13). 2차: Gateway(MCP, 같은 토큰) + Policy(Cedar P1~P5) → 도구 Lambda 2개(리소스 정책 `bedrock-agentcore.amazonaws.com` + `aws:SourceArn` = Gateway ARN), 같은 한도를 Lambda에서 한 번 더 | [1차] P06 → [2차] Q13 |
| 데이터 접근 | Aurora는 Data API만 · 역할당 시크릿 1개(DB 사용자 5개) · `sg-aurora`는 인바운드·아웃바운드 없음 | [1차] P01 |
| 사람·CI → AWS | 사람은 SSO(장기 키 없음), 배포는 사람이 로컬(WSL). GitHub Actions는 OIDC만 | [1차] · [2차] Q17 |
| 계정 보호 | `allowed_accounts` 밖이면 synth 실패 · 적재 SF `CheckAccount` | [1차] P01·P05 |

신뢰하지 않는 것과 막는 곳:

- LLM 출력: 날짜·ID·SQL을 만들지 못한다. 필터는 도구 코드가 강제하고 인용은 코드가 원문과 대조한다(`09-retrieval-agent.md`).
- 수집한 문서 내용: 도구 결과는 `<evidence id="…" trust="…">` 블록 안 데이터이고 그 안의 지시는 따르지 않는다(받은 09 §3-2). 2차는 층 5개 — G3 · Cedar 한도 + 예산 · `<evidence>` 블록 + 시스템 프롬프트 규칙 · 인용 코드 검증 · promptfoo(받은 09 §13).
- 브라우저 표시: 답변 마크다운 HTML 끔 · DOMPurify(표만) · CSP(`11-web.md`).

데이터 신뢰 표시 `trust`(값 `api_official` · `web_official` · `untrusted`): `sources.yaml` 출처 행(기본 `web_official`, 받은 06 §1-1) → 레지스트리 판 항목(받은 03 §2.2) → 매니페스트 항목(받은 04 §1) → `meta.clause.trust`(받은 03 §3.3) → KB 사이드카(제안, 받은 03 §5) → 도구 반환·`citations[]`(받은 04 §9.1 · 받은 09 §6) → 웹 배지. 2차에 G3가 `trust`별로 다르게 검사하고(받은 07 §14), 3차 업로드는 `untrusted`로 들어온다(받은 14 §1 R13).

## 9. 받은 `CLAUDE.md` 초안과 `AGENTS.md` 대조

대상: 받은 02 §6 초안 + 받은 kickoff `CLAUDE_draft.md`. "후보" = P00에서 `AGENTS.md` 7절 또는 `aidlc/spaces/default/memory/project.md`에 더할 후보(넣을지는 사람이 정한다).

| 받은 초안의 규칙 | `AGENTS.md` | 상태 |
| --- | --- | --- |
| 계약을 바꾸지 않는다. 바꿔야 하면 묻는다 | 7절 "계약" | 있음. 세부(레지스트리 키·Aurora 테이블·컬럼·KB 메타데이터 필드, 선택 필드·`schema_version` MINOR)는 없음 → 후보 |
| 하드코딩 금지와 주입 경로(4.2절) | 3절·7절 "공개 리포"(커밋 금지만) | 부분 → 후보 |
| 비밀값을 코드·로그·테스트·커밋에 넣지 않는다. `.env*`는 읽지 않는다 | 3절(커밋 금지) | 부분 → 후보 |
| 기존 시스템 코드·비공개 데이터 금지 | 3절·7절 "공개 리포" | 있음 |
| AWS 호출·배포 금지(코드·단위 테스트·`cdk synth`까지) | 7절 "AWS" | 있음 |
| 외부 규제 사이트를 테스트에서 부르지 않는다 | 7절 "외부 사이트" | 있음 |
| LLM은 날짜·ID·SQL을 만들지 않는다 | — | 없음 → 후보 |
| 시간·상태 필터는 도구 코드가 강제한다 | — | 없음 → 후보 |
| 쓰지 않는 것 목록(2.4절) | — | 없음 → 후보 |
| 코드 규칙: `rqa_common` 하나·사본 금지 · Python 3.12와 3.9 문법 · 봉투·오류 코드 8종·0건 · 도구 핸들러 순서 · 로그 한 줄 · Data API만 · DB 변경 짝 · 이름 접두사·태그 | 2절(스택은 설계 단계에서 확정) | 없음 → 후보(스택 확정과 함께) |
| 자주 쓰는 명령(`uv sync`·`make …`) | 5절 "검사"(스택이 정해지면 빌드·테스트) | 자리만 → 후보 |
| 테스트 폴더 규칙(`tests/unit`·`golden`·`live`) | 5절(mock 우선·`.only(` 금지) · 7절 | 부분 → 후보 |
| 세션 1 = 브랜치 1 = PR 1, 보고 4칸, 한국어·결론 먼저 | 7절 "진행"·"보고" | 있음(리포 정책 꼴: intent · `<종류>/<이름>` · `develop`) |
| 문턱값을 바꾸면 값과 이유를 작업 로그에 | — | 없음 → 10절 OQ-1과 함께 |
| 설계와 코드가 다르면 먼저 묻는다. (확인 필요) 속성 이름은 `TODO(확인 필요)` + 설정값 | 3절(미확인을 확인함이라 쓰지 않음) · 7절 | 부분 → 후보 |
| 범위 1차 + 2차 전부 · 공개 저장소 규칙 6개(받은 13 §2) · 먼저 읽기 순서 | 3절 · 7절 "범위"·"공개 리포"·"설계 근거" | 있음(gitleaks는 CI `policy`에 이미, D-017) |

## 10. 열린 질문

사람이 정할 것. 이 문서는 정하지 않고 추천만 적는다(상세는 아래 "받은 설계와 다른 곳·보강" 표).

| # | 질문 | 추천 |
| --- | --- | --- |
| OQ-1 | 받은 문서의 `docs/worklog.md`·`docs/metrics.md`·`docs/playbook.md`를 이 리포 문서 규칙(`AGENTS.md` 4절) 안에서 어디에 둘지 | `docs/worklog.md` 하나를 사람용 운영 기록으로 두고 나머지 둘은 필요해질 때 정함 |
| OQ-2 | 받은 02 §6의 Claude Code 권한 초안(allow·ask·deny)을 어디에 둘지 | 개인 파일 `.claude/settings.local.json`에만 |
| OQ-3 | 권한 경계 정책 `rqa-boundary`를 만드는 시점: 받은 05 §3.1은 [1차], 받은 12 #15는 "권한 경계는 2차", 받은 P01은 하지 않을 것에 권한 경계 | 정리됨: 사슬(받은 12 #15 · 받은 P01 "하지 않을 것")대로 정책 생성과 경계 부트스트랩 모두 [2차] Q17, P01은 만들지 않는다(`13-infra-security-ops.md`) |
| OQ-4 | kordoc가 Node 24.22.2에서 돌지 않을 때 파싱 컨테이너만 다른 Node를 허용할지 | 먼저 P04에서 확인. 안 되면 그때 묻는다 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 리포 루트 | `rqa/` | 이 리포(`aidlc_workshop`) 루트에 정본 폴더 | D-015 |
| 설계 문서 위치 | 트리의 `docs/design/` | 받은 묶음 `docs/inputs/design/`(참고), 기준선 `agent-docs/design/` | `docs/inputs/README.md` 2절 · D-018 |
| AI-DLC 산출물 | `aidlc-docs/` | `aidlc/spaces/default/intents/` | 받은 13 §5 |
| 규칙 파일 | 루트 `CLAUDE.md`에 초안 전문 · `memory/rqa-project-rules.md` | `AGENTS.md` 한 곳(`CLAUDE.md`는 import만) + `aidlc/spaces/default/memory/project.md` | `docs/inputs/README.md` 2절 |
| 브랜치·커밋 | 브랜치 `p00-kickoff` · `develop → PR → main` · 커밋 `[영역] 무엇` | 브랜치 `<종류>/<이름>`(예 `feat/p00-kickoff`), PR 대상 `develop`, Conventional Commits 한글 요약, 게이트 승인마다 1커밋 | `CONTRIBUTING.md` 1·2절 |
| PR 검사 | `.github/workflows/pr.yml`(lint·test·contracts) 신규 + gitleaks | 기존 `ci.yml`의 `policy`(gitleaks 포함)·`pr-rules` 유지. P00은 빌드·테스트 잡만 더한다(잡 이름은 P00이 확정) | D-017 · `docs/inputs/README.md` 2절 |
| Node 버전 | 파싱 컨테이너 Node 20 이상 · SPA Node 20 LTS(제안) · WSL Node 22(받은 `setup/aws_setup.md` §6) | Node 24.22.2 고정 · npm 12.2.1 이상(쓰는 곳 전부) | `AGENTS.md` 2.1. kordoc 동작은 P04에서 확인(OQ-4) |
| 계약 모델 위치 | 받은 P00 "할 것"의 contracts 줄에 `rqa_common.models` 문구가 남아 있음 | `rqa_common.schemas` | 받은 12 #9 |
| 범위 문구 | 받은 02 §6 초안 "지금 범위는 1차다. 2차·3차 요소는 만들지 않는다" | 1차 + 2차 전부, 그다음 3차 | 받은 13 §1·§4 |
| 일정 표기 | "12/7 고정" 같은 날짜 | 해당 작업에서 확인(2.3절·확인 필요 표) | 받은 13 §1 · `AGENTS.md` 4절 |
| 1차 표시 정정 | 받은 05 §3.5: 건수 게이트 [1차], 적재 마무리 Lambda `rqa-ingest-finalize` | 건수 게이트는 [2차] Q09, 마무리는 SF SDK 통합 | 받은 12 #6·#7 |
| 모델 기본값 | 받은 09 §7 "코드 기본값" | `config/models.yaml` 기본값 → `ConfigError` | 받은 05 §3.4 · 받은 02 §4.5 · 모델 ID 하드코딩 금지 |
| 작업 로그 등 문서 | `docs/worklog.md`(4칸, 덧붙이기만) · `docs/metrics.md`(수치 기록 틀) · `docs/playbook.md`(S0~S9 대응표) | 추천(결정 필요, OQ-1): `docs/worklog.md`를 사람용 운영 기록(측정값·문턱값 변경·실험 결과·내려놓은 것)으로 두고 P00에서 `docs/STRUCTURE.md`·README "문서" 절에 등록. 한 일은 계속 `CHANGELOG.md` "미배포"·`agent-docs/PROGRESS.md`에. `metrics`·`playbook`은 따로 둘지 `12-eval.md`·`13-infra-security-ops.md`에 합칠지 P08 전에 결정 | `AGENTS.md` 4절(문서 위치·한 일 기록 규칙)과 역할이 겹치지 않게. 지난 실행 날짜는 써도 됨 |
| Claude Code 권한 초안 | `.claude/settings.json`에 allow(`cdk diff` 포함)·ask(`cdk deploy`·`git push` 등)·deny | 추천(결정 필요, OQ-2): `.claude/settings.json`은 AI-DLC 런타임이라 고치지 않는다. 개인 `.claude/settings.local.json`에만 두고, AWS를 부르는 `cdk diff`·`cdk deploy`·`cdk destroy`·`aws`는 허용하지 않는다 | `AGENTS.md` 1·3·7절 |
| `.mcp.json` | 정본 트리 루트에 있음 | 추천: 만들지 않는다. 로컬 tools-mcp가 필요해지는 R17에서 다시 본다 | `AGENTS.md` 3절(MCP는 꺼 둔 상태가 기본) |
| 보강 제안(결정 필요) ① | 3.9 문법은 `ruff` `target-version`으로만 지킴 | P00 CI에서 `common/`·`glue/`·`kg/` 테스트를 Python 3.9로도 한 번 돌린다 | lint만으로는 런타임 호환(의존성 휠·Pydantic)을 못 잡는다. 계약 변경 없음 |
| 보강 제안(결정 필요) ② | `contracts/*.schema.json`·`rqa_common.schemas`·`contracts/gen.py`(제안)가 함께 있음 | 원천 방향을 P00에서 한 줄로 정한다: 스키마 파일이 정본, enum 목록만 `rqa_common.enums`에서 생성, `make contracts`가 어긋남을 실패로 | 정본이 둘이면 조용히 어긋난다. 계약 변경 없음 |
| 보강 제안(결정 필요) ③ | 사본 금지·폴더 경계가 규칙 문장으로만 있음 | import 방향 검사(예: `common/`은 다른 폴더를 import하지 않음, `tools/*/impl.py`는 `agent/`를 import하지 않음)를 `make lint`에 넣는다 | 2차에 도구를 Lambda로 옮길 때(Q13) 다시 쓰지 않게. 계약 변경 없음 |
| 보강 제안(결정 필요) ④ | 로그 필드에 `request_id`·`query_id`·`trace_id`가 있으나 전파 규칙은 없음 | FastAPI → Runtime → 도구 봉투까지 같은 `query_id`·`trace_id`를 넘기는 규칙을 `rqa_common.logging` 사용 규칙에 더한다 | 요청 1건을 로그·`app.query_log`에서 한 값으로 잇기 위해. 필드 추가만 |

## 확인 필요

이 세션에서 AWS·라이브러리 사실을 직접 확인한 것은 없다. 아래는 모두 받은 문서의 (확인 필요)·(제안)을 옮긴 것이다.

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| Glue Python Shell의 Python 버전(3.9 문법 규칙 유지 여부) | P05 배포 | Glue 문서·작업 실행 로그. 더 높으면 규칙 완화를 사람이 결정 |
| `strands-agents`·`mcp` 고정 버전, MCP SDK 2.x의 `MCPServer` | P06 · Q13 | 설치 시점 릴리스 확인 → `uv.lock` |
| kordoc·pdfplumber 고정 버전, kordoc가 Node 24.22.2에서 동작 | P04 · P04 배포 | 컨테이너 빌드 + RIE 스모크 |
| AWS CDK CLI 고정 버전 | P01 | 버전을 `Makefile`·CI에 적음 |
| AgentCore L2 alpha 패키지 이름, Runtime 속성 이름(JWT 인바운드 · Authorization 헤더 허용 · 유휴 900초) | P06 | 배포 때 문서 확인. 막히면 그 부분만 AgentCore CLI |
| Gateway·Policy·Memory의 CDK 지원 범위, `cognito:groups`를 Cedar에서 바로 비교할 수 있는지 | Q13 · Q14 | 문서·정책 엔진으로 확인 |
| 글로벌 추론 프로파일 ID와 플랜에서의 호출 가능 여부 | P06 배포 전 | 서울 콘솔 → `config/models.yaml` |
| Data API 결과 크기 한도 | P01 | 문서 확인 → `DataApi.query` 나눠 읽기 |
| KB 사이드카 파일 이름 `X.txt.metadata.json` | P05 배포 | KB 문서 대조 → `s3keys.curated_meta_key` |
| WSL arm64 이미지 빌드 시간(20분 넘으면 Actions arm64 runner) | P04 배포 | 시간 측정 |
| `uv` 작업 공간에서 Lambda·Glue용 `rqa_common` 휠 번들 방식 | P00 · P01 | `uv build` 산출물로 `cdk synth` |
| 설치 스크립트가 필요한 Node 의존성 | P04 · P07 | `allowScripts`에 사람 승인 |
| Claude Code 권한 설정 문법 | P00 | 설치 시점 Claude Code 문서 |

## 수용 기준

- [ ] [P00] `make lint`·`make test`·`make contracts` 오류 0, `make synth`는 "건너뜀"으로 성공 종료.
- [ ] [P00] 루트 폴더 이름이 3절 트리와 같다.
- [ ] [P00] `rqa_common` 모듈 이름이 5절 표와 같고 ID 헬퍼·S3 키 빌더 테스트(정상·오류 각 2개 이상)가 통과한다(불변식 4·5).
- [ ] [P00] 스택 전용 파일·CI 빌드·테스트 잡·Dependabot·`.gitignore`·`.env.example`이 같은 PR에 있고 CI `policy`·`pr-rules`와 새 잡이 초록이다.
- [ ] [P00] Node를 쓰는 설정이 `.nvmrc`(24.22.2)를 읽고 떠다니는 태그가 없다.
- [ ] [P00] 확정된 스택이 이 문서 2절과 다르면 같은 PR에서 이 문서를 고쳤다.
- [ ] [P01] `make synth`가 스택 3개를 합성하고, 코드에 12자리 계정 값이 없으며 리전 문자열은 `Ctx` 기본값 한 곳에만 있다. 모든 리소스에 태그 `project=rqa`가 붙는다.
- [ ] [P01~P08] 새 리소스 이름·환경 변수·SSM 경로가 4절 규칙을 따른다(리뷰 때 diff로 확인).
- [ ] [P05] 불변식 1~3이 `tests/unit`에 있다.
- [ ] [P06] 도구·핸들러 반환이 봉투이고 오류 코드가 8종 안이며 0건은 `not_confirmed=true`다.
- [ ] [P06·P07] 요청 1건이 JSON 로그 한 줄이고 금지 값이 없다(`mask_url` 단위 테스트 포함).
- [ ] [P07] Function URL 직접 호출은 403, 토큰 없는 `/api/chat`은 401이다.
- [ ] [2차 Q13] Runtime 역할에서 `bedrock:Retrieve`와 `rqa/aurora-readonly`가 빠지고 도구가 Lambda 2개로 옮겨졌다.
- [ ] [2차 Q01~Q19] 폴더·모듈·리소스 이름을 바꾸지 않고 덧붙이기만 했다.
- [ ] [3차 R17] `RQA_RUNTIME_PROFILE`만 바꿔 `aws`·`hybrid-kb`·`local`에서 같은 골든셋이 돈다.
