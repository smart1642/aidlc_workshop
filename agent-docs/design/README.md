# rqa 설계 기준선

> rqa(외부 규제 문서 Q&A) **전체 코드 개발을 위한 설계**. 받은 설계 묶음 v10([`inputs/`](../../inputs/README.md))을 이 리포 전제에 맞춰 풀고(D-018), 처음부터 다시 검토해 사람이 꼭 정할 것만 빼고 확정했다(D-019). 2차 재검토로 정합성을 맞추고 과도한 장치를 줄였다(D-102 · D-103).
> 기준일 2026-12-04 · 에이전트용 문서(표·목록). 사람용 요약은 [`docs/overview.md`](../../docs/overview.md)(범위·순서·구성·운영 명령이 바뀌면 함께 고침). 사람이 볼 것은 [`HANDOFF.md`](../../HANDOFF.md)(확인) · [`DECISIONS-NEEDED.md`](../../DECISIONS-NEEDED.md)(결정, 지금 없음).

## 1. 한눈에

| 항목 | 값 |
| --- | --- |
| 만드는 것 | 규제 사이트 수집 → 날짜·개정 이력(결과 CSV) → 조항 파싱 → 벡터 DB + 그래프 → 에이전트가 근거 조항과 함께 답 → 웹 채팅 → 평가 |
| 범위·순서 | 1차 `P00`~`P09` → 2차 `Q01`~`Q19` → 3차 `R01`~`R19` → 실험 `X01`~`X44`(선택). 1차·2차는 만드는 순서이고 최종 상태는 2차 |
| 구성 | AWS 서울 서버리스: Step Functions·Lambda·Glue(수집·파싱·적재) · S3·DynamoDB 레지스트리·Aurora PostgreSQL(조항·그래프·로그) · Bedrock KB(조항 벡터, HYBRID) · AgentCore Runtime 위 Strands 에이전트 · CloudFront + SPA + FastAPI(SSE) + Cognito. 스택은 확정(D-021) |
| GraphRAG | 규칙으로 만든 구조 그래프(규정 → 판 → 조항, 개정 사슬·인용·주제)를 Aurora에 두고, 조항 단위 벡터 검색과 그래프 도구를 에이전트가 골라 쓴다. 답의 인용은 코드가 원문과 대조해 검증한다 |
| 계약 | ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸은 **덧붙이기만**. 바꿔야 하면 멈추고 묻는다 |
| 하지 않는 것 | 에이전트의 AWS 호출·배포(코드·단위 테스트·`cdk synth`까지), 자동 테스트에서 규제 사이트 호출 |
| 결정 상태 | 설계 결정 D-022~D-103 확정. 남은 사람 결정 없음(DN-14 · DN-71 · DN-72 → D-099 · D-100 · D-101) |

## 2. 위상

| 항목 | 값 |
| --- | --- |
| 무엇 | 설계 기준선. `/aidlc` 워크플로 산출물이 아니다(intent·게이트·audit 없음) |
| 쓰임 | 작업 단위의 intent를 시작할 때 **첫 입력**. 받은 문서보다 먼저 읽는다. 기준선이 답한 것은 다시 묻지 않는다 |
| 계약 본문 | DDL·JSON Schema 전문은 받은 `03_data_model.md`·`04_contracts.md` 그대로이고, 바뀐 곳은 `05-contracts.md` 덧붙이기 장부에 적은 덧붙임과 값 규칙 변경 1건(D-099)뿐. 코드(`contracts/`·`db/migrations/`)가 생기면 그 코드가 정본 |
| intent와의 관계 | intent의 설계 단계 산출물(`aidlc/`)이 그 intent의 정본. 기준선과 다르게 정해지면 같은 PR에서 기준선을 고친다 |
| 근거 순서 | 리포 정책(`AGENTS.md`·`CONTRIBUTING.md`·`inputs/README.md` 2·3절) → 결정 기록(`agent-docs/DECISIONS.md`) → 이 기준선 → 받은 13 → 14 → 판단 목록 0절 → 12 → 03·04·05 → 나머지 |
| ID·이름·순서 | [`00-conventions.md`](00-conventions.md) 하나가 정본(D-020) |

## 3. 문서

