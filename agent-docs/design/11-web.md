# 11 웹

> 화면과 API, SSE 중계, 인증 흐름, CloudFront·Function URL 설정, 프런트 구성, 접근성·보안, 2차 화면 8개와 API, 3차 확장을 정한다.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 1차 화면(로그인·채팅·결과 CSV)과 상태·오류·고정 문구 · 웹 API 목록(경로·메서드·권한·요청 검증) · SSE 중계와 클라이언트 처리 · 웹 계층 오류를 옮기는 곳 · 인증 흐름·헤더·역할 판정·토큰 보관 · CloudFront·Function URL 설정 요약 · SPA 설정 주입·로컬 인증 · 프런트 기술·폴더·Node 기준 · 접근성·보안 규칙 · 2차 화면 8개와 API · 3차 R13~R15·R19 · 구현 조각 WB-01~WB-15 · 테스트 포인트 | SSE·API 스키마 본문과 오류 코드 8종·웹 계층 오류 → 8종 표(→ `05-contracts.md`) · CDK `RqaWeb`·IAM·Cognito 리소스·커스텀 리소스 본문(→ `13-infra-security-ops.md`) · 에이전트 이벤트를 만드는 쪽과 경우별 순서(→ `09-retrieval-agent.md`) · 결과 CSV 칸과 만드는 규칙(→ `06-collect-dates.md`) · 조항·판·검토 테이블 칸(→ `04-data-model.md`) · 작업 단위 카드 전체(→ `14-delivery-plan.md`) · 테스트 층 전체(→ `15-test-strategy.md`) |

근거: 받은 10 §0~§9·3차 · 받은 12 #10·#12 · 받은 13 §1·§4 · 받은 14 §1(R13~R15) · 받은 04 §6 · 받은 05 §3.4·§3.6·§5.1 · 받은 09 §2-4·§5·§6 · 받은 06 §10 · 받은 11 §8·§9·§14 · 받은 P07 · 받은 P10(Q15·Q19) · 받은 판단 A2·B5·B18 · 받은 `_brief.md` §3 · `AGENTS.md` 2.1 · `10-graphrag-review.md` GR-29·GR-33·GR-37 · D-015 · D-016 · D-018 · D-019

## 0. 한눈에

```text
브라우저(React SPA, Amplify Auth v6, 토큰은 sessionStorage) ─HTTPS→ CloudFront
   /            → S3 rqa-web-{account} (OAC) + SPA 폴백 CloudFront Function
   /config.json → 배포 때 만든 SPA 설정(region · userPoolId · clientId · cognitoDomain)
   /api/*       → Lambda Function URL (AuthType=AWS_IAM + OAC, RESPONSE_STREAM) → FastAPI(LWA, 포트 8080)
                    → AgentCore Runtime(HTTPS + Bearer 액세스 토큰, SSE)
                    → Aurora(Data API) · DynamoDB 레지스트리(읽기)
[1차] P07  로그인 → 채팅(단계 표시 + 인용 카드 + 원문 패널) · 결과 CSV 내려받기
[2차] Q15  조항 뷰어·개정 비교 · 검토함 · 평가 대시보드 · 수집 결과 · 개정 현황 · 관리(보기만)
[2차] Q19  패턴 승인 보기(패치 글·링크·결정 기록)
[3차] R13~R15 · R19  업로드 · 모델 관리(허용 목록 검증) · 날짜 선택·비교 보기 · 검토함 버튼 실행
```

| 항목 | 값 |
| --- | --- |
| 구성 | CloudFront 하나 뒤에 S3 SPA와 FastAPI(Lambda Function URL, 응답 스트리밍). 로그인은 Cognito Hosted UI |
| 1차 화면 | 2개(채팅 + 인용 카드 · 결과 CSV 내려받기) + 로그인 전제 화면 |
| 1차 API | 6개 — `/api/health` · `/api/auth/me` · `/api/chat` · `/api/chat/{session_id}/stop` · `/api/clauses?ver=` · `/api/collect/results.csv` |
| 답 표시 | `final` 이벤트 1번에만 그린다. 토큰 단위 표시 없음 |
| 인증 | SPA가 `X-Auth-Token`(Cognito 액세스 토큰)을 보내고 FastAPI가 검증한 뒤 같은 토큰을 Runtime에 Bearer로 넘긴다. 역할은 `require_role()` 한 곳(`rqa_role` claim이 있으면 그것, 없으면 `cognito:groups`) |
| 재검토 확정 | 토큰은 `sessionStorage`, access·id 30분·refresh 8시간(D-064) · SSE `error.code`는 8종만 쓰고 웹 계층 오류는 `05-contracts.md` 7.3절 표로 옮김(D-054) · Runtime 세션 헤더 값 = `sha256(sub + ":" + session_id)` hex(D-065) |
| 안 쓰는 것 | WAF · 커스텀 도메인 · 토큰 단위 스트리밍 · `EventSource` · `dangerouslySetInnerHTML` · `localStorage` 토큰. AWS 호출·배포는 사람이 로컬에서(에이전트는 `cdk synth`까지) |

## 1. 구성 요소와 이름 [1차] P07

받은 10 §0 · 받은 05 §3.6. 리소스 본문은 `13-infra-security-ops.md` 3.4·3.6절.

| 요소 | 이름 | 내용 |
| --- | --- | --- |
| S3 SPA 버킷 | `rqa-web-{account}` | OAC만 GetObject, TLS 강제 |
| FastAPI Lambda | `rqa-web-api` | 컨테이너(arm64, LWA), 제한 시간 120초, 예약 동시성 `web_reserved_concurrency`(기본 10) |
| Function URL | — | `AuthType=AWS_IAM`, `InvokeMode=RESPONSE_STREAM` |
| CloudFront | — | 기본 동작 S3, `/api/*`는 Function URL |
| Cognito | User Pool `rqa-users` · 앱 클라이언트 `rqa-spa`(시크릿 없음) | 그룹 `user` · `reviewer` · `admin` · `dev`. 리소스는 유지 스택 `RqaData`가 만든다. 그래서 `make pause`·`make down` 뒤에도 사용자·`sub`가 그대로다(D-100) |
| 스택 | `RqaWeb` | 받는 값 `runtime_arn`(`RqaAgent`) · `user_pool_id` · `spa_client_id` · `cognito_domain` · `spa_client_config_hash`(`RqaData`, props로) |
| Cognito 콜백 | 커스텀 리소스 `CognitoCallback` | `RqaData`의 클라이언트는 `http://localhost:5173/`만 두고, `RqaWeb`의 커스텀 리소스가 `UpdateUserPoolClient`(전체 속성 재전송)로 `https://{CloudFront 도메인}/`을 콜백·로그아웃 URL에 더한다. 폴백은 context `web_origin` 2회 통과(D-096) |
| SPA 설정 | `/config.json` | `BucketDeployment`의 `Source.jsonData`가 배포 때 만든다: `region` · `userPoolId` · `clientId` · `cognitoDomain`. 리포에는 가짜 값의 `web/spa/config.example.json`만 둔다(D-096) |
| 경로 접두 | `/api/...` | CloudFront가 접두를 떼지 않는다 |
| 문서 경로 | `docs_url="/api/docs"` · `openapi_url="/api/openapi.json"` | 웹 화면이 막혀도 API만으로 확인할 수 있게 둔다 |

## 2. 1차 화면 [1차] P07

받은 10 §1.

### 2.1 로그인(전제 화면)

| 항목 | 내용 |
| --- | --- |
| 시작 | SPA가 `/config.json`을 읽어 Amplify를 설정한다. 못 읽으면 "설정을 읽지 못했어요" 화면에서 멈춘다 |
| 흐름 | 토큰 없음 → Cognito Hosted UI로 이동(OAuth 코드 + PKCE) → 사이트 루트(`/`)로 돌아오면 토큰 저장 → `GET /api/auth/me` |
| 상태 | `확인 중` · `로그인 필요`(버튼) · `완료`(이름·`rqa_role` 표시) · `실패`(다시 로그인) |
| 토큰 보관 | `sessionStorage`(탭 단위). 새 탭은 Hosted UI를 한 번 거친다 |
| 권한 | `require_role()`이 판정한다(5절). 그룹이 없으면 `user` |

### 2.2 채팅과 인용 카드

| 영역 | 내용 |
| --- | --- |
| 입력 | 질문(한·영, 1~2,000자) · 보내기 · 중단. 기준 시점은 질의 처리가 질문에서 뽑는다(날짜 선택은 3차 R15) |
| 칩 | `meta`의 기준 시점(`as_of`) · `version_basis` · 기관 · 문서 종류 · 초안 포함 여부(`filters`). `as_of_source = default`면 "오늘 기준" |
| 단계 표시 | `stage` 이벤트: 질의 처리 → 라우터(도구 n회) → 조합 → 인용 검증, 각각 ✓ / 진행 중 / 건너뜀. 노드별 마지막 상태만 그린다(재조합 때 같은 노드가 다시 온다). `evaluate` 노드는 2차 Q12. 모르는 `node` 값·이벤트 타입은 무시한다(D-074) |
| 답 | `final`만 그린다. 본문의 `[n]`(추출식 `\[(\d{1,2})\]`)은 `final.citations[].n`에 있으면 버튼(누르면 해당 카드로 포커스), 없으면 글자 그대로 둔다(D-065) |
| 인용 카드 | `[n] {agency} · {title} · {number} · {valid_from} 시행(공포 {published_at}) · 현행/과거판(~{끝 날짜})` + `"quote"` + 출처 링크. 마우스를 올리면 `clause_ver_id` |
| 카드 배지 | `effective_override` 있음 → "이 조항만 … 시행(부칙)" · `version_basis ≠ effective` → "발행일 기준" · `doc_status = draft` → "초안" · `trust = untrusted` → "출처 미확인"(값은 2차부터 생김) |
| 확신도 | `confidence`와 글자(높음 ≥ 0.8 · 보통 ≥ 0.5 · 낮음) + `low_evidence`면 "근거 약함". `confidence = null`이면 태그를 숨긴다 |
| 찾을 수 없음 | `cannot_answer = true` → "찾을 수 없음" + 사유 문구(2.5절) + `candidates` 최대 3 |
| 대화 | 같은 탭 안에서 `session_id` 유지(UUID v4, 하이픈 포함 36자). "새 대화"는 새 UUID |
| 원문 보기 | 카드의 "원문" → `GET /api/clauses?ver=` 결과를 옆 패널에 그린다. `text`를 먼저 쓰고, 표가 있는 조항만 `text_html`을 DOMPurify(8절 허용 목록)로 그린다 |
| 고정 문구 | 입력 아래에 항상 보인다(2.6절) |

