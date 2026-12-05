# 04 Units — 단위 분해 초안 (1차)

> AI-DLC Units Generation 입력. 원문 a9_01의 단위 정의(U1 수집·파싱 · U2 KB·검색 · U3 에이전트 · U4 웹)를 1차 범위로 줄였다. v1은 단위를 **차례로** 끝낸다(설계+코드 → 다음 단위)(확인: v1 `core-workflow.md`). 순서는 U1 → U2 → U3 → U4.
> 담당은 원문 a9_08 역할 분담 기준이고 현장 배분은 동률 확인.

## 0. 공통 기반 (단위 아님 — AI-DLC `construction/shared-infrastructure.md`에 해당)
- CDK 앱, SecurityStack · NetworkStack · DataStack(S3 · KMS · Aurora 0 ACU · DynamoDB 레지스트리 · Secrets · DDL), `rqa_common`, `contracts/`.
- 리허설 코드를 가져오면 이미 있음. 없으면 U1 Code Generation 첫 단계로 만든다.
- 끝났다는 증거: `cdk synth` 통과 → Security → Network → Data 배포 · Haiku 5.5 · Titan V2 호출 1회씩 성공.

## 1. 단위 표

| 단위 | 담는 것 (1차) | 담당(원문 기준) | 의존 | 끝났다는 증거 |
|---|---|---|---|---|
| U1 수집·파싱 | `sources.yaml`·표본 추출 · 수집 Lambda(API·HTTP) · 해시 판정 · 레지스트리 · `raw/`·매니페스트 · 수집 SF(Map) · 손 수집 등록 · 날짜 규칙 엔진·근거 계층·결과 CSV 생성 함수 · 파싱 Lambda(API XML·kordoc·pdfplumber)·조항 분할·`report.json` | 수집·SF: ETL 담당 · 파싱 Lambda: 동률 · 레지스트리: DB 담당 | 공통 기반 | 기관 8개 층 모두 `raw/`에 1건 이상 · 행마다 status · 표본 CSV 모든 행에 날짜 또는 check_needed · 규정 문서마다 `report.json` 스키마 통과 |
| U2 KB·검색 | 적재 SF(Map A → Glue `rqa-load` → KB 수집 1회) · meta.clause upsert · 판 유효 구간 · kg 간선 3종 · `curated/kb/` + 사이드카 · Bedrock KB(Aurora pgvector, HYBRID, Titan V2) | Aurora·kg·KB 연결: DB 담당 · Glue·SF: ETL 담당 · 적재 SF 골격·KB 수집: 동률 | U1 | KB 수집 실패 0 · 숫자 필터 + HYBRID Retrieve 1회 · 자기 조각 1위 스모크 · 구간 겹침 0 · 현행 판 1개 · 개정 사슬 1개 조회 |
| U3 에이전트 (+ 평가) | 도구 3개(`search_clauses`·`get_clause`·`revision_chain`) · 질의 처리 · Strands 에이전트 1개 · 조합 · 인용 검증(코드) · Runtime 진입점 · AgentStack(Cognito·Runtime·SSM 모델) · 골든셋 형식·`check_gold`·r@5·인용 정확도·LLM 채점·날짜 골든셋 대조 | 동률(평가 포함) · 골든셋 정답 검수: 공통 | U2 | 유형 3종(조항 검색·개정 이력·기관 비교)에 각 1개씩 인용 붙은 답 · "답 없음" 문항에 cannot_answer · 평가 결과 JSON + `app.eval_run` 1건 |
| U4 웹 | FastAPI(`/api/chat` SSE · `/api/clauses` · `/api/collect/results.csv`) · SPA(로그인 · 채팅+인용 카드 · CSV 버튼) · WebStack(CloudFront OAC · S3 · Function URL 스트리밍) | 동률(AI-DLC 생성) | U3(채팅) · U1(CSV) | 브라우저에서 질문 1개 → 단계 표시 → 답 · CSV 파일이 엑셀에서 열림 · POST·SSE 왕복 1회 |

## 2. 단위별 AI-DLC 단계 권장 (시간 절약)

| 단위 | Functional Design | NFR Req/Design | Infrastructure Design | Code Generation |
|---|---|---|---|---|
| U1 | 실행(날짜 근거 계층·판정 규칙이 핵심) | 생략 요청 | 실행(SF·Lambda·컨테이너) | 실행 |
| U2 | 실행(판 구간·간선·사이드카) | 생략 요청 | 실행(KB·Glue) | 실행 |
| U3 | 실행(인용 검증·필터 강제) | 생략 요청 | 실행(Runtime·Cognito) | 실행 |
| U4 | 짧게(화면 2개) | 생략 요청 | 실행(CloudFront·OAC) | 실행 |

NFR은 02_requirements 5절과 03_constraints로 이미 정해졌으므로 생략을 요청한다(추정: 시간 절약 판단, 동률 확인).

## 3. 단위 사이 계약

| 주는 쪽 → 받는 쪽 | 무엇 |
|---|---|
| U1 → U2 | `manifests/{run_id}.json`, `parsed/.../clauses.json`, 레지스트리 판 항목 |
| U2 → U3 | KB ID·메타데이터 키, `meta.clause`, `kg.node`·`kg.edge` |
| U3 → U4 | Runtime 호출(JWT), `sse_events`·`compose_output` 계약 |
| U1 → U4 | 결과 CSV 생성 함수 |

## 4. 1차에서 단위에 넣지 않는 것
Playwright·Harness·Scheduler·247건(U1 2차) · Map B·Glue 3종·게이트 전부·SNS(U2 2차) · 리랭크·번역 튜닝·TBox·간선 4종(U2 2차) · Graph 6노드·Gateway·Policy·Guardrails·Memory(U3 2차) · 뷰어·검토함·대시보드(U4 2차).
