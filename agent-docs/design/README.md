# rqa 설계 기준선

> rqa(외부 규제 문서 Q&A) **전체 코드 개발을 위한 설계**. 받은 설계 묶음 v10([`docs/inputs/`](../../docs/inputs/README.md))을 이 리포 전제에 맞춰 판정 순서대로 풀고, GraphRAG·에이전트 전문가 검토를 더했다 (D-018).
> 기준일 2026-12-04 · 에이전트용 문서(표·목록). 사람이 볼 것은 [`HANDOFF.md`](../../HANDOFF.md)(확인) · [`DECISIONS-NEEDED.md`](../../DECISIONS-NEEDED.md)(결정).

## 1. 한눈에

| 항목 | 값 |
| --- | --- |
| 만드는 것 | 규제 사이트 수집 → 날짜·개정 이력(결과 CSV) → 조항 파싱 → 벡터 DB + 그래프 → 에이전트가 근거 조항과 함께 답 → 웹 채팅 → 평가 |
| 범위 | 1차(P00~P08) → 2차(Q01~Q19) → 3차(R01~R18), 실험 X01~X40은 선택. 1차·2차는 만드는 순서이고 최종 상태는 2차 |
| 구성 | AWS 서울 서버리스: Step Functions·Lambda·Glue(수집·파싱·적재) · S3·DynamoDB 레지스트리·Aurora PostgreSQL(조항·그래프·로그) · Bedrock KB(조항 벡터, HYBRID) · AgentCore Runtime 위 Strands 에이전트 · CloudFront + SPA + FastAPI(SSE) + Cognito |
| GraphRAG | 규칙으로 만든 구조 그래프(규정 → 판 → 조항, 개정 사슬·인용·주제)를 Aurora에 두고, 조항 단위 벡터 검색과 그래프 도구를 에이전트가 골라 쓴다. 답의 인용은 코드가 원문과 대조해 검증한다 |
| 계약 | ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸은 **덧붙이기만**. 바꿔야 하면 멈추고 묻는다 |
| 하지 않는 것 | 에이전트의 AWS 호출·배포(코드·단위 테스트·`cdk synth`까지), 자동 테스트에서 규제 사이트 호출 |

## 2. 위상

| 항목 | 값 |
| --- | --- |
| 무엇 | 설계 기준선. `/aidlc` 워크플로 산출물이 아니다(intent·게이트·audit 없음) |
| 쓰임 | 작업 단위의 intent를 시작할 때 **첫 입력**. 받은 문서보다 먼저 읽는다 |
| 계약 본문 | DDL·JSON Schema 전문은 받은 `03_data_model.md`·`04_contracts.md` 글자 그대로. 코드(`contracts/`·`db/migrations/`)가 생기면 그 코드가 정본 |
| intent와의 관계 | intent의 설계 단계 산출물(`aidlc/`)이 그 intent의 정본. 기준선과 다르게 정해지면 같은 PR에서 기준선을 고친다 |
| 근거 순서 | 리포 정책(`AGENTS.md`·`CONTRIBUTING.md`·`docs/inputs/README.md` 2·3절) → 받은 13 → 14 → 판단 목록 0절 → 12 → 03·04·05 → 나머지 |

## 3. 설계 단계와 문서

설계 단계 하나 = PR 하나.

