# 10 웹 (web) — 요소별 설계

한 줄 목적: CloudFront 하나 뒤의 SPA(S3)와 FastAPI(Lambda Function URL)로 채팅(인용 카드)과 결과 CSV 내려받기를 제공하고, 2차 화면을 같은 API 틀에 덧붙인다.

| 이 문서로 정하는 것 | 정하지 않는 것 (정본) |
|---|---|
| 1차 화면 2개(+ 로그인)와 2차 화면, 화면별 상태·오류 표시, API 목록(메서드·경로·요청·응답·권한·단계), SSE 처리, 인증 흐름·헤더, CloudFront·Function URL 설정 요약, 프론트 기술·폴더, 접근성·보안 메모 | SSE·API 스키마 본문(04), CDK WebStack·IAM(05), 에이전트 이벤트 생성(09), 결과 CSV 칸·생성 규칙(06 §10) |

- 관련 결정: 웹-R1~R7, 에이전트-R13, 권한-R1·R2, 운영-R10.
- 먼저 읽을 문서: `_brief.md` 3·4절 → `09_tools_agent.md` §6 → `06_collect.md` §10 → `04_contracts.md` → 이 문서.
- 표기: `(확인)` 원문, `(제안)` 이 문서가 정함, `(확인 필요)`, 숫자는 `시작값(추정)`.

---

## 0. 한눈에

```
브라우저(React SPA, Amplify Auth) ─HTTPS→ CloudFront
   /        → S3 rqa-web (OAC)
   /api/*   → Lambda Function URL (AuthType=AWS_IAM + OAC, RESPONSE_STREAM) → FastAPI(LWA)
                 → Runtime(HTTPS + Bearer 액세스 토큰, SSE) · Aurora(Data API) · DynamoDB(읽기)
[1차] 로그인 → 채팅(단계 표시 + 인용 카드) · 결과 CSV 내려받기
[2차] 수집 결과 화면 · 조항 뷰어·개정 비교 · 검토함 · 개정 현황 · 평가 대시보드 · 관리 · 패턴 승인 보기
[3차] 업로드 · 모델 관리(allowlist 검증 포함)
```

---

# 1차 절

## 1. 화면 [1차]

### 1-1. 로그인 (전제 화면)

| 항목 | 내용 |
|---|---|
| 흐름 | 토큰 없음 → Cognito Hosted UI로 이동(OAuth 코드 + PKCE) → 돌아오면 토큰 저장 → `GET /api/auth/me` |
| 상태 | `확인 중` · `로그인 필요`(버튼) · `완료`(이름·`rqa_role` 표시) · `실패`(다시 로그인) |
| 1차 권한 | 액세스 토큰의 `cognito:groups`(그룹 `user`·`reviewer`·`admin`·`dev`, 05 §3.4)로 판정. 그룹이 없으면 `user`. Pre-token Lambda의 `rqa_role` 문자열 claim은 2차(Cedar용) |

### 1-2. 채팅 (+ 인용 카드)

| 영역 | 내용 |
|---|---|
| 입력 | 질문(한·영), 보내기, 중단. 기준 시점은 질의 처리가 질문에서 뽑음(날짜 선택은 3차) |
| 칩 | `meta`의 기준 시점·`version_basis`·기관·문서 종류·초안 포함 여부 |
| 단계 표시 | `stage` 이벤트: 질의 처리 → 라우터(도구 n회) → 조합 → 인용 검증 (✓ / 진행 중 / 건너뜀) |
| 답 | `final`만 그림(토큰 단위 표시 없음). 본문 `[n]`은 버튼 → 누르면 인용 카드로 포커스 |
| 인용 카드 | `[n] {agency} · {title} · {number} · {valid_from} 시행(공포 {published_at}) · 현행/과거판(~{valid_to 전날})` + `"quote"` + 출처 링크. 마우스를 올리면 `clause_ver_id`. 배지: `effective_override` 있으면 "이 조항만 … 시행(부칙)", `version_basis ≠ effective`면 "발행일 기준", `doc_status = draft` "초안", `trust = untrusted` "출처 미확인"(2차에 값이 생김) |
| 확신도 | `confidence` + 텍스트(높음 ≥ 0.8 · 보통 ≥ 0.5 · 낮음, 시작값) + `low_evidence`면 "근거 약함" |
| 찾을 수 없음 | `cannot_answer = true` → "찾을 수 없음" + 사유 문구 + `candidates` 최대 3 |
| 대화 | 같은 탭 안 `session_id` 유지(UUID v4, 하이픈 포함 36자). "새 대화"는 새 UUID |
| 원문 보기 | 카드의 "원문" → `GET /api/clauses?ver=` 결과를 옆 패널에(1차 선택, 시간 없으면 링크만) |

