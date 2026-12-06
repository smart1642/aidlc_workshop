# 03 아키텍처·기술 스택·리포 구조

> 목적: rqa의 전체 구성·데이터 흐름, 기술 스택, 리포 폴더, 이름·설정 규칙, 공통 패키지 `rqa_common`, 오류·로그 규약을 한 곳에 정해 모든 작업 단위가 같은 바닥에서 시작하게 한다.
>
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 전체 구성·데이터 흐름, 구성 요소와 CDK 스택 대응, 기술 스택(확정)·버전 고정, 리포 폴더 정본 트리, import 루트·방향, 배포 산출물과 번들 방식, 이름·태그·설정 주입, `rqa_common` 모듈 책임과 만드는 작업, 오류 코드 8종·로그 필드, 언어·도구·테스트 폴더 규칙·`make` 대상·CI 잡, 인증 사슬·신뢰 경계 요약, 받은 `CLAUDE.md` 초안의 자리, 용어·접두 사전, P00 산출물 | 요구사항·범위(→ `01-requirements.md`) · 판정 통합(→ `02-resolutions.md`) · S3·레지스트리·Aurora·KB 필드와 ID(→ `04-data-model.md`) · JSON 계약·API·도구 인자(→ `05-contracts.md`) · 기능 로직(→ `06-collect-dates.md`~`12-eval.md`) · CDK 리소스 속성·context 키·IAM·배포·비용(→ `13-infra-security-ops.md`) · 작업 순서·작업 시작 방식(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) |

근거: 받은 02 §1~§6 · 받은 05 §0~§5 · 받은 01 §3 · 받은 12 #6·#7·#9·#12~#16 · 받은 13 §1·§2·§4·§5 · 받은 판단 0절·B13·B15 · 받은 P00·P01 · 받은 03 §0·§1·§5 · 받은 09 §0·§6~§8·§11~§13 · 받은 10 §0·§4~§6 · 받은 11 §8·§9-1 · 받은 브리프(`_brief.md`) §1·§4 · `AGENTS.md` 2·2.1·4·5·7절 · `CONTRIBUTING.md` 7절 · `inputs/README.md` 2절 · D-015~D-021

## 0. 한눈에