| 단계 | 문서 | 내용 | 상태 |
| --- | --- | --- | --- |
| 1 요구사항·범위 | [`01-requirements.md`](01-requirements.md) | 사용자·시나리오, 범위, 기능 요구(F-ID)·비기능 요구(NFR-ID)·제약, 단계 S0~S9 수용 기준 | 있음 |
| | [`02-resolutions.md`](02-resolutions.md) | 판정 통합: 우선순위, 개인 프로젝트 덮어쓰기, 검토 판정 21개, 판단 목록의 최종 답, 1차 임시 예외의 해소 작업 | 있음 |
| 2 아키텍처·데이터·계약 | [`03-architecture.md`](03-architecture.md) | 전체 구성, 기술 스택, 리포 폴더, 이름·설정 규칙, 공통 패키지, 오류·로그 규약 | 있음 |
| | [`04-data-model.md`](04-data-model.md) | S3·레지스트리·Aurora·KB 메타데이터, ID 규칙, 상태 값, 유효 구간 | 있음 |
| | [`05-contracts.md`](05-contracts.md) | JSON 계약, 결과 CSV 18칸, SSE, 봉투·오류 코드, 도구·API, 덧붙이기 장부 | 있음 |
| 3 데이터 파이프라인 | [`06-collect-dates.md`](06-collect-dates.md) | 수집, 판정, 날짜 식별, 결과 CSV, 손으로 받은 파일 | 있음 |
| | [`07-parse-ingest-kb.md`](07-parse-ingest-kb.md) | 파싱·조항 분할, 적재, 유효 구간, curated 조각, KB 구성·스모크 | 있음 |
| 4 GraphRAG·에이전트 | [`08-graph.md`](08-graph.md) | 그래프 모델(노드 6·간선 9), 적재·게이트, TBox, 간선 만드는 절차 | 있음 |
| | [`09-retrieval-agent.md`](09-retrieval-agent.md) | 검색 파이프라인, 도구 3 → 10종, 에이전트 흐름, 인용 검증, Gateway·Guardrails·Memory | 있음 |
| | [`10-graphrag-review.md`](10-graphrag-review.md) | 전문가 검토: 지킬 강점, 위험과 보강안, 사람이 정할 것 | 있음 |
| 5 웹·평가·인프라 | [`11-web.md`](11-web.md) | 화면·API·SSE·인증, 2차 화면 | 있음 |
| | [`12-eval.md`](12-eval.md) | 골든셋, 평가 스크립트, 지표, CI 게이트 | 있음 |
| | [`13-infra-security-ops.md`](13-infra-security-ops.md) | CDK 스택·IAM, 배포·삭제, 보안, 관찰, CI/CD, 비용 | 있음 |
| 6 구현 계획 | [`14-delivery-plan.md`](14-delivery-plan.md) | 작업 단위 전체 표·카드, 의존·병렬, `/aidlc` 시작 문구, 사람이 할 일의 시점 | 있음 |
| | [`15-test-strategy.md`](15-test-strategy.md) | 테스트 층, 영역별 필수 테스트, 픽스처 규칙, CI 잡 | 있음 |
| | [`16-traceability.md`](16-traceability.md) | 요구 → 설계 → 작업 → 증거 추적표, 위험, 확인 필요 통합 | 있음 |

## 4. 읽는 순서

| 하려는 일 | 읽을 것 |
| --- | --- |
| 전체 파악 | 이 문서 → `01` → `03` → `14` |
| 작업 단위(P0N·Qnn·Rnn) 시작 | `14`의 그 작업 카드 → 카드가 가리키는 영역 문서 → `04`·`05`(계약) → `15` |
| 받은 문서와 왜 다른지 | `02` |
| 그래프·검색·에이전트 판단 근거 | `08` → `09` → `10` |
| 계약 전문(DDL·JSON Schema) | 받은 `docs/inputs/design/03_data_model.md` · `04_contracts.md` |

## 5. 표기

| 표기 | 뜻 |
| --- | --- |
| `[1차]` · `[2차]` · `[3차]` | 만드는 순서. 작업 ID P0N · Qnn · Rnn과 함께 쓴다 |
| `받은 06 §4-3` | `docs/inputs/design/06_collect.md` 4-3절. `받은 P02`는 `prompts/P02_collect.md` |
| `(제안)` · `(확인 필요)` · `(추정)` · 시작값 | 받은 문서의 표시 그대로. 숫자 기준은 시작값이고 바꾸면 값과 이유를 남긴다 |
| `D-018` | [`agent-docs/DECISIONS.md`](../DECISIONS.md)의 결정 번호 |
| `F1-01` · `NFR-…` · `GR-…` · `RISK-…` · `DN-…` | 기능 요구 · 비기능 요구 · 보강안 · 위험 · 사람이 정할 것(`DECISIONS-NEEDED.md`) ID. 추적용 색인이고 계약이 아니다 |

## 6. 고치는 법

- 계약을 덧붙이는 변경: 해당 작업 PR에서 영역 문서 + `05-contracts.md`의 덧붙이기 장부를 함께 고친다.
- 계약을 바꿔야 하는 변경: 코드를 쓰지 않고 멈춘다 → [`DECISIONS-NEEDED.md`](../../DECISIONS-NEEDED.md).
- 받은 문서(`docs/inputs/`)는 고치지 않는다.