상태와 표시:

| 상태 | 언제 | 화면 |
|---|---|---|
| `idle` | 처음·완료 뒤 | 입력 가능 |
| `sending` | 보낸 직후 ~ 첫 이벤트 | 스피너, "DB 깨우는 중일 수 있어요"(5초 넘으면) |
| `streaming` | `meta`·`stage` 받는 중 | 칩 + 단계 표시, 중단 버튼 |
| `answered` | `final`, `cannot_answer = false` | 답 + 카드 |
| `cannot_answer` | `final`, `cannot_answer = true` | 사유 문구(§1-4) |
| `aborted` | `abort` | "시간·예산 초과로 멈췄어요" + 다시 묻기 |
| `error` | `error` 또는 HTTP 오류 | `retryable`이면 "다시 시도", 아니면 사유 |
| `stopped` | 사용자가 중단 | "중단했어요" |

### 1-3. 결과 CSV 내려받기

| 항목 | 내용 |
|---|---|
| 화면 | 최근 실행 `run_id`·만든 시각·행 수(응답 헤더에서) + "결과 CSV 내려받기" 버튼. 실행 고르기(`run_id` 입력)는 선택 |
| 동작 | 버튼 → fetch 래퍼로 `GET /api/collect/results.csv`(토큰 헤더 필요해서 `<a href>` 직접 링크 불가) → Blob → 파일 저장 |
| 파일 이름 | `Content-Disposition`의 `collect_results_{run_id}.csv` |
| 상태 | `대기` · `만드는 중` · `완료` · `실패(사유)` · `실행 없음`(204) |

### 1-4. 사유 문구 (`cannot_answer_reason`)

| 값 | 문구(제안) |
|---|---|
| `no_evidence` | 수집한 문서에서 근거를 찾지 못했어요. |
| `version_not_found` | 그 시점에 유효한 판을 갖고 있지 않아요. 가장 가까운 앞 판을 확인해 보세요. |
| `out_of_scope` | 규제 문서 범위 밖 질문이에요. |
| `budget_exceeded` | 시간·호출 한도 안에서 근거를 다 모으지 못했어요. |
| `guardrail` | 답변 검사에 걸려 보여 드릴 수 없어요.(2차) |

## 2. API 목록 [1차]

공통: 경로는 모두 `/api/...`(CloudFront가 접두를 떼지 않음). 인증은 헤더 `X-Auth-Token: <Cognito 액세스 토큰>`. 오류 본문은 `{"error": {"code", "message"}}`(제안).

| 메서드 | 경로 | 요청 | 응답 | 권한 | 단계 |
|---|---|---|---|---|---|
| GET | `/api/health` | — | `{"ok": true, "version"}` | 없음(제안: 배포 확인용) | 1차 |
| GET | `/api/auth/me` | — | `{"sub", "username", "groups": ["user"], "rqa_role": "user"}` (`rqa_role` = 그룹 중 가장 높은 것: admin > dev > reviewer > user, 제안) | 로그인 | 1차 |
| POST | `/api/chat` | `{"question", "session_id", "as_of"?, "kb"?}` | SSE(§3) | user+ | 1차 |
| POST | `/api/chat/{session_id}/stop` | `{}` | `{"stopped": true}` → `StopRuntimeSession`(Bearer) | user+(본인 세션, 제안: 세션↔`sub` 확인은 2차) | 1차 |
| GET | `/api/clauses?ver=…` | `ver` = `clause_ver_id`(URL 인코딩) | `meta.clause` 한 행(`text`, `text_html`, 표시 칸) | user+ | 1차(선택) |
| GET | `/api/collect/results.csv?run_id=` | `run_id` 없으면 최근 실행 | `text/csv; charset=utf-8`(BOM), `Content-Disposition`, `X-Run-Id`, `X-Row-Count` / 실행 없음 204 | user+ | 1차 |

