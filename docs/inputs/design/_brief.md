# 공통 브리프 (v10 · 2026-12-03) — 모든 설계 문서가 먼저 가리키는 요약

> 설계 문서 00~12와 prompts·aidlc 문서가 "`_brief.md` 3·4절"이라고 부르는 문서. 문서끼리 다르면 `12_rulings.md`가 이 문서보다 우선한다.

## 1. 프로젝트
- AWS HCLS AI-DLC 해커톤 12/10(목)~11(금). 실제 구현 시간 약 8~9시간(1일차 + 2일차 오전, 2일차 오후 발표).
- 만드는 것: **외부 규제 문서 Q&A(rqa = Regulatory Q&A)** — 규제 사이트 수집 → 날짜·개정 이력 식별(결과 CSV) → 조항 단위 파싱 → 벡터 DB(Bedrock KB) + 작은 그래프 → 에이전트가 근거 조항과 함께 답 → 웹 채팅 → 평가.
- 입력: `1차 수집 대상.csv` 247건(국가법령정보센터 40 · 식약처 34 · FDA 66 · EMA 41 · ICH 34 · WHO 15 · EC 7 · 기타 8곳 10). 기관별 균등 표본 50건부터(줄이면 29건).
- 계정: 리허설(12/7~9) = 동률 개인 AWS 계정, 현장 = 해커톤 계정, 이후 = 비용 절감 + 로컬. 운영(prd) 배포는 아님. 서버리스 구조를 나중에 production으로 넓힐 수 있게 설계한다.
- 리전 서울(ap-northeast-2), 리랭크만 도쿄. IaC = CDK(Python). 에이전트 = Strands + Bedrock AgentCore. 모델 = Claude 5.5(Haiku·Sonnet·Opus, 글로벌 추론 프로파일), 임베딩 Titan V2.
- 개발 방식: 리허설은 Claude Code(클라우드 세션) + GitHub, 현장은 AI-DLC v1 + Kiro(v2는 안 씀).

## 2. 팀
- 동률: 리드. 전체를 얕게 알고 Claude와 같이 만들어 본 정도.
- DB 담당 · ETL 담당: 데이터 수집·DB에 강하고 개발 경력이 길다. 에이전트·LLM 개발 경험은 없다.
- 현업 기획자 1명 정도가 같이 본다.

## 3. 범위 3단
| 영역 | 1차 (꼭 · 한 사이클) | 2차 (정교화 · 간단한 프로덕션) | 3차 (동률 혼자 · 이후) |
|---|---|---|---|
| 수집 | 표본 29~50건. Step Functions(Map) + Lambda(API·HTTP). 브라우저가 필요한 사이트는 손으로 받아 `raw/`에 넣음. 내용 해시로 변경 판단 | Playwright Lambda, 가짜 개정·차단 대응 전부, 247건 전체, 일정 실행(Scheduler), Harness 수집 에이전트 | 후보 탐색, A2A |
| 날짜·결과 CSV | 날짜 규칙(코드) + 근거 계층 + 결과 CSV(18칸 중 사유 요약 칸은 비움) | 사유 요약(LLM + 인용 대조 + 별도 검증), 패턴 승인 화면 | 개정 중요도 |
| 파싱 | 법령 API XML + kordoc/pdfplumber로 조항 분할, `clauses.json`, 조항 수·누락 검사 | 스캔 쪽 Textract, 표 규칙 전부, 파싱 골든셋 CI, 일반 규칙 대체 경로 | 파서 비교 실습 |
| 적재 | 적재 SF: Map A(파싱) → Glue 1개(`rqa-load`: meta·그래프·curated) → KB 수집 1회 | Map B(조항 비교·`clause_change`), Glue 3종 분리, 적재 게이트 전부, 개정 알림(SNS), 무효화 | S3 Tables 이력, 비교 KB(S3 Vectors) |
| 벡터 DB | Bedrock KB + Aurora pgvector(HYBRID), 메타데이터 필터(기관·시점) | 번역 질의 튜닝, 도쿄 Cohere 리랭크, 중복 접기, codes 필터 | 임베딩·KB 비교 |
| 그래프 | Aurora `kg.node`·`kg.edge`에 규칙 간선 3종(HAS_VERSION · HAS_CLAUSE · SUPERSEDES) + 도구 1개(`revision_chain`) | YAML TBox + tbox.py 지도, 간선 9종 중 ISSUED_BY·REPLACES·REFERENCES·ABOUT, 그래프 도구 5종, 판 유효 구간 전부 | EQUIVALENT_TO, 되돌리기 |
| 에이전트 | AgentCore Runtime 위 Strands 에이전트 1개: 질의 처리(번역·필터) → 도구 3개(`search_clauses` · `get_clause` · `revision_chain`, 프로세스 안 함수) → 조합 → 인용 검증(코드) | Strands Graph 6노드(라우터·평가·재검색), Gateway(MCP) + Policy(Cedar), 도구 10종 Lambda 2개, Guardrails, Memory, 호출 예산 | 모델 비교, 온라인 평가, A2A |
| 웹 | CloudFront + S3 SPA + Lambda(FastAPI, SSE) + Cognito. 화면 2개: 채팅(인용 카드) · 결과 CSV 내려받기 | 조항 뷰어·개정 비교, 검토함, 평가 대시보드, 수집 결과 화면, 관리 | 업로드, 모델 관리 |
| 평가 | Q&A 골든셋 10~20문항(r@5·인용 정확도) + LLM 채점(정확성·근거성) 스크립트 1개 + 날짜 골든셋 20건 | 지표 전부(언어별·유형별), promptfoo 인젝션, CI 게이트, 그래프 사용률 | 온라인 평가 |
| 운영·IaC | CDK 스택(Security·Network·Data·Agent·Ingest·Web), 수동 배포, CloudWatch 기본 로그, Budgets | Observability 대시보드·알람, GitHub Actions CI/CD, 권한 경계, 반출, 운영 멈춤 장치 전부 | 비용 레이어·로컬 |
- 1차의 원칙: 단계마다 핵심 요소를 한 번씩 경험한다. 2차에서 다시 만들지 않고 덧붙이기만 하도록 1차의 계약(ID·스키마·폴더·API)을 2차와 같게 둔다.
- 인증은 1차부터 Cognito + Runtime JWT 인바운드(동률 확인 항목 A2).

