# 01 요구사항·범위

> 목적: 무엇을 왜 어디까지 만드는지 정한다. 사용자·시나리오, 범위(1차 → 2차 → 3차), 기능 요구(F-ID)·비기능 요구(NFR-ID)·제약, 단계 S0~S9 수용 기준.
>
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 제품 한 줄·목표·사용자·입력·산출물, 사용 시나리오와 질문 유형, 만드는 순서와 영역별 범위, 기능 요구 F-ID 전부(+3차 R01~R18), 비기능 요구 NFR-ID(측정 기준), 제약, 단계 S0~S9 수용 기준, 사람이 할 일, 가정과 확인할 사실 | 판정 통합(→ `02-resolutions.md`) · 아키텍처·스택·폴더(→ `03-architecture.md`) · S3·레지스트리·Aurora·KB 필드(→ `04-data-model.md`) · JSON 계약·API·도구 인자·CSV 칸(→ `05-contracts.md`) · 수집·날짜 로직(→ `06-collect-dates.md`) · 파싱·적재·KB(→ `07-parse-ingest-kb.md`) · 그래프(→ `08-graph.md`) · 검색·에이전트(→ `09-retrieval-agent.md`) · 전문가 검토(→ `10-graphrag-review.md`) · 웹(→ `11-web.md`) · 평가(→ `12-eval.md`) · 인프라·보안·운영(→ `13-infra-security-ops.md`) · 작업 단위 카드(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) · 추적표·위험(→ `16-traceability.md`) |

근거: 받은 브리프(`_brief.md`) §1~§5 · 받은 01 §0~§4 · 받은 12 #5·#6·#11~#13·#16·#18~#21 · 받은 13 §1~§8 · 받은 14 §0~§5 · 받은 판단 목록 0절·A·B·C·D · 받은 P10 · 받은 prompts/README §1 · 받은 09 §1-1·§5·§8 · 받은 10 §1·§2·§7 · 받은 aidlc-v1 02·03·05 · 받은 골든셋 v0.1 README §2~§4 · `config/targets_notes.md` · `AGENTS.md` 2·3·7절 · `docs/inputs/README.md` 2·3절 · D-013·D-015~D-018

## 0. 한눈에

| 항목 | 기준선 |
| --- | --- |
| 제품 | rqa(Regulatory Q&A): 규제 사이트 수집 → 날짜·개정 이력(결과 CSV) → 조항 파싱 → 벡터 DB + 작은 그래프 → 에이전트가 근거 조항과 함께 답 → 웹 채팅 → 평가 |
| 사용자 | 지금은 동률 1명. 역할 `user`·`reviewer`·`admin`·`dev`는 권한 모델로만 남는다 |
| 범위 | 1차(P00~P08) + 2차(Q01~Q19) 전부. 1차·2차는 **만드는 순서**이고 최종 상태는 2차. 그다음 3차(R01~R18). 실험 X01~X40은 선택 |
| 기능 요구 | F-ID 77개(1차 46 · 2차 31) + 3차 R01~R18를 4절에 전부 싣는다. 순서가 바뀐 것은 ※로 표시 |
| 비기능 요구 | NFR-ID 12범주(5절). 수치는 모두 시작값(추정)이고 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다 |
| 불변 | 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)은 덧붙이기만. 바꿔야 하면 코드를 쓰지 말고 묻는다 |
| 에이전트 한계 | AWS 호출·배포 없음(코드·단위 테스트·`cdk synth`까지). 배포는 사람이 로컬(WSL)에서 |
| 열린 질문 | 받은 문서끼리 어긋나는데 판정 순서로 정해지지 않은 것 4개(9절) |

## 1. 제품·목표·사용자·입력·산출물

근거: 받은 브리프 §1·§2 · 받은 13 §1 · 받은 판단 목록 0절 A5~A8 · `AGENTS.md` 7절.

### 1.1 제품 한 줄과 목표

| 항목 | 내용 |
| --- | --- |
| 한 줄 | 국내외 규제 문서를 묻고 **근거 조항과 판(날짜)이 붙은 답**을 받는다. 근거가 없으면 "찾을 수 없음" |
| 풀려는 문제 | 규제 문서는 기관마다 형식(API·HTML·PDF·HWP·HWPX)과 날짜 표기가 달라 "지금 시행 중인 판이 무엇이고 언제 바뀌었나"를 사람이 일일이 확인한다. 일반 검색·챗봇은 근거 조항과 판을 밝히지 않아 그럴듯한 오답이 가장 위험하다 |
| 목표 1 | 수집 → 날짜·개정 이력 → 조항 파싱 → 벡터 DB·그래프 → 에이전트 → 웹 → 평가를 표본으로 끝까지 한 사이클 돌린다 [1차] |
| 목표 2 | 같은 계약 위에 정교화(사유 요약·가짜 개정 대응·리랭크·그래프 간선 확대·Graph 6노드·Gateway·화면·CI/CD·관찰)를 덧붙여 간단한 프로덕션 형태로 만든다 [2차] |
| 목표 3 | 서버리스 구조를 나중에 production으로 넓힐 수 있게 둔다(받은 브리프 §1). 운영(prd) 배포는 아니다 |
| 목표 4 | 3차(R01~R18)로 후보 탐색·A2A·이력 레이크·비교 KB·온라인 평가·비용 레이어·로컬 구성을 더한다 [3차] |
| 판단 방식 | 수치로 말한다: r@5·인용 정확도·LLM 채점·날짜 정확도(9 평가 영역, 4.9절) |

### 1.2 사용자와 역할

| 사용자·역할 | 지금 | 필요 |
| --- | --- | --- |
| 동률(1명) | 모든 역할을 겸함: 질문하는 사람·결과 CSV 검토·골든셋 확인·`date_rules` 승인·배포 | 근거가 붙은 답, 결과 CSV, 단계별 수치 |
| `user` · `reviewer` · `admin` · `dev` | 권한 모델 값으로만 남음. `user`=기본 그룹(그룹이 없으면 `user`), `reviewer`=검토함 [2차], `admin`=관리 화면 [2차], `dev`=개발 권한(받은 05 §3.4) | 채팅·CSV·조회(user) · 승인·반려·메모(reviewer) · 모델·수집 대상 보기(admin) |

- 역할 우선순위 `admin > dev > reviewer > user`(받은 10 §2, 제안). 사람·역할 배정 문서는 쓰지 않는다(받은 판단 목록 0절 A5~A8: 전부 동률).
- 사용자 식별·권한 판정은 코드 한 곳(어댑터 하나)에만 둔다(`AGENTS.md` 2절).

### 1.3 입력과 산출물

| 구분 | 이름 | 내용 |
| --- | --- | --- |
| 입력 | `config/targets_public.csv` | 수집 대상 247행. 칸 `site_code, url, source, stratum, category, title, kind, doc_type, fetch, dup_of, note`. `site_code = PUB-{출처}-{nnn}` |
| 입력 | `config/s1_sample.csv` | 첫 실행 표본 50행(국내 12 · 해외 38). 위 칸 + `pick, pick_reason`. 줄이면 29건 |
| 입력 | `config/targets_notes.md` | 사이트 유형 확인 결과·주의점. `kind`·`fetch`·`dup_of`는 초안(시작값) |
| 입력 | 골든셋 v0.1 | Q&A 19 · 날짜 19 · 변경 감지 6 · 표본 41(받은 `golden/v0.1/`). 형식은 P08이 `tests/golden/`로 옮김 |
| 산출 | 결과 CSV | 18칸(`ref_enfc`·`diff_vs_ref`는 항상 빈 값). UTF-8 BOM |
| 산출 | 조항 데이터 | `clauses.json`·`report.json` → Aurora `meta.clause` → KB 조각 → 그래프 |
| 산출 | 답 | 근거 조항·판·출처 URL이 붙은 인용 카드, 또는 `cannot_answer` + 사유 |
| 산출 | 평가 기록 | `app.eval_run`·`app.eval_item` + 파일 + `docs/worklog.md` 한 줄 |

