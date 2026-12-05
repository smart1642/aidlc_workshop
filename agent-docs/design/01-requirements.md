# 01 요구사항·범위

> 목적: 무엇을 왜 어디까지 만드는지 정한다. 사용자·시나리오, 범위(1차 → 2차 → 3차), 기능 요구(F-ID)·비기능 요구(NFR-ID)·제약, 단계 S0~S9 수용 기준.
>
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 제품 한 줄·목표·사용자·입력·산출물, 사용 시나리오와 질문 유형, 만드는 순서와 영역별 범위, 기능 요구 F-ID 전부(+3차 R01~R19), 비기능 요구 NFR-ID(측정 기준·작업), 제약, 단계 S0~S9 수용 기준과 가장 이른 확인 작업, 사람이 할 일, 가정과 확인할 사실 | ID·이름 규칙(→ `00-conventions.md`) · 판정 통합(→ `02-resolutions.md`) · 아키텍처·스택·폴더(→ `03-architecture.md`) · S3·레지스트리·Aurora·KB 필드(→ `04-data-model.md`) · JSON 계약·API·도구 인자·CSV 칸(→ `05-contracts.md`) · 수집·날짜 로직(→ `06-collect-dates.md`) · 파싱·적재·KB(→ `07-parse-ingest-kb.md`) · 그래프(→ `08-graph.md`) · 검색·에이전트(→ `09-retrieval-agent.md`) · 전문가 검토(→ `10-graphrag-review.md`) · 웹(→ `11-web.md`) · 평가(→ `12-eval.md`) · 인프라·보안·운영(→ `13-infra-security-ops.md`) · 작업 단위 카드(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) · 추적표·위험(→ `16-traceability.md`) · 실험(→ `17-experiments.md`) |

근거: 받은 브리프(`_brief.md`) §1~§5 · 받은 01 §0~§4 · 받은 12 #5·#6·#11~#13·#16·#18~#21 · 받은 13 §1~§8 · 받은 14 §0~§5 · 받은 판단 0절과 A~D절 · 받은 P10 · 받은 prompts/README §1 · 받은 09 §1-1·§5·§8 · 받은 10 §1·§2·§7 · 받은 aidlc-v1 02·03·05 · 받은 골든셋 v0.1 README §2~§4 · `config/targets_notes.md` · `AGENTS.md` 2·3·7절 · `docs/inputs/README.md` 2·3절 · D-013·D-015~D-021

## 0. 한눈에

| 항목 | 기준선 |
| --- | --- |
| 제품 | rqa(Regulatory Q&A): 규제 사이트 수집 → 날짜·개정 이력(결과 CSV) → 조항 파싱 → 벡터 DB + 작은 그래프 → 에이전트가 근거 조항과 함께 답 → 웹 채팅 → 평가 |
| 사용자 | 지금은 동률 1명. 역할 `user`·`reviewer`·`admin`·`dev`는 권한 모델로만 남는다 |
| 범위 | 1차(P00~P09) + 2차(Q01~Q19) 전부. 1차·2차는 **만드는 순서**이고 최종 상태는 2차. 그다음 3차(R01~R19). 실험 X01~X44는 선택 |
| 기능 요구 | F-ID 77개(1차 46 · 2차 31) + 3차 R01~R19를 4절에 전부 싣는다. 순서가 바뀐 것은 ※로 표시 |
| 비기능 요구 | NFR-ID 12범주 26개(5절). 수치는 모두 시작값이고 `config/thresholds.yaml`에 둔다. 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다 |
| 불변 | 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)은 덧붙이기만. 바꿔야 하면 코드를 쓰지 말고 묻는다 |
| 에이전트 한계 | AWS 호출·배포 없음(코드·단위 테스트·`cdk synth`까지). 배포는 사람이 로컬(WSL)에서 |
| 결정 | 반영한 결정은 10절. 남은 사람 결정: 없음(DN-14 · DN-71 · DN-72는 D-099 · D-100 · D-101로 닫힘) |

## 1. 제품·목표·사용자·입력·산출물

근거: 받은 브리프 §1·§2 · 받은 13 §1 · 받은 판단 A5~A8(0절 답) · `AGENTS.md` 7절.

### 1.1 제품 한 줄과 목표

| 항목 | 내용 |
| --- | --- |
| 한 줄 | 국내외 규제 문서를 묻고 **근거 조항과 판(날짜)이 붙은 답**을 받는다. 근거가 없으면 "찾을 수 없음" |
| 풀려는 문제 | 규제 문서는 기관마다 형식(API·HTML·PDF·HWP·HWPX)과 날짜 표기가 달라 "지금 시행 중인 판이 무엇이고 언제 바뀌었나"를 사람이 일일이 확인한다. 일반 검색·챗봇은 근거 조항과 판을 밝히지 않아 그럴듯한 오답이 가장 위험하다 |
| 목표 1 | 수집 → 날짜·개정 이력 → 조항 파싱 → 벡터 DB·그래프 → 에이전트 → 웹 → 평가를 표본으로 끝까지 한 사이클 돌린다 [1차] |
| 목표 2 | 같은 계약 위에 정교화(사유 요약·가짜 개정 대응·리랭크·그래프 간선 확대·Graph 6노드·Gateway·화면·CI/CD·관찰)를 덧붙여 간단한 프로덕션 형태로 만든다 [2차] |
| 목표 3 | 서버리스 구조를 나중에 production으로 넓힐 수 있게 둔다(받은 브리프 §1). 운영(prd) 배포는 아니다 |
| 목표 4 | 3차(R01~R19)로 후보 탐색·A2A·이력 레이크·비교 KB·온라인 평가·비용 레이어·로컬 구성을 더한다 [3차] |
| 판단 방식 | 수치로 말한다: r@5·인용 정확도·LLM 채점·날짜 정확도(4.9절) |

### 1.2 사용자와 역할

| 사용자·역할 | 지금 | 필요 |
| --- | --- | --- |
| 동률(1명) | 모든 역할을 겸함: 질문하는 사람·결과 CSV 검토·골든셋 확인·`date_rules` 승인·배포 | 근거가 붙은 답, 결과 CSV, 단계별 수치 |
| `user` · `reviewer` · `admin` · `dev` | 권한 모델 값으로만 남음. `user`=기본 그룹(그룹이 없으면 `user`), `reviewer`=검토함 [2차], `admin`=관리 화면 [2차], `dev`=개발 권한(받은 05 §3.4) | 채팅·CSV·조회(user) · 승인·반려·메모(reviewer) · 모델·수집 대상 보기(admin) |

- 역할 순위는 `admin` > `dev` > `reviewer` > `user` 직선이다(받은 10 §2). "그 역할 이상"은 `reviewer+`로 적는다. 사람·역할 배정 문서는 쓰지 않는다(받은 판단 A5~A8의 0절 답: 전부 동률).
- 사용자 식별·권한 판정은 코드 한 곳(어댑터 하나)에만 둔다(`AGENTS.md` 2절).

### 1.3 입력과 산출물

| 구분 | 이름 | 내용 |
| --- | --- | --- |
| 입력 | `config/targets_public.csv` | 수집 대상 247행. 칸 `site_code, url, source, stratum, category, title, kind, doc_type, fetch, dup_of, note`. `site_code = PUB-{출처}-{nnn}` |
| 입력 | `config/s1_sample.csv` | 첫 실행 표본 50행(국내 12 · 해외 38). 위 칸 + `pick, pick_reason`. 표본 대조 테스트의 기준이라 고치지 않는다. 줄이면 29건 |
| 입력 | `config/golden_docs.csv` | 골든셋 정답 문서 24행(표본 안 10 · 밖 14). 받은 v0.1 `in_golden = Y`에서 결정적으로 만든다(P02). **첫 실행 입력 = `s1_sample` ∪ `golden_docs` = 64행**(D-031) |
| 입력 | `config/s1_must.csv` | 표본에 꼭 넣는 행(`site_code, reason`). `eval/sample_s1.py --must`가 읽는다(D-033) |
| 입력 | `config/targets_notes.md` | 사이트 유형 확인 결과·주의점. `kind`·`fetch`·`dup_of`는 초안(시작값) |
| 입력 | 골든셋 v0.1 | Q&A 19 · 날짜 19 · 변경 감지 6 · 표본 41(받은 `golden/v0.1/`). P08이 `tests/golden/{qa,dates,parse}/`로 옮긴다. Q&A는 JSONL(D-068) |
| 산출 | 결과 CSV | 18칸(`ref_enfc`·`diff_vs_ref`는 항상 빈 값). UTF-8 BOM |
| 산출 | 조항 데이터 | `clauses.json`·`report.json` → Aurora `meta.clause` → KB 조각 → 그래프 |
| 산출 | 답 | 근거 조항·판·출처 URL이 붙은 인용 카드, 또는 `cannot_answer` + 사유 |
| 산출 | 평가 기록 | `app.eval_run`·`app.eval_item` + 파일 + `docs/worklog.md` 한 줄 |

