# 01 범위와 단계 (개발 관점)

> 목적: 브리프의 범위 3단을 **만들 기능 목록**과 **단계 S0~S9의 끝났다는 증거**로 바꾼다. 1차는 한 사이클을 끝까지 돌리고, 2차는 덧붙이기만 한다.

| 이 문서로 정하는 것 | 정하지 않는 것 |
|---|---|
| 영역별 1차/2차 기능 목록(기능 ID), S0~S9와 대응, 단계별 수용 기준(1차·2차), 1차→2차에서 바뀌지 않는 계약 목록 | 기능의 구현 방법(→ 06~11), 데이터·계약 본문(→ 03·04), 인프라(→ 05), 일정·인원 배정(동률 몫) |

관련 결정: 운영-R17·R18·R19 · 수집-R12 · 적재-R10·R19 · 그래프-R2 · 에이전트-R10·R11·R15 · 웹-R5·R7 · 운영-R15

표기: `[1차]` 꼭(한 사이클) · `[2차]` 정교화·간단한 프로덕션 · 3차는 이름만 · `(제안)` · `(확인 필요)`.

---

## 0. 결론

- 1차 = 단계마다 핵심 요소를 **한 번씩** 경험: 수집 → 날짜·결과 CSV → 파싱 → 적재·KB → 그래프 3간선 → 에이전트(도구 3개) → 웹(채팅·CSV) → 평가.
- 1차의 ID·스키마·폴더·API·리소스 이름은 v10 본 설계와 같다. 2차는 **새 필드·새 테이블 행·새 리소스·새 도구**만 더한다(10절 목록).
- 단계 S0~S9는 1차·2차 모두 같은 번호를 쓴다. 단계마다 1차 증거를 먼저 통과하고, 2차는 같은 단계의 2차 증거를 더한다.

---

## 1. 영역별 기능 목록

기능 ID는 `F{단계}-{번호}`(제안). 담당 문서 = 구현 세부를 쓰는 문서.

### 1.1 수집 (S1) — 담당 06

| ID | 기능 | 단계 |
|---|---|---|
| F1-01 | 입력 CSV(`1차 수집 대상.csv` → `config/s1_sample.csv` 표본 29~50건)를 `manifests/input/`에 올리고 수집 SF를 `manual`로 실행 | [1차] |
| F1-02 | 수집 SF: 대상 목록 → 출처별 탐색(API·HTTP Lambda) → 문서별 Distributed Map 다운로드 | [1차] |
| F1-03 | 파일 검사(시그니처·HTML 위장·크기·열림·압축 폭탄) → 격리 `raw/_quarantine/` | [1차] |
| F1-04 | 파일 해시 + 내용 해시(출처별 정규화)로 NEW·CHANGED·UNCHANGED 판정 | [1차] |
| F1-05 | `raw/` 원문 + `.meta.json`, 레지스트리 트랜잭션(VER + LATEST), 결과 행(RES)·실행 요약(RUN) | [1차] |
| F1-06 | 브라우저가 필요한 사이트는 사람이 받아 `raw/`에 넣고 같은 해시·레지스트리 단계를 태움(`collector.stage=manual`) | [1차] |
| F1-07 | 매니페스트 생성 → 적재 SF `StartExecution.sync` | [1차] |
| F1-08 | `kind` 판정(regulation·list_page·not_a_regulation·version_of), 차단 패턴 → BLOCKED | [1차] |
| F1-09 | robots.txt·요청 간격·User-Agent 준수, 같은 호스트 연속 2회 실패면 남은 요청 생략 | [1차] |
| F1-21 | Playwright 컨테이너 Lambda | [2차] |
| F1-22 | 가짜 개정·차단 대응 전부(2,000자/20%, 과거 해시 복귀, same_label_changed, 허브 1회, 첨부 키) | [2차] |
| F1-23 | 247건 전체 날짜 식별 | [2차] |
| F1-24 | EventBridge Scheduler 매일 1회, 조건부 요청(304), 신선도·탐색 급감 지표 | [2차] |
| F1-25 | Harness 수집 에이전트(12/9 결과로) | [2차] |
| — | 후보 탐색(S3 단계), A2A | 3차 |