| 항목 | 기준선 |
| --- | --- |
| 구조 | 서울(`ap-northeast-2`) 서버리스. 리랭크만 도쿄(`ap-northeast-1`) [2차 Q11]. CDK(Python) 앱 1개 · 스택 7개(선택 스택 `RqaAccess`는 만들지 않는다, D-103) |
| 흐름 | 수집 SF `rqa-collect` → 날짜·결과 행 → 적재 SF `rqa-ingest`(Map A 파싱 → Glue `rqa-load` → KB 수집) → AgentCore Runtime(Strands) → FastAPI·SPA → 평가 |
| 저장소 | S3 `rqa-data-{account}` · DynamoDB `rqa-registry` · Aurora `rqa-aurora`(Data API만) · Bedrock KB 메인 |
| 스택(확정, D-021) | Python 3.12(`common/`·`glue/`·`kg/`는 3.9 문법) · `uv` · `ruff` · `pytest` · AWS CDK(Python) · Strands + AgentCore · FastAPI + React(Vite) · Node 24.22.2 · Claude 5.5 글로벌 추론 프로파일 · Titan V2 |
| P00 | 스택을 다시 묻지 않고 파일을 만든다. 버전 핀만 P00에서 설치 시점 값으로(2.2절 · 11절) |
| 코드 위치 | 정본 폴더 이름 고정(3절). 리포 루트가 import 루트. 공통 코드는 `common/rqa_common` 하나 |
| 규약 | 하드코딩 금지 · 오류 코드 8종 · 0건은 오류 아님 · 요청 1건 = JSON 로그 한 줄 |
| 검사 | `make check` 하나(lint·타입·테스트·계약·합성·리포 검사). CI 잡 `build-test`·`py39`(D-025) |
| 순서 | [1차] P00~P09 → [2차] Q01~Q19 → [3차] R01~R19. 1차·2차는 만드는 순서이고 최종 상태는 2차 |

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
    COG["Cognito rqa-users"]
  end
  subgraph AGENT["RqaAgent"]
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
브라우저 → [RqaData] Cognito rqa-users (로그인)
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
| 보안 기반 | CloudTrail 관리 이벤트 트레일(버킷 SSE-S3, 받은 12 #14 · D-086) · IAM Access Analyzer | `RqaSecurity` | [1차] P01 | `13-infra-security-ops.md` |
| CI/CD 신뢰 | GitHub OIDC 공급자 + 역할 `rqa-ci-github`(평가)·`rqa-cd-github`(배포), `sub` 고정까지. 권한 경계 묶음(`rqa-boundary`·`rqa-deploy-policy`·경계 부트스트랩)은 만들지 않고 `profile = prodlike` 참고 표로만 둔다(D-103) | `RqaSecurity` | [2차] Q17 | `13-infra-security-ops.md` |
| 네트워크 | Aurora 전용 VPC: 격리 서브넷 2개 · S3 게이트웨이 엔드포인트 · `sg-aurora`. NAT 0 · IGW 0 · 인터페이스 엔드포인트 0 | `RqaNetwork` | [1차] P01 | `13-infra-security-ops.md` |
| 저장소 | KMS `alias/rqa-data` · S3 `rqa-data-{account}` · DynamoDB `rqa-registry` · Aurora PostgreSQL Serverless v2 `rqa-aurora`(Data API, 최소 0 ACU) · Secrets `rqa/aurora-kb`·`-etl`·`-app`·`-logwriter`·`-readonly`·`rqa/law-api` + Aurora 관리형 마스터 시크릿(1차 7개, D-102) · 커스텀 리소스 `AuroraDdl` · SSM `/rqa/infra/*`(4.4절) | `RqaData` | [1차] P01 | `04-data-model.md` |
| 벡터 검색 | Bedrock KB 메인(역할 `rqa-kb-main`): Aurora pgvector, Titan V2 1024차원, 청킹 NONE, 데이터 소스 `curated/kb/`(RETAIN) | `RqaData` | [1차] P05 | `07-parse-ingest-kb.md` |
| 수집 | Step Functions `rqa-collect` + Lambda `rqa-collect-targets`·`rqa-collect-discover`·`rqa-collect-download`·`rqa-collect-finalize`(Python zip, ARM64) | `RqaIngest` | [1차] P02 · 날짜·결과 행 P03 | `06-collect-dates.md` |
| 근거 요약 | 사유 요약 Lambda `rqa-collect-reason`(D-121). 수집 SF의 날짜 단계 뒤 한 단계, 레지스트리·결과 CSV에만 쓴다. 모델 SSM `/rqa/models/reason`(D-102) | `RqaIngest` | [2차] Q01 | `06-collect-dates.md` |
| 수집 보강 | Playwright 컨테이너 Lambda `rqa-collect-browser` · EventBridge Scheduler `rqa-collect-daily`(기본 꺼짐) · Harness `rqa_collect_harness`(리소스는 `RqaAgent`, D-160) | `RqaIngest` | [2차] Q03 · Q04 · Q05 | `06-collect-dates.md` |
| 파싱·적재 | Step Functions `rqa-ingest` + Lambda `rqa-manifest-lambda`·`rqa-parse-lambda`(컨테이너) + Glue Python Shell `rqa-load`. 마무리는 SF SDK 통합(전용 Lambda 없음, 받은 12 #7) | `RqaIngest` | [1차] 파싱 코드 P04 · 스택·적재 P05 | `07-parse-ingest-kb.md` · `08-graph.md` |
| 적재 보강 | Textract(SF 서비스 통합) · Map B `rqa-compare-lambda` · Glue `rqa-glue-abox-load`·`rqa-glue-curated-build` · Glue `rqa-glue-kg-propose`(Q10 U3) · SNS `rqa-revision` · 건수 게이트(받은 12 #6) | `RqaIngest` | [2차] Q06 · Q08 · Q09 · Q10 | `07-parse-ingest-kb.md` · `08-graph.md` |
| 적재 가드 | Guardrails G3 `rqa-ingest-guard`(프롬프트 공격 필터만). 적재가 쓰지만 리소스는 `RqaAgent`에 둔다 | `RqaAgent` | [2차] Q09 | `07-parse-ingest-kb.md` |
| 인증 | Cognito User Pool `rqa-users` · 앱 클라이언트 `rqa-spa` · 그룹 `user`·`reviewer`·`admin`·`dev`. 유지 스택 `RqaData`에 두어 `make pause`·`make down` 뒤에도 사용자·`sub`가 남는다. `RqaAgent`·`RqaWeb`은 props로 참조만 한다(D-100). 콜백은 `http://localhost:5173/`만 두고 `RqaWeb`의 커스텀 리소스가 CloudFront 도메인을 더한다. 2차: `rqa-devtools`·Pre-token Lambda(Q13) · `rqa-ci-m2m`(Q17) | `RqaData` | [1차] P06 · [2차] Q13 · Q17 | `11-web.md` · `13-infra-security-ops.md` |
| 에이전트 | AgentCore Runtime `rqa-qa-runtime`(컨테이너 ARM64) + SSM `/rqa/models/{node}`: `query`·`router`·`compose`·`grader`·`evaluate` 5개는 P06에 함께 만듦(읽기 시작 `grader` P08 · `evaluate` Q12) · `reason` Q01 · `kg_propose`·`kg_verify` Q10. 값의 정본은 `config/models.yaml`이고 SSM은 배포 때 그 값으로 만든다(D-100) | `RqaAgent` | [1차] P06 → 내부 6노드 [2차] Q12 | `09-retrieval-agent.md` |
| 도구 계층 | AgentCore Gateway `rqa-gw` + Policy(Cedar P1~P5) + 도구 Lambda `rqa-tools-search`·`rqa-tools-graph` · 도쿄 Rerank | `RqaAgent` | [2차] Q13 · 리랭크 Q11 | `09-retrieval-agent.md` |
| 안전·기억 | Guardrails G1 `rqa-input-guard` · Guardrails G2 `rqa-output-guard` · Memory(SUMMARIZATION 끔, D-084). 프롬프트 정본은 Git이고 Bedrock Prompt Management는 만들지 않는다(D-060) | `RqaAgent` | [2차] Q14 | `09-retrieval-agent.md` |
| 웹 | CloudFront + S3 `rqa-web-{account}`(OAC) + Lambda `rqa-web-api`(FastAPI 컨테이너, LWA, Function URL `RESPONSE_STREAM`). SPA 설정은 배포 때 만드는 `/config.json`. WAF 없음 | `RqaWeb` | [1차] P07 → 화면 [2차] Q15 · Q19 | `11-web.md` |
| 평가 | `eval/` 스크립트(사람이 로컬 실행) → Aurora `app.eval_run`·`app.eval_item`, S3 `eval/` | 스택 없음 | [1차] P08 → [2차] Q16 · Q17 | `12-eval.md` |
| 관찰 | 1차: CloudWatch 기본 로그 14일 + EMF. 2차: 대시보드·알람·SNS `rqa-ops` | `RqaObservability` | [2차] Q18 | `13-infra-security-ops.md` |
| 이후 | S3 Vectors `rqa-kb-compare` · S3 Tables `crawl_history`·`parse_snapshot`. 받은 05의 선택 스택 `RqaAccess`(EIC Endpoint + 접속용 EC2)는 만들지 않는다. SQL은 콘솔 Query Editor(Data API)로 본다(D-103) | `RqaData` | [3차] R07 · R03 | `13-infra-security-ops.md` |

- 배포 순서 `RqaSecurity → RqaNetwork → RqaData → RqaAgent → RqaIngest → RqaWeb → RqaObservability`, 삭제는 역순. 1차는 `RqaObservability`를 뺀 6개, Budgets는 스택 밖(콘솔) — 받은 05 §0. `RqaIngest`는 P02에 먼저 생기므로 `RqaAgent`에서 받는 값(Harness·Guardrails G3)은 선택 props다.
- 스택 사이 값은 CDK props로만 넘긴다. `RqaObservability`·`RqaSecurity`는 이름 규칙 ARN·SSM `/rqa/infra/*`로만 참조. 앞 스택 값의 이름은 바꾸지 않는다 — 받은 05 §4.
- `RqaData → RqaAgent` props: Cognito User Pool ID·SPA 클라이언트 ID(D-100)와 시크릿 ARN `readonly`·`logwriter` 둘(1차). Q13부터 `logwriter`만(D-102).
- CDK `phase` context는 P01~P09 동안 `1`, 처음 시작하는 Q PR이 기본을 `2`로 올린다 — 받은 13 §4 · D-102. 기능 스위치(받은 05 §2.2)는 `13-infra-security-ops.md`.
- 2차에 구조가 바뀌는 곳은 하나: 도구가 Runtime 안 함수에서 Gateway 뒤 Lambda 2개로 옮겨 간다(같은 `impl.py`, Q13). 나머지는 덧붙이기.

1차 임시 예외와 2차 해소(받은 13 §4 · 받은 12 #6·#12~#15 · 받은 판단 B4~B7). 바꿀 때 계약은 덧붙이기만 한다.

| 1차 임시 예외 | 2차 형태 | 해소 작업 |
| --- | --- | --- |
| 건수 게이트 없음, KB 적재 후 스모크만(받은 12 #6) | 10% 감소 시 KB 수집 보류 | [2차] Q09 |
| 역할 판정 = FastAPI가 `cognito:groups` 직접 확인(받은 12 #12) | Pre-token Lambda `rqa_role`(Cedar를 쓰는 때부터) | [2차] Q13 |
| Runtime이 Aurora 시크릿 2개(`logwriter`·`readonly`)와 `bedrock:Retrieve`를 가짐(받은 12 #13) | `readonly` 시크릿과 `bedrock:Retrieve`를 빼고 도구 Lambda 2개로 옮긴다. `logwriter`(`query_log` 쓰기)는 남는다 | [2차] Q13 |
| CloudTrail 버킷 SSE-S3, KMS 키는 `RqaData`(받은 12 #14) | 2차 최종도 SSE-S3. 키 이동은 `profile = prodlike`일 때만(D-086) | 해소 없음(유지) |

## 2. 기술 스택

### 2.1 스택 표 (확정, D-021)

근거: 받은 02 §3 · 받은 05 §1 · 받은 07 §1·§7·§12 · 받은 08 §0 · 받은 09 §6~§8·§15 · 받은 10 §5·§6 · 받은 12 #9·#16·#20 · `AGENTS.md` 2.1. "확인" 칸은 값이 아니라 배포·설치 때 볼 사실이다.

| 영역 | 선택 | 확인 |
| --- | --- | --- |
| 언어(백엔드) | Python **3.12** — Lambda·Runtime·웹 API·CDK·도구·에이전트·수집·파싱. `.python-version` = `3.12`, 루트 `requires-python = ">=3.12,<3.13"` | |
| 3.9 문법 폴더 | `common/`·`glue/`·`kg/` — Glue Python Shell 지원 버전이 3.9로 알려져 있어서(받은 판단 B13). 규칙과 검증은 2.5절 | Glue 버전(확인 필요) |
| 패키지 관리 | `uv` 작업 공간. 멤버·의존 그룹은 3.2절, `uv.lock` 커밋. 설치는 `uv sync --locked` | |
| lint·format | `ruff check` + `ruff format`(줄 길이 100). 규칙 집합은 7.3절. SPA는 `eslint` + `prettier` | |
| 타입 | `mypy --strict`는 `common/rqa_common`만(`python_version = "3.10"` — mypy 2.x가 3.9를 대상으로 받지 않아서. 3.9 문법은 ruff `py39` 대상과 `make test-py39`가 지킨다, D-109). 나머지는 권장 | |
| 테스트 | `pytest` + `pytest-cov`. 마커 `live`·`aws`·`golden`·`pg`·`py39`(7.2절). AWS 흉내는 `moto` 또는 `rqa_common.adapters.fake`. SPA는 vitest | |
| 계약 | JSON Schema(draft 2020-12) `contracts/*.schema.json`이 원천 + `jsonschema` 검사 + Pydantic v2 모델 `rqa_common.schemas`(받은 12 #9). 생성기는 두지 않는다(D-026) | |
| IaC | AWS CDK(Python) 앱 1개 `infra/cdk/`: `aws-cdk-lib`·`constructs`, cdk-nag(P01부터 경고만, 게이트는 Q17), AgentCore L2 alpha 패키지 | 패키지 이름(배포 때 문서 확인) |
| 실행 | Step Functions + Lambda(Python zip 또는 컨테이너, ARM64) + Glue Python Shell(Data API만, Glue Connection 없음) | |
| 에이전트 | Strands(`strands-agents`) + Bedrock AgentCore Runtime(`bedrock-agentcore`의 `BedrockAgentCoreApp`, 컨테이너 ARM64) [1차 P06] → 내부 6노드 `query`·`router`·`evaluate`·`compose`·`verify`·`review` [2차 Q12, D-053] · Gateway(MCP) + Policy(Cedar) [2차 Q13] · Guardrails·Memory [2차 Q14] | 버전은 2.3절 |
| 모델 | Claude 5.5 Haiku·Sonnet·Opus(글로벌 추론 프로파일). 노드 시작값: `query`·`router`·`compose` Haiku(조합은 P08에서 Sonnet과 한 번 견준다, D-057) · `grader` Opus · `evaluate` Haiku [2차]. ID는 코드에 없다. 정본은 `config/models.yaml`(기본값·허용 목록)이고 SSM `/rqa/models/{node}`는 배포 때 그 값으로 만든다. 바꾸려면 `models.yaml`을 PR로(D-100) | 프로파일 ID(확인 필요) |
| 임베딩·검색 | Titan Text Embeddings V2 1024차원 · Bedrock KB + Aurora pgvector · HYBRID · 청킹 NONE | |
| 리랭크 | 도쿄 Cohere Rerank 3.5(`bedrock-agent-runtime:Rerank`). 리전·모델 ARN은 환경 변수 `RQA_RERANK_REGION`·`RQA_RERANK_MODEL_ARN`으로 받는다 [2차 Q11] | |
| LLM 접근 | `provider = bedrock`만(Strands `BedrockModel` + `LLM` 포트). 모델 허용 목록 대조는 P06(`rqa_common.models`), LiteLLM 계층은 R11(D-060). 호출에 `temperature`를 보내지 않는다(D-096) | |
| 그래프 | Aurora `kg.node`·`kg.edge` + 재귀 CTE로 직접 구현. Neptune·KB GraphRAG·OWL 안 씀 | |
| 파싱 | 법령·행정규칙 API XML · eCFR XML(`law_cfr`는 enum 값과 합성 픽스처만, 어댑터는 입력에 21 CFR 행이 생길 때 — D-103) · kordoc(HWP5·HWPX·PDF, Node 필요) · pdfplumber · `html` 어댑터(받은 12 #20) · Textract [2차 Q06] | |
| MCP | MCP Python SDK(`mcp`) 버전 고정. 2.x면 `from mcp.server.mcpserver import MCPServer` — 받은 문서의 "FastMCP"는 이 클래스를 뜻한다(받은 12 #16) | SDK 버전(확인 필요) |
| 웹 API | FastAPI(prefix `/api`) 컨테이너 + Lambda Web Adapter(LWA) + Function URL `RESPONSE_STREAM` | |
| SPA | Vite + React + TypeScript · TanStack Query · React Router · Amplify Auth v6 + `sessionStorage`(D-064) · 마크다운(HTML 끔) + DOMPurify(표만) · `json-schema-to-typescript` | |
| Node | **24.22.2 고정**(`.nvmrc`·Dockerfile `node:X.Y.Z`·CI `node-version-file`), 하한 24.22.1, npm 12.2.1 이상, 떠다니는 태그 금지, 설치 스크립트 의존성은 `allowScripts`에 사람 승인. 쓰는 곳: SPA 빌드 · CDK CLI와 jsii 런타임(`aws-cdk-lib`는 Node가 있어야 돈다 — `make synth`·`infra/cdk/tests`) · 파싱 컨테이너(kordoc) · Markdown 검사. kordoc이 안 돌면 멈추고 사람에게 묻는다(D-041) | kordoc 동작(확인 필요) |
| DB 테스트 | PR CI의 PostgreSQL(pgvector) 서비스 컨테이너 + 어댑터 `rqa_common/adapters/pg_local.py`(`psycopg`). 마커 `pg`, AWS 호출 0(D-050) | |
| 관찰 | CloudWatch Logs 14일 + EMF 지표(네임스페이스 `RQA`) · trace는 OTEL(있으면) | |
| 로컬 | docker compose · `llm-proxy` · 어댑터 `anthropic_api`·`subscription`·`pgvector`·`minio` [3차 R17] | |

### 2.2 P00에서 하는 일

스택은 확정됐다(D-021). P00은 스택을 다시 묻지 않고 파일을 만든다. 버전 핀만 P00에서 설치 시점 값으로 정해 `uv.lock`·`Makefile`·2.3절에 적는다.

| 항목 | 내용 |
| --- | --- |
| 진행 | `AGENTS.md` 6절 흐름(D-106). 계획은 "확정값 확인 + 버전 핀"만 다룬다. 계획 승인·구현 지시는 사람이 한다(`14-delivery-plan.md` 9절) |
| 함께 만드는 것 | 11.1절 "P00 산출물" 표 전부: 매니페스트·빌드 설정 · CI 잡 `build-test`·`py39`(기존 `ci.yml`에 더한다, `policy`·`pr-rules`는 그대로) · Dependabot `uv` 생태계 · `.gitignore` 보강 · `.env.example` |
| 같은 PR에서 고치는 문구 | `AGENTS.md` 2절(스택 확정)·5절(검사 명령) · `CONTRIBUTING.md` 7절과 `ci.yml` 주석의 브랜치 `chore/ci-build-test` → P00 PR(`feat/p00-kickoff`) · `docs/guide/github-settings.md` 필수 검사 목록 |
| 값이 달라지면 | 버전·이름이 이 문서와 다르게 정해지면 같은 PR에서 이 문서를 고친다(D-018) |

### 2.3 버전 고정과 확인 시점

| 대상 | 고정 방법 | 확인 시점 | 근거 |
| --- | --- | --- | --- |
| Python 3.12 | `.python-version`·`pyproject.toml`, Lambda 런타임·컨테이너 베이스(태그 + digest) | P00 | 받은 02 §3 |
| `uv` | `[tool.uv] required-version` + CI `setup-uv`(Action SHA·`version` 고정) | P00 | D-021 |
| `ruff`·`mypy`·`pytest`·`import-linter`·`pydantic` v2·`jsonschema` | `uv.lock`(`dev` 그룹·`common`) | P00 | D-021 |
| Glue용 3.9 의존성 | `common/constraints-glue.txt`(3.9 venv 테스트와 Glue `--additional-python-modules`가 같은 파일을 쓴다) | P00 · 실제 Glue 버전은 P05 배포 | 받은 02 §3 · 받은 판단 C3 · D-026 |
| `strands-agents==1.x.y` · `bedrock-agentcore` | `uv.lock`(`agent` 그룹) | P06 | 받은 02 §3 · 받은 09 §8 |
| `mcp` | 고정. 2.x면 `MCPServer` | P06(고정) · 사용은 Q13·R17 | 받은 12 #16 |
| kordoc · pdfplumber · amazon-textract-textractor | kordoc은 `ingest/parse/package-lock.json`, Python 쪽은 `uv.lock`(`parse` 그룹). `parser_version` 규칙은 `07-parse-ingest-kb.md`(D-039) | P04 · textractor는 Q06 | 받은 02 §3 · 받은 07 §7 |
| AWS CDK CLI | `infra/cdk/package.json`의 `aws-cdk` 정확한 버전 + 잠금 파일. `npm ci` 뒤 `npx cdk`로 실행(전역 설치 안 함, D-102) | P01 | 받은 02 §3 · 받은 05 §6.1 · `13-infra-security-ops.md` 1절 |
| `aws-cdk-lib`·`constructs`·AgentCore L2 alpha | `uv.lock`(멤버 `infra/cdk`). alpha 패키지 이름은 배포 때 문서 확인 | P01 · P06 | 받은 05 §1 |
| Node 24.22.2 · npm 12.2.1 이상 | `.nvmrc`·Dockerfile·CI. SPA `package.json`의 `engines`(경고만, `engine-strict` 없음 — D-119, H-89) | P00(CI) · P04(파싱 이미지) · P07(SPA) | `AGENTS.md` 2.1 |
| LWA·베이스 이미지 | 태그 + digest. 떠다니는 태그 금지 | P04 · P06 · P07 | `AGENTS.md` 2.1 |
| 모델 ID(글로벌 추론 프로파일) | `config/models.yaml`(정본, 배포 때 SSM을 그 값으로 만든다 — D-100). 콘솔에서 확인한 값만 | P06 배포 전 | 받은 09 §7 |
| GitHub Action | 전체 커밋 SHA | P00 | `CONTRIBUTING.md` 7절 |

P00에서 정한 핀(설치 시점 값, D-109):

| 묶음 | 값 |
| --- | --- |
| 도구 | `uv` 0.11.32(`required-version = ">=0.11.32,<0.12"`, CI `setup-uv` `version`) · CPython 3.12.13 · 3.9.25(uv 관리 Python) |
| `dev` 그룹(`pyproject.toml`) | `ruff==0.17.6` · `mypy==2.4.1` · `pytest==9.2.0` · `pytest-cov==7.1.0` · `import-linter==2.17` · `jsonschema==4.26.0` · `pip-audit==2.10.1` · `pyyaml==6.0.4` · `types-pyyaml==6.0.12.20261122` |
| `rqa-common`(3.12, `uv.lock`) | `pydantic` 2.14.4(선언 `>=2.10,<3`) · 추가 묶음 `yaml`·`aws`·`pg` |

P01에서 정한 핀(설치 시점 값, D-110):

| 묶음 | 값 |
| --- | --- |
| `rqa-cdk`(멤버 `infra/cdk`, 루트 그룹 `cdk`) | `aws-cdk-lib==2.278.0` · `constructs==10.8.1` · `cdk-nag==3.1.0` |
| CDK CLI(`infra/cdk/package.json` + `package-lock.json`) | `aws-cdk` 2.1149.0. `engines`는 Node `>=24.22.1`·npm `>=12.2.1`(경고만, `engine-strict` 없음) |
| `dev` 그룹 추가 | `psycopg[binary]==3.3.9`(`pg` 테스트) |
| CI `pg` 서비스 이미지 | `pgvector/pgvector:0.8.7-pg16@sha256:484e8380…`(전체 digest는 `ci.yml`, 손으로 올린다) |
| Aurora 엔진 | context `aurora_engine_version` 기본 `16.6`(0 ACU·Data API 지원 여부는 첫 배포에서 확인, H-57) |
| 3.9(`common/constraints-glue.txt`) | `pydantic==2.13.5` · `pydantic-core==2.46.5` · `pyyaml==6.0.3` · `typing-extensions==4.16.0` · `typing-inspection==0.4.2` · `annotated-types==0.7.0`. 3.9 venv의 pytest는 `8.4.2`(pytest 9는 3.9를 받지 않음, `Makefile` `PY39_PYTEST`) |
| GitHub Action | `astral-sh/setup-uv` v9.0.0 · `actions/checkout` v7.0.1 · `actions/setup-node` v7.1.0(전체 SHA는 `ci.yml`) |

P04에서 정한 핀(설치 시점 값, D-114): 그룹 `parse` — `defusedxml==0.7.1` · `jsonschema==4.26.0` · `kordoc==0.2.1`(SDK) · `pdfplumber==0.11.11` · `pyyaml==6.0.4`, Node 엔진 `kordoc` 4.25.45(`ingest/parse/package.json`·`package-lock.json`), 컨테이너 베이스 `public.ecr.aws/lambda/python:3.12.2026.11.19.01-arm64` · `node:24.22.2-bookworm-slim` · `ghcr.io/astral-sh/uv:0.11.32`(빌드 단계만, 모두 digest는 Dockerfile).

P07에서 정한 핀(설치 시점 값, D-119): 멤버 `web/api`(그룹 `web`) — `fastapi==0.165.2` · `httpx==0.29.0` · `jsonschema==4.26.0` · `pyjwt[crypto]==2.15.1` · `uvicorn==0.55.0`, 이미지 Lambda Web Adapter `public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0-aarch64`(digest 고정). SPA(`web/spa/package.json` 정확한 핀 + `package-lock.json`) — `react`·`react-dom` 19.3.1 · `react-router` 8.5.3 · `@tanstack/react-query` 5.108.5 · `aws-amplify` 6.22.2 · `react-markdown` 10.1.0 · `dompurify` 3.5.1 · `vite` 8.4.1 · `typescript` 6.0.3(`typescript-eslint` 8.74가 6.1 미만만 받음) · `vitest` 5.1.2 · `eslint` 9.39.5(`eslint-plugin-jsx-a11y` 6.10.2가 ESLint 9까지만 받음) · `jsdom` 31.0.1 · `vitest-axe` 0.1.0 · `json-schema-to-typescript` 16.0.0.

P02에서 정한 핀(설치 시점 값, D-112): 그룹 `collect` — `defusedxml==0.7.1` · `jsonschema==4.26.0` · `pdfplumber==0.11.11` · `pyyaml==6.0.4` · `urllib3==2.8.0`(boto3는 Lambda 런타임 것). `dev` 그룹 추가 — `moto[dynamodb,s3,stepfunctions]==5.2.6` · `boto3`.

Q03에서 정한 핀(설치 시점 값, D-139): 그룹 `browser` — `awslambdaric==4.2.3` · `jsonschema==4.26.0` · `playwright==1.65.3` · `pyyaml==6.0.4`, 컨테이너 베이스 `mcr.microsoft.com/playwright/python:v1.65.3-noble-arm64`(Ubuntu noble · Python 3.12 · Chromium, digest는 Dockerfile) · `ghcr.io/astral-sh/uv:0.11.32`(빌드 단계만). Playwright 이미지 버전과 `playwright` 핀은 같아야 한다(같은 PR에서 손으로, `tests/unit/ingest/test_browser_image.py`가 검사).

Dependabot(`.github/dependabot.yml`, 대상 `develop`): P00 `uv`(`/`) · P04 `docker`·`npm`(`/ingest/parse`) · P06 `docker`(`/agent`) · P07 `npm`(`/web/spa`)·`docker`(`/web/api`) · Q03 `docker`(`/ingest/collect/browser`, Playwright 이미지는 digest만 — 버전은 `playwright` 핀과 함께 손으로). `node`·`python` 이미지는 major·minor 올림을 무시한다(Node 고정 정책).

### 2.4 쓰지 않는 것

NAT Gateway·IGW·인터페이스 엔드포인트 · OpenSearch · Neptune · Aurora DSQL · ECS/Fargate · ALB · WAF(dev에서는 안 씀, `prodlike`에서 켬 — 받은 05 §7) · BDA · LibreOffice · PyMuPDF(AGPL) · HWPX XML 직접 파싱 · 장기 액세스 키(IAM 사용자) · Bedrock Prompt Management(D-060) — 받은 02 §6.

의존성 게이트(P00, CI 잡 `build-test`의 `audit` 단계 = `make audit`): `uv export --no-emit-workspace` 결과를 `pip-audit`로 검사하고, 금지 패키지(`pymupdf` 등 위 목록)나 AGPL·GPL 라이선스 패키지가 있으면 실패한다(`scripts/check_deps.py`가 설치된 패키지의 메타데이터를 본다. LGPL은 허용, 예외는 그 파일의 `ALLOW`에 사유와 함께, D-109). 네트워크가 필요해 `make check`에는 넣지 않는다.

### 2.5 3.9 문법 규칙과 검증 (`common/`·`glue/`·`kg/`)

- 모든 파일 첫 줄 `from __future__ import annotations`.
- `match` 금지, 런타임 `X | Y` 타입 검사 금지. Pydantic 모델·dataclass 칸은 `Optional[...]`·`Union[...]`로 쓴다(Pydantic이 주석을 실행 때 평가한다).
- 쓰지 않는 3.10 이상 기능: `StrEnum`(대신 `class X(str, Enum)`) · `dataclass(slots=True)` · `tomllib` · `datetime.UTC` · `zip(strict=...)`.
- `ruff`: 이 세 폴더는 `per-file-target-version = "py39"`, `[tool.ruff.lint.pyupgrade] keep-runtime-typing = true`(자동 고침이 `Optional`을 `X | Y`로 바꾸지 않게). 설정 키 이름은 P00에서 설치한 ruff 버전으로 확인한다(추정).
- 3.9 런타임 검증(D-026): uv 작업 공간은 멤버 `requires-python`의 교집합(3.12)으로만 잠그므로(추정, uv 문서 기준) 작업 공간 밖에서 돌린다. `make test-py39` = `uv build --package rqa-common` → 3.9 venv에 휠 + `common/constraints-glue.txt` + pytest 설치 → `pytest -m py39`. 대상 테스트 모듈은 `pytestmark = pytest.mark.py39`를 단다(`rqa_common`·`kg`·`glue`만 import하는 테스트). CI 잡 `py39`.
- Glue의 실제 Python이 3.11 이상으로 확인되면 `chore` PR 하나로 타깃과 이 규칙을 그 버전으로 올린다. 3.9면 유지한다.

## 3. 리포 폴더 정본 트리

근거: 받은 02 §1 · 받은 01 §3 · 받은 13 §5 · `inputs/README.md` 2절. 받은 트리의 폴더 이름은 그대로이고 계약이다(이름을 바꾸지 않는다).

### 3.1 트리

`[ ]` 안은 내용을 처음 채우는 작업이다. 빈 폴더 골격은 모두 P00이 `.gitkeep`으로 만든다(폴더 설명은 `agent-docs/INDEX.md` 한 곳에 적는다).

```text
aidlc_workshop/                  # 받은 문서의 rqa/ 자리(D-015)
├─ common/                       # 패키지 rqa_common(5절) [P00 → P01 · P02 · P03 · P05 · P06]
│  ├─ pyproject.toml · constraints-glue.txt
│  └─ rqa_common/                # envelope · errors · aurora · models · logging · codes · ports.py · adapters/
│                                # + ids · s3keys · enums · schemas · config · dates · collect_result · py.typed
├─ kg/                           # ids.py(받은 08 §1) [P05] · kg_schema.yaml · reg_vocab.yaml · topics.yaml · cite_patterns.yaml
│                                # · tbox.py · graph_sql.py · lint.py [Q10] · presence.json(적재가 만듦) · tests/
├─ tools/
│  ├─ search/                    # impl.py + handler.py(Lambda) + mcp.py [1차 impl.py P06 → 2차 Q11 · handler·mcp Q13]
│  ├─ graph/                     # 같은 구조. revision_chain 진입 함수·1차 SQL은 impl.py [P06], SQL 문자열은 Q10에 kg/graph_sql.py로
│  └─ gateway_tools.json         # 도구 스키마·설명문 정본 [1차 3종 P06 → 2차 10종 Q13]
├─ agent/                        # app.py(진입점) · flow.py · verify.py · evidence.py · tools_local.py · ports.py · nodes/
│                                # · prompts/(+ versions.lock) [1차 P06] · graph.py [2차 Q12] · Dockerfile
├─ ingest/
│  ├─ collect/                   # 수집 Lambda 4개(handlers/) + manual_put.py [P02 → Q02 · Q03 · Q04 · Q05]
│  │                             # · browser/(렌더·Playwright 어댑터·Dockerfile) [Q03]
│  ├─ manifest/                  # 매니페스트 검사 Lambda [P05, 받은 07 §8-2]
│  ├─ parse/                     # 파싱 컨테이너(Dockerfile: Python + Node + kordoc, package-lock.json) [P04 → Q06 · Q07]
│  ├─ compare/                   # Map B [2차 Q08]
│  └─ sfn/                       # collect.asl.json [P02] · ingest.asl.json [P05]
├─ glue/                         # load.py(1차 진입점) · abox_load.py · curated_build.py [P05 → Q08] · kg_propose.py [Q10]
├─ web/
│  ├─ api/                       # FastAPI(prefix /api) app/ · tests/ · pyproject.toml · Dockerfile(LWA) [P07 → Q15 · Q19]
│  └─ spa/                       # Vite + React + TypeScript · config.example.json [1차 채팅·CSV P07 → 2차 화면 Q15 · Q19]
├─ contracts/                    # *.schema.json · tool_outputs/*.schema.json · examples/(ids.json · sse/) [P00, 이후 MINOR 추가만]
│                                # · examples/history/ [처음 MINOR를 올리는 PR, D-103]
├─ config/                       # 있음(D-015): targets_public.csv · s1_sample.csv · targets_notes.md
│                                # + thresholds.yaml[P00] · sources.yaml · s1_must.csv · golden_docs.csv · agency_groups.yaml[P02]
│                                # · clause_rules.yaml[P04] · models.yaml[P05 kb_embedding → P06 노드, D-115]
│                                # · runtime.{local,hybrid-kb,aws}.yaml [1차 aws P06 / 3차 local·hybrid-kb R17]
├─ infra/cdk/                    # CDK 앱 [P01 Security·Network·Data → P02 Ingest → P05 KB·적재 → P06 Agent → P07 Web → Q18 Observability]
├─ db/migrations/                # {YYYYMMDD}_{NNNN}_{이름}.sql + _rollback.sql [P01에 1차 테이블, 뒤 작업은 테이블·컬럼·인덱스 덧붙이기]
├─ tests/
│  ├─ unit/                      # AWS 없이(가짜 어댑터·moto). PR CI [P00부터 모든 작업]
│  ├─ fixtures/                  # 직접 쓴 짧은 글. kg_temporal/(시점 픽스처 한 벌) [P05 · P06 · Q10]
│  ├─ golden/                    # qa/qa_gold.jsonl · dates/dates_gold.csv · parse/ · schema/ · check_gold.py
│  │                             # [qa·dates·parse 형식 P08 / parse CI Q07. 원문은 발췌·합성 규칙(D-101)]
│  └─ live/                      # 실사이트·실AWS, 수동만 [P02부터]
├─ eval/                         # 골든셋 실행기 · prompts/grader.md · baselines/ · convert_v01.py [P08] · sample_s1.py[P02]
│                                # · kb_smoke.py · smoke_queries.yaml[P05] · invariants.py[P08] · out/(커밋 안 함) · promptfoo-injection.yaml[2차 Q16]
├─ local/                        # llm-proxy · pipeline(로컬 SF 대체) [3차 R17]
├─ build/                        # make build-lambdas 산출물(커밋 안 함) [P02]
├─ docs/                         # 있음. 사람용: overview.md · STRUCTURE.md · guide/ · worklog.md[P00]
├─ inputs/                       # 있음. 받은 설계 묶음·골든셋 원본(보존, 고치지 않음, D-104)
├─ agent-docs/                   # 있음. 에이전트용: PROGRESS · DECISIONS · INDEX · design/(이 기준선)
├─ archive/ · scripts/ · .githooks/ · .github/ · .vscode/    # 있음. 리포 운영(scripts/ops/backup.py 반출·복원 [P05])
├─ Makefile · pyproject.toml(작업 공간 루트) · uv.lock · .python-version · .env.example  # [P00]
├─ .dockerignore                                                      # [P04]
└─ compose.yaml · compose.gpu.yaml(이후)                               # [3차 R17]
```

- 공통 코드는 `common/rqa_common` 하나. Lambda·Runtime·Glue마다 사본을 만들지 않는다. 이미지·zip에는 빌드 때 휠로 넣는다.
- 도구 함수 하나 = 진입점 둘(`handler.py` Lambda, `mcp.py`). 1차는 Runtime이 `impl.py`를 직접 import한다.
- 패키지별 테스트는 그 폴더에 둔다: `kg/tests/` · `web/api/tests/` · `web/spa/tests/` · `infra/cdk/tests/`(받은 11 §8 · 받은 05 §1). `rqa_common`·`ingest`·`tools`·`agent`·`glue`·`eval` 테스트는 `tests/unit/`.
- 비공개 데이터·기존 시스템 코드는 넣지 않는다. 수집 원문(`raw/`·`parsed/`·`curated/`)은 S3에만, 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만(받은 13 §2).
- `.gitignore` P00 보강: `*수집 대상*.csv` · `*ref*list*.csv` · `*.local.json` · `eval/out/` · `build/lambda/` · `.ruff_cache/` · `.pytest_cache/` · `.mypy_cache/` · `.coverage` · `htmlcov/` · `*.egg-info/`. 평가 결과 폴더는 `eval/out/`이다(받은 P08의 `eval/results/`가 아니다 — 받은 prompts README §4).
- `.editorconfig` P00 보강: `[*.py] indent_size = 4` · `[Makefile] indent_style = tab`(지금은 모든 파일이 공백 2칸이다).
- `.mcp.json`은 만들지 않는다(`AGENTS.md` 3절: MCP는 꺼 둔 상태가 기본). 로컬 tools-mcp가 필요해지는 R17에서 다시 본다.
- 워크플로는 기존 `ci.yml`에 잡을 더한다(`pr.yml`은 만들지 않는다). 새 파일은 `parse-ci.yml`(Q07) · `eval.yml`·`cd.yml`(Q17)뿐이다(D-025).

### 3.2 import 루트·작업 공간·import 방향

| 항목 | 규칙 |
| --- | --- |
| import 루트 | 리포 루트. `kg`·`tools`·`agent`·`ingest`·`glue`·`eval`은 `__init__.py`가 있는 루트 아래 패키지다(`python -m agent.app`, `from tools.search import impl`, `from kg import ids`). pytest `pythonpath = ["."]` |
| uv 작업 공간 멤버 | 실제 패키지 셋만: `common`(`rqa-common`, `requires-python = ">=3.9"`, P00) · `infra/cdk`(`rqa-cdk`, P01) · `web/api`(P07). 루트는 `[tool.uv] package = false` |
| 의존 그룹 | 루트 `[dependency-groups]`: `dev`(P00) · `collect`(P02) · `parse`(P04) · `manifest`·`glue`(P05) · `agent`(P06) · `eval`(P08) · `reason`(Q01) · `browser`(Q03) · `tools`(Q13). 배포 산출물마다 `uv export --only-group <그룹>`으로 의존성을 뽑는다(3.3절) |
| `rqa_common` 의존성 | 본체는 `pydantic`만. 선택 extra `aws`(`boto3`) · `yaml`(`pyyaml`) · `pg`(`psycopg`). Lambda zip을 작게 유지한다 |
| import 방향(D-026) | `rqa_common` ← `kg` ← `tools`·`glue`·`ingest` ← `agent` ← `eval`. `web/api`는 `rqa_common`(+ `tools`의 `impl`, 그 안에서 `kg`)만 import한다. 역방향 금지. `import-linter`의 `forbidden` 계약으로 `make lint`가 검사한다 |
| 파일 읽기 | `config/*.yaml`·`kg/*.yaml`은 `rqa_common.config.bundle_path(rel)`로만 연다(4.2절). 상대 경로 `open()` 금지 |

### 3.3 배포 산출물

`make synth`는 Docker 없이 돈다(클라우드 세션·CI). zip Lambda는 미리 만든 폴더를 `Code.from_asset`으로, 컨테이너는 이미지 자산으로 건다(합성 때는 빌드하지 않는다).

| 산출물 | 소스 폴더 | 의존성 | 런타임 | 진입점 | 번들 | 작업 |
| --- | --- | --- | --- | --- | --- | --- |
| `AuroraDdl` 커스텀 리소스 Lambda | `infra/cdk/`의 핸들러 + `db/migrations/` + `rqa_common` | `rqa_common[aws]` | Python 3.12 zip · arm64 | `13-infra-security-ops.md` | zip | P01 |
| 수집 Lambda 4개 `rqa-collect-*` | `ingest/collect/` + `config/` + `rqa_common` | 그룹 `collect` | Python 3.12 zip · arm64 | `ingest.collect.handlers.<이름>.handler` | zip | P02 |
| 파싱 Lambda `rqa-parse-lambda` | `ingest/parse/` + `ingest/collect/`(날짜 입력용 본문 추출·`sources.yaml` 로더, D-114) + `config/` + `contracts/` + `rqa_common` | 그룹 `parse` + `package-lock.json`(kordoc) | 컨테이너 arm64(Python 3.12 + Node 24.22.2) | `ingest.parse.handler.handler` | 이미지 `ingest/parse/Dockerfile` | P04 |
| 매니페스트 Lambda `rqa-manifest-lambda` | `ingest/manifest/` + `contracts/` + `rqa_common` | 그룹 `manifest` | Python 3.12 zip · arm64 | `ingest.manifest.handler.handler` | zip | P05 |
| Map B Lambda `rqa-compare-lambda` | `ingest/compare/`(프롬프트 포함) + `glue/` + `kg/` + `config/` + `contracts/` + `rqa_common` | 그룹 `manifest` | Python 3.12 zip · arm64 | `ingest.compare.handler.handler` | zip | Q08 |
| Glue `rqa-load`(2차 `rqa-glue-*` 3종) | `glue/` + `kg/` + `config/` + `rqa_common` 휠 | `common/constraints-glue.txt` | Glue Python Shell(3.9 가정) | `glue/load.py` | 스크립트 + 휠 + `glue`·`kg` zip을 S3 `glue-assets/`에(CDK 자산) | P05 · Q08 · Q10(`kg-propose`) |
| Runtime `rqa_qa_runtime`(역할 `rqa-qa-runtime`, D-118) | `agent/` + `tools/` + `glue/`(근거 자르기 `glue.curated_build`) + `config/` + `contracts/` + `kg/`(Q10부터 도구가 `kg.graph_sql`·`kg.tbox`를 씀, D-153 ④ — D-116의 "`kg/`는 쓰지 않음"을 바꿈) + `rqa_common` | 그룹 `agent` | 컨테이너 arm64(Python 3.12) | `agent/app.py`(`BedrockAgentCoreApp`) | 이미지 `agent/Dockerfile` | P06 |
| 웹 API `rqa-web-api` | `web/api/` + `tools/`(impl) + `kg/` + `config/` + `rqa_common`(D-102) | 멤버 `web/api` | 컨테이너 arm64 + LWA | `web/api/rqa_web/`의 FastAPI 앱(번들 루트 `/opt/rqa`, D-119) | 이미지 `web/api/Dockerfile` | P07 |
| SPA | `web/spa/` | `package-lock.json` | Node 24.22.2로 빌드한 정적 파일 | — | `vite build` → `BucketDeployment` + `/config.json` | P07 |
| 도구 Lambda `rqa-tools-search`·`rqa-tools-graph` | `tools/` + `kg/` + `config/` + `rqa_common`(D-102) | 그룹 `tools` | Python 3.12 zip · arm64 | `tools.search.handler.handler` · `tools.graph.handler.handler` | zip | Q13 |
| 2차 추가 | 사유 요약 Lambda `rqa-collect-reason`(Q01, 수집 묶음 `build/lambda/collect`를 같이 씀 — D-121) · `rqa-compare-lambda`(Q08) | 그 작업에서 그룹 추가 | — | — | — | Q01 · Q08 |
| 브라우저 Lambda `rqa-collect-browser` | `ingest/collect/`(`browser/`·`handlers/browser.py`) + `config/` + `contracts/` + `rqa_common` | 그룹 `browser` | 컨테이너 arm64(Playwright 이미지의 Python 3.12 + Chromium + 한글 폰트, `awslambdaric`) | `ingest.collect.handlers.browser.handler` | 이미지 `ingest/collect/browser/Dockerfile` | Q03 |

번들 규칙:

- zip: `make build-lambdas`가 `uv export --only-group <그룹>` → `uv pip install --target build/lambda/<이름> --python-platform aarch64-manylinux_2_28 --python-version 3.12 --only-binary :all:`(pillow — pdfplumber 의존 — 에 manylinux2014 aarch64 휠이 없어 2_28. Lambda python3.12는 AL2023·glibc 2.34, D-112) + `rqa_common` 휠 설치 + 소스 폴더를 **리포 경로 그대로** 복사한다(`build/lambda/<이름>/ingest/collect/…`). 경로를 보존하지 않으면 `tools/search/mcp.py`가 `mcp` SDK를 가린다. `make synth`는 `build-lambdas`에 의존한다. 구현은 `scripts/build_lambdas.py`(번들 표 `BUNDLES`, P02는 4개 함수가 같이 쓰는 `build/lambda/collect` 1개, 데이터 파일 `config/*.yaml`·`config/*.csv`·`contracts/*.schema.json`), `--sources-only`는 의존성 없이 소스만(CDK 테스트용, D-112).
- 컨테이너: 빌드 컨텍스트는 리포 루트 + `-f <폴더>/Dockerfile`. 루트 `.dockerignore`와 CDK 자산 `exclude`로 그 이미지가 쓰는 폴더만 넣는다(커밋마다 이미지 해시가 바뀌지 않게). 이미지 안 경로도 리포 구조를 보존하고 번들 루트는 `RQA_BUNDLE_ROOT=/var/task`(Dockerfile `ENV`, D-102)다.
- Glue: 데이터 파일(`config/*.yaml`·`kg/*.yaml`)을 zip 안에서 읽을 수 있는지는 확인 필요다. 안 되면 `--extra-files`로 넘긴다(P05 배포에서 확정, `bundle_path()` 한 곳만 바뀐다).
- 이미지 빌드(`make build-images`)는 사람이 한다. 에이전트는 Dockerfile 정적 검사까지.

## 4. 이름·태그·설정 주입

근거: 받은 02 §2.1~§2.3 · 받은 05 §2·§4·§5.3 · 받은 판단 B15.

### 4.1 리소스 이름

| 대상 | 규칙 | 예 |
| --- | --- | --- |
| AWS 리소스 | 접두사 `rqa-`, 소문자·하이픈. 새 리소스는 `rqa-{영역}-{역할}`(종류 접미사 없음). 받은 이름(`rqa-parse-lambda`·`rqa-manifest-lambda`·`rqa-load` 등)은 그대로 둔다 | `rqa-registry`, `rqa-collect-download` |
| 전역 유일 이름(S3) | `rqa-{용도}-{account}` | `rqa-data-{account}`, `rqa-web-{account}` |
| CDK 스택 | `Rqa{이름}` | `RqaData` |
| IAM 역할 | 받은 05 §5 이름 그대로 | `rqa-tool-lambda` |
| 시크릿 | `rqa/{이름}` | `rqa/aurora-etl` |
| SSM | `/rqa/{영역}/{키}`(4.4절) | `/rqa/models/compose`, `/rqa/infra/data_bucket` |
| 로그 그룹 | 서비스 기본 경로(`/aws/lambda/rqa-*`, `/aws-glue/*`) | |
| CloudWatch 지표 네임스페이스 | `RQA` | |
| DB 사용자 | `rqa_{역할}` (받은 03 §4) | `rqa_readonly` |
| 환경 변수 | `RQA_` + 대문자 | `RQA_DATA_BUCKET` |

- 이름 규칙은 CDK `rqa_cdk/naming.py` 한 곳, 태그는 `rqa_cdk/tags.py` 한 곳에서 만든다(받은 05 §1).
- 함수 이름과 역할 이름이 같은 것(`rqa-parse-lambda`·`rqa-manifest-lambda`)은 리소스 종류가 달라 충돌하지 않는다(받은 05 §5.3).
- 실제 계정 ID·버킷·도메인 값은 리포에 쓰지 않는다. `{account}`는 자리표시이고 예시 계정은 `111111111111`만 쓴다.

태그(모든 리소스, CDK `Tags.of(app)`):

| 키 | 값 |
| --- | --- |
| `project` | `rqa` — 비용 할당·정리 확인의 기준 |
| `layer` | `RqaSecurity`·`RqaNetwork`·`RqaObservability` = `common` · `RqaData` = `data` · `RqaAgent` = `agent` · `RqaWeb` = `web` · `RqaIngest` = `ingest`(수집 Lambda·수집 SF는 `collect`, 파싱 Lambda는 `parse`로 덮어쓴다) · 평가 리소스 = `eval` |
| `env` | `dev` 등 |

### 4.2 설정값 주입 (하드코딩 금지)

| 값 | 어디서 | 코드에서 읽는 법 |
| --- | --- | --- |
| 계정·리전·환경·켤 기능 | CDK context(받은 05 §2) | CDK만 |
| 리소스 이름·ARN(버킷·테이블·클러스터·시크릿·KB·Runtime) | CDK가 Lambda·Runtime·Glue 환경 변수(Glue는 작업 인자)로 주입 | `rqa_common.config.settings()` |
| 모델 ID | 정본 `config/models.yaml`(기본값·허용 목록). 배포 때 SSM `/rqa/models/{node}`를 그 값으로 만든다(D-100) | `rqa_common.models.get_model(node)` |
| 수집 대상·날짜 패턴·파싱 규칙 | `config/sources.yaml`·`clause_rules.yaml`(Git, 배포 번들) | 각 모듈 로더(`bundle_path()`로 연다) |
| 비밀값(법령 API 키·DB 비밀번호·M2M 시크릿) | Secrets Manager | `boto3`로 실행 때 읽음. 환경 변수·로그에 값 금지 |
| 로컬·하이브리드 전환 | `config/runtime.{profile}.yaml` + `RQA_RUNTIME_PROFILE` | `rqa_common.ports.runtime()` |
| 숫자 기준(시작값) | `config/thresholds.yaml` 한 곳. 키 `{영역}.{이름}`, 중간 묶음이 필요하면 `{영역}.{묶음}.{이름}`(예 `agent.timeout_s`·`aurora.resume_retries`·`eval.gate.*`, `00-conventions.md` 5절 · D-102) | `rqa_common.config.thresholds()` |
| 번들 안 파일 경로 | `RQA_BUNDLE_ROOT`(기본: Lambda `/var/task`, 로컬은 리포 루트) | `rqa_common.config.bundle_path(rel)` |

- 코드에 쓰지 않는 것: 계정 ID · 리전 · ARN · 버킷·테이블·시크릿 이름 · 모델 ID. 리전 문자열은 CDK `Ctx` 기본값 한 곳에만(받은 P01). 도쿄 리전도 `Ctx`의 `rerank_region`에서 환경 변수로 넘긴다.
- `settings()`: 칸은 전부 선택이고, 읽을 때 값이 없으면 `ConfigError`를 낸다("쓰는 곳만 주입"과 맞춘다). `.env`를 자동으로 읽지 않는다.
- Glue: 작업 인자 이름을 환경 변수와 같게 한다(`--RQA_DATA_BUCKET`). 진입점이 인자를 `os.environ`에 넣은 뒤 `settings()`를 부른다.
- 로컬 스크립트(평가·`manual_put.py`·스모크): 사람이 `make env`로 `.env`를 만든다. 값 원천은 SSM `/rqa/infra/*`이고(`--outputs-file`에 기대지 않는다) 시크릿 ARN은 이름 규칙 `rqa/aurora-{역할}`로 조회한다. 셸에서 `set -a; . ./.env`로 올린다.
- `allowed_accounts` 밖 계정이면 synth 단계에서 실패한다. `cdk.json`에는 계정 값을 두지 않는다(받은 05 §0·§2.1).
- 받은 문서에 (확인 필요)인 AWS 속성 이름은 추측하지 않고 `TODO(확인 필요)` 주석 + 설정값으로 뺀다(받은 02 §6).
- `thresholds()`: 모르는 키를 읽으면 `ConfigError`(오타가 조용히 기본값이 되지 않게). 값을 바꾸면 `docs/worklog.md`에 값과 이유 한 줄.
- `thresholds.yaml` 키 영역과 시작값의 정본 문서(파일·로더는 P00, 키는 그 영역의 작업이 더한다): `aurora.*`(이 문서) · `collect.*`·`dates.*`·`reason.*`(`06-collect-dates.md`) · `parse.*`·`load.*`·`kb.*`·`ingest.*`(`07-parse-ingest-kb.md`) · `kg.*`(`08-graph.md`) · `search.*`·`agent.*`(`09-retrieval-agent.md`) · `web.*`(`11-web.md` — `web.ping_interval_s` · `web.runtime_connect_timeout_s`·`web.runtime_read_timeout_s`·`web.runtime_total_timeout_s` · `web.confidence_high`·`web.confidence_mid`, P07 · `web.daily_requests_per_sub`, Q18) · `eval.*`·`parse.gold.*`(`12-eval.md` 7.1절) · `ops.alarm.*`(`13-infra-security-ops.md` 8.2절, Q18) · `exp.adopt.*`(`17-experiments.md` 1.2절, 첫 실험 PR)(D-019).

### 4.3 환경 변수 (쓰는 곳만 주입)

| 변수 | 값 | 쓰는 곳 | 순서 |
| --- | --- | --- | --- |
| `RQA_ENV` | `dev`(로컬은 `local`) | 전부 | [1차] |
| `RQA_REGION` | `ap-northeast-2` | 전부 | [1차] |
| `RQA_DATA_BUCKET` | `rqa-data-{account}` | 수집·파싱·Glue · `kg/presence.json` 읽기: Runtime([2차] Q10~Q12) → 도구(Q13~, D-079). 웹은 S3를 읽지 않는다(D-102) | [1차] |
| `RQA_REGISTRY_TABLE` | `rqa-registry` | 수집·파싱·Glue·웹·도구 | [1차] |
| `RQA_AURORA_CLUSTER_ARN` | 클러스터 ARN | Glue·웹·Runtime·도구 | [1차] |
| `RQA_AURORA_SECRET_ARN` | 그 역할의 시크릿 1개 ARN | 위와 같음 | [1차] |
| `RQA_AURORA_READONLY_SECRET_ARN` | 1차 Runtime만(받은 05 §5.3, 받은 12 #13). Q13부터 도구 Lambda로 옮김(Gateway 뒤 Runtime에는 없음, D-163 ⑩) | Runtime(1차) → 도구(Q13~) | [1차] |
| `RQA_AURORA_DATABASE` | `rqa`(클러스터 기본 DB 이름) | Aurora 쓰는 곳 | [1차] |
| `RQA_KB_ID` · `RQA_KB_DATA_SOURCE_ID` | KB 메인 ID · 데이터 소스 ID | Runtime(1차)·도구(2차) · 스크립트 | [1차] P05 |
| `RQA_RUNTIME_ARN` | AgentCore Runtime ARN | 웹 · 평가 | [1차] P06 |
| `RQA_COGNITO_USER_POOL_ID`·`RQA_COGNITO_CLIENT_ID`·`RQA_COGNITO_DOMAIN` | | 웹 · 스크립트 | [1차] P06 |
| `RQA_WEB_URL` · `RQA_COLLECT_SFN_ARN` · `RQA_INGEST_SFN_ARN` | | 스크립트·CI만(Lambda에는 주입하지 않음) | [1차] |
| `RQA_RUNTIME_PROFILE` | `aws` | 전부 | [1차] |
| `RQA_LOG_LEVEL` | `INFO` | 전부 | [1차] |
| `RQA_BUNDLE_ROOT` | 번들 루트(기본 `/var/task`) | 전부 | [1차] P00 |
| `RQA_GIT_SHA` | 빌드한 커밋(zip은 CDK가 환경 변수로, 이미지는 빌드 인자로). 로그 칸 `git_sha` | 전부 | [1차] P02 |
| `RQA_COLLECTOR_CONTACT` | User-Agent 연락처. CDK context `collector_contact`에서만 주입(커밋 금지, D-028) | 수집 | [1차] P02 |
| `RQA_COLLECT_BROWSER` | `on`이면 browser 행을 `rqa-collect-browser`로(feature `playwright`, 기본 `off`). CDK가 수집 Lambda에 넣는다(`06-collect-dates.md` 14.3절, D-139) | 수집 | [2차] Q03 |
| `RQA_COLLECT_HARNESS` | `on`이면 보완 대상 실패를 SF에 돌려 Harness에 묻는다(feature `harness`, 기본 `off`). CDK가 수집 Lambda에 넣는다(`rqa-collect-browser` 제외, `06-collect-dates.md` 14.4절, D-160) | 수집 | [2차] Q05 |
| `RQA_AUTH_MODE` | `fake`는 `RQA_ENV=local`일 때만. 배포 Lambda에 이 변수가 없음을 CDK assertions가 검사 | 웹(로컬) | [1차] P07 |
| `VITE_AUTH_MODE` | `fake`. vite 개발 서버에서만 읽는 SPA 변수(`.env.local`, 커밋 안 함). 로컬 전용 라우트 `GET /api/dev/token`(계약 밖)으로 토큰을 받는다. 운영 빌드에 남지 않는다(`11-web.md` 5절) | SPA(로컬) | [1차] P07 |
| `RQA_RERANK_REGION` · `RQA_RERANK_MODEL_ARN` | 도쿄 리전 · Rerank 모델 ARN | 도구 | [2차] Q11 |
| `RQA_GATEWAY_URL` | Gateway `rqa-gw` MCP URL(SSM `/rqa/infra/gateway_url`). 있으면 Runtime이 도구를 Gateway로 부른다(D-163 ⑩) | Runtime | [2차] Q13 |
| `RQA_GUARDRAIL_INPUT_ID` · `RQA_GUARDRAIL_INPUT_VERSION` · `RQA_GUARDRAIL_OUTPUT_ID` · `RQA_GUARDRAIL_OUTPUT_VERSION` | Guardrails G1·G2 ID와 버전(CDK 기능 `guardrails`). 없으면 가드 없이 돈다 | Runtime | [2차] Q14 |
| `RQA_MEMORY_ID` · `RQA_MEMORY_CLIENT_IDS` | AgentCore Memory ID · Memory를 쓰는 토큰 `client_id`(쉼표 구분, SPA 클라이언트, D-084 · D-143) | Runtime | [2차] Q14 |
| `RQA_TEST_PG_DSN` | 로컬·CI PostgreSQL 접속 문자열. 없으면 `pg` 테스트를 건너뛴다(`15-test-strategy.md`) | `pg` 테스트(`adapters/pg_local.py`) | [1차] P01 |
| `RQA_USER_EMAIL` · `RQA_USER_GROUP` | 첫 사용자 이메일 · 그룹(기본 `admin`). 파일·로그에 남기지 않는다 | `make user`(사람) | [1차] P06 |
| `RQA_EXPORT_DIR` | 반출 폴더(리포 밖, 기본 `~/rqa-export/{export_id}/`) | `make export`·`restore`(사람) | [1차] P05 |

`.env.example`(P00)에는 값이 비밀이 아닌 것만 둔다: `RQA_ENV` · `RQA_RUNTIME_PROFILE` · `RQA_LOG_LEVEL` · `AWS_PROFILE=<sso 프로파일 이름>` · `SYNTH_ACCOUNT=111111111111`.

### 4.4 SSM 키

| 영역 | 키 | 값 | 순서 |
| --- | --- | --- | --- |
| `/rqa/infra/{키}` | 키 = 환경 변수 이름에서 `RQA_`를 떼고 소문자: `data_bucket` · `registry_table` · `aurora_cluster_arn` · `aurora_database` · `kb_id` · `kb_data_source_id` · `runtime_arn` · `cognito_user_pool_id` · `cognito_client_id` · `cognito_domain` · `web_url` · `collect_sfn_arn` · `ingest_sfn_arn` · `gateway_url`(Q13) | 리소스 이름·ID·ARN(비밀 아님). CI·스크립트의 값 원천은 SSM(`CfnOutput`은 쓰지 않는다, D-102) | [1차] 그 리소스를 만드는 작업 |
| `/rqa/models/{node}` | `query` · `router` · `compose` · `grader` · `evaluate`(5개 P06에 함께 만듦, 읽기 시작 `grader` P08 · `evaluate` Q12) · `reason`(Q01, 받은 판단 B15) · `kg_propose` · `kg_verify`(Q10, D-077). 작업의 정본은 `09-retrieval-agent.md` 모델 표 | `{provider, model_id}` + 선택 키 `effort` · `max_tokens`. 정본은 `config/models.yaml`이고 배포 때마다 그 값으로 만든다(D-100) | [1차] P06 → 덧붙임 |

## 5. 공통 패키지 `rqa_common`

근거: 받은 02 §4.1~§4.9(시그니처 전문) · 받은 12 #9 · 받은 04 §0·§8 · 받은 06 §9-1·§10-2. 모듈 이름과 공개 함수는 계약이다(받은 01 §3). 전부 3.9 문법(2.5절).

"만드는 작업"에서 파일을 처음 만들고 완전히 구현한다(테스트 포함). 빈 stub 파일을 미리 만들지 않는다. "덧붙임"은 받은 시그니처에 없던 것을 이 기준선이 더한 것이다.

| 모듈 | 책임 | 공개 이름 | 만드는 작업 | 시그니처 |
| --- | --- | --- | --- | --- |
| `envelope` | 응답 봉투 | `ok` · `err` · `wrap` | P00 | 받은 02 §4.1 |
| `errors` | 오류 계층 | `RqaError` · `InvalidError` · `NotFoundError` · `UnavailableError` · `ForbiddenError` · `BudgetError` · `ThrottledError` · `QuotaExceededDailyError` · `ConfigError` · `RETRYABLE` · `from_boto` | P00 | 받은 02 §4.2 |
| `enums` | enum 값 정본(str Enum) | `Agency` · `DocStatus` · `VersionBasis` · `WindowState` · `DateBasis` · `CheckNeeded` · `RegistryStatus` · `CollectStatus` · `Kind` · `Trust` · `CannotAnswerReason` · `ErrorCode` · `ReviewKind` · `ResultCode` · `ChangeType` | P00 | 받은 02 §4.8 |
| `ids` | ID 헬퍼·ID 정규식 한 곳(D-095) | `make_clause_key` · `make_clause_ver_id` · `split_clause_ver_id` · `check_version_id` · `text_sha` · `file_sha` · `safe_name` · `ymd_int` · `CURRENT` + 덧붙임 `VALID_TO_OPEN`(= `CURRENT` = `99991231`) · `VALID_FROM_UNKNOWN`(`10000101`, D-043) · `VALID_FROM_TIMELESS`(`0`, 시점 없는 그래프 노드 — D-080 · D-102) | P00 | 받은 02 §4.8 |
| `s3keys` | S3 키 빌더 | `raw_key` · `raw_meta_key` · `quarantine_prefix` · `parsed_prefix` · `ocr_key`[2차] · `manifest_key` · `staging_prefix` · `curated_key` · `curated_meta_key` · `PRESENCE_KEY` | P00 | 받은 02 §4.8 |
| `schemas` | 계약마다 Pydantic 모델 1개(받은 12 #9) | `Manifest` · `BlocksFile` · `ClausesFile` · `Report` · `CollectResultRow` · `SseMeta` · `SseStage` · `SseFinal` · `SseAbort` · `SseError` · `ComposeOutput` · `Envelope` · `SearchClausesResult` · `GetClauseResult` · `RevisionChainResult` + 덧붙임(D-022) `SourcesFile`·`RawMeta`[P02] · `ClauseRulesFile`[P04] · `KbMetadata`[P05] · `QueryPlan`[P06] | P00(받은 04 목록) → 덧붙임은 그 작업 | 받은 02 §4.8 |
| `config` | 환경 변수(4.3절) → 타입 있는 값, 시작값·번들 경로 | `settings` + 덧붙임 `thresholds` · `bundle_path` | P00 | 받은 02 §4.8 |
| `logging` | JSON 로그·EMF | `get_logger` · `RqaLogger`(`bind` · `event` · `metrics`) · `mask_url` | P00 | 받은 02 §4.6 |
| `ports` | 포트(Protocol) | `LLM` · `VectorSearch` · `Rerank`[2차] · `ObjectStore` · `Registry` · `Sql` · `runtime` | P00 | 받은 02 §4.9 |
| `aurora` | Data API 래퍼 | `DataApi`(`query` · `execute` · `batch` · `transaction`) · `to_sql_params` + 덧붙임 `DataApi.query_paged` | P00(가짜 client로 테스트) | 받은 02 §4.4 |
| `adapters/` | 포트 구현 | 아래 표 | 표의 작업 | 받은 02 §4.9 |
| `dates` | 날짜 식별(수집·파싱이 같은 코드) | `identify_dates` · `DateResult` + 덧붙임 `DateResult.repealed_date`(폐지일 → `valid_to`, D-102) | P02(자리 함수) → P03(채움) | 받은 06 §9-1 |
| `collect_result` | 결과 CSV(웹 API·평가가 같은 코드) | `rows_for_run` · `to_csv` | P03 | 받은 06 §10-2 |
| `models` | SSM 모델 설정 **전용**(계약 모델이 아님) + 허용 목록 대조(D-060) | `ModelCfg` · `get_model` · `NODES` | P06 | 받은 02 §4.5 |
| `codes` | 조항번호·코드 추출 정규식 | `extract_codes` · `normalize_code` | P06(첫 사용처. 정규식 원천 `clause_rules.yaml`은 P04) | 받은 02 §4.7 |

- `pick_check_needed()`(D-038, P02 CL-04가 만들고 P03은 날짜 코드만 더한다 — D-102)와 `doc_status` 판정 함수(D-045 · D-099, P05부터)도 `rqa_common`에 둔다. 모듈 자리는 `06-collect-dates.md`·`04-data-model.md`가 정한다.

동작 규칙(값은 받은 02 §4 그대로):

- `envelope.wrap`: `request_id` 발급 → 실행 → `ok()`. `RqaError` → `err()`, 그 밖 예외 → `err(UNAVAILABLE)`. 원문 예외 메시지는 로그에만 남기고 봉투에 넣지 않는다. `err`의 `retryable=None`이면 `errors.RETRYABLE[code]`.
- `errors.from_boto`: `e.response["Error"]["Code"]`만 읽는다(`botocore`를 import하지 않아 본체 의존성이 늘지 않는다).
- `aurora.DataApi`: `formatRecordsAs=JSON`, `:name` 파라미터만, 문자열을 이어 붙인 SQL 금지. `database` 기본 `rqa`, `batch` 묶음 500. `DatabaseResumingException`이면 지수 백오프 뒤 `UnavailableError`. 시그니처 기본값(`resume_retries = 3`, `resume_base_s = 2.0`, 합 14초)은 그대로 두고 호출부가 시작값 `aurora.resume_retries: 5`(2·4·8·8·8초, 상한 8초로 합 30초)를 넘긴다. 0 ACU 재개 지연 실측은 확인 필요다.
- `aurora.to_sql_params`: int·str·bool·None·dict(jsonb)·list(text[]) + 덧붙임 float · `date` · `datetime`(typeHint).
- `aurora.DataApi.query_paged(sql, params, page_size=200)`: 결과 크기 제한(1MB, 확인 필요)을 넘을 수 있는 조회용. SQL에 `ORDER BY`가 있어야 하고 `LIMIT :_limit OFFSET :_offset`을 붙여 쪽마다 읽는다.
- `models.get_model(node)`: SSM `/rqa/models/{node}`, 30초 캐시. 실패 → 마지막 값 → `config/models.yaml` 기본값 → `ConfigError`. SSM 값이 `config/models.yaml`의 `allowed[]` 밖이면 기본값으로 바꾸고 WARN 로그를 남긴다(정본 `09-retrieval-agent.md`, D-102). `NODES = ("query", "router", "evaluate", "compose", "grader")`에 `reason`(Q01)·`kg_propose`·`kg_verify`(Q10)를 덧붙인다.
- `logging`: `event`는 JSON 한 줄, `metrics`는 EMF 한 줄(네임스페이스 `RQA`), `mask_url`은 `OC=…` 같은 키 쿼리 값을 `***`로 바꾼다.
- `codes`: 질의 처리와 curated-build가 같은 함수를 쓴다. 정규식 원천은 `kg/cite_patterns.yaml`·`config/clause_rules.yaml`이고 코드에 정규식 목록을 따로 두지 않는다.
- `ids`: `check_version_id`는 `^\d{4}-\d{2}-\d{2}(\.r\d+)?$`가 아니면 `InvalidError`. `text_sha`는 `"sha256:"` + hex(정규화 규칙은 `07-parse-ingest-kb.md`), `file_sha`는 hex, `ymd_int`는 `2026-03-01` → `20260301`. ID 문법 전문과 기준 벡터(`contracts/examples/ids.json`)는 `04-data-model.md`·`05-contracts.md`. 그래프 노드·간선 ID는 `kg/ids.py`가 정본이고 여기에 사본을 두지 않는다.
- `s3keys`: 결과가 받은 03 §1 경로와 글자까지 같아야 한다. `staging_prefix`의 `kind`는 `parse`·`review`·`change`·`crawl`·`load`. `curated_meta_key`의 사이드카 이름은 (확인 필요, 받은 03 §1). `PRESENCE_KEY = "kg/presence.json"`.
- `schemas`·`enums`와 `contracts/*.schema.json`의 일치(D-026 · D-027): 원천은 스키마 파일이다. 대조 테스트 4개 — 예제가 스키마를 통과 · 예제가 모델로 파싱됨 · `model_dump` 결과가 스키마를 통과 · `properties`·`required`·enum 목록이 같음. 모델은 `extra="ignore"`(덧붙인 칸을 옛 소비자가 버린다), 스키마는 `additionalProperties`를 막지 않는다. `schema_version`은 패턴 `^1\.[0-9]+$`이고 읽는 쪽은 `1.x`를 전부 받는다. 하위 호환 검사 범위는 `05-contracts.md`. 스키마 최상위 `x-schema-version`·이력 사본·하위 호환 검사기는 처음 MINOR를 올리는 PR에서 만든다(D-103).

포트 덧붙임과 가짜의 범위:

| 포트 | 받은 시그니처에 더하는 것 | 가짜(`adapters/fake.py`) |
| --- | --- | --- |
| `LLM` | `structured(node, messages, schema, ...)` — 구조화 출력은 이 메서드 하나(D-096, 상세 `09-retrieval-agent.md`) | 대본형(등록한 응답 + 호출 기록) |
| `VectorSearch` | 없음. `filters`는 중립 dict이고 어댑터가 KB 필터로 바꾼다(키는 `09-retrieval-agent.md`) | 대본형 |
| `ObjectStore` | `exists(key)` · `delete(key)` | 메모리 dict(전부 구현) |
| `Registry` | `query(pk, sk_prefix=None, *, index=None)`(GSI 조회). `transact(ops)`의 `ops`는 boto3 `TransactItems` 꼴 그대로 | 단순 get·put·query만. 조건식의 뜻은 `moto` 테스트가 정본(모양은 `04-data-model.md`) |
| `Sql` | `execute` · `batch`(그러면 `DataApi`가 그대로 `Sql`을 만족한다) | 대본형. 실제 SQL 검증은 `pg_local`(마커 `pg`) |
| `runtime()` | 반환 `Runtime(llm, vector_search, rerank, object_store, registry, sql)` dataclass. `config/runtime.{profile}.yaml`은 `ports: {llm: bedrock, vector_search: bedrock_kb, object_store: s3, registry: dynamodb, sql: aurora_sql}` 꼴. 프로파일 `fake`는 파일 없이 내장 | — |

- 가짜 어댑터도 실제 어댑터와 같은 계약 테스트 묶음을 통과한다(D-027).
- 에이전트 전용 포트(`ClauseStore`·`ToolRegistry`, D-062)는 `agent/ports.py`에 둔다(`rqa_common.ports`가 아니다).
- 라우터 노드는 Strands `Agent`가 모델을 직접 부른다(모델 객체는 `get_model()`로 만든다). `LLM` 포트는 한 번 묻고 받는 호출(질의 처리·조합·채점·제안)에 쓴다.

| 어댑터 | 포트 | 만드는 작업 |
| --- | --- | --- |
| `adapters/fake.py` | 전부(메모리 안) | P00 |
| `adapters/pg_local.py` | `Sql`(로컬·CI PostgreSQL, `psycopg`. `:name` 파라미터를 그대로 받는다) | P01(D-050) |
| `adapters/s3.py` | `ObjectStore` | P02 |
| `adapters/dynamodb.py` | `Registry` | P02 |
| `adapters/aurora_sql.py`(`aurora.DataApi` 감싸기) | `Sql` | P05 |
| `adapters/bedrock.py` | `LLM`(Converse) | P06 |
| `adapters/bedrock_kb.py` | `VectorSearch`(Retrieve, HYBRID, 필터) | P06 |
| `adapters/rerank_bedrock.py` | `Rerank`(도쿄) | [2차] Q11 |
| `adapters/anthropic_api.py`·`subscription.py`·`pgvector.py`·`minio.py` | 로컬·이후 | [3차] R17 |

## 6. 오류 코드와 로그 규약

### 6.1 오류 코드 8종

근거: 받은 02 §4.3 · 받은 04 §8. 코드 이름·개수는 계약이다(SSE `error.code`도 8종 유지, D-054).

- 정본 표(뜻 · `retryable` · HTTP · 힌트 · 처음 쓰는 작업)는 `05-contracts.md` 7.2절, 웹 계층 사유 → 8종 표는 같은 문서 7.3절이다(D-102). 여기에 사본을 두지 않는다.
- 8종: `INVALID` · `NOT_FOUND` · `UNAVAILABLE` · `FORBIDDEN` · `BUDGET` · `THROTTLED` · `QUOTA_EXCEEDED_DAILY` · `CONFIG_ERROR`. 예외 클래스는 코드마다 1개(5절 `errors`).
- 이 문서와 맞물리는 곳: `FORBIDDEN`은 웹이 P07부터 역할 부족에 403(로그인 없음은 401), 도구 쪽은 Q13(Cedar 거부) · `QUOTA_EXCEEDED_DAILY`는 [2차] Q18 웹 일일 상한(`web.daily_requests_per_sub`)만 쓰고 도구는 쓰지 않는다(D-103) · `BUDGET`은 `error`가 아니라 SSE `abort` 이벤트로 보낸다.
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
| `git_sha` | 있으면 | `RQA_GIT_SHA`(덧붙임). 재배포 뒤 어느 코드인지와 평가 기준선(`eval/baselines/`)을 잇는다 |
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
- 질문 원문은 CloudWatch(14일)에 남긴다. 전제는 사용자가 본인뿐인 dev다. 다른 사람을 초대하게 되면 개인정보 판단이라 `DECISIONS-NEEDED.md`에 새 `DN`으로 올린다.
- ID 전파(D-026): `query_id`는 FastAPI가 만들고(UUID) Runtime 요청 본문과 응답 헤더 `X-Query-Id`로 넘긴다. Runtime은 `get_logger().bind(query_id=…)`로 모든 줄에 붙인다. 도구 봉투의 `request_id`는 호출마다 새로 만들고, Runtime의 `tool_call` 줄에 `query_id`와 `request_id`를 함께 남겨 잇는다. `trace_id`는 OTEL이 있으면 W3C `traceparent`를 그대로 넘긴다. Gateway 너머 도구 Lambda까지 `query_id`를 넘길 수 있는지는 Q13 확인 필요다(안 되면 Runtime 줄로만 잇는다).
- EMF 지표 이름(네임스페이스 `RQA`): 수집 `discovered`·`new`·`changed`·`unchanged`·`failed`·`quarantined`·`blocked`·`ai_assisted`·`download_ms`·`bytes`·`freshness_hours`(차원 `source`) · 적재 `parse_failed`·`review_items`(차원 `kind`)·`kb_files_written` · 에이전트 `requests`·`latency_ms`·`tool_calls`·`llm_calls`·`tokens_in`·`tokens_out`·`cannot_answer`(차원 `reason`)·`rerank_fallback`·`zero_result_calls` · 웹 `api_errors`.

## 7. 언어·도구 규칙과 테스트 폴더

근거: 받은 02 §3·§3.1·§6 · 받은 11 §8·§15-2 · 받은 P00·P01·P08 · 받은 prompts README §4 · `AGENTS.md` 2·4·5절.

### 7.1 규칙

| 주제 | 규칙 |
| --- | --- |
| 표기 | 코드 식별자·주석은 영어, 문서는 한국어 |
| LLM이 만들지 않는 것 | 날짜·ID·SQL. 날짜는 규칙 코드, ID는 `rqa_common.ids`·`kg/ids.py`, SQL은 매개변수 SQL만 |
| 필터 | 시간·상태 필터(`valid_from ≤ as_of < valid_to AND doc_status = final`)는 도구 코드가 강제. LLM 인자로 끄지 못한다 |
| Aurora | Data API(`rqa_common.aurora.DataApi`)만. 역할마다 시크릿 1개 |
| DB 변경 | `db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql` + `_rollback.sql` 짝. 삭제는 ID를 정확히 열거. 테이블·칸·인덱스는 덧붙이기만(1차 뒤 작업도 테이블을 더할 수 있다, D-102). 적용·롤백 테스트는 CI PostgreSQL(마커 `pg`), 배포 뒤 스모크는 `rqa_test` 스키마(D-050) |
| 안전 규칙 | 사용자 식별·권한·비밀 처리는 코드 한 곳에만. 파일 경로 입력은 작업 폴더 안인지 검증 |
| 테스트 작성 | 새 코드에 단위 테스트를 같이 쓴다. 비용이 드는 모델·클라우드 호출보다 mock 우선. `.only(`·조건 없는 `.skip(` 금지 |
| 테스트 비밀 | JWT·RSA 개인키를 파일로 커밋하지 않는다(`scripts/check-policy.sh`가 JWT 꼴·PEM 개인키를 막는다). 픽스처가 실행 때 만든다(`tests/unit/conftest.py`) |
| 외부 호출 | 자동 테스트는 AWS·규제 사이트를 부르지 않는다. `tests/live`는 사람이 수동으로만 |

### 7.2 테스트 폴더·마커·불변식

상세는 `15-test-strategy.md`.

| 폴더 | 무엇 | 실행 | 순서 |
| --- | --- | --- | --- |
| `tests/unit/` | 순수 함수, `moto`·가짜 어댑터·가짜 JWKS | 로컬 · PR CI(AWS 없이) | [1차] P00부터 |
| `tests/fixtures/` | 직접 쓴 짧은 글 픽스처. `kg_temporal/` 한 벌을 P05·P06·Q10이 함께 쓴다 | 테스트가 읽음 | [1차] P05 |
| `tests/golden/` | `qa/`·`dates/`·`parse/` 정답 + `schema/` + `check_gold.py`. 정답 인용문은 `check_gold.py` 통과분만 점수에. 파싱 골든 원문은 H-28로 이용 조건을 확인해 `sources.yaml` `license`에 적은 출처만 짧은 발췌, 그 밖(확인 전 포함)은 직접 쓴 합성 글(D-101) | 로컬 수동 → CI는 2차 | [1차] P08(형식) · [2차] Q07(parse CI)·Q17 |
| `tests/live/` | 실사이트 수집 1건씩, 실제 KB Retrieve 1회 | 수동만 | [1차] P02부터 |
| `kg/tests/` · `web/api/tests/` · `web/spa/tests/` · `infra/cdk/tests/` | 패키지별(그래프 SQL · FastAPI · SPA · synth 스냅샷·IAM 와일드카드 검사) | PR CI | 그 패키지를 만드는 작업 |

| 마커(D-025) | 뜻 | 기본 실행 |
| --- | --- | --- |
| `live` | 실사이트·실AWS, 수동 | 제외 |
| `aws` | 실AWS | 제외 |
| `golden` | 원문·DB가 필요한 골든 검사(사람 실행) | 제외(`make check-gold`) |
| `pg` | PostgreSQL 서비스 컨테이너가 필요 | 제외(CI 잡 `pg`) |
| `py39` | 3.9 venv에서도 도는 테스트(`rqa_common`·`kg`·`glue`) | 포함(3.12) + `make test-py39`(3.9) |

pytest 설정: `--strict-markers --strict-config` · `pythonpath = ["."]` · `testpaths = ["tests/unit", "kg/tests", "infra/cdk/tests", "web/api/tests"]` · 커버리지 하한 80%(`pytest-cov`, 시작값. `--cov`는 `make test`에서만. pg 전용 모듈(`adapters/pg_local.py`·그래프 SQL)은 `pg` 잡에서 따로 재고(같은 80%) `build-test` 측정에서는 뺀다. 대상은 `15-test-strategy.md`, D-102).

- 파싱 골든 대조(합성 글)는 마커 없이 `tests/golden/parse/`에 둔다. `make golden` = `pytest tests/golden/parse`(parse-ci와 같다). `testpaths`에 `tests/golden`이 없어 `make test`에서는 돌지 않는다. Q&A·날짜 골든의 DB 대조는 `make check-gold`(D-102).

`tests/unit`에 두는 불변식(받은 02 §3.1):

1. 같은 문서의 판 구간 겹침 0.
2. 현행 판 1개.
3. `final`로 적재된 판 수 = 그 `parser_version`의 `parsed` 폴더 수(가짜 데이터로, D-102).
4. ID 헬퍼 왕복(`clause_ver_id` ↔ `clause_key` + `version_id`).
5. S3 키 빌더가 받은 03 §1 경로와 같음.

불변식 1~3은 적재 뒤 스크립트 `eval/invariants.py`([1차] P08)로도 둔다. 단위 테스트(가짜 데이터)와 스크립트(적재 결과)는 역할이 다르다(받은 11 §8).

### 7.3 `make` 대상과 CI 잡 (D-025)

| 대상 | 내용 | 만드는 작업 |
| --- | --- | --- |
| `sync` | `uv sync --locked --all-groups` | P00 |
| `lint` | `ruff check` + `ruff format --check` + `lint-imports`(3.2절). SPA의 `eslint`는 `make web`에 둔다(D-119) | P00 |
| `fmt` | `ruff format` + `ruff check --fix` | P00 |
| `typecheck` | `mypy --strict` — `rqa_common`(P00) + `rqa_cdk`(P01, D-110) | P00 |
| `test` | `pytest -m "not live and not aws and not golden and not pg"` | P00 |
| `test-py39` | 2.5절의 3.9 venv 실행 | P00 |
| `test-pg` | `pytest -m pg`(마이그레이션 적용→롤백→재적용, `pg_local`) + 커버리지 80%(`tests/pg.coveragerc`). `RQA_TEST_PG_DSN` 필요 | P01 |
| `contracts` | 스키마 자체 검사 + examples 검사 + `schemas`·`enums`와 대조(D-027). 하위 호환은 처음 MINOR를 올리는 PR부터(D-103), 도구 입력 스키마는 P06부터(`05-contracts.md` 1.3절) | P00 |
| `synth` | `cd infra/cdk && npm ci && npx cdk synth -q -c account=$(SYNTH_ACCOUNT) -c allowed_accounts=$(SYNTH_ACCOUNT) -c phase=$(PHASE)` 뒤 템플릿 이름 출력. `SYNTH_ACCOUNT ?= 111111111111`(가짜 계정), `PHASE ?= 2`(Q01이 올림, D-102 · D-123. 1차 모양은 `PHASE=1`). P01부터 스택 3개, cdk-nag 경고만 | P00(건너뜀) → P01 |
| `check` | `lint` + `typecheck` + `test` + `contracts` + `synth` + `bash scripts/check-policy.sh` + `bash scripts/lint-md.sh`. PR 전 검증 명령 | P00 |
| `audit` | `pip-audit`(네트워크) + `scripts/check_deps.py`(라이선스·금지 패키지). CI `build-test`의 `audit` 단계(2.4절, D-109) | P00 |
| `help` | 대상 목록(기본 대상) | P00 |
| `outputs` · `env` | SSM `/rqa/infra/*` → 로컬 `cdk-outputs.json` · `.env`(둘 다 커밋 금지, 4.2절). `CfnOutput`·`--outputs-file`은 쓰지 않는다(`13-infra-security-ops.md` 4절). 사람이 실행. 수명 대상은 전부 `scripts/ops.sh`가 한다 | P01 |
| `deploy` · `leftovers` | 배포 수명(D-093). 전부 사람이 실행. 정본 `13-infra-security-ops.md` 6.2절. 일과 뒤 기본은 `pause`(스택 전부 유지), 오래 안 쓰면 `export` 뒤 `down-all`, `down`(Web·Ingest·Agent·Observability 삭제)은 고장·재설치용(D-100) | P01 |
| `pause` · `resume` · `down` · `down-all` · `user` | 위와 같음. 대상은 P01이 정의하고(D-110) 아직 없는 리소스(Scheduler Q04·SF P02·P05·웹 Lambda P07·Cognito P06)는 건너뛴다. 그 리소스를 만드는 작업이 동작을 확인한다. `down-all`은 `make export`가 생기기(P05) 전에는 `NO_EXPORT=1`이 있어야 돈다 | P01 → P02 · P05 · P06 · P07 |
| `export` · `restore` | 위와 같음. 반출·복원은 최소형(전체형은 Q18) | P05 |
| `build-lambdas` | 3.3절 zip 번들 | P02 |
| `build-images` | arm64 이미지(파싱 P04 · 웹 API P07 · 브라우저 Q03). 사람이 실행 | P04 |
| `engine-smoke` | `ingest/parse`에서 `npm ci` 뒤 kordoc 엔진을 로컬 Node로 띄워 합성 PDF 1건(네트워크는 npm만). CI `build-test`도 부름(D-114) | P04 |
| `check-gold` · `eval-qa` · `eval-dates` | 인용문 대조 · 평가(사람이 실행) | P08 |
| `web` | `web/spa`: `npm ci --ignore-scripts` → `src/types`가 계약에서 다시 만든 것과 같은지 → `eslint`(+ jsx-a11y)·`prettier --check` → `tsc` → `vitest --coverage`(줄 80%, axe) → `vite build` + `scripts/check-dist.mjs`. CI 잡 `web`이 부른다(D-119) | P07 |
| `web-local` | 가짜 로그인·가짜 Runtime의 웹 API를 `uvicorn`으로 8080에 띄움(`11-web.md` 5절 로컬 실행) | P07 |
| `golden` | 파싱 골든 대조 `pytest tests/golden/parse`(마커 없음, parse-ci와 같음, D-102) | Q07 |

`ruff` 규칙: `select = ["E", "F", "W", "I", "UP", "B", "SIM", "C4", "PT", "S", "RUF"]`, 테스트 폴더는 `S101` 제외. `A`(내장 이름 가림)는 켜지 않는다 — `rqa_common/logging.py`가 표준 모듈 이름과 같고 모듈 이름은 계약이다.

| CI 잡(`ci.yml`) | 내용 | 더하는 작업 |
| --- | --- | --- |
| `policy` · `pr-rules` | 있음. 그대로 둔다 | — |
| `build-test` | `setup-uv` + `setup-node`(`.nvmrc`) → `make check`(P01부터 `synth`가 `infra/cdk` `npm ci` + 스택 3개 합성) → `audit` 단계(2.4절) | P00 |
| `py39` | `make test-py39` | P00 |
| `pg` | PostgreSQL 16 + pgvector 서비스 컨테이너(이미지 digest 고정, trust 인증) + `make test-pg` | P01 |
| `web` | `setup-node`(`.nvmrc`) → `make web`(SPA `eslint`·`vitest`·빌드·산출물 검사) | P07 |

- 새 잡을 필수 상태 검사에 넣는 것은 사람이 한다(H-18). `parse-ci.yml`(Q07)은 경로 조건 워크플로라 필수 상태 검사에 넣지 않는다(D-102).
- Q17의 `cd.yml`은 OIDC에 `id-token: write`가 필요하다. `scripts/check-policy.sh` 5번(워크플로 쓰기 권한 금지)을 그 파일의 그 권한만 허용하도록 Q17에서 함께 고치고, 일부러 어긴 예로 실패를 확인한다(`AGENTS.md` 5절).

## 8. 인증 사슬·신뢰 경계·데이터 신뢰 표시

근거: 받은 05 §3.2·§3.4·§3.6·§5.3 · 받은 10 §4·§5 · 받은 09 §3-2·§6·§12·§13 · 받은 12 #12·#13 · 받은 01 §3. 인증 사슬은 계약이다(1차부터 고정, 2차에 Gateway가 같은 토큰을 쓴다).

| 구간 | 자격·규칙 | 순서 |
| --- | --- | --- |
| 브라우저 → Cognito | Hosted UI, OAuth 코드 + PKCE, 앱 클라이언트 `rqa-spa`(시크릿 없음). 토큰은 `sessionStorage`(D-064) | [1차] P06·P07 |
| SPA → CloudFront → Function URL | 헤더 `X-Auth-Token: <Cognito 액세스 토큰>`(OAC가 `Authorization`을 SigV4로 덮어쓰기 때문), POST·PUT은 `x-amz-content-sha256: <본문 SHA-256 hex>`. Function URL은 `AuthType=AWS_IAM` + 리소스 정책 `lambda:InvokeFunctionUrl`·`lambda:InvokeFunction`(주체 `cloudfront.amazonaws.com`) → 직접 호출은 403 | [1차] P07 |
| FastAPI 검증 | JWKS(캐시) 서명 · 만료 · `token_use = access` · `client_id` = `rqa-spa`. `aud`로 검증하지 않는다. 역할은 `require_role()` 한 곳: `rqa_role` claim이 있으면 그것, 없으면 `cognito:groups`(1차, 받은 12 #12). 순위 `admin` > `dev` > `reviewer` > `user` | [1차] P07 · [2차] Q13 |
| FastAPI → Runtime | 같은 액세스 토큰을 `Authorization: Bearer`로. Runtime은 JWT 인바운드(Cognito discovery URL, 허용 클라이언트 = SPA + 2차 CI M2M). `rqa-web-api` 역할에는 `InvokeAgentRuntime` 권한이 없다 | [1차] P06·P07 |
| Runtime → 도구 | 1차: 프로세스 안 함수. Runtime 역할이 `bedrock:Retrieve` + Aurora 시크릿 2개(`logwriter`·`readonly`)를 갖는 임시 예외(받은 12 #13). 2차: Gateway(MCP, 같은 토큰) + Policy(Cedar P1~P5) → 도구 Lambda 2개(리소스 정책 `bedrock-agentcore.amazonaws.com` + `aws:SourceArn` = Gateway ARN), 같은 한도를 Lambda에서 한 번 더 | [1차] P06 → [2차] Q13 |
| 데이터 접근 | Aurora는 Data API만 · 역할당 시크릿 1개(DB 사용자 5개) · `sg-aurora`는 인바운드·아웃바운드 없음 | [1차] P01 |
| 사람·CI → AWS | 사람은 SSO(장기 키 없음), 배포는 사람이 로컬(WSL). 사람의 로컬 확인 배포는 `develop`에서도 하고, CI/CD(`cd.yml`) 배포는 `main`만(D-102). GitHub Actions는 OIDC만(`cd.yml`·`eval.yml`은 수동 실행, D-088) | [1차] · [2차] Q17 |
| 계정 보호 | `allowed_accounts` 밖이면 synth 실패 · 적재 SF `CheckAccount` | [1차] P01·P05 |

신뢰하지 않는 것과 막는 곳:

- LLM 출력: 날짜·ID·SQL을 만들지 못한다. 필터는 도구 코드가 강제하고 인용은 코드가 원문과 대조한다(`09-retrieval-agent.md`).
- 수집한 문서 내용: 도구 결과는 `<evidence id="…" trust="…">` 블록 안 데이터이고 그 안의 지시는 따르지 않는다(받은 09 §3-2). 2차는 층 5개 — Guardrails G3 · Cedar 한도 + 요청당 상한(`BUDGET`) · `<evidence>` 블록 + 시스템 프롬프트 규칙 · 인용 코드 검증 · promptfoo(받은 09 §13).
- 브라우저 표시: 답변 마크다운 HTML 끔 · DOMPurify(표만) · CSP(`11-web.md`).

데이터 신뢰 표시 `trust`(값 `api_official` · `web_official` · `untrusted`): `sources.yaml` 출처 행(기본 `web_official`, 받은 06 §1-1) → 레지스트리 판 항목(받은 03 §2.2) → 매니페스트 항목(받은 04 §1) → `meta.clause.trust`(받은 03 §3.3) → KB 사이드카(받은 03 §5) → 도구 반환·`citations[]`(받은 04 §9.1 · 받은 09 §6) → 웹 배지. 2차에 Guardrails G3가 `trust`별로 다르게 검사하고(받은 07 §14), 3차 업로드는 `untrusted`로 들어온다(받은 14 §1 R13).

## 9. 받은 `CLAUDE.md` 초안의 자리

대상: 받은 02 §6 초안 + 받은 kickoff `CLAUDE_draft.md`. 이미 `AGENTS.md`에 있는 규칙은 그대로 둔다. 없는 규칙은 P00 PR에서 아래 자리에 넣는다(`CLAUDE.md`는 import만이라 고치지 않는다). 옛 `project.md`(AI-DLC 규칙 파일) 자리는 a에 없어 `AGENTS.md`로 모은다(D-105 · D-107).

| 받은 초안의 규칙 | P00에서 넣는 자리 |
| --- | --- |
| 계약 불변 · 기존 시스템 코드·비공개 데이터 금지 · AWS 호출·배포 금지 · 규제 사이트를 테스트에서 부르지 않음 · 세션 1 = 브랜치 1 = PR 1 · 보고 4칸 · 범위 1차 + 2차 · 공개 저장소 규칙 6개 | 이미 있음(`AGENTS.md` 3·7절). 계약 세부(레지스트리 키·Aurora 테이블·컬럼·KB 메타데이터 필드, 선택 필드·`schema_version` MINOR)만 `AGENTS.md` 7절에 더한다 |
| 하드코딩 금지와 주입 경로(4.2절) · LLM은 날짜·ID·SQL을 만들지 않는다 · 시간·상태 필터는 도구 코드가 강제 · 설계와 코드가 다르면 먼저 묻는다 · (확인 필요) 속성은 `TODO(확인 필요)` + 설정값 · 시작값을 바꾸면 `docs/worklog.md`에 값과 이유(D-024) | `AGENTS.md` 7절 |
| 비밀값을 코드·로그·테스트에 넣지 않는다 · `.env*`는 읽지 않는다 · 쓰지 않는 것 목록(2.4절) | `AGENTS.md` 3절 |
| 코드 규칙: `rqa_common` 하나·사본 금지 · Python 3.12와 3.9 문법 · 봉투·오류 코드 8종·0건 · 도구 핸들러 순서 · 로그 한 줄 · Data API만 · DB 변경 짝 · 이름 접두사·태그 | `AGENTS.md` 8절 |
| 자주 쓰는 명령(`uv sync`·`make …`) · 테스트 폴더 규칙 | `AGENTS.md` 5절(`make check`)·7절 |
| Claude Code 권한 초안(allow·ask·deny) | 리포에 넣지 않는다. 개인 `.claude/settings.local.json`에만 두고 `cdk diff`·`deploy`·`destroy`·`aws`는 허용 목록에 넣지 않는다(D-023) |

## 10. 용어·접두 사전

같은 낱말·접두가 여러 뜻으로 쓰이는 곳. ID 규칙의 정본은 `00-conventions.md`다.

| 낱말·접두 | 뜻 | 구분해 쓰는 법 |
| --- | --- | --- |
| Runtime | ① AgentCore Runtime(`rqa-qa-runtime`, `RQA_RUNTIME_ARN`) ② 포트 어댑터 묶음(`ports.runtime()`·`RQA_RUNTIME_PROFILE`·`config/runtime.*.yaml`) ③ Lambda 런타임 | 맨 "Runtime"은 ①만. ②는 "런타임 프로파일", ③은 "Lambda 런타임" |
| layer | ① 태그 `layer`(4.1절) ② CDK context `layers`(스택 켜고 끄기) ③ 비용 레이어 L0~L8(R16) | ①은 "`layer` 태그", ②는 "`layers` context", ③은 "레이어 L3" |
| phase · 차 | CDK context `phase = 1 \| 2` 대 만드는 순서 `[1차]`·`[2차]`·`[3차]` | context는 항상 코드 글꼴 `phase` |
| `models` · `schemas` | `rqa_common.models` = SSM 모델 설정. `rqa_common.schemas` = Pydantic 계약 모델. `web/api/rqa_web/schemas.py`는 웹 요청·응답 모델 | "모델"만 쓰지 말고 "모델 설정"·"계약 모델"·"LLM 모델" |
| `codes` · 코드 | `rqa_common.codes` = 조항번호 추출 정규식. `ErrorCode`·`ResultCode` = enum. 오류 코드 8종 | "조항 코드"·"오류 코드"·"결과 코드" |
| `config` | 폴더 `config/` · `rqa_common.config` · `infra/cdk/rqa_cdk/config.py`(`Ctx`) | 경로까지 적는다 |
| `adapters` | `rqa_common/adapters/`(포트 구현) 대 `ingest/parse/adapters/`(문서 형식 파서) | "포트 어댑터"·"파싱 어댑터" |
| `kg` · `eval` | 리포 폴더 `kg/`·`eval/` · S3 접두사 `kg/`·`eval/` · Aurora 스키마 `kg` | "리포 `kg/`"·"S3 `kg/`"·"`kg` 스키마" |
| `P00`~`P09` | 작업 단위 [1차] | Cedar 정책은 `Cedar P1`, 파싱·적재 구현 조각은 `PI-01` |
| `Q` · `R` · `X` | 작업 단위 [2차]·[3차]·[실험] | 판 접미사는 `.r2`, 받은 결정은 `받은 결정 수집-R6` |
| `S0`~`S9` | 확인 단계 | Amazon S3와 섞이면 "단계 S3". 표본 파일은 `s1_sample.csv` |
| `G` | 골든 문항 `골든 G05` | Guardrails는 `Guardrails G1`, 그래프 구현 조각은 `KG-01` |
| `받은 03` 대 `03-architecture.md` | 받은 문서 번호와 기준선 번호가 겹친다 | 받은 문서는 "받은 NN", 기준선은 파일 이름 |

## 11. 구현 순서

### 11.1 P00 산출물

P00 PR(`feat/p00-kickoff`) 하나에 든다. 기능 코드·CDK 스택·DDL·`sources.yaml` 내용은 넣지 않는다(`14-delivery-plan.md` P00 카드).

| 묶음 | 파일 | 비고 |
| --- | --- | --- |
| 루트 설정 | `pyproject.toml`(작업 공간·`dev` 그룹·ruff·pytest·mypy·import-linter 설정) · `uv.lock` · `.python-version` · `Makefile`(7.3절 P00 대상) · `.env.example` · `.gitignore` 보강 · `.editorconfig` 보강 | 3.1절 · 4.3절 |
| 폴더 골격 | 3.1절 트리의 모든 정본 폴더(`.gitkeep`). `aidlc-docs/`는 만들지 않는다 | `agent-docs/INDEX.md`에 폴더 설명 |
| `common/` | `pyproject.toml` · `constraints-glue.txt` · `rqa_common/`: `envelope`·`errors`·`enums`·`ids`·`s3keys`·`schemas`·`config`·`logging`·`ports`·`aurora`·`adapters/fake` · `py.typed` | 5절 "만드는 작업" = P00인 것만 |
| `contracts/` | 받은 04 목록: `manifest`·`blocks`·`clauses`·`report`·`collect_result`·`sse_events`·`compose_output`·`envelope` + `tool_outputs/{search_clauses,get_clause,revision_chain}` + 스키마마다 `examples/` 1개 + `examples/ids.json`. `examples/history/`·스키마 최상위 `x-schema-version`·하위 호환 검사기는 P00에 만들지 않고 처음 MINOR를 올리는 PR에서(D-103) | 목록 정본은 `05-contracts.md` |
| `config/` | `thresholds.yaml`(P00이 쓰는 키만: `aurora.*`) | 각 작업이 키를 더한다 |
| `tests/unit/` | ids · s3keys(불변식 4·5, 정상·오류 각 2개 이상) · envelope · errors · config(`settings`·`thresholds`·`bundle_path`) · logging(`mask_url`) · aurora(가짜 client) · fake 어댑터 계약 테스트 · 계약 예제·대조 4종 · `config/targets_public.csv`·`s1_sample.csv` 칸 검사(받은 13 §3, 내용은 바꾸지 않는다) | |
| CI·의존성 | `ci.yml`에 잡 `build-test`·`py39` · `dependabot.yml`에 `uv` · `audit` 단계 | 7.3절 · 2.4절 |
| 리포 검사 | `scripts/check-policy.sh`에 픽스처 크기·형식 검사 | `15-test-strategy.md` |
| 문서 | `docs/worklog.md`(머리와 한 줄 형식, D-024. 실험은 같은 파일의 "실험" 표에 실행 한 번 = 한 줄 — `17-experiments.md` 7절) · `AGENTS.md` 2·3·5·7·8절(9절) · `CONTRIBUTING.md` 7절 · `docs/guide/github-settings.md` · `agent-docs/INDEX.md` · `docs/STRUCTURE.md` · README "문서" 절 · `CHANGELOG.md` · `agent-docs/PROGRESS.md` | `AGENTS.md` 4절 |

### 11.2 P01부터

작업마다 이 문서에서 가져가는 것은 각 표의 "만드는 작업"·"작업"·"순서" 칸으로 찾는다: 배포 산출물과 의존 그룹(3.2·3.3절) · 환경 변수·SSM 키(4.3·4.4절) · `rqa_common` 모듈·어댑터·`schemas` 덧붙임(5절) · `make` 대상·CI 잡(7.3절) · Dependabot 생태계(2.3절). 문서 사이에서 통일한 자리: ASL은 `ingest/sfn/collect.asl.json`(P02)·`ingest/sfn/ingest.asl.json`(P05), `revision_chain` SQL은 P06에 `tools/graph/impl.py` → Q10에 `kg/graph_sql.py`, 시점 픽스처는 `tests/fixtures/kg_temporal/`(P05).

## 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-021 | 기술 스택 | 2.1절 표 그대로 확정. P00은 다시 묻지 않고 파일을 만들며 버전 핀만 정한다 | 0 · 2.1 · 2.2 · 2.3 |
| D-022 | 받은 04 목록 밖 스키마 | `contracts/`에 MINOR 덧붙임. 모델 `SourcesFile`·`RawMeta`·`ClauseRulesFile`·`KbMetadata`·`QueryPlan` | 5 · 11.2 |
| D-023 | Claude Code 권한 초안 | 개인 `.claude/settings.local.json`에만 | 9 |
| D-024 | 운영 기록 | `docs/worklog.md` 하나 | 3.1 · 4.2 · 11.1 |
| D-109 | P00 구현 값 | mypy 대상 3.10 · 3.9 venv pytest 8.4.2 · P00 핀 표 · `make audit`·`scripts/check_deps.py` | 2.1 · 2.3 · 2.4 · 7.3 |
| D-112 | P02 구현 값 | zip 플랫폼 `aarch64-manylinux_2_28` · `scripts/build_lambdas.py` · P02 핀 | 2.3 · 3.3 |
| D-025 | `make` 대상·마커·CI 잡 | 7.2·7.3절 표. CI 잡은 P00 PR에서 `ci.yml`에 더한다 | 2.2 · 3.1 · 7.2 · 7.3 |
| D-026 | 3.9 검증 · 계약 원천 · import 방향 · ID 전파 | 작업 공간 밖 3.9 venv · 스키마 파일이 원천(생성기 없음) · `import-linter` · `query_id` 전파 규칙 | 2.5 · 3.2 · 5 · 6.2 |
| D-027 | 계약 검사 범위 | `make contracts`가 하위 호환까지(처음 MINOR를 올리는 PR부터, D-103). 가짜 어댑터도 계약 테스트 통과. `schema_version` 패턴 | 5 · 7.3 |
| D-028 | 수집기 연락처 | `RQA_COLLECTOR_CONTACT`(context에서만 주입) | 4.3 |
| D-041 | Node 버전 | 24.22.2. kordoc이 안 돌면 멈추고 묻는다 | 2.1 · 2.3 |
| D-043 | 구간 센티널 상수 | `VALID_FROM_UNKNOWN`·`VALID_TO_OPEN`을 `rqa_common.ids`에 | 5 |
| D-050 | SQL 테스트 | CI PostgreSQL 서비스 컨테이너, 마커 `pg`, `adapters/pg_local.py` | 2.1 · 5 · 7.1 · 7.3 |
| D-057 | 조합 노드 기본 모델 | Haiku 5.5로 시작 | 2.1 |
| D-060 | 모델 허용 목록 · LiteLLM · Prompt Management | 허용 목록 대조는 P06(`rqa_common.models`), LiteLLM은 R11, Prompt Management는 만들지 않는다 | 1.2 · 2.1 · 2.4 · 5 |
| D-064 | SPA 토큰 | Amplify v6 + `sessionStorage` | 2.1 · 8 |
| D-077 | 그래프 모델 키 | SSM `kg_propose`·`kg_verify` | 4.4 · 5 |
| D-086 | Trail 버킷 암호화 | 2차 최종도 SSE-S3 | 1.2 |
| D-093 | 배포 수명 대상 | `make deploy`·`down`·`down-all`·`pause`·`resume`·`leftovers`·`user`(사람 실행) | 7.3 |
| D-095 | ID 정규식 한 모듈 | `rqa_common.ids` | 5 |
| D-096 | LLM 호출 규칙 | `LLM.structured()` 하나, `temperature` 안 보냄 | 2.1 · 5 |
| D-106 | P00 진행(옛 D-097 scope 추천 대체) | `AGENTS.md` 6절 흐름. scope 추천은 b 리포 몫 | 2.2 |
| D-099 | 폐지 문서의 `doc_status`(DN-14) | `doc_status` 판정 함수는 `rqa_common` 하나, P05부터 | 5 |
| D-100 | 일과 뒤 `make pause` 기본(DN-71) | `pause`가 기본, 오래 안 쓰면 반출 뒤 `down-all`, `down`은 고장·재설치용 · Cognito는 `RqaData` · 모델 ID 정본 `config/models.yaml`, SSM은 배포 때 만든다 | 1.1 · 1.2 · 2.1 · 2.3 · 4.2 · 4.4 · 7.3 |
| D-101 | 파싱 골든셋 원문(DN-72) | H-28로 확인해 `license`에 적은 출처만 짧은 발췌, 그 밖은 합성 글 | 3.1 · 7.2 |
| D-102 | 정합성 보정(재검토 2) | Secrets 7개 · Agent props 시크릿 2개 → Q13부터 1개 · `PHASE=2`는 처음 Q PR · 사유 요약 Lambda(Q01) · `kg-propose`는 Q10 · 번들(`kg/`·`config/`, `RQA_BUNDLE_ROOT=/var/task`) · `CfnOutput` 안 씀 · `thresholds` 묶음 키 · 환경 변수 4개 · `DateResult.repealed_date` · `pick_check_needed()`는 P02 · allowlist 밖 모델은 기본값 + 로그 · 오류 코드 정본은 `05-contracts.md` · 불변식 3 · `golden` 마커 · 커버리지 · CDK CLI `npx cdk` · `make` 대상 시점 · parse-ci 필수 아님 · 로컬 배포는 `develop`도 | 1.2 · 2.3 · 3 · 4 · 5 · 6.1 · 7 · 8 |
| D-103 | 과도 정리 | 권한 경계 묶음·`RqaAccess` 만들지 않음 · `law_cfr`는 enum + 합성 픽스처 · `x-schema-version`·하위 호환 검사기는 처음 MINOR PR · 일일 상한은 웹 하나 | 0 · 1.2 · 2.1 · 5 · 6.1 · 7.3 |

- 남은 사람 결정: 없음.

## 받은 설계와 다른 곳

| 받은 문서 | 기준선 | 이유(D-nnn) |
| --- | --- | --- |
| 리포 루트 `rqa/` | 이 리포(`aidlc_workshop`) 루트에 정본 폴더 | D-015 |
| 설계 문서는 트리의 `docs/design/` | 받은 묶음 `inputs/design/`(참고), 기준선 `agent-docs/design/` | `inputs/README.md` 2절 · D-018 |
| AI-DLC 산출물 `aidlc-docs/` | 산출물 폴더 없음(기준선이 정본, D-105). P00은 `aidlc-docs/`를 만들지 않는다 | 받은 13 §5 · D-105 |
| 루트 `CLAUDE.md`에 초안 전문 · `memory/rqa-project-rules.md` | `AGENTS.md` 한 곳(`CLAUDE.md`는 import만, 9절) | `inputs/README.md` 2절 · D-105 |
| 브랜치 `p00-kickoff` · `develop → PR → main` · 커밋 `[영역] 무엇` | 브랜치 `<종류>/<이름>`(예 `feat/p00-kickoff`), PR 대상 `develop`, Conventional Commits 한글 요약 | `CONTRIBUTING.md` 1·2절 |
| `.github/workflows/pr.yml`(lint·test·contracts) 신규 + gitleaks | 기존 `ci.yml`에 잡 `build-test`·`py39`를 더한다. `policy`(gitleaks 포함)·`pr-rules`는 그대로 | D-017 · D-025 |
| 스택은 "제안", P00이 정함 | 확정. P00은 버전 핀만 | D-021 |
| 파싱 컨테이너 Node 20 이상 · SPA Node 20 LTS · WSL Node 22(받은 `setup/aws_setup.md` §6) | Node 24.22.2 고정 · npm 12.2.1 이상(쓰는 곳 전부) | `AGENTS.md` 2.1 · D-041 |
| 받은 P00 "할 것"의 contracts 줄에 `rqa_common.models` | `rqa_common.schemas` | 받은 12 #9 |
| 받은 P00: 모듈 이름으로 "빈 인터페이스와 최소 구현" | 모듈 파일은 5절의 "만드는 작업"에서 만들고 완전히 구현한다 | `AGENTS.md` 8절(빈 stub 금지, D-107) |
| 받은 P00: 폴더마다 README 한 줄 | `.gitkeep`만. 폴더 설명은 `agent-docs/INDEX.md` 한 곳 | `AGENTS.md` 4절(문서 등록 규칙) |
| 받은 02 §6 초안 "지금 범위는 1차다" | 1차 + 2차 전부, 그다음 3차 | 받은 13 §1·§4 |
| "12/7 고정" 같은 날짜 | 해당 작업에서 확인(2.3절·확인 필요 표) | 받은 13 §1 · `AGENTS.md` 4절 |
| 받은 05 §3.5: 건수 게이트 [1차], 적재 마무리 Lambda `rqa-ingest-finalize` | 건수 게이트는 [2차] Q09, 마무리는 SF SDK 통합 | 받은 12 #6·#7 |
| 받은 05 §3.1: 권한 경계 정책 [1차] | 만들지 않는다. Q17은 OIDC 역할 2개 + `sub` 고정까지, 경계는 `profile = prodlike` 참고 표로만(`13-infra-security-ops.md`) | 받은 12 #15 · 받은 P01 · D-103 |
| 받은 05 §3.4: Cognito는 `RqaAgent` | `RqaData`(유지 스택). `RqaAgent`·`RqaWeb`은 참조만 | `make pause`·`down` 뒤에도 사용자·`sub`가 남게(D-100) |
| 받은 05 §0·§3.8: 선택 스택 `RqaAccess` | 만들지 않는다. SQL은 Query Editor(Data API) | D-103 |
| 받은 05 §3.4: SSM `/rqa/models/*` 기본값이 `config/models.yaml` | `config/models.yaml`이 정본이고 SSM은 배포 때 그 값으로 만든다 | 다시 배포해도 모델 값이 같게(D-100) |
| 받은 09 §7 모델 "코드 기본값" · 조합 Sonnet | `config/models.yaml` 기본값 → `ConfigError`. 조합은 Haiku로 시작 | 받은 05 §3.4 · 받은 02 §4.5 · D-057 |
| 받은 05 §6.1: CDK CLI는 `npm i -g aws-cdk@2` | `infra/cdk/package.json` + 잠금 파일, `npx cdk` | 떠다니는 버전 금지(`AGENTS.md` 2.1 · D-102) |
| 받은 09: 2차에 LiteLLM 계층 · Prompt Management | LiteLLM은 R11, Prompt Management는 만들지 않는다 | D-060 |
| `docs/worklog.md` · `docs/metrics.md` · `docs/playbook.md` | `docs/worklog.md` 하나(측정값·시작값 변경·실험 결과·배포 확인 수치). 한 일은 `CHANGELOG.md`·`agent-docs/PROGRESS.md` | D-024 |
| `.claude/settings.json`에 권한 초안 · 정본 트리 루트에 `.mcp.json` | 권한 초안은 개인 `.claude/settings.local.json`에만 · `.mcp.json`은 만들지 않는다 | D-023 · `AGENTS.md` 3절 |
| 받은 02 §3 Makefile 대상 6개 · 마커 `unit`(기본) | 7.3절 대상 · 마커 5개(`unit` 마커는 없다 — 표시 없는 테스트가 기본) | D-025 |
| 3.9 문법은 `ruff` 타깃으로만 지킴 · 스키마·Pydantic 모델·생성 스크립트 `contracts/gen.py`가 함께 있음 · 폴더 경계가 규칙 문장뿐 · 로그 ID의 전파 규칙 없음 | 3.9 venv에서 실제로 돌린다(`make test-py39`) · 스키마 파일이 원천이고 생성기 없이 대조 테스트 4개 · `import-linter` · 6.2절 ID 전파 규칙(+ 헤더 `X-Query-Id`·로그 칸 `git_sha`) | D-026 |
| 포트 6개의 메서드(받은 02 §4.9) · `to_sql_params` 6형 · `query(..., page=…)` 메모 | 덧붙임: `LLM.structured` · `ObjectStore.exists`·`delete` · `Registry.query(index=)` · `Sql.execute`·`batch` · float·`date`·`datetime` · `query_paged` | D-096 · 덧붙이기만 |
| DB 시험은 `rqa_test` 스키마에서만 | 자동 테스트는 CI PostgreSQL, `rqa_test`는 배포 뒤 스모크 | D-050 |
| ASL 위치 `ingest/sfn/`(파일 이름 없음) | `ingest/sfn/collect.asl.json` · `ingest/sfn/ingest.asl.json` | 문서 사이 통일 |
| 리랭크 호출에 `region_name="ap-northeast-1"` | `RQA_RERANK_REGION`으로 주입 | 하드코딩 금지(4.2절) |

## 확인 필요

이 세션에서 AWS·라이브러리 사실을 직접 확인한 것은 없다. 배포·설치해 봐야 아는 것만 남긴다.

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| Glue Python Shell의 Python 버전 | P00(문서 확인) · P05 배포 | Glue 문서·작업 실행 로그. 3.11 이상이면 2.5절 규칙대로 올린다 |
| uv 작업 공간의 `requires-python` 교집합 동작 · `ruff`의 `per-file-target-version`·`keep-runtime-typing` 키 | P00 | 설치한 버전에서 `make lint`·`make test-py39`로 확인 |
| `pydantic` v2 최신판의 Python 3.9 지원(안 되면 `constraints-glue.txt`에서 지원 판으로 고정) | P00 | 3.9 venv 설치 |
| `aws-cdk-lib`(jsii)가 Node 24.22.2에서 경고 없이 도는지 | P01 | `make synth` |
| `strands-agents`·`bedrock-agentcore`·`mcp` 고정 버전, MCP SDK 2.x의 `MCPServer` | P06 · Q13 | 설치 시점 릴리스 확인 → `uv.lock` |
| kordoc·pdfplumber 고정 버전, kordoc가 Node 24.22.2에서 동작 | P04(CI `build-test`의 `make engine-smoke`: `npm ci` + 합성 PDF 1건 파싱, D-114) · P04 배포 | 컨테이너 빌드 + RIE 스모크(H-31) |
| AgentCore L2 alpha 패키지 이름, Runtime 속성 이름(JWT 인바운드 · Authorization 헤더 허용 · 유휴 900초) | P06 | 배포 때 문서 확인. 막히면 그 부분만 AgentCore CLI(H-34) |
| Gateway·Policy·Memory의 CDK 지원 범위, `cognito:groups`를 Cedar에서 바로 비교할 수 있는지, Gateway 너머 `query_id` 전달 | Q13 · Q14 | 문서·정책 엔진으로 확인(H-42) |
| 글로벌 추론 프로파일 ID와 플랜에서의 호출 가능 여부 | P06 배포 전 | 서울 콘솔 → `config/models.yaml`(H-21) |
| Data API 결과 크기 한도 · 0 ACU 재개 지연 | P01 · P05 배포 | 문서 확인 → `query_paged` · 실측 → `aurora.resume_retries`(H-33) |
| KB 사이드카 파일 이름 `X.txt.metadata.json` | P05 배포 | KB 문서 대조 → `s3keys.curated_meta_key`(H-32) |
| Glue zip 안 데이터 파일 읽기(안 되면 `--extra-files`) | P05 배포 | Glue 실행 로그 |
| WSL arm64 이미지 빌드 시간(20분 넘으면 Actions arm64 runner) | P04 배포 | 시간 측정(H-31) |
| 설치 스크립트가 필요한 Node 의존성 | P04 · P07 | `allowScripts`에 사람 승인 |

## 수용 기준

- [ ] [P00] `make check` 오류 0(`lint`·`typecheck`·`test`·`contracts` 통과, `synth`는 "건너뜀"으로 성공 종료). `make test-py39` 통과.
- [ ] [P00] 루트 폴더 이름이 3.1절 트리와 같고 `aidlc-docs/`가 없다.
- [ ] [P00] `rqa_common`에 5절에서 "만드는 작업"이 P00인 모듈만 있고 빈 stub이 없다. ID 헬퍼·S3 키 빌더 테스트(정상·오류 각 2개 이상)가 통과한다(불변식 4·5).
- [ ] [P00] 11.1절 산출물이 같은 PR에 있고 CI `policy`·`pr-rules`·`build-test`·`py39`가 초록이다.
- [ ] [P00] `import-linter`가 3.2절 방향을 검사하고, 일부러 어긴 import로 `make lint`가 실패함을 확인했다.
- [ ] [P00] Node를 쓰는 설정이 `.nvmrc`(24.22.2)를 읽고 떠다니는 태그가 없다.
- [ ] [P00] 버전·이름이 이 문서와 다르게 정해졌으면 같은 PR에서 이 문서를 고쳤다.
- [ ] [P01] `make synth`(`npx cdk synth`)가 Docker 없이 스택 3개를 합성하고, 코드에 12자리 계정 값이 없으며 리전 문자열은 `Ctx` 기본값 한 곳에만 있다. 모든 리소스에 태그 `project=rqa`가 붙는다. CI 잡 `pg`가 초록이다.
- [ ] [P01~P08] 새 리소스 이름·환경 변수·SSM 키가 4절 규칙을 따른다(리뷰 때 diff로 확인).
- [ ] [P02] `make build-lambdas` 산출물이 리포 경로를 보존하고 핸들러 문자열이 3.3절 꼴이다.
- [ ] [P05] 불변식 1~3이 `tests/unit`에 있다(3번은 `final`로 적재된 판 수 기준).
- [ ] [P06] 도구·핸들러 반환이 봉투이고 오류 코드가 8종 안이며 0건은 `not_confirmed=true`다.
- [ ] [P06·P07] 요청 1건이 JSON 로그 한 줄이고 금지 값이 없으며(`mask_url` 단위 테스트 포함) `query_id`가 FastAPI·Runtime·`tool_call` 줄에 같은 값으로 남는다.
- [ ] [P06] Cognito User Pool·그룹·앱 클라이언트가 `RqaData` 템플릿에 있고 `RqaAgent`·`RqaWeb`은 props로 참조만 한다. SSM `/rqa/models/*` 값이 `config/models.yaml`에서 온다(D-100).
- [ ] [P07] Function URL 직접 호출은 403, 토큰 없는 `/api/chat`은 401이다.
- [ ] [2차 Q13] Runtime 역할에서 `bedrock:Retrieve`와 `rqa/aurora-readonly`가 빠지고(props 시크릿 ARN은 `logwriter`만) 도구가 Lambda 2개로 옮겨졌다.
- [ ] [2차 Q17] OIDC 역할 2개와 `sub` 고정만 있고 권한 경계 묶음·`RqaAccess`가 없다(D-103).
- [ ] 남은 사람 결정(DN)이 없다.
- [ ] [2차 Q01~Q19] 폴더·모듈·리소스 이름을 바꾸지 않고 덧붙이기만 했다.
- [ ] [3차 R17] `RQA_RUNTIME_PROFILE`만 바꿔 `aws`·`hybrid-kb`·`local`에서 같은 골든셋이 돈다.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