- 조항 ID는 `/`·`@`·한글이 들어가 경로 변수 대신 쿼리 문자열로 받는다(확인).
- `kb = compare`는 1차에 받지 않는다(`400 INVALID`).
- CSV는 `rqa_common.collect_result`(06 §10)로 만든다 — 레지스트리 GSI2(`res_run_id`) Query 1번. 새 Lambda·역할 없음.

## 3. SSE 처리 [1차] (웹-R5·R6)

### 3-1. 서버 (`web/api/app/services/sse.py`, `runtime.py`)

| # | 동작 |
|---|---|
| 1 | 요청 검증(Pydantic, `session_id` UUID 33자 이상) → `query_id` 생성 |
| 2 | **첫 바이트 즉시**: `: ping\n\n`(주석). `meta`는 Runtime이 질의 처리 뒤 1번 보낸다(09 §6 — 04 계약의 `meta` 1번을 지키면서 30초 첫 바이트 제한을 피함, 제안) |
| 3 | `httpx` 스트림으로 Runtime 호출(09 §6): `Authorization: Bearer <같은 액세스 토큰>`, `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id` |
| 4 | Runtime 이벤트를 그대로 중계(`meta`·`stage`·`final`·`abort`·`error`) |
| 5 | 이벤트 사이 10~15초 동안 아무것도 없으면 `: ping\n\n` |
| 6 | Runtime 연결 실패·4xx·5xx → `event: error {code, retryable}`(§3-3) 후 닫기 |
| 7 | 자동 재시도 없음(같은 요청이 두 번 돌지 않게) |

- 응답 헤더: `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`. 압축 끔.
- Lambda Web Adapter `AWS_LWA_INVOKE_MODE=response_stream`, 포트 8080.

### 3-2. 클라이언트 (`web/spa/src/api/sse.ts`)

- `fetch` + `ReadableStream`(EventSource는 헤더를 못 붙여 안 씀).
- 줄 단위 파서: `event:`/`data:` 모아 빈 줄에서 이벤트 1개. `:`로 시작하는 줄은 무시.
- `final`·`abort`·`error` 중 하나를 받으면 끝. 스트림이 그 전에 끊기면 `error{code: STREAM_CLOSED, retryable: true}`로 처리.
- `AbortController`로 화면 중단 + `POST /stop` 같이 호출.

### 3-3. 오류 코드 (SSE `error`, 제안)

| code | 언제 | retryable |
|---|---|---|
| `UNAUTHORIZED` | 토큰 검증 실패(이 경우는 SSE 전에 HTTP 401) | — |
| `RUNTIME_UNAVAILABLE` | Runtime 연결 실패·5xx | true |
| `RUNTIME_REJECTED` | Runtime 401·403(인바운드 설정 문제) | false |
| `THROTTLED` | 429 | true |
| `STREAM_CLOSED` | 클라이언트에서 끝 이벤트 전에 끊김 | true |
| `INTERNAL` | 그 밖 | false |
| Runtime이 보낸 `error` | 09 §2-4 코드 그대로 | 값 그대로 |

## 4. 인증 흐름 [1차] (권한-R1, 에이전트-R13)

| 단계 | 내용 |
|---|---|
| 로그인 | Cognito User Pool(`rqa-users`) Hosted UI, OAuth 코드 + PKCE, 앱 클라이언트 `rqa-spa`(시크릿 없음) |
| 토큰 | Amplify Auth가 보관·갱신(기본 localStorage — 보안 메모 §7) |
| API 호출 | `X-Auth-Token: <액세스 토큰>`(OAC가 `Authorization`을 SigV4로 덮어쓰기 때문), POST·PUT은 `x-amz-content-sha256: <본문 SHA-256 hex>` |
| FastAPI 검증 | JWKS(캐시) 서명 · 만료 · `token_use = access` · `client_id` = SPA 클라이언트(`rqa-spa`) · 역할은 1차 `cognito:groups`, 2차 `rqa_role`. `aud`로 검증하지 않음(액세스 토큰에 없음) |
| Runtime | 같은 액세스 토큰을 `Authorization: Bearer`로. `rqa-web-api`에는 `InvokeAgentRuntime` 권한 없음 |
| 401 | fetch 래퍼가 토큰 갱신 → 본문 해시 다시 계산 → 1회 재시도 |
| 동률 확인 | 1차부터 Cognito + Runtime JWT 인바운드로 가는 것 자체(브리프 3절) |

## 5. CloudFront·Function URL 설정 요약 [1차] (웹-R6, CDK 정본 05)

