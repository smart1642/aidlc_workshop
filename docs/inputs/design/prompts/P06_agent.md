# P06 — 에이전트 (도구 3개 · Strands 에이전트 · 인용 검증 · Runtime)

**사람용 메모(앞)**
- 의존: P05 머지(KB 출력 이름·meta.clause·kg).
- 인증(Cognito + Runtime JWT 인바운드)은 동률 확인 항목이다. 확정 전이면 세션은 09 문서의 현재 안대로 만들고 보고에 표시한다.
- Strands·AgentCore 버전 고정은 12/7 리허설에서 확정(운영 결정). 세션은 09 문서에 적힌 버전 규칙을 따른다.

```text
너는 이 저장소(rqa)의 에이전트 담당 개발자다. 이번 세션의 목표는 1차 Q&A 에이전트를 만드는 것이다: AgentCore Runtime 위 Strands 에이전트 1개가 질의 처리(번역 검색어·필터 추출) → 도구 3개(search_clauses · get_clause · revision_chain, 프로세스 안 파이썬 함수) → 답 조합 → 인용 검증(코드) 순서로 답하고, 결과를 compose_output 계약 형식으로 낸다. 그리고 AgentStack(1차: Cognito · Runtime · SSM 모델 설정)을 CDK로 만든다. AWS 자격 증명은 없다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- CLAUDE.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md
- docs/inputs/design/04_contracts.md   ← compose_output, tool_outputs/*, sse_events(단계 이름), KB 필터 규칙
- docs/inputs/design/09_tools_agent.md   ← 이번 세션의 정본(1차 흐름·도구 명세·인용 검증·모델 배치)
- docs/inputs/design/08_graph.md (revision_chain)
- docs/inputs/design/05_iac_cdk.md (AgentStack)
- P05가 만든 KB·Aurora 어댑터

## 범위
할 것
- tools/: search_clauses(KB Retrieve HYBRID, 시간·상태 필터 valid_from ≤ as_of < valid_to AND doc_status = final 은 도구 코드가 붙임, LLM은 as_of·agency·doc_type 등 09 문서가 허용한 값만 넘김, clause_ver_id로 묶기, 기관 필터 결과가 모자라면 기관 필터만 빼고 1회 재검색), get_clause(Aurora meta.clause), revision_chain(kg 간선 3종). 출력은 tool_outputs 스키마. 모르는 인자 키는 무시. 오류는 코드 + 다음 행동 힌트.
- agent/: 질의 처리 → 에이전트(도구 3개) → 조합 → 인용 검증. 재검색·종료·도구 예산·인용 검증·시점 필터는 코드가 정하고 LLM은 판단 재료만. 인용 검증은 답의 인용문이 해당 조항 원문에 정규화 후 그대로 있는지 코드로 확인, 실패 인용은 버리고 근거가 없으면 cannot_answer(사유 코드는 04 문서 값).
- 모델 ID는 SSM /rqa/models/* 또는 config/models.yaml에서 읽는다(09 문서 배치: 질의 처리 Haiku 5.5, 조합 Sonnet 5.5 등). 코드에 모델 ID 문자열 금지.
- 단계 이벤트: 노드 시작·끝마다 stage 이벤트를 낼 수 있는 콜백(웹이 SSE로 내보냄). 이벤트 모양은 sse_events 계약.
- Runtime 진입점(AgentCore Runtime 규약대로) + 컨테이너 정의. 로컬 CLI python -m agent.cli ask "질문" --as-of YYYY-MM-DD (가짜 모델/가짜 KB 모드 지원).
- AgentStack(1차): Cognito User Pool·앱 클라이언트, Runtime(JWT 인바운드 — 09 문서 현재 안), SSM 모델 파라미터, 최소 권한(Bedrock 호출·KB Retrieve·Data API 읽기).
- 1차 점검 유형은 조항 검색 · 개정 이력 · 기관 비교(01 문서 S7). 질문·답 한 건마다 app.query_log 1행(03 문서의 1차 칸).
- 단위 테스트: 가짜 LLM·가짜 KB로 흐름 전체, 인용 검증(통과·탈락·전부 탈락 → cannot_answer), 필터 강제, 재검색 1회, 도구 출력 스키마.
하지 않을 것
- Strands Graph 6노드(라우터·평가·재검색 노드), AgentCore Gateway(MCP)·Policy(Cedar), 도구 10종·도구 Lambda 2개, Guardrails, Memory, 호출 예산 고도화(모두 2차)
- 도쿄 Cohere 리랭크·중복 접기·codes 필터·번역 질의 튜닝(2차) — 리랭크 자리는 설정 플래그로 꺼 둔 채 인터페이스만 둘지 09 문서를 따른다
- 모델 비교·온라인 평가·A2A(3차), 웹 코드(P07), 평가 스크립트(P08)

## 작업 목록
1. 09 문서의 1차 흐름·도구 명세를 10줄 이내로 제시
2. 도구 3개 + 출력 스키마 검사 + 테스트(정상 1·0건 1·오류 1씩)
3. 질의 처리(LLM 호출은 포트 뒤로) + 테스트
4. 에이전트 조립(Strands) + 도구 예산·종료 규칙(코드) + 테스트
5. 인용 검증(정규화 규칙은 09 문서대로) + 테스트
6. compose_output 생성 + stage 콜백 + 테스트
7. Runtime 진입점 + 컨테이너 + 로컬 CLI
8. AgentStack + CDK assertions 테스트
9. make lint · test · contracts · synth

## 지킬 규칙
- compose_output·tool_outputs·sse_events 칸과 cannot_answer 사유 코드를 04 문서와 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다.
- 모델은 SQL을 쓰지 않는다. 도구가 매개변수 SQL을 만든다.
- 계정 ID·리전·ARN·모델 ID·User Pool ID 하드코딩 금지.
- 실제 AWS 호출·배포·모델 호출 금지(가짜 모델로 테스트).
- 외부 사이트 호출 금지.
- 테스트와 함께, 작은 커밋, 브랜치 p06-agent, PR 1개.

## 끝났다는 증거
- make test → 도구 3개·인용 검증·필터 강제·cannot_answer 테스트 통과
- python -m agent.cli ask "테스트 질문" --fake → compose_output 스키마를 통과하는 JSON, stage 이벤트가 노드 순서대로 출력
- grep -rn "anthropic\.\|claude-" agent tools --include=*.py → 모델 ID 문자열 없음(설정 파일 제외)
- make synth → AgentStack 포함 합성 성공

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일  2. 못 한 일  3. 설계 문서와 다르게 한 곳  4. 다음 세션에 넘길 것(P07이 부를 Runtime 호출 방식·토큰, P08이 쓸 CLI·결과 형식)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: 시간·상태 필터가 LLM 인자가 아니라 도구 코드에서 붙는가, 인용 검증 실패 시 답을 지어내지 않고 cannot_answer로 가는가.
- 머지 후 WSL에서 Runtime 배포 → 질문 5개 점검(P09 S6·S7).