- 기관 값(`source`·`agency`): `LAW · MFDS · FDA · EMA · ICH · WHO · EC · OTH-{AU,CA,PH,SA,MX,MY,CN,ASEAN}`. 표본 층은 기타 8곳을 `OTHER` 하나로(받은 12 #2, 받은 13 §3).
- 출처별 건수(전체/표본): LAW 40/6 · MFDS 34/6 · FDA 66/6 · EMA 42/6 · ICH 34/6 · WHO 15/6 · EC 6/6 · OTH 10/8(`config/targets_notes.md` 기준, 받은 브리프 §1의 EMA 41·EC 7·기타 10과 다름 → 받은 설계와 다른 곳·보강 표).
- 수집한 원문은 S3에만 둔다. 저장소에는 직접 쓴 짧은 글·짧은 발췌만(3절·6절).

## 2. 사용 시나리오와 질문 유형

근거: 받은 09 §3-1(`QueryPlan`)·§10 · 받은 04 `question_type` · 받은 01 §2 아래 주석 · 받은 aidlc-v1 02 §3 QA-5 · 받은 골든셋 README §2.1.

### 2.1 질문 유형

`question_type` 값은 `clause_search · revision_history · agency_compare · impact · out_of_scope` 5개(받은 04). 시점 질의는 유형이 아니라 `as_of` 필터로 표시한다.

| 유형(시나리오) | 예 | 기대 동작 한 줄 | 되는 순서 |
| --- | --- | --- | --- |
| 조항 검색 `clause_search` | "무균공정 모의시험 횟수는?" | `search_clauses`로 조항을 찾아 인용이 붙은 답. 조항번호가 있으면 `get_clause` | [1차] P06 |
| 개정 이력 `revision_history` | "ICH 안정성 가이드라인 현행판은?" | `revision_chain`으로 판 사슬(HAS_VERSION·SUPERSEDES)을 돌려주고 판·날짜를 인용 | [1차] P06 |
| 기관 비교 `agency_compare` | "FDA와 EU의 모의시험 횟수 차이" | 하위 질문으로 나눠 기관별 `search_clauses`를 부르고 기관마다 근거 1개 이상 | [1차] P06 |
| 시점 질의(`as_of`) | "2020년엔 어땠나" | 질의 처리가 `as_of`를 뽑고 도구가 `valid_from ≤ as_of < valid_to AND doc_status = final`을 강제. 그 시점 판이 없으면 `version_not_found` | [1차] P06(`get_clause(as_of)`) |
| 영향도 `impact` | "이 개정이 어느 조항에 영향?" | `compare_versions`·`graph_neighbors`로 변경 조항과 이웃을 찾는다. 필요 도구가 2차라 1차에서는 답하지 않는다 | [2차] Q08·Q10·Q12·Q13 |
| 범위 밖·답 없음 `out_of_scope` | 규제 밖 질문, 수집하지 않은 판 | 지어내지 않고 `cannot_answer = true` + 사유(`out_of_scope` · `no_evidence` · `version_not_found` · `budget_exceeded`, 2차 `guardrail`) | [1차] P06 |

- 영향도를 1차에서 뺀 이유: `compare_versions`·`graph_neighbors`가 모두 2차 도구다(받은 01 §2 주석, 제안).
- 질문 유형이 1차 S7 증거에서 몇 종인지는 받은 문서끼리 다르다 → 9절 OQ-2.
- 골든셋의 `type`(number · definition · version · compare · list · refuse)은 평가 문항 분류이고 위 `question_type`과 다른 축이다(받은 골든셋 README §2.1).

### 2.2 대표 시나리오

| # | 시나리오 | 흐름 | 순서 |
| --- | --- | --- | --- |
| SC-1 | 수집 → 결과 CSV | `config/s1_sample.csv` → 수집 SF `manual` 실행 → `raw/` + 레지스트리 + 결과 행 → 웹 버튼으로 18칸 CSV(날짜 또는 `check_needed`). 브라우저가 필요한 사이트는 사람이 받아 같은 해시·레지스트리 단계(`collector.stage=manual`) | [1차] P02·P03·P07 |
| SC-2 | 적재 | 매니페스트 → 적재 SF → Map A 파싱 → Glue `rqa-load` → KB 수집 1회 → 스모크 | [1차] P05 |
| SC-3 | 근거 붙은 질문 | 로그인 → 질문 → 단계 표시(SSE) → `final` 한 번 → 답 + 인용 카드. 근거 0·인용 전부 탈락이면 "찾을 수 없음" + 사유 + 후보 최대 3 | [1차] P06·P07 |
| SC-4 | 평가 | 골든셋 실행 1회 → r@5·인용 정확도·LLM 채점·날짜 대조 → `app.eval_run` | [1차] P08 |
| SC-5 | 개정·검토 | 조항 단위 비교(`clause_change`) → 실질 변경만 SNS 알림 → 조항 뷰어 DIFF · 사유 요약(인용 대조) · 검토함 · `date_rules` 초안 승인(PR 후보) | [2차] Q01·Q08·Q09·Q15·Q19 |

## 3. 범위

근거: 받은 브리프 §3 · 받은 13 §1·§4 · 받은 14 §0·§1·§3 · 받은 판단 목록 0절 A1·A4·B · 받은 prompts/README §1 · 받은 P10.

### 3.1 만드는 순서

| 순서 | 작업 | 내용 | 의존 |
| --- | --- | --- | --- |
| [1차] | P00 | 저장소 골격·`rqa_common`·`contracts/`·개발 도구·CI 빌드 잡 | 없음 |
| [1차] | P01 | CDK 앱 + Security·Network·Data(1차 최소), `cdk synth` | P00 |
| [1차] | P02 | `sources.yaml`·표본·수집 Lambda·판정·레지스트리·수집 SF | P01 |
| [1차] | P03 | 날짜 식별·근거 계층·결과 CSV | P02 |
| [1차] | P04 | 어댑터·조항 분할·품질 검사·파싱 컨테이너 | P00(P02와 병렬 가능) |
| [1차] | P05 | 적재 SF·Glue `rqa-load`·curated·KB·그래프 최소 | P01·P04 |
| [1차] | P06 | 도구 3개·에이전트·인용 검증·Runtime·AgentStack | P05 |
| [1차] | P07 | FastAPI·SSE·SPA 최소·WebStack | P03·P06 |
| [1차] | P08 | 골든셋 형식·평가 스크립트·LLM 채점 | P06(P07과 병렬 가능) |
| 사람 | P09 | 배포·확인 체크리스트(사람이 로컬 WSL에서) | P00~P08 머지 |
| [2차] | Q01~Q19 | 아래 3.2 표. 순서는 의존 순서 | P10 "의존" 열 |
| [3차] | R01~R18 | 4.11절. Q19 다음, 순서 제안은 받은 14 §3 | 4.11절 |
| 선택 | X01~X40 | 본 구성은 두고 어댑터·설정 하나만 바꿔 점수·비용 비교 | R 사이사이 아무 때나 |

- 병렬은 다른 폴더만 건드리는 세션끼리만(P02∥P04, P07∥P08). 같은 파일(`infra/cdk/app.py`, `contracts/`)을 두 세션이 동시에 고치지 않는다(받은 prompts/README §1, 추정).
- 작업 하나 = intent 하나 = `<종류>/<이름>` 브랜치 하나 = PR 하나(`develop` 대상). `/aidlc`는 사람이 VS Code에서 돌린다(`AGENTS.md` 7절).
- CDK `phase` context: P01~P08 동안 `1`, Q 항목을 시작하면 `2`(받은 13 §4).
- 1차의 임시 예외(받은 12 #6·#12·#13·#14·#15, 판단 목록 B4~B7)는 해당 Q 항목에서 2차 형태로 바꾼다. 바꿀 때 계약은 덧붙이기만(받은 13 §4).

| 1차 임시 예외 | 2차에서 해소하는 작업 |
| --- | --- |
| 건수 게이트 없음, 스모크만(받은 12 #6) | Q09 |
| 역할 판정 = `cognito:groups` 직접 확인(받은 12 #12) | Q13(Pre-token Lambda `rqa_role` + Cedar) · Q15(웹 가드) |
| Runtime이 Aurora 시크릿 2개(`logwriter`·`readonly`)를 읽음(받은 12 #13) | Q13(도구 Lambda로 옮김, 받은 09 §8) |
| Trail 버킷 SSE-S3, 키는 production에서 Security 스택으로(받은 12 #14) | 받은 문서에 해소 작업이 적혀 있지 않음 → 9.1절 확인 필요 |
| 기본 부트스트랩(받은 12 #15) | Q17(권한 경계) |
| 번역 질의 = `search_clauses` 두 번 호출(받은 12 #11) | Q11 |

- 2차 순서 제안(B17): 평가 → 검색 → 적재 → 그래프 → 에이전트 → 안전 → 수집 → 웹 → 운영. 의존이 우선.

### 3.2 2차 작업 Q01~Q19 (받은 P10)

| ID | 목표 | 끝났다는 증거 | 의존 |
| --- | --- | --- | --- |
| Q01 | 사유 요약: LLM 요약 + 인용 대조(8자 이상, 원문 글자 그대로) + 별도 검증(CORRECT·WRONG·UNSURE) | 인용 대조 통과율 측정값 · WRONG은 버림 · UNSURE는 `check_needed=unsure` | P03 |
| Q02 | 가짜 개정·차단 대응 전부(급감 20%·조용한 정정 `.r2`·과거 해시 찾기·연속 실패 백오프) | 규칙별 단위 테스트 · 표본 재실행 시 가짜 새 판 0 | P02 |
| Q03 | Playwright Lambda(컨테이너, 폰트·`wait_for`) | 브라우저 필요 기관 1건씩 자동 수집 | P02 |
| Q04 | 247건 전체 날짜 식별 + EventBridge Scheduler 일정 실행 | 247행 CSV · 기관별 추출률·걸린 시간 기록 | P03·Q02 |
| Q05 | Harness 수집 에이전트(SF `invokeHarness`, 실패 시 AI 보완) | CDK 배포 한 번 해 보고 되면(받은 13 §4) · 보완 결과가 manual과 구분 표시 | Q03 |
| Q06 | 파싱: 스캔 쪽 Textract(SF 비동기, `_ocr/` 재사용) · 표 규칙 전부 | 스캔 섞인 PDF 골든셋 통과 · 스로틀 시 동시 수 낮춤 | P04 |
| Q07 | parse-ci(GitHub Actions, AWS 없이 파싱 골든셋 회귀) + 일반 규칙 대체 경로 | 기준 미달 PR이 실패 | P04·P08 |
| Q08 | 적재: Map B(조항 비교·`clause_change`) + Glue 3종 분리 | 판 2개 문서의 `change_type` 산출 · `rqa-load`와 같은 결과(지문 대조) | P05 |
| Q09 | 적재 게이트 전부(10% 감소 보류·지문·일일 한도) + 개정 알림 SNS + 무효화 | 게이트별 테스트 · 실질 변경 있을 때만 메일 | Q08 |
| Q10 | 그래프: YAML TBox + `tbox.py` 지도, 간선 ISSUED_BY·REPLACES·REFERENCES·ABOUT, 판 유효 구간 전부 | 적재 게이트 0건 · REFERENCES·ABOUT 표본 정밀도 기록 | Q08 |
| Q11 | 검색: 도쿄 Cohere 리랭크(폴백 포함) · 번역 질의 튜닝 · 중복 접기 · `codes` 필터 | 리랭크 앞뒤 r@5 비교 · `rerank_fallback` 비율 기록 | P06 |
| Q12 | 에이전트: Strands Graph 6노드 + 호출 예산 | 질문 유형 4종 각 1개 인용 답 · 라우터 재현율 측정 | P06·Q11 |
| Q13 | 도구 10종 Lambda 2개 + Gateway(MCP) + Policy(Cedar) | 도구마다 정상·0건 1회 · 허용·거부 시험 | Q12·Q10 |
| Q14 | Guardrails(Standard) · Memory | 골든셋 정상 질문 차단 0 · 대화 이어가기 1회 | Q12 |
| Q15 | 웹 2차: 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과 화면·관리 | 화면별 E2E 1회 · 접근성 메모 항목 확인 | P07·Q08 |
| Q16 | 평가 지표 전부 + promptfoo 인젝션 + 그래프 사용률 | 보고서에 지표 전부 · 인젝션 세트 20~30개 결과 | P08·Q12 |
| Q17 | GitHub Actions CI/CD(OIDC 역할, PR: gitleaks·synth+cdk-nag·parse-ci / main: 배포·평가 게이트) + 권한 경계 | PR 검사 통과 · main 평가 기준 미달 시 릴리즈 멈춤 | Q07·Q16 |
| Q18 | ObservabilityStack(대시보드·알람) + 운영 멈춤 장치 전부 + 반출 스크립트 | 알람 1회 발생 시험 · 반출 1회 실행 | P05·P06 |
| Q19 | 패턴 승인 화면(`date_rules` 초안 검토) | 화면에서 승인 → PR 후보 생성 | Q15 |

- 이 리포는 CI `policy`에 gitleaks가 이미 있다. P00은 빌드·테스트 잡만 더하고 Q17은 deploy·eval·cdk-nag·parse-ci를 더한다(`docs/inputs/README.md` 2절, D-017).
- 3차(후보 탐색·A2A·S3 Tables 이력·비교 KB·모델 비교·온라인 평가·로컬 비용 레이어)는 P10에 넣지 않는다(받은 P10 메모). R로 4.11절에 정한다.

### 3.3 영역 × 차수

받은 브리프 §3 + 13 + 14를 합친 표. 3차 칸은 R 작업 ID를 붙였다.

| 영역 | 1차(꼭 · 한 사이클) | 2차(정교화) | 3차(R) |
| --- | --- | --- | --- |
| 수집 | 표본 29~50건. Step Functions(Map) + Lambda(API·HTTP). 브라우저 필요 사이트는 손으로 받아 `raw/`. 내용 해시로 변경 판단 | Playwright Lambda · 가짜 개정·차단 대응 전부 · 247건 전체 · 일정 실행(Scheduler, 기본 꺼짐) · Harness 수집 에이전트 | 후보 탐색(R01) · A2A(R02) · 막힌 호스트 시간 간격 재시도(R04) |
| 날짜·결과 CSV | 날짜 규칙(코드) + 근거 계층 + 결과 CSV 18칸(사유 요약 칸은 비움) | 사유 요약(LLM + 인용 대조 + 별도 검증) · 패턴 승인 화면 | 개정 중요도(R05) · 날짜 선택·비교 보기(R15) |
| 파싱 | 법령 API XML + kordoc/pdfplumber + `html` 어댑터, `clauses.json`, 조항 수·누락 검사 | 스캔 쪽 Textract · 표 규칙 전부 · 파싱 골든셋 CI · 일반 규칙 대체 경로 | 파서 비교 실습(R06) |
| 적재 | 적재 SF: Map A → Glue 1개(`rqa-load`) → KB 수집 1회 → 스모크 | Map B(`clause_change`) · Glue 3종 분리 · 적재 게이트 전부(건수 게이트 포함) · 개정 알림(SNS) · 무효화 | S3 Tables 이력(R03) · 무효화 정리·되돌리기(R10) |
| 벡터 DB | Bedrock KB + Aurora pgvector(HYBRID) + 메타데이터 필터(기관·시점) | 번역 질의 튜닝 · 도쿄 Cohere 리랭크 · 중복 접기 · `codes` 필터 | 비교 KB(R07) · 임베딩·KB 비교(R08) |
| 그래프 | `kg.node`·`kg.edge` 규칙 간선 3종(HAS_VERSION · HAS_CLAUSE · SUPERSEDES) + 도구 `revision_chain` | YAML TBox + `tbox.py` 지도 · 간선 9종 중 ISSUED_BY·REPLACES·REFERENCES·ABOUT · 그래프 도구 5종 · 판 유효 구간 전부 | EQUIVALENT_TO(R09) · 되돌리기(R10) |
| 에이전트 | AgentCore Runtime 위 Strands 에이전트 1개: 질의 처리 → 도구 3개(프로세스 안 함수) → 조합 → 인용 검증(코드) | Strands Graph 6노드 · Gateway(MCP) + Policy(Cedar) · 도구 10종 Lambda 2개 · Guardrails · Memory · 호출 예산 | 모델 비교(R11) · 온라인 평가(R12) · A2A(R02) |
| 웹 | CloudFront + S3 SPA + Lambda(FastAPI, SSE) + Cognito. 화면 2개: 채팅(인용 카드) · 결과 CSV 내려받기 | 조항 뷰어·개정 비교 · 검토함 · 평가 대시보드 · 수집 결과 화면 · 관리 | 업로드(R13) · 모델 관리 고도화(R14) · 날짜 선택(R15) |
| 평가 | Q&A 골든셋 10~20문항(r@5·인용 정확도) + LLM 채점 스크립트 1개 + 날짜 골든셋 20건 | 지표 전부(언어별·유형별) · promptfoo 인젝션 · CI 게이트 · 그래프 사용률 | 온라인 평가(R12) |
| 운영·IaC | CDK 스택(Security·Network·Data·Agent·Ingest·Web), 수동 배포, CloudWatch 기본 로그, Budgets | Observability 대시보드·알람 · GitHub Actions CI/CD · 권한 경계 · 반출 · 운영 멈춤 장치 전부 | 비용 레이어 L0~L8(R16) · 로컬(R17) · 반출·재현(R18) |

- 1차의 원칙: 단계마다 핵심 요소를 한 번씩 경험한다. 2차에서 다시 만들지 않고 덧붙이기만 하도록 1차의 계약(ID·스키마·폴더·API)을 2차와 같게 둔다.
- 인증은 1차부터 Cognito + Runtime JWT 인바운드(받은 판단 목록 0절 A2 ①).
- 실험(X01~X40)은 이 영역표 밖이다. 한 번에 하나만 켜고 같은 골든셋·스크립트로 기준선과 비교하며 결과는 `docs/worklog.md`에 한 줄 남긴다(받은 14 §0).

## 4. 기능 요구 (F-ID)

근거: 받은 01 §1(F-ID 정본) · 받은 12 #6·#7·#11·#20 · 받은 13 §4 · 받은 P10 · 받은 prompts/README §1.

- ID는 받은 01의 `F{단계}-{번호}`를 그대로 쓴다(추적용 색인이고 계약이 아니다). 순서·작업 ID는 받은 P00~P08·P10이 그 기능을 만드는 작업을 가리킨다.
- ※ = 받은 01과 순서가 달라진 것. 끝 열은 구현 세부를 쓰는 기준선 문서.
- 수치(2,000자/20%·8자·10% 등)는 모두 시작값(추정).

### 4.1 수집 (S1)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F1-01 | 입력 CSV(`config/s1_sample.csv` 표본 29~50건)를 `manifests/input/`에 올리고 수집 SF를 `manual`로 실행 | [1차] | P02 | `06-collect-dates.md` |
| F1-02 | 수집 SF: 대상 목록 → 출처별 탐색(API·HTTP Lambda) → 문서별 Distributed Map 다운로드 | [1차] | P02 | `06-collect-dates.md` |
| F1-03 | 파일 검사(시그니처·HTML 위장·크기·열림·압축 폭탄) → 격리 `raw/_quarantine/` | [1차] | P02 | `06-collect-dates.md` |
| F1-04 | 파일 해시 + 내용 해시(출처별 정규화)로 NEW·CHANGED·UNCHANGED 판정 | [1차] | P02 | `06-collect-dates.md` |
| F1-05 | `raw/` 원문 + `.meta.json`, 레지스트리 트랜잭션(VER + LATEST), 결과 행(`RES`)·실행 요약(`RUN`) | [1차] | P02 | `04-data-model.md` |
| F1-06 | 브라우저가 필요한 사이트는 사람이 받아 `raw/`에 넣고 같은 해시·레지스트리 단계(`collector.stage=manual`) | [1차] | P02 | `06-collect-dates.md` |
| F1-07 | 매니페스트 생성(수집 finalize Lambda, 받은 12 #8) → 적재 SF `StartExecution.sync` | [1차] | P02·P05 | `06-collect-dates.md` |
| F1-08 | `kind` 판정(regulation·list_page·not_a_regulation·version_of), 차단 패턴 → BLOCKED | [1차] | P02 | `06-collect-dates.md` |
| F1-09 | robots.txt·요청 간격·User-Agent 준수, 같은 호스트 연속 2회 실패면 남은 요청 생략 | [1차] | P02 | `06-collect-dates.md` |
| F1-21 | Playwright 컨테이너 Lambda | [2차] | Q03 | `06-collect-dates.md` |
| F1-22 | 가짜 개정·차단 대응 전부(2,000자/20%, 과거 해시 복귀, `same_label_changed`, 허브 1회, 첨부 키) | [2차] | Q02 | `06-collect-dates.md` |
| F1-23 | 247건 전체 날짜 식별 | [2차] | Q04 | `06-collect-dates.md` |
| F1-24 | EventBridge Scheduler 매일 1회(기본 꺼짐, 받은 13 §8), 조건부 요청(304), 신선도·탐색 급감 지표 | [2차] | Q04 | `06-collect-dates.md` |
| F1-25 | Harness 수집 에이전트(CDK 배포 한 번 해 보고 되면, 받은 13 §4) | [2차] | Q05 | `06-collect-dates.md` |

### 4.2 날짜·결과 CSV (S2)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F2-01 | `sources.yaml` `date_rules`(사람이 PR로 `approved: true`한 패턴만. API 필드는 승인 없이) | [1차] | P02·P03 | `06-collect-dates.md` |
| F2-02 | 날짜 근거 계층 `date_basis`(api_field → text_effective → page_field → text → file_name → collection) + `date_snippet` + `confidence` | [1차] | P03 | `06-collect-dates.md` |
| F2-03 | 날짜 안전장치 4개(달력·1950년 이후·수집일 뒤 날짜 제한·일월 모호 꼴 거부), `check_needed` 코드 | [1차] | P03 | `06-collect-dates.md` |
| F2-04 | 판 이력 = 레지스트리 판 목록 + 유효 구간(`valid_from`·`valid_to`·`window_state`) | [1차] | P03·P05 | `07-parse-ingest-kb.md` |
| F2-05 | 결과 CSV 18칸(`reason_summary`·`reason_quote`는 빈 값), UTF-8 BOM, `GET /api/collect/results.csv` | [1차] | P03·P07 | `05-contracts.md` |
| F2-21 | 사유 요약(LLM) + 인용 대조(8자 이상) + 다른 호출 검증(CORRECT·WRONG·UNSURE) | [2차] | Q01 | `06-collect-dates.md` |
| F2-22 | 날짜 패턴 승인 화면, 수집 결과 화면(`GET /api/collect/results`) | [2차] | Q19·Q15 | `11-web.md` |

### 4.3 파싱 (S3)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F3-01 | 형식 우선순위 `[api, hwpx, pdf, hwp]` 중 1개만 판으로 | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-02 | 어댑터: 법령·행정규칙 API XML, eCFR XML, kordoc(HWP5·HWPX·PDF), pdfplumber, `html`(받은 12 #20 동률 확인) → `blocks.json` | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-03 | 분할 규칙 5종(WHO·EMA·FDA·법령·식약처) + 공통(머리글·표·별표·부칙 시행일) → `clauses.json`, `clause_key` 정규화(`clause_rules.yaml`) | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-04 | 품질 검사: 조항 수·번호 연속·빈 조항·누락 검사(coverage), `report.json`, 스키마 검사 2회 | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-05 | 미달 → `staging/review/` 항목(`parse_below`·`rules_mismatch` 등), 흐름은 계속 | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-06 | 파서 버전 고정, `parser_version` 경로·필드 | [1차] | P04 | `07-parse-ingest-kb.md` |
| F3-21 | 스캔 쪽 Textract(페이지 단위, `_ocr/` 재사용) | [2차] | Q06 | `07-parse-ingest-kb.md` |
| F3-22 | 표 → 행 규칙 전부, 신구조문 대비표 판정, 개요식 번호·`parts_only`, 작은 규칙 | [2차] | Q06 | `07-parse-ingest-kb.md` |
| F3-23 | 파싱 골든셋 CI(parse-ci, AWS 없이, `_ocr` 픽스처) | [2차] | Q07 | `15-test-strategy.md` |
| F3-24 | 일반 규칙 대체 경로(`method: baseline`) 자동 전환 (1차는 수동 재실행, 제안) | [2차] | Q07 | `07-parse-ingest-kb.md` |

### 4.4 적재 (S4)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F4-01 | 적재 SF: 매니페스트 검사 → 잠금(DynamoDB, 만료 시각) → 계정 검사(`sts` vs `target_account`) | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-02 | Map A(판마다 파싱, 동시 5) → ResultWriter `staging/parse/` | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-03 | Glue `rqa-load` 1개: `meta.clause` upsert · `kg` 3간선 · `review.item` INSERT · 판 판정 → 레지스트리 · `curated/kb/` 조각 + `.metadata.json` | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-04 | ※ 건수 게이트(출처별 조항 수 10% 넘게 감소면 KB 수집 안 함). 받은 12 #6으로 2차(첫 적재는 견줄 직전 실행이 없음) | [2차] ※ | Q09 | `07-parse-ingest-kb.md` |
| F4-05 | KB 수집 1회(`StartIngestionJob` + Wait 루프), `ingested_at` 체크포인트, 잠금 해제, `result_code`. 마무리는 SF SDK 통합(전용 Lambda 없음, 받은 12 #7) | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-06 | ※ 무효화(`action: invalidate` → 레지스트리 invalid · curated 삭제 · KB 수집 · `doc_status=invalid`). 받은 브리프·07 §18·P05·P10은 2차, 받은 01은 [1차] → OQ-1 | [2차] ※ | Q09 | `07-parse-ingest-kb.md` |
| F4-07 | KB 적재 후 스모크(실패 0 · 자기 조각 1위 · 기관별 표본 질의 6개) | [1차] | P05 | `07-parse-ingest-kb.md` |
| F4-21 | Map B(조항 비교 → LLM 분류·요약 → `meta.clause_change`) | [2차] | Q08 | `07-parse-ingest-kb.md` |
| F4-22 | Glue 3종 분리(kg-propose · abox-load · curated-build) | [2차] | Q08 | `07-parse-ingest-kb.md` |
| F4-23 | 적재 게이트 나머지(변경분만 쓰기, 적재 지문, 일일 한도 실패), Guardrails G3 | [2차] | Q09 | `07-parse-ingest-kb.md` |
| F4-24 | 개정 알림 SNS(실질 변경만), 무효화 정리(사슬 다시 잇기·정정 알림). 간선 invalid·구간 닫기·재잇기는 3차(R10) | [2차] | Q09 | `07-parse-ingest-kb.md` |

### 4.5 벡터 DB·검색 (S4·S6)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F6-01 | Bedrock KB 메인: Aurora pgvector, Titan V2 1024, 청킹 NONE, HYBRID | [1차] | P05 | `07-parse-ingest-kb.md` |
| F6-02 | 메타데이터 필터(기관·doc_type) + 시간·상태 필터를 도구가 강제 | [1차] | P06 | `09-retrieval-agent.md` |
| F6-03 | `clause_ver_id`로 조각 묶기 → 상위 k 조항 | [1차] | P06 | `09-retrieval-agent.md` |
| F6-21 | 번역 질의(원문 + 번역 Retrieve 2번) 튜닝, 기관 필터 k 미만 재검색. 1차는 `search_clauses`를 한·영 두 번 불러 코드가 합침(받은 12 #11) | [2차] | Q11 | `09-retrieval-agent.md` |
| F6-22 | 도쿄 Cohere Rerank 3.5, `rerank_fallback`(받은 12 #18: 리랭크는 2차) | [2차] | Q11 | `09-retrieval-agent.md` |
| F6-23 | 근접 중복 접기(`dup_group`), `codes` 필터 | [2차] | Q11 | `09-retrieval-agent.md` |

### 4.6 그래프 (S5)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F5-01 | `kg.node`(Regulation·RegulationVersion·Clause) + `kg.edge` HAS_VERSION·HAS_CLAUSE·SUPERSEDES(같은 `clause_key`, 판 날짜 순) | [1차] | P05 | `08-graph.md` |
| F5-02 | TBox 검증 게이트(모르는 라벨·중복 ID·끊긴 간선·evidence 없음 = 0), `kg/presence.json` | [1차] | P05 | `08-graph.md` |
| F5-03 | 도구 `revision_chain` 1개 | [1차] | P06 | `08-graph.md` |
| F5-21 | YAML TBox + `tbox.py` 그래프 지도, `kg_schema.yaml` enabled 스위치 (1차는 YAML 최소본만, 제안) | [2차] | Q10 | `08-graph.md` |
| F5-22 | 간선 ISSUED_BY·REPLACES·REFERENCES·ABOUT, 판→판 SUPERSEDES, Agency·Topic·ExternalRef 노드 | [2차] | Q10 | `08-graph.md` |
| F5-23 | 그래프 도구 5종(`describe_graph`·`find_anchor`·`graph_neighbors`·`traverse` + `revision_chain`), 판 유효 구간 전부, 줄어듦 가드 | [2차] | Q10·Q13 | `08-graph.md` |

### 4.7 에이전트 (S6·S7)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F7-01 | AgentCore Runtime 위 Strands 에이전트 1개, JWT 인바운드(Cognito) | [1차] | P06 | `09-retrieval-agent.md` |
| F7-02 | 질의 처리(번역 검색어·필터 추출: `as_of`·`agency`·`doc_type`·`include_draft`) | [1차] | P06 | `09-retrieval-agent.md` |
| F7-03 | 도구 3개(`search_clauses`·`get_clause`·`revision_chain`) = 프로세스 안 함수, 봉투·오류 코드는 받은 04 그대로 | [1차] | P06 | `05-contracts.md` |
| F7-04 | 조합(구조화 출력) → 인용 검증(코드: 반환 집합·판 유효·원문 일치) → "찾을 수 없음" | [1차] | P06 | `09-retrieval-agent.md` |
| F7-05 | 상한(도구 호출·LLM 호출·60초), `cannot_answer_reason`, `app.query_log` 비동기 기록 | [1차] | P06 | `09-retrieval-agent.md` |
| F7-21 | Strands Graph 6노드(질의·라우터·평가·조합·인용 검증·사람 확인), 재검색 ≤ 2 | [2차] | Q12 | `09-retrieval-agent.md` |
| F7-22 | Gateway(MCP) + Policy(Cedar P1~P5), 도구 10종 Lambda 2개 | [2차] | Q13 | `09-retrieval-agent.md` |
| F7-23 | Guardrails G1·G2, Memory, Prompt Management, 호출 예산 전부 | [2차] | Q12·Q14 | `09-retrieval-agent.md` |

### 4.8 웹 (S8)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F8-01 | CloudFront + S3 SPA + FastAPI Lambda(Function URL, SSE) + Cognito Hosted UI | [1차] | P07 | `11-web.md` |
| F8-02 | 채팅 화면: 단계 표시(`stage`), 답(`final`), 인용 카드, "찾을 수 없음", 중단 | [1차] | P07 | `11-web.md` |
| F8-03 | 결과 CSV 내려받기 화면(버튼 하나) | [1차] | P07 | `11-web.md` |
| F8-04 | API: `GET /api/health` · `GET /api/auth/me` · `POST /api/chat` · `POST /api/chat/{session_id}/stop` · `GET /api/collect/results.csv` · `GET /api/clauses?ver=`(선택). 정본 받은 10 §2 | [1차] | P07 | `05-contracts.md` |
| F8-21 | 조항 뷰어·개정 비교, 검토함, 평가 대시보드, 수집 결과 화면, 관리(모델 보기·수집 대상 보기) | [2차] | Q15 | `11-web.md` |

### 4.9 평가 (S9)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F9-01 | Q&A 골든셋 10~20문항(+ 답 없음 2~3), `check_gold.py` 인용문 존재 검사 | [1차] | P08 | `12-eval.md` |
| F9-02 | 지표 r@5 · r@30 · 인용 정확도 + LLM 채점(정확성·근거성, Opus) 스크립트 1개 → `app.eval_run`·`eval_item` | [1차] | P08 | `12-eval.md` |
| F9-03 | 날짜 골든셋 20건 대조(날짜 일치 + `date_snippet`이 원문에 있음) | [1차] | P08 | `12-eval.md` |
| F9-21 | 지표 전부(언어별·유형별·엄격/관대, MRR·doc@5, 그래프 인용률), promptfoo 인젝션 20~30, CI 게이트 | [2차] | Q16 | `12-eval.md` |

### 4.10 운영·IaC (S0)

| ID | 기능 | 순서 | 작업 | 설계 문서 |
| --- | --- | --- | --- | --- |
| F0-01 | CDK 스택 6개(Security·Network·Data·Agent·Ingest·Web), 수동 배포(WSL) | [1차] | P01·P02·P05·P06·P07 | `13-infra-security-ops.md` |
| F0-02 | CloudWatch 기본 로그(14일), 요청당 JSON 로그 한 줄(EMF), Budgets(콘솔) | [1차] | P01 | `13-infra-security-ops.md` |
| F0-03 | `docs/worklog.md` 4칸 작업 로그, `db/migrations` 롤백 짝 | [1차] | P00·P01 | `03-architecture.md` |
| F0-21 | ObservabilityStack(대시보드·알람·운영 SNS) | [2차] | Q18 | `13-infra-security-ops.md` |
| F0-22 | GitHub Actions(PR: gitleaks·synth+cdk-nag·parse-ci / main: 배포·평가), OIDC 역할 2개 | [2차] | Q17 | `13-infra-security-ops.md` |
| F0-23 | 권한 경계 부트스트랩, 반출 스크립트, 운영 멈춤 장치 전부 | [2차] | Q17·Q18 | `13-infra-security-ops.md` |

### 4.11 3차 R01~R18와 실험

받은 14 §1. 세션 하나 = 작업 하나 = PR 하나. 3차의 F-ID는 따로 없고 R-ID를 요구 ID로 쓴다.

| ID | 요구(작업) | 끝났다는 증거 | 의존 | 설계 문서 |
| --- | --- | --- | --- | --- |
| R01 | 후보 탐색(S3 단계): `sources.yaml` `discovery`, `meta.source_candidate`, `topics.yaml` 관련도로 새 규제 문서 후보를 검토함에 올림. 웹 검색은 AgentCore Web Search(X05) 또는 출처별 목록 화면 | 후보 10건 이상이 검토함에 뜨고 승인한 후보가 `sources.yaml` PR로 나감(자동 반영 없음) | Q05·Q15 | `06-collect-dates.md` |
| R02 | A2A: 수집 에이전트(Harness) ↔ Q&A 에이전트 | A2A 호출 1회 왕복, 권한은 Cedar로 제한 | Q05·Q13 | `09-retrieval-agent.md` |
| R03 | 실행 이력 레이크: S3 Tables `crawl_history`·`parse_snapshot`(Iceberg, `run_id` 키, `MERGE INTO`) + Athena 워크그룹 + 적재 지문 | 과거 시점 조회 1회 · 지문 대조로 적재 게이트 동작 | Q09 | `07-parse-ingest-kb.md` |
| R04 | 막힌 호스트 시간 간격 재시도(6 → 12 → 24 → 48 → 72시간, 1건씩) | 호스트 상태 표에 재시도 시각, 시험 입력으로 단계별 동작 | Q02·Q04 | `06-collect-dates.md` |
| R05 | 개정 중요도: `clause_change`를 규칙 + LLM으로 높음·보통·낮음 분류 → 알림·영향 화면에 사용 | 판정 근거(인용) 첨부 · 표본 20건 사람 대조 정밀도 기록 | Q08·Q09 | `07-parse-ingest-kb.md` |
| R06 | 파서 비교 실습: KB 기본 파서 · FM 파서 · Docling · (로컬) PaddleOCR-VL/MinerU | 파서별 경계 F1·누락·표 불일치 표 1장 | Q07 | `07-parse-ingest-kb.md` |
| R07 | 비교 KB: S3 Vectors 기반 `rqa-kb-compare`(다른 임베딩) + API `kb=compare` + 웹 토글 | 같은 골든셋을 main·compare로 돌린 r@5·비용 비교 | Q11 | `09-retrieval-agent.md` |
| R08 | 임베딩·KB 비교: Titan V2 vs 한국어 특화 모델(X06a·X06b·X25)을 R07 경로로 | 언어별 r@5·MRR 표 | R07 | `12-eval.md` |
| R09 | EQUIVALENT_TO 간선(기관 간 같은 주제 규정, 규칙 + 사람) | 표본 20쌍 정밀도 ≥ 0.75 기록 후 `enabled` 결정 | Q10 | `08-graph.md` |
| R10 | 그래프 되돌리기 + 무효화 정리(간선 invalid·구간 닫기·SUPERSEDES 다시 잇기·Map B 재비교·정정 알림) | 잘못된 판을 무효화 → 사슬이 원래대로, 정정 메일 1통 | Q09·Q10 | `08-graph.md` |
| R11 | 모델 비교: SSM `/rqa/models/{node}`만 바꿔 노드별 모델 조합 비교 | 조합별 점수·지연·비용 표 | Q16 | `12-eval.md` |
| R12 | 온라인 평가: AgentCore Evaluations를 실제 질문 표본(10%)에 상시 적용 | 대시보드에 일별 점수, 기준 미달 알람 1회 시험 | Q16·Q18 | `12-eval.md` |
| R13 | 업로드: 웹에서 PDF·HWPX를 올리면 `upload/` → `trust=untrusted` → 같은 파이프라인 | 업로드 1건이 검색·인용까지 | Q14·Q15 | `11-web.md` |
| R14 | 모델 관리 고도화: 관리 화면에서 모델 바꾸기(allowlist 검증, SSM 쓰기, 변경 이력) | 허용 목록 밖 모델 거부, 변경 기록 남음 | Q15 | `11-web.md` |
| R15 | 웹 날짜 선택·비교 보기: 기준 시점(`as_of`) 직접 고르기, 두 시점 답 나란히 | 같은 질문을 두 시점으로 물어 다른 인용이 나옴 | Q15 | `11-web.md` |
| R16 | 비용 레이어 L0~L8: CDK context로 켜고 끄기(옵션 B: VPC 없는 서버리스) | 레이어별 배포·삭제 시간과 하루 비용 기록 | Q18 | `13-infra-security-ops.md` |
| R17 | 로컬 구성: docker compose(core·app·batch), `llm-proxy`, `config/runtime.{local,hybrid-kb}.yaml`, 어댑터(`anthropic_api`·`subscription`·`pgvector`·`minio`) | 같은 골든셋이 aws·hybrid-kb·local 3 프로필에서 돎 | R16 | `13-infra-security-ops.md` |
| R18 | 반출·재현: Aurora·레지스트리·S3를 반출해 로컬에서 다시 띄우기 | 반출본으로 로컬 결과 CSV·답이 AWS판과 같음 | R17 | `13-infra-security-ops.md` |

- 3차 순서 제안(받은 14 §3): R16 → R17 → R18 / R03(+X20·X04) → R04 → R01(+X05) → R02 / R07 → R08(+X06) → R06 / R05 → R09 → R10 / R11 → R12 → R13 → R14 → R15.
- 실험 X01~X40(일부 a·b)은 3차 사이사이 선택. 먼저 해 볼 10개: X01~X10(받은 14 §2-1). 프리뷰 기능은 서울 제공·요금·한국어 품질·라이선스를 쓰기 전에 공식 페이지로 다시 본다(받은 14 §5). 실험 카탈로그 전문은 `14-delivery-plan.md`에서 가리키고 여기에는 옮기지 않는다.
- 이 절의 R 작업 증거는 받은 14가 쓴 대로이며, 이 세션에서 외부 서비스 사실을 확인하지 않았다.

## 5. 비기능 요구 (NFR-ID)

근거: 받은 aidlc-v1 02 §5 · 03 §6~§8 · 05 §1~§2 · 받은 09 §1-1·§5·§8 · 받은 10 §2·§7 · 받은 13 §2·§6~§8 · 받은 12 #3·#12·#19 · 받은 06 §1·§15 · 받은 골든셋 README §4 · `AGENTS.md` 2·3·5절.

- NFR-ID는 **추적용 색인이지 계약이 아니다**. 이름을 바꿔도 계약 변경이 아니고, 다른 문서는 NFR-SEC-01 꼴의 ID로만 가리킨다.
- 기준 수치는 모두 시작값(추정). 받은 문서에 없는 수치는 쓰지 않았고, 없으면 "측정해 기록"으로 둔다. 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다.
- 순서 칸은 그 요구를 처음 만족시키는 순서.

| ID | 요구 | 측정 가능한 기준 | 순서 | 근거 |
| --- | --- | --- | --- | --- |
| NFR-SEC-01 | 공개 리포 금지 목록: 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일·비밀값·조직 이름·비공개 데이터를 넣지 않는다. 예시 계정은 `111111111111`·`123456789012`만. 장기 키 없음(Actions는 OIDC만, 로그인은 SSO 임시 자격) | `bash scripts/check-policy.sh`와 CI gitleaks 통과 · 저장소·Actions 시크릿에 장기 AWS 키 0. 수집 원문은 S3에만, 픽스처는 직접 쓴 짧은 글·짧은 발췌 | [1차] | 받은 13 §2·§8 · 받은 P10 Q17 · `AGENTS.md` 3·7절 |
| NFR-SEC-03 | 하드코딩 금지: 계정 ID·리전·ARN·시크릿·모델 ID·User Pool ID는 context·환경 변수·SSM·스택 출력으로. `allowed_accounts` 밖 계정이면 실행 중단 | 코드 검색 0건 · `cdk synth`가 `allowed_accounts` 밖 계정에서 실패 | [1차] | 받은 aidlc-v1 03 §7 · 받은 01 S0 |
| NFR-SEC-04 | 웹 보안: 수집 원문·LLM 답은 신뢰하지 않는 입력. 답변 마크다운 HTML 끔, `dangerouslySetInnerHTML` 금지, 원문 링크 `rel="noopener noreferrer"`, 표 HTML은 DOMPurify 허용 목록, CSP·HSTS·nosniff | Function URL 직접 호출 403 · 코드 검사 · promptfoo 인젝션 세트 20~30개(HTML·스크립트를 심은 가짜 조항) | [1차] / 인젝션 세트 [2차] | 받은 10 §7 · 받은 01 S8 · 받은 P10 Q16 |
| NFR-SEC-05 | 안전 규칙(사용자 식별·권한·비밀 처리)은 코드 한 곳(모듈·어댑터 하나). 파일 경로 입력은 작업 폴더 안인지 검증 | 해당 모듈 외 중복 구현 0 · 경로 이탈 입력 거부 테스트 | [1차] | `AGENTS.md` 2절 |
| NFR-AUTH-01 | 인증은 1차부터 Cognito + Runtime JWT 인바운드. 사슬: SPA → FastAPI(`X-Auth-Token`) → Runtime(`Authorization: Bearer`). CloudFront OAC + Function URL `AWS_IAM`, JWT 검증, WAF 없음 | 토큰 없는 호출 거부 · 401 뒤 갱신·1회 재시도 테스트 | [1차] | 받은 판단 목록 A2 · 받은 10 §4 · 받은 aidlc-v1 02 §5 NFR-3·03 §4 |
| NFR-AUTH-02 | 역할 판정: 1차는 FastAPI가 `cognito:groups`를 직접 확인(그룹 없으면 `user`), 2차는 Pre-token Lambda `rqa_role` + Cedar | reviewer가 아닌 사용자의 검토함 API 403 · Cedar 허용/거부 시험 기대대로 | [1차] / [2차] Q13·Q15 | 받은 12 #12 · 받은 10 §1-1 |
| NFR-GND-01 | 인용 검증(코드): 인용문이 반환 집합 안의 조항 원문에 정규화 후 그대로 있고 그 판이 유효해야 한다. 탈락 인용은 버리고 근거가 없으면 `cannot_answer` + 사유. 도구가 돌려주지 않은 `clause_ver_id`는 `final`에 없음 | 인용 검증 테스트(통과·탈락·전부 탈락) 통과 | [1차] | 받은 09 §1·§4 · 받은 aidlc-v1 02 QA-4 |
| NFR-GND-02 | 지어내지 않기: 답 없음 문항에 "찾을 수 없음". 날짜는 코드가 정하고 LLM은 사유 요약만 쓴다 | 답 없음 문항에서 지어낸 답 0건 · 답 있는 문항의 `cannot_answer` 20% 이하(시작값) | [1차] | 받은 골든셋 README §4 · 받은 aidlc-v1 05 §2 S7 |
| NFR-GND-03 | 사유 요약의 인용은 원문에 글자 그대로 8자 이상, 다른 호출이 CORRECT·WRONG·UNSURE로 검증. WRONG은 버리고 UNSURE는 `check_needed=unsure` | 인용 대조 통과율 ≥ 70%(받은 01 S2 2차 증거) | [2차] Q01 | 받은 P10 Q01 · 받은 01 §2 |
| NFR-GND-04 | 확신도 표시: 높음 ≥ 0.8 · 보통 ≥ 0.5 · 낮음, `low_evidence`면 "근거 약함". 모든 노드 temperature 0 | UI 칩에 글자 포함 · 로그 `model_cfg` | [1차] | 받은 10 §1-2 · 받은 09 §1-1 |
| NFR-TIME-01 | 시점 정확성: `valid_from ≤ as_of < valid_to AND doc_status = final`을 도구 코드가 강제(YYYYMMDD 정수, 현행 99991231). 과거 판도 `final`로 두고 유효 구간으로만 가른다 | 과거 시점 질의가 과거 판 인용 · 쓰기 전 필터 누락 테스트 0 | [1차] | 받은 12 #3 · 받은 브리프 §4 |
| NFR-TIME-02 | 판 유효 구간: 시작일 = 시행일 → 발행일 → 발행 기준 판 날짜(수집일은 쓰지 않음), 반열림. 수집일 기준 판(`version_basis = collection`)은 시점 질의에서 제외. 시작일을 모르는 판은 과거 시점 시행 중이라 답하지 않음 | 구간 겹침 0 · 현행 판 1개 · "현행" 칩은 `valid_to=99991231`이고 `final`일 때만 | [1차] | 받은 12 #19 · 받은 aidlc-v1 02 FR-L2·03 C4 · 받은 10 §8 |
| NFR-TIME-03 | 날짜 안전: 달력 유효·1950년 이후·수집일 뒤 날짜 제한·일월 모호 꼴 거부. 모든 날짜에 `date_basis`와 `date_snippet`. 수집일까지 내려가면 시행일 칸을 비우고 `collection_only` | 모든 행에 날짜 또는 `check_needed` · 기관별 추출률 80% 이상 · `collection_only` 20% 이하(시작값) | [1차] | 받은 01 F2-03 · 받은 aidlc-v1 05 §2 S2 |
| NFR-PERF-01 | 요청 상한: 도구 호출 5 · LLM 호출 10 · 전체 60초(Runtime 타이머). 넘으면 `abort{time_limit}` 또는 `budget_exceeded`. 도구 응답은 `max_items`·`max_chars` 넘으면 `truncated` + `next_offset` | 느린 도구 시험에서 60초에 `abort` · 호출 카운터 로그. 호출 한도 초과 실행은 실패(남은 문서를 건너뛰고 넘어가지 않음) | [1차] | 받은 09 §1-1 · 받은 aidlc-v1 03 C18 |
| NFR-PERF-02 | 응답 지연: `: ping` 첫 바이트 1초 안, `meta`·첫 `stage` 5초 안, p95 60초 안. FastAPI Lambda 제한 120초 | `curl` 시험 · 로그 p95 | [1차] | 받은 10 §1 증거 · 받은 aidlc-v1 02 NFR-6 · 받은 09 §8 |
| NFR-PERF-03 | Aurora 0 ACU 재개: `DatabaseResumingException`이면 지수 백오프 3회(약 20초). 5초 넘으면 화면에 "DB 깨우는 중" 안내 | 재개 시험 · 상태 `sending` 표시 | [1차] | 받은 09 §8 · 받은 10 §1-2 |
| NFR-PERF-04 | 배치 시간: 스택 하나 배포 20분 안, 표본 50건 수집 30분 안(시작값). 측정값은 기록 | 배포·수집 시간 기록(S0·S1) | [1차] | 받은 aidlc-v1 05 §2 |
| NFR-COST-01 | 쓰는 날만 배포, 끝나면 `cdk destroy`. Budgets 월 20·50·100 USD 알람 3개(실제 + 예측)를 먼저 건다. 고정비 0 지향: NAT·IGW·퍼블릭 서브넷·인터페이스 엔드포인트 0, Aurora 최소 0 ACU(최대 ACU 4, 시작값), 비용 태그 `project=rqa` | Budgets 3개 존재 · 삭제 후 상시 비용 후보(Aurora 저장소·KB·KMS 키·Secrets·CloudTrail 버킷)를 Cost Explorer로 확인 · CDK assertions 불변식 | [1차] | 받은 13 §8 · 받은 `aws_setup.md` §1 · 받은 aidlc-v1 03 §4·§7 · 받은 판단 목록 B16 |
| NFR-COST-03 | 모델 사용: Haiku 위주, Sonnet은 조합 확인 때만, Opus 채점은 골든셋 실행 때만. 247건 전체 수집(Q04)·Scheduler는 비용을 잰 뒤 켠다(Scheduler 기본 꺼짐) | 비용 칸은 실측과 추정을 나눠 기록 | [1차] / [2차] | 받은 13 §8 · 받은 14 §5 |
| NFR-OPS-01 | 관찰: CloudWatch 로그 보존 14일, 요청당 JSON 로그 한 줄(EMF). 답 1건마다 `app.query_log` 1행(비동기, 실패해도 답에 영향 없음). 2차: 대시보드·알람·운영 SNS·`result_code`·잠금 | 로그 필드 확인 · `query_log` 행 · [2차] 알람 1회 발생 시험 · 반출 1회 실행(Q18) | [1차] / [2차] | 받은 01 F0-02 · 받은 09 §8 |
| NFR-OPS-02 | 작업 기록: `docs/worklog.md` 4칸(배경·작업·결과·후속), 덧붙이기만. DB 변경은 `db/migrations/{날짜}_{이름}.sql` + `_rollback.sql` 짝. 기준 수치 변경 때 값과 이유 | PR마다 worklog 줄 · 마이그레이션 짝 검사 | [1차] | 받은 01 F0-03 · 받은 aidlc-v1 03 §5 |
| NFR-REPRO-01 | 멱등: 같은 내용 해시는 다시 쓰지 않음(`force_reprocess`만 예외). 같은 입력 → 같은 표본 목록. 같은 매니페스트로 적재 2회. CDK로 삭제 후 재배포 가능. 파서 버전을 고정하고 `parser_version` 경로·필드에 기록 | 적재 2회 후 건수 동일 · `eval/sample_s1.py` 출력이 `s1_sample.csv`와 같음(`pick=must` 포함) · 스택별 배포 시간 기록 · `parsed/…/{parser_version}/` | [1차] | 받은 01 S1 · 받은 13 §3 · 받은 aidlc-v1 02 NFR-9·03 C14 |
| NFR-EXT-01 | 확장성: 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)은 덧붙이기만. 2차는 새 필드·새 행·새 리소스·새 도구만 더함. 바꿔야 하면 코드 전에 묻는다 | 2차 PR에서 1차 계약 diff는 추가만 · `rqa_common` 한 패키지(사본 금지) · 도구 핸들러는 모르는 인자 키 무시 | [1차] | 받은 01 §3 · `AGENTS.md` 7절 |
| NFR-POL-01 | 외부 사이트 예절: robots.txt Disallow는 예외 없이 `BLOCKED(robots_disallow)`(예외는 Q02 이후 `robots_override` + `reason`을 PR로만). 같은 호스트 요청 간격 기본 0.4초(Crawl-delay가 더 크면 그 값, 최대 60). User-Agent 명시. 같은 호스트 연속 2회 실패면 남은 요청 생략·기록. 로그인·CAPTCHA가 필요한 사이트는 받지 않고, 이용 조건 미확인 사이트의 원문은 S3에만 둔다 | 규칙별 단위 테스트 · 결과·보고서에 예외 건수 | [1차] | 받은 13 §6 A10·A11 · 받은 06 §1 · 받은 01 F1-09 |
| NFR-A11Y-01 | 접근성: 답변 영역 `aria-live="polite"`(`final`에서만), `[n]`은 버튼(누르면 카드로 포커스), 확신도 색에 글자 병기, 키보드(Enter 보내기·Esc 중단(제안)·Tab 카드 이동), 조항 DIFF는 `[-]`·`[+]` 기호 + 색 | 화면별 항목 확인(Q15 증거) | [1차] / [2차] Q15 | 받은 10 §7·§8 |
| NFR-TEST-01 | 테스트 가능성: 단위 테스트는 AWS 없이(가짜 어댑터·moto·CDK assertions). 규제 사이트는 자동 테스트에서 부르지 않음(`tests/live`는 수동). 모델·클라우드 호출 테스트보다 mock 우선. `.only(`·조건 없는 `.skip(` 금지 | `make test` 실패 0 · AWS 호출 0 | [1차] | `AGENTS.md` 3·5절 · 받은 prompts/README §4 |

## 6. 제약

근거: 받은 브리프 §1 · 받은 aidlc-v1 03 §1~§4 · 받은 13 §1~§6 · 받은 12 #14~#16 · `AGENTS.md` 2·3·7절.

| 구분 | 제약 |
| --- | --- |
| 리전 | 서울 `ap-northeast-2`. 리랭크만 도쿄(2차 Q11). 모델: Claude 5.5 Haiku·Sonnet·Opus(글로벌 추론 프로파일, 서울 단가 확인 필요), 임베딩 Titan Text Embeddings V2 |
| 서버리스·고정비 | Step Functions·Lambda·Glue Python Shell(1개)·Aurora Serverless v2(0 ACU, **Data API만**)·DynamoDB·Bedrock KB·AgentCore Runtime·CloudFront·Cognito. 쓰지 않음: Neptune · OpenSearch · Aurora DSQL · Aurora 퍼블릭 접근 · NAT·IGW·퍼블릭 서브넷·인터페이스 엔드포인트 · WAF · BDA · Athena Federated Query · Glue Connection · EBS·EFS |
| IaC | AWS CDK(Python). 스택 6개(Security·Network·Data·Agent·Ingest·Web) + 2차 Observability. 계정·리전은 context로만, 계정 값은 `cdk.json`에 두지 않음 |
| 언어·스택 | 받은 제안: Python(백엔드·Lambda·Glue·CDK) · `uv` · SPA는 Vite + React · kordoc용 Node(받은 제안은 Node 20, 이 리포는 쓰게 되면 `AGENTS.md` 2.1절의 Node 24.22.2 고정·npm 12.2.1 이상을 따른다). **스택은 P00 설계 단계에서 확정**하고 그 전에는 스택 전용 파일을 만들지 않는다(`AGENTS.md` 2절). `common/`·`glue/`·`kg/`는 Python 3.9 문법(Glue 버전 확인 필요, B13) |
| 모델 설정 | 모델 ID는 SSM `/rqa/models/*` 또는 `config/models.yaml`에서 읽고 코드에 모델 ID 문자열 금지. SSM 값을 바꾸면 30초 안에 다음 요청이 새 모델을 쓴다(로그 `model_cfg`, 받은 09 1차 수용 기준). 2차 사유 요약 모델은 `/rqa/models/reason`(B15) |
| 개발 방식 | AI-DLC v2(2.11.3) + Claude Code(VS Code). Kiro·AI-DLC v1·협업 장치 없음. 작업 하나 = intent 하나 = 브랜치 하나 = PR 하나. 산출물은 `aidlc/`(받은 `aidlc-docs/` 안 씀) |
| 에이전트가 하지 않는 일 | AWS 호출·배포(코드·단위 테스트·`cdk synth`까지), 규제 사이트 자동 호출(`tests/live`는 수동), `/aidlc` 질문·게이트 대리 진행, 승인 우회 변수 설정 |
| 계약 | ID·S3 경로·레지스트리 키·스키마·도구 이름·API 경로·오류 코드 8종·`cannot_answer_reason` 5종·SSE 이벤트 5종(+ping)·결과 CSV 18칸은 덧붙이기만 |
| 공개 리포 | NFR-SEC-01. `cdk.context.json`·`cdk-outputs.json`·`*.local.json`·`.env*`·`*.pem` 커밋 금지. 기존 시스템 코드·비공개 데이터 반입 없음(규칙·형식·숫자만) |
| 배포 | 사람이 로컬(WSL)에서 쓰는 날만, 끝나면 `cdk destroy`. Actions 배포는 OIDC 역할 + 수동 승인 환경(Q17) |
| 외부 호스트 | 생성·테스트 코드는 허가 없는 외부 호스트를 부르지 않는다. AI-DLC MCP 서버는 꺼 둠(`--mcp none`) |
| 문서·표기 | 날짜·일정 약속 없음, 팀·역할·행사 전제 없음, 코드 식별자·주석은 영어 |

## 7. 단계 S0~S9 수용 기준

근거: 받은 01 §2 · 받은 aidlc-v1 05 §2 · 받은 12 #6 · 받은 판단 목록 B4.

단계마다 1차 증거를 먼저 통과하고 2차는 같은 단계의 2차 증거를 더한다. 기준 숫자는 시작값(추정). 날짜 표현은 지웠다.

| 단계 | 기능 | 1차 끝났다는 증거 | 2차에 더하는 증거 |
| --- | --- | --- | --- |
| S0 계정·기반 | F0-01·02 | Haiku 5.5·Sonnet 5.5·Titan V2 각 1회 호출 성공 · 스택 6개 배포 시간 기록(한 스택 20분 안) · CloudFront 경유 POST·SSE 왕복 1회 · `cdk synth`가 `allowed_accounts` 밖 계정에서 실패 | 도쿄 Rerank 1회 · RqaObservability 배포 · OIDC 역할로 `cdk diff` 1회 |
| S1 수집 | F1-01~09 | 기관 8개 층 모두 1건 이상 `raw/`에 있음 · 입력 행마다 레지스트리 결과 행 `RES#{run_id}#{site_code}`(CSV `status` 포함) · 같은 매니페스트로 적재 2회 → 건수 동일 · 표본 50건 30분 안 | 247건 탐색 · Playwright 사이트 자동 수집 · Scheduler 1회 실행 · 신선도 지표 |
| S2 날짜·CSV | F2-01~05 | 표본 행 CSV가 내려받아지고 모든 행에 날짜 또는 `check_needed` · 18칸 순서 일치(스키마 검사) · `kind` 빈 행 0 · 날짜도 `check_needed`도 없는 행 0(실패 행이 있어도 SF 완료) · 엑셀에서 한글 정상 | `reason_summary` 인용 대조 통과율 ≥ 70% · 247행 CSV |
| S3 파싱 | F3-01~06 | regulation 문서마다 `clauses.json`·`report.json`이 있고 스키마 통과 · `report.coverage.missing` 기록 · 미달 문서는 `review.item`에 있음 · 기대 조항 수 ±10% · missing 0(시작값, 받은 aidlc-v1 05 §2) | Textract 스캔 쪽 1건 · parse-ci가 PR에서 돎 · 파싱 골든셋 경계 F1 ≥ 0.95(목표) |
| S4 적재·KB | F4-01~03·05·07, F6-01 | KB 적재 후 스모크 통과(실패 문서 0 · 표본 조각 10개 자기 1위(1위율 0.95 이상) · 기관별 표본 질의 6개 결과 있음) · 숫자 필터 + HYBRID Retrieve 1회 | 건수 게이트(F4-04) · 무효화 1건이 검색에서 빠짐(F4-06 ※, OQ-1) · `meta.clause_change` 행 · Glue 3종 순서 실행 · 개정 알림 메일 1통(실질 변경만) |
| S5 그래프 | F5-01~03 | TBox 게이트 0건 · `kg/presence.json` 생성 · 개정 전후 쌍 문서 1개의 `revision_chain`이 판 2개 이상 · 구간 겹침 0 · 현행 판 1개 | 필수 간선 5종 · REFERENCES·ABOUT 표본 20건 정밀도(0.9·0.8) · 도구 5종 |
| S6 검색·도구 | F7-03, F6-02·03 | 도구 3개마다 정상 1회·0건 1회(`not_confirmed=true`) 응답 · r@5·r@30 첫 측정 기록(r@5 0.6 이상, 시작값) | 도구 10종 단독 호출 · 번역 질의·리랭크 전후 r@5 · `rerank_fallback` 비율 |
| S7 에이전트 | F7-01~05 | 유형 3종(조항 검색·개정 이력·기관 비교)에 각 1개씩 인용이 붙은 답(OQ-2) · 답 없음 문항에 `cannot_answer=true` · `app.query_log` 행 생김 · p95 60초 안 | 유형 4종(영향도 포함) · 라우터 도구 재현율 ≥ 0.85, 평균 호출 ≤ 3 · Cedar 허용/거부 시험 |
| S8 웹 | F8-01~04 | 브라우저에서 로그인 → 질문 1개 → 단계 표시 → 답·인용 카드 · CSV 파일이 열림 · Function URL 직접 호출은 403 · 첫 stage 5초 안 | 화면 8개 · 검토함 결정 기록 · 평가 대시보드 |
| S9 평가 | F9-01~03 | 골든셋 실행 1회가 `app.eval_run`·`eval_item`에 기록 · r@5·인용 정확도·LLM 채점 점수 · 날짜 골든셋 20건 대조 결과 · 점수는 인용문 존재 검사(`check_gold.py`)를 통과한 문항만(받은 aidlc-v1 05 A2) · 수치 기록 틀의 그날 칸(`docs/worklog.md`) | CI 게이트(`main` 머지) · promptfoo 결과 · 신뢰구간 |

- 막힐 때(받은 01 §2.1): 정해진 시간 넘게 막히면 그 단계의 "그래도 안 되면"으로 가고 내려놓은 것은 `docs/worklog.md`에 남긴다. 1차에서 먼저 내려놓는 것은 표본 줄이기(기관당 3건 = 29건)이고, 받은 01이 같이 적은 무효화·건수 게이트는 이 기준선에서 이미 2차다. 시간 한도는 받은 문서의 행사 기준이라 쓰지 않는다.
- 측정값은 `docs/worklog.md`에 적는다(받은 aidlc-v1 05의 "값" 칸 대신).

## 8. 사람이 할 일 (코드로 못 만드는 것)

근거: 받은 13 §6·§7 · 받은 12 맨 아래 · 받은 판단 목록 D.

| 할 일 | 시점 | 없으면 |
| --- | --- | --- |
| AWS 계정·SSO·Bedrock 모델 접근·법령 Open API 키·Budgets·부트스트랩 | P09 배포 전(받은 `setup/aws_setup.md`) | 배포·실제 호출 불가(코드·`cdk synth`까지만) |
| `config/s1_sample.csv`(50건) | 만들어져 있음(Claude가 뽑음). 쏠림은 손으로 확인 | 표본 대조 테스트가 기준 |
| `sources.yaml` `date_rules` 승인(`approved: true`) | P03 PR 리뷰 때 | Claude 초안은 `approved: false`, API 필드는 승인 없이 사용 |
| Q&A 골든셋 10~20문항(+ 답 없음 2~3) · 날짜 골든셋 20건 · 파싱 골든셋 기대값 | P08 실행 전(파싱은 P04·Q07 전) | P08은 형식·검사·스크립트만, 수치는 골든셋이 생긴 뒤 |
| 손으로 받는 파일(`fetch=manual`: OTH-CN·OTH-ASEAN, Q03 전까지 `fetch=browser`) | P02 배포 뒤 | 그 행은 `BLOCKED`로 남음 |
| 출처별 이용 조건·robots 예외·손으로 받는 파일의 범위 판단 | 출처마다 해당 작업에서 | 이용 조건 미확인 사이트 원문은 S3에만 |
| 골든셋 v0.1의 날짜 정답은 19건이라 요구(20건)까지 1건 더, `verified = draft` 2건(`PUB-LAW-015`·`PUB-MFDS-012`)은 브라우저로 확인해 채움(받은 골든셋 README §2.2) | P08 실행 전 | 날짜 대조는 확인된 행만 |
| `/aidlc` 질문·게이트·승인, PR 리뷰·머지 | 작업마다 | 에이전트는 대신하지 않음 |
| 배포·`cdk destroy`·Budgets 확인 | 쓰는 날마다(P09) | — |
| 3차 공식 페이지 확인(프리뷰 서울 제공·요금·라이선스) | 해당 R·X 작업 전 | 서울에 없으면 도쿄에서 실험만 |

## 9. 가정과 확인할 사실

### 9.1 가정과 C1~C10 다시 읽기

근거: 받은 판단 목록 C·0절 · 받은 `setup/aws_setup.md` §8. C번호는 받은 문서 번호이고 확인은 해당 작업에서 한다.

| C | 확인할 것 | 이 리포에서 | 어느 작업에서 |
| --- | --- | --- | --- |
| C1 | 프리 플랜에서 글로벌 추론 프로파일(Claude 5.5) 호출 가능 여부 | 유료 플랜 전환 여부를 사람이 확인 | P09(S0) |
| C2 | KB 숫자 필터 + HYBRID가 같이 되나, 사이드카 파일 이름 규칙(`X.txt.metadata.json`) | 받은 문서 기준 미확인 | P05·P09(S4) |
| C3 | Glue Python Shell의 Python 버전 | 미확인(3.9 문법 가정, B13) | P05 |
| C4 | WSL에서 arm64 이미지 빌드 시간(20분 넘으면 Actions arm64 runner) | 미확인 | P09, Q17 |
| C5 | 법령 API 제·개정 이유 필드, EMA 웹 화면 날짜 칸, FDA Docket 선택자 | 미확인 | P03(Q01 전) |
| C6 | Strands·`mcp` 버전 고정(MCP SDK 2.x는 `FastMCP` → `MCPServer`, 받은 12 #16) | 미확인 | P06, Q13 |
| C8 | AgentCore Gateway·Policy·Memory의 CDK 지원 범위, 부트스트랩·OIDC·모델 한도 | 개인 계정 기준으로만 확인 필요. "SA"는 해당 없음 | Q13·Q17 |
| C9 | Claude 5.5 서울 단가(비용 추정은 이전 단가 기준) | 요금 페이지로 확인 | P09, NFR-COST |
| C7·C10 | 받은 개발 도구 steering 확인 · 행사 시간표 | 해당 없음(전제가 다름) | — |

- 가정: 외부 사이트 구조·응답은 `config/targets_notes.md`의 확인 항목만 사실이고 나머지는 같은 유형으로 추정이다. 식약처 게시판 검색 화면 구조·ICH Q1 통합 여부·기타 4곳(AU·PH·MX·SA) 차단 여부는 확인 못 했다.
- 가정: 20문항 수준 r@5는 신뢰구간이 넓어 "방향"으로 읽는다(받은 aidlc-v1 05 §3).
- 가정: 받은 문서의 AWS·라이브러리 사실은 모두 "받은 문서 기준"이며 이 세션에서 직접 확인하지 않았다.

### 9.2 열린 질문 (판정 순서로 정해지지 않은 것)

스스로 정하지 않았다. 표에는 받은 문서 중 대다수가 가리키는 값을 임시로 썼다.

| OQ | 어긋남 | 임시로 쓴 값 | 정할 곳 |
| --- | --- | --- | --- |
| OQ-1 | F4-06 무효화: 받은 01 §1.4는 [1차], 받은 브리프 §3 · 받은 07 §18 · 받은 P05 · 받은 P10 Q09는 2차. 받은 01 S4 1차 증거에 "무효화 1건"이 있음 | [2차] Q09, S4 증거도 2차 칸 | `DECISIONS-NEEDED.md` |
| OQ-2 | 1차 S7 질문 유형 수: 받은 01 §2 · 받은 aidlc-v1 05 · 받은 P06은 3종(기관 비교 포함), 받은 09 1차 수용 기준은 2종(조항 검색·개정 이력) | 3종 | `DECISIONS-NEEDED.md` |
| OQ-3 | `GET /api/clauses` 쿼리: 받은 10 §2·받은 01 F8-04는 `?ver=`(1차), 받은 P07은 `?key=…&as_of=…` | `?ver=`(받은 10 §9가 `key`·`as_of`를 2차로 둠) | P07 설계 단계 |
| OQ-4 | User-Agent 연락처: 받은 06 §1 예시는 `rqa-collector/0.1 (+contact: <team-mail>)`인데 공개 리포는 이메일을 넣지 않는다(`AGENTS.md` 3절) | 연락처 칸의 값 미정 | P02 설계 단계 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 범위 | 1차(한 사이클) → 2차는 나중, 3차는 이름만 | 1차 + 2차 전부, 그다음 3차 R01~R18. 1차·2차는 만드는 순서 | 받은 13 §1·§4 · 받은 14 · D-015 |
| 사람·역할·일정 | 동률 + DB·ETL 담당 + 기획자, 날짜별 일정·확인 지점·막힐 때 시간 한도 | 전부 동률. 날짜 없음, 단계 이름("그 단계에서 확인")으로 읽음 | 받은 13 §1 · `AGENTS.md` 4절 |
| 개발 도구 | Claude Code와 AI-DLC v1 + Kiro를 나눠 씀 | AI-DLC v2(2.11.3) + Claude Code(VS Code), `aidlc/` 산출물 | 받은 13 §5 · D-013 |
| 건수 게이트 | 받은 01 F4-04 [1차], 받은 aidlc-v1 FR-L3·A6 1차 | [2차] Q09. 1차는 KB 적재 후 스모크만 | 받은 12 #6 |
| 무효화 | 받은 01 F4-06 [1차] | [2차] Q09로 실음 | OQ-1 |
| 입력 목록 | 원본 247행 CSV와 옛 코드, `ref_enfc`·`diff_vs_ref`는 참조 목록으로 채움 | `config/targets_public.csv`(`PUB-{출처}-{nnn}`), 두 칸은 항상 빈 값 | 받은 13 §1·§3 · D-016 |
| 출처별 건수 | 받은 브리프 §1: EMA 41 · EC 7 · 기타 10 | `config/targets_notes.md`: EMA 42 · EC 6(라벨 EC·주소 EMA 1건을 EMA로) | 리포의 `config/`가 코드가 읽는 데이터 |
| 예산 | 20·50·100달러(받은 aidlc-v1 02 NFR-2) | 월 20·50·100 USD 알람 3개(실제 + 예측), 쓰는 날만 배포 | 받은 `setup/aws_setup.md` §1 · 받은 13 §8 |
| Harness(Q05) | 배포 성공 시에만(날짜 조건) | "CDK 배포를 한 번 해 보고 되면" | 받은 13 §4 |
| 영향도 시점 질의 | 받은 01은 영향도를 1차 S7에서 뺌 | 같음. 시점 질의는 유형이 아니라 `as_of`(1차 가능) | 받은 01 §2 · 받은 04 |
| Node 버전 | 파싱 컨테이너·SPA Node 20(받은 02 §3) | Node를 쓰면 `AGENTS.md` 2.1절 기준(24.22.2 고정) | 리포 정책이 우선 |
| 보강 제안(결정 필요) | — | 1차 S7 유형 수와 `GET /api/clauses` 쿼리를 이 문서에서 한 값으로 못 박지 않았다(OQ-2·OQ-3). 정하면 `DECISIONS.md`에 D-번호로 기록 | 계약 변경 금지(`AGENTS.md` 7절) |

## 확인 필요

| 무엇 | 언제 | 어떻게 |
| --- | --- | --- |
| OQ-1~OQ-4 | 각 해당 작업의 설계 단계(P05·P06·P07·P02) 전 | 사람이 `DECISIONS-NEEDED.md`에서 정하고 `agent-docs/DECISIONS.md`에 기록 |
| F3-02 `html` 어댑터 1차 포함(받은 12 #20 동률 확인, B11 추천대로) | P04 | 표본에 EMA·FDA 웹 규정이 있는지 보고 확정 |
| 받은 문서의 AWS·라이브러리 사실(KB 필터·Glue 버전·AgentCore 기능·서울 제공) | P05·P06·Q13·Q17 | 공식 문서·실제 응답으로 확인(이 세션은 확인하지 않음) |
| NFR 시작값(0.8·0.5·70%·0.95·20% 등) | 해당 측정 작업(P06·P08·Q01·Q16) | 골든셋 실측 후 바꾸면 값과 이유를 `docs/worklog.md`에 기록 |
| 3차 R·실험 X의 프리뷰 기능(서울 제공·요금·한국어 품질·라이선스) | 해당 R·X 작업 전 | 공식 페이지로 다시 확인(받은 14 §5) |
| 1차 예외 "Trail 버킷 SSE-S3·키는 production에서 Security 스택"(받은 12 #14)의 해소 작업 | 해당 인프라 작업 설계 단계 전 | 받은 05 §3.1에서 해소 시점을 찾아 3.1절 표에 채움 |
| 출처별 이용 조건·robots 예외 | 출처마다 P02·Q02 | 사람이 판단하고 `sources.yaml`의 `attribution`·`license`에 기록 |

## 수용 기준

- [ ] 4절에 F-ID 77개(F0-01~F9-21)가 모두 있고 ID·기능이 받은 01 §1과 같다. 순서가 바뀐 F4-04·F4-06에 ※와 근거가 붙어 있다.
- [ ] 4.11절에 R01~R18이 있고 3.1절에 P00~P08·Q01~Q19·R01~R18·X01~X40이 순서대로 있다.
- [ ] 5절 NFR 행마다 측정 가능한 기준과 근거 절이 있고, 받은 문서에 없는 수치가 없다.
- [ ] 7절 S0~S9의 1차·2차 증거가 받은 01 §2와 같고(F4-06 이동 제외) 날짜 표현이 없다.
- [ ] 9.2절의 열린 질문 OQ-1~OQ-4가 `DECISIONS-NEEDED.md`에 올라가 있고 이 문서는 한 값으로 못 박지 않았다.
- [ ] 계약(ID·S3 경로·스키마·도구 이름·API 경로·CSV 18칸)을 새로 만들거나 바꾸지 않았다.
- [ ] `bash scripts/lint-md.sh` 오류 0.