| 대상 | 설정 |
|---|---|
| CloudFront `/api/*` | `CachingDisabled` · 오리진 요청 정책 `AllViewerExceptHostHeader`(12/7 필요 여부 확인) · 허용 메서드 전체 · OAC 서명 always |
| CloudFront 기본(S3) | OAC, SPA 폴백은 CloudFront Function(viewer-request): 확장자 없는 경로 → `/index.html`. 사용자 지정 오류 응답(403·404 → index.html)은 쓰지 않음(API 403이 200으로 바뀜) |
| 응답 헤더 정책 | CSP `default-src 'self'; connect-src 'self' https://<cognito-domain>; frame-ancestors 'none'`, HSTS, nosniff |
| Function URL | `AuthType=AWS_IAM`, `InvokeMode=RESPONSE_STREAM`, 리소스 정책에 `lambda:InvokeFunctionUrl` + `lambda:InvokeFunction` 둘 다(주체 `cloudfront.amazonaws.com`, `aws:SourceArn` = 배포 ARN) |
| Lambda `rqa-web-api` | 컨테이너(ARM64, LWA), 제한 시간 120초, 예약 동시성 10, 역할 최소 권한(Aurora `rqa/aurora-app` 읽기, DynamoDB 레지스트리 읽기, SSM 읽기) |
| 스트리밍 | 첫 바이트 즉시 + 10~15초 ping → 오리진 응답 시간 제한(30초, 첫 바이트·패킷 사이 기준)을 늘리지 않음 |
| WAF | 쓰지 않음(소수 팀원·전부 Cognito). 비용 폭주는 Budgets |
| 배포 | SPA: `npm run build` → `aws s3 sync --delete` → `/index.html`만 무효화(나머지 해시 파일명). 백엔드: CDK 이미지 자산 |

## 6. 프론트 기술 구성과 폴더 [1차]

| 항목 | 선택 |
|---|---|
| 빌드 | Vite |
| UI | React + TypeScript |
| 서버 상태 | TanStack Query(채팅 스트림은 제외, 직접 관리) |
| 라우터 | React Router |
| 인증 | Amplify Auth(추천) |
| 서명 헤더 | `api/client.ts` fetch 래퍼(토큰·본문 해시·401 재시도) |
| 렌더링 | 마크다운(HTML 끔) + DOMPurify(표만) |
| 타입 | `contracts/*.schema.json` → `json-schema-to-typescript`로 `src/types/`(제안) |

