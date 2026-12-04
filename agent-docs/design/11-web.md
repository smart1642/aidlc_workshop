# 11 웹

> 화면과 API, SSE 중계, 인증 흐름, CloudFront·Function URL 설정, 프런트 구성, 접근성·보안, 2차 화면 8개와 API, 3차 확장을 정한다.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 1차 화면(로그인·채팅·결과 CSV)과 상태·오류 표시 · 웹 API 목록(경로·메서드·권한) · SSE 중계와 클라이언트 처리 · 인증 흐름·헤더 · CloudFront·Function URL 설정 요약 · 프런트 기술·폴더·Node 기준 · 접근성·보안 규칙 · 2차 화면 8개와 API · 3차 R13~R15 · 웹 작업 순서·테스트 포인트 | SSE·API 스키마 본문과 오류 코드 8종(→ `05-contracts.md`) · CDK `RqaWeb`·IAM·Cognito 리소스(→ `13-infra-security-ops.md`) · 에이전트 이벤트를 만드는 쪽(→ `09-retrieval-agent.md`) · 결과 CSV 칸과 만드는 규칙(→ `06-collect-dates.md`) · 조항·판 테이블 칸(→ `04-data-model.md`) · 작업 단위 카드 전체(→ `14-delivery-plan.md`) · 테스트 층 전체(→ `15-test-strategy.md`) |

근거: 받은 10 §0~§9·3차 · 받은 12 #10·#12 · 받은 13 §1·§4 · 받은 14 §1(R13~R15) · 받은 04 §6 · 받은 05 §3.4·§3.6·§5.1 · 받은 09 §2-4·§5·§6 · 받은 06 §10 · 받은 11 §8·§9·§14 · 받은 P07 · 받은 P10(Q15·Q19) · 받은 DECISIONS 0절(B18) · 받은 `_brief.md` §3 · `AGENTS.md` 2.1 · D-015 · D-016.

## 0. 한눈에

```text
브라우저(React SPA, Amplify Auth) ─HTTPS→ CloudFront
   /        → S3 rqa-web-{account} (OAC) + SPA 폴백 CloudFront Function
   /api/*   → Lambda Function URL (AuthType=AWS_IAM + OAC, RESPONSE_STREAM) → FastAPI(LWA, 포트 8080)
                 → AgentCore Runtime(HTTPS + Bearer 액세스 토큰, SSE)
                 → Aurora(Data API) · DynamoDB 레지스트리(읽기)
[1차] P07  로그인 → 채팅(단계 표시 + 인용 카드) · 결과 CSV 내려받기
[2차] Q15  조항 뷰어·개정 비교 · 검토함 · 평가 대시보드 · 수집 결과 · 개정 현황 · 관리(보기만)
[2차] Q19  패턴 승인 보기·승인 기록
[3차] R13~R15  업로드 · 모델 관리(allowlist 검증) · 날짜 선택·비교 보기
```

| 항목 | 값 |
| --- | --- |
| 구성 | CloudFront 하나 뒤에 S3 SPA와 FastAPI(Lambda Function URL, 응답 스트리밍). 로그인은 Cognito Hosted UI |
| 1차 화면 | 2개(채팅+인용 카드 · 결과 CSV 내려받기) + 로그인 전제 화면 |
| 1차 API | 6개 — `/api/health` · `/api/auth/me` · `/api/chat` · `/api/chat/{session_id}/stop` · `/api/clauses?ver=` · `/api/collect/results.csv` |
| 답 표시 | `final` 이벤트 1번에만 그림. 토큰 단위 표시 없음 |
| 인증 | SPA가 `X-Auth-Token`(Cognito 액세스 토큰)을 보내고 FastAPI가 검증한 뒤 같은 토큰을 Runtime에 Bearer로 넘긴다. 1차 역할은 `cognito:groups`, 2차는 `rqa_role` |
| 안 쓰는 것 | WAF · 커스텀 도메인 · 토큰 단위 스트리밍 · `EventSource` · `dangerouslySetInnerHTML`. AWS 호출·배포는 사람이 로컬에서(에이전트는 `cdk synth`까지) |

## 1. 구성 요소와 이름 [1차] P07

받은 10 §0 · 받은 05 §3.6. 이름의 `(제안)`은 받은 문서의 표시 그대로다. 리소스 본문은 `13-infra-security-ops.md`.

| 요소 | 이름 | 내용 |
| --- | --- | --- |
| S3 SPA 버킷 | `rqa-web-{account}` | OAC만 GetObject, TLS 강제 |
| FastAPI Lambda | `rqa-web-api` | 컨테이너(arm64, LWA), 제한 시간 120초, 예약 동시성 10 |
| Function URL | — | `AuthType=AWS_IAM`, `InvokeMode=RESPONSE_STREAM` |
| CloudFront | — | 기본 동작 S3, `/api/*`는 Function URL |
| Cognito | User Pool `rqa-users`(제안) · 앱 클라이언트 `rqa-spa`(제안, 시크릿 없음) | 그룹 `user` · `reviewer` · `admin` · `dev`. 정본은 `13-infra-security-ops.md` |
| 스택 | `RqaWeb` | 받는 값 `runtime_arn` · `user_pool_id` · `spa_client_id` · `cognito_domain`(Agent 스택에서 props로, 받은 05 §4) |
| 경로 접두 | `/api/...` | CloudFront가 접두를 떼지 않는다 |
| 문서 경로 | `docs_url="/api/docs"` · `openapi_url="/api/openapi.json"` | 웹 화면이 막혀도 API만으로 확인할 수 있게 둔다 |

## 2. 1차 화면 [1차] P07

받은 10 §1.

### 2.1 로그인(전제 화면)

| 항목 | 내용 |
| --- | --- |
| 흐름 | 토큰 없음 → Cognito Hosted UI로 이동(OAuth 코드 + PKCE) → 돌아오면 토큰 저장 → `GET /api/auth/me` |
| 상태 | `확인 중` · `로그인 필요`(버튼) · `완료`(이름·`rqa_role` 표시) · `실패`(다시 로그인) |
| 1차 권한 | 액세스 토큰의 `cognito:groups`로 판정. 그룹이 없으면 `user`. Pre-token Lambda의 `rqa_role` 문자열 claim은 2차(Cedar용) — 받은 12 #12 |

### 2.2 채팅과 인용 카드