## 4. 핵심 계약 (모든 문서에서 같은 이름)
- 조항 ID: `clause_key = {source}/{doc_id}/{조항 경로}`(경로는 원문 표기 꼴, 12_rulings #1) · `clause_ver_id = clause_key@{version_id}` · `version_id = YYYY-MM-DD`(조용한 정정 `.r2`) · `text_sha`.
- S3: `raw/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json` · `parsed/{source}/{doc_id}/{file_sha}/{parser_version}/{blocks,clauses,report}.json` · `curated/kb/` · `manifests/{run_id}.json` · `staging/` · `kg/`.
- DynamoDB 문서 레지스트리(문서·판 상태, `parsed_prefix`, `doc_status`, 날짜·근거, 결과 행 `RES#{run_id}#{site_code}`).
- Aurora PostgreSQL Serverless v2(0 ACU, Data API만): 스키마 `meta`(clause, clause_change) · `kg`(node, edge, judgement) · `review` · `app`(query_log, eval_run, eval_item) · `bedrock_integration`(KB).
- KB 메타데이터: agency · doc_type · doc_id · version · valid_from · valid_to(YYYYMMDD 정수, 현행 99991231) · doc_status · version_basis · window_state · language · clause_key · clause_ver_id · piece_no · published_at · file_sha. 필터 `valid_from ≤ as_of < valid_to AND doc_status = final`.
- 결과 CSV 18칸: site_code · url · kind · version_name · enacted_date · effective_date · revised_date · date_basis · date_snippet · confidence · is_current · status · reason_summary · reason_quote · source_url · check_needed · ref_enfc · diff_vs_ref.
- `date_basis`: api_field → text_effective → page_field → text → file_name → collection.
- 기관·출처 값: LAW · MFDS · FDA · EMA · ICH · WHO · EC · OTH-{국가}.
- 저장소 폴더(정본): `common/ kg/ tools/ agent/ ingest/ glue/ web/ contracts/ config/ infra/cdk/ db/migrations/ tests/ eval/ local/ docs/ aidlc-docs/`.
- 결정 번호: `영역-R번호`(인프라·수집·적재·그래프·검색·에이전트·웹·권한·운영·이후). 원문은 아키텍처 문서 "결정 기록" 탭.

## 5. 쓰는 규칙
- 확인한 사실과 추정을 구분한다. 숫자 기준은 시작값(추정)이다.
- 기존 시스템 코드는 옮기지 않는다. 규칙·형식·숫자만.
- 약관·정책·범위·일정·사람 배정은 동률 몫 → 스스로 정하지 말고 멈추고 묻는다(`DECISIONS_FOR_DONGRYUL.md`).
- 시크릿·계정 ID·실제 키 값은 쓰지 않는다.

## 6. "원문 a9_XX"가 가리키는 곳
설계 문서 곳곳의 "원문 a9_XX"는 작성 때 쓴 아키텍처 v9의 탭이다. 내용은 v10 아키텍처 HTML(`01-08_hackathon_architecture_v10.html`, 저장소 `docs/inputs/reference/`)의 같은 탭에 그대로 있다.

| 원문 표기 | v10 탭 | | 원문 표기 | v10 탭 |
|---|---|---|---|---|
| a9_01_overview | 1 전체 구성도 | | a9_07_iam | 7 권한·정책 |
| a9_02_infra | 2 인프라·네트워크 | | a9_08_etc | 8 그 외 |
| a9_03_collect | 3 데이터 수집 | | a9_09_play | 구현 시나리오·대응 |
| a9_04_ingest | 4 파싱·적재 | | a9_10_dec | 결정 기록 |
| a9_05_agent | 5 에이전트 흐름 | | a9_11_hist | 변경 이력 |
| a9_06_web | 6 웹 | | c8 · p8 | 09 · 10 문서(v10) |