```
web/
├─ api/                         # FastAPI (원문 구성 그대로)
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

## 7. 접근성·보안 메모 [1차]

| 구분 | 규칙 |
|---|---|
| 답변 영역 | `aria-live="polite"`, `final`에서만 알림(stage는 안 읽음) |
| `[n]` | 버튼, 누르면 해당 카드로 포커스 이동 + 강조 |
| 색 | 확신도 색 태그에 텍스트(높음·보통·낮음) 같이 |
| 키보드 | 보내기(Enter)·중단(Esc, 제안)·카드 이동 Tab |
| 표 HTML | DOMPurify: `table/thead/tbody/tr/th/td/br` + `colspan`·`rowspan`만 |
| 답변 마크다운 | 렌더러 HTML 끔, `dangerouslySetInnerHTML` 안 씀 |
| 원문 링크 | `rel="noopener noreferrer"`, `target="_blank"` |
| 토큰 | localStorage에 있으므로 XSS 방어(위 세 줄 + CSP)가 곧 토큰 보호 |
| 시험 | promptfoo 세트에 HTML·스크립트를 심은 가짜 조항(11) |
| AI-DLC | 이 표를 화면 명세(steering)에 한 줄씩 넣는다 |

## 1차 구현 순서 (PR 단위)

| PR | 내용 | 의존 |
|---|---|---|
| W1 | FastAPI 골격(`/api/health`, prefix, docs 경로) + Dockerfile(LWA) + 배포 → OAC POST·SSE 왕복 검증(웹-R3: `x-amz-content-sha256`, 리소스 정책 2개, ping) | 05 |
| W2 | `auth.py` 토큰 검증 + `require_role()`(1차 `cognito:groups`) + `/api/auth/me` + 테스트(가짜 JWKS) | W1 |
| W3 | `runtime.py`·`sse.py` + `/api/chat`·`/stop` + 가짜 Runtime 스트림 테스트 | 09 §6 |
| W4 | `/api/collect/results.csv` | 06 C9 |
| W5 | `/api/clauses?ver=`(선택) | 07 |
| W6 | SPA 골격: Amplify 로그인, fetch 래퍼, SSE 파서 + vitest | W2 |
| W7 | 채팅 화면(단계·답·인용 카드·찾을 수 없음·중단) | W3, W6 |
| W8 | CSV 내려받기 화면 | W4, W6 |

## 1차 끝났다는 증거 (수용 기준)

- [ ] `curl`로 CloudFront 경유 POST 1회가 403 없이 SSE를 받고, 첫 바이트(`: ping`)가 1초 안, `meta`·첫 `stage`가 5초 안에 온다(S0·S8).
- [ ] Function URL을 직접 부르면 거부된다.
- [ ] 브라우저에서 질문 1개 → 단계 표시 → 답 + 인용 카드, `[n]`을 누르면 카드로 포커스가 간다(S8).
- [ ] 결과 CSV가 엑셀에서 한글 깨짐 없이 열리고 18칸이다.
- [ ] 401 뒤 토큰 갱신·1회 재시도가 된다(테스트).
- [ ] 중단 버튼이 `StopRuntimeSession`을 부르고 화면이 `stopped`가 된다.
- [ ] `/api/docs`가 뜬다(웹이 막혀도 API로 시연 가능, 위험 표).

---

# 2차 절

## 8. 2차 화면 [2차]

| 화면 | 주요 기능 | 권한 | 호출 API |
|---|---|---|---|
| 수집 결과 | 행마다 제정일·시행일·개정일, 근거(`date_basis`·읽은 글), 확인 필요 사유. 행 펼치면 판 이력(날짜·근거·사유 요약). 기관·상태·확인 필요 필터, CSV 내려받기. `confidence < 0.8` 노란 표시(웹-R7) | user+ | `GET /api/collect/results`, `…/results.csv` |
| 문서·조항 뷰어 | 원문, 판 칩(`version_id`·`version_label`, 현행·과거판), 판 사이 단어 단위 DIFF(`[-삭제]`·`[+추가]` 기호 + 색) + 실질·편집 배지, 출처 링크. "현행"은 `valid_to = 99991231`이고 `final`일 때만 | user+ | `GET /api/documents`, `/api/clauses?key=&as_of=`, `?ver=`, `/api/clauses/diff?key=&from=&to=` |
| 검토함 | 검토 항목 11종, 승인·반려·메모(결정 기록만), TBox·topics는 PR 링크, 재처리·무효화 매니페스트 JSON 내려받기(실행은 사람이 CLI), 키보드만으로 승인·반려 | reviewer, admin | `GET /api/reviews`, `POST /api/reviews/{id}/decision` |
| 개정 현황 | 최근 수집·개정, 출처별 상태(성공·실패·구조 변경) | user+ | `GET /api/revisions` |
| 평가 대시보드 | 실행 목록, 유형별 점수, 실패 문항 trace, 두 실행 비교, 프롬프트·parser 버전 | user+(읽기) | `GET /api/eval/runs`, `/runs/{id}`, `/compare?a=&b=` |
| 관리 | 노드별 모델·제공자(SSM), 수집 대상 보기(읽기만), 사용자 역할 보기(변경은 Cognito 콘솔) | admin | `GET·PUT /api/admin/models[/{node}]`, `GET /api/admin/sources` |
| 패턴 승인 보기 (제안) | 출처별 `date_rules` 초안·승인 상태·추출률. 승인은 PR 링크 기록(웹은 Git에 쓰지 않음) | reviewer, admin | `GET /api/admin/sources` 확장 |

## 9. 2차 API [2차]

| 메서드 | 경로 | 설명 | 데이터 원천 | 권한 |
|---|---|---|---|---|
| GET | `/api/documents` | 문서·버전 목록(기관 필터) | `meta`, 레지스트리 | user+ |
| GET | `/api/clauses?key=&as_of=` | `clause_key`로 `as_of` 유효 판(없으면 오늘) | `meta.clause` | user+ |
| GET | `/api/clauses/diff?key=&from=&to=` | 단어 단위 DIFF + `change_class`·`summary`·`evidence`·`match_method`·`confidence` | `meta.clause`, `meta.clause_change` | user+ |
| GET | `/api/revisions` | 최근 수집·개정, 출처별 상태 | 레지스트리 | user+ |
| GET | `/api/reviews?kind=` | 검토 대기 목록. kind 11종: OCR 신뢰도·형식 변경 판·표 행열 불일치·시행일 해석 실패·Guardrails 탐지·TBox 위반·ABOUT 탈락·수집일 기준 판·파싱 미달 + 영향도(`impact`)·개정(`revision`). 필드 `target{doc_id, version_id, clause_ver_id}, reason, evidence, run_id, source_url` | `review.item` | reviewer+ |
| POST | `/api/reviews/{id}/decision` | 결정 기록만(승인·반려·메모, PR 링크). kg·레지스트리에 직접 쓰지 않음 | `review`(쓰기) | reviewer+ |
| GET | `/api/eval/runs` | 실행 목록·유형별 점수·비용 | `app.eval_run` | user+ |
| GET | `/api/eval/runs/{id}` | 문항별 결과·trace 링크 | `app.eval_item` | user+ |
| GET | `/api/eval/compare?a=&b=` | 두 실행 문항별 차이 | `app.eval_item` | user+ |
| GET·PUT | `/api/admin/models[/{node}]` | 노드별 모델 보기·바꾸기 | SSM `/rqa/models/*` | admin |
| GET | `/api/admin/sources` | 배포된 `sources.yaml` + 레지스트리 상태·신선도(켜고 끄기는 Git PR) | 번들, 레지스트리 | admin |
| GET | `/api/collect/results?agency=&status=&check=&run_id=` | 결과 행 목록 + 판 이력 | 레지스트리, `meta.clause_change` | user+ |

- 2차 역할: Pre-token Lambda가 `rqa_role` 문자열 claim을 넣음(12/8에 `cognito:groups`로 Cedar 비교가 되면 생략). FastAPI `require_role()`은 1차부터 있고 2차에 claim만 바꿈.
- `POST /api/chat`의 `kb = compare` 허용(dev·admin·기계 클라이언트, Cedar P5와 같게).
- 재처리·무효화 매니페스트는 SPA가 JSON 파일로 만들어 주기만 → API 없음 → 웹 역할에 `states:StartExecution` 불필요(확인).
- DB 계정 `rqa/aurora-app`: `meta`·`kg`·`app` 읽기 + `review` 쓰기만.

## 10. 2차 운영 메모 [2차]

| 항목 | 내용 |
|---|---|
| 자동화 | main 머지 때 GitHub Actions(OIDC `rqa-cd-github`)가 SPA 빌드·업로드·무효화, 백엔드 이미지(arm64 runner) |
| 지표 | 질문 수(FastAPI 커스텀 지표), API 오류 알람 `Errors > 0`(5분) |
| 단계 표시 버퍼링 | 첫 `stage`까지 5초 넘으면 응답 스트리밍·압축 설정 확인, 안 되면 진행 표시 빼고 `final`만(대응표 S8) |

## 2차 구현 순서 (PR 단위)

| PR | 내용 |
|---|---|
| W9 | `rqa_role` claim 전환 + 라우트 가드(그룹별 화면) |
| W10 | 수집 결과 화면 + `/api/collect/results` |
| W11 | 조항 뷰어·DIFF |
| W12 | 검토함(키보드 조작, 매니페스트 JSON 만들기) |
| W13 | 평가 대시보드 |
| W14 | 관리(모델 보기·바꾸기, 수집 대상 보기, 패턴 승인 보기) |
| W15 | 개정 현황 |

## 2차 끝났다는 증거 (수용 기준)

- [ ] reviewer가 아닌 사용자는 검토함 API가 403이다.
- [ ] 수집 결과 화면 필터 결과와 CSV 행이 같다.
- [ ] 조항 DIFF가 `[-]`·`[+]` 기호와 색을 같이 쓰고, "현행" 칩이 규칙대로만 붙는다.
- [ ] 검토 결정이 `review`에만 기록되고 kg·레지스트리는 그대로다.
- [ ] 모델을 관리 화면에서 바꾸면 30초 안에 Runtime 로그의 `model_cfg`가 바뀐다.

## 3차 (이름만)

기준 시점 날짜 선택 · 모델 allowlist 검증(`models_allowlist.yaml`) · 업로드 presigned API(`POST /api/uploads`, GuardDuty for S3) · 수집 후보 승인(`PUT /api/admin/source-candidates/{id}`) · 검토함 버튼 실행(`states:StartExecution` 한정).