| 묶음 | 문서 | 내용 |
| --- | --- | --- |
| 규칙 | [`00-conventions.md`](00-conventions.md) | 장부 4개(`D`·`DN`·`H`·`RISK`)와 설계 ID, 받은 번호를 부르는 법, 이름·순서·문서 틀 |
| 요구사항·범위 | [`01-requirements.md`](01-requirements.md) | 사용자·시나리오, 범위, 기능 요구(F-ID)·비기능 요구(NFR-ID)·제약, 단계 S0~S9 수용 기준 |
| | [`02-resolutions.md`](02-resolutions.md) | 받은 문서 사이 충돌을 어떻게 풀었나: 우선순위, 개인 프로젝트 덮어쓰기, 검토 판정, 1차 임시 예외의 해소 작업 |
| 아키텍처·데이터·계약 | [`03-architecture.md`](03-architecture.md) | 전체 구성, 기술 스택(확정), 리포 폴더, P00 산출물, 이름·설정 규칙, 공통 패키지, 오류·로그 규약 |
| | [`04-data-model.md`](04-data-model.md) | S3·레지스트리·Aurora·KB 메타데이터, ID 규칙, 상태 값, 유효 구간 |
| | [`05-contracts.md`](05-contracts.md) | JSON 계약, 결과 CSV 18칸, SSE, 봉투·오류 코드, 도구·API, 덧붙이기 장부 |
| 데이터 파이프라인 | [`06-collect-dates.md`](06-collect-dates.md) | 수집, 판정, 날짜 식별, 결과 CSV, 손으로 받은 파일 |
| | [`07-parse-ingest-kb.md`](07-parse-ingest-kb.md) | 파싱·조항 분할, 적재, 유효 구간, curated 조각, KB 구성·스모크 |
| GraphRAG·에이전트 | [`08-graph.md`](08-graph.md) | 그래프 모델(노드 6·간선 9), 적재·게이트, TBox, 간선 만드는 절차 |
| | [`09-retrieval-agent.md`](09-retrieval-agent.md) | 검색 파이프라인, 도구 3 → 10종, 에이전트 흐름, 인용 검증, Gateway·Guardrails·Memory |
| | [`10-graphrag-review.md`](10-graphrag-review.md) | 전문가 검토: 지킬 강점, 위험, 보강안 GR-01~38과 판정(채택·실험·미룸·유지) |
| 웹·평가·인프라 | [`11-web.md`](11-web.md) | 화면·API·SSE·인증, 2차 화면 |
| | [`12-eval.md`](12-eval.md) | 골든셋, 평가 스크립트, 지표, CI 게이트 |
| | [`13-infra-security-ops.md`](13-infra-security-ops.md) | CDK 스택·IAM, 배포 수명(`make deploy`·`pause`·`down`·`down-all`), 보안, 관찰, CI/CD, 비용 |
| 구현 계획 | [`14-delivery-plan.md`](14-delivery-plan.md) | 작업 단위 전체 표·카드(P·Q·R), 의존·순서, AI-DLC 진행(scope·시작 문구), 사람이 할 일의 시점 |
| | [`15-test-strategy.md`](15-test-strategy.md) | 테스트 층, 영역별 필수 테스트, 픽스처 규칙, CI 잡 |
| | [`16-traceability.md`](16-traceability.md) | 요구 → 설계 → 작업 → 증거 추적표, 위험(`RISK`), 확인 필요 통합 |
| 실험 | [`17-experiments.md`](17-experiments.md) | 실험 X01~X44 판단(로드맵·선택·조건부·합침·뺌), 먼저 해 볼 10개, 기록 양식 |

## 4. 읽는 순서

| 하려는 일 | 읽을 것 |
| --- | --- |
| 전체 파악 | 이 문서 → `01-requirements.md` → `03-architecture.md` → `14-delivery-plan.md` |
| 작업 단위(`P0n`·`Qnn`·`Rnn`) 시작 | `00-conventions.md` → `14-delivery-plan.md`의 그 작업 카드 → 카드가 가리키는 영역 문서 → `04-data-model.md`·`05-contracts.md`(계약) → `15-test-strategy.md` |
| 정해진 값 찾기 | [`agent-docs/DECISIONS.md`](../DECISIONS.md) 색인(주제별·작업별) → "정본 문서" 칸 |
| 받은 문서와 왜 다른지 | `02-resolutions.md` · 각 문서의 "받은 설계와 다른 곳" |
| 그래프·검색·에이전트 판단 근거 | `08-graph.md` → `09-retrieval-agent.md` → `10-graphrag-review.md` |
| 2차 뒤에 무엇을 할지 | `14-delivery-plan.md`의 3차 표 → `17-experiments.md` |
| 계약 전문(DDL·JSON Schema) | 받은 `inputs/design/03_data_model.md` · `04_contracts.md` |

## 5. 표기 (요약 — 정본은 `00-conventions.md`)

| 표기 | 뜻 |
| --- | --- |
| `[1차]` · `[2차]` · `[3차]` · `[실험]` | 만드는 순서. 작업 ID `P` · `Q` · `R` · `X`와 짝 |
| `D-nnn` · `DN-nn` · `H-nn` · `RISK-nn` | 결정 기록 · 사람이 정할 것 · 사람이 확인할 것 · 위험 |
| `F1-01` · `NFR-…` · `GR-…` | 기능 요구 · 비기능 요구 · 보강안. 추적용 색인이고 계약이 아니다 |
| `CL-04` · `PI-…` · `KG-…` · `AG-…` · `WB-…` · `EV-…` | 구현 조각(수집·날짜 · 파싱·적재 · 그래프 · 도구·에이전트 · 웹 · 평가) |
| `받은 06 §4-3` · `받은 판단 B17` · `받은 12 #6` | 받은 문서의 절·번호. 항상 "받은"을 붙인다 |
| `(확인 필요)` · `(추정)` · 시작값 | 배포해 봐야 아는 사실 · 확인하지 않은 판단 · 숫자 기준의 첫 값(`config/thresholds.yaml`) |

## 6. 고치는 법

- 계약을 덧붙이는 변경: 해당 작업 PR에서 영역 문서 + `05-contracts.md`의 덧붙이기 장부를 함께 고친다.
- 계약을 바꿔야 하는 변경: 코드를 쓰지 않고 멈춘다 → [`DECISIONS-NEEDED.md`](../../DECISIONS-NEEDED.md)에 `DN`.
- 정해진 값을 바꾸는 변경: 새 `D-nnn`을 받고 옛 결정의 상태 칸에 `대체(D-nnn)`, 영역 문서 본문을 고친다.
- 새 항목(결정·확인·작업·위험)의 번호는 `00-conventions.md` 9절대로.
- 받은 문서(`inputs/`)는 고치지 않는다.
