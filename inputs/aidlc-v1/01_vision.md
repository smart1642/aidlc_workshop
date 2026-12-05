# 01 Vision — 외부 규제 문서 Q&A (rqa)

> AI-DLC v1 입력 문서(Vision). 형식은 AI-DLC `docs/writing-inputs/vision-document-guide.md`의 절 구성(요약·문제·사용자·성공 지표·전체 비전·MVP IN/OUT·위험·열린 질문)을 따른다. 범위는 1차(MVP)만이고, 2차는 "이번에 하지 않음"이다.

## 1. 요약
GMP·의약품 규제 실무자가 국내외 규제 문서(국가법령정보센터·식약처·FDA·EMA·ICH·WHO·EC·기타)를 묻고, **근거 조항과 판(날짜)이 붙은 답**을 받는 시스템이다. 규제 사이트를 수집해 날짜·개정 이력을 식별하고(결과 CSV), 조항 단위로 파싱해 벡터 DB(Bedrock KB)와 작은 그래프에 싣고, 에이전트가 근거 조항과 함께 답하며, 웹 채팅으로 보여 주고, 골든셋으로 평가한다. 해커톤(12/10~11) 안에 수집 → 파싱 → 벡터 DB → 그래프(최소) → 에이전트 → LLM 평가 → 웹을 **한 사이클** 돌리는 것이 목표다.

## 2. 문제
- 규제 문서는 기관마다 형식(API·HTML·PDF·HWP/HWPX)과 날짜 표기가 달라, "지금 시행 중인 판이 무엇이고 언제 바뀌었나"를 사람이 일일이 확인한다.
- 일반 검색·챗봇은 근거 조항과 판을 밝히지 않아 실무에서 믿고 쓰기 어렵다. 그럴듯한 오답이 가장 위험하다.

## 3. 사용자

| 사용자 | 필요 |
|---|---|
| 규제 실무자(팀원·현업 기획자) | 질문 → 근거 조항·판·출처가 붙은 답, 근거가 없으면 "찾을 수 없음" |
| 수집 담당 | 대상 URL별 제정일·시행일·개정일과 근거를 결과 CSV로 받기 |
| 개발 팀(3명) | 단계별 수치(r@5·인용 정확도·날짜 정확도)로 품질 확인 |

## 4. 성공 지표 (1차)

| 지표 | 목표 | 값 |
|---|---|---|
| 한 사이클 완주 | 수집 → 파싱 → KB → 에이전트 → 웹 → 평가가 표본으로 끝까지 돎 | 예/아니오 |
| 결과 CSV | 표본 행 모두 날짜 또는 check_needed | 리허설 값으로 채움 |
| 검색 | Q&A 골든셋 r@5 | 리허설 값으로 채움(시작값 추정) |
| 인용 | 인용 정확도, 인용 검증 통과율 | 리허설 값으로 채움 |
| 답 품질 | LLM 채점 정확성·근거성 | 리허설 값으로 채움 |
| 날짜 | 날짜 골든셋 20건 정확도 | 리허설 값으로 채움 |

## 5. 전체 비전 (참고 — 이번 범위 아님)
247건 전체 일정 수집과 가짜 개정 대응, 사유 요약, 스캔 문서 OCR, 조항 단위 개정 비교와 알림, 풍부한 지식그래프(인용·주제 간선), 여러 노드의 에이전트와 Gateway·Policy·Guardrails·Memory, 조항 뷰어·검토함·평가 대시보드, CI/CD와 관찰, 서버리스 구조를 나중에 production으로 넓히기.

## 6. MVP — 이번에 하는 것 (IN)