### 1.2 날짜·결과 CSV (S2) — 담당 06

| ID | 기능 | 단계 |
|---|---|---|
| F2-01 | `sources.yaml` `date_rules`(사람이 PR로 `approved: true`한 패턴만) | [1차] |
| F2-02 | 날짜 근거 계층 `date_basis`(api_field → … → collection) + `date_snippet` + `confidence` | [1차] |
| F2-03 | 날짜 안전장치 4개(달력·1950년 이후·수집일 뒤 날짜 제한·일월 모호 꼴 거부), `check_needed` 코드 | [1차] |
| F2-04 | 판 이력 = 레지스트리 판 목록 + 유효 구간(`valid_from`·`valid_to`·`window_state`) | [1차] |
| F2-05 | 결과 CSV 18칸(`reason_summary`·`reason_quote`는 빈 값), UTF-8 BOM, `GET /api/collect/results.csv` | [1차] |
| F2-21 | 사유 요약(LLM) + 인용 대조(8자 이상) + 다른 호출 검증(CORRECT·WRONG·UNSURE) | [2차] |
| F2-22 | 날짜 패턴 승인 화면, 수집 결과 화면(`GET /api/collect/results`) | [2차] |
| — | 개정 중요도 | 3차 |

### 1.3 파싱 (S3) — 담당 07

| ID | 기능 | 단계 |
|---|---|---|
| F3-01 | 형식 우선순위 `[api, hwpx, pdf, hwp]` 중 1개만 판으로 | [1차] |
| F3-02 | 어댑터: 법령·행정규칙 API XML, eCFR XML, kordoc(HWP5·HWPX·PDF), pdfplumber(쪽별 글자 수·대체) → `blocks.json` | [1차] |
| F3-03 | 분할 규칙 5종(WHO·EMA·FDA·법령·식약처) + 공통(머리글·표·별표·부칙 시행일) → `clauses.json`, `clause_key` 정규화(`clause_rules.yaml`) | [1차] |
| F3-04 | 품질 검사: 조항 수·번호 연속·빈 조항·누락 검사(coverage), `report.json`, 스키마 검사 2회 | [1차] |
| F3-05 | 미달 → `staging/review/` 항목(parse_below·rules_mismatch 등), 흐름은 계속 | [1차] |
| F3-06 | 파서 버전 고정, `parser_version` 경로·필드 | [1차] |
| F3-21 | 스캔 쪽 Textract(페이지 단위, `_ocr/` 재사용) | [2차] |
| F3-22 | 표 → 행 규칙 전부, 신구조문 대비표 판정, 개요식 번호·parts_only, 작은 규칙 | [2차] |
| F3-23 | 파싱 골든셋 CI(parse-ci, AWS 없이, `_ocr` 픽스처) | [2차] |
| F3-24 | 일반 규칙 대체 경로(`method: baseline`) 자동 전환 | [2차] (1차는 수동 재실행, 제안) |
| — | 파서 비교 실습 | 3차 |

### 1.4 적재 (S4) — 담당 07