카드 칸은 `final.citations[]`에서 아래처럼 만든다(`05-contracts.md` 5.3절).

| 카드 칸 | 만드는 법 |
| --- | --- |
| `title` · `number` | `section_path[0]` · `section_path[-1]`. `section_path`가 없으면 `clause_key`를 한 줄로 |
| 현행·과거판 | `valid_to == "9999-12-31"`이고 `doc_status = final`이면 "현행". 아니면 "과거판", 끝 날짜는 `valid_to − 1일`(D-055). 폐지된 문서의 판은 `doc_status = final`이고 `valid_to = 폐지일`이라 "과거판"으로 그린다. 폐지 안내는 `notices[]`(D-099) |
| 시작일 | `valid_from == "1000-01-01"`이면 "시작일 모름"(D-043) |
| 출처 링크 | `citations[].source_url`만 링크로 만든다. 스킴이 `https`가 아니면 글자로 둔다 |
| 확신도 문턱 | 0.8 · 0.5는 시작값(`web.confidence_high` · `web.confidence_mid`). SPA는 `src/constants.ts` 한 곳에 같은 값을 둔다 |

- 이벤트 순서는 `: ping` → `stage`(`query`, `start`) → `meta` → `stage`… → 끝 이벤트(`final` · `abort` · `error`)다. 경우별 순서는 `09-retrieval-agent.md` 6절.

### 2.3 채팅 상태

| 상태 | 언제 | 화면 |
| --- | --- | --- |
| `idle` | 처음·완료 뒤 | 입력 가능 |
| `sending` | 보낸 직후 ~ 첫 이벤트 | 스피너. 5초가 넘으면 "DB 깨우는 중일 수 있어요" |
| `streaming` | `meta`·`stage` 받는 중 | 칩 + 단계 표시 + 중단 버튼 |
| `answered` | `final`, `cannot_answer = false` | 답 + 카드 |
| `cannot_answer` | `final`, `cannot_answer = true` | 사유 문구 |
| `aborted` | `abort` | "시간·예산 초과로 멈췄어요" + 다시 묻기 |
| `error` | `error` 또는 HTTP 오류 또는 끝 이벤트 전 끊김 | `retryable`이면 "다시 시도", 아니면 사유. 응답 헤더 `X-Query-Id` 값을 작게 보여준다(문의·로그 추적용) |
| `stopped` | 사용자가 중단 | "중단했어요" |

### 2.4 결과 CSV 내려받기

| 항목 | 내용 |
| --- | --- |
| 화면 | 최근 실행의 `run_id` · 만든 시각 · 행 수(응답 헤더 `X-Run-Id`·`X-Row-Count`에서) + "결과 CSV 내려받기" 버튼. 실행 고르기 UI는 1차에 두지 않는다(쿼리 `?run_id=`는 API에 있다) |
| 동작 | 버튼 → fetch 래퍼로 `GET /api/collect/results.csv` → Blob → 파일 저장. 토큰 헤더가 필요해 `<a href>` 직접 링크는 못 쓴다 |
| 파일 이름 | `Content-Disposition`의 `collect_results_{run_id}.csv` |
| 상태 | `대기` · `만드는 중` · `완료` · `실패(사유)` · `실행 없음`(204) |
| 내용 | 18칸 · UTF-8 BOM · CRLF · 17·18칸(`ref_enfc`·`diff_vs_ref`)은 항상 빈 값. 만드는 규칙은 `05-contracts.md` 4절 · `06-collect-dates.md` |

### 2.5 사유 문구(`cannot_answer_reason`)

받은 10 §1-4 · 받은 09 §5. 문구는 SPA의 문구 파일 한 곳(`src/messages.ts`)에 둔다.

| 값 | 문구 |
| --- | --- |
| `no_evidence` | 수집한 문서에서 근거를 찾지 못했어요. |
| `version_not_found` | 그 시점에 유효한 판을 갖고 있지 않아요. 가장 가까운 앞 판을 확인해 보세요. |
| `out_of_scope` | 규제 문서 범위 밖 질문이에요. |
| `budget_exceeded` | 시간·호출 한도 안에서 근거를 다 모으지 못했어요. |
| `guardrail` | 답변 검사에 걸려 보여 드릴 수 없어요.(2차 Q14부터) |
| 모르는 값 | 근거를 찾지 못했어요.(`no_evidence`와 같게 그린다, D-074) |

### 2.6 화면 고정 문구

D-096. 채팅 화면 입력 아래와 결과 CSV 화면 아래에 항상 보인다. 답 영역(`aria-live`) 밖에 둔다.

| 문구 | 값의 출처 |
| --- | --- |
| "수집한 규제 문서를 근거로 한 참고 정보이며 법률 자문이 아닙니다. 원문과 시행일은 출처에서 확인하세요." | 고정 |
| "수집 기준일: {YYYY-MM-DD}" | `GET /api/auth/me`의 선택 칸 `collected_at`. null이면 "수집 기준일: 확인되지 않음" |

- `collected_at` = 가장 최근에 끝난 적재 실행(레지스트리 `RUN` / `LATEST_INGEST`)이 실은 수집 실행(`manifest_run_id`, `LATEST_INGEST`의 덧붙임 칸 — D-102)의 `finished_at`을 Asia/Seoul 날짜로 바꾼 값. 읽기는 GetItem 2번(`LATEST_INGEST` → 그 수집 실행의 `RUN`)이고 Lambda 안에서 60초 캐시한다. 읽지 못하면 null(로그인은 막지 않는다).

## 3. 1차 웹 API [1차] P07

받은 10 §2 · 받은 04 §6. **정본은 `05-contracts.md` 9.1절이며 같아야 한다.** 공통: 헤더 `X-Auth-Token: <Cognito 액세스 토큰>`. HTTP 오류 본문은 `{"error": {"code", "message", "detail"?}}`이고 도구 봉투와 다른 모양이다. `code`는 오류 코드 8종만 쓴다(`05-contracts.md` 7.2·7.3절).

| 메서드 | 경로 | 요청 | 응답 | 권한 |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | — | `{"ok": true, "version"}`. `version`은 `RQA_GIT_SHA`. DB·AWS를 부르지 않는다 | 없음(배포 확인용) |
| GET | `/api/auth/me` | — | `{"sub", "username", "groups": ["user"], "rqa_role": "user", "collected_at"?}` | 로그인 |
| POST | `/api/chat` | `{"question", "session_id", "as_of"?, "kb"?}` | SSE(4절) + 응답 헤더 `X-Query-Id` | user+ |
| POST | `/api/chat/{session_id}/stop` | `{}` | `{"stopped": true}`(멱등) → `StopRuntimeSession`(Bearer) | user+(본인 세션만, 아래) |
| GET | `/api/clauses?ver=` | `ver` = `clause_ver_id`(URL 인코딩) | `get_clause` 출력의 `clause{}` 객체 그대로(`05-contracts.md` 8.2절). 없으면 404 `NOT_FOUND` | user+ |
| GET | `/api/collect/results.csv?run_id=` | `run_id`가 없으면 최근 실행 | `text/csv; charset=utf-8`(BOM) · `Content-Disposition` · `X-Run-Id` · `X-Row-Count` / 실행 없음 204 | user+ |

요청 검증(위반은 HTTP 400 `INVALID`, `detail`에 칸 이름):

| 칸 | 규칙 |
| --- | --- |
| `question` | 앞뒤 공백을 뗀 뒤 1~2,000자 |
| `session_id` | UUID 정규식(대소문자 무시, 하이픈 포함 36자). 경로의 `{session_id}`도 같다 |
| `as_of` | `YYYY-MM-DD`이고 실제 날짜. 미래 날짜는 받는다 |
| `kb` | `main`만. `compare`는 R07 전까지 `400 INVALID`(D-059) |
| `ver` | 빈 값이면 `INVALID`. 클라이언트는 `encodeURIComponent`, 서버는 디코드 1회 · 512자 이하 · `rqa_common.ids`의 `clause_ver_id` 검증(`05-contracts.md` 9.1절, D-095). 틀리면 `400 INVALID`, 없는 ID는 `404 NOT_FOUND`. 1차는 `?ver=`만 받는다. `?key=&as_of=`는 2차 Q15(D-063) |

- 처리 순서: 토큰 검증(실패면 HTTP 401) → `query_id` 생성 → 본문 검증(실패면 400) → 스트림 시작 + ping → Runtime 연결. `/api/chat`의 모든 응답(400·SSE)에 `X-Query-Id`를 싣는다(D-026).
- `/stop` 소유 확인(D-065): FastAPI는 Runtime 세션 헤더 값을 `sha256(sub + ":" + session_id)` hex(64자)로 만든다. `/api/chat`과 `/stop`이 같은 함수(`runtime.session_header()`)를 쓰므로 남의 `session_id`를 알아도 그 세션에 닿지 않는다. 본문의 `session_id`(Memory 세션 ID)는 그대로 넘긴다. 세션이 끝났거나 없어도 `{"stopped": true}`다.
- `sub`는 검증된 토큰에서만 읽는다. 본문·헤더로 온 사용자 값은 믿지 않는다(GR-33).
- `/api/clauses?ver=`는 `tools`의 `get_clause` 구현을 `clause_ver_id` 경로로 부른다(구간 조건 없이 `doc_status IN ('final', 'draft')`, 자르기 없음). 조항 ID에 `/`·`@`·한글이 들어가 경로 변수 대신 쿼리 문자열로 받는다.
- 결과 CSV는 `rqa_common.collect_result`(받은 06 §10-2)로 만든다: 레지스트리 GSI2(`res_run_id`) Query 1번. 새 Lambda·역할 없음. 실행 자체가 없으면 204, 실행은 있고 행이 0이면 머리 행만 보낸다.
- `rqa-web-api`의 DB 계정은 `rqa/aurora-app`(읽기). 1차 역할 권한: `rds-data` · 레지스트리 `dynamodb:Query/GetItem` · `ssm:GetParameter` · `kms:Decrypt`. `InvokeAgentRuntime` 권한은 없다(Bearer 호출).
- 웹은 S3를 읽지 않는다. 출처 링크(`source_url`)는 Aurora(`meta.clause`의 칸·도구 출력)에 있는 값만 쓴다. Aurora에 원문 URL이 없으면 `meta.clause`에 덧붙임 칸으로 넣는다(`04-data-model.md`·`05-contracts.md` 장부, D-102).

## 4. SSE 처리 [1차] P07

받은 10 §3 · 받은 12 #10 · 받은 09 §6 · 받은 04 §6. 이벤트 모양의 정본은 `05-contracts.md` 5절, 경우별 순서는 `09-retrieval-agent.md` 6절이다.

