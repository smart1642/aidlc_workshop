# 02 Requirements — 기능·비기능 요구 (1차)

> 근거: 원문 a9_03_collect "1차 수집 시나리오"(FR1~FR8·NFR1), a9_05·a9_06(Q&A·웹), a9_08(평가·운영). 브리프 3절의 1차 칸과 어긋나는 원문 항목은 "1차 조정"으로 표시했다. 숫자는 모두 시작값(추정)이다.

## 1. 수집 시나리오 (원문 FR1~FR8 · NFR1)

| ID | 요구 | 1차에서 | 담당 단위 |
|---|---|---|---|
| FR1 CSV 올리기 | `1차 수집 대상.csv`(247행, site_code·URL)를 S3 `manifests/input/`에 CLI로 올리고 수집 SF를 `manual`로 실행. 웹 업로드는 이후 | 표본 CSV(`config/s1_sample.csv`, 29~50행)로 실행 | U1 |
| FR2 날짜·개정 이력 | 규칙(코드)이 제정일·시행일·개정일을 뽑고 근거를 함께 남김. 이력은 레지스트리 판 목록 + 유효 구간 | 그대로 | U1 |
| FR3 사유 요약 | 기관이 쓴 개정 이유 또는 조항 변경 요약을 LLM이 1~2줄로, 인용 대조 뒤에만 | **1차 조정**: `reason_summary`·`reason_quote` 칸은 비움(2차) | — |
| FR4 웹 검토 | 수집 결과 화면(행마다 날짜·근거·확인 필요, 판 이력) | **1차 조정**: 화면은 2차. 1차는 결과 CSV 내려받기만 | — |
| FR5 결과 CSV | `GET /api/collect/results.csv` — web-api가 레지스트리와 Aurora를 읽어 요청 때 만듦(새 Lambda·역할 없음) | 그대로 | U1(생성 함수) · U4(API) |
| FR6 출처 | `source_url` + 읽은 글 `date_snippet` | 그대로 | U1 |
| FR7 못 찾으면 비우고 계속 | 빈 값 + `check_needed` 사유 코드. 문서 하나의 실패가 전체를 멈추지 않음 | 그대로 | U1 |
| FR8 패턴 먼저 확인 | `sources.yaml` `date_rules` 초안 → 사람이 PR로 승인 → 승인된 패턴만 사용 | 그대로 | U1 |
| NFR1 첨부는 필요할 때만 | 화면 칸·API 필드·파일 이름으로 날짜가 나오면 첨부 본문은 읽지 않음(조항까지 적재하는 문서는 예외) | 그대로 | U1 |

수집 보조 요구

| ID | 요구 | 담당 |
|---|---|---|
| FR-C1 표본 | 기관 8개 층, 기관마다 6건(6 이하면 전부), 기타 8곳은 곳마다 1건 = 50건. 모자라면 기관당 3건(29건). `site_code` 순 등간격·고정 시작점(같은 입력 → 같은 목록). 기관마다 목록 페이지 1건·개정 전후 판 문서 1건 포함 | U1 |
| FR-C2 저장 | 원문은 `raw/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json`, 실행은 `manifests/{run_id}.json`, 문서·판 상태는 DynamoDB 레지스트리 | U1 |
| FR-C3 변경 판단 | 출처별 정규화 뒤 내용 해시로 NEW·CHANGED·UNCHANGED, 그 밖에 BLOCKED·NOT_FOUND·ERROR 등 | U1 |
| FR-C4 손 수집 | 브라우저가 필요한 문서는 사람이 받아 `raw/`에 넣고 레지스트리에 수동 수집으로 표시 | U1 |
| FR-C5 kind | 행마다 regulation · list_page · not_a_regulation · version_of를 먼저 가름. list_page는 판·KB·그래프 대상 아님 | U1 |
| FR-C6 근거 계층 | `date_basis`: api_field → text_effective → page_field → text → file_name → collection. 수집일까지 내려가면 시행일 칸을 비우고 `collection_only` | U1 |

## 2. 파싱·적재·검색 요구

| ID | 요구 | 담당 |
|---|---|---|
| FR-P1 | 표본 중 kind = regulation 문서를 조항으로 분할: 법령·행정규칙 API XML, kordoc(HWP·HWPX·PDF), pdfplumber(PDF) | U1 |
| FR-P2 | 출력 `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/{blocks,clauses,report}.json`, 스키마 통과 | U1 |
| FR-P3 | `report.json`에 조항 수·기대 대비·누락(missing·moved·known)·스키마 결과. 기대의 절반 미만이면 일반 규칙으로 다시 분할하고 검토 표시 | U1 |
| FR-L1 | 적재 SF: Map A(파싱) → Glue `rqa-load`(meta.clause · kg 간선 3종 · `curated/kb/` + 메타데이터 사이드카) → KB 수집 1회 | U2 |
| FR-L3 | 건수 게이트: 출처별 조항 수가 직전보다 10% 넘게 줄면 KB 수집을 부르지 않는다 (01_scope_and_phases F4-04, 1차 포함은 제안) | U2 |
| FR-L2 | 판 유효 구간: 시작일 = 시행일 → 발행일 → 발행 기준 판 날짜(수집일 안 씀), 반열림 구간. 구간 겹침 0 · 현행 판 1개 | U2 |
| FR-K1 | Bedrock KB(Aurora pgvector, HYBRID), 임베딩 Titan V2, 메타데이터 필터 `valid_from ≤ as_of < valid_to AND doc_status = final`(YYYYMMDD 정수, 현행 99991231), 기관 필터 | U2 |
| FR-G1 | `kg.node`·`kg.edge`에 HAS_VERSION · HAS_CLAUSE · SUPERSEDES, 개정 사슬 조회 | U2 |

