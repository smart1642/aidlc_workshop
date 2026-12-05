# 03 Constraints — 기술 환경·제약 (AI-DLC Technical Environment)

> AI-DLC v1 입력 문서(Technical Environment). AI-DLC 안내대로 허용·금지를 표로 분명히 하고, 금지에는 이유와 대신 쓸 것을 적는다. (형식 근거 — 확인: https://github.com/awslabs/aidlc-workflows/blob/v1/docs/writing-inputs/inputs-quickstart.md)
> 여기 적힌 계약과 금지는 **바꾸지 않는다. 바꿔야 하면 멈추고 사람에게 묻는다.**

## 1. 언어·런타임·프레임워크

| 구분 | 쓰는 것 | 메모 |
|---|---|---|
| 언어 | Python(백엔드·Lambda·Glue·CDK), TypeScript/JavaScript(SPA), Node 20(kordoc 실행용) | 정확한 버전은 리허설 저장소 설정을 따른다(`docs/inputs/design/02_repo_and_conventions.md`) |
| IaC | AWS CDK(Python) | 스택: Security · Network · Data · Agent · Ingest · Web (Observability는 2차) |
| 에이전트 | Strands Agents + Bedrock AgentCore Runtime | Strands 버전은 리허설에서 고정한 값 그대로(현장에서 안 바꿈) |
| 웹 | FastAPI(경로 접두사 `/api`) on Lambda Function URL(응답 스트리밍), SPA는 Vite + React | |
| 파싱 | 법령·행정규칙 API XML, kordoc(HWP·HWPX·PDF), pdfplumber | 파서 버전 고정, `parser_version`에 기록 |
| 테스트 | pytest(AWS 없이 단위 테스트, moto·가짜 어댑터), CDK assertions | 실사이트는 `tests/live` 수동 |
| 공통 코드 | `rqa_common` 한 패키지(`common/`) | 에이전트·Lambda마다 사본 금지 |

## 2. 리전·모델

| 항목 | 값 |
|---|---|
| 기본 리전 | 서울 `ap-northeast-2` |
| 예외 | 리랭크(Cohere Rerank 3.5)만 도쿄 — **1차는 리랭크를 쓰지 않음**(2차) |
| LLM | Claude 5.5 Haiku · Sonnet · Opus(글로벌 추론 프로파일). 배치: 질의 처리 Haiku, 조합 Sonnet, 채점 Opus(원문 기준, 추정 배치는 09 문서) |
| 임베딩 | Titan Text Embeddings V2 |
| 모델 ID | SSM `/rqa/models/*` 또는 `config/models.yaml`에서 읽는다. 코드에 모델 ID 문자열 금지 |

## 3. 허용 서비스 (1차)

CloudFront(OAC) · S3 · Lambda(Function URL, 컨테이너 포함) · Cognito · Step Functions(Map) · Glue Python Shell(1개, `rqa-load`) · Bedrock(모델·KB·KB 수집) · Bedrock AgentCore Runtime · Aurora PostgreSQL Serverless v2(최소 0 ACU, **Data API만**) · DynamoDB · KMS · Secrets Manager · SSM Parameter Store · CloudWatch Logs · CloudTrail · Budgets · ECR(CDK 자산) · VPC(Aurora 전용 격리 서브넷 + S3 게이트웨이 엔드포인트)

## 4. 금지·제외

| 쓰지 않음 | 이유 | 대신 |
|---|---|---|
| Neptune | 최소 과금이 큼 | Aurora `kg.node`·`kg.edge` |
| OpenSearch | 최소 과금이 큼 | Bedrock KB + Aurora pgvector(HYBRID) |
| Aurora DSQL | pgvector 미지원 | Aurora PostgreSQL Serverless v2 |
| Aurora 퍼블릭 접근 | 포트 노출, 0 ACU 일시정지를 깨움 | Data API, Query Editor |
| NAT Gateway · IGW · 퍼블릭 서브넷 · 인터페이스 엔드포인트 | 고정비, VPC 안에서 인터넷·AWS API 부를 자원 없음 | Lambda·Glue·Runtime은 VPC 밖, S3 게이트웨이 엔드포인트 |
| WAF | 사용자는 팀원 소수, 전부 Cognito 인증 | OAC + Function URL AWS_IAM, JWT 검증, Lambda 예약 동시성, Budgets |
| BDA(Bedrock Data Automation) | 서울·한국어 문서 미지원 | kordoc · API XML · pdfplumber (스캔은 2차 Textract) |
| Athena Federated Query로 Aurora 조회 | VPC 커넥터 → NAT·엔드포인트 필요 | Aurora는 Query Editor, S3는 Athena |
| Glue Connection(VPC 안 실행) | NAT·엔드포인트 필요 | Data API |
| EBS·EFS | 쓸 일 없음 | S3, Lambda `/tmp` |
| SageMaker Studio | 팀 개발 환경 아님 | 로컬 WSL + Kiro |
| 장기 액세스 키 | 보안 | IAM Identity Center(SSO) 임시 자격 |
| 1차에서 2차 요소 | 범위 | 01_vision.md "하지 않음" 표 |

## 5. 계약 (ID · 스키마 · 경로) — 변경 금지

| 계약 | 값 |
|---|---|
| 조항 ID | `clause_key`(판이 바뀌어도 같음, 예 `MFDS/GMP고시/제12조의2`) · `clause_ver_id = clause_key@{version_id}` · `version_id = YYYY-MM-DD`(조용한 정정 `.r2`) · `text_sha` |
| S3 | `raw/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json` · `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/{blocks,clauses,report}.json` · `curated/kb/` · `manifests/{run_id}.json` · `staging/` · `kg/` |
| 레지스트리 | DynamoDB 문서 레지스트리(문서·판 상태, `parsed_prefix`, `doc_status`, 날짜·근거) |
| Aurora 스키마 | `meta`(clause, clause_change) · `kg`(node, edge, judgement) · `review` · `app`(query_log, eval_run, eval_item) · `bedrock_integration`(KB) |
| KB 메타데이터 | agency · doc_type · doc_id · version · valid_from · valid_to(YYYYMMDD 정수, 현행 99991231) · doc_status · version_basis · window_state · language · clause_key · clause_ver_id · piece_no. 필터 `valid_from ≤ as_of < valid_to AND doc_status = final` |
| 결과 CSV 18칸 | site_code · url · kind · version_name · enacted_date · effective_date · revised_date · date_basis · date_snippet · confidence · is_current · status · reason_summary · reason_quote · source_url · check_needed · ref_enfc · diff_vs_ref |
| `date_basis` 순서 | api_field → text_effective → page_field → text → file_name → collection |
| 스키마 파일 | `contracts/` — manifest · blocks · clauses · collect_result · sse_events · compose_output · tool_outputs/*.schema.json |
| API | `/api/...` — `POST /api/chat`(SSE: meta·stage·final·abort·error + ping) · `GET /api/clauses` · `GET /api/collect/results.csv` |
| 저장소 폴더 | `common/ kg/ tools/ agent/ ingest/ glue/ web/ contracts/ config/ infra/cdk/ db/migrations/ tests/ eval/ local/ docs/ aidlc-docs/` |
| DB 변경 | `db/migrations/{날짜}_{이름}.sql` + `_rollback.sql` 짝 |

세부 정의의 정본은 `docs/inputs/design/04_contracts.md`(가져온 경우)와 `contracts/*.schema.json`이다.

## 6. 설계 규칙 (원문 "Kiro 입력 문서에 넣을 문장" 전부)

"1차"가 "—"인 줄은 2차 기능에 대한 규칙이다. 1차 코드가 그 기능을 만들지 않더라도, 만들 때는 이 규칙을 따른다.

| # | 규칙 | 1차 |
|---|---|---|
| C1 | 그래프 스키마·이름표·주제·인용 규칙은 Git YAML이 정본이고 Aurora에는 행만 둔다. 코드에 라벨·간선 이름을 하드코딩하지 않는다 | O(간선 3종 이름도 설정에서) |
| C2 | 노드 ID는 `kg_schema.yaml`의 idRule로만 만든다. 모델이 ID를 만들지 않는다 | O(규칙 출처는 08 문서) |
| C3 | 모델은 SQL을 쓰지 않는다. 그래프 도구가 tbox 경로를 매개변수 SQL로 만들고 공통 WHERE를 항상 붙인다 | O(`revision_chain`) |
| C4 | 판의 시작일은 시행일 → 발행일 → 발행 기준 판 날짜 순이고 수집일은 쓰지 않는다. 시작일 모르는 판은 과거 날짜에 시행 중이라 답하지 않는다 | O |
| C5 | 글에서 뽑은 간선은 evidence가 필수다. 모델 연결은 닫힌 목록에서 고르고 다른 호출이 검증한다. UNSURE는 draft다 | —(1차 간선은 규칙 간선만) |
| C6 | 재검색·종료·점수·인용 검증·시점 필터·도구 예산은 코드가 정한다. LLM은 판단 재료만 낸다 | O |
| C7 | 공통 코드는 `rqa_common` 한 패키지다. 도구 핸들러는 모르는 인자 키를 무시한다 | O |
| C8 | 도구 설명문은 6항목 틀로 쓰고 오류는 코드 + 다음 행동 힌트로만 준다. Gateway 노출은 허용 목록이고 쓰기 도구는 없다 | O(설명문·오류) / Gateway는 2차 |
| C9 | 수집 때 뽑은 텍스트는 변경 감지에만 쓰고, 검색용 조항은 적재에서 원본을 다시 파싱해 만든다 | O |
| C10 | 판 표기가 같고 본문 해시만 다르면 새 판을 만들지 않고 검토함에 올린다. 다른 해시가 오면 과거 판 중 같은 해시를 먼저 찾는다 | 06 문서 1차/2차 구분 따름 |
| C11 | 차단·점검 주소이거나 이전 본문(2,000자 이상)의 20% 미만이면 새 판을 만들지 않는다 | 06 문서 1차/2차 구분 따름 |
| C12 | 목록·데이터 페이지(`kind: list_page`)는 판·KB·그래프·개정 알림 대상이 아니다 | O |
| C13 | 같은 호스트에서 연속 2번 실패하면 남은 요청을 생략하고 생략도 기록한다. robots.txt는 기본으로 따르고 예외는 사유와 함께 적는다 | O |
| C14 | 파서(kordoc·pdfplumber·textractor) 버전을 고정하고 `parser_version`에 넣는다 | O(textractor는 2차) |
| C15 | 조항 수가 기대의 절반 미만이면 일반 규칙으로 다시 파싱하고 검토함에 올린다 | O |
| C16 | 검색은 원문 질의를 항상 남기고 번역 질의를 더한다. 문서당 결과 상한은 리랭크 뒤에 적용한다 | O(리랭크는 2차) |
| C17 | 기관 필터 결과가 k보다 적으면 기관 필터만 빼고 한 번 더 검색한다 | O |
| C18 | 호출 한도를 넘으면 그 실행은 실패다. 남은 문서를 건너뛰고 다음 단계로 넘어가지 않는다 | O |
| C19 | 문턱값(10% 감소 · 2,000자/20% · 연속 2회)은 시작값이고, 바꾸면 값과 이유를 작업 로그에 남긴다 | O |
| C20 | 날짜는 `sources.yaml`에 사람이 승인한 패턴으로만 뽑는다. 승인 전 사이트는 "패턴 미확인"으로 둔다 | O |
| C21 | 모든 날짜에 근거 이름(`date_basis`)과 읽은 글을 함께 저장한다. 수집일까지 내려간 날짜는 "확인 필요"이고 시행일 칸은 비운다 | O |
| C22 | 날짜는 코드가 정하고 LLM은 사유 요약만 쓴다. 요약의 인용은 원문에 글자 그대로 있어야 하고, 다른 호출이 CORRECT·WRONG·UNSURE로 검증한다 | O(날짜는 코드) / 요약은 2차 |
| C23 | 받은 페이지가 차단·점검·오류 페이지로 의심되면 날짜를 쓰지 않는다 | O |

## 7. 보안·운영 규칙

- 계정 ID · 리전 · ARN · 시크릿 · 모델 ID · User Pool ID를 코드에 하드코딩하지 않는다. CDK는 context 값, 실행 코드는 환경 변수·SSM·스택 출력.
- 배포 대상 계정은 `allowed_accounts`(리허설 계정·해커톤 계정 두 개)만. 다른 계정이면 실행을 멈춘다.
- 기존 시스템 코드·비공개 데이터(참조 목록 CSV 등)는 저장소에 넣지 않는다.
- 수집 원문과 LLM 답은 신뢰하지 않는 입력이다(02_requirements NFR-4).
- 비용 태그 `project=rqa`. Aurora 최소 ACU 0. AgentCore 세션 유휴 타임아웃·최대 수명은 CDK에 명시.
- 작업 로그 `docs/worklog.md`: 배경 · 작업 내용 · 결과(수치) · 후속, 덧붙이기만.

## 8. 테스트

| 종류 | 어디 | 언제 |
|---|---|---|
| 단위 | `tests/unit` (AWS 없이) | 모든 코드 변경 |
| 골든셋 | `tests/golden/{parse,qa,dates}` | 평가 때 |
| 실사이트 | `tests/live` | 사람이 수동 |
| 인프라 | CDK assertions(NAT 0, Aurora 0 ACU, 버킷 암호화·퍼블릭 차단) | 스택 변경 때 |

## 9. 예제 코드
AI-DLC는 예제 코드 패턴을 주면 그 꼴을 따른다(확인: inputs-quickstart "Example code patterns"). 리허설 코드 반입이 허용되면 그 저장소의 실제 파일을 예로 가리킨다: 도구 1개(`tools/`), Lambda 핸들러 1개(`ingest/`), 테스트 1개(`tests/unit/`). 반입이 안 되면 예제 없이 진행한다(지어내지 않음).