| 영역 | 기능 | 이유 |
|---|---|---|
| 수집 | 기관별 균등 표본 29~50건. Step Functions(Map) + Lambda(API·HTTP). 브라우저가 필요한 사이트는 손으로 받아 `raw/`에. 내용 해시로 변경 판단 | 수집 단계를 한 번 경험 |
| 날짜·결과 CSV | 승인된 날짜 규칙(코드) + 근거 계층 + 결과 CSV 18칸(사유 요약 칸은 비움) | 받은 시나리오 FR1~FR8 |
| 파싱 | 법령 API XML + kordoc/pdfplumber로 조항 분할, `clauses.json`, 조항 수·누락 검사 | 조항 단위 근거 |
| 적재 | 적재 SF: Map A(파싱) → Glue 1개(`rqa-load`: meta·그래프·curated) → KB 수집 1회 | 단순한 한 경로 |
| 벡터 DB | Bedrock KB + Aurora pgvector(HYBRID), 메타데이터 필터(기관·시점) | 시점 맞는 검색 |
| 그래프 | Aurora `kg.node`·`kg.edge`에 규칙 간선 3종(HAS_VERSION · HAS_CLAUSE · SUPERSEDES) + 도구 `revision_chain` | 개정 이력 질문 |
| 에이전트 | AgentCore Runtime 위 Strands 에이전트 1개: 질의 처리(번역·필터) → 도구 3개(`search_clauses` · `get_clause` · `revision_chain`) → 조합 → 인용 검증(코드) | 근거 붙은 답 |
| 웹 | CloudFront + S3 SPA + Lambda(FastAPI, SSE) + Cognito. 화면 2개: 채팅(인용 카드) · 결과 CSV 내려받기 | 시연 |
| 평가 | Q&A 골든셋 10~20문항(r@5·인용 정확도) + LLM 채점(정확성·근거성) 스크립트 1개 + 날짜 골든셋 20건 | 수치로 말하기 |
| 운영·IaC | CDK 스택(Security·Network·Data·Agent·Ingest·Web), 수동 배포, CloudWatch 기본 로그, Budgets | 재배포 가능 |

## 7. MVP — 이번에 하지 않음 (OUT)

| 기능 | 이유 | 언제 |
|---|---|---|
| Playwright Lambda, 가짜 개정·차단 대응 전부, 247건 전체, Scheduler, Harness 수집 에이전트 | 시간 | 2차 |
| 사유 요약(LLM + 인용 대조 + 검증), 패턴 승인 화면 | 검증 절차가 큼 | 2차 |
| Textract(스캔), 표 규칙 전부, 파싱 골든셋 CI | 시간 | 2차 |
| Map B(조항 비교), Glue 3종 분리, 적재 게이트 전부, 개정 알림 SNS | 1차는 한 경로 | 2차 |
| 번역 질의 튜닝, 도쿄 Cohere 리랭크, 중복 접기, codes 필터 | 튜닝 단계 | 2차 |
| YAML TBox·tbox.py, 간선 ISSUED_BY·REPLACES·REFERENCES·ABOUT, 그래프 도구 5종 | 품질 확인 필요 | 2차 |
| Strands Graph 6노드, Gateway(MCP)·Policy(Cedar), 도구 10종, Guardrails, Memory | 단일 에이전트로 먼저 | 2차 |
| 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과 화면·관리 | 화면 2개로 먼저 | 2차 |
| 지표 전부, promptfoo 인젝션, CI 게이트, Observability 대시보드·알람, GitHub Actions CI/CD | 운영 단계 | 2차 |
| 후보 탐색, A2A, S3 Tables 이력, 비교 KB(S3 Vectors), 모델 비교, 온라인 평가, 업로드 | 이후 | 3차 |

## 8. 위험

| 위험 | 대응 |
|---|---|
| 이틀 안에 범위 초과 | 아래 층부터 쌓고 층마다 시연 가능 상태 유지. 현장 확인 지점에서 못 미치면 내려놓기 |
| 사이트 차단·장애 | 리허설 raw 사본으로 backfill(반입 허용 시), 결과 CSV에 BLOCKED |
| kordoc 컨테이너 실패 | API XML + pdfplumber만으로 |
| KB 숫자 필터 + HYBRID 동시 불가 | 필터를 도구 후처리로 |
| 모델 접근·한도 | SSM 모델 값만 바꿔 진행, 표본 축소 |
| 팀의 에이전트·LLM 경험 부족 | 에이전트(U3)는 동률, DB·ETL 담당은 U1·U2 |

## 9. 열린 질문 (Requirements Analysis에서 먼저 다룰 것)
- 사전 작성 코드 반입 허용 범위(SA #6) — 답에 따라 brownfield/greenfield가 갈린다.
- 해커톤 계정 리전·도쿄 교차 리전 호출 허용(SA #1) — 1차는 리랭크를 쓰지 않지만 2차 판단에 필요.
- 인증을 1차부터 Cognito + Runtime JWT 인바운드로 할지(동률 확인 항목).
- 현장 시간표(주최) — 단계별 시각을 고친다.