## 3. Q&A 요구

| ID | 요구 | 담당 |
|---|---|---|
| QA-1 | 질문 → 근거 조항(`clause_ver_id`·판·출처 URL)이 붙은 답 | U3 |
| QA-2 | 질의 처리: 한·영 검색어 생성, `as_of`·기관·문서 유형 필터 값만 추출. 시간·상태 조건은 도구 코드가 붙임 | U3 |
| QA-3 | 도구 3개: `search_clauses`(KB 검색, 기관 필터 결과가 모자라면 기관 필터만 빼고 1회 재검색) · `get_clause`(Aurora 조항 원문) · `revision_chain`(개정 사슬) | U3 |
| QA-4 | 인용 검증(코드): 답의 인용문이 조항 원문에 정규화 후 그대로 있어야 함. 탈락 인용은 버리고, 남는 근거가 없으면 `cannot_answer` + 사유 | U3 |
| QA-5 | 질문 유형 3종: 조항 검색 · 개정 이력 · 기관 비교(기관별 `search_clauses`). 영향도는 2차(필요 도구가 2차). 시점 질의는 `get_clause(as_of)`로 가능 (01_scope_and_phases 기준, 제안) | U3 |
| QA-6 | 웹: `POST /api/chat` → SSE `meta`·`stage`·`final`·`abort`·`error` + ping. 단계만 실시간, 답은 인용 검증 뒤 `final` 한 번 | U4 |
| QA-7 | 인용 카드: 판(version_id)·시행일·공포일·출처 링크, "현행"은 valid_to = 99991231이고 doc_status = final일 때만 | U4 |
| QA-8 | 로그인: Cognito. Runtime은 JWT 인바운드(동률 확인 항목) | U3·U4 |

## 4. 평가 요구

| ID | 요구 | 담당 |
|---|---|---|
| EV-1 | Q&A 골든셋 10~20문항(+ 답 없음 2~3) — r@5 · 인용 정확도(엄격·관대) | U3 |
| EV-2 | 골든셋 인용문 존재 검사 통과 문항만 점수에 | U3 |
| EV-3 | LLM 채점 스크립트 1개: 정확성 · 근거성 | U3 |
| EV-4 | 날짜 골든셋 20건: 날짜 일치 + `date_snippet`이 받은 원문에 있음 | U1 |
| EV-5 | 결과는 Aurora `app.eval_run`·`eval_item` + 파일, 수치는 "단계별 수치 기록 틀"에 | U3 |

## 5. 비기능 요구

| ID | 요구 | 기준(시작값) |
|---|---|---|
| NFR-1 리전 | 서울(ap-northeast-2). 리랭크만 도쿄(1차는 리랭크 안 씀) | — |
| NFR-2 비용 | 서버리스, 안 쓸 때 거의 0. NAT·인터페이스 엔드포인트 0, Aurora 최소 0 ACU. Budgets 알림 | 리허설 20/50/100달러 |
| NFR-3 보안 | Cognito 로그인, CloudFront OAC + Function URL AWS_IAM, JWT 검증, 계정 값·시크릿 하드코딩 금지, Secrets Manager | WAF 없음 |
| NFR-4 웹 보안 | 수집 원문·LLM 답은 신뢰하지 않는 입력: 답변 마크다운 HTML 끔, `dangerouslySetInnerHTML` 금지, 원문 링크 `rel="noopener noreferrer"`, CSP·HSTS·nosniff | — |
| NFR-5 접근성 | 답변 영역 `aria-live="polite"`는 final에서만, 인용 [n]은 버튼(누르면 카드로 포커스), 확신도 색에 글자(높음·보통·낮음) | — |
| NFR-6 응답 | 첫 stage 이벤트, p95 지연 | 5초 안 · p95 60초 안 |
| NFR-7 수집 예절 | robots.txt 기본 준수(예외는 사유와 함께), 출처별 요청 간격, 같은 호스트 연속 2회 실패 시 남은 요청 생략·기록 | 기본 간격 0.4초 |
| NFR-8 멱등 | 같은 내용 해시는 다시 쓰지 않음. 같은 입력 표본 → 같은 목록 | — |
| NFR-9 재현 | CDK로 삭제 후 재배포 가능, 스택별 배포 시간 기록 | 한 스택 20분 안 |
| NFR-10 관찰 | CloudWatch 기본 로그(보존 14일), 작업 로그 `docs/worklog.md` | — |
| NFR-11 테스트 | 단위 테스트는 AWS 없이, 실사이트 시험은 `tests/live` 수동 | — |
| NFR-12 확장성 | 1차의 계약(ID·스키마·폴더·API)은 v10 본 설계와 같게 — 2차는 덧붙이기만 | — |
