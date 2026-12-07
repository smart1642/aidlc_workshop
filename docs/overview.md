# rqa 한눈에 (사람용 요약)

> 설계 기준선([`agent-docs/design/`](../agent-docs/design/README.md), 문서 18개)을 사람이 읽을 크기로 줄인 것. 값·근거의 정본은 기준선과 [`agent-docs/DECISIONS.md`](../agent-docs/DECISIONS.md)(D-번호).

## 1. 무엇을 만드나

| 항목 | 내용 |
| --- | --- |
| 한 줄 | 공개 규제 사이트(법령·식약처·FDA·EMA·ICH·WHO·EC 등)의 문서를 모아, 날짜·개정 이력을 정리하고, 조항을 근거로 답하는 Q&A |
| 흐름 | 수집 → 날짜·개정 이력(결과 CSV 18칸) → 조항 파싱 → 벡터 검색 + 그래프 → 에이전트가 근거 조항과 함께 답 → 웹 채팅 → 평가 |
| 사용자 | 나(동률) 1명 |
| 답의 원칙 | 인용 `[n]`은 코드가 원문과 대조해 검증한다. 근거가 없으면 답하지 않는다. "그 시점에 유효했던 판"으로 답한다 |
| 대상 | 수집 대상 291건(`config/targets_public.csv`, 기준 247 + 확대 A 44), 첫 실행은 표본 50건 + 골든 정답 문서(64행) |

## 2. 어떻게 (구성)

| 층 | 쓰는 것 |
| --- | --- |
| 수집·파싱·적재 | Step Functions · Lambda(ARM64) · Glue · S3 · DynamoDB 레지스트리 |
| 저장·검색 | Aurora PostgreSQL Serverless v2(조항·그래프·로그, 쉴 때 0 ACU) · Bedrock Knowledge Bases(조항 벡터, HYBRID) |
| 에이전트 | Strands Agents + AgentCore Runtime, 모델 Claude 5.5(Haiku 위주) |
| 웹 | CloudFront + React SPA + FastAPI(SSE) + Cognito 로그인 |
| 코드·인프라 | Python 3.12 · uv · AWS CDK(Python) · 서울 리전 서버리스(리랭크만 도쿄) |
| 쓰지 않는 것 | NAT · OpenSearch · Neptune · ECS · ALB · 장기 액세스 키 |

## 3. 만드는 순서

작업 하나 = 브랜치 하나 = PR 하나. 흐름은 계획 보고 → 내 승인 → 구현 지시 → PR → 머지 지시(D-106). 자세한 카드·의존은 [`14-delivery-plan.md`](../agent-docs/design/14-delivery-plan.md).

### 3.1 1차 P00~P09

| ID | 만드는 것 |
| --- | --- |
| P00 | 바닥: 폴더 골격·공통 패키지·계약 파일·`make check`·CI 빌드 잡 |
| P01 | CDK 앱과 기반 스택(보안·네트워크·데이터) · 첫 DB 테이블 · 배포 수명 `make` 명령 |
| P02 | 수집: 대상 목록·수집 Lambda·판정·레지스트리 |
| P03 | 날짜 식별·결과 CSV 18칸 |
| P04 | 파싱: 어댑터·조항 분할·품질 검사 (P03과 나란히 가능) |
| P05 | 적재·KB·그래프 최소 |
| P06 | 에이전트: 도구 3개·인용 검증·Runtime |
| P07 | 웹: 채팅 화면·SSE |
| P08 | 평가: 골든셋·채점 (P07과 나란히 가능) |
| P09 | 내가 배포해 전체 확인(S0~S9). `v0.1.0`은 내지 않고 첫 릴리즈는 2차 끝 `v0.2.0`(D-173) |

### 3.2 2차 Q01~Q19 → `v0.2.0`