| 영역 | 내용 |
| --- | --- |
| 입력 | 질문(한·영) · 보내기 · 중단. 기준 시점은 질의 처리가 질문에서 뽑는다(날짜 선택은 3차 R15) |
| 칩 | `meta`의 기준 시점(`as_of`) · `version_basis` · 기관 · 문서 종류 · 초안 포함 여부(`filters`) |
| 단계 표시 | `stage` 이벤트: 질의 처리 → 라우터(도구 n회) → 조합 → 인용 검증, 각각 ✓ / 진행 중 / 건너뜀. `evaluate` 노드는 2차 |
| 답 | `final`만 그린다. 본문의 `[n]`은 버튼이고 누르면 해당 인용 카드로 포커스 |
| 인용 카드 | `[n] {agency} · {title} · {number} · {valid_from} 시행(공포 {published_at}) · 현행/과거판(~{valid_to 전날})` + `"quote"` + 출처 링크. 마우스를 올리면 `clause_ver_id` |
| 카드 배지 | `effective_override` 있음 → "이 조항만 … 시행(부칙)" · `version_basis ≠ effective` → "발행일 기준" · `doc_status = draft` → "초안" · `trust = untrusted` → "출처 미확인"(값은 2차부터 생김) |
| 확신도 | `confidence`와 글자(높음 ≥ 0.8 · 보통 ≥ 0.5 · 낮음, 시작값) + `low_evidence`면 "근거 약함" |
| 찾을 수 없음 | `cannot_answer = true` → "찾을 수 없음" + 사유 문구(2.5절) + `candidates` 최대 3 |
| 대화 | 같은 탭 안에서 `session_id` 유지(UUID v4, 하이픈 포함 36자). "새 대화"는 새 UUID |
| 원문 보기 | 카드의 "원문" → `GET /api/clauses?ver=` 결과를 옆 패널에. 1차 선택이며 시간이 없으면 링크만 |

- 현행 판의 `valid_to` 표시값(`99991231` → null + "현행")은 열린 질문이다(15절 OQ-3).
- 1차 stage 순서는 `stage(query, start)` → `meta` → `stage`… → `final`이다(`05-contracts.md`).

### 2.3 채팅 상태

| 상태 | 언제 | 화면 |
| --- | --- | --- |
| `idle` | 처음·완료 뒤 | 입력 가능 |
| `sending` | 보낸 직후 ~ 첫 이벤트 | 스피너. 5초가 넘으면 "DB 깨우는 중일 수 있어요" |
| `streaming` | `meta`·`stage` 받는 중 | 칩 + 단계 표시 + 중단 버튼 |
| `answered` | `final`, `cannot_answer = false` | 답 + 카드 |
| `cannot_answer` | `final`, `cannot_answer = true` | 사유 문구 |
| `aborted` | `abort` | "시간·예산 초과로 멈췄어요" + 다시 묻기 |
| `error` | `error` 또는 HTTP 오류 | `retryable`이면 "다시 시도", 아니면 사유 |
| `stopped` | 사용자가 중단 | "중단했어요" |

### 2.4 결과 CSV 내려받기

| 항목 | 내용 |
| --- | --- |
| 화면 | 최근 실행의 `run_id` · 만든 시각 · 행 수(응답 헤더 `X-Run-Id`·`X-Row-Count`에서) + "결과 CSV 내려받기" 버튼. 실행 고르기(`run_id` 입력)는 선택 |
| 동작 | 버튼 → fetch 래퍼로 `GET /api/collect/results.csv` → Blob → 파일 저장. 토큰 헤더가 필요해 `<a href>` 직접 링크는 못 쓴다 |
| 파일 이름 | `Content-Disposition`의 `collect_results_{run_id}.csv` |
| 상태 | `대기` · `만드는 중` · `완료` · `실패(사유)` · `실행 없음`(204) |
| 내용 | 18칸 · UTF-8 BOM · CRLF · 17·18칸(`ref_enfc`·`diff_vs_ref`)은 항상 빈 값. 만드는 규칙은 `06-collect-dates.md` |

### 2.5 사유 문구(`cannot_answer_reason`)

받은 10 §1-4 · 받은 09 §5. 문구는 받은 문서의 `(제안)`이다.

| 값 | 문구(제안) |
| --- | --- |
| `no_evidence` | 수집한 문서에서 근거를 찾지 못했어요. |
| `version_not_found` | 그 시점에 유효한 판을 갖고 있지 않아요. 가장 가까운 앞 판을 확인해 보세요. |
| `out_of_scope` | 규제 문서 범위 밖 질문이에요. |
| `budget_exceeded` | 시간·호출 한도 안에서 근거를 다 모으지 못했어요. |
| `guardrail` | 답변 검사에 걸려 보여 드릴 수 없어요.(2차 Q14부터) |

## 3. 1차 웹 API [1차] P07

받은 10 §2 · 받은 04 §6. **정본은 `05-contracts.md` 9.1절이며 같아야 한다.** 공통: 헤더 `X-Auth-Token: <Cognito 액세스 토큰>`. HTTP 오류 본문은 `{"error": {"code", "message"}}`(제안)이고 도구 봉투와 다른 모양이다.

| 메서드 | 경로 | 요청 | 응답 | 권한 |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | — | `{"ok": true, "version"}` | 없음(제안: 배포 확인용) |
| GET | `/api/auth/me` | — | `{"sub", "username", "groups": ["user"], "rqa_role": "user"}`. `rqa_role`은 그룹 중 가장 높은 것(admin > dev > reviewer > user, 제안) | 로그인 |
| POST | `/api/chat` | `{"question", "session_id", "as_of"?, "kb"?}` | SSE(4절) | user+ |
| POST | `/api/chat/{session_id}/stop` | `{}` | `{"stopped": true}` → `StopRuntimeSession`(Bearer) | user+(본인 세션. 세션과 `sub` 확인은 2차, 제안) |
| GET | `/api/clauses?ver=` | `ver` = `clause_ver_id`(URL 인코딩) | `meta.clause` 한 행(`text` · `text_html` · 표시 칸) | user+ (구현은 선택) |
| GET | `/api/collect/results.csv?run_id=` | `run_id`가 없으면 최근 실행 | `text/csv; charset=utf-8`(BOM) · `Content-Disposition` · `X-Run-Id` · `X-Row-Count` / 실행 없음 204 | user+ |