- 기관 값(`source`·`agency`): `LAW · MFDS · FDA · EMA · ICH · WHO · EC · OTH-{AU,CA,PH,SA,MX,MY,CN,ASEAN}`. 표본 층은 기타 8곳을 `OTHER` 하나로(받은 12 #2, 받은 13 §3). `source`는 수집 목록 값 그대로 쓰고 관할 묶음은 `config/agency_groups.yaml`로 넓힌다(D-030).
- 출처별 건수(전체/표본): LAW 40/6 · MFDS 34/6 · FDA 66/6 · EMA 42/6 · ICH 34/6 · WHO 15/6 · EC 6/6 · OTH 10/8(`config/targets_public.csv` 집계).
- 표본 50행의 수집 경로: `http` 22 · `api_law`·`api_admrul` 6 · `hub_match` 10 · `hub_search` 6 · `browser` 4 · `manual` 2. 1차에 자동으로 받는 것은 28행이고 22행은 수동 대상이다. MFDS 6행은 전부 `hub_search`, ICH 6행은 전부 `hub_match`다(D-029).
- 골든 정답 문서 24행의 수집 경로: `hub_match` 12 · `hub_search` 1 · `http` 8 · `api_law`·`api_admrul` 3. 1차 자동 대상은 11행이라 나머지는 손으로 받는 파일이 먼저다(H-27).
- 수집한 원문은 S3에만 둔다. 저장소에는 직접 쓴 짧은 글·짧은 발췌만(3절·6절).

## 2. 사용 시나리오와 질문 유형

근거: 받은 09 §3-1(`QueryPlan`)·§10 · 받은 04 `question_type` · 받은 01 §2 아래 주석 · 받은 aidlc-v1 02 §3 · 받은 골든셋 README §2.1.

### 2.1 질문 유형

`question_type` 값은 `clause_search · revision_history · agency_compare · impact · out_of_scope` 5개(받은 04). 시점 질의는 유형이 아니라 `as_of` 필터로 표시한다.

| 유형(시나리오) | 예 | 기대 동작 한 줄 | 되는 순서 |
| --- | --- | --- | --- |
| 조항 검색 `clause_search` | "무균공정 모의시험 횟수는?" | `search_clauses`로 조항을 찾아 인용이 붙은 답. 조항번호가 있으면 `get_clause` | [1차] P06 |
| 개정 이력 `revision_history` | "ICH 안정성 가이드라인 현행판은?" | `revision_chain`으로 판 사슬(HAS_VERSION·SUPERSEDES)을 돌려주고 판·날짜를 인용 | [1차] P06 |
| 기관 비교 `agency_compare` | "FDA와 EU의 모의시험 횟수 차이" | 하위 질문으로 나눠 기관별 `search_clauses`를 부르고 기관마다 근거 1개 이상 | [1차] P06 |
| 시점 질의(`as_of`) | "2020년엔 어땠나" | 질의 처리가 `as_of`를 뽑고 도구가 `valid_from ≤ as_of < valid_to AND doc_status = final`을 강제. 그 시점 판이 없으면 `version_not_found`. 연도만 있으면 그 해 12-31, `today`는 Asia/Seoul(D-056) | [1차] P06(`get_clause(as_of)`) |
| 영향도 `impact` | "이 개정이 어느 조항에 영향?" | `compare_versions`·`graph_neighbors`로 변경 조항과 이웃을 찾는다. 필요 도구가 2차라 1차는 조항 검색으로 낮춰 답하고 "영향도 분석은 아직 지원하지 않음"을 안내한다(`09-retrieval-agent.md`, D-102) | [2차] Q08·Q10·Q13 |
| 범위 밖·답 없음 `out_of_scope` | 규제 밖 질문, 수집하지 않은 판 | 지어내지 않고 `cannot_answer = true` + 사유(`out_of_scope` · `no_evidence` · `version_not_found` · `budget_exceeded`, 2차 `guardrail`) | [1차] P06 |

- 영향도를 1차에서 뺀 이유: `compare_versions`·`graph_neighbors`가 모두 2차 도구다(받은 01 §2 주석). 영향도 답의 증거는 도구가 생기는 Q13에서 본다(D-083).
- 1차 S7 증거의 질문 유형은 3종(조항 검색·개정 이력·기관 비교) + `as_of` 질의 1건이다(D-051).
- 폐지·대체된 규정은 `notices[]`·`replaces`로 안내한다(D-045). 폐지된 문서의 판·조항도 `doc_status = final`로 두고 `valid_to = 폐지일`로 구간만 닫는다. 그래서 폐지 전 시점 질의(`as_of` < 폐지일)는 그 판 본문으로 답하고 현행 질의에는 나오지 않는다. `withdrawn`은 레지스트리 DOC·LATEST와 Regulation 노드 `props.lifecycle`에만 쓴다(D-099, P05부터).
- 골든셋 v0.1의 유형(number · definition · version · compare · list · refuse)은 골든 `subtype`으로 남고 `type`은 다음과 같이 옮긴다: `number`·`definition`·`list` → `clause_search` · `compare` → `agency_compare` · `version` → `revision_history` · `refuse` → `no_answer`(D-069).
- 골든 `type = no_answer`(답 없음)는 `question_type`의 `out_of_scope`에 대응하고 정답은 `cannot_answer = true`다(`12-eval.md`).

### 2.2 대표 시나리오

| # | 시나리오 | 흐름 | 순서 |
| --- | --- | --- | --- |
| SC-1 | 수집 → 결과 CSV | 입력 64행 → 수집 SF `manual` 실행 → `raw/` + 레지스트리 + 결과 행 → 웹 버튼으로 18칸 CSV(날짜 또는 `check_needed`). 허브·브라우저·수동 행은 사람이 받아 같은 해시·레지스트리 단계(`collector.stage=manual`) | [1차] P02·P03·P07 |
| SC-2 | 적재 | 매니페스트 → 적재 SF → Map A 파싱 → Glue `rqa-load` → KB 수집 1회 → 스모크 | [1차] P05 |
| SC-3 | 근거 붙은 질문 | 로그인 → 질문 → 단계 표시(SSE) → `final` 한 번 → 답 + 인용 카드. 근거 0·인용 전부 탈락이면 "찾을 수 없음" + 사유 + 후보 최대 3 | [1차] P06·P07 |
| SC-4 | 평가 | 골든셋 실행 1회 → r@5·인용 정확도·LLM 채점·날짜 대조 → `app.eval_run` | [1차] P08 |
| SC-5 | 개정·검토 | 조항 단위 비교(`clause_change`) → 실질 변경만 SNS 알림 → 조항 뷰어 DIFF · 사유 요약(인용 대조) · 검토함 · `date_rules` 초안 승인(PR 후보) | [2차] Q01·Q08·Q09·Q15·Q19 |

## 3. 범위

근거: 받은 브리프 §3 · 받은 13 §1·§4 · 받은 14 §0·§1·§3 · 받은 판단 A1·A4(0절 답)·B절 · 받은 prompts/README §1 · 받은 P10.

### 3.1 만드는 순서

| 순서 | 작업 | 내용 | 의존 |
| --- | --- | --- | --- |
| [1차] | P00 | 저장소 골격·`rqa_common`·`contracts/`·개발 도구·CI 빌드 잡. 스택은 확정이라 다시 묻지 않고 파일을 만든다(D-021) | 없음 |
| [1차] | P01 | CDK 앱 + `RqaSecurity`·`RqaNetwork`·`RqaData`(1차 최소), `cdk synth` | P00 |
| [1차] | P02 | `sources.yaml`·표본·`golden_docs.csv`·수집 Lambda·판정·레지스트리·수집 SF | P01 |
| [1차] | P03 | 날짜 식별·근거 계층·결과 CSV | P02 |
| [1차] | P04 | 어댑터·조항 분할·품질 검사·파싱 컨테이너 | P02(P03과 병렬 가능, D-102) |
| [1차] | P05 | 적재 SF·Glue `rqa-load`·curated·KB·그래프 최소 | P01·P02·P04 |
| [1차] | P06 | 도구 3개·에이전트·인용 검증·Runtime·`RqaAgent` | P05 |
| [1차] | P07 | FastAPI·SSE·SPA 최소·`RqaWeb` | P03·P06 |
| [1차] | P08 | 골든셋 형식·평가 스크립트·LLM 채점 | P06(P03의 함수를 씀, P07과 병렬 가능) |
| 사람 | P09 | 배포·확인 체크리스트(사람이 로컬 WSL에서 전체를 다시 확인) | P00~P08 머지 |
| [2차] | Q01~Q19 | 아래 3.2 표. Q01 → Q19, 의존이 우선(D-071) | 3.2 표 "의존" 열 |
| [3차] | R01~R19 | 4.11절. Q19 다음 | 4.11절 |
| 선택 | X01~X44 | 본 구성은 두고 어댑터·설정 하나만 바꿔 점수·비용 비교 | Q19 뒤가 기본(D-098) |

- P09는 코드 작업이 아니라 사람의 배포 확인이고, 받은 P10은 2차 목록 문서의 이름이다(작업 ID가 아니다).
- 병렬은 다른 폴더만 건드리는 작업끼리만(P03∥P04, P07∥P08). 같은 파일(`infra/cdk/app.py`, `contracts/`)을 두 작업이 동시에 고치지 않는다(받은 prompts/README §1). 기본은 직렬이다.
- 작업 하나 = intent 하나 = `<종류>/<이름>` 브랜치 하나 = PR 하나(`develop` 대상). `/aidlc`는 사람이 VS Code에서 돌린다(`AGENTS.md` 7절). scope 추천과 시작 문구는 `14-delivery-plan.md` 9절(D-097).
- 머지한 작업의 단계 S는 **다음 배포일**에 배포해 확인한다. 배포일 묶음 추천은 P03·P05·P08 뒤이고 P09는 전체 재확인이다. 대응은 7절 표의 "가장 이른 확인 작업" 열이다(D-037 · D-102).
- 사람의 로컬 확인 배포는 `develop`에서 해도 된다. CI/CD(`cd.yml`) 배포는 `main`에서만 한다(D-102).
- CDK `phase` context: P01~P08 동안 `1`, 처음 시작하는 Q PR에서 기본을 `2`로 올린다(받은 13 §4, D-102). 3차는 `2`를 유지하고 기능 스위치로만 켠다.
- 1차의 임시 예외와 단순형은 해당 Q 작업에서 2차 형태로 바꾼다. 바꿀 때 계약은 덧붙이기만 한다. 항목별 해소 작업의 정본은 `02-resolutions.md` 5절이다.
- 1차에는 무효화가 없다. 잘못 실은 판은 재적재하거나 `RqaData`를 다시 배포해 고친다. 수동 SQL은 사람만 쓴다(D-042).
- 2차 순서는 Q01 → Q19이고 의존이 우선이다. 의존을 어기지 않는 재배열은 결정 없이 할 수 있고 `agent-docs/PROGRESS.md`에 적는다(D-071).
- 릴리즈 구분: 1차 끝(P09의 S0~S9 1차 증거) = `v0.1.0` · 2차 끝(Q01~Q19 전부 머지 + H-50) = `v0.2.0` · 3차는 묶음마다 MINOR(D-098 · D-102). 절차는 `CONTRIBUTING.md` 5절(`chore/release-vX.Y.Z` → `release: vX.Y.Z` → 태그).

### 3.2 2차 작업 Q01~Q19 (받은 P10)

| ID | 목표 | 끝났다는 증거 | 의존 |
| --- | --- | --- | --- |
| Q01 | 사유 요약: LLM 요약 + 인용 대조(8자 이상, 원문 글자 그대로) + 별도 검증(CORRECT·WRONG·UNSURE) | 인용 대조 통과율 측정값 · WRONG은 버림 · UNSURE는 `check_needed=unsure` | P03 |
| Q02 | 가짜 개정·차단 대응 전부(급감 20%·조용한 정정 `.r2`·과거 해시 찾기·연속 실패 백오프) + 허브 매칭. `same_label_policy`(`auto_r2`·`review`)를 둘 다 만들고 기본은 `auto_r2`(D-072) | 규칙별 단위 테스트 · 표본 재실행 시 가짜 새 판 0 | P02 |
| Q03 | Playwright Lambda(컨테이너, 폰트·`wait_for`) | 브라우저 필요 기관 1건씩 자동 수집 | P02 |
| Q04 | 247건 전체 날짜 식별 + EventBridge Scheduler 일정 실행 | 247행 CSV · 기관별 추출률·걸린 시간 기록 | P03·Q02 |
| Q05 | Harness 수집 에이전트(SF `invokeHarness`, 실패 시 AI 보완) | CDK 배포 한 번 해 보고 되면(받은 13 §4) · 보완 결과가 manual과 구분 표시 | Q03 |
| Q06 | 파싱: 스캔 쪽 Textract(SF 비동기, `_ocr/` 재사용) · 표 규칙 전부 | 스캔 섞인 PDF 골든셋 통과 · 스로틀 시 동시 수 낮춤 | P04 |
| Q07 | parse-ci(GitHub Actions, AWS 없이 파싱 골든셋 회귀) + 일반 규칙 대체 경로 | 기준 미달 PR이 실패 | P04·P08 |
| Q08 | 적재: Map B(조항 비교·`clause_change`) + Glue 3종 분리 | 판 2개 문서의 `change_type` 산출 · `rqa-load`와 같은 결과(지문 대조) | P05 |
| Q09 | 적재 게이트 전부(10% 감소 보류·지문·일일 한도) + 개정 알림 SNS + 무효화 + 무효화 뒤 다시 잇기·구간 닫기(D-076) + 적재 Guardrails G3 | 게이트별 테스트 · 실질 변경 있을 때만 메일 · 무효화한 판이 검색에서 빠짐 | Q08 |
| Q10 | 그래프: YAML TBox + `tbox.py` 지도, 간선 ISSUED_BY·REPLACES·REFERENCES·ABOUT(ABOUT은 샘플 범위만, 전체 적용은 X41 뒤, D-103), 판 유효 구간 전부 | 적재 게이트 0건 · REFERENCES·ABOUT 표본 정밀도 기록 | Q08 |
| Q11 | 검색: 도쿄 Cohere 리랭크(폴백 포함) · 번역 질의 튜닝 · 기관 필터 완화 재검색 · 중복 접기 · `codes` 필터 | 리랭크 앞뒤 r@5 비교 · `rerank_fallback` 비율 기록 | P06 |
| Q12 | 에이전트: Strands Graph 6노드 + 호출 예산 | 질문 유형 3종 + 시점 질의에 각 1개 인용 답 · 라우터 재현율 측정(D-083) | P06·Q11 |
| Q13 | 도구 10종 Lambda 2개 + Gateway(MCP) + Policy(Cedar) | 도구마다 정상·0건 1회 · 허용·거부 시험 · 영향도 1건 인용 답 · `review` 등록 검증(D-083) | Q12·Q10(TBox·규칙 간선 묶음만) |
| Q14 | Guardrails(Standard) G1·G2 · Memory | 골든셋 정상 질문 차단 0 · 대화 이어가기 1회 | Q12 |
| Q15 | 웹 2차 화면 7개: 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과·개정 현황·관리(보기만, D-066 · D-085). `same_label_policy` 기본을 `review`로 | 화면별 E2E 1회 · 접근성 메모 항목 확인 | P07·Q08·Q13 |
| Q16 | 평가 지표 전부 + promptfoo 인젝션 + 그래프 사용률 | 보고서에 지표 전부 · 인젝션 세트 20~30개 결과 | P08·Q12 |
| Q17 | GitHub Actions CI/CD(OIDC 역할 2개(배포·평가) + `sub` 고정, PR: synth+cdk-nag·parse-ci / 배포·평가는 수동 실행만, D-088). 권한 경계 묶음은 만들지 않는다(D-103) | PR 검사 통과 · 평가 기준 미달 시 릴리즈 멈춤 | Q07·Q16 |
| Q18 | `RqaObservability`(대시보드·알람 — Lambda Errors·SF 실패·Budgets만, 신선도 등은 Scheduler를 켤 때 H-43, D-103) + 운영 멈춤 장치 전부 + 반출 스크립트 전체형 | 알람 1회 발생 시험 · 반출 1회 실행 | P05·P06·Q12(D-102) |
| Q19 | 패턴 승인 화면(`date_rules` 초안 검토) | 화면에서 승인 → PR 후보(사람이 올릴 패치 글·링크·결정 기록, 웹은 Git에 쓰지 않음, D-090) | Q15 |

- 이 리포는 CI `policy`에 gitleaks가 이미 있다. P00은 빌드·테스트 잡만 더하고 Q17은 배포·평가·cdk-nag·parse-ci를 더한다(`docs/inputs/README.md` 2절, D-017).
- Q05가 배포 시험에서 빠지면 R01은 "출처별 목록 화면" 경로로 하고(의존 Q10·Q15만) R02는 미룬다.
- 3차(후보 탐색·A2A·S3 Tables 이력·비교 KB·모델 비교·온라인 평가·로컬 비용 레이어)는 받은 P10에 없다. R로 4.11절에 정한다.

### 3.3 영역 × 차수

받은 브리프 §3 + 13 + 14를 합친 표. 3차 칸은 R 작업 ID를 붙였다.

| 영역 | 1차(꼭 · 한 사이클) | 2차(정교화) | 3차(R) |
| --- | --- | --- | --- |
| 수집 | 표본 50행 + 골든 정답 문서(입력 64행). Step Functions(Map) + Lambda(API·HTTP). 허브·브라우저·수동 행은 손으로 받아 `raw/`. 내용 해시로 변경 판단 | 허브 매칭 · Playwright Lambda · 가짜 개정·차단 대응 전부 · 247건 전체 · 일정 실행(Scheduler, 기본 꺼짐) · Harness 수집 에이전트 | 후보 탐색(R01) · A2A(R02) · 막힌 호스트 시간 간격 재시도(R04) |
| 날짜·결과 CSV | 날짜 규칙(코드) + 근거 계층 + 결과 CSV 18칸(사유 요약 칸은 비움) | 사유 요약(LLM + 인용 대조 + 별도 검증) · 패턴 승인 화면 | 개정 중요도(R05) · 날짜 선택·비교 보기(R15) |
| 파싱 | 법령 API XML + kordoc/pdfplumber + `html` 어댑터, `clauses.json`, 조항 수·누락 검사 | 스캔 쪽 Textract · 표 규칙 전부 · 파싱 골든셋 CI · 일반 규칙 대체 경로 | 파서 비교 실습(R06) |
| 적재 | 적재 SF: Map A → Glue 1개(`rqa-load`) → KB 수집 1회 → 스모크 | Map B(`clause_change`) · Glue 3종 분리 · 적재 게이트 전부(건수 게이트 포함) · 개정 알림(SNS) · 무효화와 다시 잇기 | S3 Tables 이력(R03) · 실행별 되돌리기·정정 알림(R10) |
| 벡터 DB | Bedrock KB + Aurora pgvector(HYBRID) + 메타데이터 필터(기관·시점) | 번역 질의 튜닝 · 도쿄 Cohere 리랭크 · 중복 접기 · `codes` 필터 | 비교 KB(R07) · 임베딩·KB 비교(R08) |
| 그래프 | `kg.node`·`kg.edge` 규칙 간선 3종(HAS_VERSION · HAS_CLAUSE · SUPERSEDES) + 도구 `revision_chain` | YAML TBox + `tbox.py` 지도 · 간선 9종 중 ISSUED_BY·REPLACES·REFERENCES·ABOUT · 그래프 도구 5종 · 판 유효 구간 전부 | EQUIVALENT_TO(R09) · 되돌리기(R10) |
| 에이전트 | AgentCore Runtime 위 Strands 에이전트 1개: 질의 처리 → 도구 3개(프로세스 안 함수) → 조합 → 인용 검증(코드) | Strands Graph 6노드 · Gateway(MCP) + Policy(Cedar) · 도구 10종 Lambda 2개 · Guardrails · Memory · 호출 예산 | 모델 비교(R11) · 온라인 평가(R12) · A2A(R02) |
| 웹 | CloudFront + S3 SPA + Lambda(FastAPI, SSE) + Cognito. 화면 2개: 채팅(인용 카드) · 결과 CSV 내려받기 | 조항 뷰어·개정 비교 · 검토함 · 평가 대시보드 · 수집 결과 화면 · 개정 현황 · 관리(보기만) · 패턴 승인(Q19) | 업로드(R13) · 모델 관리 고도화(R14) · 날짜 선택(R15) · 검토함 버튼 실행(R19) |
| 평가 | Q&A 골든셋 10~20문항(r@5·인용 정확도) + LLM 채점 스크립트 1개 + 날짜 골든셋 20건 | 지표 전부(언어별·유형별) · promptfoo 인젝션 · CI 게이트 · 그래프 사용률 | 온라인 평가(R12) |
| 운영·IaC | CDK 스택 6개, 수동 배포, CloudWatch 기본 로그, Budgets, 최소 반출·복원 스크립트 | `RqaObservability` 대시보드·알람 · GitHub Actions CI/CD(OIDC 역할 2개) · 반출 전체형 · 운영 멈춤 장치 전부. 권한 경계는 `profile = prodlike` 문서 표로만(D-103) | 비용 레이어 L0~L8(R16) · 로컬(R17) · 반출·재현(R18) |

- 1차의 원칙: 단계마다 핵심 요소를 한 번씩 경험한다. 2차에서 다시 만들지 않고 덧붙이기만 하도록 1차의 계약(ID·스키마·폴더·API)을 2차와 같게 둔다.
- 인증은 1차부터 Cognito + Runtime JWT 인바운드(받은 판단 A2의 0절 답: 1차부터).
- 실험(X01~X44)은 이 영역표 밖이다. 한 번에 하나만 켜고 같은 골든셋 판(`golden_sha`)·스크립트로 기준선과 비교하며 결과는 `docs/worklog.md`에 한 줄 남긴다(받은 14 §0, D-098).

## 4. 기능 요구 (F-ID)

근거: 받은 01 §1(F-ID 정본) · 받은 12 #6·#7·#11·#20 · 받은 13 §4 · 받은 P10 · 받은 prompts/README §1.

- ID는 받은 01의 `F{영역}-{번호}`를 그대로 쓴다(추적용 색인이고 계약이 아니다). 앞 숫자는 영역 번호라 단계 번호와 다를 수 있다(F6-01은 단계 S4). 번호 01~ 은 받은 01의 [1차], 21~ 은 [2차]다.
- ※ = 받은 01과 순서·형태가 달라진 것. 끝 열은 구현 세부를 쓰는 기준선 문서.
- 수치(2,000자/20%·8자·10% 등)는 모두 시작값이고 `config/thresholds.yaml`에 둔다(키 이름은 끝 열 문서).

### 4.1 수집 (S1)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F1-01 | 입력 CSV(`config/s1_sample.csv` ∪ `config/golden_docs.csv`, 64행, D-031)를 `manifests/input/`에 올리고 수집 SF를 `manual`로 실행 | [1차] | P02 | `06-collect-dates.md` |
| F1-02 | ※ 수집 SF: 대상 목록 → 출처별 탐색(API·HTTP Lambda) → 문서별 다운로드 Map. [1차] inline Map, [2차] Distributed Map(Q04) | [1차] ※ | P02 | `06-collect-dates.md` |
| F1-03 | 파일 검사(시그니처·HTML 위장·크기·열림·압축 폭탄) → 격리 `raw/_quarantine/` | [1차] | P02 | `06-collect-dates.md` |
| F1-04 | 파일 해시 + 내용 해시(출처별 정규화)로 NEW·CHANGED·UNCHANGED 판정 | [1차] | P02 | `06-collect-dates.md` |
| F1-05 | `raw/` 원문 + `.meta.json`, 레지스트리 트랜잭션(VER + LATEST), 결과 행(`RES`)·실행 요약(`RUN`) | [1차] | P02 | `04-data-model.md` |
| F1-06 | 자동으로 못 받는 행(`hub_match`·`hub_search`·`browser`·`manual`)은 `skip: manual_required` → `BLOCKED`. 사람이 받아 `raw/`에 넣으면 같은 해시·레지스트리 단계(`collector.stage=manual`). 같은 `site_code`의 `docs[]`에 직접 문서 주소가 있으면 `http`로 자동 수집한다(D-029) | [1차] | P02 | `06-collect-dates.md` |
| F1-07 | 매니페스트 생성(수집 finalize Lambda, 받은 12 #8) → 적재 SF `StartExecution.sync` | [1차] | P02·P05 | `06-collect-dates.md` |
| F1-08 | `kind`(regulation·list_page·not_a_regulation·version_of)는 입력·`docs[]` 값을 그대로 쓴다. `list_page`면 `check_needed = list_page`(D-034). 차단 패턴 → BLOCKED | [1차] | P02 | `06-collect-dates.md` |
| F1-09 | ※ robots.txt·요청 간격·User-Agent 준수. User-Agent 틀 `rqa-collector/{version} (+{contact})`(D-028). 같은 호스트 연속 2회 실패 시 남은 요청 생략은 호스트 상태 표가 생기는 [2차] Q02에서 한다([1차]는 문서 단위 `BLOCKED`·`ERROR` 기록만, D-102) | [1차] ※(연속 실패 생략은 [2차]) | P02 · Q02 | `06-collect-dates.md` 9.3절 · 14.2절 |
| F1-21 | Playwright 컨테이너 Lambda | [2차] | Q03 | `06-collect-dates.md` |
| F1-22 | 가짜 개정·차단 대응 전부(2,000자/20%, 과거 해시 복귀, `same_label_changed`, 허브 1회, 첨부 키) + 허브 매칭 + `same_label_policy`(D-072) | [2차] | Q02 | `06-collect-dates.md` |
| F1-23 | 247건 전체 날짜 식별 | [2차] | Q04 | `06-collect-dates.md` |
| F1-24 | EventBridge Scheduler 매일 1회(기본 꺼짐, 받은 13 §8), 조건부 요청(304), 신선도·탐색 급감 지표 | [2차] | Q04 | `06-collect-dates.md` |
| F1-25 | Harness 수집 에이전트(CDK 배포 한 번 해 보고 되면, 받은 13 §4) | [2차] | Q05 | `06-collect-dates.md` |

### 4.2 날짜·결과 CSV (S2)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F2-01 | API 필드와 일반 추출기(본문·파일 이름)는 승인 없이 항상 돈다. 사이트별 `sources.yaml` `date_rules`만 사람이 PR로 `approved: true`한 뒤 쓴다. 날짜를 못 찾았는데 승인된 규칙이 없으면 `pattern_missing`, 날짜 근거가 수집일뿐이면 `collection_only`(D-102) | [1차] | P02·P03 | `06-collect-dates.md` |
| F2-02 | 날짜 근거 계층 `date_basis`(api_field → text_effective → page_field → text → file_name → collection) + `date_snippet`(300자까지, D-035) + `confidence` | [1차] | P03 | `06-collect-dates.md` |
| F2-03 | 날짜 안전장치 4개(달력·1950년 이후·수집일 뒤 날짜 제한·일월 모호 꼴 거부), `check_needed` 코드. 코드가 여럿이면 우선순위로 한 값만 쓴다(D-038) | [1차] | P03 | `06-collect-dates.md` |
| F2-04 | 판 이력 = 레지스트리 판 목록 + 유효 구간(`valid_from`·`valid_to`·`window_state`) | [1차] | P03·P05 | `07-parse-ingest-kb.md` |
| F2-05 | 결과 CSV 18칸(`reason_summary`·`reason_quote`는 빈 값), UTF-8 BOM, `GET /api/collect/results.csv` | [1차] | P03·P07 | `05-contracts.md` |
| F2-21 | 사유 요약(LLM) + 인용 대조(8자 이상) + 다른 호출 검증(CORRECT·WRONG·UNSURE) | [2차] | Q01 | `06-collect-dates.md` |
| F2-22 | 날짜 패턴 승인 화면, 수집 결과 화면(`GET /api/collect/results`) | [2차] | Q19·Q15 | `11-web.md` |

### 4.3 파싱 (S3)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F3-01 | 형식 우선순위 `[api, hwpx, pdf, hwp]` 중 1개만 판으로 | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-02 | ※ 어댑터: 법령·행정규칙 API XML, kordoc(HWP5·HWPX·PDF), pdfplumber, `html`(받은 12 #20) → `blocks.json`. eCFR(`law_cfr`)은 입력 CSV에 21 CFR 본문 행이 없어 enum 값과 합성 픽스처만 두고, 어댑터는 입력에 행이 생길 때 만든다(3차 후보, D-103) | [1차] ※ | P04 | `07-parse-ingest-kb.md` |
| F3-03 | 분할 규칙 5종(WHO·EMA·FDA·법령·식약처) + 공통(머리글·표·별표·부칙 시행일) → `clauses.json`, `clause_key` 정규화(`clause_rules.yaml`) | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-04 | 품질 검사: 조항 수·번호 연속·빈 조항·누락 검사(coverage), `report.json`, 스키마 검사 2회 | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-05 | 미달 → `staging/review/` 항목(`parse_below`·`rules_mismatch` 등), 흐름은 계속. `rules_mismatch` 판은 싣지 않는다(D-040) | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-06 | 파서 버전 고정, `parser_version` 경로·필드. 꼴은 `parse-{semver}+kordoc-{버전}+rules-{h8}`(D-039) | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-21 | 스캔 쪽 Textract(페이지 단위, `_ocr/` 재사용) | [2차] | Q06 | `07-parse-ingest-kb.md` |
| F3-22 | 표 → 행 규칙 전부, 신구조문 대비표 판정, 개요식 번호·`parts_only`, 작은 규칙 | [2차] | Q06 | `07-parse-ingest-kb.md` |
| F3-23 | 파싱 골든셋 CI(parse-ci, AWS 없이, `_ocr` 픽스처) | [2차] | Q07 | `15-test-strategy.md` |
| F3-24 | 일반 규칙 대체 경로(`method: baseline`) 자동 전환. 1차는 재분할하지 않는다(D-040) | [2차] | Q07 | `07-parse-ingest-kb.md` |

### 4.4 적재 (S4)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F4-01 | 적재 SF: 매니페스트 검사 → 잠금(DynamoDB, 만료 시각) → 계정 검사(`sts` vs `target_account`) | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-02 | ※ Map A(판마다 파싱, 동시 5) → `staging/parse/`. [1차] inline Map, [2차] Distributed Map + ResultWriter(Q06) | [1차] ※ | P05 | `07-parse-ingest-kb.md` |
| F4-03 | Glue `rqa-load` 1개: `meta.clause` upsert · `kg` 3간선 · `review.item` INSERT · 판 판정 → 레지스트리 · `curated/kb/` 조각 + `.metadata.json`. 문서 단위로 다시 계산하고 목록에 없는 행은 닫는다(D-044) | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-04 | ※ 건수 게이트(출처별 조항 수 10% 넘게 감소면 KB 수집 안 함). 받은 12 #6으로 2차(첫 적재는 견줄 직전 실행이 없음) | [2차] ※ | Q09 | `07-parse-ingest-kb.md` |
| F4-05 | KB 수집 1회(`StartIngestionJob` + Wait 루프), `ingested_at` 체크포인트, 잠금 해제, `result_code`. 마무리는 SF SDK 통합(전용 Lambda 없음, 받은 12 #7) | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-06 | ※ 무효화(`action: invalidate` → 레지스트리 invalid · curated 삭제 · KB 수집 · `doc_status=invalid`). 2차 Q09다. 1차 매니페스트에 `invalidate`가 오면 `LOAD_FAILED`(D-042) | [2차] ※ | Q09 | `07-parse-ingest-kb.md` |
| F4-07 | KB 적재 후 스모크 검사 6개(실패 문서 0 · 자기 검색 · 기관별 질의 · 필터 · 과거 `as_of` 누수 0 · 옛 판이 현행으로 0). 자기 검색은 기관 층화 표본 20개 중 19개 이상 자기 1위(D-094) | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-21 | Map B(조항 비교 → LLM 분류·요약 → `meta.clause_change`) | [2차] | Q08 | `07-parse-ingest-kb.md` |
| F4-22 | Glue 3종 분리(kg-propose · abox-load · curated-build) | [2차] | Q08 | `07-parse-ingest-kb.md` |
| F4-23 | 적재 게이트 나머지(변경분만 쓰기, 적재 지문, 일일 한도 실패), 적재 Guardrails G3(`rqa-ingest-guard`) | [2차] | Q09 | `07-parse-ingest-kb.md` |
| F4-24 | ※ 개정 알림 SNS(실질 변경만), 무효화 뒤 사슬 다시 잇기·구간 닫기(D-076). 실행별 되돌리기·정정 알림은 3차(R10) | [2차] ※ | Q09 | `07-parse-ingest-kb.md` |

### 4.5 벡터 DB·검색 (S4·S6)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F6-01 | Bedrock KB 메인: Aurora pgvector, Titan V2 1024, 청킹 NONE, HYBRID | [1차] | P05 | `07-parse-ingest-kb.md` |
| F6-02 | 메타데이터 필터(기관·doc_type) + 시간·상태 필터를 도구가 강제. 기관 필터는 관할 묶음으로 넓힌다(D-030) | [1차] | P06 | `09-retrieval-agent.md` |
| F6-03 | `clause_ver_id`로 조각 묶기 → 상위 k 조항 | [1차] | P06 | `09-retrieval-agent.md` |
| F6-21 | 번역 질의(원문 + 번역 Retrieve 2번) 튜닝, 기관 필터 k 미만 재검색(D-052). 1차는 `search_clauses`를 한·영 두 번 불러 코드가 합침(받은 12 #11) | [2차] | Q11 | `09-retrieval-agent.md` |
| F6-22 | 도쿄 Cohere Rerank 3.5, `rerank_fallback`(받은 12 #18: 리랭크는 2차) | [2차] | Q11 | `09-retrieval-agent.md` |
| F6-23 | 근접 중복 접기(`dup_group`, 선택 칸 `dup_members[]`, D-082), `codes` 필터 | [2차] | Q11 | `09-retrieval-agent.md` |

### 4.6 그래프 (S5)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F5-01 | `kg.node`(Regulation·RegulationVersion·Clause) + `kg.edge` HAS_VERSION·HAS_CLAUSE·SUPERSEDES(같은 `clause_key`, 판 날짜 순) | [1차] | P05 | `08-graph.md` |
| F5-02 | TBox 검증 게이트 최소 검사 4항목(끊긴 간선·중복 ID·enum 밖 라벨·`evidence` 없음 = 0), `kg/presence.json`. 1차 라벨은 `kg/ids.py` 상수(D-046) | [1차] | P05 | `08-graph.md` |
| F5-03 | 도구 `revision_chain` 1개 | [1차] | P06 | `08-graph.md` |
| F5-21 | YAML TBox 4종 + `tbox.py` 그래프 지도, `kg_schema.yaml` enabled 스위치 | [2차] | Q10 | `08-graph.md` |
| F5-22 | 간선 ISSUED_BY·REPLACES·REFERENCES·ABOUT, 판→판 SUPERSEDES, Agency·Topic·ExternalRef 노드 | [2차] | Q10 | `08-graph.md` |
| F5-23 | 그래프 도구 5종(`describe_graph`·`find_anchor`·`graph_neighbors`·`traverse` + `revision_chain`), 판 유효 구간 전부, 줄어듦 가드(Q09가 만들고 Q10이 그래프로 넓힘, D-076) | [2차] | Q10·Q13 | `08-graph.md` |

### 4.7 에이전트 (S6·S7)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F7-01 | AgentCore Runtime 위 Strands 에이전트 1개, JWT 인바운드(Cognito) | [1차] | P06 | `09-retrieval-agent.md` |
| F7-02 | 질의 처리(번역 검색어·필터 추출: `as_of`·`agency`·`doc_type`·`include_draft`) | [1차] | P06 | `09-retrieval-agent.md` |
| F7-03 | 도구 3개(`search_clauses`·`get_clause`·`revision_chain`) = 프로세스 안 함수, 봉투·오류 코드는 받은 04 그대로 | [1차] | P06 | `05-contracts.md` |
| F7-04 | 조합(구조화 출력) → 인용 검증(코드: 반환 집합·판 유효·원문 일치) → "찾을 수 없음" | [1차] | P06 | `09-retrieval-agent.md` |
| F7-05 | 상한(도구 호출 5·LLM 호출 12·60초, D-096), `cannot_answer_reason`, `app.query_log` 비동기 기록. 1차 `abort`는 `time_limit`만(D-058) | [1차] | P06 | `09-retrieval-agent.md` |
| F7-21 | Strands Graph 6노드(`query`·`router`·`evaluate`·`compose`·`verify`·`review`, D-053), 재검색 ≤ 2 | [2차] | Q12 | `09-retrieval-agent.md` |
| F7-22 | Gateway(MCP) + Policy(Cedar P1~P5), 도구 10종 Lambda 2개 | [2차] | Q13 | `09-retrieval-agent.md` |
| F7-23 | ※ Guardrails G1·G2, Memory(SUMMARIZATION 끔·답 본문 저장 안 함, D-084), 호출 예산 전부. 프롬프트 정본은 Git이고 Bedrock Prompt Management는 만들지 않는다(D-060) | [2차] ※ | Q12·Q14 | `09-retrieval-agent.md` |

### 4.8 웹 (S8)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F8-01 | CloudFront + S3 SPA + FastAPI Lambda(Function URL, SSE) + Cognito Hosted UI | [1차] | P07 | `11-web.md` |
| F8-02 | 채팅 화면: 단계 표시(`stage`), 답(`final`), 인용 카드, "찾을 수 없음", 중단, 고정 문구(법률 자문 아님·수집 기준일, D-096) | [1차] | P07 | `11-web.md` |
| F8-03 | 결과 CSV 내려받기 화면(버튼 하나) | [1차] | P07 | `11-web.md` |
| F8-04 | API: `GET /api/health` · `GET /api/auth/me` · `POST /api/chat` · `POST /api/chat/{session_id}/stop` · `GET /api/collect/results.csv` · `GET /api/clauses?ver=`(선택). 1차 쿼리는 `?ver=`만(D-063). 정본 받은 10 §2 | [1차] | P07 | `05-contracts.md` |
| F8-21 | 2차 Q15 화면 7개(D-085): 조항 뷰어·개정 비교, 검토함, 평가 대시보드, 수집 결과 화면, 개정 현황, 관리(모델 보기·수집 대상 보기, 바꾸기는 R14, D-066). 8번째 패턴 승인 화면은 Q19(F2-22) | [2차] | Q15 | `11-web.md` |

### 4.9 평가 (S9)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F9-01 | Q&A 골든셋 10~20문항(+ 답 없음 최소 3 · 목표 6~8, D-070), `check_gold.py` 인용문 존재 검사. 형식은 JSONL `tests/golden/qa/qa_gold.jsonl`(D-068) | [1차] | P08 | `12-eval.md` |
| F9-02 | ※ 지표 r@5 · 인용 정확도 + LLM 채점(정확성·근거성 각 0~2, Opus) 스크립트 1개 → `app.eval_run`·`eval_item`. r@5 분모는 정답 문서가 적재된 검증 문항(D-094). 받은 01의 r@30은 2차에 "후보 재현율"로 잰다(Q16, `12-eval.md`, D-102) | [1차] ※ | P08 | `12-eval.md` |
| F9-03 | 날짜 골든셋 20건 대조(날짜 일치 + `date_snippet`이 원문에 있음) | [1차] | P08 | `12-eval.md` |
| F9-21 | 지표 전부(언어별·유형별·엄격/관대, MRR·doc@5, 후보 재현율, 그래프 인용률), promptfoo 인젝션 20~30, CI 게이트(값은 D-087) | [2차] | Q16 | `12-eval.md` |

### 4.10 운영·IaC (S0)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F0-01 | CDK 스택 6개(`RqaSecurity`·`RqaNetwork`·`RqaData`·`RqaAgent`·`RqaIngest`·`RqaWeb`), 수동 배포(WSL). 배포 수명 명령 `make deploy`·`pause`·`resume`·`down`·`down-all`(D-093). 일과 뒤 기본은 `make pause`(D-100) | [1차] | P01·P02·P05·P06·P07 | `13-infra-security-ops.md` |
| F0-02 | CloudWatch 기본 로그(14일), 요청당 JSON 로그 한 줄(EMF), Budgets(콘솔) | [1차] | P01 | `13-infra-security-ops.md` |
| F0-03 | `docs/worklog.md` 4칸 작업 로그(운영 기록은 이 파일 하나, D-024), `db/migrations` 롤백 짝 | [1차] | P00·P01 | `03-architecture.md` |
| F0-21 | `RqaObservability`(대시보드·알람·운영 SNS) | [2차] | Q18 | `13-infra-security-ops.md` |
| F0-22 | ※ GitHub Actions(PR: synth+cdk-nag·parse-ci, gitleaks는 이미 `policy` 잡 / 배포·평가: 수동 실행 `workflow_dispatch`만, D-088), OIDC 역할 2개(배포·평가) + `sub` 고정 | [2차] ※ | Q17 | `13-infra-security-ops.md` |
| F0-23 | ※ 반출 스크립트(전체형), 운영 멈춤 장치 전부. 권한 경계 부트스트랩은 만들지 않고 `profile = prodlike` 문서 표로만 둔다(D-103) | [2차] ※ | Q18 | `13-infra-security-ops.md` |

### 4.11 3차 R01~R19와 실험

받은 14 §1 + R19. 작업 하나 = intent 하나 = PR 하나. 3차의 F-ID는 따로 없고 R-ID를 요구 ID로 쓴다.

| ID | 요구(작업) | 끝났다는 증거 | 의존 | 설계 문서 |
| --- | --- | --- | --- | --- |
| R01 | 후보 탐색 단계: `sources.yaml` `discovery`, `meta.source_candidate`, `topics.yaml` 관련도로 새 규제 문서 후보를 검토함에 올림. 웹 검색은 AgentCore Web Search(X05) 또는 출처별 목록 화면 | 후보 10건 이상이 검토함에 뜨고 승인한 후보가 `sources.yaml` PR로 나감(자동 반영 없음) | Q05·Q10·Q15 | `06-collect-dates.md` |
| R02 | A2A: 수집 에이전트(Harness) ↔ Q&A 에이전트 | A2A 호출 1회 왕복, 권한은 Cedar로 제한 | Q05·Q13 | `09-retrieval-agent.md` |
| R03 | 실행 이력 레이크: S3 Tables `crawl_history`·`parse_snapshot`(Iceberg, `run_id` 키, `MERGE INTO`) + Athena 워크그룹 + 적재 지문 | 과거 시점 조회 1회 · 지문 대조로 적재 게이트 동작 | Q09 | `07-parse-ingest-kb.md` |
| R04 | 막힌 호스트 시간 간격 재시도(6 → 12 → 24 → 48 → 72시간, 1건씩) | 호스트 상태 표에 재시도 시각, 시험 입력으로 단계별 동작 | Q02·Q04 | `06-collect-dates.md` |
| R05 | 개정 중요도: `clause_change`를 규칙 + LLM으로 높음·보통·낮음 분류 → 알림·영향 화면에 사용 | 판정 근거(인용) 첨부 · 표본 20건 사람 대조 정밀도 기록 | Q08·Q09 | `07-parse-ingest-kb.md` |
| R06 | 파서 비교 실습: KB 기본 파서 · FM 파서 · Docling · (로컬) PaddleOCR-VL/MinerU | 파서별 경계 F1·누락·표 불일치 표 1장 | Q07 | `07-parse-ingest-kb.md` |
| R07 | 비교 KB: S3 Vectors 기반 `rqa-kb-compare`(다른 임베딩) + API `kb=compare` + 웹 토글. 그 전까지 `kb=compare`는 `400 INVALID`(D-059) | 같은 골든셋을 main·compare로 돌린 r@5·비용 비교 | Q11 | `09-retrieval-agent.md` |
| R08 | 임베딩·KB 비교: Titan V2 vs 한국어 특화 모델(X06a·X06b·X25)을 R07 경로로 | 언어별 r@5·MRR 표 | R07 | `12-eval.md` |
| R09 | EQUIVALENT_TO 간선(기관 간 같은 주제 규정, 규칙 + 사람) | 표본 20쌍 정밀도 ≥ 0.75 기록 후 `enabled` 결정 | Q10 | `08-graph.md` |
| R10 | 그래프 실행별 되돌리기 + 정정 알림(무효화 뒤 다시 잇기·구간 닫기는 Q09, D-076) | 잘못된 판을 무효화 → 사슬이 원래대로, 정정 메일 1통 | Q09·Q10 | `08-graph.md` |
| R11 | 모델 비교: SSM `/rqa/models/{node}`만 바꿔 노드별 모델 조합 비교. LiteLLM 계층은 여기서(D-060) | 조합별 점수·지연·비용 표 | Q16 | `12-eval.md` |
| R12 | 온라인 평가: AgentCore Evaluations로 배포일 질문을 전수 채점(D-103) | 배포일 전수 채점 결과 기록, 기준 미달 알람 1회 시험 | Q16·Q18 | `12-eval.md` |
| R13 | 업로드: 웹에서 PDF·HWPX를 올리면 `upload/` → `trust=untrusted` → 같은 파이프라인 | 업로드 1건이 검색·인용까지 | Q14·Q15 | `11-web.md` |
| R14 | 모델 관리 고도화: 관리 화면에서 모델 바꾸기(`PUT /api/admin/models/{node}`, allowlist 검증, SSM 쓰기, 변경 이력). 그날 SSM만 바뀌고 다음 배포에서 `config/models.yaml` 값으로 돌아간다(유지하려면 PR, D-100) | 허용 목록 밖 모델 거부, 변경 기록 남음 | Q15 | `11-web.md` |
| R15 | 웹 날짜 선택·비교 보기: 기준 시점(`as_of`) 직접 고르기, 두 시점 답 나란히 | 같은 질문을 두 시점으로 물어 다른 인용이 나옴 | Q15 | `11-web.md` |
| R16 | 비용 레이어 L0~L8: CDK context로 켜고 끄기(옵션 B: VPC 없는 서버리스) | 레이어별 배포·삭제 시간과 하루 비용 기록 | Q18 | `13-infra-security-ops.md` |
| R17 | 로컬 구성: docker compose(core·app·batch), `llm-proxy`, `config/runtime.{local,hybrid-kb}.yaml`, 어댑터(`anthropic_api`·`subscription`·`pgvector`·`minio`) | 같은 골든셋이 aws·hybrid-kb·local 3 프로필에서 돎 | R16 | `13-infra-security-ops.md` |
| R18 | 반출·재현: Aurora·레지스트리·S3를 반출해 로컬에서 다시 띄우기 | 반출본으로 로컬 결과 CSV·답이 AWS판과 같음 | R17 | `13-infra-security-ops.md` |
| R19 | 검토함 버튼으로 실행: 검토함에서 수집·적재 SF를 시작(`states:StartExecution` 한정, D-091) | 버튼 1회로 실행이 시작되고 그 밖 권한은 거부 | Q09·Q15 | `11-web.md` |

- 3차 순서(의존을 어기지 않는 추천, 번호는 그대로): R15 → R04 → R16 → R17 → R18 → R11 → R07 → R08 → R06 → R05 → R09 → R10 → R03(앞에 X39) → R01 → R14 → R19 → R13 → R02 → R12. Q19 뒤 2차 실측으로 한 번 다시 확인한다(D-098).
- 실험 X01~X44(일부 a·b)는 Q19 뒤가 기본이다. 보강안 판단에 필요한 측정은 실험이 아니라 해당 작업 카드의 측정 항목이다. 새 실험: X41 Topic 경유 대 필터 표본 · X42 어휘(BM25) 채널 · X43 벡터 결과 1홉 그래프 확장 · X44 도구 부분집합·코드 선행 검색(D-092).
- 먼저 해 볼 10개와 실험별 판단(로드맵·선택·조건부·합침·뺌)의 정본은 `17-experiments.md`다. X24는 실험이 아니라 P05·H-33의 측정으로 합쳤고, X06a·X06b(+X25)는 "R08 묶음" 한 항목이며, X41~X44는 10개 밖(3차 진입 점검에서 순위)이다(D-103).
- 프리뷰 기능은 서울 제공·요금·한국어 품질·라이선스를 쓰기 전에 공식 페이지로 다시 본다(받은 14 §5, H-51).
- 이 절의 R 작업 증거는 받은 14가 쓴 대로이며(R19 제외), 이 세션에서 외부 서비스 사실을 확인하지 않았다.

### 4.12 채택한 보강안 (GR)

`10-graphrag-review.md`의 보강안 가운데 채택한 것은 GR-ID를 요구 ID로 쓴다. 작업·증거 대응은 `16-traceability.md` 1.4절이 정본이다.

| 묶음 | GR-ID | 결정 |
| --- | --- | --- |
| 적재·그래프 | GR-01 · GR-02 · GR-03 · GR-04 · GR-05(A·B안) · GR-06 · GR-07 · GR-08 · GR-09 · GR-10 · GR-12 · GR-36 | D-044 · D-045 · D-048 · D-076 · D-077 · D-078 · D-079 · D-080 · D-092 · D-099 |
| 검색·에이전트 | GR-11 · GR-14 · GR-15 · GR-16 · GR-17 · GR-18 · GR-20 · GR-21 · GR-23 · GR-24 · GR-25 · GR-26 · GR-28 · GR-29 · GR-30 · GR-31 · GR-32 · GR-33 · GR-37 · GR-38 | D-030 · D-056 · D-057 · D-060 · D-062 · D-082 · D-084 · D-092 |
| 평가 | GR-27 · GR-34 · GR-35 | D-070 |
| 유지·실험 | 유지 GR-13 · GR-22 · 실험만 GR-19(X43). 채택 안의 일부를 실험으로: GR-07(X41) · GR-17(X42) · GR-27의 도구 부분집합(X44) · GR-37의 프롬프트 캐시(X19) | D-092 |

- 분류는 `10-graphrag-review.md` 3절과 같다: 채택 35 · 실험만 1 · 유지 2.

## 5. 비기능 요구 (NFR-ID)

근거: 받은 aidlc-v1 02 §5 · 03 §6~§8 · 05 §1~§2 · 받은 09 §1-1·§5·§8 · 받은 10 §2·§7 · 받은 13 §2·§6~§8 · 받은 12 #3·#12·#19 · 받은 06 §1·§15 · 받은 골든셋 README §4 · `AGENTS.md` 2·3·5절.

- NFR-ID는 **추적용 색인이지 계약이 아니다**. 다른 문서는 NFR-SEC-01 꼴의 ID로만 가리킨다.
- 결번: NFR-SEC-02 · NFR-COST-02(재번호 안 함). 새 요구는 그 분류의 다음 빈 번호를 쓴다.
- 기준 수치는 모두 시작값이다. `config/thresholds.yaml`의 `{영역}.{이름}`(중간 묶음은 `{영역}.{묶음}.{이름}`) 키로 두고(예 `agent.timeout_s` · `agent.max_tool_calls` · `web.daily_requests_per_sub` · `eval.gate.*`), 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다. 받은 문서에 없는 수치에는 결정 번호를 붙였다.
- 순서 칸은 그 요구를 처음 만족시키는 순서, 작업 칸은 그 요구를 만들고 확인하는 작업이다(`16-traceability.md` 1.2절과 같다).

| ID | 요구 | 측정 가능한 기준 | 순서 | 작업 | 근거 |
| --- | --- | --- | --- | --- | --- |
| NFR-SEC-01 | 공개 리포 금지 목록: 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일·비밀값·조직 이름·비공개 데이터를 넣지 않는다. 예시 계정은 `111111111111`·`123456789012`만. 장기 키 없음(Actions는 OIDC만, 로그인은 SSO 임시 자격) | `bash scripts/check-policy.sh`와 CI gitleaks 통과 · 저장소·Actions 시크릿에 장기 AWS 키 0. 수집 원문은 S3에만, 픽스처는 직접 쓴 짧은 글·짧은 발췌 | [1차] | P00 | 받은 13 §2·§8 · 받은 P10 Q17 · `AGENTS.md` 3·7절 |
| NFR-SEC-03 | 하드코딩 금지: 계정 ID·리전·ARN·시크릿·모델 ID·User Pool ID는 context·환경 변수·SSM·스택 간 참조로(`CfnOutput`은 쓰지 않음, D-102). `allowed_accounts` 밖 계정이면 실행 중단 | 코드 검색 0건 · `cdk synth`가 `allowed_accounts` 밖 계정에서 실패 | [1차] | P00·P01 | 받은 aidlc-v1 03 §7 · 받은 01 S0 |
| NFR-SEC-04 | 웹 보안: 수집 원문·LLM 답은 신뢰하지 않는 입력. 답변 마크다운 HTML 끔, `dangerouslySetInnerHTML` 금지, 원문 링크 `rel="noopener noreferrer"`, 표 HTML은 DOMPurify 허용 목록, CSP·HSTS·nosniff. SPA 토큰은 `sessionStorage`(localStorage 금지), access·id 30분·refresh 8시간(D-064) | Function URL 직접 호출 403 · 코드 검사 · promptfoo 인젝션 세트 20~30개(HTML·스크립트를 심은 가짜 조항) | [1차] / 인젝션 세트 [2차] | P07·Q16 | 받은 10 §7 · 받은 01 S8 · 받은 P10 Q16 |
| NFR-SEC-05 | 안전 규칙(사용자 식별·권한·비밀 처리)은 코드 한 곳(모듈·어댑터 하나). 파일 경로 입력은 작업 폴더 안인지 검증. `sub`는 토큰에서만 읽는다 | 해당 모듈 외 중복 구현 0 · 경로 이탈 입력 거부 테스트 | [1차] | P00·P06 | `AGENTS.md` 2절 |
| NFR-AUTH-01 | 인증은 1차부터 Cognito + Runtime JWT 인바운드. 사슬: SPA → FastAPI(`X-Auth-Token`) → Runtime(`Authorization: Bearer`). CloudFront OAC + Function URL `AWS_IAM`, JWT 검증, WAF 없음. Cognito 셀프 가입 끔 | 토큰 없는 호출 거부 · 401 뒤 갱신·1회 재시도 테스트 | [1차] | P06·P07 | 받은 판단 A2 · 받은 10 §4 · 받은 aidlc-v1 02 §5·03 §4 |
| NFR-AUTH-02 | 역할 판정: 1차는 FastAPI가 `cognito:groups`를 직접 확인(그룹 없으면 `user`), 2차는 Pre-token Lambda `rqa_role` + Cedar. `require_role()`은 `rqa_role` claim이 있으면 그것, 없으면 `cognito:groups`를 읽어 전환 시점에 코드가 바뀌지 않는다 | reviewer가 아닌 사용자의 검토함 API 403 · Cedar 허용/거부 시험 기대대로 | [1차] / [2차] | P07·Q13·Q15 | 받은 12 #12 · 받은 10 §1-1 |
| NFR-GND-01 | 인용 검증(코드): 인용문이 반환 집합 안의 조항 원문에 정규화 후 그대로 있고 그 판이 유효해야 한다. 탈락 인용은 버리고 근거가 없으면 `cannot_answer` + 사유. 도구가 돌려주지 않은 `clause_ver_id`는 `final`에 없음 | 인용 검증 테스트(통과·탈락·전부 탈락) 통과 | [1차] | P06 | 받은 09 §1·§4 · 받은 aidlc-v1 02 §3 |
| NFR-GND-02 | 지어내지 않기: 답 없음 문항에 "찾을 수 없음". 날짜는 코드가 정하고 LLM은 사유 요약만 쓴다 | 답 없음 문항에서 지어낸 답 0건 · 답 있는 문항의 `cannot_answer` 20% 이하(시작값, 검증 문항 17개면 3개까지) | [1차] | P06·P08 | 받은 골든셋 README §4 · 받은 aidlc-v1 05 §2 |
| NFR-GND-03 | 사유 요약의 인용은 원문에 글자 그대로 8자 이상, 다른 호출이 CORRECT·WRONG·UNSURE로 검증. WRONG은 버리고 UNSURE는 `check_needed=unsure` | 인용 대조 통과율 ≥ 70%(받은 01 S2 2차 증거) | [2차] | Q01 | 받은 P10 Q01 · 받은 01 §2 |
| NFR-GND-04 | 확신도 표시: 높음 ≥ 0.8 · 보통 ≥ 0.5 · 낮음, `low_evidence`면 "근거 약함". LLM 호출에 `temperature`를 보내지 않고 노드별 `effort`와 코드 검사로 흔들림을 줄인다(D-096) | UI 칩에 글자 포함 · 로그 `model_cfg` | [1차] | P06·P07 | 받은 10 §1-2 · 받은 09 §1-1 |
| NFR-TIME-01 | 시점 정확성: `valid_from ≤ as_of < valid_to AND doc_status = final`을 도구 코드가 강제(YYYYMMDD 정수, 현행 `99991231`). 과거 판도, 폐지된 문서의 판도 `final`로 두고 유효 구간으로만 가른다(폐지 판은 `valid_to = 폐지일`, D-099) | 과거 시점 질의가 과거 판 인용 · 쓰기 전 필터 누락 테스트 0 | [1차] | P05·P06 | 받은 12 #3 · 받은 브리프 §4 |
| NFR-TIME-02 | 판 유효 구간: 시작일 = 시행일 → 발행일 → 발행 기준 판 날짜(수집일은 쓰지 않음), 반열림. 수집일 기준 판(`version_basis = collection`)은 시점 질의에서 제외. 시작일을 모르는 판은 센티널 `10000101`을 쓰고 화면에는 "시작일 모름"(D-043) | 구간 겹침 0 · 현행 판 1개 · "현행" 칩은 `valid_to=99991231`이고 `final`일 때만 | [1차] | P05 | 받은 12 #19 · 받은 aidlc-v1 02(FR-L2)·03(제약 4번) · 받은 10 §8 |
| NFR-TIME-03 | 날짜 안전: 달력 유효·1950년 이후·수집일 뒤 날짜 제한·일월 모호 꼴 거부. 모든 날짜에 `date_basis`와 `date_snippet`. 수집일까지 내려가면 시행일 칸을 비우고 `collection_only` | `status`가 `NEW`·`CHANGED`·`UNCHANGED`인 모든 행에 날짜 또는 `check_needed`(D-094) · 기관별 추출률 80% 이상 · `collection_only` 20% 이하(시작값). 추출률 분모 = 그 기관의 `kind=regulation`이고 수집에 성공한 행, 분자 = `date_basis ≠ collection`인 날짜가 1개 이상인 행 | [1차] | P03 | 받은 01 F2-03 · 받은 aidlc-v1 05 §2 |
| NFR-PERF-01 | 요청 상한: 도구 호출 5 · LLM 호출 12 · 전체 60초(Runtime 타이머, D-096). 60초를 넘으면 `abort{time_limit}`, LLM 호출 상한에 닿으면 조합으로 건너뛰고 근거가 없으면 `budget_exceeded`(D-058). 도구 응답은 `max_items`·`max_chars` 넘으면 `truncated` + `next_offset` | 느린 도구 시험에서 60초에 `abort` · 호출 카운터 로그. 적재 쪽 호출 한도 초과 실행은 실패(남은 문서를 건너뛰고 넘어가지 않음) | [1차] | P06 | 받은 09 §1-1 · 받은 aidlc-v1 03(제약 18번) |
| NFR-PERF-02 | 응답 지연: `: ping` 첫 바이트 1초 안, `meta`·첫 `stage` 5초 안(웜 기준 — 웜 = 직전 질문 뒤 5분 안, 콜드 값은 기록만, D-102), 점검 질문 전부 60초 안. FastAPI Lambda 제한 120초 | `curl` 시험 · 골든셋 실행에서 `abort{time_limit}` 비율 5% 이하(시작값) | [1차] | P07 | 받은 10 §1 증거 · 받은 aidlc-v1 02 §5 · 받은 09 §8 |
| NFR-PERF-03 | Aurora 0 ACU 재개: `DatabaseResumingException`이면 지수 백오프 재시도(`aurora.resume_retries: 5`, 정본 `03-architecture.md`, D-102). 5초 넘으면 화면에 "DB 깨우는 중" 안내 | 재개 시험 · 상태 `sending` 표시 · 재개 지연 측정값 기록(H-33) | [1차] | P06·P07 | 받은 09 §8 · 받은 10 §1-2 |
| NFR-PERF-04 | 배치 시간: 스택 하나 배포 20분 안, 첫 실행 64행 수집 30분 안(시작값, 넘으면 기록하고 시작값을 고침, D-102). 측정값은 기록 | 배포·수집 시간 기록(S0·S1) | [1차] | P09 | 받은 aidlc-v1 05 §2 |
| NFR-COST-01 | 쓰는 날만 돌린다: 일과 뒤 기본은 `make pause`(Scheduler 끔·웹 Lambda 동시성 0·실행 중 SF 중지, 스택은 전부 남김)라 Cognito 사용자·`sub`·CloudFront 도메인·레지스트리 판 이력·수집 원문·평가 기록이 그대로다. 오래 안 쓸 때는 반출 뒤 `make down-all`, `make down`(`RqaWeb`·`RqaIngest`·`RqaAgent`·`RqaObservability` 삭제)은 고장·재설치용(D-093 · D-100). 쉬는 동안 상시 비용은 월 4~8 USD(추정, H-41). Budgets 월 20·50·100 USD 알람 3개(실제 + 예측, 크레딧·환불 제외)를 먼저 건다. 고정비 최소: NAT·IGW·퍼블릭 서브넷·인터페이스 엔드포인트 0, Aurora 최소 0 ACU(최대 ACU 4, 시작값), 비용 태그 `project=rqa` | Budgets 3개 존재(P01 머지 뒤 첫 배포 전, H-19) · 쉬는 동안(`make pause`) 상시 비용(Aurora 저장소·KB·KMS 키·Secrets·CloudTrail 버킷)을 Cost Explorer로 확인(H-41) · CDK assertions 불변식 | [1차] | P01·P09 | 받은 13 §8 · 받은 `aws_setup.md` §1 · 받은 aidlc-v1 03 §4·§7 · 받은 판단 B16 |
| NFR-COST-03 | 모델 사용: Haiku 위주. 조합 노드도 Haiku 5.5로 시작해 P08 골든셋에서 Sonnet 5.5와 한 번 견준다(D-057, H-38). Opus 채점은 골든셋 실행 때만. 요청 수 일일 상한 시작값 `web.daily_requests_per_sub: 200`(Q18). 247건 전체 수집(Q04)·Scheduler는 비용을 잰 뒤 켠다(Scheduler 기본 꺼짐) | 비용 칸은 실측과 추정을 나눠 기록 | [1차] / [2차] | P06·P08·Q04 | 받은 13 §8 · 받은 14 §5 |
| NFR-OPS-01 | 관찰: CloudWatch 로그 보존 14일, 요청당 JSON 로그 한 줄(EMF). 요청 1건마다(끝 이벤트 종류와 무관) `app.query_log` 1행(비동기, 실패해도 답에 영향 없음, D-102). `query_id`(FastAPI 발급)·`trace_id`를 끝까지 전파(D-026). 2차: 대시보드·알람·운영 SNS·`result_code`·잠금 | 로그 필드 확인 · `query_log` 행 · [2차] 알람 1회 발생 시험 · 반출 1회 실행(Q18) | [1차] / [2차] | P01·P06·Q18 | 받은 01 F0-02 · 받은 09 §8 |
| NFR-OPS-02 | 작업 기록: `docs/worklog.md` 4칸(배경·작업·결과·후속), 덧붙이기만. 측정값·시작값 변경·실험 결과·배포 확인 수치를 여기에 적고 한 일은 `CHANGELOG.md`·`PROGRESS.md`에(D-024). DB 변경은 `db/migrations/{날짜}_{이름}.sql` + `_rollback.sql` 짝 | PR마다 worklog 줄 · 마이그레이션 짝 검사 | [1차] | P00·P01 | 받은 01 F0-03 · 받은 aidlc-v1 03 §5 |
| NFR-REPRO-01 | 멱등: 같은 내용 해시는 다시 쓰지 않음. 같은 입력 → 같은 표본 목록. 같은 매니페스트로 적재 2회. CDK로 내린 뒤 다시 올릴 수 있음. 파서 버전을 고정하고 `parser_version` 경로·필드에 기록. 파싱 의존성 잠금이 바뀌면 `parse-{semver}`를 올린다(D-039) | 적재 2회 뒤 `meta.clause`·`kg.node`·`kg.edge` 행 수와 `curated/kb/` 객체 수가 같고 두 번째 실행의 새 판 0 · `eval/sample_s1.py` 출력이 `s1_sample.csv`와 바이트까지 같음(`pick=must` 포함) · 스택별 배포 시간 기록 · `parsed/…/{parser_version}/` | [1차] | P02·P04·P05 | 받은 01 S1 · 받은 13 §3 · 받은 aidlc-v1 02 §5·03(제약 14번) |
| NFR-EXT-01 | 확장성: 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)은 덧붙이기만. 2차는 새 필드·새 행·새 리소스·새 도구·새 enum 값만 더함(D-074). 바꿔야 하면 코드 전에 묻는다 | 2차 PR에서 1차 계약 diff는 추가만 · `make contracts`가 하위 호환을 검사(D-027. P00은 스키마↔Pydantic 대조만, 이력 대조 검사기는 첫 MINOR 올림 PR에서, D-103) · `rqa_common` 한 패키지(사본 금지) · 도구 핸들러는 모르는 인자 키 무시 | [1차] | P00 | 받은 01 §3 · `AGENTS.md` 7절 |
| NFR-POL-01 | 외부 사이트 예절: robots.txt Disallow는 예외 없이 `BLOCKED(robots_disallow)`(예외는 Q02 이후 `robots_override` + `reason`을 PR로만). robots.txt가 4xx면 제한 없음으로 보고 진행하고, 5xx·타임아웃·연결 실패면 그 실행에서 그 호스트를 `BLOCKED`로 둔다(RFC 9309). 같은 호스트 요청 간격 기본 0.4초(SF Wait로 기다리는 곳은 1초로 올림. Crawl-delay가 더 크면 그 값, 최대 60 — 예 FDA 60초). User-Agent 틀 `rqa-collector/{version} (+{contact})`, `{contact}`는 CDK context `collector_contact`로만 넣고 커밋하지 않는다. 비면 이름·버전만 쓰고 실행 요약에 경고(D-028, H-25). 로그인·CAPTCHA가 필요한 사이트는 받지 않고, 이용 조건 미확인 사이트의 원문은 S3에만 둔다. [2차] Q02: 같은 호스트 연속 2회 실패면 남은 요청 생략·기록(호스트 상태 표, D-102) | 규칙별 단위 테스트 · 결과·보고서에 예외 건수 | [1차] / 연속 실패 생략 [2차] | P02·Q02 | 받은 13 §6(받은 판단 A10·A11) · 받은 06 §1 · 받은 01 F1-09 |
| NFR-A11Y-01 | 접근성: 답변 영역 `aria-live="polite"`(`final`에서만), `[n]`은 버튼(누르면 카드로 포커스), 확신도 색에 글자 병기, 키보드(Enter 보내기·Esc 중단·Tab 카드 이동), 조항 DIFF는 `[-]`·`[+]` 기호 + 색 | 화면별 항목 확인(Q15 증거) | [1차] / [2차] | P07·Q15 | 받은 10 §7·§8 |
| NFR-TEST-01 | 테스트 가능성: 단위 테스트는 AWS 없이(가짜 어댑터·moto·CDK assertions). SQL 테스트는 PR CI의 PostgreSQL 서비스 컨테이너(마커 `pg`, D-050). 규제 사이트는 자동 테스트에서 부르지 않음(`tests/live`는 수동). 모델·클라우드 호출 테스트보다 mock 우선. `.only(`·조건 없는 `.skip(` 금지 | `make test` 실패 0 · AWS 호출 0 | [1차] | P00 | `AGENTS.md` 3·5절 · 받은 prompts/README §4 |

## 6. 제약

근거: 받은 브리프 §1 · 받은 aidlc-v1 03 §1~§4 · 받은 13 §1~§6 · 받은 12 #14~#16 · `AGENTS.md` 2·3·7절.

| 구분 | 제약 |
| --- | --- |
| 리전 | 서울 `ap-northeast-2`. 리랭크만 도쿄(2차 Q11). 모델: Claude 5.5 Haiku·Sonnet·Opus(글로벌 추론 프로파일, 서울 단가 확인 필요), 임베딩 Titan Text Embeddings V2 |
| 서버리스·고정비 | Step Functions·Lambda·Glue Python Shell(1개)·Aurora Serverless v2(0 ACU, **Data API만**)·DynamoDB·Bedrock KB·AgentCore Runtime·CloudFront·Cognito. 쓰지 않음: Neptune · OpenSearch · Aurora DSQL · Aurora 퍼블릭 접근 · NAT·IGW·퍼블릭 서브넷·인터페이스 엔드포인트 · WAF · BDA · Athena Federated Query · Glue Connection · EBS·EFS |
| IaC | AWS CDK(Python). 스택 6개(`RqaSecurity`·`RqaNetwork`·`RqaData`·`RqaAgent`·`RqaIngest`·`RqaWeb`) + 2차 `RqaObservability`. 계정·리전은 context로만, 계정 값은 `cdk.json`에 두지 않음 |
| 언어·스택 | 확정(D-021): Python 3.12(공용·Glue 코드 `common/`·`glue/`·`kg/`는 3.9 문법, 받은 판단 B13) · `uv` · AWS CDK(Python) · Strands + AgentCore · FastAPI + React(Vite) · Node 24.22.2(`AGENTS.md` 2.1절, 파싱 컨테이너·SPA·CDK CLI, D-041). P00은 스택을 다시 묻지 않고 파일을 만들며 버전 핀은 설치 시점 값으로 한다. Glue Python Shell 버전은 확인 필요(받은 판단 C3) |
| 모델 설정 | 모델 ID의 정본은 `config/models.yaml`이고 SSM `/rqa/models/*`는 배포 때 그 값으로 만든다. 모델을 바꾸려면 `models.yaml`을 PR로 고친다(D-100, H-38). 코드는 SSM에서 읽고 모델 ID 문자열을 두지 않는다. SSM 값을 바꾸면 30초 안에 다음 요청이 새 모델을 쓰고(로그 `model_cfg`, 받은 09 1차 수용 기준) 다음 배포에서 `models.yaml` 값으로 돌아간다. 키: `{query,router,evaluate,compose,grader}`(1차에 함께 만들고 `evaluate`는 Q12부터 읽음) · `reason`(Q01, 받은 판단 B15) · `kg_propose`·`kg_verify`(Q10). 허용 목록은 `config/models.yaml` `allowed[]`(D-060) |
| 개발 방식 | AI-DLC v2(2.11.3) + Claude Code(VS Code). Kiro·AI-DLC v1·협업 장치 없음. 작업 하나 = intent 하나 = 브랜치 하나 = PR 하나. 산출물은 `aidlc/`(받은 `aidlc-docs/` 안 씀). scope는 사람이 `--scope`로 고른다(추천표 `14-delivery-plan.md` 9절, D-097) |
| 에이전트가 하지 않는 일 | AWS 호출·배포(코드·단위 테스트·`cdk synth`까지), 규제 사이트 자동 호출(`tests/live`는 수동), `/aidlc` 질문·게이트 대리 진행, 승인 우회 변수 설정 |
| 계약 | ID·S3 경로·레지스트리 키·스키마·도구 이름·API 경로·오류 코드 8종·`cannot_answer_reason` 5종·SSE 이벤트 5종(+ping)·결과 CSV 18칸은 덧붙이기만. 고정 목록 전체는 `05-contracts.md` 10.1절 |
| 공개 리포 | NFR-SEC-01. `cdk.context.json`·`cdk-outputs.json`·`*.local.json`·`.env*`·`*.pem` 커밋 금지. 기존 시스템 코드·비공개 데이터 반입 없음(규칙·형식·숫자만). Claude Code 권한 초안은 개인 `.claude/settings.local.json`에만(D-023) |
| 배포·상태 보존 | 사람이 로컬(WSL)에서 쓰는 날만 `make deploy`. 일과 뒤는 `make pause`로 멈추고 스택은 전부 남긴다(Cognito User Pool도 `RqaData`에 있음). 오래 안 쓰면 반출 뒤 `make down-all`, `make down`은 고장·재설치용(D-093 · D-100). 사람의 로컬 확인 배포는 `develop`에서도 하고, Actions 배포(`cd.yml`)는 `main`에서만 OIDC 역할 + 수동 실행 + 승인 환경으로(Q17, D-088 · D-102) |
| 외부 호스트 | 생성·테스트 코드는 허가 없는 외부 호스트를 부르지 않는다. AI-DLC MCP 서버는 꺼 둠(`--mcp none`) |
| 문서·표기 | 날짜·일정 약속 없음, 팀·역할·행사 전제 없음, 코드 식별자·주석은 영어. ID·이름 규칙은 `00-conventions.md` |

## 7. 단계 S0~S9 수용 기준

근거: 받은 01 §2 · 받은 aidlc-v1 05 §2(수치) · 받은 12 #6 · 받은 판단 B4 · D-037 · D-051 · D-094.

단계마다 1차 증거를 먼저 통과하고 2차는 같은 단계의 2차 증거를 더한다. 기준 숫자는 시작값이다. "가장 이른 확인 작업"은 그 작업을 머지한 뒤 **다음 배포일**에 배포해 확인할 수 있는 증거를 뜻하고, P09에서 전체를 다시 확인한다(D-037 · D-102).

| 단계 | 기능 | 1차 끝났다는 증거 | 가장 이른 확인 작업 | 2차에 더하는 증거 |
| --- | --- | --- | --- | --- |
| S0 계정·기반 | F0-01·02 | Haiku 5.5·Sonnet 5.5·Titan V2 각 1회 호출 성공 · 스택 6개 배포 시간 기록(한 스택 20분 안) · CloudFront 경유 POST·SSE 왕복 1회 · `cdk synth`가 `allowed_accounts` 밖 계정에서 실패 | P01(스택 3개·모델 호출·계정 검사) · P07(POST·SSE) | 도쿄 Rerank 1회 · `RqaObservability` 배포 · OIDC 역할로 `cdk diff` 1회 |
| S1 수집 | F1-01~09 | 자동 대상 행의 성공 수를 기록하고, 직접 주소·`manual_put`으로 받은 파일을 더해 기관 8개 층 모두 1건 이상 `raw/`에 있음(수집 자동화율 기록, D-094) · 입력 행마다 레지스트리 결과 행 `RES#{run_id}#{site_code}`(CSV `status` 포함) · 같은 매니페스트로 적재 2회 → 건수 동일(NFR-REPRO-01의 정의) · 첫 실행 64행 30분 안(넘으면 기록하고 시작값을 고침) | P02("적재 2회 동일"은 P05) | 247건 탐색 · Playwright 사이트 자동 수집 · Scheduler 1회 실행 · 신선도 지표 |
| S2 날짜·CSV | F2-01~05 | 입력 행 CSV가 내려받아지고 `status`가 `NEW`·`CHANGED`·`UNCHANGED`인 행은 날짜 또는 `check_needed`가 있음(D-094) · 18칸 순서 일치(스키마 검사) · `kind` 빈 행 0 · 실패 행이 있어도 SF 완료 · 파일이 UTF-8 BOM으로 시작하고 엑셀에서 한글 정상 · 기관별 추출률·`collection_only` 비율 기록(NFR-TIME-03) | P03(웹 내려받기는 P07) | `reason_summary` 인용 대조 통과율 ≥ 70% · 247행 CSV |
| S3 파싱 | F3-01~06 | regulation 문서마다 `clauses.json`·`report.json`이 있고 스키마 통과 · `report.coverage.missing` 기록 · 미달 문서는 `review.item`에 있음 · `sources.yaml`에 `expected_clauses`가 있는 문서는 기대 조항 수 ±10% · missing 0(시작값, 받은 aidlc-v1 05 §2). 그 밖 문서는 `report.json` 자체 검사 통과 | P04(로컬·컨테이너 스모크) · P05(SF Map A) | Textract 스캔 쪽 1건 · parse-ci가 PR에서 돎 · 파싱 골든셋 경계 F1 ≥ 0.95(목표) |
| S4 적재·KB | F4-01~03·05·07, F6-01 | KB 적재 후 스모크 통과(실패 문서 0 · 기관 층화 표본 20개 중 19개 이상 자기 1위 · 기관 8개 층마다 표본 질의 결과 1건 이상 · 숫자 필터 + HYBRID Retrieve 1회 · 과거 `as_of` 누수 0 · 옛 판이 현행으로 0, D-094) | P05 | 건수 게이트(F4-04) · 무효화 1건이 검색에서 빠짐(F4-06 ※) · `meta.clause_change` 행 · Glue 3종 순서 실행 · 개정 알림 메일 1통(실질 변경만) |
| S5 그래프 | F5-01~03 | TBox 게이트 0건 · `kg/presence.json` 생성 · 개정 전후 쌍 문서 1개(표본의 `api_law` 문서 1건의 현행 + 직전 연혁판, `backfill.versions`)의 `revision_chain`이 판 2개 이상 · 구간 겹침 0 · 현행 판 1개 | P05(SQL로 사슬 확인) · P06(도구) | 필수 간선 5종(`HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`·`REPLACES`·`ISSUED_BY`) · REFERENCES·ABOUT 표본 20건 정밀도(0.9·0.8) · 도구 5종 |
| S6 검색·도구 | F7-03, F6-02·03 | 도구 3개마다 정상 1회·0건 1회(`not_confirmed=true`) 응답 · r@5 첫 측정 기록(r@5 0.6 이상, 시작값). r@5 분모는 정답 문서가 적재된 검증 문항이고 분모 수를 함께 적는다. 분모가 10 미만이면 참고값(D-094) | P06(r@5 측정은 P08) | 도구 10종 단독 호출 · 번역 질의·리랭크 전후 r@5 · 후보 재현율(Q16) · `rerank_fallback` 비율 |
| S7 에이전트 | F7-01~05 | 유형 3종(조항 검색·개정 이력·기관 비교)에 각 1개씩 인용이 붙은 답 · `as_of` 질의 1건이 과거 판을 인용하거나 `version_not_found`(D-051) · 답 없음 문항에 `cannot_answer=true` · 답 있는 문항의 `cannot_answer` 20% 이하(NFR-GND-02) · `app.query_log` 행 생김 · 점검 질문 전부 60초 안 | P06 | 유형 4종(영향도 포함, Q13) · 라우터 도구 재현율 ≥ 0.85, 평균 호출 ≤ 3 · Cedar 허용/거부 시험 |
| S8 웹 | F8-01~04 | 브라우저에서 로그인 → 질문 1개 → 단계 표시 → 답·인용 카드 · CSV 파일이 열림 · Function URL 직접 호출은 403 · 첫 stage 5초 안(웜 기준) | P07 | 화면 8개(Q15 7개 + Q19 1개, D-085) · 검토함 결정 기록 · 평가 대시보드 |
| S9 평가 | F9-01~03 | 골든셋 실행 1회가 `app.eval_run`·`eval_item`에 기록 · r@5·인용 정확도·LLM 채점 점수 · 날짜 골든셋 20건 대조 결과 · 점수는 인용문 존재 검사(`check_gold.py`)를 통과한 문항만 · 수치를 `docs/worklog.md`의 해당 실행 줄에 기록 | P08 | CI 게이트(수동 실행 평가, 커밋한 기준선 `eval/baselines/qa_all.json` 대비, D-087 · D-088 · D-102) · promptfoo 결과 · 신뢰구간(Wilson, D-103) |

- 배포일 묶음 추천: P03 뒤 · P05 뒤 · P08 뒤(`14-delivery-plan.md`).
- 1차 자동 수집 대상은 표본 50행 중 28행(수동 22)이다. 첫 실행 64행 기준으로는 수동 30 · 자동 34이고 수집 자동화율의 분모는 34다(H-27). MFDS·ICH 층은 손으로 받은 파일로만 채워지므로 S1·S6·S9 수치는 손으로 받은 파일 수와 함께 읽는다(H-27).
- 막힐 때(받은 01 §2.1): 같은 단계 안에서 "그래도 안 되면"으로 가고 내려놓은 것은 `docs/worklog.md`에 남긴다. 1차에서 먼저 내려놓는 것은 표본 줄이기(기관당 3건 = 29건)다. 받은 01이 같이 적은 무효화·건수 게이트는 이 기준선에서 이미 2차다. 받은 문서의 시간 한도는 행사 기준이라 쓰지 않는다.
- 측정값은 `docs/worklog.md`에 적는다(받은 aidlc-v1 05의 "값" 칸 대신).

## 8. 사람이 할 일 (코드로 못 만드는 것)

근거: 받은 13 §6·§7 · 받은 12 맨 아래 · 받은 판단 D절. 정본은 `HANDOFF.md`이고 여기는 요구와 묶이는 것만 적는다.

| 할 일 | 시점 | 없으면 |
| --- | --- | --- |
| AWS 계정·MFA·플랜·Budgets·SSO·Bedrock 모델 접근·WSL 도구·`cdk bootstrap`·법령 Open API 키(H-19~H-22 · H-24) | P01 머지 뒤, 첫 배포(단계 S0) 전 | 배포·실제 호출 불가(코드·`cdk synth`까지만) |
| `collector_contact` 값 넣기(H-25) | P02 배포 전 | User-Agent에 연락처 없이 이름·버전만 나가고 실행 요약에 경고 |
| `config/s1_sample.csv`(50건) 쏠림 확인(H-26) | P02 | 표본 대조 테스트가 기준 |
| 손으로 받는 파일: `hub_match`·`hub_search`·`browser`·`manual` 행. MFDS·ICH 층과 골든 정답 문서를 먼저(H-27) | P02 배포 뒤 | 그 행은 `BLOCKED`로 남고 S1의 8개 층과 r@5 분모가 줄어든다 |
| 출처별 이용 조건·`license`·robots 예외 판단(H-28) | 출처마다 해당 작업에서 | 이용 조건 미확인 사이트 원문은 S3에만 |
| `sources.yaml` `date_rules` 승인(`approved: true`)(H-30) | P03 PR 리뷰 때 | Claude 초안은 `approved: false`, API 필드는 승인 없이 사용 |
| Q&A 골든셋 10~20문항(+ 답 없음 최소 3 · 목표 6~8) · 날짜 골든셋 20건 검수(H-36) · 파싱 골든셋 기대값(H-44. 원문은 H-28에서 이용 조건을 확인해 `license`에 적은 출처만 짧은 발췌, 그 밖은 직접 쓴 합성 글, D-101) | P08 실행 전(파싱은 Q07 전) | P08은 형식·검사·스크립트만, 수치는 골든셋이 생긴 뒤 |
| 골든셋 v0.1의 날짜 정답은 19건이라 요구(20건)까지 1건 더, `verified = draft` 2건(`PUB-LAW-015`·`PUB-MFDS-012`)은 브라우저로 확인해 채움(H-13) | P08 실행 전 | 날짜 대조는 확인된 행만 |
| 조합 모델 Haiku 대 Sonnet 비교(H-38) | P08 | Haiku 유지 |
| `/aidlc` scope 선택·질문·게이트·승인, PR 리뷰·머지(H-16 · H-17) | 작업마다 | 에이전트는 대신하지 않음 |
| 배포·`make pause`·Budgets·상시 비용 확인(H-39~H-41) | 쓰는 날마다 | — |
| 3차·실험 전 공식 페이지 확인(프리뷰 서울 제공·요금·라이선스)(H-51) | 해당 R·X 작업 전 | 서울에 없으면 도쿄에서 실험만 |

## 9. 가정과 확인할 사실

### 9.1 받은 판단 C1~C10

근거: 받은 판단 C절·0절 · 받은 `setup/aws_setup.md` §8. 확인은 해당 작업에서 사람이 한다. 작업 ID는 `02-resolutions.md` 4.3절과 같다.

| 받은 판단 | 확인할 것 | 어느 작업에서 |
| --- | --- | --- |
| 받은 판단 C1 | 프리 플랜에서 글로벌 추론 프로파일(Claude 5.5) 호출 가능 여부(안 되면 유료 플랜 전환) | 계정 준비 때(H-19 · H-21) |
| 받은 판단 C2 | KB 숫자 필터 + HYBRID가 같이 되나, 사이드카 파일 이름 규칙(`X.txt.metadata.json`) | P05(H-32) |
| 받은 판단 C3 | Glue Python Shell의 Python 버전(그때까지 3.9 문법 유지) | P05 |
| 받은 판단 C4 | WSL에서 arm64 이미지 빌드 시간(20분 넘으면 Q17에서 Actions arm64 runner) | P04 머지 뒤(H-31) |
| 받은 판단 C5 | 법령 API 제·개정 이유 필드·연혁판 조회, EMA 웹 화면 날짜 칸, FDA Docket 선택자 | P02·P03(H-29) |
| 받은 판단 C6 | Strands·`mcp` 버전 고정(MCP SDK 2.x는 `FastMCP` → `MCPServer`, 받은 12 #16) | P06 · Q13 |
| 받은 판단 C8 | AgentCore Gateway·Policy·Memory·Harness의 CDK 지원 범위(안 되면 그 기능 제외). OIDC는 Q17(경계 부트스트랩은 만들지 않음, D-103) | Q05·Q13·Q14(H-42) · Q17(H-48) |
| 받은 판단 C9 | Claude 5.5 서울 단가(비용 추정은 이전 단가 기준) | 계정 준비 때(H-19) |
| 받은 판단 C7·C10 | 받은 개발 도구 steering 확인 · 행사 시간표 | 해당 없음(전제가 다름) |

### 9.2 가정

- 외부 사이트 구조·응답은 `config/targets_notes.md`의 확인 항목만 사실이고 나머지는 같은 유형으로 추정이다. 식약처 게시판 검색 화면 구조·ICH Q1 통합 여부·기타 4곳(AU·PH·MX·SA) 차단 여부는 확인 못 했다.
- 20문항 수준 r@5는 신뢰구간이 넓어 "방향"으로 읽는다(받은 aidlc-v1 05 §3).
- 받은 문서의 AWS·라이브러리 사실은 모두 "받은 문서 기준"이며 이 세션에서 직접 확인하지 않았다.

## 10. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-021 | 기술 스택 | Python 3.12(공용·Glue는 3.9 문법) · uv · CDK(Python) · Strands + AgentCore · FastAPI + React(Vite) · Node 24.22.2. P00은 다시 묻지 않음 | 3.1 · 6 |
| D-024 | 운영 기록 | `docs/worklog.md` 하나 | 4.10 · 5 |
| D-028 | User-Agent 연락처 | context `collector_contact`로만 주입, 비면 이름·버전 + 경고 | 4.1 · 5 · 8 |
| D-029 | 1차 허브·브라우저·수동 행 | `BLOCKED`(직접 주소가 있으면 `http`). 자동 28·수동 대상 22 | 1.3 · 4.1 · 7 |
| D-030 | 기관 값과 관할 묶음 | `source`는 그대로, `config/agency_groups.yaml`로 넓힘 | 1.3 · 4.5 |
| D-031 | 골든 정답 문서와 표본 | 첫 실행 입력 = `s1_sample` ∪ `golden_docs` = 64행 | 1.3 · 4.1 |
| D-034 · D-038 | `kind`·`check_needed` | `kind`는 입력값 그대로 · `check_needed`는 우선순위로 한 값 | 4.1 · 4.2 |
| D-037 | 단계 S의 확인 시점 | 머지한 작업의 단계 S를 다음 배포일에(D-102 보정), P09는 전체 재확인 | 3.1 · 7 |
| D-039 · D-040 | `parser_version`·조항 수 급감 | 받은 03 꼴 + 의존성은 semver에 귀속 · 1차는 재분할 없이 싣지 않음 | 4.3 · 5 |
| D-042 | 무효화 | [2차] Q09. 1차는 `LOAD_FAILED`, 복구는 재적재·재배포 | 3.1 · 4.4 · 7 |
| D-043 | 시작일 모르는 판 | 센티널 `10000101` | 5 |
| D-044 · D-046 | 문서 단위 재계산 · 1차 TBox | P05가 차집합을 닫음 · 라벨 상수 + 최소 검사 4항목, YAML은 Q10 | 4.4 · 4.6 |
| D-045 | 폐지·대체 문서 | B안(`notices[]`·`replaces` 안내). 폐지 판 구간 닫기는 D-099와 함께 | 2.1 · 4.12 |
| D-051 | 1차 S7 질문 유형 | 3종 + `as_of` 질의 1건 | 2.1 · 7 |
| D-052 | 기관 필터 완화 재검색 | Q11. 1차는 관할 묶음 | 3.2 · 4.5 |
| D-053 · D-083 | Graph 6노드 · Q12와 Q13 | 노드 6개 이름 확정 · Q12 → Q13, 영향도 증거는 Q13 | 2.1 · 3.2 · 4.7 · 7 |
| D-056 | `as_of` 해석 | 연도만 → 그 해 12-31, `today`는 Asia/Seoul | 2.1 |
| D-057 | 조합 모델·일일 상한 | Haiku 5.5로 시작해 P08에서 비교 · 하루 200요청 | 5 |
| D-058 · D-096 | 요청 상한·LLM 호출 방식 | 도구 5·LLM 12·60초, 1차 `abort`는 `time_limit`만 · `temperature`를 보내지 않음 · 화면 고정 문구 | 4.7 · 4.8 · 5 |
| D-060 · D-084 | 프롬프트 정본·Memory | Git이 정본(Prompt Management 없음) · SUMMARIZATION 끔 | 4.7 · 6 |
| D-063 · D-066 · D-085 | 웹 API·화면 | `?ver=`만 · 관리는 보기만 · 2차 화면 8개 | 4.8 · 7 |
| D-064 | SPA 토큰 | `sessionStorage`, 30분·8시간 | 5 |
| D-068 · D-069 · D-070 | 골든셋 | JSONL · v0.1 `type` 대응 · 답 없음 목표 6~8 | 1.3 · 2.1 · 4.9 |
| D-071 | 2차 순서 | Q01 → Q19, 의존 우선 | 3.1 |
| D-072 · D-076 | `.r2` 정책 · 무효화 뒤 다시 잇기 | Q02가 둘 다 구현, Q15에서 `review`로 · Q09로 당김 | 3.2 · 4.1 · 4.4 · 4.11 |
| D-087 · D-088 | CI 게이트·CD 트리거 | 시작값 `eval.gate.*` · 수동 실행만 | 3.2 · 4.9 · 4.10 · 6 |
| D-090 · D-091 | Q19 "PR 후보" · R19 | 패치 글·링크·결정 기록까지 · 새 작업 R19 | 3.2 · 4.11 |
| D-092 | 채택한 보강안 | GR-ID를 요구 ID로 | 4.12 |
| D-093 | 배포 수명·상태 보존 | `make down`은 계산 계층만, Data는 유지. 일과 뒤 기본은 D-100 | 4.10 · 5 · 6 |
| D-094 | 1차 수용 기준 보정 | S1·S2·r@5 분모·KB 스모크 20개 중 19개 | 4.4 · 4.9 · 5 · 7 |
| D-097 · D-098 | AI-DLC 진행 방식 · 3차·실험 로드맵 | scope 추천은 `14-delivery-plan.md` · R 순서·X41~X44·릴리즈 구분 | 3.1 · 4.11 · 6 |
| D-099 | 폐지 문서의 판(DN-14 → 사람 결정) | 폐지 판·조항도 `doc_status = final`, `valid_to = 폐지일`. `withdrawn`은 레지스트리 DOC·LATEST와 Regulation `props.lifecycle`에만. 폐지 전 시점 질의는 그 판으로 답함 | 2.1 · 4.12 · 5 |
| D-100 | 일과 뒤 기본(DN-71) | `make pause`(스택 전부 남김). 오래 안 쓰면 반출 뒤 `down-all`, `down`은 고장·재설치용 · Cognito User Pool은 `RqaData` · 모델 ID 정본은 `config/models.yaml`(SSM은 배포 때 만듦) · 쉬는 동안 월 4~8 USD 추정 | 4.10 · 4.11 · 5 · 6 · 8 |
| D-101 | 파싱 골든셋 원문(DN-72) | H-28에서 이용 조건을 확인해 `license`에 적은 출처만 짧은 발췌, 그 밖은 직접 쓴 합성 글(확인 전 기본 합성 글). Q07부터 | 8 |
| D-102 | 정합성 보정(재검토 2) | P04 의존 P02 · Q18 의존 += Q12 · R01 의존 += Q10 · 단계 S는 다음 배포일에 · 로컬 확인 배포는 `develop`, `cd.yml`은 `main`만 · CI 게이트는 `eval/baselines/qa_all.json` 대비 · 연속 실패 생략은 Q02 · r@30 → 후보 재현율 · S1 시간 기준 64행 | 2.1 · 3.1 · 3.2 · 4.1 · 4.2 · 4.9 · 5 · 6 · 7 |
| D-103 | 과도 정리(재검토 2) | 권한 경계 묶음 안 만듦(Q17은 OIDC 역할 2개 + `sub` 고정) · eCFR 어댑터는 입력 행이 생길 때 · ABOUT은 샘플 범위만 · R12는 배포일 전수 채점 · Q18 알람 3종 · Wilson 구간 | 3.2 · 3.3 · 4.3 · 4.10 · 4.11 · 7 |

- 남은 사람 결정: 없음(DN-14 → D-099 · DN-71 → D-100 · DN-72 → D-101)

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 범위 | 1차(한 사이클) → 2차는 나중, 3차는 이름만 | 1차 + 2차 전부, 그다음 3차 R01~R19. 1차·2차는 만드는 순서 | 받은 13 §1·§4 · 받은 14 · D-015 |
| 사람·역할·일정 | 동률 + DB·ETL 담당 + 기획자, 날짜별 일정·확인 지점·막힐 때 시간 한도 | 전부 동률. 날짜 없음, 단계 이름("그 단계에서 확인")으로 읽음 | 받은 13 §1 · `AGENTS.md` 4절 |
| 개발 도구 | Claude Code와 AI-DLC v1 + Kiro를 나눠 씀 | AI-DLC v2(2.11.3) + Claude Code(VS Code), `aidlc/` 산출물 | 받은 13 §5 · D-013 |
| 건수 게이트 | 받은 01 F4-04 [1차], 받은 aidlc-v1 02(FR-L3) 1차 | [2차] Q09. 1차는 KB 적재 후 스모크만 | 받은 12 #6 |
| 무효화 | 받은 01 F4-06 [1차], S4 1차 증거에 "무효화 1건" | [2차] Q09, 증거도 2차 칸 | 받은 13 §4가 순서 근거로 삼는 받은 P10 Q09에 무효화가 있다(D-042) |
| Map 종류 | 받은 01 F1-02 "Distributed Map", F4-02 "ResultWriter" | [1차] inline Map, [2차] Distributed Map(Q04·Q06) | 받은 06 §13 · 받은 07 §7. 1차 규모는 64행 |
| 입력 목록 | 원본 247행 CSV와 옛 코드, `ref_enfc`·`diff_vs_ref`는 참조 목록으로 채움 | `config/targets_public.csv`(`PUB-{출처}-{nnn}`), 두 칸은 항상 빈 값 | 받은 13 §1·§3 · D-016 |
| 첫 실행 입력 | 표본 29~50건, "골든셋 정답 문서는 표본 안에서" | 표본 50행 ∪ 골든 정답 문서 24행 = 64행. 규칙은 "골든 정답 문서는 수집 입력 집합 안" | 골든 정답 문서 24행 중 14행이 표본 밖이다(D-031) |
| 출처별 건수 | 받은 브리프 §1: EMA 41 · EC 7 · 기타 10 | EMA 42 · EC 6(라벨 EC·주소 EMA 1건을 EMA로) | 리포의 `config/`가 코드가 읽는 데이터 |
| 허브·검색 행 | 받은 06은 허브 처리를 2차 칸에만 둠 | 1차는 `BLOCKED` + 손으로 받는 파일, 허브 매칭은 Q02 | 표본 50행 중 22행이 수동 대상(D-029) |
| 1차 수용 기준 | S1 "8개 층 모두 `raw/`" · S2 "모든 행에 날짜 또는 `check_needed`" · S4 "표본 조각 10개 자기 1위" · S7 "p95 60초" | 자동 성공 수 + 손으로 받은 파일로 8개 층 · 수집 성공 행만 · 20개 중 19개 · 점검 질문 전부 60초 | 실제 표본 구성과 n=10의 문턱 문제(D-094) |
| 1차 S7 유형 | 받은 01·받은 P06은 3종, 받은 09 수용 기준은 2종 | 3종 + `as_of` 질의 1건 | 받은 00 §5: 범위는 브리프와 01(D-051) |
| Q12 증거 | 받은 P10: 질문 유형 4종 | 3종 + 시점 질의. 영향도 1건은 Q13 | 영향도 도구가 Q13에서 생긴다(D-083) |
| `GET /api/clauses` | 받은 P07 `?key=…&as_of=…` | 1차 `?ver=`만, `?key=&as_of=`는 Q15 | 받은 10 §2·§9가 웹 정본(D-063) |
| User-Agent 연락처 | 받은 06 §1 예시에 메일 주소 자리 | context로만 주입, 커밋 없음 | 공개 리포(D-028) |
| 요청 상한·LLM 설정 | 받은 09 §1-1: LLM 호출 10 · 모든 노드 temperature 0 | LLM 호출 12 · `temperature`를 보내지 않음 | D-096 |
| Prompt Management | 받은 01 F7-23에 포함 | 만들지 않음. 프롬프트 정본은 Git | D-060 |
| 무효화 뒤 다시 잇기 | 받은 14 R10 | Q09. R10에는 실행별 되돌리기·정정 알림 | D-076 |
| CI/CD 트리거 | 받은 P10 Q17·받은 01 F0-22: main 머지 때 배포·평가 | 수동 실행만 + 승인 환경 | 머지마다 배포하지 않아 비용을 통제(D-088) |
| 일과 뒤 삭제 | 받은 13 §8: 끝나면 `cdk destroy` | 기본은 `make pause`(스택 전부 남김). 오래 안 쓰면 반출 뒤 `make down-all`, `make down`은 고장·재설치용 | 서버리스라 쉬는 동안 과금이 거의 없고, 지우고 다시 만들면 Cognito 사용자·`sub`·CloudFront 도메인·손으로 바꾼 SSM 값이 바뀐다(D-093 · D-100) |
| 폐지 문서의 판 | 받은 03: 폐지 문서는 `withdrawn` | 판·조항은 `final` + `valid_to = 폐지일`, `withdrawn`은 문서 상태(DOC·LATEST·Regulation `props.lifecycle`)에만 | 폐지 전 시점 질의를 그 판으로 답한다. 값 규칙 변경이라 사람이 승인(D-099) |
| 연속 실패 생략(F1-09 ※) | 받은 01 F1-09 [1차] | [2차] Q02 | 호스트 상태 표가 Q02에서 생긴다(D-102) |
| eCFR 어댑터(F3-02 ※) | 받은 01 F3-02 [1차] | enum 값·합성 픽스처만, 어댑터는 입력 행이 생길 때(3차 후보) | 입력 CSV에 21 CFR 본문 행이 없다(D-103) |
| r@30(F9-02 ※) | 받은 01 F9-02 [1차] r@5 · r@30 | 1차 r@5만, 2차 "후보 재현율"(Q16) | `12-eval.md`가 정본(D-102) |
| 권한 경계(F0-23 ※) | 받은 01 F0-23 · 받은 P10 Q17: 권한 경계 부트스트랩 | 만들지 않음. Q17은 OIDC 역할 2개 + `sub` 고정, 경계는 `profile = prodlike` 문서 표로만 | 1인 개인 계정에 장치가 과함(D-103) |
| 예산 | 20·50·100달러(받은 aidlc-v1 02 §5) | 월 20·50·100 USD 알람 3개(실제 + 예측, 크레딧·환불 제외) | 받은 `setup/aws_setup.md` §1 · 받은 13 §8 |
| Harness(Q05) | 배포 성공 시에만(날짜 조건) | "CDK 배포를 한 번 해 보고 되면" | 받은 13 §4 |
| 3차·실험 | 받은 14: R01~R18, X01~X40, 순서 제안 | R19 · X41~X44 추가, 순서는 4.11절 | D-091 · D-092 · D-098 |
| Node 버전 | 파싱 컨테이너·SPA Node 20(받은 02 §3) | Node 24.22.2 고정 | `AGENTS.md` 2.1절(D-041) |
| 기술 스택 확정 시점 | 받은 문서의 제안값 | 확정. P00은 다시 묻지 않음 | D-021 |

## 확인 필요

| 무엇 | 언제 | 어떻게 |
| --- | --- | --- |
| 받은 문서의 AWS·라이브러리 사실(KB 필터·Glue 버전·AgentCore 기능·서울 제공) | P05·P06·Q13·Q17 | 9.1절 표대로 공식 문서·실제 응답으로 확인(이 세션은 확인하지 않음) |
| 법령 API로 직전 연혁판을 받을 수 있는지(S5의 개정 전후 쌍 문서) | P02·P05 | `tests/live` 1건으로 확인. 안 되면 `backfill.versions`에 과거판 주소를 직접 적는다(H-29) |
| NFR 시작값(0.8·0.5·70%·19/20·20% 등)의 적합성 | 해당 측정 작업(P05·P06·P08·Q01·Q16) | 실측 뒤 바꾸면 값과 이유를 `docs/worklog.md`에 기록 |
| 쉬는 동안 상시 비용(월 4~8 USD 추정) | 첫 `make pause` 다음 날 | Cost Explorer(데이터는 하루 뒤부터)(H-41) |
| 3차 R·실험 X의 프리뷰 기능(서울 제공·요금·한국어 품질·라이선스) | 해당 R·X 작업 전 | 공식 페이지로 다시 확인(받은 14 §5)(H-51) |

## 수용 기준

- [ ] 4절에 F-ID 77개(F0-01~F9-21)가 모두 있고 ID가 받은 01 §1과 같다. 순서·형태가 바뀐 11행(F1-02·F1-09·F3-02·F4-02·F4-04·F4-06·F4-24·F7-23·F9-02·F0-22·F0-23)에 ※와 근거가 붙어 있다.
- [ ] 4.11절에 R01~R19가 있고 3.1절에 P00~P09·Q01~Q19·R01~R19·X01~X44가 순서대로 있다.
- [ ] 5절 NFR 26행마다 측정 가능한 기준·작업·근거가 있고, 작업 칸이 `16-traceability.md` 1.2절과 같다. 결번 2개가 적혀 있다.
- [ ] 7절 S0~S9의 모든 행에 "가장 이른 확인 작업"이 있고 S1·S2·S6 문구가 D-094와 같다. 날짜 표현이 없다.
- [ ] 문서에 폐지한 로컬 질문 번호(`00-conventions.md` 4절)·접두 없는 받은 번호가 없고, 남은 사람 결정(DN)이 없다.
- [ ] 계약(ID·S3 경로·스키마·도구 이름·API 경로·CSV 18칸)을 새로 만들거나 바꾸지 않았다.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