| ID | 기능 | 단계 |
|---|---|---|
| F4-01 | 적재 SF: 매니페스트 검사 → 잠금(DynamoDB, 만료 시각) → 계정 검사(`sts` vs `target_account`) | [1차] |
| F4-02 | Map A(판마다 파싱, 동시 5) → ResultWriter `staging/parse/` | [1차] |
| F4-03 | Glue `rqa-load` 1개: `meta.clause` upsert · `kg` 3간선 · `review.item` INSERT · 판 판정 → 레지스트리 · `curated/kb/` 조각 + `.metadata.json` | [1차] |
| F4-04 | 건수 게이트(출처별 조항 수 10% 넘게 감소면 KB 수집 안 함) | [1차] (제안: 1차부터 — 원문 적재-R19 장치 중 가장 싸고 결정적) |
| F4-05 | KB 수집 1회(`StartIngestionJob` + Wait 루프), `ingested_at` 체크포인트, 잠금 해제, `result_code` | [1차] |
| F4-06 | 무효화(`action: invalidate` → 레지스트리 invalid · curated 삭제 · KB 수집 · `meta.clause`·`kg.node` doc_status=invalid) | [1차] |
| F4-07 | KB 적재 후 스모크(실패 0 · 자기 조각 1위 · 기관별 표본 질의 6개) | [1차] |
| F4-21 | Map B(조항 비교 → LLM 분류·요약 → `meta.clause_change`) | [2차] |
| F4-22 | Glue 3종 분리(kg-propose·abox-load·curated-build) | [2차] |
| F4-23 | 적재 게이트 나머지(변경분만 쓰기, 적재 지문, 일일 한도 실패), Guardrails G3 | [2차] |
| F4-24 | 개정 알림 SNS(실질 변경만), 무효화 정리(사슬 다시 잇기·정정 알림) | [2차] |
| — | S3 Tables 이력, 비교 KB(S3 Vectors) | 3차 |

### 1.5 벡터 DB·검색 (S4·S6) — 담당 07·09

| ID | 기능 | 단계 |
|---|---|---|
| F6-01 | Bedrock KB 메인: Aurora pgvector, Titan V2 1024, 청킹 NONE, HYBRID | [1차] |
| F6-02 | 메타데이터 필터(기관·doc_type) + 시간·상태 필터를 도구가 강제 | [1차] |
| F6-03 | `clause_ver_id`로 조각 묶기 → 상위 k 조항 | [1차] |
| F6-21 | 번역 질의(원문 + 번역 Retrieve 2번), 기관 필터 k 미만 재검색 | [2차] |
| F6-22 | 도쿄 Cohere Rerank 3.5, `rerank_fallback` | [2차] |
| F6-23 | 근접 중복 접기(`dup_group`), `codes` 필터 | [2차] |
| — | 임베딩·KB 비교 | 3차 |

### 1.6 그래프 (S5) — 담당 08

| ID | 기능 | 단계 |
|---|---|---|
| F5-01 | `kg.node`(Regulation·RegulationVersion·Clause) + `kg.edge` HAS_VERSION·HAS_CLAUSE·SUPERSEDES(같은 clause_key, 판 날짜 순) | [1차] |
| F5-02 | TBox 검증 게이트(모르는 라벨·중복 ID·끊긴 간선·evidence 없음 = 0), `kg/presence.json` | [1차] |
| F5-03 | 도구 `revision_chain` 1개 | [1차] |
| F5-21 | YAML TBox + `tbox.py` 그래프 지도, `kg_schema.yaml` enabled 스위치 | [2차] (1차는 YAML 최소본만, 제안) |
| F5-22 | 간선 ISSUED_BY·REPLACES·REFERENCES·ABOUT, 판→판 SUPERSEDES, Agency·Topic·ExternalRef 노드 | [2차] |
| F5-23 | 그래프 도구 5종(describe_graph·find_anchor·graph_neighbors·traverse + revision_chain), 판 유효 구간 전부, 줄어듦 가드 | [2차] |
| — | EQUIVALENT_TO, 되돌리기 | 3차 |

### 1.7 에이전트 (S6·S7) — 담당 09