- 조항 ID에 `/`·`@`·한글이 들어가 경로 변수 대신 쿼리 문자열로 받는다(받은 문서 기준 확인).
- 요청 본문: `session_id`는 UUID 33자 이상(서버 검증), 웹은 UUID v4 36자를 보낸다. `as_of`는 `YYYY-MM-DD`. `kb`는 `main` 또는 `compare`.
- `kb = compare`는 1차에 받지 않는다(`400 INVALID`). [2차]에 dev·admin·기계 클라이언트에 허용할지는 열린 질문이다(OQ-4, 15절).
- 결과 CSV는 `rqa_common.collect_result`(받은 06 §10-2)로 만든다: 레지스트리 GSI2(`res_run_id`) Query 1번. 새 Lambda·역할 없음.
- 실행 자체가 없으면 204, 실행은 있고 행이 0이면 머리 행만(받은 06 §10-2). 두 경우를 나눠 쓴다(받은 문서 해석).
- `rqa-web-api`의 DB 계정은 `rqa/aurora-app`(읽기). 1차 역할 권한은 받은 05 §5.1: `rds-data` · 레지스트리 `dynamodb:Query/GetItem` · `ssm:GetParameter` · `kms:Decrypt`. `InvokeAgentRuntime` 권한은 없다.

## 4. SSE 처리 [1차] P07

받은 10 §3 · 받은 12 #10 · 받은 09 §6 · 받은 04 §6. 이벤트 모양의 정본은 `05-contracts.md` 5절이다.

### 4.1 서버(`web/api/app/services/sse.py` · `runtime.py`)