### 4.1 서버(`web/api/rqa_web/services/sse.py` · `runtime.py`)

| # | 동작 |
| --- | --- |
| 1 | 토큰 검증 → `query_id`(UUID) 생성 → 요청 검증(3절) |
| 2 | **첫 바이트 즉시** `: ping\n\n`(주석). `meta`는 Runtime이 질의 처리 뒤 1번 보낸다(`meta` 1번 계약을 지키면서 CloudFront 첫 바이트 30초 제한을 피한다 — 받은 12 #10) |
| 3 | `httpx` 스트림으로 Runtime 호출: `Authorization: Bearer <같은 액세스 토큰>` · `X-Amzn-Bedrock-AgentCore-Runtime-Session-Id: <sha256(sub + ":" + session_id) hex>` · `Content-Type: application/json` · `Accept: text/event-stream` |
| 4 | Runtime 이벤트(`meta` · `stage` · `final` · `abort` · `error`)를 그대로 중계한다. 모르는 이벤트 타입도 그대로 넘긴다 |
| 5 | 마지막으로 보낸 뒤 10초 동안 아무것도 없으면 `: ping\n\n`(시작값 `web.ping_interval_s: 10`) |
| 6 | Runtime 연결 실패·4xx·5xx·제한 시간 → `event: error {code, retryable, detail}`(`05-contracts.md` 7.3절) 후 닫기 |
| 7 | 자동 재시도 없음(같은 요청이 두 번 돌지 않게). 재시도는 사용자가 누를 때만 |

| 항목 | 값 |
| --- | --- |
| Runtime 호출 | `POST https://bedrock-agentcore.{region}.amazonaws.com/runtimes/{url-encoded ARN}/invocations`(리전은 설정값) |
| Runtime 요청 본문 | `{"question", "session_id", "as_of"?, "kb"?, "query_id"}` — `query_id`는 FastAPI가 만든 UUID |
| 응답 헤더 | `Content-Type: text/event-stream` · `Cache-Control: no-cache` · `X-Accel-Buffering: no` · `X-Query-Id`. `/api/*`는 압축을 끈다 |
| Lambda Web Adapter | `AWS_LWA_INVOKE_MODE=response_stream`, 포트 8080 |
| 제한 시간 | `httpx` 연결 5초 · 읽기 75초 · 전체 100초(시작값 `web.runtime_connect_timeout_s` · `web.runtime_read_timeout_s` · `web.runtime_total_timeout_s`). 전체 100초는 FastAPI Lambda 120초보다 짧고 에이전트 요청 상한 60초보다 길다 |
| 가짜 모드 | `RQA_RUNTIME_PROFILE=fake`면 `runtime.py`가 `contracts/examples/sse/`의 파일(`ok.txt` · `out_of_scope.txt` · `no_evidence.txt` · `abort.txt` · `error.txt`)을 재생한다. P06이 만든 파일을 그대로 쓰고, 질문에 든 낱말(`abort`·`error`·`out_of_scope`·`no_evidence`)로 파일을 고르며 없으면 `ok.txt`. `meta.query_id`는 FastAPI가 만든 값으로 바꿔 보낸다(D-119) |
| 로그 | `app.query_log` INSERT는 Runtime이 한다. 끝 이벤트 종류(`final`·`abort`·`error`)와 무관하게 요청당 1행이다(`09-retrieval-agent.md` 8.3절). 웹 API는 요청 로그(`query_id` · 경로 · 상태 코드 · 지연)와 질문 수 지표(2차 11절)만 남긴다. 토큰·질문 원문은 로그에 남기지 않는다 |

### 4.2 클라이언트(`web/spa/src/api/sse.ts`)

| 규칙 | 내용 |
| --- | --- |
| 방식 | `fetch` + `ReadableStream`. `EventSource`는 헤더를 못 붙여 안 쓴다 |
| 파서 | 줄 단위. `event:`·`data:`를 모아 빈 줄에서 이벤트 1개. `:`로 시작하는 줄은 무시. 청크 경계가 줄·UTF-8 글자 중간이어도 된다 |
| 끝 | `final` · `abort` · `error` 중 하나를 받으면 끝. 그 전에 스트림이 끊기면 SPA가 `error{code: UNAVAILABLE, retryable: true, detail: "stream_closed"}`를 스스로 만들어 처리한다(`05-contracts.md` 5.1절 · 7.3절). 서버가 보내는 이벤트가 아니고 새 `error.code`도 아니다 |
| 모르는 것 | 모르는 이벤트 타입·`stage.node`·`error.code`는 무시하거나 일반 오류로 그린다(실패하지 않는다) |
| 중단 | `AbortController`로 화면을 멈추고 `POST /api/chat/{session_id}/stop`을 같이 호출 |
| 401 | 5절 재시도 규칙 |

### 4.3 웹 계층 오류를 8종으로 옮기기

D-054. SSE `error.code`와 HTTP 오류 본문의 `code`는 `05-contracts.md` 7.2절의 8종만 쓴다. 상황별 HTTP·`code`·`retryable`·`detail` 표의 정본은 `05-contracts.md` 7.3절이다(D-102). 웹은 그 표를 `web/api/rqa_web/errors.py` 한 곳에서 구현한다.

- 웹이 직접 쓰는 HTTP 오류: 401 `FORBIDDEN`(로그인 없음·토큰 문제) · 403 `FORBIDDEN`(역할 부족) · 400 `INVALID` · 404 `NOT_FOUND` · 500 `CONFIG_ERROR` · 429 `QUOTA_EXCEEDED_DAILY`([2차] Q18, 11절). 값의 정본은 05다.
- 세부 사유는 선택 칸 `detail`(문자열)에 싣는다. `message`는 사용자용 짧은 문장이다. 원문 예외·토큰·URL은 본문에 넣지 않고 CloudWatch 로그에만 남긴다.
- `BUDGET`은 웹 계층이 만들지 않는다(Runtime이 `abort` 이벤트로 보낸다).
- 끝 이벤트 전에 끊기면 SPA가 `UNAVAILABLE` + `detail: "stream_closed"`를 스스로 만든다(4.2절). 서버가 보내는 이벤트가 아니다.

## 5. 인증 흐름 [1차] P07

받은 10 §4 · 받은 12 #12 · 받은 09 §6. 사용자 식별·권한 판정은 코드 한 곳(`web/api/rqa_web/auth.py`)에만 둔다(`AGENTS.md` 2절).

| 단계 | 내용 |
| --- | --- |
| 로그인 | Cognito User Pool `rqa-users` Hosted UI, OAuth 코드 + PKCE, 앱 클라이언트 `rqa-spa`(시크릿 없음). 콜백·로그아웃 주소는 사이트 루트(`/`) |
| 토큰 | Amplify Auth v6가 보관·갱신한다. 저장소를 `sessionStorage`로 바꾼다(`localStorage` 금지). 수명은 access·id 30분, refresh 8시간(Cognito 클라이언트 설정, D-064) |
| API 호출 | `X-Auth-Token: <액세스 토큰>`(OAC가 `Authorization`을 SigV4로 덮어쓰기 때문). POST·PUT은 `x-amz-content-sha256: <본문 SHA-256 hex>`를 더한다 |
| FastAPI 검증 | JWKS(캐시) 서명 · 만료 · `token_use = access` · `client_id` = `rqa-spa`. `aud`로 검증하지 않는다(액세스 토큰에 없음) |
| 역할 판정 | `require_role(min_role)` 한 곳. `rqa_role` claim이 있으면 그것, 없으면 `cognito:groups` 중 가장 높은 것, 그룹도 없으면 `user`. 모르는 그룹 값은 무시한다. 1차는 `cognito:groups`로 판정되고, 2차 Q13에서 Pre-token Lambda가 `rqa_role`을 넣으면 코드 변경 없이 그 값으로 판정된다 |
| 역할 순위 | `admin` > `dev` > `reviewer` > `user` 직선. "그 역할 이상"은 `reviewer+`로 적는다(`dev`·`admin` 포함) |
| Runtime | 같은 액세스 토큰을 `Authorization: Bearer`로 넘긴다. Runtime은 JWT 인바운드(Cognito discovery URL, 허용 client_id = SPA 클라이언트). `rqa-web-api`에는 `InvokeAgentRuntime` 권한이 없다 |
| 401 | fetch 래퍼가 토큰 강제 갱신 → 본문 해시 다시 계산 → 1회 재시도. 다시 401이면 로그인 화면으로 |

- 인증은 1차부터 Cognito + Runtime JWT 인바운드다(받은 판단 A2).
- 화면별 최소 역할: 채팅·결과 CSV·조회 화면 `user+` · 검토함·패턴 승인 보기 `reviewer+` · 관리 화면 `admin`. `dev`는 R07의 `kb = compare` 허용 대상이고 그 전에는 `reviewer+` 화면까지 본다.
- 1차의 그룹 직접 확인(받은 12 #12 · 받은 판단 B5)은 `require_role()` 안에 있고, 2차 형태 확인은 WB-09(Q15, 의존 Q13)다. 계약은 덧붙이기만.
- 2차 `rqa-ci-m2m`·`rqa-devtools` 클라이언트는 `13-infra-security-ops.md`.

로컬 인증(D-096):

| 항목 | 규칙 |
| --- | --- |
| 스위치 | `RQA_AUTH_MODE=fake`는 `RQA_ENV=local`일 때만 받는다. 다른 환경에서 이 값이면 앱이 시작할 때 `ConfigError`로 죽는다 |
| 검증 | 앱이 시작할 때 메모리에서 만든 RSA 키의 가짜 JWKS로 같은 검증 코드를 돈다(검증 경로를 건너뛰지 않는다). 키는 파일로 쓰지 않는다 |
| 토큰 받기 | 이 모드에서만 등록되는 로컬 전용 라우트 `GET /api/dev/token?sub=&groups=`(계약·OpenAPI 밖) |
| SPA | vite 개발 서버(`import.meta.env.DEV`)에서 `VITE_AUTH_MODE=fake`(`.env.local`, 커밋 안 함)면 Hosted UI 대신 위 라우트로 토큰을 받는다. 운영 빌드에는 이 분기가 남지 않는다 |
| 배포 검사 | CDK assertions가 배포 Lambda 환경 변수에 `RQA_AUTH_MODE`가 없음을 검사한다 |
| 로컬 실행 | 가짜 Runtime(`RQA_RUNTIME_PROFILE=fake`) + `uvicorn`(8080) + vite 개발 서버(5173, `/api` → 8080 프록시) |

## 6. CloudFront·Function URL 설정 요약 [1차] P07

받은 10 §5 · 받은 05 §3.6. 값은 받은 문서 기준이고 이 세션에서 AWS에 대해 확인하지 않았다. 동작은 P07 머지 뒤 다음 배포일에 단계 S0(POST·SSE)·S8로 확인한다(D-037을 D-102로 보정).

| 대상 | 설정 |
| --- | --- |
| CloudFront `/api/*` | `CachingDisabled` · 오리진 요청 정책 `AllViewerExceptHostHeader`(필요 여부는 배포 확인) · 허용 메서드 전체 · OAC 서명 always · 압축 끔 |
| CloudFront 기본(S3) | OAC. SPA 폴백은 CloudFront Function(viewer-request): 확장자 없는 경로 → `/index.html`. 사용자 지정 오류 응답(403·404 → `index.html`)은 쓰지 않는다(API 403이 200으로 바뀜) |
| 응답 헤더 정책 | CSP `default-src 'self'; connect-src 'self' https://{cognito-domain} https://cognito-idp.{region}.amazonaws.com; frame-ancestors 'none'` · HSTS · nosniff. `cognito-idp` 호스트는 Amplify의 토큰 갱신이 부른다(추정, 없으면 로그인은 되고 갱신이 막힌다) |
| Function URL | `AuthType=AWS_IAM` · `InvokeMode=RESPONSE_STREAM` · 리소스 정책에 `lambda:InvokeFunctionUrl`과 `lambda:InvokeFunction` **둘 다**(주체 `cloudfront.amazonaws.com`, `aws:SourceArn` = 배포 ARN). 직접 호출은 403 |
| Lambda `rqa-web-api` | 컨테이너(ARM64, LWA) · 제한 시간 120초 · 예약 동시성 `web_reserved_concurrency` · 역할 최소 권한(Aurora `rqa/aurora-app` 읽기, DynamoDB 레지스트리 읽기, SSM 읽기) · 환경 변수에 `RQA_AUTH_MODE` 없음 |
| 스트리밍 | 첫 바이트 즉시 + 10초 ping → 오리진 응답 시간 제한(30초, 첫 바이트·패킷 사이 기준)을 늘리지 않는다 |
| WAF | 쓰지 않는다(전부 Cognito 사용자). 비용 폭주는 Budgets와 일일 요청 상한(11절) |
| SPA 배포 | 1차·2차 모두 `BucketDeployment` 둘: `SpaConfig`(`/config.json`만, `no-cache`, 지우기 없음) + `SpaAssets`(빌드 산출물, 지우기 있음, `config.json` 제외). 둘 다 CloudFront 무효화 포함. 빌드 산출물(`web/spa/dist/index.html`)이 없으면 `SpaAssets`를 만들지 않는다(synth가 SPA 빌드에 기대지 않게, D-119). [2차] `cd.yml`은 `cdk deploy`만 하고 `aws s3 sync`는 쓰지 않는다(Q17, 11절, D-102). 백엔드는 CDK 이미지 자산 |
| SPA 설정·콜백 | `/config.json`은 캐시하지 않고(`Cache-Control: no-cache`) SPA가 시작할 때 한 번 읽는다. 계정 ID·리전·도메인·User Pool ID·클라이언트 ID를 코드·빌드 산출물에 박지 않는다. 콜백 주소는 `CognitoCallback`이 더하고 `make deploy`는 `RqaData` 뒤에 `RqaWeb`을 배포한다(1절) |

POST 본문이 있는 OAC 호출은 `x-amz-content-sha256`이 없으면 403이 난다는 점과 리소스 정책 2개가 WB-01 왕복 검증 항목이다(받은 11 §9 단계 S0).

## 7. 프런트 기술 구성과 폴더 [1차] P07

받은 10 §6 · 받은 02 §3 · `AGENTS.md` 2.1.

| 항목 | 선택 |
| --- | --- |
| 빌드 | Vite |
| UI | React + TypeScript |
| 서버 상태 | TanStack Query(채팅 스트림은 제외, 직접 관리) |
| 라우터 | React Router |
| 인증 | Amplify Auth v6 + `sessionStorage`(D-064) |
| 서명 헤더 | `api/client.ts` fetch 래퍼(토큰·본문 해시·401 재시도·`X-Query-Id` 읽기) |
| 렌더링 | 마크다운(HTML 끔, 링크·이미지 요소 끔) + DOMPurify(표만) |
| 타입 | `contracts/*.schema.json` → `json-schema-to-typescript`로 `src/types/`. 2차 응답은 `contracts/api/*.schema.json` → `src/types/api_*.ts`(D-171) |
| lint·test | `eslint`(+ `eslint-plugin-jsx-a11y`) + `prettier` · `vitest`(+ `vitest-axe`, 줄 커버리지 80%). CI 잡 `web`(P07) |

| Node 기준(`AGENTS.md` 2.1) | 값 |
| --- | --- |
| Node | **24.22.2 고정**: `.nvmrc` · Dockerfile `node:X.Y.Z` · CI `node-version-file`. 하한 24.22.1 |
| npm | 12.2.1 이상 |
| 금지 | 떠다니는 태그(`24`, `lts`) |
| 설치 스크립트 | 필요한 의존성은 `package.json`의 `allowScripts`에 사람이 확인한 뒤에만 승인. P07 의존성 중 설치 스크립트가 있는 것은 macOS 전용 선택 의존 `fsevents`뿐이라 승인 없이 `npm ci --ignore-scripts`로 설치한다(D-119) |
| `engines` | Node `>=24.22.1` · npm `>=12.2.1`. `infra/cdk`·`ingest/parse`와 같이 경고만이고 `.npmrc` `engine-strict`는 두지 않는다(D-119, H-89) |
| 쓰는 곳 | SPA 빌드(P07). FastAPI 컨테이너(Python)에는 Node가 없다 |

```text
web/
├─ api/                         # FastAPI
│  ├─ pyproject.toml            # 작업 공간 멤버 rqa-web-api(그룹 web)
│  ├─ rqa_web/main.py           # APIRouter(prefix="/api"), docs_url="/api/docs", openapi_url="/api/openapi.json"
│  ├─ rqa_web/auth.py           # X-Auth-Token 검증, require_role(), 로컬 가짜 JWKS
│  ├─ rqa_web/deps.py           # 환경 변수 → 어댑터(가짜·AWS), 시작값 web.*
│  ├─ rqa_web/errors.py         # 웹 계층 오류 → 8종(4.3절)
│  ├─ rqa_web/routers/          # auth.py chat.py clauses.py collect.py  (2차: documents revisions reviews eval admin)
│  ├─ rqa_web/services/         # runtime.py sse.py aurora.py registry.py (2차: documents reviews revisions eval_repo admin date_rules values)
│  ├─ rqa_web/paging.py         # 2차 목록 공통 규칙 limit·cursor(D-169)
│  ├─ rqa_web/schemas.py        # 웹 요청·응답 Pydantic 모델(contracts/sse_events.schema.json과 맞춤)
│  ├─ Dockerfile                # LWA, 8080, AWS_LWA_INVOKE_MODE=response_stream
│  └─ tests/
└─ spa/
   ├─ package.json · package-lock.json · eslint.config.js · vite.config.ts · tsconfig.json
   ├─ config.example.json       # /config.json의 가짜 값 예시(실제 값은 배포 때 생성)
   ├─ scripts/                  # gen-types.mjs(계약 → src/types) · check-dist.mjs(산출물 검사)
   ├─ src/main.tsx · App.tsx    # /config.json 읽기 → Amplify 설정. 라우트: / /chat /collect, 2차 /results /documents /diff /revisions /eval /reviews /admin /patterns(역할 가드, D-169)
   ├─ src/auth/                 # amplify.ts(sessionStorage) · fake.ts(개발 서버 전용) · AuthProvider(RequireAuth, RequireRole)
   ├─ src/chat/useChat.ts       # 채팅 상태(2.3절)와 스트림
   ├─ src/api/                  # client.ts(fetch 래퍼) sse.ts(파서) endpoints.ts
   ├─ src/pages/                # ChatPage.tsx CollectCsvPage.tsx (2차: CollectResults Documents Diff Reviews Revisions Eval Admin DateRules)
   ├─ src/components/           # StageBar AnswerView CitationCard ClausePanel CannotAnswer FilterChips ConfidenceTag Notice SafeHtmlTable (2차: ListParts)
   ├─ src/constants.ts · messages.ts   # 문턱 상수 · 화면 문구
   ├─ src/types/                # 계약에서 생성
   └─ tests/                    # vitest: sse 파서(픽스처 재생), fetch 래퍼, CitationCard, 접근성(axe)
```

- Pydantic 계약 모델은 `rqa_common.schemas`에 있고 `web/api/rqa_web/schemas.py`는 이를 맞춘다(받은 12 #9).
- 웹 API 패키지 이름은 `rqa_web`이다(받은 10의 `app/`은 `infra/cdk/app.py`가 같은 이름으로 import 경로를 가려 바꿈, D-119). uvicorn 진입점은 `rqa_web.main:app`.
- `web/api`는 `rqa_common`과 `tools`의 구현(`impl`)만 import한다(D-026).
- 웹 컨테이너 번들 = `web/api` + `tools`(impl) + `kg/` + `rqa_common` + `config/`(D-102). 이미지 안에서도 리포 구조를 그대로 두고 번들 루트는 `RQA_BUNDLE_ROOT=/opt/rqa`(Dockerfile `ENV`, 에이전트 이미지와 같은 자리, D-119)다. `config/*.yaml`·`kg/*.yaml`은 `bundle_path()`로만 연다.

## 8. 접근성·보안 메모 [1차] P07

받은 10 §7 · 받은 P07. 작업 계획(`AGENTS.md` 6절 ①)에는 이 표를 한 줄씩 넣는다.

| 구분 | 규칙 |
| --- | --- |
| 답변 영역 | `aria-live="polite"`. `final`에서만 알린다(`stage`는 읽지 않음) |
| `[n]` | `citations[].n`에 있으면 버튼. 누르면 해당 카드로 포커스 이동 + 강조. 없으면 글자(D-065) |
| 색 | 확신도 색 태그에 글자(높음·보통·낮음)를 같이 |
| 키보드 | 보내기 Enter · 중단 Esc · 카드 이동 Tab |
| 자동 검사 | `eslint-plugin-jsx-a11y`(lint) + `vitest-axe`(화면별 컴포넌트 테스트에서 위반 0). 이 표의 항목을 사람 눈 대신 CI 잡 `web`이 본다 |
| 표 HTML | DOMPurify: `table`·`thead`·`tbody`·`tr`·`th`·`td`·`br` + `colspan`·`rowspan`만 |
| 답변 마크다운 | 렌더러 HTML 끔, 링크·이미지 요소 끔. `dangerouslySetInnerHTML`·`innerHTML` 안 씀(ESLint `no-restricted-syntax` + 빌드 산출물 중 라이브러리 청크 `vendor-*`를 뺀 우리 청크 grep으로 확인 — react-dom 자체가 그 속성 이름을 담고 있다, D-119). 표 HTML도 DOMPurify가 돌려준 DOM 조각을 React 요소로 다시 만든다 |
| 원문 링크 | `citations[].source_url`만, `https`만. `rel="noopener noreferrer"` · `target="_blank"` |
| 토큰 | `sessionStorage`(탭을 닫으면 사라짐) + 짧은 수명(30분·8시간). XSS 방어(위 세 줄 + CSP)가 곧 토큰 보호다(D-064) |
| 사용자 식별 | `sub`는 검증된 토큰에서만 읽는다. 로그에 토큰·`X-Auth-Token`·질문 원문을 남기지 않는다 |
| 시험 | HTML·스크립트를 심은 가짜 조항의 SPA 컴포넌트 테스트(P07) + promptfoo 세트(받은 11 §13, 2차 Q16) |
| 공개 리포 | 계정 ID·도메인·User Pool ID·클라이언트 ID를 커밋하지 않는다. `config.example.json`에는 가짜 값만(`AGENTS.md` 3절) |

## 9. 2차 화면 8개 [2차] Q15 · Q19

받은 10 §8 · 받은 P10. 2차에는 1차 6개 API와 화면이 그대로이고 아래가 더해진다. 화면은 8개다(Q15 7개 + Q19 1개, D-085). 라우트 가드는 역할별로 화면을 가른다(WB-09).

| # | 화면 | 주요 기능 | 권한 | 호출 API | 작업 |
| --- | --- | --- | --- | --- | --- |
| 1 | 수집 결과 | 행마다 제정일·시행일·개정일, 근거(`date_basis`·읽은 글), 확인 필요 사유. 행을 펼치면 판 이력(날짜·근거·사유 요약). 기관·상태·확인 필요 필터, CSV 내려받기. `confidence < 0.8`은 노란 표시 | user+ | `GET /api/collect/results` · `…/results.csv` | Q15 |
| 2 | 문서·조항 뷰어 | 원문, 판 칩(`version_id`·`version_label`, 현행·과거판), 출처 링크. "현행"은 `valid_to`가 `"9999-12-31"`이고 `final`일 때만(2.2절과 같은 함수) | user+ | `GET /api/documents` · `/api/clauses?key=&as_of=` · `?ver=` | Q15 |
| 3 | 개정 비교 | 판 사이 단어 단위 DIFF: `[-삭제]`·`[+추가]` 기호 + 색, 실질·편집 배지(`change_class`), 요약·근거 | user+ | `GET /api/clauses/diff?key=&from=&to=` | Q15 |
| 4 | 검토함 | 검토 항목 목록(`kind` 필터), 승인·반려·메모(결정 기록만), TBox·topics는 PR 링크, 재처리·무효화 매니페스트 JSON 내려받기(실행은 사람이 CLI, 버튼 실행은 R19), 키보드만으로 승인·반려 | reviewer+ | `GET /api/reviews` · `POST /api/reviews/{id}/decision` | Q15 |
| 5 | 개정 현황 | 최근 수집·개정, 출처별 상태(성공·실패·구조 변경) | user+ | `GET /api/revisions` | Q15 |
| 6 | 평가 대시보드 | 실행 목록, 유형별 점수, 실패 문항 trace, 두 실행 비교, 프롬프트·parser 버전 | user+(읽기) | `GET /api/eval/runs` · `/runs/{id}` · `/compare?a=&b=` | Q15 |
| 7 | 관리 | 노드별 모델·제공자 **보기만**(SSM `/rqa/models/*`. 정본은 `config/models.yaml`이고 SSM은 배포 때 그 값으로 만든다 — D-100), 수집 대상 보기(읽기만), 사용자 역할 보기(변경은 Cognito 콘솔) | admin | `GET /api/admin/models[/{node}]` · `GET /api/admin/sources` | Q15 |
| 8 | 패턴 승인 보기 | 출처별 `date_rules` 초안·승인 상태·추출률. 승인하면 사람이 올릴 패치 글·링크와 결정 기록을 만든다(9.1절) | reviewer+ | `GET /api/admin/sources/date-rules` · `POST /api/admin/sources/{site_code}/date-rules/decision` | Q19 |

- 검토 항목의 `kind` 값 목록은 `04-data-model.md` 4.3절이 정본이다. 화면은 모르는 `kind`도 목록에 그린다(D-074).
- 검토 결정은 `review.decision`에만 쌓고 `review.item`·kg·레지스트리에 직접 쓰지 않는다. 검토 "틀림"은 지우기가 아니라 닫기로 적는다(D-078, 반영은 적재 쪽).
- 관리 화면의 모델은 2차에 **보기만**이다(받은 판단 B18, D-066). 바꾸기(`PUT /api/admin/models/{node}`)는 3차 R14(12절). 그래서 2차 `rqa-web-api` 역할에 `ssm:PutParameter`를 더하지 않는다.
- 평가 대시보드 화면(`app.eval_run`·`app.eval_item` 읽기)은 CloudWatch 대시보드(Q18, 받은 11 §14)와 다른 것이다.
- 답변 피드백 버튼·`app.feedback` 테이블·API는 만들지 않는다(조회 화면이 없고 받은 문서에 없음). 답 품질 메모는 `docs/worklog.md`에 적고, 피드백 기능은 3차 후보로 둔다(D-103).
- 구현 값(Q15, D-169): 화면 경로 `/results`·`/documents`·`/diff`·`/revisions`·`/eval`·`/reviews`·`/admin`·`/patterns`와 최소 역할은 SPA `messages.ts` `SCREENS` 한 곳. 검토함 상태 필터 `open`(기본)·`closed`·`all`, 키보드 `j`·`k`·`a`·`r`. 매니페스트 초안은 `contracts/manifest.schema.json` 꼴(빈 `s3_key`·`file_sha`는 사람이 채움). 구조 변경 = 수집 사유 `shrink`·`block_pattern`·`hub_mapping_missing`. 관리 화면의 사용자 역할은 로그인한 사람 것만(H-196).
- 수집 쪽 검토 줄은 적재가 `review.item`에 싣는다(D-170, `06-collect-dates.md` 14.2절).

### 9.1 Q19 패턴 승인 화면

| 항목 | 내용 |
| --- | --- |
| 목적 | `sources.yaml`의 `date_rules`(`approved: false` 초안)를 사람이 화면에서 검토 |
| 보여줄 것 | 출처별 규칙 초안 · 승인 상태 · 추출률(최근 수집 실행의 결과 행에서 날짜가 채워진 비율) · 표본 행 3개(받은 06 §9-4 · 받은 10 §8) |
| 승인하면 | 화면이 만드는 것 3가지(D-090): 패치 글(배포된 번들의 `config/sources.yaml`에서 그 규칙의 `approved: false` → `true`로 바꾸는 unified diff, 머리에 `RQA_GIT_SHA`) · PR 설명 글(출처·추출률·표본 행) · 결정 기록 1행 |
| 사람이 하는 일 | 패치를 복사하거나 `.patch`로 내려받아 PR로 올리고(H-30), PR 링크를 결정 기록에 붙인다(`pr_url`은 `https://github.com/`로 시작하는 값만 받는다) |
| 하지 않는 것 | 웹이 Git에 쓰기 · PR 만들기 · `approved: true` 자동 반영. 반영은 여전히 PR로 `sources.yaml`에(받은 06 §17) |
| 결정 기록 | 테이블 `app.pattern_decision`(Q19 마이그레이션, 덧붙임): PK (`site_code`, `rule_hash`, `ts`) · `decision`(`approve`·`reject`·`memo`) · `memo` · `pr_url` · `user_sub`. `rule_hash` = 규칙 초안 키 정렬 JSON의 sha256 앞 16자. INSERT만(고치지 않는다), 쓰는 계정은 `rqa_app` |
| 의존 | Q15 |
| 구현 값 | D-172: 경로·테이블의 `site_code`는 `sources.yaml` 항목의 `source` 코드(H-194) · `rule_hash`는 `date_rules` 매핑 전체 · 지금 해시와 다르면 400 `INVALID` `rule_hash` · 추출률 = 제정·시행·개정일 하나라도 채운 행 비율 · 패치 머리 2줄(설명·`base RQA_GIT_SHA`) 뒤 unified diff, `git apply`로 적용 · 이미 승인이면 400 `INVALID` `approved` · `reject`·`memo`는 기록만 · 마이그레이션 `0170` |

## 10. 2차 API [2차] Q15 · Q19

받은 10 §9. **정본은 `05-contracts.md` 9.2절.** 1차 6개는 그대로 두고 더하기만 한다.

| 메서드 | 경로 | 설명 | 원천 | 권한 |
| --- | --- | --- | --- | --- |
| GET | `/api/documents` | 문서·버전 목록(기관 필터) | `meta`, 레지스트리 | user+ |
| GET | `/api/clauses?key=&as_of=` | `clause_key`로 `as_of`에 유효한 판(없으면 오늘). 응답은 `get_clause` 출력 전체(`found` · `clause` · `nearest_prior`) | `meta.clause` | user+ |
| GET | `/api/clauses/diff?key=&from=&to=` | 단어 단위 DIFF + `change_class` · `summary` · `evidence` · `match_method` · `confidence` | `meta.clause`, `meta.clause_change` | user+ |
| GET | `/api/revisions` | 최근 수집·개정, 출처별 상태 | 레지스트리 | user+ |
| GET | `/api/reviews?kind=` | 검토 대기 목록. 필드 `target{doc_id, version_id, clause_ver_id}` · `reason` · `evidence` · `run_id` · `source_url` | `review.item` | reviewer+ |
| POST | `/api/reviews/{id}/decision` | 결정 기록만. 본문 `{"decision": "approve" 또는 "reject" 또는 "memo", "memo"?, "pr_url"?}` | `review.decision`(INSERT) | reviewer+ |
| GET | `/api/eval/runs` | 실행 목록·유형별 점수·비용 | `app.eval_run` | user+ |
| GET | `/api/eval/runs/{id}` | 문항별 결과·trace 링크 | `app.eval_item` | user+ |
| GET | `/api/eval/compare?a=&b=` | 두 실행의 문항별 차이 | `app.eval_item` | user+ |
| GET | `/api/admin/models[/{node}]` | 노드별 모델 보기. 바꾸기 `PUT`은 R14(D-066) | SSM `/rqa/models/*` | admin |
| GET | `/api/admin/sources` | 배포된 `sources.yaml` + 레지스트리 상태·신선도(켜고 끄기는 Git PR) | 번들, 레지스트리 | admin |
| GET | `/api/admin/sources/date-rules` | 출처별 `date_rules` 초안·승인 상태·추출률·표본 행 3개(9.1절). 덧붙임 경로(`05-contracts.md` 장부, D-102) | 번들, 레지스트리 | reviewer+ (Q19) |
| GET | `/api/collect/results?agency=&status=&check=&run_id=` | 결과 행 목록 + 판 이력 | 레지스트리, `meta.clause_change` | user+ |
| POST | `/api/admin/sources/{site_code}/date-rules/decision` | 패턴 승인 결정 기록(9.1절). 본문 `{"rule_hash", "decision", "memo"?, "pr_url"?}` → `{"patch", "pr_body"}` | `app.pattern_decision`(INSERT) | reviewer+ (Q19) |

공통 규칙:

| 항목 | 규칙 |
| --- | --- |
| 목록 응답 | `?limit=50&cursor=` → `{"items": [...], "next_cursor"}`. `limit`은 1~200, 정렬은 최신순. `next_cursor`가 null이면 끝 |
| 결정 | `review.decision`·`app.pattern_decision`은 덧붙이기만(INSERT). 고치거나 지우는 API는 없다. `user_sub`는 토큰에서만 |
| 스키마 | 응답 필드의 JSON Schema는 `contracts/api/*.schema.json`(Q15 12개 + Q19 2개, 예시 `contracts/examples/api/`, 덧붙임, `05-contracts.md` 장부에 한 줄씩). 검사는 `web/api/tests/test_web_contracts.py`(D-171) |
| 목록 커서 | `{"o": 오프셋}`의 URL-safe base64(불투명). 잘못된 `limit`·`cursor`는 400 `INVALID`(`detail` 칸 이름, D-169) |
| 오류 | 1차와 같은 본문 꼴·8종 코드(4.3절). 역할 부족은 403 `FORBIDDEN` |

- `POST /api/chat`의 `kb = compare`는 2차에도 `400 INVALID`다(D-059). `Cedar P5`는 배포해 두되 도구 Lambda가 claim과 무관하게 거부한다(`09-retrieval-agent.md` 10절). 웹 토글은 R07.
- 재처리·무효화 매니페스트는 SPA가 JSON 파일로 만들어 주기만 한다 → API 없음 → 웹 역할에 `states:StartExecution` 불필요(실행 버튼은 R19).
- DB 계정 `rqa/aurora-app`: `meta`·`kg`·`app`·`review` 읽기 + `review.decision`(Q15)·`app.pattern_decision`(Q19) INSERT.

## 11. 2차 운영 메모 [2차] Q13 · Q15 · Q17 · Q18

받은 10 §10.

| 항목 | 내용 |
| --- | --- |
| 역할 claim | Pre-token Lambda가 `rqa_role`을 넣는다(Q13). `cognito:groups`로 Cedar 비교가 되면 생략한다(확인 필요). 어느 쪽이든 `require_role()`은 바뀌지 않는다(5절) |
| 배포 자동화 | `cd.yml` 수동 실행(`workflow_dispatch`, `main` ref, 승인 환경)이 arm64 runner에서 SPA를 빌드하고 `cdk deploy`만 한다. 이미지 자산·SPA 업로드(`BucketDeployment`)·무효화가 그 안에서 돈다(D-102). OIDC 역할 `rqa-cd-github`, 장기 키 없음. 머지 자동 배포는 없다(D-088, Q17) |
| 지표 | 질문 수(FastAPI 커스텀 지표) · API 오류 알람 `Errors > 0`(5분, Q18) |
| 일일 요청 상한 | `sub`당 하루(Asia/Seoul) `POST /api/chat` 200회(시작값 `web.daily_requests_per_sub`, D-057). 일일 한도는 이것 하나다(D-103). FastAPI가 `app.query_log`의 그날 `user_sub` 행 수로 센다. Runtime이 끝 이벤트 종류와 무관하게 요청당 1행을 쓰므로(`09-retrieval-agent.md` 8.3절) 행 수 = 요청 수다. 넘으면 429 `QUOTA_EXCEEDED_DAILY`(Q18). 세기는 본문 검사 뒤·Runtime 호출 전, `rqa/aurora-app`으로, 색인 `query_log_user_ts_idx`(마이그레이션 `0120`). 집계가 실패하면 통과시키지 않고 503 `UNAVAILABLE`(D-154, `web/api/rqa_web/services/quota.py`) |
| 단계 표시 버퍼링 | 웜 기준(직전 질문 뒤 5분 안, NFR-PERF-02)으로 첫 `stage`까지 5초가 넘으면 응답 스트리밍·압축 설정을 확인하고, 안 되면 진행 표시를 빼고 `final`만 그린다(단계 S8 대응, D-102). 콜드(Aurora 깨어남)는 이 기준에서 뺀다 |

## 12. 3차 확장 [3차] R13 · R14 · R15 · R19

받은 14 §1 · 받은 10 3차 · D-091. 계약은 덧붙이기만이며 새 API·경로는 `05-contracts.md` 장부에 한 줄씩 더한다.

| ID | 웹에서 하는 일 | 의존 | 끝났다는 증거 |
| --- | --- | --- | --- |
| R13 업로드 | 웹에서 PDF·HWPX를 올림 → presigned API `POST /api/uploads`(GuardDuty for S3) → `upload/` → `trust = untrusted` → 같은 파이프라인. 카드에 "출처 미확인" 배지 | Q14 · Q15 | 업로드 1건이 검색·인용까지 |
| R14 모델 관리 | 관리 화면에서 모델 바꾸기: 허용 목록 검증(`config/models.yaml`의 `allowed[]`) · SSM 쓰기 · 변경 이력. `PUT /api/admin/models/{node}`, `ssm:PutParameter` 권한 추가(D-066). 바꾼 값은 그날만이고 다음 배포에서 `config/models.yaml` 값으로 돌아간다. 유지하려면 `models.yaml`을 PR로 고친다(D-100). 화면에 이 안내를 둔다 | Q15 | 허용 목록 밖 모델 거부, 변경 기록 남음 |
| R15 날짜 선택·비교 보기 | 기준 시점(`as_of`) 직접 고르기, 두 시점 답을 나란히. 요청의 `as_of`는 처음부터 있어 계약 변경이 없다 | Q15 | 같은 질문을 두 시점으로 물어 다른 인용이 나옴 |
| R19 검토함 버튼 실행 | 검토함에서 재수집·재적재 SF를 시작한다. `rqa-web-api`에 수집·적재 상태 머신 2개로 한정한 `states:StartExecution`(D-091) | Q09 · Q15 | 검토 항목에서 실행 1회, 허용된 상태 머신 밖 실행은 거부 |

- 다른 3차 작업에 속한 웹 변경: `수집 후보 승인`(`PUT /api/admin/source-candidates/{id}`)은 R01, `kb = compare` 웹 토글은 R07.
- 두 시점 나란히 보기는 `/api/chat`을 `as_of`만 바꿔 두 번 부른다. 화면 배치는 R15 설계 단계에서 그린다.

## 13. 구현 순서 [1차] P07 → [2차] Q15 · Q19

구현 조각 WB-01~WB-15(받은 10 구현 순서의 번호를 잇는다). 브랜치는 `feat/p07-web` 꼴, PR 대상 `develop`. 작업 하나가 PR 하나이고 조각은 그 안의 묶음이다.

| 조각 | 만드는 것 | 의존 | 작업 |
| --- | --- | --- | --- |
| WB-01 | FastAPI 골격(`/api/health`·prefix·docs 경로·`errors.py`) + Dockerfile(LWA) + `RqaWeb`(CloudFront·Function URL·`BucketDeployment`·`/config.json`·`CognitoCallback`) synth. OAC POST·SSE 왕복 검증(`x-amz-content-sha256`, 리소스 정책 2개, ping)은 배포 뒤 | P01 · P06(`RqaAgent`·Cognito 출력) | P07(로컬·synth까지) · 왕복은 단계 S0 |
| WB-02 | `auth.py` 토큰 검증 + `require_role()`(`rqa_role` → `cognito:groups`) + `/api/auth/me`(`collected_at` 포함) + 가짜 JWKS·로컬 인증(`RQA_AUTH_MODE=fake`) | WB-01 | P07 |
| WB-03 | `runtime.py`(세션 헤더 해시·가짜 모드)·`sse.py` + `/api/chat`·`/stop` + `X-Query-Id` + 오류 옮김 표 + 픽스처 재생 테스트 | WB-02 · P06(`contracts/examples/sse/`) | P07 |
| WB-04 | `/api/collect/results.csv` | WB-02 · P03 | P07 |
| WB-05 | `/api/clauses?ver=` | WB-02 · P05 · P06(`get_clause` 구현) | P07 |
| WB-06 | SPA 골격: `/config.json` 읽기 · Amplify 로그인(`sessionStorage`) · fetch 래퍼 · SSE 파서 + vitest · `eslint-plugin-jsx-a11y`·`vitest-axe` · CI 잡 `web` | WB-02 | P07 |
| WB-07 | 채팅 화면(단계·답·인용 카드·원문 패널·찾을 수 없음·중단·고정 문구) | WB-03 · WB-05 · WB-06 | P07 |
| WB-08 | CSV 내려받기 화면 | WB-04 · WB-06 | P07 |
| WB-09 | `rqa_role` claim으로 판정되는지 확인(코드 변경 없음, 테스트 추가) + 라우트 가드(역할별 화면) + 목록 공통 규칙(`limit`·`cursor`) | Q13 | Q15 |
| WB-10 | 수집 결과 화면 + `/api/collect/results` | WB-09 | Q15 |
| WB-11 | 조항 뷰어·DIFF + `/api/documents`·`/api/clauses?key=&as_of=`·`/api/clauses/diff` | WB-09 · Q08 | Q15 |
| WB-12 | 검토함(키보드 조작, 매니페스트 JSON 만들기) + `/api/reviews`·결정 기록. 수집 쪽 검토 줄(`staging/crawl/run_id=…/review.jsonl`, Q02)이 `review.item`에 실리는 경로를 같은 작업에서 잇는다(웹은 `review.item`에 쓰지 않는다 — `06-collect-dates.md` 14.2절) | WB-09 | Q15 |
| WB-13 | 평가 대시보드 + `/api/eval/*` | WB-09 · P08 | Q15 |
| WB-14 | 관리(모델 보기, 수집 대상 보기) / 패턴 승인 보기(`/api/admin/sources/date-rules`, 패치 글·결정 기록) | WB-09 | Q15 / Q19 |
| WB-15 | 개정 현황 + `/api/revisions` | WB-09 | Q15 |

- P07은 P03(결과 CSV 함수)·P06(Runtime 호출·`sse_events`·SSE 픽스처)에 의존하고 P08과 병렬 가능(받은 P07).
- P07은 설정을 문서대로 넣고 로컬 테스트·`cdk synth`까지만 한다. OAC + Function URL의 POST·SSE 동작은 P07 머지 뒤 다음 배포일에 사람이 확인한다(단계 S0·S8, H-35, D-102).
- Q15는 Q13에 의존한다(WB-09가 Q13의 claim을 본다). WB-14의 패턴 승인 보기만 Q19다.
- P07이 P06에 되돌려 줄 것이 생기면(이벤트 칸·순서) 코드를 고치지 않고 보고한다(계약은 덧붙이기만).

## 14. 테스트 포인트

받은 10 · 받은 P07 · 받은 11 §8. 실 AWS·외부 사이트 호출은 하지 않는다(`AGENTS.md` 7절). 테스트에 `.only(`·조건 없는 `.skip(` 금지.

| 층 | 대상 | 방법 |
| --- | --- | --- |
| `web/api/tests/` | SSE 순서(`: ping` → `stage`(`query`, `start`) → `meta` → `stage`… → `final`) · `contracts/examples/sse/` 다섯 경우 중계 · ping 간격 · 401(HTTP)·403 · 오류 옮김 표 전 행 · `kb = compare` → 400 · 요청 검증 경계 · `X-Query-Id` · `/stop` 세션 헤더가 `sub`마다 다름 · 역할 순위 · `/api/clauses?ver=` 404 · CSV 머리 18칸 · BOM · 17·18칸 빈 값 · 204 · `RQA_AUTH_MODE=fake` + `RQA_ENV≠local`이면 시작 실패 | FastAPI `TestClient`, 가짜 Runtime(픽스처 재생), 가짜 JWKS. 로컬 `uvicorn` 가짜 모드에서 `curl -N -X POST …/api/chat` |
| `web/spa/tests/` | SSE 파서(같은 픽스처 재생·청크 경계·ping·끝 이벤트·끝 이벤트 전 끊김(`UNAVAILABLE` + `detail: "stream_closed"`)·모르는 이벤트 무시) · fetch 래퍼(401 재시도·본문 해시 재계산) · `CitationCard` · 없는 `[n]`은 글자 · 고정 문구 · 접근성(axe 위반 0) | `vitest` + `vitest-axe` |
| 빌드 | SPA 빌드 통과 · 우리 청크(`vendor-*` 제외)에 `dangerouslySetInnerHTML` 없음 · 모든 청크에 `/api/dev/token`·User Pool ID 꼴 문자열 없음 · 산출물에 `config.json` 없음 · `index.html`에 인라인 스크립트 없음(`scripts/check-dist.mjs`) · 리포에 `config.json` 없음(`config.example.json`만) · `src/types`가 계약에서 다시 만든 것과 같음 | CI 잡 `web`(`make web`) |
| `infra/cdk/tests/` | `RqaWeb` 합성: Function URL 리소스 정책 2개 · `AuthType=AWS_IAM` · `RESPONSE_STREAM` · `/api/*` 동작 · 응답 헤더 정책(CSP `connect-src`에 `cognito-idp`) · 사용자 지정 오류 응답 없음 · 배포 Lambda에 `RQA_AUTH_MODE` 없음 · `CognitoCallback` 있음 · `/config.json` 배포 | CDK assertions, `cdk synth` |
| E2E | [1차] 질문 1개 → 단계 → 답 + 카드 · CSV 열림(단계 S8, 배포 뒤 사람이) · [2차] 화면별 1회(Q15) | 가짜 Runtime으로 로컬, 실제는 사람이 배포 뒤 |
| 주입 시험 | HTML·스크립트·링크·이미지를 심은 가짜 조항·답이 화면에서 실행·요청되지 않음 | SPA 컴포넌트 테스트(P07) + promptfoo(Q16) |
| 2차 | 역할별 403(검토함·관리·패턴 승인. `/api/admin/sources`는 admin만, `/api/admin/sources/date-rules`는 reviewer+) · 목록 `limit`·`cursor` · 결정이 INSERT만 · 패치 글 생성(입력 규칙 → 기대 diff) · 수집 결과 필터 = CSV 행 | `TestClient` + PostgreSQL 서비스 컨테이너(마커 `pg`) · `vitest` |

## 15. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-026 | `query_id` 전파 | FastAPI가 만들어 Runtime 본문과 응답 헤더 `X-Query-Id`로 넘긴다 | 3 · 4.1 |
| D-037 | 작업 뒤 배포 확인 | P07 머지 뒤 다음 배포일에 단계 S8과 S0의 POST·SSE(D-102 보정) | 6 · 13 |
| D-043 | 시작일 모름 | `valid_from = "1000-01-01"`은 "시작일 모름"으로 표시 | 2.2 |
| D-054 | 웹 계층 오류 | `error.code` 8종 유지 + 옮기는 표 + 선택 칸 `detail` | 3 · 4.3 |
| D-055 | 현행 판 `valid_to` | `"9999-12-31"` + `final`이면 "현행" | 2.2 · 9 |
| D-057 | 일일 요청 상한 | `web.daily_requests_per_sub: 200`(Q18) | 4.3 · 11 |
| D-059 | `kb = compare` | R07 전까지 `400 INVALID` | 3 · 10 |
| D-063 | `GET /api/clauses` | 1차 `?ver=`만, `?key=&as_of=`는 Q15 | 3 · 10 |
| D-064 | SPA 토큰 | Amplify v6 + `sessionStorage` · access·id 30분 · refresh 8시간 · CSP에 `cognito-idp.{region}.amazonaws.com` | 2.1 · 5 · 6 · 8 |
| D-065 | `/stop` 소유 확인 · 없는 `[n]` | Runtime 세션 헤더 = `sha256(sub + ":" + session_id)` hex · 없는 번호는 글자 | 2.2 · 3 · 4.1 · 8 |
| D-066 | 관리 화면 모델 | 2차는 보기만, `PUT /api/admin/models/{node}`는 R14 | 9 · 10 · 12 |
| D-074 | 모르는 enum 값 | 화면·파서가 실패하지 않는다 | 2.2 · 2.5 · 4.2 · 9 |
| D-078 | 검토 "틀림" | 닫기로 적는다 | 9 |
| D-085 | 2차 화면 수 | 8개(Q15 7 + Q19 1) | 9 |
| D-088 | 배포 워크플로 | `cd.yml` 수동 실행만 | 6 · 11 |
| D-090 | 패턴 승인 | 패치 글·링크·결정 기록까지. 웹은 Git에 쓰지 않는다 | 9.1 · 10 |
| D-091 | 검토함 버튼 실행 | R19(의존 Q09·Q15) | 9 · 10 · 12 |
| D-092 | 채택한 보강안 | GR-29(모르는 값 무시) · GR-33(`sub`는 토큰에서만) · GR-37(일일 상한) | 3 · 4.2 · 8 · 11 |
| D-096 | 웹 세부 | 역할 판정 `require_role()` · Cognito 콜백은 `RqaWeb` 커스텀 리소스 · `/config.json` · 로컬 인증 · 화면 고정 문구 | 1 · 2.6 · 5 · 6 |
| D-099 | 폐지 문서의 판 | 판·조항은 `doc_status = final` + `valid_to = 폐지일` → 카드는 "과거판", 안내는 `notices[]` | 2.2 |
| D-100 | 일과 뒤 기본·Cognito·모델 정본 | Cognito는 `RqaData`(사용자·`sub` 유지) · 모델 ID 정본은 `config/models.yaml`, R14 변경은 다음 배포에서 되돌아감 | 1 · 6 · 9 · 12 |
| D-102 | 정합성 보정 | 오류 옮김 표 정본은 05 7.3절 · 웹은 S3를 읽지 않음 · 웹 번들 · `collected_at`의 `manifest_run_id` · `GET /api/admin/sources/date-rules`(reviewer+)와 `/api/admin/sources`(admin) 분리 · SSE 시간은 웜 기준 · `query_log` 요청당 1행 · SPA는 `BucketDeployment`만 · 배포 확인은 다음 배포일 | 2.6 · 3 · 4 · 6 · 7 · 9 · 10 · 11 · 13 |
| D-169 | 2차 웹 구현 값 | 목록 커서 · 수집 결과 필터 · 검토함 상태 · 구조 변경 정의 · 매니페스트 초안 · 화면 경로·역할 한 곳 | 7 · 9 · 10 |
| D-170 | 수집 검토 줄 | 적재가 `staging/crawl/…/review.jsonl`을 `review.item`에 넣는다(멱등) | 9 |
| D-171 | 응답 계약 | `contracts/api/*.schema.json` + 예시 + 웹 테스트 검사, SPA 타입 생성 | 7 · 10 |
| D-172 | 패턴 승인 구현 값 | `site_code` = 출처 코드 · `rule_hash` · 추출률 · 패치 꼴 · 마이그레이션 `0170` | 9.1 · 10 |
| D-103 | 과도 정리 | `app.feedback` 테이블·API·버튼 삭제(3차 후보, 메모는 `docs/worklog.md`) · 일일 한도는 웹 하나 | 9 · 10 · 11 · 13 |

- 남은 사람 결정: 없음. 사람이 확인할 것은 H-189~H-196(Q15·Q19).

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| Node·npm | 받은 02 §3 SPA Node 20 LTS · 받은 `inputs/setup/aws_setup.md` 6절 WSL Node 22 | Node 24.22.2 고정 · npm 12.2.1 이상 · 떠다니는 태그 금지 · `allowScripts` 사람 확인 | `AGENTS.md` 2.1(리포 정책 우선) |
| 일정 표기 | 받은 10 §5·§9의 날짜 | "배포 확인(단계 S0)"·"Q13에서 확인" | 날짜를 쓰지 않는다(받은 13 §1) |
| 조항 조회 경로 | 받은 P07 1차 `GET /api/clauses?key=…&as_of=…` | 1차 `?ver=`만, `?key=&as_of=`는 Q15. 구현은 필수 | D-063 |
| 웹 계층 오류 코드 | 받은 10 §3-3: `UNAUTHORIZED` · `RUNTIME_UNAVAILABLE` · `RUNTIME_REJECTED` · `STREAM_CLOSED` · `INTERNAL`을 더함 | 8종으로 옮기고 세부는 `detail`. 끊김은 SPA가 `UNAVAILABLE` + `detail: "stream_closed"`로 만든다 | D-054 |
| `/stop` 소유 확인 | 받은 10 §2: 세션과 `sub` 확인은 2차 | 1차부터. Runtime 세션 헤더 값을 `sub`와 묶은 해시로 | D-065 |
| `[n]` 연결 | 본문의 `[n]`을 버튼으로 | `final.citations[].n`에 없는 번호는 글자로 | D-065 |
| 토큰 보관·CSP | Amplify 기본 `localStorage` · `connect-src`는 `'self'`와 Cognito 도메인 | `sessionStorage` + 30분·8시간 · `cognito-idp.{region}.amazonaws.com` 추가 | D-064 |
| 역할 판정 | 1차 `cognito:groups`, 2차에 읽는 claim을 바꿈 | `require_role()`이 처음부터 `rqa_role` → `cognito:groups` 순으로 읽는다. `reviewer+`에 `dev` 포함 | D-096 |
| 콜백·SPA 설정·로컬 인증·고정 문구 | 콜백 언급 없음(스택 의존이 돈다) · "빌드 시 설정 파일·환경 변수", 1차 `BucketDeployment` 또는 CLI · 로컬 인증·고정 문구 없음 | `RqaWeb` 커스텀 리소스 · 배포 때 만드는 `/config.json` + `BucketDeployment` · `RQA_AUTH_MODE=fake`(`RQA_ENV=local`에서만) · 법률 자문 아님·수집 기준일 | D-096 |
| 관리 화면 모델 | 받은 10 §8·§9 `GET·PUT`, 2차 수용 기준 "바꾸면 30초 안에 반영" · 받은 05 §5.1 2차 `ssm:PutParameter` | 2차는 보기만, `PUT`과 권한은 R14 | 받은 판단 B18 · D-066 |
| 패턴 승인 보기 | 받은 10 §8 관리 화면 안 · 받은 P10 "화면에서 승인 → PR 후보 생성" | Q19로 분리(의존 Q15). 패치 글·링크·결정 기록까지 | D-090 |
| 2차 화면 수 | 받은 10 §8 표 7행 · 받은 P10 6묶음 | 8개(개정 비교를 뷰어와 따로 셈 + Q19) | D-085 |
| `kb = compare` | 받은 10 §9는 2차에 dev·admin·기계 클라이언트 허용 | R07 전까지 `400 INVALID` | D-059 |
| 검토함 버튼 실행 · 배포 자동화 | 받은 10 3차에 이름만(받은 14에 작업 없음) · main 머지 때 자동 배포 | R19 · `cd.yml` 수동 실행만 | D-091 · D-088 |
| `query_log` 기록 | 받은 P07 "로그는 query_log 최소 칸"(웹 API가 쓰는 듯 읽힘) | Runtime이 요청당 1행 INSERT(끝 이벤트 종류와 무관). 웹 API는 쓰지 않음 | 받은 09 §8이 프롬프트보다 우선 · D-102 |
| 구현 단위 이름 | 받은 10의 PR 단위 번호 | 구현 조각 WB-01~WB-15, 작업은 P07·Q15·Q19 | D-020 |
| 추가 | 없음 | `X-Query-Id` · SSE 픽스처 공유 · 접근성 자동 검사. 재검토에서 더했던 답변 피드백은 뺐다(D-103) | D-019(재검토에서 채택) |
| Cognito 리소스 스택 | 받은 05 §3.4 `RqaAgent` | `RqaData`(유지 스택) | 사용자·`sub`가 배포 수명과 무관하게 남는다(D-100) |
| 패턴 승인 보기 경로 | 받은 10 §8 관리 화면(`/api/admin/sources`) 안 | `GET /api/admin/sources/date-rules`(reviewer+)로 분리, `/api/admin/sources`는 admin만 | 역할이 다르다(D-102) |
| 화면 명세·산출물 | "이 표를 화면 명세(steering)에 한 줄씩" | 작업 계획의 입력으로 읽는다(기준선이 정본, D-105) | `inputs/README.md` 2절 |

## 확인 필요

배포·설치해 봐야 아는 사실만 둔다. 이 세션에서 확인한 것은 없다(받은 문서 대조만 했다).

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| OAC + Function URL의 POST·SSE 왕복(`x-amz-content-sha256`, 리소스 정책 2개, ping)(H-35) | P07 배포 뒤(단계 S0) | 사람이 `curl`: 403 없이 SSE, 웜 기준(직전 질문 뒤 5분 안, NFR-PERF-02)으로 첫 바이트 1초 안, `meta`·첫 `stage` 5초 안(D-102) |
| `/api/*`의 `AllViewerExceptHostHeader` 필요 여부, 첫 `stage`가 한꺼번에 오는지(버퍼링), LWA 설정 값(`AWS_LWA_INVOKE_MODE`) 등 받은 문서 기준으로 적은 AWS 사실(H-35) | P07 배포 뒤(단계 S0·S8) | 정책 있음·없음으로 각 1회 · 브라우저 질문 1개. 버퍼링이면 압축·스트리밍 설정 확인 → 안 되면 `final`만 |
| Amplify v6에서 토큰 저장소를 `sessionStorage`로 바꾸는 API 이름, 토큰 갱신이 부르는 호스트(`cognito-idp.{region}.amazonaws.com`), 이 CSP에서 로그인·갱신이 되는지(H-35) | P07(설치) · 배포 뒤(단계 S8) | 설치한 버전 문서로 확인. 배포 뒤 30분 넘겨 질문 1개(갱신 뒤 성공). 막히면 `connect-src`를 고친다 |
| `CognitoCallback`이 전체 속성을 보존하고 콜백을 더하는지, `Source.jsonData`가 다른 스택의 값을 풀어 쓰는지(H-35) | P07(synth) · 배포 뒤 | 로그인 왕복 1회 · `/config.json` 내용 확인. 안 되면 context `web_origin` 폴백 |
| Runtime 세션 헤더가 64자 hex 값을 받는지 · `StopRuntimeSession`의 Bearer 호출 · 다른 사용자의 `/stop`이 닿지 않는지(H-34) | P06·P07 배포 뒤(사람) | 사용자 2명으로 같은 `session_id`에 `/stop` |
| SPA 라이브러리가 Node 24.22.2에서 설치·빌드되는지, `allowScripts`가 필요한 의존성 | P07 | `npm ci` + 빌드. 필요한 항목은 사람이 확인 뒤 승인 |
| `rqa_role`을 Pre-token Lambda로 넣을지, `cognito:groups`로 Cedar 비교가 되는지(H-42) | Q13 | 정책 엔진에서 시험(받은 05 §3.4) |
| 2차 화면 E2E·접근성·패턴 승인에서 패치 글이 나오는지(H-46) | Q15 · Q19 배포 뒤(사람) | 화면별 1회 |

## 수용 기준

- [ ] [1차] P07: 웹 API 6개가 `05-contracts.md` 9.1절 경로와 같고 `/api/docs`가 뜬다. `kb = compare`는 `400 INVALID`다(D-059).
- [ ] [1차] P07: 가짜 Runtime으로 SSE 순서(`: ping` → `stage`(`query`, `start`) → `meta` → `stage`… → `final`)·ping·401·결과 CSV(머리 18칸·BOM·17·18칸 빈 값) 테스트가 통과하고, `contracts/examples/sse/`의 다섯 경우가 API 테스트와 SPA 파서 테스트에서 같은 파일로 재생된다.
- [ ] [1차] P07: 로컬 `uvicorn` 가짜 모드에서 `curl -N -X POST …/api/chat` 결과가 `event: stage`(`query`), `meta`, `stage`…, `final` 순서로 나오고 응답 헤더에 `X-Query-Id`가 있다.
- [ ] [1차] P07: 웹 계층 오류가 `05-contracts.md` 7.3절 표대로 8종 코드로만 나간다(행마다 테스트 1개). 역할 순위 테스트가 통과한다(`dev`는 `reviewer+` 통과, `rqa_role` claim이 그룹보다 우선, 그룹 없음은 `user`).
- [ ] [1차] P07: `/stop`이 `sub`와 묶은 세션 헤더 값을 쓰고(다른 `sub`는 다른 값), 중단 버튼이 `/stop`을 부르며 화면이 `stopped`가 된다(가짜 Runtime).
- [ ] [1차] P07: SPA 빌드가 성공하고 산출물에 `dangerouslySetInnerHTML`이 없으며(grep), 토큰이 `sessionStorage`에만 있고, Node 24.22.2 고정(`.nvmrc`·Dockerfile·CI)이다.
- [ ] [1차] P07: 401 뒤 토큰 갱신·본문 해시 재계산·1회 재시도가 테스트로 돈다. 없는 `[n]`은 글자로 남고, 고정 문구가 보이며, 접근성 자동 검사 위반이 0이다.
- [ ] [1차] P07: `make check`와 SPA 빌드, CI 잡 `web`이 통과한다.
- [ ] [1차] P07: `cdk synth`에 `RqaWeb`가 포함되고 리소스 정책 2개·`RESPONSE_STREAM`·`AuthType=AWS_IAM`·CSP `connect-src`·`CognitoCallback`·`/config.json`·배포 Lambda에 `RQA_AUTH_MODE` 없음이 assertions를 통과한다. 리포에 실제 값의 `config.json`이 없다.
- [ ] [1차] P07 배포 뒤(사람, H-35): CloudFront 경유 POST 1회가 403 없이 SSE를 받고 Function URL 직접 호출은 거부된다. 브라우저 로그인 → 질문 1개 → 단계 표시 → 답 + 카드, `[n]`을 누르면 카드로 포커스가 간다. 결과 CSV가 엑셀에서 한글 깨짐 없이 열린다.
- [ ] [2차] Q15: 화면별 E2E 1회가 돌고 접근성 자동 검사가 통과한다. `reviewer+`가 아닌 사용자는 검토함 API가 403이다(H-46).
- [ ] [2차] Q15: 수집 결과 화면의 필터 결과와 CSV 행이 같다. DIFF가 `[-]`·`[+]` 기호와 색을 같이 쓰고 "현행" 칩이 규칙대로만 붙는다.
- [ ] [2차] Q15: 검토 결정이 `review.decision`에만 쌓이고 kg·레지스트리는 그대로다. 관리 화면은 모델을 보기만 하고 `PUT` 경로가 없다(D-066). `/api/feedback` 경로와 `app.feedback` 테이블이 없다(D-103).
- [ ] [2차] Q19: 패턴 승인 화면이 `GET /api/admin/sources/date-rules`(reviewer+)로 `date_rules` 초안·승인 상태·추출률을 보여주고(`/api/admin/sources`는 admin만), 승인하면 패치 글·PR 설명 글·결정 기록이 나온다. 웹은 Git에 쓰지 않는다(D-090).
- [ ] [3차] R13~R15 · R19: 각각 12절 표의 "끝났다는 증거"를 만족하고, 더한 경로가 `05-contracts.md` 장부에 있다.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