| ID | 기능 | 단계 |
|---|---|---|
| F7-01 | AgentCore Runtime 위 Strands 에이전트 1개, JWT 인바운드(Cognito) | [1차] |
| F7-02 | 질의 처리(번역 검색어·필터 추출: as_of·agency·doc_type·include_draft) | [1차] |
| F7-03 | 도구 3개(`search_clauses`·`get_clause`·`revision_chain`) = 프로세스 안 함수, 봉투·오류 코드는 04 문서 그대로 | [1차] |
| F7-04 | 조합(구조화 출력) → 인용 검증(코드: 반환 집합·판 유효·원문 일치) → "찾을 수 없음" | [1차] |
| F7-05 | 상한(도구 호출·LLM 호출·60초), `cannot_answer_reason`, `app.query_log` 비동기 기록 | [1차] |
| F7-21 | Strands Graph 6노드(질의·라우터·평가·조합·인용 검증·사람 확인), 재검색 ≤ 2 | [2차] |
| F7-22 | Gateway(MCP) + Policy(Cedar P1~P5), 도구 10종 Lambda 2개 | [2차] |
| F7-23 | Guardrails G1·G2, Memory, Prompt Management, 호출 예산 전부 | [2차] |
| — | 모델 비교, 온라인 평가, A2A | 3차 |

### 1.8 웹 (S8) — 담당 10

| ID | 기능 | 단계 |
|---|---|---|
| F8-01 | CloudFront + S3 SPA + FastAPI Lambda(Function URL, SSE) + Cognito Hosted UI | [1차] |
| F8-02 | 채팅 화면: 단계 표시(stage), 답(final), 인용 카드, "찾을 수 없음", 중단 | [1차] |
| F8-03 | 결과 CSV 내려받기 화면(버튼 하나) | [1차] |
| F8-04 | API: `GET /api/health` · `GET /api/auth/me` · `POST /api/chat` · `POST /api/chat/{session_id}/stop` · `GET /api/collect/results.csv` · `GET /api/clauses?ver=`(인용 카드 원문, 선택) — 정본 10 문서 | [1차] |
| F8-21 | 조항 뷰어·개정 비교, 검토함, 평가 대시보드, 수집 결과 화면, 관리(모델·수집 대상) | [2차] |
| — | 업로드, 모델 관리 고도화 | 3차 |

### 1.9 평가 (S9) — 담당 11

| ID | 기능 | 단계 |
|---|---|---|
| F9-01 | Q&A 골든셋 10~20문항(+ 답 없음 2~3), `check_gold.py` 인용문 존재 검사 | [1차] |
| F9-02 | 지표 r@5 · r@30 · 인용 정확도 + LLM 채점(정확성·근거성, Opus) 스크립트 1개 → `app.eval_run`·`eval_item` | [1차] |
| F9-03 | 날짜 골든셋 20건 대조(날짜 일치 + `date_snippet`이 원문에 있음) | [1차] |
| F9-21 | 지표 전부(언어별·유형별·엄격/관대, MRR·doc@5, 그래프 인용률), promptfoo 인젝션 20~30, CI 게이트 | [2차] |
| — | 온라인 평가 | 3차 |

### 1.10 운영·IaC (S0) — 담당 05·11

| ID | 기능 | 단계 |
|---|---|---|
| F0-01 | CDK 스택 6개(Security·Network·Data·Agent·Ingest·Web), 수동 배포(WSL) | [1차] |
| F0-02 | CloudWatch 기본 로그(14일), 요청당 JSON 로그 한 줄(EMF), Budgets(콘솔) | [1차] |
| F0-03 | `docs/worklog.md` 4칸 작업 로그, `db/migrations` 롤백 짝 | [1차] |
| F0-21 | ObservabilityStack(대시보드·알람·운영 SNS) | [2차] |
| F0-22 | GitHub Actions(PR: gitleaks·synth+cdk-nag·parse-ci / main: 배포·평가), OIDC 역할 2개 | [2차] |
| F0-23 | 권한 경계 부트스트랩, 반출 스크립트, 운영 멈춤 장치 전부 | [2차] |
| — | 비용 레이어(L0~L8)·로컬 | 3차 |

---

## 2. 단계 S0~S9 ↔ 기능 ↔ 수용 기준

원문 단계 표(a9_09, 운영-R19)를 1차/2차로 나눴다. 기준 숫자는 모두 시작값(추정).