| # | 동작 |
| --- | --- |
| 1 | 요청 검증(Pydantic, `session_id` UUID 33자 이상) → `query_id` 생성 |
| 2 | **첫 바이트 즉시** `: ping\n\n`(주석). `meta`는 Runtime이 질의 처리 뒤 1번 보낸다(제안: 04의 `meta` 1번 계약을 지키면서 CloudFront 첫 바이트 30초 제한을 피함 — 받은 12 #10) |
| 3 | `httpx` 스트림으로 Runtime 호출: `Authorization: Bearer <같은 액세스 토큰>` · `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id: <session_id>` · `Content-Type: application/json` · `Accept: text/event-stream` |
| 4 | Runtime 이벤트(`meta` · `stage` · `final` · `abort` · `error`)를 그대로 중계 |
| 5 | 이벤트 사이 10~15초 동안 아무것도 없으면 `: ping\n\n` |
| 6 | Runtime 연결 실패·4xx·5xx → `event: error {code, retryable}`(4.3절) 후 닫기 |
| 7 | 자동 재시도 없음(같은 요청이 두 번 돌지 않게, 대응표 S7). 재시도는 사용자가 누를 때만 |

| 항목 | 값 |
| --- | --- |
| Runtime 호출 | `POST https://bedrock-agentcore.ap-northeast-2.amazonaws.com/runtimes/{url-encoded ARN}/invocations` |
| Runtime 요청 본문 | `{"question", "session_id", "as_of"?, "kb"?, "query_id"}` — `query_id`는 FastAPI가 만든 UUID(받은 09 §6) |
| 응답 헤더 | `Content-Type: text/event-stream` · `Cache-Control: no-cache` · `X-Accel-Buffering: no`. 압축 끔 |
| Lambda Web Adapter | `AWS_LWA_INVOKE_MODE=response_stream`, 포트 8080 |
| 제한 시간 | FastAPI Lambda 120초(받은 09 §8) · 에이전트 요청 60초(시작값) |
| 로그 | `final` 뒤 `app.query_log` INSERT는 Runtime이 한다(받은 09 §8). 웹 API는 요청 로그와 질문 수 지표만(2차 11절) |

### 4.2 클라이언트(`web/spa/src/api/sse.ts`)

| 규칙 | 내용 |
| --- | --- |
| 방식 | `fetch` + `ReadableStream`. `EventSource`는 헤더를 못 붙여 안 쓴다 |
| 파서 | 줄 단위. `event:`·`data:`를 모아 빈 줄에서 이벤트 1개. `:`로 시작하는 줄은 무시 |
| 끝 | `final` · `abort` · `error` 중 하나를 받으면 끝. 그 전에 스트림이 끊기면 `error{code: STREAM_CLOSED, retryable: true}`로 처리 |
| 중단 | `AbortController`로 화면을 멈추고 `POST /api/chat/{session_id}/stop`을 같이 호출 |
| 401 | 5절 재시도 규칙 |

### 4.3 오류 코드(SSE `error`, 받은 10 §3-3의 `(제안)`)

SSE 이벤트 밖의 HTTP 오류는 `{"error": {"code", "message"}}`. 오류 코드 8종 밖의 값을 쓰는 문제는 열린 질문이다(OQ-2, 15절).

| code | 언제 | retryable |
| --- | --- | --- |
| `UNAUTHORIZED` | 토큰 검증 실패. SSE 전에 HTTP 401로 낸다 | — |
| `RUNTIME_UNAVAILABLE` | Runtime 연결 실패·5xx | true |
| `RUNTIME_REJECTED` | Runtime 401·403(인바운드 설정 문제) | false |
| `THROTTLED` | 429 | true |
| `STREAM_CLOSED` | 클라이언트에서 끝 이벤트 전에 끊김 | true |
| `INTERNAL` | 그 밖 | false |
| Runtime이 보낸 `error` | 받은 09 §2-4 코드 그대로 | 값 그대로 |

## 5. 인증 흐름 [1차] P07

받은 10 §4 · 받은 12 #12 · 받은 09 §6. 사용자 식별·권한 판정은 코드 한 곳(`web/api/app/auth.py`)에만 둔다(AGENTS.md 2절).

| 단계 | 내용 |
| --- | --- |
| 로그인 | Cognito User Pool `rqa-users` Hosted UI, OAuth 코드 + PKCE, 앱 클라이언트 `rqa-spa`(시크릿 없음) |
| 토큰 | Amplify Auth가 보관·갱신(기본 localStorage — 8절 보안 규칙) |
| API 호출 | `X-Auth-Token: <액세스 토큰>`(OAC가 `Authorization`을 SigV4로 덮어쓰기 때문). POST·PUT은 `x-amz-content-sha256: <본문 SHA-256 hex>`를 더한다 |
| FastAPI 검증 | JWKS(캐시) 서명 · 만료 · `token_use = access` · `client_id` = `rqa-spa`. `aud`로 검증하지 않는다(액세스 토큰에 없음) |
| 역할 판정 | [1차] `cognito:groups`(`user` · `reviewer` · `admin` · `dev`)를 FastAPI가 직접 확인, 그룹이 없으면 `user`. [2차] Pre-token Lambda가 넣는 `rqa_role` 문자열 claim. `require_role()`은 1차부터 있고 2차에 읽는 claim만 바꾼다 |
| Runtime | 같은 액세스 토큰을 `Authorization: Bearer`로 넘긴다. Runtime은 JWT 인바운드(Cognito discovery URL, 허용 client_id = SPA 클라이언트). `rqa-web-api`에는 `InvokeAgentRuntime` 권한이 없다 |
| 401 | fetch 래퍼가 토큰 갱신 → 본문 해시 다시 계산 → 1회 재시도 |
| 1차부터 | Cognito + Runtime JWT 인바운드로 가는 것 자체가 동률 확인 항목이었다(받은 `_brief.md` §3, DECISIONS 0절 A2 ① 1차부터) |

- 그룹별 쓰임: `user`(또는 그룹 없음) 채팅·결과 CSV·조회 화면 · `reviewer` 검토함·패턴 승인 보기 · `admin` 관리 화면 · `dev` `kb = compare` 허용 후보(OQ-4).
- 1차 임시 예외(받은 12 #12 · DECISIONS B5)는 W9(Q15, 의존 Q13)에서 2차 형태로 바꾼다(받은 13 §4). 계약은 덧붙이기만.
- `rqa_role`은 그룹 중 가장 높은 것: admin > dev > reviewer > user(제안). 2차 `rqa-ci-m2m`·`rqa-devtools` 클라이언트는 `13-infra-security-ops.md`.

## 6. CloudFront·Function URL 설정 요약 [1차] P07

받은 10 §5 · 받은 05 §3.6. 값은 받은 문서 기준이고 이 세션에서 AWS에 대해 확인하지 않았다. 동작은 배포 뒤 P09의 S0·S8에서 확인한다.

| 대상 | 설정 |
| --- | --- |
| CloudFront `/api/*` | `CachingDisabled` · 오리진 요청 정책 `AllViewerExceptHostHeader`(필요 여부는 P09 S0에서 확인) · 허용 메서드 전체 · OAC 서명 always |
| CloudFront 기본(S3) | OAC. SPA 폴백은 CloudFront Function(viewer-request): 확장자 없는 경로 → `/index.html`. 사용자 지정 오류 응답(403·404 → `index.html`)은 쓰지 않는다(API 403이 200으로 바뀜) |
| 응답 헤더 정책 | CSP `default-src 'self'; connect-src 'self' https://<cognito-domain>; frame-ancestors 'none'` · HSTS · nosniff |
| Function URL | `AuthType=AWS_IAM` · `InvokeMode=RESPONSE_STREAM` · 리소스 정책에 `lambda:InvokeFunctionUrl`과 `lambda:InvokeFunction` **둘 다**(주체 `cloudfront.amazonaws.com`, `aws:SourceArn` = 배포 ARN). 직접 호출은 403 |
| Lambda `rqa-web-api` | 컨테이너(ARM64, LWA) · 제한 시간 120초 · 예약 동시성 10 · 역할 최소 권한(Aurora `rqa/aurora-app` 읽기, DynamoDB 레지스트리 읽기, SSM 읽기) |
| 스트리밍 | 첫 바이트 즉시 + 10~15초 ping → 오리진 응답 시간 제한(30초, 첫 바이트·패킷 사이 기준)을 늘리지 않는다 |
| WAF | 쓰지 않는다(전부 Cognito 사용자). 비용 폭주는 Budgets |
| SPA 배포 | [1차] `BucketDeployment` 또는 CLI(받은 05 §3.6). CLI는 `npm run build` → `aws s3 sync --delete` → `/index.html`만 무효화(나머지는 해시 파일명). [2차] GitHub Actions(11절). 백엔드는 CDK 이미지 자산 |
| 하드코딩 금지 | 계정 ID · 리전 · 도메인 · User Pool ID · 클라이언트 ID는 빌드 시 설정 파일·환경 변수로(받은 P07) |

POST 본문이 있는 OAC 호출은 `x-amz-content-sha256`이 없으면 403이 난다는 점과 리소스 정책 2개가 W1 왕복 검증 항목이다(받은 10 W1, 받은 11 §9 S0).

## 7. 프런트 기술 구성과 폴더 [1차] P07

받은 10 §6 · 받은 02 §3 · `AGENTS.md` 2.1.

| 항목 | 선택 |
| --- | --- |
| 빌드 | Vite |
| UI | React + TypeScript |
| 서버 상태 | TanStack Query(채팅 스트림은 제외, 직접 관리) |
| 라우터 | React Router |
| 인증 | Amplify Auth(추천) |
| 서명 헤더 | `api/client.ts` fetch 래퍼(토큰·본문 해시·401 재시도) |
| 렌더링 | 마크다운(HTML 끔) + DOMPurify(표만) |
| 타입 | `contracts/*.schema.json` → `json-schema-to-typescript`로 `src/types/`(제안) |
| lint·test | `eslint` + `prettier` · `vitest`(받은 10 §6 폴더 · W6, 리포 구조는 `03-architecture.md`) |

| Node 기준(`AGENTS.md` 2.1) | 값 |
| --- | --- |
| Node | **24.22.2 고정**: `.nvmrc` · Dockerfile `node:X.Y.Z` · CI `node-version-file`. 하한 24.22.1 |
| npm | 12.2.1 이상 |
| 금지 | 떠다니는 태그(`24`, `lts`) |
| 설치 스크립트 | 필요한 의존성은 `package.json`의 `allowScripts`에 사람이 확인한 뒤에만 승인 |
| 쓰는 곳 | SPA 빌드(P07). FastAPI 컨테이너(Python)에는 Node가 없다 |

```text
web/
├─ api/                         # FastAPI
│  ├─ app/main.py               # APIRouter(prefix="/api"), docs_url="/api/docs", openapi_url="/api/openapi.json"
│  ├─ app/auth.py               # X-Auth-Token 검증, require_role()
│  ├─ app/routers/              # auth.py chat.py clauses.py collect.py  (2차: documents revisions reviews eval admin_*)
│  ├─ app/services/             # runtime.py sse.py aurora.py registry.py (2차: eval_repo.py models_cfg.py)
│  ├─ app/schemas.py            # Pydantic (contracts/sse_events.schema.json과 맞춤)
│  ├─ Dockerfile                # LWA, 8080, AWS_LWA_INVOKE_MODE=response_stream
│  └─ tests/
└─ spa/
   ├─ src/main.tsx · App.tsx    # 라우트: /login /chat /collect (2차 화면 추가)
   ├─ src/auth/                 # Amplify 설정, RequireAuth
   ├─ src/api/                  # client.ts(fetch 래퍼) sse.ts(파서) endpoints.ts
   ├─ src/pages/                # ChatPage.tsx CollectCsvPage.tsx LoginCallback.tsx
   ├─ src/components/           # StageBar AnswerView CitationCard CannotAnswer FilterChips ConfidenceTag
   ├─ src/types/                # 계약에서 생성
   └─ tests/                    # vitest: sse 파서, fetch 래퍼, CitationCard
```

- Pydantic 계약 모델은 `rqa_common.schemas`에 있고 `web/api/app/schemas.py`는 이를 맞춘다(받은 12 #9).

## 8. 접근성·보안 메모 [1차] P07

받은 10 §7 · 받은 P07. 화면 명세(steering)에는 이 표를 한 줄씩 넣는다.

| 구분 | 규칙 |
| --- | --- |
| 답변 영역 | `aria-live="polite"`. `final`에서만 알린다(`stage`는 읽지 않음) |
| `[n]` | 버튼. 누르면 해당 카드로 포커스 이동 + 강조 |
| 색 | 확신도 색 태그에 글자(높음·보통·낮음)를 같이 |
| 키보드 | 보내기 Enter · 중단 Esc(제안) · 카드 이동 Tab |
| 표 HTML | DOMPurify: `table`·`thead`·`tbody`·`tr`·`th`·`td`·`br` + `colspan`·`rowspan`만 |
| 답변 마크다운 | 렌더러 HTML 끔. `dangerouslySetInnerHTML` 안 씀(빌드 산출물 grep으로 확인) |
| 원문 링크 | `rel="noopener noreferrer"` · `target="_blank"` |
| 토큰 | localStorage에 있으므로 XSS 방어(위 세 줄 + CSP)가 곧 토큰 보호 |
| 시험 | promptfoo 세트에 HTML·스크립트를 심은 가짜 조항(받은 11 §13, 2차 Q16) |
| 공개 리포 | 계정 ID·도메인·User Pool ID·클라이언트 ID를 커밋하지 않는다. 가짜 값만(AGENTS.md 3절) |

## 9. 2차 화면 8개 [2차] Q15 · Q19

받은 10 §8 · 받은 P10. 2차에는 1차 6개 API와 화면이 그대로이고 아래가 더해진다. 라우트 가드는 그룹별로 화면을 가른다(W9).

| # | 화면 | 주요 기능 | 권한 | 호출 API | 작업 |
| --- | --- | --- | --- | --- | --- |
| 1 | 수집 결과 | 행마다 제정일·시행일·개정일, 근거(`date_basis`·읽은 글), 확인 필요 사유. 행을 펼치면 판 이력(날짜·근거·사유 요약). 기관·상태·확인 필요 필터, CSV 내려받기. `confidence < 0.8`은 노란 표시(받은 10 W10) | user+ | `GET /api/collect/results` · `…/results.csv` | Q15 |
| 2 | 문서·조항 뷰어 | 원문, 판 칩(`version_id`·`version_label`, 현행·과거판), 출처 링크. "현행"은 `valid_to = 99991231`이고 `final`일 때만 | user+ | `GET /api/documents` · `/api/clauses?key=&as_of=` · `?ver=` | Q15 |
| 3 | 개정 비교 | 판 사이 단어 단위 DIFF: `[-삭제]`·`[+추가]` 기호 + 색, 실질·편집 배지(`change_class`), 요약·근거 | user+ | `GET /api/clauses/diff?key=&from=&to=` | Q15 |
| 4 | 검토함 | 검토 항목 11종, 승인·반려·메모(결정 기록만), TBox·topics는 PR 링크, 재처리·무효화 매니페스트 JSON 내려받기(실행은 사람이 CLI), 키보드만으로 승인·반려 | reviewer, admin | `GET /api/reviews` · `POST /api/reviews/{id}/decision` | Q15 |
| 5 | 개정 현황 | 최근 수집·개정, 출처별 상태(성공·실패·구조 변경) | user+ | `GET /api/revisions` | Q15 |
| 6 | 평가 대시보드 | 실행 목록, 유형별 점수, 실패 문항 trace, 두 실행 비교, 프롬프트·parser 버전 | user+(읽기) | `GET /api/eval/runs` · `/runs/{id}` · `/compare?a=&b=` | Q15 |
| 7 | 관리 | 노드별 모델·제공자 **보기만**(SSM `/rqa/models/*`), 수집 대상 보기(읽기만), 사용자 역할 보기(변경은 Cognito 콘솔) | admin | `GET /api/admin/models[/{node}]` · `GET /api/admin/sources` | Q15 |
| 8 | 패턴 승인 보기(제안) | 출처별 `date_rules` 초안·승인 상태·추출률. 승인은 PR 링크로 기록(웹은 Git에 쓰지 않음) | reviewer, admin | `GET /api/admin/sources` 확장 | Q19 |

- 8개는 받은 10 §8 표 7행에서 개정 비교를 뷰어와 따로 센 것이다. 받은 P10 Q15 목록은 6묶음 + Q19(OQ-9).
- 검토 항목 11종(`kind`): OCR 신뢰도 · 형식 변경 판 · 표 행열 불일치 · 시행일 해석 실패 · Guardrails 탐지 · TBox 위반 · ABOUT 탈락 · 수집일 기준 판 · 파싱 미달 + 영향도(`impact`) · 개정(`revision`). 값 이름은 `04-data-model.md`.
- 검토 결정은 `review`에만 기록하고 kg·레지스트리에 직접 쓰지 않는다.
- **관리 화면의 모델 바꾸기는 2차에 보기만**이다(B18, 받은 DECISIONS 0절 · 받은 `_brief.md` §3). 바꾸기(`PUT`)는 3차 R14(12절). 받은 10 §8의 `GET·PUT`과 다르다(다른 곳 표, OQ-6).
- 평가 대시보드 화면(`app.eval_run`·`app.eval_item` 읽기)은 CloudWatch 대시보드(Q18, 받은 11 §14)와 다른 것이다.

### 9.1 Q19 패턴 승인 화면

| 항목 | 내용 |
| --- | --- |
| 목적 | `sources.yaml`의 `date_rules`(`approved: false` 초안)를 사람이 화면에서 검토 |
| 보여줄 것 | 출처별 규칙 초안 · 승인 상태 · 추출률(받은 06 §9-4 · 받은 10 §8) |
| 승인 | PR 링크 기록. 승인 결과는 여전히 PR로 `sources.yaml`에 반영(받은 06 §17). 웹은 Git에 쓰지 않는다 |
| 받은 P10 증거 | "화면에서 승인 → PR 후보 생성" — "PR 후보 생성"의 범위는 열린 질문이다(OQ-8) |
| 의존 | Q15 |

## 10. 2차 API [2차] Q15 · Q19

받은 10 §9. **정본은 `05-contracts.md` 9.2절.** 1차 6개는 그대로 두고 더하기만 한다.

| 메서드 | 경로 | 설명 | 원천 | 권한 |
| --- | --- | --- | --- | --- |
| GET | `/api/documents` | 문서·버전 목록(기관 필터) | `meta`, 레지스트리 | user+ |
| GET | `/api/clauses?key=&as_of=` | `clause_key`로 `as_of`에 유효한 판(없으면 오늘) | `meta.clause` | user+ |
| GET | `/api/clauses/diff?key=&from=&to=` | 단어 단위 DIFF + `change_class` · `summary` · `evidence` · `match_method` · `confidence` | `meta.clause`, `meta.clause_change` | user+ |
| GET | `/api/revisions` | 최근 수집·개정, 출처별 상태 | 레지스트리 | user+ |
| GET | `/api/reviews?kind=` | 검토 대기 목록. 필드 `target{doc_id, version_id, clause_ver_id}` · `reason` · `evidence` · `run_id` · `source_url` | `review.item` | reviewer+ |
| POST | `/api/reviews/{id}/decision` | 결정 기록만(승인·반려·메모, PR 링크) | `review`(쓰기) | reviewer+ |
| GET | `/api/eval/runs` | 실행 목록·유형별 점수·비용 | `app.eval_run` | user+ |
| GET | `/api/eval/runs/{id}` | 문항별 결과·trace 링크 | `app.eval_item` | user+ |
| GET | `/api/eval/compare?a=&b=` | 두 실행의 문항별 차이 | `app.eval_item` | user+ |
| GET | `/api/admin/models[/{node}]` | 노드별 모델 보기(2차). 바꾸기 `PUT`은 R14 | SSM `/rqa/models/*` | admin |
| GET | `/api/admin/sources` | 배포된 `sources.yaml` + 레지스트리 상태·신선도(켜고 끄기는 Git PR). 패턴 승인 보기는 이 경로 확장(제안) | 번들, 레지스트리 | admin(패턴 승인 보기는 reviewer·admin) |
| GET | `/api/collect/results?agency=&status=&check=&run_id=` | 결과 행 목록 + 판 이력 | 레지스트리, `meta.clause_change` | user+ |

- `POST /api/chat`의 `kb = compare`: 받은 10 §9는 dev·admin·기계 클라이언트에 허용(Cedar P5와 같게)이고 받은 04 §6은 3차 비교 KB 전용이다(OQ-4).
- 재처리·무효화 매니페스트는 SPA가 JSON 파일로 만들어 주기만 한다 → API 없음 → 웹 역할에 `states:StartExecution` 불필요(받은 문서 기준 확인).
- DB 계정 `rqa/aurora-app`: `meta`·`kg`·`app` 읽기 + `review` 쓰기만.
- 받은 05 §5.1은 2차에 `rqa-web-api`에 `ssm:PutParameter`(admin 화면)를 더한다고 적었다. 보기만이면 필요 없다(OQ-6).

## 11. 2차 운영 메모 [2차] Q15 · Q17 · Q18

받은 10 §10.

| 항목 | 내용 |
| --- | --- |
| 역할 claim | Pre-token Lambda가 `rqa_role`을 넣는다(Q13). `cognito:groups`로 Cedar 비교가 되면 생략(받은 05 §3.4, 조건부) |
| 배포 자동화 | main 머지 때 GitHub Actions(OIDC 역할 `rqa-cd-github`)가 SPA 빌드·업로드·무효화, 백엔드 이미지(arm64 runner). 장기 키 없음, 수동 승인 환경(Q17) |
| 지표 | 질문 수(FastAPI 커스텀 지표) · API 오류 알람 `Errors > 0`(5분, Q18) |
| 단계 표시 버퍼링 | 첫 `stage`까지 5초가 넘으면 응답 스트리밍·압축 설정을 확인하고, 안 되면 진행 표시를 빼고 `final`만(대응표 S8) |

## 12. 3차 확장 [3차] R13 · R14 · R15

받은 14 §1 · 받은 10 3차. 계약은 덧붙이기만이며 새 API·경로는 `05-contracts.md` 장부에 한 줄씩 더한다.

| ID | 웹에서 하는 일 | 근거·의존 | 끝났다는 증거(받은 14) |
| --- | --- | --- | --- |
| R13 업로드 | 웹에서 PDF·HWPX를 올림 → presigned API `POST /api/uploads`(GuardDuty for S3) → `upload/` → `trust = untrusted` → 같은 파이프라인. 카드에 "출처 미확인" 배지 | 의존 Q14·Q15 | 업로드 1건이 검색·인용까지 |
| R14 모델 관리 | 관리 화면에서 모델 바꾸기: allowlist 검증(`models_allowlist.yaml`) · SSM 쓰기 · 변경 이력. `PUT /api/admin/models[/{node}]`, `ssm:PutParameter` 권한 추가 | 의존 Q15, DECISIONS B18 | 허용 목록 밖 모델 거부, 변경 기록 남음 |
| R15 날짜 선택·비교 보기 | 기준 시점(`as_of`) 직접 고르기, 두 시점 답을 나란히. 요청의 `as_of`는 처음부터 있어 계약 변경이 없다 | 의존 Q15 | 같은 질문을 두 시점으로 물어 다른 인용이 나옴 |

- 받은 10 3차 "이름만"에는 R13~R15 밖에 `수집 후보 승인`(`PUT /api/admin/source-candidates/{id}`, 받은 14 R01)과 `검토함 버튼 실행`(`states:StartExecution` 한정)도 있다. 앞의 것은 R01에 속한다. 뒤의 것은 R 작업 ID가 없다(OQ-7).
- R07의 `kb = compare` 웹 토글도 3차 웹 변경이다(받은 14 R07). 두 시점 나란히 보기의 구현 방식은 R15 설계 때 정한다(확인 필요).

## 13. 구현 순서 [1차] P07 → [2차] Q15 · Q19

받은 10 구현 순서(PR 단위 W1~W15) → 작업 ID 매핑. 매핑은 기준선의 제안이다. 브랜치는 `feat/p07-web` 꼴, PR 대상 `develop`(AGENTS.md 7절).

| PR | 내용 | 의존 | 작업 |
| --- | --- | --- | --- |
| W1 | FastAPI 골격(`/api/health`·prefix·docs 경로) + Dockerfile(LWA) + 배포 → OAC POST·SSE 왕복 검증(`x-amz-content-sha256`, 리소스 정책 2개, ping) | 받은 05 | P07(로컬까지) · 왕복은 P09 S0 |
| W2 | `auth.py` 토큰 검증 + `require_role()`(`cognito:groups`) + `/api/auth/me` + 가짜 JWKS 테스트 | W1 | P07 |
| W3 | `runtime.py`·`sse.py` + `/api/chat`·`/stop` + 가짜 Runtime 스트림 테스트 | 받은 09 §6, P06 | P07 |
| W4 | `/api/collect/results.csv` | 받은 06 §10, P03 | P07 |
| W5 | `/api/clauses?ver=`(선택) | 받은 07, P05 | P07 |
| W6 | SPA 골격: Amplify 로그인 · fetch 래퍼 · SSE 파서 + vitest | W2 | P07 |
| W7 | 채팅 화면(단계·답·인용 카드·찾을 수 없음·중단) | W3, W6 | P07 |
| W8 | CSV 내려받기 화면 | W4, W6 | P07 |
| W9 | `rqa_role` claim 전환 + 라우트 가드(그룹별 화면) | Q13 | Q15 |
| W10 | 수집 결과 화면 + `/api/collect/results` | W9 | Q15 |
| W11 | 조항 뷰어·DIFF | W9, Q08 | Q15 |
| W12 | 검토함(키보드 조작, 매니페스트 JSON 만들기) | W9 | Q15 |
| W13 | 평가 대시보드 | W9, P08 | Q15 |
| W14 | 관리(모델 보기, 수집 대상 보기) / 패턴 승인 보기 | W9 | Q15 / Q19 |
| W15 | 개정 현황 | W9 | Q15 |

- P07은 P03(결과 CSV 함수)·P06(Runtime 호출·`sse_events`)에 의존하고 P08과 병렬 가능(받은 P07).
- P07은 설정을 문서대로 넣고 로컬 테스트까지만 한다. OAC + Function URL의 POST·SSE 동작은 P09 배포 뒤 확인한다(받은 P07 사람용 메모).
- W14의 패턴 승인 보기는 받은 10에서는 W14 안이지만 받은 P10은 Q19로 따로 둔다(다른 곳 표).

## 14. 테스트 포인트

받은 10 · 받은 P07 · 받은 11 §8. 실 AWS·외부 사이트 호출은 하지 않는다(AGENTS.md 7절). 테스트에 `.only(`·조건 없는 `.skip(` 금지.

| 층 | 대상 | 방법 |
| --- | --- | --- |
| `web/api/tests/` | SSE 이벤트 순서(`meta` → `stage`… → `final`) · ping · 401 · 오류 코드 매핑 · `kb = compare` → 400 · CSV 머리 18칸 · BOM · 17·18칸 빈 값 · 204 | FastAPI `TestClient`, **가짜 Runtime**(포트 뒤로 숨긴 스트림), 가짜 JWKS. 로컬 `uvicorn` 가짜 모드에서 `curl -N -X POST …/api/chat` |
| `web/spa/tests/` | SSE 파서(청크 경계·ping·끝 이벤트·`STREAM_CLOSED`) · fetch 래퍼(401 재시도·본문 해시 재계산) · `CitationCard` | `vitest` |
| 빌드 | SPA 빌드 통과, 산출물에 `dangerouslySetInnerHTML` 없음(grep) | CI |
| `infra/cdk/`의 CDK 테스트(받은 문서에 폴더 이름 없음, 위치는 P01에서 정함) | `RqaWeb` 합성: Function URL 리소스 정책 2개 · `AuthType=AWS_IAM` · `RESPONSE_STREAM` · `/api/*` 동작 · 응답 헤더 정책 · 사용자 지정 오류 응답 없음 | CDK assertions, `cdk synth` |
| E2E | [1차] 질문 1개 → 단계 → 답 + 카드 · CSV 열림(P09 S8, 배포 뒤 사람이) · [2차] 화면별 1회(Q15) | 가짜 Runtime으로 로컬, 실제는 사람이 배포 뒤 |
| 주입 시험 | HTML·스크립트를 심은 가짜 조항이 화면에서 실행되지 않음 | promptfoo(Q16) + SPA 컴포넌트 테스트 |

## 15. 열린 질문

받은 문서끼리 어긋나고 우선순위 사슬로도 정해지지 않은 것. 스스로 정하지 않는다. 번호 OQ-2·3·4·6은 `05-contracts.md` 12절과 같다.

| # | 질문 | 어긋나는 곳 | 정할 곳 |
| --- | --- | --- | --- |
| OQ-2 | SSE `error.code`에 웹 계층 코드 6종(4.3절)을 쓸지 | 받은 04 §6·§10·02 §4.3은 8종 · 받은 10 §3-3은 6종 더함(스키마 타입은 string) | P07 |
| OQ-3 | 현행 판의 `valid_to` 표시값(`99991231` vs null + "현행") | 받은 04 §6·§9.1은 string · 받은 09 §4는 null | P06 · P07 |
| OQ-4 | 2차에 `kb = compare` 요청을 받는지 | 받은 10 §9·09 §11·§12는 허용 · 받은 04 §6·14 R07은 3차 | Q13 · Q15 |
| OQ-6 | 관리 화면 모델 바꾸기(`PUT`)를 2차에 넣는지 | 받은 10 §8·§9와 수용 기준 · 받은 05 §5.1(`ssm:PutParameter`)은 2차 · 받은 DECISIONS B18·`_brief.md`·14 R14는 보기만 → 3차. 이 문서는 후자로 썼으나 0절이 "B18을 먼저 이렇게 만들고 해당 Q 항목에서 2차 형태로 바꾼다"로도 읽힌다 | Q15 시작 전 |
| OQ-7 | `검토함 버튼 실행`(`states:StartExecution` 한정)이 어느 R 작업인지 | 받은 10 3차에는 있고 받은 14 R01~R18에는 없음. 2차는 매니페스트 JSON만 내려받음 | R 작업 정할 때 |
| OQ-8 | Q19 "PR 후보 생성"의 범위 | 받은 P10 Q19는 "화면에서 승인 → PR 후보 생성" · 받은 10 §8·06 §17은 웹이 Git에 쓰지 않고 승인은 PR 링크 기록 | Q19 시작 전 |
| OQ-9 | 2차 화면을 8개로 세는 기준 | 받은 10 §8 표는 7행(개정 비교가 뷰어에 포함) · 받은 P10은 6묶음 | Q15 시작 전 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| Node·npm | 받은 02 §3 SPA Node 20 LTS(제안) · 받은 `docs/inputs/setup/aws_setup.md` 6절 WSL Node 22 | Node 24.22.2 고정 · npm 12.2.1 이상 · 떠다니는 태그 금지 · `allowScripts` 사람 확인 | `AGENTS.md` 2.1 (리포 정책 우선) |
| 일정 표기 | 받은 10 §5 "12/7 확인" · 받은 10 §9 "12/8에" | "P09 S0에서 확인"·"Q13에서 확인" | 날짜 없음(받은 13 §1) |
| 조항 조회 경로 | 받은 P07 1차 `GET /api/clauses?key=…&as_of=…` | 1차 `GET /api/clauses?ver=`, `?key=&as_of=`는 2차 | 받은 10이 웹 정본이고 프롬프트는 순위가 낮음. `05-contracts.md` 9.1과 같음 |
| 관리 화면 모델 | 받은 10 §8·§9 `GET·PUT`, 2차 수용 기준 "바꾸면 30초 안에 반영" | 2차는 보기만, `PUT`은 R14 | B18(0절 우선). OQ-6 |
| 패턴 승인 보기 | 받은 10 §8 W14 안 | Q19로 분리, 의존 Q15 | 받은 P10 Q19 |
| `query_log` 기록 | 받은 P07 "로그는 query_log 최소 칸"(웹 API가 쓰는 듯 읽힘) | `final` 뒤 INSERT는 Runtime이 한다(받은 09 §8). 웹 API는 쓰지 않음 | 받은 09가 프롬프트보다 우선 |
| 작업 ID | 받은 10 W1~W15 | P07·Q15·Q19로 매핑(13절) | 받은 13 §4 |
| AI-DLC·산출물 | "AI-DLC 이 표를 화면 명세(steering)에 한 줄씩" | 이 표를 intent의 설계 단계 입력으로 읽음(`aidlc/`) | `docs/inputs/README.md` 2절 |
| 보강 제안(결정 필요) | `/stop`의 세션↔`sub` 확인을 2차 | 1차부터 `session_id`를 만든 `sub`와 대조(남의 세션 중단 방지) | 안전 규칙은 코드 한 곳(`auth.py`)에. 계약은 안 바뀌고 동작만 엄격해짐 |
| 보강 제안(결정 필요) | `[n]` 연결: 본문에서 `[n]`을 버튼으로 | `final.citations[].n`에 없는 번호는 버튼 대신 글자로 | 모델이 낸 존재하지 않는 인용 번호 방지 |
| 보강 제안(결정 필요) | 토큰은 Amplify 기본 localStorage | 메모리 보관 + 갱신 방식을 비교한 뒤 정함. 정하기 전엔 받은 문서대로 | XSS가 곧 토큰 탈취(8절). 계약은 안 바뀜 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| OAC + Function URL의 POST·SSE 왕복(`x-amz-content-sha256`, 리소스 정책 2개, ping) | P09(S0) | 사람이 배포 뒤 `curl`: 403 없이 SSE, 첫 바이트 1초 안, `meta`·첫 `stage` 5초 안 |
| `/api/*`의 `AllViewerExceptHostHeader` 필요 여부 | P09(S0) | 정책 있음·없음으로 각 1회 |
| 첫 `stage`가 한꺼번에 오는지(버퍼링) | P09(S8) | 브라우저 질문 1개. 안 되면 압축·스트리밍 설정 확인 → 안 되면 `final`만 |
| Amplify Auth 등 SPA 라이브러리 버전이 Node 24.22.2에서 설치·빌드되는지, `allowScripts`가 필요한 의존성 | P07 | `npm ci` + 빌드. 필요한 항목은 사람이 확인 뒤 승인 |
| `rqa_role`을 Pre-token Lambda로 넣을지, `cognito:groups`로 Cedar 비교를 할지 | Q13 | 정책 엔진에서 시험(받은 05 §3.4) |
| Function URL 응답 스트리밍·LWA 설정 값(`AWS_LWA_INVOKE_MODE`) 등 AWS 사실 전부 | P07 · P09 | 이 세션에서 확인하지 않음. 받은 문서 기준 |

## 수용 기준

- [ ] [1차] P07: 웹 API 6개가 `05-contracts.md` 9.1절 경로와 같고 `/api/docs`가 뜬다. `kb = compare`는 `400 INVALID`다.
- [ ] [1차] P07: 가짜 Runtime으로 SSE 순서(`meta` → `stage`… → `final`)·ping·401·결과 CSV(머리 18칸·BOM·17·18칸 빈 값) 테스트가 통과한다.
- [ ] [1차] P07: 로컬 `uvicorn` 가짜 모드에서 `curl -N -X POST` 결과가 `event: meta`, `stage`…, `final` 순서로 나온다.
- [ ] [1차] P07: SPA 빌드가 성공하고 산출물에 `dangerouslySetInnerHTML`이 없으며(grep), Node 24.22.2 고정(`.nvmrc`·Dockerfile·CI)이다.
- [ ] [1차] P07: 401 뒤 토큰 갱신·본문 해시 재계산·1회 재시도가 테스트로 돈다.
- [ ] [1차] P07: `make lint` · `make test` · `make contracts` · `make synth`와 SPA 빌드가 통과한다(받은 P07).
- [ ] [1차] P07: 중단 버튼이 `/stop`을 부르고 화면이 `stopped`가 된다(가짜 Runtime).
- [ ] [1차] P07: `cdk synth`에 `RqaWeb`가 포함되고 리소스 정책 2개·`RESPONSE_STREAM`·`AuthType=AWS_IAM`이 assertions를 통과한다.
- [ ] [1차] P09 배포 뒤(사람): CloudFront 경유 POST 1회가 403 없이 SSE를 받고 Function URL 직접 호출은 거부된다. 브라우저 질문 1개 → 단계 표시 → 답 + 카드, `[n]`을 누르면 카드로 포커스가 간다. 결과 CSV가 엑셀에서 한글 깨짐 없이 열린다.
- [ ] [2차] Q15: 화면별 E2E 1회가 돌고 접근성 메모 항목을 확인했다. reviewer가 아닌 사용자는 검토함 API가 403이다.
- [ ] [2차] Q15: 수집 결과 화면의 필터 결과와 CSV 행이 같다. DIFF가 `[-]`·`[+]` 기호와 색을 같이 쓰고 "현행" 칩이 규칙대로만 붙는다.
- [ ] [2차] Q15: 검토 결정이 `review`에만 기록되고 kg·레지스트리는 그대로다. 관리 화면은 모델을 보기만 한다(OQ-6 결정 반영).
- [ ] [2차] Q19: 패턴 승인 화면이 `date_rules` 초안·승인 상태·추출률을 보여주고 승인이 PR 링크로 기록된다(OQ-8 결정 반영).
- [ ] [3차] R13~R15: 각각 12절 표의 "끝났다는 증거"를 만족하고, 더한 경로가 `05-contracts.md` 장부에 있다.
