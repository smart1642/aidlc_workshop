# P07 — 웹 (FastAPI · SSE · SPA 최소 · WebStack)

**사람용 메모(앞)**
- 의존: P03(결과 CSV 함수), P06(Runtime 호출·sse_events). P08과 병렬 가능.
- OAC + Function URL의 POST·SSE 동작은 배포해 봐야 안다(P09 S0·S8). 이 세션은 설정을 문서대로 넣고 로컬 테스트까지만.

```text
너는 이 저장소(rqa)의 웹 담당 개발자다. 이번 세션의 목표는 1차 웹을 만드는 것이다: FastAPI(경로 접두사 /api)가 POST /api/chat 을 SSE로 중계(meta · stage · final · abort · error + ping)하고, GET /api/collect/results.csv 로 결과 CSV를 내려 주고, 인용 카드용 조항 조회 API를 제공한다. 화면은 Vite + React SPA 2개(채팅+인용 카드, 결과 CSV 내려받기)와 Cognito 로그인. 배포 구성은 WebStack(CloudFront + OAC, S3 SPA, Lambda Function URL 응답 스트리밍). AWS 자격 증명은 없다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- CLAUDE.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md
- docs/inputs/design/04_contracts.md   ← sse_events, compose_output(citations 칸), API 경로, 결과 CSV
- docs/inputs/design/10_web.md   ← 이번 세션의 정본(1차 화면·API·CloudFront 설정·보안·접근성 메모)
- docs/inputs/design/05_iac_cdk.md (WebStack)
- P03의 build_results_csv, P06의 Runtime 호출 방식

## 범위
할 것
- web/api/: FastAPI 앱(/api 접두사, 문서 경로도 10 문서대로). POST /api/chat(질문·session_id·as_of? → Runtime 호출 → SSE 중계, 첫 바이트 즉시 + 주기적 ping, 답은 final 한 번), POST /api/chat/{session_id}/stop(10 문서가 1차로 정했으면), GET /api/clauses?key=…&as_of=…(인용 카드), GET /api/collect/results.csv(P03 함수 호출, 새 Lambda·역할 없음). JWT 검증(Cognito), 로그는 query_log 최소 칸(10·03 문서의 1차 범위만).
- Lambda 어댑터: Function URL RESPONSE_STREAM, 제한 시간은 10 문서 값.
- web/spa/: 로그인 → 채팅(단계 표시, final에서 답·인용 카드·확신도, "찾을 수 없음" 사유) · 결과 CSV 내려받기 버튼. fetch + ReadableStream(EventSource 안 씀).
- 보안: 답변 마크다운 HTML 끔, dangerouslySetInnerHTML 금지, 원문 링크 rel="noopener noreferrer", 응답 헤더(CSP·HSTS·nosniff)는 10 문서 설정대로.
- 접근성(10 문서 메모): 답변 영역 aria-live="polite"는 final에서만, 인용 [n]은 버튼이고 누르면 카드로 포커스, 확신도 색에는 글자(높음·보통·낮음)도.
- WebStack: CloudFront(/api/* 는 캐시 끔·오리진 요청 정책·전체 메서드·OAC, SPA 폴백은 CloudFront Function), S3 SPA 버킷(OAC), Function URL(AWS_IAM) + 리소스 정책 두 권한 — 10·05 문서대로. WAF 없음.
- 테스트: FastAPI TestClient로 SSE 이벤트 순서(meta → stage… → final), ping, 401, CSV 헤더·BOM. SPA는 빌드 통과 + 최소 컴포넌트 테스트 1~2개. CDK assertions.
하지 않을 것
- 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과 화면·관리 화면(2차), 업로드·모델 관리(3차)
- WAF, 커스텀 도메인, 토큰 단위 스트리밍
- 에이전트 로직 변경(P06 몫) — 필요하면 보고에 적는다

## 작업 목록
1. 10 문서의 1차 화면·API를 10줄 이내로 제시
2. FastAPI 골격 + JWT 검증(가짜 JWKS로 테스트)
3. /api/chat SSE 중계(Runtime 호출은 포트 뒤로, 가짜로 테스트) + ping + 이벤트 순서 테스트
4. /api/clauses · /api/collect/results.csv + 테스트
5. Lambda 스트리밍 어댑터
6. SPA: 로그인 · 채팅 · 인용 카드 · CSV 버튼 + 보안·접근성 항목
7. WebStack + CDK assertions 테스트
8. make lint · test · contracts · synth, SPA 빌드

## 지킬 규칙
- API 경로·SSE 이벤트 이름·칸, CSV 칸을 04 문서와 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다.
- 계정 ID·리전·도메인·User Pool ID·클라이언트 ID 하드코딩 금지(빌드 시 설정 파일·환경 변수).
- 실제 AWS 호출·배포 금지. 외부 사이트 호출 금지.
- 테스트와 함께, 작은 커밋, 브랜치 p07-web, PR 1개.

## 끝났다는 증거
- make test → SSE 순서·ping·401·CSV(헤더 18칸·BOM) 테스트 통과
- uvicorn으로 로컬 실행 후 가짜 모드에서 curl -N -X POST localhost:8000/api/chat … → event: meta, stage…, final 순서로 출력
- SPA 빌드 성공, 빌드 산출물에 dangerouslySetInnerHTML 사용 없음(grep)
- make synth → WebStack 포함 합성 성공

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일  2. 못 한 일  3. 설계 문서와 다르게 한 곳  4. 다음 세션에 넘길 것(배포 후 확인할 CloudFront·OAC 항목)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: 답이 final 전에 화면에 나오지 않는가, Function URL 리소스 정책에 두 권한이 있는가.
- 머지 후 WSL에서 OAC POST·SSE 왕복 1회 → 브라우저 질문 1개(P09 S0·S8).