| 단계 | 1차 기능 | 1차 끝났다는 증거 | 2차에 더하는 증거 |
|---|---|---|---|
| S0 계정·기반 | F0-01·02 | Haiku 5.5·Sonnet 5.5·Titan V2 각 1회 호출 성공 · 스택 6개 배포 시간 기록 · CloudFront 경유 POST·SSE 왕복 1회 · `cdk synth`가 `allowed_accounts` 밖 계정에서 실패 | 도쿄 Rerank 1회 · RqaObservability 배포 · OIDC 역할로 `cdk diff` 1회 |
| S1 수집 | F1-01~09 | 기관 8개 층 모두 1건 이상 `raw/`에 있음 · 입력 행마다 레지스트리 결과 행 `RES#{run_id}#{site_code}`(CSV `status` 값 포함) · 같은 매니페스트로 적재 2회 → 건수 동일 | 247건 탐색 · Playwright 사이트 자동 수집 · Scheduler 1회 실행 · 신선도 지표 |
| S2 날짜·CSV | F2-01~05 | 표본 행 CSV가 내려받아지고 모든 행에 날짜 또는 `check_needed` · 18칸 순서 일치(스키마 검사) · 엑셀에서 한글 정상 | `reason_summary` 인용 대조 통과율 ≥ 70% · 247행 CSV |
| S3 파싱 | F3-01~06 | regulation 문서마다 `clauses.json`·`report.json`이 있고 스키마 통과 · `report.coverage.missing`이 기록됨 · 미달 문서는 `review.item`에 있음 | Textract 스캔 쪽 1건 · parse-ci가 PR에서 돎 · 파싱 골든셋 경계 F1 ≥ 0.95(목표) |
| S4 적재·KB | F4-01~07, F6-01~03 | KB 적재 후 스모크 통과(실패 문서 0 · 표본 조각 10개 자기 1위 · 기관별 표본 질의 6개 결과 있음) · 숫자 필터 + HYBRID Retrieve 1회 · 무효화 1건이 검색에서 빠짐 | `meta.clause_change` 행 · Glue 3종 순서 실행 · 개정 알림 메일 1통(실질 변경만) |
| S5 그래프 | F5-01~03 | TBox 게이트 0건 · `kg/presence.json` 생성 · 개정 전후 쌍 문서 1개의 `revision_chain`이 판 2개 이상을 돌려줌 | 필수 간선 5종 · REFERENCES·ABOUT 표본 20건 정밀도(0.9·0.8) · 도구 5종 |
| S6 검색·도구 | F7-03, F6-02~03 | 도구 3개마다 정상 1회·0건 1회(`not_confirmed=true`) 응답 · r@5·r@30 첫 측정 기록 | 도구 10종 단독 호출 · 번역 질의·리랭크 전후 r@5 · `rerank_fallback` 비율 |
| S7 에이전트 | F7-01~05 | 유형 3종(조항 검색·개정 이력·기관 비교)에 각 1개씩 인용이 붙은 답 · 답 없음 문항에 `cannot_answer=true` · `app.query_log` 행 생김 | 유형 4종(영향도 포함) · 라우터 도구 재현율 ≥ 0.85, 평균 호출 ≤ 3 · Cedar 허용/거부 시험 |
| S8 웹 | F8-01~04 | 브라우저에서 로그인 → 질문 1개 → 단계 표시 → 답·인용 카드 · CSV 파일이 열림 · Function URL 직접 호출은 403 | 화면 8개 · 검토함 결정 기록 · 평가 대시보드 |
| S9 평가 | F9-01~03 | 골든셋 실행 1회가 `app.eval_run`·`eval_item`에 기록 · r@5·인용 정확도·LLM 채점 점수 · 날짜 골든셋 20건 대조 결과 · 08번 탭 수치 기록 틀의 그날 칸 | CI 게이트(main 머지) · promptfoo 결과 · 신뢰구간 |

