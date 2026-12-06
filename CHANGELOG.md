# CHANGELOG

사람이 볼 변경만 적는다. 형식: [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/), 버전: [SemVer](https://semver.org/lang/ko/) ([`CONTRIBUTING.md`](CONTRIBUTING.md) 5절). 항목 끝에 결정 번호.

## [미배포]

### Added

- 갈래 결합(Q06·Q07 · Q08 · Q11) — Glue가 대체 경로(`method: baseline`) 판을 빼지 않고 싣고 검토에 남김, 파싱의 `rules_reviewed`를 `meta.clause`로 옮김, 조항번호 코드(`meta.clause.codes`·사이드카 `codes`)와 중복 묶음 키(사이드카 `dup_group`)를 적재가 채움. 합친 뒤 첫 적재는 기존 행·사이드카를 한 번 모두 다시 씀(KB 전체 재수집 1회)
- Q11 검색 품질 — 도쿄 Cohere 리랭크(재시도 1회, 실패하면 KB 순서 + `rerank_fallback`, 리전·모델은 설정), 번역 질의를 도구 안에서 함께 조회해 RRF로 합침, 조항번호 코드 채널(`meta.clause.codes`, 마이그레이션 0050), 중복 문서 접기(`dup_members`), 기관 필터 결과가 모자라면 완화. 리랭크 앞뒤 r@5·폴백 비율 비교 `make eval-rerank`(가짜 데이터로 돌고, 실측은 사람 H-115). 계약 `search_clauses` 1.2·`kb_metadata` 1.1(덧붙이기만) (D-130~D-132)
- Q02 가짜 개정·차단 대응 — 본문 급감(이전 2,000자 이상 → 20% 미만) 차단, 하루 빠졌다 돌아온 본문은 과거 판으로 되돌림(새 판 없음), 같은 날짜·다른 본문의 두 방식(`same_label_policy`: 기본 `auto_r2` = `.r2` 판, `review` = 판 없이 `review/same_label/`에 보관 + 검토 항목), 같은 호스트 연속 실패 2회면 그 실행의 남은 요청 생략, 표 화면 해시 `rows`, `robots_override`(사유 필수, 검사 완화는 H-100), 허브·게시판 검색 매칭(문서 코드·제목으로 링크 1건만, 0·2건 이상은 `hub_mapping_missing` + 검토 항목, 받은 첨부는 다시 받지 않음), 파일 크기 급감 경고, 실행 요약에 검토 항목·robots 예외·허브 매칭 줄과 `review.jsonl`. 출처 설정 스키마 1.1. 같은 픽스처 재실행 가짜 새 판 0 테스트 (D-122)
- Q01 사유 요약 — 수집 SF에 새·바뀐 판만 도는 Lambda `rqa-collect-reason`: 본문의 개정 이유 절을 재료로 모델이 요약·인용을 쓰고, 인용이 원문에 그대로 있는지(8자 이상)·요약의 숫자가 원문에 있는지 검사(실패면 1번 더), 별도 검증 호출(CORRECT·WRONG·UNSURE — WRONG 버림, UNSURE는 `check_needed = unsure`). 모델 ID는 `config/models.yaml` → SSM `/rqa/models/reason`. 실행 요약에 인용 대조 통과율(0.7 미만 경고). 테스트는 가짜 모델만 (D-121)
- Q08 조항 비교와 Glue 분리 — 적재 SF에 Map B(문서마다 `rqa-compare-lambda`: 번호 → 유사도 → 애매한 것만 모델로 짝을 찾고, 바뀐 조항만 실질·편집 분류·요약·근거 인용, 낮은 확신은 검토함 `change_low_conf`) → `meta.clause_change`(새 컬럼 `from_key`, 마이그레이션 0040)와 판 판정(`REVISED`·`EDITORIAL`·`UNCHANGED`, `revision_counts`). Glue `rqa-load`를 `rqa-glue-abox-load`·`rqa-glue-curated-build`로 나눔(같은 스크립트, 결과가 같음을 지문 대조 테스트로 확인). 위치 번호형 키 짝의 유사도 검사(GR-03: 낮으면 확신 0.6, 유사도·모델 짝은 0.75). 배포 확인은 H-108~H-113 (D-127 · D-128 · D-129)
- Q07 parse-ci·대체 경로 — 조항 수가 급감하면 일반 번호 규칙(또는 통째)으로 다시 나눠 `method: baseline`으로 남기고 검토에 올림, 파싱 골든셋 7건(직접 쓴 합성 글, 정답은 초안·사람 검수 H-44), 골든 실행기 `eval/parse_ci.py`와 `make golden`, PR 워크플로 `parse-ci`(파서·규칙·계약·골든셋을 바꿀 때만, AWS 없음). 기준 미달 사례에서 `make golden`이 실패하는 것을 테스트로 확인 (D-126)
- Q06 스캔 OCR·표 규칙 — 스캔 쪽만 Textract(적재 상태 기계 비동기 분기, 스로틀 재시도, 결과 `_ocr/textract.json` 재사용, 가짜 응답으로만 시험), 낮은 OCR 신뢰도 검토, 표 → 행(다단 머리행·쪽 넘김·반복 머리행·기호 행렬), 줄 끝 하이픈, 신구조문 대비표 표시, 개요식 번호(`outline`)·발췌(`parts_only`)·표 행(`table_rows`)·웹페이지(`webpage`) 방식, 자리표시·체크 상자·외국어 블록 규칙, 계약 1.1(덧붙이기만). 실제 Textract 확인은 사람(H-102~H-104) (D-124 · D-125)
- P08 평가 — 골든셋 3종 형식(스키마 `tests/golden/schema/`·빈 틀)과 받은 v0.1 변환(`eval/convert_v01.py` → `tests/golden/qa/qa_gold.jsonl` 19문항·`dates/dates_gold.csv` 19행, 전부 `draft`), 정답 인용 검사 `tests/golden/check_gold.py`(통과·탈락·`stale`·`doc_not_collected`), Q&A 실행기 `eval/run_qa.py`(r@5 엄격·관대, `doc5`, 인용 정확도, 정답 인용률, 거절 재현율·거짓 거절률, 사실 일치, 필터 손실률, 계획 캐시, `--replay`, 호출 수 확인 뒤 `--yes`), LLM 채점 `eval/judge.py`(`grader@1`, 0~2 두 점수, 1회 재요청, 10% 넘으면 실패), 날짜 대조 `eval/run_dates.py`(행별 일치표), 파싱 대조 함수 `eval/parse_gold.py`, 결과 저장(`eval/out/` + `app.eval_run`·`eval_item` + S3), 적재 불변식 `eval/invariants.py`, SEMANTIC 대 HYBRID 비교 `eval/ablation.py`, 평가 키 `config/thresholds.yaml` `eval.*`·`parse.gold.*`, `make check-gold`·`eval-qa`·`eval-dates`. 평가기 메타 테스트(가짜 에이전트 4종). 모델·AWS 호출 없이 가짜 어댑터로만 확인(D-120)
- P07 웹 — 웹 API(FastAPI `/api`: 로그인 확인 `/auth/me`(수집 기준일), 채팅 `/chat`(Runtime SSE 중계·첫 바이트 ping·10초 ping·제한 시간·오류 8종)·중단 `/stop`, 조항 원문 `/clauses?ver=`, 결과 CSV `/collect/results.csv`), Cognito 액세스 토큰 검증과 역할 판정 한 곳, 로컬 가짜 로그인·가짜 Runtime(`make web-local`), 웹 화면(채팅·단계 표시·답·인용 카드·원문 패널·찾을 수 없음·중단·고정 문구, 결과 CSV 내려받기, 접근성 검사), 스택 `RqaWeb`(CloudFront·OAC·Function URL·SPA 배포·`/config.json`·콜백 주소 커스텀 리소스), CI 잡 `web`(`make web`), Dependabot SPA·웹 이미지 (D-119)
- P06 에이전트 — 도구 3개(`search_clauses`·`get_clause`·`revision_chain`, 입력 스키마 검사·필터 강제·한 구현)와 로컬 실행기, 흐름 query → 시점 → 라우터(Strands, 모델 포트 어댑터) → 근거 → 작성 → 인용 검증(7단계·재작성 1회) → 최종, `cannot_answer` 사다리, 프롬프트 주입 방어(근거 블록 임의 접미사·무력화), 프롬프트 3개와 잠금(`versions.lock`), SSE 이벤트·예제 5종(`contracts/examples/sse/`), `app.query_log` 기록(`rqa_logwriter`), Runtime 진입점(`agent/app.py`, JWT `sub`)·컨테이너 정의(`agent/Dockerfile`, 빌드는 사람), 로컬 CLI(`python -m agent.cli ask … --fake`·`tool`·`--record`/`--replay`), Bedrock Converse·KB Retrieve 어댑터, 스택 `RqaAgent`(AgentCore Runtime `rqa_qa_runtime`·역할·SSM 모델 ID)와 `RqaData` Cognito(User Pool·그룹·SPA 클라이언트·도메인). 실제 모델·AWS 호출은 아직(H-76~H-83) (D-116~D-118)
- P05 적재·KB·그래프 최소 — 매니페스트 검사 Lambda와 적재 상태 기계 `rqa-ingest`(계정 검사 → 잠금 → 문서별 파싱 → Glue → KB 수집 1회 → 잠금 해제·실행 기록), Glue `rqa-load`(판·조항 유효 구간, `meta.clause`, 그래프 노드 3종·간선 3종, 차집합 닫기와 50% 가드, 검토 줄, curated 조각·머리말·KB 사이드카, 레지스트리 판 확정, `kg/presence.json`, `--dry_run` 계획), KB `rqa-kb-main`(Aurora pgvector, Titan V2 1024, 데이터 소스 `curated/kb/`)·역할 5개·SSM `kb_id`·`kb_data_source_id`·`ingest_sfn_arn`, 시점 픽스처 10종, KB 스모크 `eval/kb_smoke.py`(사람이 실행), 최소 반출·복원 `make export`·`make restore`. 실제 AWS 배포·실행은 아직(H-70~H-75 · H-32) (D-115)
- P03 날짜·결과 CSV — 날짜 식별 모듈 `rqa_common.dates`(근거 계층 6단계: API 필드 → 본문 시행 문구 → 화면 칸 → 본문 날짜 → 파일 이름 → 수집일, 날짜를 만들지 않는 안전장치, `check_needed` 코드, 사람이 "왜 이 날짜인가"를 보는 `explain` CLI), 결과 CSV 18칸 `rqa_common.collect_result`(UTF-8 BOM·CRLF, 수식 주입 방어, 픽스처 행 또는 한 실행(`--run`)으로 CSV), 수집 날짜 단계 연결·`date_rules` 로더 검사, 기관별 `date_rules` 초안(승인 전 `approved: false`), 시작값 `dates.*`. 승인·배포 확인은 사람(H-30 · H-64 · H-65) (D-113)
- P04 파싱 — 어댑터 4개(HWP·HWPX·PDF는 kordoc, PDF 대체 pdfplumber, HTML, 법령 API XML), 머리말·꼬리말 제거, 조항 분할 4방식(`law_kr`·`law_cfr`·`numbered`·`whole`)과 `clause_key` 정규화, 규칙 파일 `config/clause_rules.yaml`(계약 스키마 포함), 품질 검사와 `report.json`, `parser_version`(규칙 해시 + 잠금 지문), 로컬 파싱 CLI(`python -m ingest.parse.cli`)와 `eval/parse_report.py`, Lambda 핸들러, 파싱 컨테이너 정의(`ingest/parse/Dockerfile`, 빌드는 사람), `make engine-smoke`·CI 엔진 스모크, 라이선스 표 `docs/licenses.md`. 이미지 빌드·RIE·실제 원문 확인은 사람(H-31 · H-67~H-69) (D-114)
- P02 수집 — 출처 설정 `config/sources.yaml`(15개)·스키마, 표본 50행·골든 문서 재현 스크립트(`eval/`), 판정·해시 규칙, Lambda 4개와 Step Functions `rqa-collect`(스택 `RqaIngest`, `ingest` 켤 때), 실행 CLI(`plan`·`start`, `--no-ingest`), 손으로 받은 파일 넣기 `manual_put.py`, 실행 요약 `summary.md`, `make build-lambdas`. 매니페스트 계약 `1.1`(덧붙이기만). 배포·첫 실행은 사람(H-61~H-63) (D-112)
- P01 CDK 앱과 기반 스택 — `RqaSecurity`(CloudTrail·Access Analyzer)·`RqaNetwork`(Aurora 전용 VPC, NAT·IGW 0)·`RqaData`(KMS·버킷·레지스트리·Aurora 0 ACU·Data API·시크릿·SSM `/rqa/infra/*`·커스텀 리소스 `AuroraDdl`), 계정 가드·태그 `project=rqa`·cdk-nag 경고만, 첫 DB 테이블(`db/migrations/` 0001~0006·0009 + 짝 롤백), `make synth`(스택 3개)·`make test-pg`·CI 잡 `pg`, 배포 수명 `make` 대상 9개(사람만, `scripts/ops.sh`), CDK 안내 `infra/cdk/README.md`, 정책 검사 7번(CDK 로컬 파일) (D-110)
- P00 바닥 — 빌드·검사(`make check`·`make test-py39`·`make audit`, uv 작업 공간), CI 잡 `build-test`·`py39`, 공통 패키지 `rqa_common` 골격(ID·S3 키·봉투·오류·설정·로그·포트·가짜 어댑터·Data API), 계약 스키마 11개와 예제, 폴더 골격, 작업 로그 `docs/worklog.md`, make 안내 `docs/guide/make.md`, 픽스처 크기·형식 검사 (D-021, D-025~D-027, D-109)
- 설계 기준선 재검토 — 영역 10개를 처음부터 다시 읽어 오류·빈칸을 고치고 개발을 시작할 수 있게 채움. 새 문서: 번호·이름·순서 규칙(`00-conventions.md`), 실험 로드맵(`17-experiments.md`, X01~X44 판단). 새 작업 R19, 배포 수명 명령(`make deploy`·`down`·`down-all`·`pause`), AI-DLC scope 추천·시작 문구 (D-019, D-020, D-093, D-097, D-098)
- 설계 기준선 6단계 — 구현 계획(작업 단위 P00~P08·Q01~Q19·R01~R18 표와 카드, `/aidlc` 시작 문구), 테스트 전략, 추적표·위험. 사람이 정할 것은 `DECISIONS-NEEDED.md`, 확인할 것은 `HANDOFF.md`에 정리 (D-018)
- 설계 기준선 5단계 — 웹(화면·API·SSE·인증), 평가(골든셋·스크립트·지표·CI 게이트), 인프라·보안·운영(CDK 스택·IAM·배포/삭제·관찰·CI/CD·비용) (D-018)
- 설계 기준선 4단계 — 그래프(노드 6·간선 9, 적재·게이트·TBox), 검색·도구·에이전트(흐름·인용 검증·Gateway·Guardrails·Memory), GraphRAG·에이전트 전문가 검토(지킬 강점·보강안·사람이 정할 것) (D-018)
- 설계 기준선 3단계 — 수집·판정·날짜 식별·결과 CSV, 파싱·조항 분할·적재·유효 구간·KB 구성 (D-018)
- 설계 기준선 2단계 — 아키텍처·기술 스택(추천)·리포 폴더·공통 패키지, 데이터 모델(S3·레지스트리·Aurora·KB 메타데이터·ID 규칙), 계약(JSON 계약·결과 CSV 18칸·SSE·도구·API·덧붙이기 장부) (D-018)
- rqa **설계 기준선**(`agent-docs/design/`) 1단계 — 요구사항·범위(기능 요구 F-ID·비기능 요구·단계 S0~S9 수용 기준), 판정 통합(받은 설계에서 따르는 것·달라지는 것). 설계·구현의 첫 입력 (D-018)
- rqa(외부 규제 문서 Q&A) 설계 묶음 v10·14번 문서·골든셋 v0.1을 `docs/inputs/`에, 수집 대상 CSV를 `config/`에. 기준 목록 코드는 `PUB-…`로 통일 (D-015, D-016)
- rqa 규칙(`AGENTS.md` 7절)과 AI-DLC 프로젝트 메모 `aidlc/spaces/default/memory/project.md` (D-015)
- CI `policy`에 gitleaks(전체 git 기록), `check-policy.sh`에 AWS 계정 ID 검사 (D-017)
- 리포 방침과 뼈대(1인 개인 프로젝트, AI-DLC v2 + VS Code Claude Code): 작업 규칙(`CONTRIBUTING.md`), 에이전트 지침(`AGENTS.md`), 커밋·비밀 검사 훅, CI(`policy`·`pr-rules`), Dependabot, PR 양식, AI-DLC 2.11.3 설치 가이드, GitHub 설정 가이드, 문서 지도 (D-002~D-013)
- AI-DLC 2.11.3 런타임(Claude Code용, `.claude/`·`aidlc/`), MCP 끔 (D-013, D-014)
- 지난 4인 협업·AI-DLC v1·Kiro 운영안을 `archive/team-plan-aidlc-v1-kiro.md` 한 장으로 보관 (D-013)

### Changed

- CDK `phase` 기본 1 → 2(`cdk.json`·`Makefile`·`Ctx`). 1차 모양으로 배포하려면 `-c phase=1` (D-123)
- P08 — KB 어댑터의 검색 유형을 인스턴스 값(`BedrockKb.search_type`, 기본 HYBRID)으로. 평가 `run_id` 형식 `eval-{qa|dates|parse}-{시각}-{sha7}`을 `04-data-model.md` 7절에 덧붙임(D-120)
- P03·P04 병합 — 파싱의 판 확정이 P03 날짜 식별을 수집과 같은 본문 자르기·한도(`dates.*`)로 부름. 파서 버전 `parse-0.2.0`(날짜 모듈이 바뀌어 올림). 파싱 테스트를 실제 날짜 결과에 맞추고 수집일 근거 경로는 날짜 없는 픽스처로 시험 (D-114)
- 리포 분리 — AI-DLC로 개발하는 쪽을 비공개 리포 `rqa-aidlc`(b)로 복제하고, 이 리포(a)는 AI-DLC 없이 개발. 작업 흐름(계획 승인 → 구현 지시 → PR → 머지 지시, 실행·배포는 사람)과 코드·테스트 규칙을 `AGENTS.md` 6·8절에 둠. 설계 기준선은 그대로이며 a의 유일한 정본 (D-105 · D-106 · D-107)
- 문서 정리 — 받은 설계 원본을 루트 `inputs/`로 옮겨 따로 보존(`docs/`는 사람용만), 사람용 rqa 요약 `docs/overview.md` 추가, 사람용 문서(README·HANDOFF·DECISIONS-NEEDED·CONTRIBUTING·SECURITY·가이드 3개·문서 지도)를 확정된 설계에 맞춰 간결하게 다시 씀 (D-104)
- 설계 기준선 2차 재검토 — 문서 사이 모순·오류·빈칸 약 200건을 정본 쪽으로 맞춤(작업 의존 P04←P02·Q18←Q12·R01←Q10, 배포 확인은 다음 배포일, 계약 값은 `04-data-model.md` 정본 등). 남은 사람 결정 0건: 폐지 규정도 폐지 전 시점 질의에 답함 · 일과 뒤 기본 `make pause` · 파싱 골든셋은 이용 조건 확인된 출처만 발췌. 과도한 장치 정리(권한 경계·운영형 설정·2차 알람·통계 검정·피드백 테이블·접속 스택을 줄이거나 미룸, ABOUT 간선은 샘플 범위만) (D-099~D-103)
- 사람이 정할 것 70건을 "꼭 정할 것만 빼고 추천대로" 지시로 확정: 설계 결정 D-022~D-098(`agent-docs/DECISIONS.md`에 주제별·작업별 색인). `DECISIONS-NEEDED.md`는 3건만 남음(DN-14 · DN-71 · DN-72) (D-019)
- 기술 스택 확정(Python · uv · AWS CDK(Python) · 서울 리전 서버리스). P00은 다시 묻지 않고 뼈대를 만든다 (D-021)
- 번호 통일: 문서별 `OQ-n`·`#n`을 없애고 `D`·`DN`·`H`·`RISK` 장부로, 구현 조각은 `CL`·`PI`·`KG`·`AG`·`WB`·`EV` 접두로, `HANDOFF.md` ①~⑮는 H-01~H-51로. 브랜치 이름에 작업 ID(`feat/p02-collect`) (D-020)

### Removed

- AI-DLC 런타임(`.claude/`·`aidlc/`)·설치 안내(→ `archive/docs/guide/aidlc-setup.md`)·커밋 type `aidlc`·AI-DLC 승인 우회 변수 검사. AI-DLC는 b 리포에서 쓴다 (D-105)