| 묶음 | 작업 |
| --- | --- |
| 수집 강화 | Q01 사유 요약 · Q02 가짜 개정·차단 대응 · Q03 브라우저 수집 · Q04 291건 전체·일정 실행 · Q05 수집 에이전트 |
| 파싱·적재 | Q06 스캔 OCR·표 · Q07 파싱 회귀 CI · Q08 조항 비교 · Q09 적재 게이트·개정 알림 |
| 그래프·검색·에이전트 | Q10 그래프 규칙·간선 4종 · Q11 리랭크·검색 품질 · Q12 에이전트 6노드 · Q13 도구 10종·Gateway · Q14 Guardrails·Memory |
| 웹·평가·운영 | Q15 웹 2차 화면 · Q16 평가 지표 전부 · Q17 CI/CD · Q18 관찰·멈춤 장치·반출 · Q19 패턴 승인 화면 |

### 3.3 3차 R01~R19와 실험 X

- 3차: 후보 문서 찾기 · A2A · 실행 이력 레이크 · 개정 중요도 · 파서·임베딩·모델 비교 · 업로드 · 로컬 구성 등 19개(목록은 [`14-delivery-plan.md`](../agent-docs/design/14-delivery-plan.md) 2.3절).
- 실험 X01~X44는 Q19 뒤 선택. 먼저 해 볼 10개와 뺀 것은 [`17-experiments.md`](../agent-docs/design/17-experiments.md).

## 4. 내가 하는 일

| 언제 | 할 일 |
| --- | --- |
| 작업마다 | 에이전트의 계획 확인·승인 → 구현 지시 → PR 확인 → 머지 지시 (에이전트는 대신 승인하지 않음, D-106) |
| 배포할 때 | 내 PC(WSL)에서 `make deploy` → 확인 → `make pause` (에이전트는 AWS를 호출·배포하지 않음) |
| 릴리즈 전 | GitHub Actions에서 `cd.yml`(배포, 승인 필요) → `eval.yml`(평가 게이트) 수동 실행, 둘 다 `main`만. 게이트 미달이면 잡 실패 = 릴리즈 보류(Q17, H-49) |
| 정해진 시점 | 계정 준비·키·골든셋 검수·사이트 이용 조건 확인 등 — [`HANDOFF.md`](../HANDOFF.md) H-번호 |

## 5. 운영·비용

| 명령 | 언제 | 하는 일 |
| --- | --- | --- |
| `make deploy` | 코드가 바뀐 날 | 스택 순서대로 배포 |
| `make resume` | 쓰기 시작할 때 | 웹 다시 열기 |
| `make pause` | **매일 끝날 때(기본)** | 일정·웹 멈춤, 아무것도 지우지 않음 — 쉬는 동안 월 약 4~8 USD(추정, H-41) |
| `make down-all` | 오래 안 쓸 때 | 반출 뒤 데이터까지 삭제 — 월 0.5 USD 미만 |
| `make export` · `make restore` | `down-all` 전(자동) · 다시 배포한 뒤 | 데이터를 내 PC 폴더로 반출 · 새 스택에 되돌리고 건수 대조(P05) |
| `make export-full` | 데이터를 표로 볼 때 | Aurora·레지스트리를 CSV·JSONL로 S3 `export/`에 반출(30일 보관, Q18) |
| `make down` | 고장·재설치 | 웹·적재·에이전트 스택만 삭제 |

- 먼저 AWS Budgets 알람(월 20·50·100 USD)을 건다(H-19). 50 USD 알림이 오면 평가를 멈춘다.
- 최악: Aurora가 쉬지 못하고 계속 돌면 월 수백 USD(추정). 이상하면 바로 `make pause`.

## 6. 지키는 규칙

| 규칙 | 내용 |
| --- | --- |
| 계약 | ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸은 덧붙이기만. 바꿔야 하면 멈추고 나에게 묻는다 |
| 공개 리포 | 계정 ID·실제 리소스 이름·이메일·비밀값 금지. 수집 원문은 S3에만 |
| 외부 사이트 | 자동 테스트에서 규제 사이트를 부르지 않는다. robots 금지 주소는 수집하지 않는다 |
| 숫자 기준 | 모두 시작값(`config/thresholds.yaml`). 실측 뒤 고치고 `docs/worklog.md`에 한 줄 |