1차 S7 유형에서 "영향도"를 뺀 이유: 영향도는 `compare_versions`·`graph_neighbors`가 필요하고 둘 다 2차 도구다(제안). "시점 질의"는 `get_clause(as_of)`로 1차에서 된다 → S7 1차 증거에 넣어도 된다(09 문서가 정함).

### 2.1 막힐 때 (원문 a9_09 그대로)

리허설 2시간, 현장 30분 넘게 막히면 그 단계 표의 "그래도 안 되면"으로 가고 다음 단계로 넘어간다. 1차에서 먼저 내려놓는 것: 표본을 기관당 6 → 3건(29건), 무효화(F4-06), 건수 게이트(F4-04). 내려놓은 것은 `docs/worklog.md`에 남긴다.

---

## 3. 1차 → 2차에서 바뀌지 않아야 하는 계약

2차 작업은 아래를 **고치지 않고 더하기만** 한다. 고쳐야 하면 MAJOR 버전 + 동률 확인.

| 계약 | 정본 위치 | 1차 상태 |
|---|---|---|
| ID: `clause_key`·`clause_ver_id`·`version_id`(`.r2`)·`text_sha`·`file_sha`·`content_hash`·`parser_version`·`run_id`·노드 ID | 03 문서 6절 | 고정 |
| S3 접두사·파일 이름(`raw/…/{file_sha}`, `parsed/…/{parser_version}/`, `curated/kb/` 이름 규칙, `manifests/{run_id}.json`) | 03 문서 1절 | 고정 |
| 레지스트리 키 `DOC#…`/`VER#…`/`LATEST`/`DOC`/`RES#…`/`RUN#…`/`LOCK#INGEST`, GSI1·GSI2 | 03 문서 2절 | 고정 |
| Aurora 스키마·테이블·컬럼 이름(1차에 모든 테이블 생성) | 03 문서 3절 | 고정(2차는 컬럼 추가만) |
| DB 사용자 5개·시크릿 이름 | 03 문서 4절 | 고정 |
| KB `.metadata.json` 필드 15개 + `trust` | 03 문서 5절 | 고정(2차는 `codes`·`dup_group` 추가) |
| JSON 계약 `schema_version: 1.0` (manifest·blocks·clauses·report·collect_result·sse_events·compose_output·envelope·tool_outputs) | 04 문서 | 고정 |
| 도구 이름·인자 이름(`search_clauses`·`get_clause`·`revision_chain`) — 2차 Gateway 타깃 `rqa-tools-search`·`rqa-tools-graph` | 04 문서 9절 | 고정 |
| 오류 코드 8종, `cannot_answer_reason` 5종, SSE 이벤트 5종 + ping | 02·04 문서 | 고정 |
| 웹 API 경로 `/api/...`(1차 6개), 요청 `{question, session_id, as_of?, kb?}`, 토큰 헤더 `X-Auth-Token` + `x-amz-content-sha256` | 10 문서 | 고정 |
| 인증 사슬: SPA → FastAPI(X-Auth-Token) → Runtime(Authorization: Bearer, JWT 인바운드) | 05·10 문서 | 고정(2차에 Gateway가 같은 토큰) |
| 결과 CSV 18칸 순서 | 04 문서 5절 | 고정 |
| 저장소 폴더 정본 트리, `rqa_common` 모듈 이름·공개 함수 | 02 문서 | 고정 |
| 리소스 이름(스택 7개, `rqa-*` 역할·함수·시크릿·SSM 경로) | 05 문서 | 고정 |
| 그래프 간선 이름(HAS_VERSION·HAS_CLAUSE·SUPERSEDES)과 idRule | 03·08 문서 | 고정 |

---

## 4. 3차 (이름만)

후보 탐색(S3 단계)·A2A · 개정 중요도 · 파서 비교 실습 · S3 Tables 이력·비교 KB(S3 Vectors) · 임베딩·KB 비교 · EQUIVALENT_TO·그래프 되돌리기 · 모델 비교·온라인 평가 · 업로드·모델 관리 · 비용 레이어·로컬(동률 혼자, 이후).
