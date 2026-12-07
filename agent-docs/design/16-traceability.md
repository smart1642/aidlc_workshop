# 16 추적표·위험

> 목적: 요구 → 설계 → 작업 → 증거가 빠짐없이 이어지는지 보는 표와, 위험·확인 필요·결정(D·DN)·사람이 확인할 것(H)의 통합 색인.
>
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 요구(기능 F-ID·NFR-ID·R01~R19)별 기준선 문서·절·작업·증거 추적표 · 채택한 보강안(GR) → 결정 → 작업 → 증거 · 작업(P00~P09·Q01~Q19) → 요구 역추적 · 계약 → 정본 위치 → 처음 만드는 작업 → 검사 방법 · 위험 장부 `RISK-nn`(이 문서가 원천) · 확인 필요 통합표 · 결정 색인(`D-nnn` 범위별 요약, 남은 `DN` 없음) · 사람이 확인할 것 색인(`H-nn`) | 요구 본문과 ID 정의(→ `01-requirements.md`) · 판정 통합과 임시 예외 해소(→ `02-resolutions.md`) · 계약 본문(→ `05-contracts.md`) · 작업 카드·작업 시작 방식(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) · 보강안 상세(→ `10-graphrag-review.md`) · 실험 판단(→ `17-experiments.md`) · ID·이름·순서 규칙(→ `00-conventions.md`) · 결정 본문(→ `agent-docs/DECISIONS.md`) · 사람이 정할 것·확인할 것 본문(→ `DECISIONS-NEEDED.md` · `HANDOFF.md`) · 영역별 설계 본문(→ `03-architecture.md` · `04-data-model.md` · `06-collect-dates.md` ~ `09-retrieval-agent.md` · `11-web.md` ~ `13-infra-security-ops.md`) |

근거: `01-requirements.md` 4·5·7절 · `14-delivery-plan.md` 2·3·5·7·8·9·11절 · `10-graphrag-review.md` 1·3·4절 · `05-contracts.md` 2·10.1절 · `04-data-model.md` 0·7절 · `15-test-strategy.md` 2~4·6·8절 · `02-resolutions.md` 5·9절 · `00-conventions.md` 1·4절 · 기준선 문서 01~15의 "받은 설계와 다른 곳"·"확인 필요"·"결정 반영"·"수용 기준" 절 · `agent-docs/DECISIONS.md` 3절 · `DECISIONS-NEEDED.md` · `HANDOFF.md` · `AGENTS.md` 7절 · 받은 01 §1~§3 · 받은 14 §1 · D-015~D-021

## 0. 한눈에

| 항목 | 값 |
| --- | --- |
| 추적 대상 | **기능 77개 · NFR 26개 · 3차 19개 · 보강안 38개, 빠진 것 0**(`01-requirements.md` 4·5절 표와 ID·개수·작업 1:1, `10-graphrag-review.md` 3절과 GR 번호 1:1. 스크립트로 대조) |
| 기능 77개의 내역 | 순서 [1차] 46 · [2차] 31. 영역별 F0 6 · F1 14 · F2 7 · F3 10 · F4 11 · F5 6 · F6 6 · F7 8 · F8 5 · F9 4. ※(받은 01과 순서·형태가 다름) 11행: F1-02 · F1-09 · F3-02 · F4-02 · F4-04 · F4-06 · F4-24 · F7-23 · F9-02 · F0-22 · F0-23 |
| 보강안 38개의 상태 | 채택 35 · 실험만 1(GR-19 → X43) · 유지 2(GR-13 · GR-22). 채택 가운데 일부를 실험으로 넘긴 것 4(GR-07 → X41 · GR-17 → X42 · GR-27 → X44 · GR-37 → X19). 정본은 `10-graphrag-review.md` 3절(1.4절) |
| 역추적 | 작업 P00~P09·Q01~Q19 29개 모두 요구가 1개 이상 있고, 요구는 모두 작업이 있다(요구 없는 작업 0 · 작업 없는 요구 0, 2절) |
| 계약 | 계약 목록 31행(3절). 처음 만드는 작업은 P00(스키마·ID·키)이고 검사는 `make contracts`·단위 테스트·CI `pg` 잡·`cdk synth` |
| 위험 | RISK-01~RISK-33(4절). 상태: 해소 3 · 완화 18 · 열림 10 · 해당 없음 2(RISK-29 · RISK-32, D-105). 가능성(높음·보통·낮음)은 이 문서의 판단이다 |
| 확인 필요 | 통합표 39행(5절). 배포·설치해 봐야 아는 사실만 남겼고, 이 세션에서 확인한 것은 없다 |
| 결정 | 정해진 것 D-019~D-103(6.1절, 정본 `agent-docs/DECISIONS.md`). 남은 사람 결정: 없음(DN-14 · DN-71 · DN-72 → D-099 · D-100 · D-101, 6.2절) |
| 사람이 확인할 것 | H-01~H-51(7절, 정본 `HANDOFF.md`) |
| 읽는 법 | 증거 열은 `01-requirements.md` 7절의 단계 S0~S9 증거 또는 `14-delivery-plan.md` 2.2절(2차)과 같은 말이다. 순서 표기 [1차]·[2차]·[3차]와 작업 ID를 같이 쓴다. 영역 문서를 고치는 PR은 이 문서의 해당 행(요구 절·위험·확인 필요)도 같은 PR에서 고친다 |

## 1. 요구 → 설계 → 작업 → 증거 추적표

근거: `01-requirements.md` 4·5·7절 · `14-delivery-plan.md` 2·5·8절 · 영역 문서의 목차(절 번호).

- 작업 ID는 `01-requirements.md` 4절(기능)·5절(NFR) 표의 "작업" 열 그대로다. 증거는 `01-requirements.md` 7절 S0~S9(1차) 또는 `14-delivery-plan.md` 2.2절(2차)의 한 줄 요약이다.
- 대조 결과: **기능 77개 · NFR 26개 · 3차 19개, 빠진 것 0**. 개수나 작업이 `01-requirements.md`와 다르면 이 표를 01에 맞춘다.
- "절"은 기준선 영역 문서의 절 번호다(받은 문서가 아니다). 원 근거는 `01-requirements.md` 4.x절의 "설계 문서" 열과 그 문서의 "근거:" 줄이다.
- ※는 받은 01과 순서·형태가 다른 행이다(`01-requirements.md` 4절의 ※와 같은 11행). 이유는 `01-requirements.md` "받은 설계와 다른 곳".
- 1차 증거는 그 작업을 머지한 뒤 다음 배포일에 배포해 확인하고 P09에서 전체를 다시 확인한다(D-037 · D-102, 작업 → 단계 대응은 `14-delivery-plan.md` 5.1절).

### 1.1 기능 요구 F-ID

| 요구 ID | 요구(짧게) | 기준선 문서와 절 | 작업 ID | 증거 |
| --- | --- | --- | --- | --- |
| F1-01 | 입력 CSV(`s1_sample` ∪ `golden_docs` 64행, D-031)·수집 SF `manual` | `06-collect-dates.md` 5.1절 | P02 | S1 첫 실행 64행 30분 안 |
| F1-02 | ※ 수집 SF 탐색·다운로드 Map: [1차] inline Map, [2차] Distributed Map(Q04) | `06-collect-dates.md` 5.2·6·14.1절 | P02 | S1 자동 대상 성공 수 + 손 파일로 8개 층 `raw/`(D-094) |
| F1-03 | 파일 검사·격리 | `06-collect-dates.md` 8.1절 | P02 | S1 검사 단위 테스트 |
| F1-04 | 해시로 NEW·CHANGED·UNCHANGED | `06-collect-dates.md` 7절 | P02 | S1 판정 테스트 |
| F1-05 | `raw/`+`.meta.json`·레지스트리 트랜잭션 | `06-collect-dates.md` 7.3·8.2절 · `04-data-model.md` 3절 | P02 | S1 행마다 `RES#` 결과 행 |
| F1-06 | 자동으로 못 받는 행은 `BLOCKED`(D-029)·손으로 받은 파일 등록 | `06-collect-dates.md` 12절 | P02 | S1 `collector.stage=manual`(H-27) |
| F1-07 | 매니페스트 생성 → 적재 SF | `06-collect-dates.md` 6.4절 | P02·P05 | S1 같은 매니페스트 적재 2회 건수 동일 |
| F1-08 | `kind`는 입력 값 그대로(D-034)·BLOCKED | `06-collect-dates.md` 7.2절 | P02 | S2 `kind` 빈 행 0 |
| F1-09 | ※ robots·간격·UA(연속 실패 생략은 Q02, D-102) | `06-collect-dates.md` 9절 | P02 · Q02 | S1 규칙별 단위 테스트 |
| F1-21 | Playwright Lambda | `06-collect-dates.md` 14.3절 | Q03 | 브라우저 기관 1건씩 자동 수집 |
| F1-22 | 가짜 개정·차단 대응 전부 | `06-collect-dates.md` 14.2절 | Q02 | 표본 재실행 시 가짜 새 판 0 |
| F1-23 | 247건 전체 날짜 식별 | `06-collect-dates.md` 14.1절 | Q04 | 247행 CSV·기관별 추출률 |
| F1-24 | Scheduler(기본 꺼짐)·조건부 요청 | `06-collect-dates.md` 14.1·14.6절 | Q04 | Scheduler 1회 실행 |
| F1-25 | Harness 수집 에이전트 | `06-collect-dates.md` 14.4절 | Q05 | CDK 한 번 배포해 보고 되면 |
| F2-01 | `date_rules` 승인된 패턴만 | `06-collect-dates.md` 10.4절 | P02·P03 | S2 날짜를 못 찾고 승인된 규칙이 없으면 `pattern_missing` |
| F2-02 | 근거 계층 `date_basis`·`date_snippet` | `06-collect-dates.md` 10.2절 | P03 | S2 6단계 테스트 |
| F2-03 | 날짜 안전장치 4개·`check_needed` | `06-collect-dates.md` 10.5절 | P03 | S2 `NEW`·`CHANGED`·`UNCHANGED` 행은 날짜 또는 `check_needed`(D-094) |
| F2-04 | 판 이력·유효 구간 | `07-parse-ingest-kb.md` 10절 | P03·P05 | S5 구간 겹침 0 |
| F2-05 | 결과 CSV 18칸·BOM·`results.csv` | `06-collect-dates.md` 11절 · `05-contracts.md` 4절 | P03·P07 | S2 18칸 순서·엑셀 한글 |
| F2-21 | 사유 요약+인용 대조+검증 | `06-collect-dates.md` 14.5절 | Q01 | 통과율 70% 이상(시작값) |
| F2-22 | 패턴 승인 화면·수집 결과 화면 | `11-web.md` 9.1·10절 | Q19·Q15 | 화면 승인 → 패치 글·링크·결정 기록(D-090) |
| F3-01 | 형식 우선순위 1개만 판으로 | `07-parse-ingest-kb.md` 2절 | P04 | S3 어댑터 테스트 |
| F3-02 | ※ 어댑터(API·kordoc·pdfplumber·html. eCFR은 enum·합성 픽스처만, D-103) | `07-parse-ingest-kb.md` 2·2.1절 | P04 | S3 `blocks.json` 스키마 통과 |
| F3-03 | 분할 규칙 5종·`clause_key` 정규화 | `07-parse-ingest-kb.md` 4·5절 | P04 | S3 분할 테스트 |
| F3-04 | 품질 검사·coverage·`report.json` | `07-parse-ingest-kb.md` 6.2·7절 | P04 | S3 `expected_clauses`가 있는 문서 기대 조항 수 ±10% |
| F3-05 | 미달 → `review.item` 항목 | `07-parse-ingest-kb.md` 7절 · `04-data-model.md` 4.3절 | P04 | S3 미달 문서가 검토에 있음 |
| F3-06 | 파서 버전 고정 | `07-parse-ingest-kb.md` 7.1절 | P04 | S3 같은 입력 두 번 같은 `parser_version` |
| F3-21 | 스캔 Textract | `07-parse-ingest-kb.md` 14절 | Q06 | 스캔 PDF 골든셋 통과 |
| F3-22 | 표 규칙 전부·대비표·`parts_only` | `07-parse-ingest-kb.md` 14절 | Q06 | 스캔 PDF 골든셋 통과 |
| F3-23 | parse-ci | `07-parse-ingest-kb.md` 15절 · `15-test-strategy.md` 7절 | Q07 | 기준 미달 PR 실패 |
| F3-24 | `baseline` 대체 경로 자동 전환(1차는 재분할 안 함, D-040) | `07-parse-ingest-kb.md` 15절 | Q07 | 기준 미달 PR 실패 |
| F4-01 | 매니페스트 검사·잠금·계정 검사 | `07-parse-ingest-kb.md` 8절 | P05 | S4 적재 2회 건수 동일 |
| F4-02 | ※ Map A 파싱 동시 5: [1차] inline Map, [2차] Distributed Map(Q06) | `07-parse-ingest-kb.md` 8.2·14절 | P05 | S4 실패 문서 0 |
| F4-03 | Glue `rqa-load` 1개 | `07-parse-ingest-kb.md` 9절 | P05 | S4 변환·구간·간선 테스트 |
| F4-04 | ※ 건수 게이트(10% 감소 보류) | `07-parse-ingest-kb.md` 17.1절 | Q09 | 게이트별 테스트 |
| F4-05 | KB 수집 1회·`ingested_at`·`result_code` | `07-parse-ingest-kb.md` 8.2절 | P05 | S4 스모크 통과 |
| F4-06 | ※ 무효화(1차는 `LOAD_FAILED`, D-042) | `07-parse-ingest-kb.md` 13·17.2절 | Q09 | 무효화 1건이 검색에서 빠짐 |
| F4-07 | KB 적재 후 스모크 | `07-parse-ingest-kb.md` 12.2절 | P05 | S4 스모크 검사 6개·표본 20개 중 19개 이상 자기 1위(D-094) |
| F4-21 | Map B `clause_change` | `07-parse-ingest-kb.md` 16절 | Q08 | `change_type` 산출 |
| F4-22 | Glue 3종 분리 | `07-parse-ingest-kb.md` 16절 | Q08 | `rqa-load`와 같은 결과(지문) |
| F4-23 | 게이트 나머지·지문·일일 한도·적재 Guardrails G3 | `07-parse-ingest-kb.md` 17.1·17.3절 | Q09 | 게이트별 테스트 |
| F4-24 | ※ 개정 알림 SNS·무효화 뒤 다시 잇기(D-076) | `07-parse-ingest-kb.md` 17.2·17.3절 | Q09 | 실질 변경 때만 메일 1통·무효화 뒤 사슬이 다시 이어짐 |
| F6-01 | KB 메인 Aurora pgvector HYBRID | `07-parse-ingest-kb.md` 12.1절 | P05 | S4 숫자 필터+HYBRID 1회 |
| F6-02 | 메타 필터·시간·상태 강제 | `09-retrieval-agent.md` 2.2절 | P06 | S6 필터 강제 테스트 |
| F6-03 | `clause_ver_id`로 묶어 상위 k 조항 | `09-retrieval-agent.md` 2.1절 | P06 | S6 도구 정상·0건 응답 |
| F6-21 | 번역 질의 튜닝·필터 완화 재검색(D-052) | `09-retrieval-agent.md` 2.1·14절 | Q11 | 리랭크 앞뒤 r@5 |
| F6-22 | 도쿄 Rerank 3.5·`rerank_fallback` | `09-retrieval-agent.md` 2.1·14절 | Q11 | `rerank_fallback` 비율 |
| F6-23 | 중복 접기(`dup_members[]`, D-082)·`codes` 필터 | `09-retrieval-agent.md` 2.1·14절 | Q11 | 리랭크 앞뒤 r@5 |
| F5-01 | `kg` 노드 3종·간선 3종 | `08-graph.md` 2·5절 | P05 | S5 `revision_chain` 판 2개 이상 |
| F5-02 | TBox 게이트 최소 검사 4항목(D-046)·`presence.json` | `08-graph.md` 11절 | P05 | S5 게이트 0건 |
| F5-03 | 도구 `revision_chain` | `08-graph.md` 6·12절 | P06 | S5 구간 겹침 0·현행 판 1개 |
| F5-21 | YAML TBox·`tbox.py` | `08-graph.md` 7·8절 | Q10 | 적재 게이트 0건 |
| F5-22 | 간선 4종·Agency·Topic·ExternalRef | `08-graph.md` 2.2·9절 | Q10 | REFERENCES·ABOUT 정밀도 기록 |
| F5-23 | 그래프 도구 5종·구간 전부 | `08-graph.md` 10·12절 | Q10·Q13 | 도구마다 정상·0건 1회 |
| F7-01 | Runtime 위 Strands 에이전트·JWT | `09-retrieval-agent.md` 6·8절 | P06 | S7 질문 점검 |
| F7-02 | 질의 처리(번역·필터 추출·`as_of`) | `09-retrieval-agent.md` 1.3·4절 | P06 | S7 유형별 답 |
| F7-03 | 도구 3개(프로세스 안 함수) | `09-retrieval-agent.md` 3.2절 · `05-contracts.md` 8.2절 | P06 | S6 정상 1회·0건 1회 |
| F7-04 | 조합·인용 검증·찾을 수 없음 | `09-retrieval-agent.md` 5절 | P06 | S7 통과·탈락·전부 탈락 테스트 |
| F7-05 | 상한·`cannot_answer_reason`·`query_log` | `09-retrieval-agent.md` 1.2·8.3절 | P06 | S7 `query_log` 행·점검 질문 전부 60초 안 |
| F7-21 | Strands Graph 6노드 | `09-retrieval-agent.md` 9절 | Q12 | 유형 3종 + 시점 질의 답·라우터 재현율(D-083) |
| F7-22 | Gateway+Cedar·도구 10종 | `09-retrieval-agent.md` 3.4·10절 | Q13 | 허용·거부 시험·영향도 질문 1건(D-083) |
| F7-23 | ※ Guardrails G1·G2·Memory(D-084)·예산 전부 | `09-retrieval-agent.md` 1.2·11절 | Q12·Q14 | 정상 질문 차단 0 |
| F8-01 | CloudFront+SPA+FastAPI+Cognito | `11-web.md` 1·6절 · `13-infra-security-ops.md` 3.6절 | P07 | S8 로그인→질문→답 |
| F8-02 | 채팅 화면·인용 카드·중단 | `11-web.md` 2.2·2.3·2.5절 | P07 | S8 첫 stage 5초 안 |
| F8-03 | 결과 CSV 내려받기 | `11-web.md` 2.4절 | P07 | S8 CSV 열림 |
| F8-04 | API 6개 | `11-web.md` 3절 · `05-contracts.md` 9.1절 | P07 | S8 직접 호출 403 |
| F8-21 | Q15 화면 7개(D-085, 8번째는 Q19) | `11-web.md` 9·10절 | Q15 | 화면별 E2E 1회 |
| F9-01 | Q&A 골든셋·`check_gold` | `12-eval.md` 1.1·2절 | P08 | S9 `check_gold` 통과 |
| F9-02 | ※ r@5·인용 정확도·LLM 채점(r@30은 2차 후보 재현율, D-102) | `12-eval.md` 4.1·5·6절 | P08 | S9 `app.eval_run` 기록 |
| F9-03 | 날짜 골든셋 대조 | `12-eval.md` 1.2·4.3절 | P08 | S9 날짜 대조 결과 |
| F9-21 | 지표 전부·promptfoo·CI 게이트 | `12-eval.md` 9절 | Q16 | 지표 전부·인젝션 20~30개 |
| F0-01 | CDK 스택 6개, 수동 배포 | `13-infra-security-ops.md` 3·6절 | P01·P02·P05·P06·P07 | S0 스택 배포 시간 기록 |
| F0-02 | 로그 14일·EMF 한 줄·Budgets | `13-infra-security-ops.md` 8.1·10절 | P01 | S0 로그 필드 · Budgets 알람 3개는 P01 머지 뒤 첫 배포 전(H-19) |
| F0-03 | worklog 4칸(D-024)·마이그레이션 롤백 짝 | `03-architecture.md` 11.1절 · `04-data-model.md` 4.1절 · `13-infra-security-ops.md` 11절 | P00·P01 | 모든 `.sql`에 짝 `_rollback.sql` |
| F0-21 | `RqaObservability`·알람 | `13-infra-security-ops.md` 8.2절 | Q18 | 알람 1회 발생 시험 |
| F0-22 | ※ GitHub Actions CI/CD·OIDC(배포·평가는 수동 실행, D-088) | `13-infra-security-ops.md` 9절 | Q17 | PR 검사 통과·평가 기준 미달 시 평가 잡 실패 |
| F0-23 | ※ 반출·멈춤 장치(권한 경계는 만들지 않음, D-103) | `13-infra-security-ops.md` 6.7·11절 | Q18 | 반출 1회 실행 |

### 1.2 비기능 요구 NFR-ID

| 요구 ID | 요구(짧게) | 기준선 문서와 절 | 작업 ID | 증거 |
| --- | --- | --- | --- | --- |
| NFR-SEC-01 | 공개 리포 금지 목록·장기 키 없음 | `13-infra-security-ops.md` 7.1절 · `15-test-strategy.md` 10절 | P00 | `check-policy.sh`·gitleaks 통과 |
| NFR-SEC-03 | 하드코딩 금지·`allowed_accounts` | `03-architecture.md` 4.2절 · `13-infra-security-ops.md` 1.3절 | P00·P01 | synth가 허용 밖 계정에서 실패 |
| NFR-SEC-04 | 웹 보안(HTML 끔·CSP) | `11-web.md` 8절 · `09-retrieval-agent.md` 12절 | P07·Q16 | 직접 호출 403·인젝션 20~30개 |
| NFR-SEC-05 | 안전 규칙은 코드 한 곳 | `03-architecture.md` 5·8절 | P00·P06 | 중복 구현 0·경로 이탈 거부 |
| NFR-AUTH-01 | Cognito+JWT 인증 사슬 | `03-architecture.md` 8절 · `11-web.md` 5절 | P06·P07 | 토큰 없는 호출 거부 |
| NFR-AUTH-02 | 역할 판정(1차 groups, 2차 Cedar) | `02-resolutions.md` 5절 · `11-web.md` 5절 | P07·Q13·Q15 | 검토함 API 403·허용/거부 |
| NFR-GND-01 | 인용 검증(코드) | `09-retrieval-agent.md` 5절 | P06 | 통과·탈락·전부 탈락 테스트 |
| NFR-GND-02 | 지어내지 않기·날짜는 코드 | `09-retrieval-agent.md` 5.2절 · `12-eval.md` 6.1절 | P06·P08 | 답 없음 문항 지어낸 답 0 |
| NFR-GND-03 | 사유 요약 인용 8자·검증 | `06-collect-dates.md` 14.5절 | Q01 | 통과율 70% 이상 |
| NFR-GND-04 | 확신도 표시·`temperature`를 보내지 않음(D-096) | `09-retrieval-agent.md` 7절 · `11-web.md` 2.2절 | P06·P07 | 칩에 글자·`model_cfg` 로그 |
| NFR-TIME-01 | 시점 필터 강제(반열림) | `04-data-model.md` 9절 · `09-retrieval-agent.md` 2.2절 | P05·P06 | 과거 시점 질의가 과거 판 인용 |
| NFR-TIME-02 | 판 유효 구간 규칙 | `07-parse-ingest-kb.md` 10절 · `08-graph.md` 10절 | P05 | 구간 겹침 0·현행 판 1개 |
| NFR-TIME-03 | 날짜 안전·`collection_only` | `06-collect-dates.md` 10.5절 | P03 | 날짜 또는 `check_needed`(D-094)·기관별 추출률 80% 이상·`collection_only` 20% 이하(시작값) |
| NFR-PERF-01 | 요청 상한 5·12·60초 | `09-retrieval-agent.md` 1.2절 | P06 | 느린 도구 시험 60초 `abort` |
| NFR-PERF-02 | 응답 지연 ping 1초·`meta`·첫 `stage` 5초(웜 = 직전 질문 뒤 5분 안) | `11-web.md` 4.1·6절 | P07 | `curl` 시험·`abort{time_limit}` 비율 5% 이하(시작값) |
| NFR-PERF-03 | 0 ACU 재개 백오프 | `09-retrieval-agent.md` 8.1절 | P06·P07 | 재개 시험·`sending` 표시·재개 지연 측정값(H-33) |
| NFR-PERF-04 | 배포 20분·첫 실행 64행 수집 30분 시작값 | `13-infra-security-ops.md` 6.5절 | P09 | 배포·수집 시간 기록 |
| NFR-COST-01 | 쓰는 날만 배포·일과 뒤 `make pause`(D-093 · D-100)·Budgets | `13-infra-security-ops.md` 6.2·6.6·10절 | P01·P09 | CDK assertions 불변식(P01) · Budgets 알람 3개(P01 머지 뒤 첫 배포 전, H-19) · 쉬는 동안 상시 비용 확인(H-41) |
| NFR-COST-03 | 모델 사용 규칙·Scheduler 꺼짐 | `13-infra-security-ops.md` 10절 · `09-retrieval-agent.md` 7절 | P06·P08·Q04 | 비용 칸 실측·추정 구분 |
| NFR-OPS-01 | 관찰·`query_log` | `13-infra-security-ops.md` 8절 | P01·P06·Q18 | 로그 필드·`query_log` 행·알람 1회·반출 1회(Q18) |
| NFR-OPS-02 | worklog 4칸·마이그레이션 짝 | `13-infra-security-ops.md` 11절 | P00·P01 | PR마다 worklog 줄 |
| NFR-REPRO-01 | 멱등·같은 입력 같은 표본 | `06-collect-dates.md` 7·4.2절 · `07-parse-ingest-kb.md` 8절 | P02·P04·P05 | 적재 2회 건수 동일 |
| NFR-EXT-01 | 계약은 덧붙이기만 | `05-contracts.md` 10.1절 | P00 | 2차 PR 1차 계약 diff는 추가만·`make contracts` 하위 호환 검사(D-027. 이력 대조 검사기는 첫 MINOR 올림 PR에서, D-103) |
| NFR-POL-01 | 외부 사이트 예절(연속 실패 생략은 Q02) | `06-collect-dates.md` 9절 | P02·Q02 | 규칙별 단위 테스트 |
| NFR-A11Y-01 | 접근성 | `11-web.md` 8절 | P07·Q15 | 화면별 항목 확인 |
| NFR-TEST-01 | AWS 없는 단위 테스트·mock 우선·SQL은 CI `pg`(D-050) | `15-test-strategy.md` 1·2절 | P00 | `make test` 실패 0·AWS 호출 0 |

### 1.3 3차 R01~R19

3차는 F-ID가 없고 R-ID가 요구 ID다(`01-requirements.md` 4.11절). R01~R18은 받은 14 §1, R19는 새 작업이다(D-091). 작업 ID 칸의 괄호는 의존이다. 3차의 설계와 새 계약은 그 작업의 설계 단계에서 덧붙이기로 정한다(`14-delivery-plan.md` 2.3절).

| 요구 ID | 요구(짧게) | 기준선 문서와 절 | 작업 ID | 증거 |
| --- | --- | --- | --- | --- |
| R01 | 후보 탐색 | `06-collect-dates.md` 15절 | R01(의존 Q05·Q10·Q15) | 후보 10건 이상·PR로 나감 |
| R02 | A2A | `09-retrieval-agent.md` 13절 | R02(의존 Q05·Q13) | A2A 왕복 1회 |
| R03 | 실행 이력 레이크(S3 Tables) | `07-parse-ingest-kb.md` 18절 | R03(의존 Q09) | 과거 시점 조회 1회 |
| R04 | 막힌 호스트 재시도 | `06-collect-dates.md` 15절 | R04(의존 Q02·Q04) | 시험 입력으로 단계별 동작 |
| R05 | 개정 중요도 | `07-parse-ingest-kb.md` 18절 | R05(의존 Q08·Q09) | 표본 20건 정밀도 기록 |
| R06 | 파서 비교 실습 | `07-parse-ingest-kb.md` 18절 | R06(의존 Q07) | 파서별 경계 F1 표 1장 |
| R07 | 비교 KB(그 전까지 `kb=compare`는 `400`, D-059) | `09-retrieval-agent.md` 13절 | R07(의존 Q11) | main·compare r@5·비용 비교 |
| R08 | 임베딩·KB 비교 | `12-eval.md` 10.1절 | R08(의존 R07) | 언어별 r@5·MRR 표 |
| R09 | EQUIVALENT_TO 간선 | `08-graph.md` 14절 | R09(의존 Q10) | 표본 20쌍 정밀도 0.75 이상 |
| R10 | 그래프 실행별 되돌리기·정정 알림(다시 잇기는 Q09, D-076) | `08-graph.md` 14절 | R10(의존 Q09·Q10) | 잘못된 실행을 되돌려 그래프가 직전 실행과 같음·정정 메일 1통 |
| R11 | 모델 비교·LiteLLM 계층(AG-16, D-060) | `12-eval.md` 10.1절 | R11(의존 Q16) | 조합별 점수·지연·비용 표 |
| R12 | 온라인 평가 | `12-eval.md` 10.1절 | R12(의존 Q16·Q18) | 배포일 질문 전수 채점·알람 1회(D-103) |
| R13 | 업로드 | `11-web.md` 12절 | R13(의존 Q14·Q15) | 업로드 1건이 인용까지 |
| R14 | 모델 관리 고도화(`PUT /api/admin/models/{node}`, D-066) | `11-web.md` 12절 | R14(의존 Q15) | 허용 밖 모델 거부 |
| R15 | 날짜 선택·비교 보기 | `11-web.md` 12절 | R15(의존 Q15) | 두 시점에 다른 인용 |
| R16 | 비용 레이어 L0~L8 | `13-infra-security-ops.md` 10절 | R16(의존 Q18) | 레이어별 시간·하루 비용 기록 |
| R17 | 로컬 구성 | `13-infra-security-ops.md` 10절 | R17(의존 R16) | 3 프로필에서 같은 골든셋 |
| R18 | 반출·재현 | `13-infra-security-ops.md` 10절 | R18(의존 R17) | 반출본 결과가 AWS판과 같음 |
| R19 | 검토함 버튼으로 실행(`states:StartExecution` 한정) | `11-web.md` 12절 · `13-infra-security-ops.md` 5.1절 | R19(의존 Q09·Q15) | 검토 항목에서 실행 1회·허용된 상태 머신 밖 실행은 거부 |

- 3차 추천 순서(의존을 어기지 않음, 번호는 그대로): R15 → R04 → R16 → R17 → R18 → R11 → R07 → R08 → R06 → R05 → R09 → R10 → R03(앞에 X39) → R01 → R14 → R19 → R13 → R02 → R12. Q19 뒤 2차 실측으로 한 번 다시 확인한다(D-098, `14-delivery-plan.md` 11.1절).
- 실험 X01~X44는 요구가 아니라 선택 실험이다. 판단(로드맵·선택·조건부·합침·뺌)과 기록 양식은 `17-experiments.md`, 요약 규칙은 `14-delivery-plan.md` 11.2절이 정본이다. 보강안에서 온 새 실험 X41~X44는 1.4절에 있다.

### 1.4 채택 GR → 작업 → 증거

근거: `10-graphrag-review.md` 3·4절 · `14-delivery-plan.md` 8절(작업별 GR) · `01-requirements.md` 4.12절 · D-092와 GR별 결정. 채택한 보강안은 GR-ID를 요구 ID로 쓴다. 이 표가 GR별 결정 번호·작업·증거의 정본이다.

- 상태 값은 `00-conventions.md` 2절대로 `채택(D-nnn)` · `실험(Xnn)` · `유지`다. 38건 = 채택 35 · 실험만 1 · 유지 2(정본 `10-graphrag-review.md` 3절). 채택한 안의 일부만 실험으로 넘긴 것은 `채택(D-nnn) · 실험(Xnn)`으로 적는다.
- 반영 작업의 첫 번째가 설계를 고정하는 작업이다. 덧붙임이 있는 보강안은 그 작업 PR에서 `05-contracts.md` 10.2절 장부에 올린다.
- 증거는 `10-graphrag-review.md` 4절의 "효과 측정"을 줄인 것이다. 숫자 기준은 시작값이고 `config/thresholds.yaml`에 둔다.

| GR | 보강안(짧게) | 상태 | 반영 작업 | 증거(테스트·측정) |
| --- | --- | --- | --- | --- |
| GR-01 | 문서 단위 재계산과 차집합 닫기 | 채택(D-044) | P05 · Q10 | 시점 픽스처("v1·v3 뒤 v2"·"재파싱으로 키가 바뀜") 테스트 · 불변식 "`clauses.json` 키 집합 = `meta.clause`(final) = `kg` Clause(`in_source`) = curated 파일" · 닫히는 행이 50%를 넘으면 `rules_mismatch` |
| GR-02 | 조항 단위 유효 구간 | 채택(D-092) | P05 · P08 · Q10 | "한 조만 늦게 시행" 픽스처 · `clause_key`별 구간 겹침 0·구멍 0(`eval/invariants.py`) |
| GR-03 | 위치 번호형 키의 짝 확정(`key_stability`) | 채택(D-048, D-103 보정) | P05(최소형: `key_stability` 표시만) · Q08(본형: Jaccard 유사도 검사) | (Q08) 번호가 밀린 판 쌍 픽스처에서 무관한 짝 0.95가 0건 · 유사도 0.3 미만이면 `confidence = 0.6` + `props.sim` |
| GR-04 | 간선별 시점 규칙과 시점 없는 노드 | 채택(D-080) | Q10 · Q13 | "`as_of` = 오늘에 `SUPERSEDES` 이웃 1건 이상 · Topic 이웃이 나옴" 테스트 · 도구·라벨별 0건 호출 비율 |
| GR-05 | 폐지·대체 문서의 상태와 안내 | 채택(D-045 B안 · D-099 A안) | P05 · Q10 · Q11 · Q12 | 폐지·대체 픽스처에서 `notices[]`·`replaces` 안내 · 폐지 전 시점 질의가 그 판(`final`, `valid_to = 폐지일`)으로 답함 · 골든 G05·G19 · 변경 골든 6건 |
| GR-06 | `REFERENCES` 도착 판과 단위 | 채택(D-080) | Q10 · Q13 | "B 새 판 적재 뒤 A의 이웃이 `as_of` = 오늘이면 새 판, 과거면 옛 판" 테스트 · 층별 표본 정밀도(H-45) |
| GR-07 | Topic 경유 대 필터 | 채택(D-092: 주제별 `ABOUT` 분포 표본·상한 검사는 Q10 본선, `ABOUT`은 샘플 범위만, D-103) · 실험(X41: 경유 대 필터 비교와 전체 적용) | Q10 · X41(전제 Q10 · Q13 · Q16) | `all_agencies_cited`·r@5·평균 도구 호출 수를 `docs/worklog.md` 한 줄로 |
| GR-08 | `ABOUT` 판정 승계와 검증 모델 | 채택(D-077, D-103 보정) | Q10 · Q18 | 같은 본문 승계 테스트 · 판정 파일 `kg/judgement/` · Haiku 제안 + Sonnet 검증 + 사람 표본 확인(H-45) · 개정 실행 1회의 LLM 호출 수. Opus 감사·재판정·재검증은 X41 |
| GR-09 | 무효화 뒤 다시 잇기와 줄어듦 가드 | 채택(D-076) | Q08 · Q09 · R10(잔여) | "잘못된 판을 무효화 → 사슬이 원래대로" 테스트(Q09) · 가드 max(10%, 5행)와 `--allow_shrink` 해제 테스트 |
| GR-10 | 간선 중복 접기와 반려 표현 | 채택(D-092 · D-078) | Q10 · Q15 | 게이트 경고 0 · 존재표 수 = 접은 수 · "틀림" 간선이 `in_source = false` + `l3_status = human_rejected` |
| GR-11 | 그래프 조회 경로 | 채택(D-092) | P06 · Q10 · Q13 | 시작점 PK 조회·끝점 수 상한 테스트(마커 `pg`) · 깨어 있는 상태의 그래프 도구 지연 기록 |
| GR-12 | 존재표 출처별 수와 읽는 방식 | 채택(D-079) | Q10 · Q13 | S3 읽기 + TTL 300초 캐시 + 번들 폴백 테스트 · 라벨·출처별 0건 호출 비율 |
| GR-13 | 직접 구현 유지와 다시 볼 조건 | 유지 | Q10 | 증거 없음. `10-graphrag-review.md` 6.1절 조건을 넘으면 실험 X29·X21로 견준다 |
| GR-14 | 기관 필터 관할 묶음 | 채택(D-030) | P06 · Q10 · Q11 · Q16 | `config/agency_groups.yaml` 넓히기 테스트 · 필터 손실률(골든 정답과 `QueryPlan.filters` 비교, 비용 0) |
| GR-15 | 조항번호 코드 조회 채널 | 채택(D-060) | P06(최소형) · Q11(정식형 `match`) | 조항 키 정확도 · 번호 유형 문항의 r@5 · `NOT_FOUND` 호출 수 |
| GR-16 | 검색 결과를 `meta.clause`로 재확인 | 채택(D-092) | P05 · P06 · P08 | 낡은 사이드카 픽스처에서 `kb_meta_stale_dropped` 기록 · 시점 누수율 0 |
| GR-17 | 키워드 다리 절제 측정과 어휘 채널 | 채택(D-092: 절제 측정은 P08 카드의 측정 항목, D-102) · 실험(X42: 어휘 채널) | P08 · X42(전제 Q11 · Q16) | SEMANTIC 대 HYBRID 언어 4칸 r@5 차이와 상위 30 겹침률 |
| GR-18 | 순위 기반 합치기와 출처별 문턱 | 채택(D-062) | P06 · Q11 · Q12 | RRF(k = 60) 단위 테스트 · 4칸 r@5의 교차 언어 칸 · 폴백 실행의 `no_evidence` 비율 |
| GR-19 | 벡터 결과에서 그래프로 넓히기 | 실험(X43) | X43(전제 Q10 · Q11 · Q16) | 참조 의존 문항의 정확성·근거성·토큰 · 그래프 인용률 |
| GR-20 | 조각 머리 문장과 헤더 제목 | 채택(D-092) | P04 · P05 | 2번째 조각부터 머리 문장 반복·`section_path` 제목 테스트 · KB 스모크 자기 검색 |
| GR-21 | 중복 접기 기준 | 채택(D-082) | Q11 | `dup_members[]` 테스트 · 엄격·관대 r@5 차이 |
| GR-22 | 모든 판을 KB에 두는 구조 유지 | 유지 | P05 · Q09 | KB 수집 통계를 SF 출력에 남김 |
| GR-23 | 근거 묶음 단계 | 채택(D-062) | P06 · Q12 · Q13 | 근거 묶음 단위 테스트 · 인용 탈락률 · 조합 입력 토큰 |
| GR-24 | 인용 검증을 경로별로 | 채택(D-092) | P06 · Q12 | `tests/unit/test_citation_verify.py`의 "`as_of` 지정 + 개정 이력"·"두 판 비교" 경우 |
| GR-25 | 장애와 근거 없음의 구분, 시간 상한 2단 | 채택(D-062) | P06 · P08 · Q12 · Q18 | 재시도 가능한 도구 오류가 `error`로 끝나는 테스트 · 라우터 마감 35초 · 재개 지연 측정(H-33) |
| GR-26 | 상한 산수와 Budget | 채택(D-062) | P06 · Q11 · Q12 | 한·영 두 번 조회가 도구 1회로 세어지는 테스트 · `budget_exceeded` 비율 |
| GR-27 | 라우터 부담 완화 | 채택(D-070: 골든 칸 `expected_tools`). 도구 부분집합·코드 선행 검색은 실험(X44) | P08 · X44(전제 Q12 · Q13 · Q16) | `expected_tools` 칸 검사 · `router_ok`(라우터 재현율은 Q12 증거) · 평균 도구·LLM 호출 수 |
| GR-28 | `as_of` 출처와 우선순위 | 채택(D-056) | P06 · P07 · Q14 | `as_of_source` 4값과 날짜 표현 해석 테스트 · 시점 부분셋의 판 정확도 |
| GR-29 | 1차에서 2차로 가는 이음매 | 채택(D-092 · D-053) | P06 · P07 · Q12 · Q13 | 1차·2차 `query_log.tools`의 도구 이름 일치 · Q12·Q13 PR에서 노드 로직 파일이 바뀐 줄 수 |
| GR-30 | 인용 검증에 더하는 코드 검사 | 채택(D-062, 기록 먼저) | P06 · P08 · Q14 | `uncited_ratio`·숫자 불일치 건수 기록. 조치는 수치를 본 뒤 켠다 |
| GR-31 | 주입 방어 층의 빈틈 | 채택(D-062) | P06 · P07 · Q16 | 결정적 주입 테스트 통과(P06) · promptfoo 실패 0(Q16, H-47) |
| GR-32 | Memory 저장 범위와 평가 격리 | 채택(D-084) | Q14 · Q16 | 점검 "장기 기억 레코드에 조항 인용문이 없다" 1회 · 같은 골든셋 두 번 실행의 점수 차 |
| GR-33 | `sub`는 토큰에서만, 세션 묶기 | 채택(D-092 · D-065) | P06 · P07 · Q13 · R07 | 본문에 다른 `user_sub`를 넣은 요청 테스트 · 다른 사용자의 `/stop` 거부(H-34) · Cedar·Lambda 거부 시험 |
| GR-34 | 거절 지표를 나눠 재기 | 채택(D-070 · D-087) | P08 · Q16 · Q17 | "항상 답하는" 가짜 에이전트가 게이트에서 실패하는 테스트 · 거절 재현율·거짓 거절률 |
| GR-35 | 검색 평가 경로와 문항 | 채택(D-070) | P08 · Q11 · Q16 | 같은 계획 캐시로 두 번 돌린 r@5가 같음 · 언어 4칸 표. 자동 문항 생성은 미룸 |
| GR-36 | 그래프 구조 검사와 순차 표본 판정 | 채택(D-092) | P08 · Q10 · Q16 | SQL 구조 검사 위반 0 · 순차 표본 판정 기록(H-45) · 지표 정의는 `12-eval.md` 9.1절 |
| GR-37 | 프롬프트 구조와 일일 상한 | 채택(D-092 · D-057). 프롬프트 캐시는 실험(X19) | P06 · Q12 · Q18 | 고정 내용이 앞에 오는 프롬프트 구조 테스트 · 일일 상한 `web.daily_requests_per_sub` 초과 거부(Q18) |
| GR-38 | 프롬프트 버전과 기준선 보존, 모델 설정 검증 | 채택(D-060) | P06 · P08 · Q12 · R11(LiteLLM 계층) · R14(화면) | 허용 목록 밖 SSM 값 거부 테스트 · `eval/baselines/`와 비교되는 재배포 뒤 실행 |

- GR-05는 A안(폐지 판도 `final`로 두고 `valid_to = 폐지일`로 구간만 닫음, D-099)과 B안(`notices[]`·`replaces`, D-045)을 함께 쓴다. `withdrawn`은 레지스트리 DOC·LATEST와 Regulation `props.lifecycle`에만 쓰고, `doc_status`를 정하는 곳은 `rqa_common`의 함수 하나다(P05부터).
- 실험 X41~X44의 정의는 `17-experiments.md` 4절이다. 실험은 Q19 뒤가 기본이고, 결과로 채택하면 그때 새 `D-nnn`을 받고 이 표의 상태를 고친다.

## 2. 작업 → 요구 역추적

근거: 1절 표의 작업 ID 열을 거꾸로 모은 것이다. 반영할 GR 열은 `14-delivery-plan.md` 8절과 같다(GR별 결정·증거는 1.4절). 작업 계획은 이 표의 요구 ID(`F…`·`NFR-…`·`GR-…`)를 요구마다 함께 적는다(`14-delivery-plan.md` 4절·9.2절). P09는 코드 작업이 아니라 사람의 전체 재확인(S0~S9)이라 NFR과 단계 증거를 가리킨다. 3차 R은 1.3절에 있다.

| 작업 ID | 다루는 요구 ID | 반영할 GR |
| --- | --- | --- |
| P00 | F0-03 · NFR-SEC-01 · NFR-SEC-03 · NFR-SEC-05 · NFR-OPS-02 · NFR-EXT-01 · NFR-TEST-01 | — |
| P01 | F0-01 · F0-02 · F0-03 · NFR-SEC-03 · NFR-COST-01 · NFR-OPS-01 · NFR-OPS-02 | — |
| P02 | F0-01 · F1-01 · F1-02 · F1-03 · F1-04 · F1-05 · F1-06 · F1-07 · F1-08 · F1-09 · F2-01 · NFR-REPRO-01 · NFR-POL-01 | — |
| P03 | F2-01 · F2-02 · F2-03 · F2-04 · F2-05 · NFR-TIME-03 | — |
| P04 | F3-01 · F3-02 · F3-03 · F3-04 · F3-05 · F3-06 · NFR-REPRO-01 | GR-20 |
| P05 | F0-01 · F1-07 · F2-04 · F4-01 · F4-02 · F4-03 · F4-05 · F4-07 · F6-01 · F5-01 · F5-02 · NFR-TIME-01 · NFR-TIME-02 · NFR-REPRO-01 | GR-01 · 02 · 03(최소형) · 05(A·B안, D-099) · 16 · 20 · 22(유지) |
| P06 | F0-01 · F6-02 · F6-03 · F5-03 · F7-01 · F7-02 · F7-03 · F7-04 · F7-05 · NFR-SEC-05 · NFR-AUTH-01 · NFR-GND-01 · NFR-GND-02 · NFR-GND-04 · NFR-TIME-01 · NFR-PERF-01 · NFR-PERF-03 · NFR-COST-03 · NFR-OPS-01 | GR-11 · 14 · 15(최소형) · 16 · 18 · 23 · 24 · 25 · 26 · 28 · 29 · 30 · 31 · 33 · 37 · 38 |
| P07 | F0-01 · F2-05 · F8-01 · F8-02 · F8-03 · F8-04 · NFR-SEC-04 · NFR-AUTH-01 · NFR-AUTH-02 · NFR-GND-04 · NFR-PERF-02 · NFR-PERF-03 · NFR-A11Y-01 | GR-28 · 29 · 31 · 33 |
| P08 | F9-01 · F9-02 · F9-03 · NFR-GND-02 · NFR-COST-03 | GR-02 · 16 · 17(절제 측정) · 25 · 27 · 30 · 34 · 35 · 36 · 38 |
| P09 | NFR-PERF-04 · NFR-COST-01 | — |
| Q01 | F2-21 · NFR-GND-03 | — |
| Q02 | F1-09 · F1-22 · NFR-POL-01 | — |
| Q03 | F1-21 | — |
| Q04 | F1-23 · F1-24 · NFR-COST-03 | — |
| Q05 | F1-25 | — |
| Q06 | F3-21 · F3-22 | — |
| Q07 | F3-23 · F3-24 | — |
| Q08 | F4-21 · F4-22 | GR-03(본형) · 09 |
| Q09 | F4-04 · F4-06 · F4-23 · F4-24 | GR-09 · 22(유지) |
| Q10 | F5-21 · F5-22 · F5-23 | GR-01 · 02 · 04 · 05 · 06 · 07(표본 분포) · 08 · 10 · 11 · 12 · 13(유지) · 14 · 36 |
| Q11 | F6-21 · F6-22 · F6-23 | GR-05 · 14 · 15(정식형) · 18 · 21 · 26 · 35 |
| Q12 | F7-21 · F7-23 | GR-05 · 18 · 23 · 24 · 25 · 26 · 29 · 37 · 38 |
| Q13 | F5-23 · F7-22 · NFR-AUTH-02 | GR-04 · 06 · 11 · 12 · 23 · 29 · 33 |
| Q14 | F7-23 | GR-28 · 30 · 32 |
| Q15 | F2-22 · F8-21 · NFR-AUTH-02 · NFR-A11Y-01 | GR-10 |
| Q16 | F9-21 · NFR-SEC-04 | GR-14 · 31 · 32 · 34 · 35 · 36 |
| Q17 | F0-22 | GR-34 |
| Q18 | F0-21 · F0-23 · NFR-OPS-01 | GR-08 · 25 · 37 |
| Q19 | F2-22 | — |

- 확인 결과: **요구 없는 작업 0 · 작업 없는 요구 0**. 위 표에서 비는 작업이 없고, 1절 표에서 작업 ID가 빈 요구가 없다.
- P09는 F-ID를 만들지 않고 `01-requirements.md` 7절 S0~S9 증거 전체를 다시 확인한다(`14-delivery-plan.md` 5.3절). 표의 P09 행은 단계 기준이 따로 있는 NFR만 적었다.
- 한 요구가 여러 작업에 걸리면 처음 만드는 작업이 앞이고 뒤 작업은 덧붙임·확인이다(예 F1-07 = P02가 매니페스트, P05가 소비).
- 3차와 실험에 걸리는 GR: R07(GR-33) · R10(GR-09 잔여) · R11·R14(GR-38) · X41(GR-07) · X42(GR-17) · X43(GR-19) · X44(GR-27의 도구 부분집합).

## 3. 계약 → 정본 위치 → 처음 만드는 작업 → 검사 방법

근거: `05-contracts.md` 2절(계약 목록)·10.1절(바뀌지 않는 것 19행)·`04-data-model.md` 0·7절·`15-test-strategy.md` 2·3.2·4·6.3절 · D-022 · D-026 · D-027 · D-050 · D-095. 계약은 덧붙이기만 한다(NFR-EXT-01). 이름·칸·값은 이 문서에서 다시 정의하지 않고 정본을 가리킨다. P00 전에는 받은 04가, P00 뒤에는 `contracts/`와 `rqa_common.schemas`가 정본이다(`05-contracts.md` 1.2절).

| 계약 | 정본 위치 | 처음 만드는 작업 | 검사 방법 |
| --- | --- | --- | --- |
| manifest | `contracts/manifest.schema.json` · `05-contracts.md` 3.1절 | [1차] P00(스키마) · P02(쓰기) · P05(읽기) | `make contracts`(스키마·예제·`schemas.py` 일치. 하위 호환 검사기는 첫 MINOR 올림 PR부터 — D-027 · D-103) · P02 매니페스트 테스트 |
| blocks · clauses · report | `contracts/{blocks,clauses,report}.schema.json` · `05-contracts.md` 3.2절 | [1차] P00 · P04 | `make contracts` · P04 로컬 파싱 산출물 스키마 통과 |
| collect_result | `contracts/collect_result.schema.json` · `05-contracts.md` 2절 | [1차] P00 · P03 | `make contracts` · P03 CLI로 CSV 생성(헤더 18칸) |
| sse_events | `contracts/sse_events.schema.json` · `05-contracts.md` 5절 | [1차] P00 · P06 | `make contracts` · 공유 시퀀스 픽스처 `contracts/examples/sse/` · P07 SSE 순서·ping 테스트 |
| compose_output | `contracts/compose_output.schema.json` · `05-contracts.md` 6절 | [1차] P00 · P06 | `make contracts` · P06 가짜 모드 CLI가 `compose_output` 통과 JSON 출력 |
| envelope | `contracts/envelope.schema.json` · `05-contracts.md` 7절 | [1차] P00 · P06 | `make contracts` · 도구 정상·0건(`not_confirmed`) 테스트 |
| tool_outputs | `contracts/tool_outputs/*.schema.json` · `05-contracts.md` 8절 | [1차] 3종 P00·P06 · [2차] 7종 Q13 | `make contracts` · 도구 단독 호출 |
| sources | `contracts/sources.schema.json`(D-022) · `06-collect-dates.md` 3절 | [1차] P02 | `make contracts` · 로더 검증 · 247행 대조 · `scripts/check-policy.sh`의 `sources.yaml` 정책 검사 |
| query_plan | `contracts/query_plan.schema.json`(D-022) · `09-retrieval-agent.md` 4절 | [1차] P06 | `make contracts` · 질의 처리 노드 단위 테스트 |
| clause_rules | `contracts/clause_rules.schema.json`(D-022) · `07-parse-ingest-kb.md` 4절 | [1차] P04 | `make contracts` · `clause_rules.yaml` 로더 검증 · `clause_key` 스냅샷 회귀 테스트 |
| ID 규칙 | `rqa_common.ids`(D-095) · `04-data-model.md` 7절 | [1차] P00 | 기준 벡터 `contracts/examples/ids.json` · `tests/unit` ID 왕복(`clause_ver_id` ↔ `clause_key` + `version_id`) 정상·오류 각 2개 이상 |
| S3 접두사·파일 이름 | `rqa_common` S3 키 빌더 · `04-data-model.md` 2절 | [1차] P00 | 키 빌더 테스트(받은 03 §1 경로와 같음) · S3 산출물 `parsed/…/{parser_version}/` |
| 레지스트리 키·인덱스 | `04-data-model.md` 3절 | [1차] P01(테이블) · P02(쓰기) | P02 키·트랜잭션 테스트(moto) · DynamoDB 합성 불변식 |
| Aurora 스키마·테이블·컬럼 | `db/migrations/*.sql` · `04-data-model.md` 4절 | [1차] P01 | 모든 `.sql`에 짝 `_rollback.sql` · 마이그레이션 적용·롤백을 PR CI `pg` 잡에서(D-050) · Aurora `rqa_test`는 배포 뒤 스모크만(사람) |
| DB 사용자 5개·시크릿 | `04-data-model.md` 5절 · `13-infra-security-ops.md` 5절 | [1차] P01 | `cdk synth` IAM 와일드카드·계정 가드 검사 |
| KB `.metadata.json` | `contracts/kb_metadata.schema.json`(D-022) · `04-data-model.md` 6절 · `07-parse-ingest-kb.md` 11.4절 | [1차] P05 | `make contracts` · 사이드카 예제 테스트 · KB 스모크(사람, H-32) |
| 도구 이름·인자·Gateway 타깃 | `tools/gateway_tools.json` · `05-contracts.md` 8절 | [1차] P06 | 도구 테스트 · 입력 스키마도 `make contracts`가 검사(D-027) |
| 오류 코드 8종 · `cannot_answer_reason` 5종 · SSE 이벤트 5종 | `05-contracts.md` 5~7절 | [1차] P00 · P06 | 인용 검증 테스트·SSE 테스트 · 고정(허용되는 변경 없음) |
| 웹 API 경로·요청·헤더 | FastAPI 라우터 · `05-contracts.md` 9절 | [1차] P07 | 라우터 테스트·`/api/openapi.json` · 직접 호출 403 · 401 |
| 인증 사슬 | `05-contracts.md` 9.3절 · `13-infra-security-ops.md` 7절 | [1차] P06 · P07 | 토큰 없는 호출 거부 · 401 뒤 갱신 1회 재시도 테스트 |
| 결과 CSV 18칸 | `05-contracts.md` 4절 | [1차] P03 | 헤더 18칸 순서·BOM·수식 주입 방어 테스트 · `ref_enfc`·`diff_vs_ref` 항상 빈 값 |
| 폴더 정본 트리 · `rqa_common` 모듈 | `03-architecture.md` 3·5절 | [1차] P00 | 폴더 목록이 3절 트리와 같음 · `import-linter` import 방향 검사(D-026) |
| 리소스 이름(스택 7개·`rqa-*`) | `03-architecture.md` 4.1절 · `13-infra-security-ops.md` 3절 | [1차] P01 | `aws_cdk.assertions` 불변식 · `cdk synth` |
| 그래프 간선 이름·idRule | `kg/ids.py` · `08-graph.md` 2·3절 | [1차] P05 | 빌더·idRule 테스트 · TBox 게이트 0건 |
| `.meta.json` 사이드카 | `contracts/raw_meta.schema.json`(D-022) · `06-collect-dates.md` 8.2절 | [1차] P02 | `make contracts` · P02 단위 테스트 |
| `kg/presence.json` | `kg/schema/presence.schema.json`(`schema_version` 문자열 `"1.0"`, D-027) · `05-contracts.md` 1절 · `08-graph.md` 11절 | [1차] P05 | 스키마 검사 · 게이트 테스트 · 생성 확인 |
| 모델 설정 키 `/rqa/models/*` | 값의 정본 `config/models.yaml`(SSM은 배포 때 그 값으로 만듦, D-100) · `09-retrieval-agent.md` 7절 · `13-infra-security-ops.md` 2절 | [1차] P01 · P06 | 코드에 모델 ID 문자열 0(grep) · SSM 값을 바꾸면 30초 안 반영(사람) |
| 값 목록(enum) 전부(`doc_status` · `row_status` · `date_basis` · `check_needed` · `result_code` · `trigger` 등) | `rqa_common.enums` · `04-data-model.md` 8절 · `05-contracts.md` 10.1절 16행 | [1차] P00 | `make contracts`의 enum 삭제 검사(첫 MINOR 올림 PR부터, D-027 · D-103) · 값 추가는 MINOR로 장부에(D-074) |
| 날짜 표현(정수 `YYYYMMDD` · 문자열 `YYYY-MM-DD` · 반열림 구간 · 센티널 3개 `99991231`·`10000101`·`VALID_FROM_TIMELESS = 0`) | `04-data-model.md` 9절 · `05-contracts.md` 1.1절 | [1차] P00 | 변환 왕복·센티널 단위 테스트(D-043 · D-080 · D-102) |
| 입력 CSV 11칸(`config/targets_public.csv`) | `06-collect-dates.md` · `05-contracts.md` 10.1절 18행 | [1차] P02 | 로더 테스트(머리 행 11칸) · `s1_sample.csv` 대조 |
| 역할 값 `user` · `reviewer` · `admin` · `dev`와 순위 | `05-contracts.md` 9절 · `13-infra-security-ops.md` | [1차] P07 | `require_role()` 단위 테스트(그룹 없으면 `user`) |

- 위 표 31행은 `05-contracts.md` 2절 목록(JSON 계약 9종)과 `contracts/`에 더한 스키마 5종(`sources`·`raw_meta`·`query_plan`·`clause_rules`·`kb_metadata`, D-022), 10.1절 19행을 겹치는 것끼리 묶고, `contracts/` 밖 계약 2개(`kg/schema/`에 스키마가 있는 `presence.json`·스키마 파일이 없는 모델 설정 키)를 더한 것이다. 골든셋 스키마는 계약이 아니라 `tests/golden/schema/`에 둔다.
- 2차 덧붙임(새 칸·새 값·새 도구)은 작업 PR마다 `05-contracts.md` 10.2절 장부에 한 줄을 더한다(`14-delivery-plan.md` 6절).
- 계약을 바꿔야 하면 코드를 쓰기 전에 멈추고 묻는다(`05-contracts.md` 11절, `AGENTS.md` 7절). `schema_version`은 `^1\.[0-9]+$` 패턴이고 읽는 쪽은 `1.x`를 모두 받는다(D-027).

## 4. 위험 목록

근거: `10-graphrag-review.md` 1·3절(큰 위험 3개와 심각도 높음 보강안) · `02-resolutions.md` 5절(1차 임시 예외) · `01-requirements.md` 7·8·9절 · 영역 문서의 "확인 필요" · `14-delivery-plan.md` 3.2·5·9·10.2절 · `13-infra-security-ops.md` 6절 · `15-test-strategy.md` 6·8절. 이 표가 위험 장부 `RISK-nn`의 원천이다(`00-conventions.md` 1절).

- RISK-01~RISK-28은 기준선 문서에 적힌 것을 모은 것이고, RISK-29~RISK-33은 재검토(D-019)에서 더한 진행·운영 위험이다. **가능성(높음·보통·낮음)은 받은 문서에 없는 이 문서의 판단**이다. 영향은 문서가 쓴 말을 줄였다.
- 상태 값: `해소(D-nnn · 작업)` = 결정으로 위험이 없어졌고 그 작업에서 만든다 · `완화(D-nnn)` = 결정으로 줄였지만 남는다 · `열림` = 완화 수단만 있고 배포·실측·사람 확인이 남았다 · `해당 없음(D-nnn)` = 전제가 없어져 생기지 않는 위험(행은 지우지 않는다). 번호는 다시 쓰지 않고, 새 위험은 다음 번호를 받는다.
- 이 세션은 AWS·라이브러리 동작을 확인하지 않았다. 아래 "완화"의 사실은 모두 받은 문서 기준이다.

| 번호 | 위험 | 영향 | 가능성 | 완화 | 작업 ID | 상태 | 출처 문서 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RISK-01 | 시점의 가장자리: 조항별 시행일 구간 구멍·폐지 문서·사이드카와 Aurora 불일치·`as_of` 개정 질문의 인용 삭제 | 인용은 통과하는데 시점만 틀린 답이 조용히 나감 | 보통 | GR-02·05(B안)·16·24·28 채택(1.4절) · 시점 픽스처 `tests/fixtures/kg_temporal/` · 폐지 판도 `final` + `valid_to = 폐지일`이라 폐지 전 시점 질의는 그 판으로 답함(GR-05 A안) | P05·P06·P08 | 완화(D-045 · D-056 · D-092 · D-099) | `10-graphrag-review.md` 1절 |
| RISK-02 | 시간이 지나며 낡는 그래프: 닫기가 2차·다시 잇기가 3차, 위치 번호형 키, 공통 WHERE의 구조적 0건 | 1차 핵심 유형인 개정 이력이 조용히 틀어짐 | 보통 | GR-01·03·04·09 채택(1.4절): P05에서 닫기, 다시 잇기는 Q09 · 픽스처 "v1·v3 뒤 v2 삽입"·"번호 밀림" | P05·Q09·Q10 | 완화(D-044 · D-048 · D-076 · D-080) | `10-graphrag-review.md` 1절 |
| RISK-03 | 정확 일치와 노드 사이의 빈틈: 기관 필터가 정답을 걸러냄·조항번호 조회가 LLM 조립에 기댐·조합이 발췌 600자만 봄·장애가 "근거 없음"으로 보임·거절 지표가 무딤 | 그럴듯한 오답과 거짓 거절 | 보통 | GR-14·15·23·25·34 채택(1.4절) | P06·P08 | 완화(D-030 · D-060 · D-062 · D-070) | `10-graphrag-review.md` 1절 |
| RISK-04 | 공개 리포에 비밀·계정 ID·실제 이름·비공개 데이터가 들어감 | 되돌릴 수 없는 노출 | 낮음 | `check-policy.sh`(픽스처 크기·형식 검사 포함)·gitleaks·`cdk.context.json` 등 커밋 금지 · 수집 원문은 S3에만 · 예시 계정 `111111111111`·`123456789012` · 파싱 골든 원문은 `license`를 확인한 출처만 짧은 발췌, 그 밖은 합성 글(D-101) | P00 · 상시 | 열림 | `01-requirements.md` 5절 NFR-SEC-01 · `13-infra-security-ops.md` 7.1절 |
| RISK-05 | 계약을 바꿔야 하는데 코드가 먼저 나감(breaking) | 2차·3차에서 다시 짬 · 점수 비교 불가 | 보통 | 계약은 덧붙이기만(NFR-EXT-01), 바꿀 일이면 멈추고 `DN`으로 · `make contracts` 하위 호환 검사 · `withdrawn` 값 규칙을 바꾸는 GR-05 A안은 사람 승인을 받아 `05-contracts.md` 장부에 "값 규칙 변경" 행으로 적음 | 전 작업 | 완화(D-027 · D-045 · D-099) | `05-contracts.md` 10.1·11절 · `14-delivery-plan.md` 10.2절 |
| RISK-06 | 받은 문서 기준 AWS·라이브러리 사실이 틀림(KB 숫자 필터 + HYBRID·사이드카 이름·Glue Python 버전·AgentCore·Gateway·Policy·Memory·Harness의 CDK 지원·서울 제공) | 설계 일부 재작업 | 높음 | 설정값으로 빼고 `TODO(확인 필요)`, 안 되면 도구 후처리·CLI·기능 제외 폴백. 5절 통합표와 H-31·H-32·H-34·H-42로 추적 | P05·P06·Q05·Q13·Q14 | 열림 | `02-resolutions.md` 확인 필요 · `01-requirements.md` 9.1절 |
| RISK-07 | 상시 비용·사용 비용 폭주(Aurora 저장소·KB·KMS 키·Secrets·CloudTrail 버킷, 채점·일괄 평가, 247건 전체 수집) | 월 예산 초과 | 보통 | Budgets 20·50·100 USD 알람(P01 머지 뒤 첫 배포 전, H-19) · 일과 뒤 `make pause`(쉬는 동안 월 4~8 USD 추정) · Scheduler 기본 꺼짐(H-43) · 50 USD 알림 때 채점 중단 · 요청 수 일일 상한(Q18) · 상시 비용 확인(H-41) | P01·Q04·Q18 | 완화(D-057 · D-093 · D-100) | `13-infra-security-ops.md` 6·10절 · `14-delivery-plan.md` 5절 |
| RISK-08 | Aurora 0 ACU 재개 지연이 첫 요청 지연·수집 마감 초과로 이어짐 | 60초 상한에 닿아 답 없이 끝남 | 보통 | 지수 백오프(`aurora.resume_retries: 5`)·"DB 깨우는 중" 안내 · GR-25(요청 시작 때 깨움·라우터 마감 35초) · 재개 시간은 사람이 재서 맞춤(H-33, 실험 X24를 흡수) | P06·P07·Q18 | 완화(D-062) | `01-requirements.md` NFR-PERF-03 · `10-graphrag-review.md` GR-25 |
| RISK-09 | 1차 임시 예외 중 Trail 버킷 SSE-S3·production 키 이동의 해소 작업이 없었음 | 2차 최종에서도 예외가 남음 | 낮음 | 2차 최종도 SSE-S3를 유지하고 키 이동은 `profile = prodlike`일 때만 한다. cdk-nag 예외에 사유 주석 | Q17 | 해소(D-086 · Q17) | `02-resolutions.md` 5절 · `13-infra-security-ops.md` 3.1·12절 |
| RISK-10 | 1차 임시 예외의 권한 폭: Runtime이 Aurora 시크릿 2개(`logwriter`·`readonly`)와 `bedrock:Retrieve`를 가짐 · 역할 판정이 `cognito:groups` 직접 확인 | 최소 권한 원칙의 한시적 예외 | 낮음 | Q13에서 도구를 Lambda 2개로 옮기고 Runtime 권한을 뺌(존재표 읽기 권한도 Q13 뒤 뺌, D-079) · Pre-token Lambda + Cedar | Q13·Q15 | 열림 | `02-resolutions.md` 5절 · `13-infra-security-ops.md` 5.3절 |
| RISK-11 | 표본 50행 중 22행이 자동 수집 밖(허브 16 · 브라우저 4 · 수동 2)이고 MFDS·ICH 층은 전부 수동 대상 | 1차 수집 자동화율이 낮고 S1의 8개 층·r@5 분모가 손으로 받은 파일 수에 달림 | 보통 | 1차는 `BLOCKED`로 두되 직접 문서 주소가 있으면 `http`로 자동 수집, 나머지는 `manual_put.py`(H-27) · S1은 "자동 대상 성공 수 + 손 파일로 8개 층", 수집 자동화율 기록 · 허브 매칭은 Q02, 브라우저는 Q03 | P02 | 완화(D-029 · D-094) | `01-requirements.md` 7절 · `06-collect-dates.md` 2.2절 |
| RISK-12 | 골든셋이 작고 어긋남: 날짜 골든 19건(요구 20) · `verified=draft` 2건 · 20문항 r@5 신뢰구간 ±0.2 · 정답 문서가 적재되지 않으면 분모가 줄어듦 | 점수를 실제보다 좋게 읽거나 비교 불가 | 높음 | 골든 정답 문서 24행을 수집 입력에 더함(첫 실행 64행) · 점수는 `check_gold` 통과 문항만 · r@5는 분모 수를 함께 적고 10 미만이면 참고값 · draft 2건·문항 보완은 사람(H-13 · H-36) | P02·P08 | 완화(D-031 · D-094) | `12-eval.md` 3.5·3.7절 · `01-requirements.md` 7절 |
| RISK-13 | 게이트 지표가 무뎌 한 번도 거절하지 않아도 통과 · 게이트 기준값이 근거 없는 시작값 | 거짓 거절·과신 답이 릴리즈를 통과 | 보통 | GR-34(거절 재현율·거짓 거절률 분리) · "항상 답하는" 가짜 에이전트가 게이트에서 실패 · 게이트는 시작값 `eval.gate.*` | P08·Q16·Q17 | 완화(D-070 · D-087) | `10-graphrag-review.md` GR-34 · `12-eval.md` 9.3절 |
| RISK-14 | 외부 사이트 차단·이용 조건 미확인(식약처 검색 화면·기타 4곳 AU·PH·MX·SA 차단 여부·출처별 `license`) | 수집 불가·이용 조건 위반 | 보통 | robots Disallow는 예외 없이 `BLOCKED` · 이용 조건 미확인 원문은 S3에만(H-28) · `tests/live`는 수동(H-29) | P02·Q02 | 열림 | `06-collect-dates.md` 확인 필요 · `01-requirements.md` NFR-POL-01 |
| RISK-15 | 가짜 개정(해시가 매번 바뀌는 화면)·조용한 정정 오탐으로 가짜 새 판이 생김 | 판 사슬·유효 구간 오염 | 보통 | 해시 정규화·Q02 규칙 전부(20%·`.r2`·과거 해시 복귀) · 표본 재실행 시 가짜 새 판 0 | P02·Q02 | 열림 | `06-collect-dates.md` 7·14.2절 |
| RISK-16 | 같은 날짜·다른 본문(`.r2`)의 승인 경로가 Q15(검토함) 전까지 없음 | 새 판이 반영되지 않거나 검토 없이 반영됨 | 보통 | Q02는 `same_label_policy`를 둘 다 구현하고 기본은 `auto_r2`, Q15 PR에서 `review`로 바꿈 · 보류본은 S3 `review/` | Q02·Q15 | 해소(D-072 · D-073 · Q02) | `02-resolutions.md` 9절 · `06-collect-dates.md` 14.2절 |
| RISK-17 | 파싱 품질: HWP·HWPX·스캔 PDF·표 · 조항 수 급감 · `kordoc`가 Node 24.22.2에서 안 돌 수 있음 | 조항 누락·오분할이 인용 정확도에 번짐 | 보통 | coverage·`report.json`·검토 항목 · 조항 수 급감 판은 1차에 싣지 않고 `held[]`에 적음 · parse-ci와 대체 경로(Q07) · `kordoc`이 안 돌면 멈추고 묻는다(H-31) | P04·Q06·Q07 | 완화(D-040 · D-041) | `07-parse-ingest-kb.md` 확인 필요 · `03-architecture.md` 확인 필요 |
| RISK-18 | 답변·원문·조항 속 지시문·HTML(주입)과 SPA 토큰 보관(XSS가 곧 토큰 탈취) | 답 내용·세션 탈취 | 보통 | 마크다운 HTML 끔·`dangerouslySetInnerHTML` 금지·CSP·구분자 무해화(GR-31)·결정적 주입 테스트 1차 · 토큰은 `sessionStorage`·짧은 수명 · promptfoo 20~30개(Q16) | P06·P07·Q16 | 완화(D-062 · D-064) | `11-web.md` 8절 · `10-graphrag-review.md` GR-31 |
| RISK-19 | 병렬 작업의 파일 충돌(`infra/cdk/app.py`·`contracts/`·`db/migrations/`·`config/sources.yaml`) | 머지 충돌·계약 어긋남 | 보통 | 기본은 직렬. 병렬은 다른 폴더만(P02 → (P03 ∥ P04), P07 ∥ P08) · 먼저 머지된 쪽 위에 `merge origin/develop` | P02~P08·Q | 완화(D-102 · D-106) | `14-delivery-plan.md` 3.2절 |
| RISK-20 | 가짜 어댑터가 틀려 단위 테스트가 초록인데 실제와 다름 | 실제 연결(S1~S9)에서 늦게 드러남 | 보통 | 가짜 어댑터도 같은 계약 테스트 묶음을 통과 · 머지한 작업의 단계 S를 다음 배포일에 확인 · 사람 확인 결과가 어긋나면 가짜를 고쳐 단위 테스트로 남김 | P00·P01~P09 | 완화(D-027 · D-037 · D-102) | `15-test-strategy.md` 6·8절 · `14-delivery-plan.md` 5.1절 |
| RISK-21 | 그래프·검색 SQL 테스트를 돌릴 곳이 없었음(CI·클라우드 세션 모두 Aurora 불가) | 그래프 SQL 검증 공백 | 낮음 | PR CI의 PostgreSQL(pgvector) 서비스 컨테이너(마커 `pg`) · Aurora와의 차이는 배포 뒤 `rqa_test` 스모크(5절) | P01·P05·P06·Q10 | 해소(D-050 · P01) | `15-test-strategy.md` 6.3절 |
| RISK-22 | 모델 설정 값 오류·프롬프트 버전·평가 기준선이 스택 삭제로 끊김 | 잘못된 모델이 그대로 쓰임 · 점수 비교 불가 | 낮음 | 프롬프트 정본은 Git·평가 기준선은 `eval/baselines/`·모델 ID 정본은 `config/models.yaml`(SSM은 배포 때 만듦)·SSM 값은 허용 목록과 대조(GR-38) · 코드에 모델 ID 문자열 금지 | P06·P08·R14 | 완화(D-060 · D-100) | `10-graphrag-review.md` GR-38 |
| RISK-23 | `date_rules` 승인 지연·오류로 `collection_only`·`pattern_missing`이 늘어 날짜 정확도가 떨어짐 | 결과 CSV의 날짜 칸이 빔 | 보통 | Claude 초안 `approved: false`, 사람이 PR로 승인(H-30), API 필드는 승인 없이 | P03 | 열림 | `01-requirements.md` 8절 · `06-collect-dates.md` 10.4절 |
| RISK-24 | 프리뷰·3차 서비스의 서울 미제공·요금·한국어 품질·라이선스 | 실험·3차 일부 보류 | 보통 | 공식 페이지를 다시 보고, 서울에 없으면 도쿄에서 실험만(H-51) | R01~R19·X | 열림 | `14-delivery-plan.md` 11절 · `01-requirements.md` 4.11절 |
| RISK-25 | Gateway·Policy·Memory·Harness가 CDK로 배포되지 않음(받은 판단 C8) | 2차 일부 기능 제외 | 보통 | 한 번 배포해 보고 안 되면 제외(CLI·Pre-token Lambda 대체, H-42) | Q05·Q13·Q14 | 열림 | `01-requirements.md` 9.1절 · `13-infra-security-ops.md` 확인 필요 |
| RISK-26 | 에이전트가 AWS를 호출·배포하지 못해 실제 동작이 늦게 확인됨 | 결함이 뒤 작업까지 쌓인 뒤 드러남 | 보통 | 머지한 작업의 단계 S를 다음 배포일에 확인(P09는 전체 재확인) · 배포일 묶음 P03 뒤·P05 뒤·P08 뒤 | P01~P09 | 완화(D-037 · D-102) | `14-delivery-plan.md` 5절 · `AGENTS.md` 7절 |
| RISK-27 | 구현 방식 선택(직접 구현 그래프·규칙 구조 그래프·라우터 에이전트)이 규모·질문 유형 가정에 기댐 | 가정이 깨지면 재설계 | 낮음 | 유지(GR-13)하고 다시 볼 조건을 숫자로 둠(골든셋 20% 이상 가변 길이 경로·요약형 질문 등). 조건을 넘으면 실험 X29·X21 | Q10·Q16 | 완화(D-092) | `10-graphrag-review.md` 6절 |
| RISK-28 | 시작값(0.8·0.5·70%·19/20·20%·문턱값·게이트 기준)을 근거 없이 굳힘 | 점수·알람 기준이 부정확 | 보통 | 전부 `config/thresholds.yaml`의 시작값으로 두고 실측 뒤 바꾸며 값과 이유를 `docs/worklog.md`에 | P06·P08·Q01·Q16 | 열림 | `01-requirements.md` 5절·확인 필요 |
| RISK-29 | AI-DLC scope 오선택: `infra`는 코드 단계 없이 배포 단계만 돈다 · `express`는 설계 단계가 없다 · 시작 문구의 낱말로 계획 제안이 기울 수 있다(추정) | 코드가 안 생기거나 에이전트가 못 하는 배포 단계에서 멈춤 · 설계 없이 구현 | 보통 | 시작 문구에 `/aidlc --scope {이름}` · 작업별 추천 표와 쓰지 않는 scope 목록 · 선택·승인은 사람(H-16 · H-17) | 전 작업 | 해당 없음(D-105, a에서 AI-DLC를 뺌) | 옛 `14-delivery-plan.md` 9절(D-097) |
| RISK-30 | 전체 삭제(`make down-all`) 때 수집 원문·레지스트리·Aurora·KB가 지워져 다음 배포일에 재수집·재파싱·재임베딩 | 시간·모델 비용·규제 사이트 부담 · 판 이력과 평가 비교가 끊김 | 보통 | 일과 뒤 기본은 `make pause`(스택 전부 남김), `make down-all`은 반출 뒤 오래 안 쓸 때만 · 최소 반출·복원을 P05 뒤로 당김(전체형은 Q18) · 상시 비용 확인(H-41) | P05·P09·Q18 | 완화(D-093 · D-100) | `13-infra-security-ops.md` 6.2~6.7절 · `14-delivery-plan.md` 5.1절 |
| RISK-31 | 1인 승인 피로: 한 사람이 작업 48개의 계획·구현 지시·PR·머지 지시를 모두 맡음 | 읽지 않고 승인하거나 진행이 멈춤. 사람 승인 장치가 형식만 남음 | 높음 | 작업마다 승인은 계획·구현 지시 두 곳(D-106) · 계획 칸 고정(`14-delivery-plan.md` 9.2절) · 기준선이 답한 것은 다시 묻지 않음 · 보고 4칸 · 머지 전 diff 전체를 한 번 읽음(H-17). 에이전트는 대신 승인하지 않는다 | 전 작업 | 완화(D-106) | `14-delivery-plan.md` 1·9절 · `AGENTS.md` 3·6절 |
| RISK-32 | `aidlc/spaces/default/intents/intents.json` 충돌: intent마다 행이 더해지는 커밋 파일(형식은 확인 필요) | 머지 충돌 · intent 기록 누락 | 낮음 | 기본은 직렬 · 병렬 때 "같이 고치지 않는 파일"에 넣음 · 충돌하면 두 행을 모두 남김 | 병렬로 도는 작업 | 해당 없음(D-105, a에서 AI-DLC를 뺌) | 옛 `14-delivery-plan.md` 3.2절 |
| RISK-33 | 사용 한도: Claude Code 사용량 한도에 닿아 작업이 중간에 멈춤(추정. 옛 `/aidlc` 게이트 멈춤 부분은 해당 없음, D-105, a에서 AI-DLC를 뺌) · Bedrock·Lambda·Textract 서비스 한도에 닿아 평가·적재 실행이 실패 | 작업 재개 비용 · 실행 실패·재실행 비용 | 보통 | 작업 브랜치에 자주 커밋하고 계획(9.2절)에서 이어 감 · 같은 원인의 수정이 3회 실패하면 멈춤 · 서비스 한도는 첫 배포 전 확인(H-21) · 평가는 호출 수를 본 뒤 실행(H-37) | 전 작업·P08·Q06 | 열림 | `14-delivery-plan.md` 10.2절 · `13-infra-security-ops.md` 13절 |

## 5. 확인 필요 통합표

근거: 기준선 문서 01~15의 "확인 필요" 표. 작업 ID 순(P00 → P09 → Q → R)으로 묶고 같은 내용은 합쳤다(출처 문서는 대표만 적는다). 배포·설치해 봐야 아는 사실만 남겼다(결정 성격의 행은 `D-nnn`으로 정해졌다, 6.1절). 이 세션에서 직접 확인한 AWS·라이브러리 사실은 없다(받은 문서 기준). 사람이 손으로 확인하는 행은 끝에 `H-nn`을 붙였다.

| 무엇 | 언제 | 어떻게 | 출처 문서 |
| --- | --- | --- | --- |
| 여러 줄 설명을 `--scope` 뒤에 붙인 시작 문구가 그대로 통하는지 · 조건부 설계 단계가 얼마나 도는지 | P00 | 해당 없음(D-105, a에서 AI-DLC를 뺌) | 옛 `14-delivery-plan.md` |
| uv 작업 공간의 `requires-python` 교집합 동작 · `ruff`의 `per-file-target-version`·`keep-runtime-typing` 키 · `pydantic` v2 최신판의 Python 3.9 지원 | P00 | 설치한 버전에서 `make lint`·`make test-py39`. 안 되면 `common/constraints-glue.txt`에서 지원 판으로 고정 | `03-architecture.md` |
| `aws-cdk-lib`(jsii)가 Node 24.22.2에서 경고 없이 도는지 · cdk-nag 규칙 묶음·예외 목록 | P01 | `make synth` 결과 | `03-architecture.md` · `13-infra-security-ops.md` |
| Data API 결과 크기 한도 · 여러 문장을 한 호출로 받는지 · `bedrock_integration` 컬럼 이름·KB 필드 매핑 속성 이름 | P01 · P05 | 문서 확인 → 나눠 읽기(`query_paged`) · 배포 때 마이그레이션 로그 · AWS 문서와 대조(H-32) | `03-architecture.md` · `04-data-model.md` |
| Aurora 16 계열 고정 마이너가 서울에서 0 ACU 자동 일시정지·Data API·pgvector HNSW를 지원하는지 | P01 배포(S0) | 콘솔·배포 1회. 안 되면 `aurora_engine_version`만 바꿈(H-33) | `13-infra-security-ops.md` |
| 플랜에서 글로벌 추론 프로파일(Claude 5.5) 호출·프로파일 ID·서울 단가(받은 판단 C1·C9) · Identity Center를 켤 때 플랜이 바뀌는지 · Lambda·Bedrock·Textract 한도(Q06 전 다시) | 첫 배포 전 · P06 배포 전 | 서울 콘솔·`converse` ping·Service Quotas 화면(사람) → `config/models.yaml`(H-19 · H-21) | `02-resolutions.md` · `13-infra-security-ops.md` |
| 받은 문서의 제안값(Aurora 추가 컬럼·GSI2·CDK context 키·SF 상태 정의)이 배포에서 그대로 되는지 | 해당 영역 작업 | 배포에서 고쳐지면 같은 PR에서 기준선을 고침 | `02-resolutions.md` |
| `site_code` ↔ 출처 매핑이 실제 247행과 맞는지 · 출처별 `license` | P02 | `sources.yaml` 로더 테스트·`s1_sample.csv` 대조 · 이용 조건 확인 전에는 원문을 S3에만 둠(H-28) | `06-collect-dates.md` |
| 법령 API 응답 필드(시행일자·공포일자·공포번호·제개정구분·폐지일자·제·개정 이유)·과거 부칙 꼴·직전 연혁판을 받을 수 있는지 · EMA 화면 날짜 칸 · FDA Docket 선택자(받은 판단 C5) | P02 · P03 · P04 | 사람이 `tests/live`로 1건 수집해 응답 픽스처. 연혁판이 안 되면 `backfill.versions`에 과거판 주소(H-29) | `01-requirements.md` · `06-collect-dates.md` |
| 식약처 게시판 검색 화면 구조 · 기타 4곳(AU·PH·MX·SA) 차단 여부 · ICH Q1A~Q1E 통합 여부 | P02 배포 뒤 | 사람이 수동 확인 → `docs/worklog.md`(H-29) | `06-collect-dates.md` |
| `TransactionCanceledException`의 항목별 취소 사유 순서 · SF가 같은 실행 이름·같은 입력을 다시 받을 때의 동작 · 같은 호스트 요청 간격의 컨테이너 간 공유 | P02 | mock 테스트로 고정하고 배포 뒤 1회 대조 · 표본 실행 로그에서 간격 위반 여부 | `04-data-model.md` · `06-collect-dates.md` |
| `moto`가 DynamoDB 트랜잭션·GSI·Step Functions 정의 검사를 어디까지 흉내 내는지 · ASL 정의를 AWS 없이 검증할 수 있는 범위 | P02 · P05 | 단위 테스트로 직접 확인, 모자라면 메모리 가짜 · `cdk synth` + 정의 JSON 구조 테스트(실행 검증은 배포 뒤) | `15-test-strategy.md` · `07-parse-ingest-kb.md` |
| Reverse Engineering 산출물(codekb) 재사용 선택이 뜨는지 · `intents.json`의 파일 형식과 두 브랜치 병합 때 충돌 모양 | — | 해당 없음(D-105, a에서 AI-DLC를 뺌) | 옛 `14-delivery-plan.md` |
| 기관별 규칙표의 실제 화면 날짜 칸 | P03 이후 `date_rules` 초안 | 화면을 보고 초안(`approved: false`) → 결과 CSV 대조 → PR에서 승인(H-30) | `06-collect-dates.md` |
| `kordoc` 버전·HWPX·PDF 품질·Node 24.22.2 동작·ARM64 빌드 시간(받은 판단 C4) · Lambda 메모리 3,008MB·900초·`/tmp` 4GB(시작값) · `allowScripts`가 필요한 Node 의존성 | P04 머지 뒤(S3) | 사람이 WSL에서 `docker buildx` + RIE 스모크 1건씩 · 표본 실행 실측(H-31). 20분 넘으면 arm64 러너, `kordoc`이 안 돌면 멈추고 묻는다 | `07-parse-ingest-kb.md` · `13-infra-security-ops.md` |
| 표본에 같은 문서 개정 전후 판 쌍이 있는지 · `numbered` 개정 쌍 수·인용 단위 분포·조항 길이 p95 | P04 · P05 배포 뒤 | 레지스트리·`report.json` 집계. 쌍이 없으면 `SUPERSEDES`가 0이라 픽스처 문서로 증거를 대신하고 `HANDOFF.md`에 올림 | `08-graph.md` · `14-delivery-plan.md` |
| KB 숫자 필터 + HYBRID 동시 동작(받은 판단 C2) · 사이드카 이름 `X.txt.metadata.json` · 키의 `#`·`@`·`+`·한글 · 메타데이터 null 값·크기 한도 · 사이드카만 바뀐 파일의 재임베딩 · KB 키워드 질의 꼴·HYBRID 점수 범위 | P05 첫 적재(S4) | `Retrieve` 1회와 수집 통계(사람, H-32). 필터가 안 되면 도구 후처리 + 후보 60. 파일 이름이 안 되면 계약 변경이라 멈추고 묻는다 | `04-data-model.md` · `07-parse-ingest-kb.md` |
| Glue Python Shell의 Python 버전(받은 판단 C3) · 1 DPU·Data API 묶음 크기 200(시작값)·요청 크기 한도 · Glue zip 안 데이터 파일 읽기 | P05 배포 | Glue 문서·작업 실행 로그. 3.11 이상이면 `03-architecture.md` 2.5절 규칙대로 올림. 파일 읽기가 안 되면 `--extra-files` | `03-architecture.md` · `07-parse-ingest-kb.md` |
| KB L1 리소스 이름·필드 매핑 속성 · `AuroraDdl` → KB 순서 · `data_deletion_policy = RETAIN`으로 스택 삭제가 깨끗한지 · 실제 임베딩 토큰 대 추정 토큰 비율 · 조각 상한 1,500토큰 대 800 | P05 배포 · 첫 `make down-all` · P08 뒤 | 배포·삭제 1회(안 되면 KB만 콘솔로 만들고 ID를 context로) · 스모크에서 표본 측정 · 같은 골든셋으로 비교(H-32 · H-41) | `13-infra-security-ops.md` · `07-parse-ingest-kb.md` |
| 0 ACU 재개 시간·오류 이름과 일시정지 중 `Retrieve`의 실패 방식 | P05 뒤 아무 배포일 · P06 | 사람이 3회 측정(H-33, 실험 X24를 흡수). 30초를 넘으면 쓰는 날만 `aurora_min_acu` 0.5 | `09-retrieval-agent.md` · `13-infra-security-ops.md` |
| CI의 PostgreSQL(pgvector)과 Aurora PostgreSQL의 차이(재귀 항의 배열 순환 방지·`props @>`의 GIN 사용·Data API 타입 변환) | P05·P06 배포 뒤 | Aurora `rqa_test`에서 같은 SQL 1회 + 실행 계획 1회 | `08-graph.md` · `15-test-strategy.md` |
| Bedrock의 5.5 계열이 sampling 파라미터·강제 `tool_choice`를 거절하는지 · 구조화 출력과 `effort`를 Strands `BedrockModel`로 넘기는 방법 · botocore 재시도·읽기 제한 시간 · Data API 문장 제한 시간·배열 파라미터 | P06 · Q11 | 설치한 SDK 문서로 확인하고 어댑터 한 곳에서 흡수 + 가짜 어댑터 테스트. 배열이 안 되면 `string_to_array` | `09-retrieval-agent.md` · `10-graphrag-review.md` |
| `strands-agents`·AgentCore SDK·`mcp` 버전 고정(MCP SDK 2.x의 `MCPServer`, 받은 판단 C6) · Strands hook에서 재시도 포함 호출 세기·병렬 도구 호출 | P06 · Q13 | 설치 시점 릴리스 문서 → `uv.lock` · 작은 시험 코드 | `03-architecture.md` · `09-retrieval-agent.md` |
| AgentCore L2 alpha 패키지 이름·Runtime 속성(JWT 인바운드·`Authorization` 헤더 허용·유휴 900초)·호출 URL·헤더 이름·`StopRuntimeSession`의 Bearer 호출 · 스트림이 끝난 뒤 `query_log` INSERT가 끝까지 도는지 | P06(synth) · 배포 뒤 | 배포 때 문서 확인, 막히면 그 부분만 AgentCore CLI(H-34) · 질문 5개 뒤 행 수 확인(안 되면 끝 이벤트 직전에 동기로 씀) | `03-architecture.md` · `09-retrieval-agent.md` · `13-infra-security-ops.md` |
| OAC + Function URL의 POST·SSE 왕복(`x-amz-content-sha256`·리소스 정책 2개·ping) · `AllViewerExceptHostHeader` 필요 여부 · 첫 `stage` 버퍼링 · 요청 헤더 `X-Auth-Token` · LWA 설정 값(`AWS_LWA_INVOKE_MODE`) · `CognitoCallback`이 전체 속성을 보존하는지 | P07 배포(S0·S8) | 사람이 배포 뒤 `curl`·로그인 1회: 403 없이 SSE, 첫 바이트 1초 안, `meta`·첫 `stage` 5초 안. 콜백이 안 되면 `web_origin` 폴백(H-35) | `11-web.md` · `13-infra-security-ops.md` |
| Amplify Auth 등 SPA 라이브러리 버전이 Node 24.22.2에서 설치·빌드되는지 | P07 | `npm ci` + 빌드, `allowScripts` 항목은 사람이 확인 뒤 승인 | `11-web.md` · `03-architecture.md` |
| 채점 모델(Opus 5.5)·Titan·Haiku 접근과 SSM `/rqa/models/grader` 값 · `--target local`이 개발자 자격 증명으로 KB·Data API를 부를 수 있는지 · 머리글·문서 이력 표가 조항으로 파싱되는지 | P08 실행 전 | 배포 뒤 SSM 값·모델 접근 확인(H-21) · 1문항 실행(H-37) · 골든 문서의 `parsed/` 확인(H-36) | `12-eval.md` |
| 쉬는 동안(`make pause`) 상시 비용 실제 금액(월 4~8 USD 추정) · Secrets가 스택 삭제 때 즉시 지워지는지 · 삭제 예약 KMS 키가 태그 조회에 남는지 · 전체 삭제 → 재배포 → 복원 시간 | 첫 `make pause`·`down-all` 다음 날 · P09 | Cost Explorer(데이터는 하루 뒤부터)·`make leftovers`(H-40 · H-41) | `01-requirements.md` · `13-infra-security-ops.md` |
| Playwright Lambda 컨테이너·한글 폰트·메모리 2GB → 4GB | Q03 | `cdk synth`와 사람의 배포 확인(H-42) | `06-collect-dates.md` |
| Harness `invokeHarness`·`CfnHarness` 1회 배포(받은 판단 C8) | Q05 | 한 번 배포해 보고 안 되면 제외(H-42) | `06-collect-dates.md` · `13-infra-security-ops.md` |
| 실제 수(판 수가 20을 넘는 문서·`Agency`·`Topic`의 `degree_max`·줄어듦 10%) · 법령 API의 폐지·대체 필드 이름 · 표본의 인용 단위 분포 · kg-propose의 서울 배치 추론 지원·단가 · `REFERENCES`·`ABOUT`(샘플 범위) 표본 대조 | Q10 | 존재표와 SQL 집계 · 응답 1건(없으면 `sources.yaml`의 `replaces`만) · 콘솔·요금 페이지(H-21) · 사람이 원문과 대조(H-45) | `08-graph.md` |
| 도쿄 Rerank 모델 접근·문맥 4,096토큰·타임아웃 2초 · Strands Graph의 코드 노드·순환·stage 스트림 지원 | Q11 · Q12 | 리랭크 앞뒤 r@5·`rerank_fallback` 비율(H-21) · Graph가 안 되면 `agent/flow.py` 진행기를 유지하고 노드 함수만 재사용 | `09-retrieval-agent.md` |
| Cedar 문법·`cognito:groups` 직접 비교·Gateway·Policy CDK 지원·Gateway 도구 이름 구분자 `___`·호출자 claim 전달·Pre-token 트리거·MCP 서버 클래스 · 도구 Lambda·Runtime의 존재표 읽기 지연과 TTL 300초 | Q13 | 정책 엔진 검증·`cdk synth` 1회·허용/거부 시험(배포 뒤 사람, H-42) · 배포 뒤 로그 | `09-retrieval-agent.md` · `13-infra-security-ops.md` · `08-graph.md` |
| Guardrails Standard tier·프로파일 `apac.guardrail.v1:0`·근거 일치의 입력 길이 한도와 점수 반환 · Memory 장기 추출 지연·끄는 단위·과금 | Q14 | 골든셋 정상 질문 차단 0으로 보정 · 문서 확인 + 기록만 모드(H-42) | `09-retrieval-agent.md` · `10-graphrag-review.md` |
| promptfoo 설정 형식·`rqa_test` 전용 KB 소스 구성 | Q16 | 형식은 단위 테스트, 실행은 사람(H-47) | `12-eval.md` |
| M2M 토큰 경로 `rqa/ci-cognito`로 Runtime 호출·M2M 클라이언트 요금 · 계정에 GitHub OIDC 공급자가 이미 있는지·승인 환경·마스킹 동작 · `profile = prodlike`의 removal 정책·`deletion_protection`·`down-all` 거부 | Q17 | `--target runtime` 1회(H-49) · 콘솔·`cd.yml` 1회(H-48) · `cdk synth` 결과 | `12-eval.md` · `13-infra-security-ops.md` |
| 서울 제공·요금·한국어 품질·라이선스(프리뷰 기능·AgentCore Evaluations·S3 Tables·Strands Evals·실험 도구) | 각 R·X 시작 전 | 공식 페이지를 다시 본다(받은 14는 2026-12-03·04 조사 기준). 서울에 없으면 도쿄에서 실험만(H-51) | `01-requirements.md` · `14-delivery-plan.md` |
| 관리형 대안의 사실(Neptune 최소 과금·Bedrock KB GraphRAG 서울 제공·Aurora Apache AGE·`pg_bigm`·`pg_trgm` 지원) · 전문가가 근거로 든 받은 원문의 결정 기록 | `10-graphrag-review.md` 6.1절 조건을 넘을 때 · 해당 작업 설계 단계 | 공식 문서 · `inputs/reference/`(이 세션은 읽지 않았음) | `10-graphrag-review.md` |
| 시작값 수치(문턱값 전부·`size.drop_ratio` 0.5·차단 20%·0.8·0.5·70%·19/20·20%·`revision_chain` 깊이 20·τ·게이트 기준 등) | 해당 측정 작업 | 실측 뒤 `config/thresholds.yaml`을 고치고 값과 이유를 `docs/worklog.md`에 | `01-requirements.md` · 영역 문서 |

## 6. 결정 통합 (D · DN)

근거: `agent-docs/DECISIONS.md` 2·3절 · `DECISIONS-NEEDED.md` 1절 · `00-conventions.md` 1·4절. 기준선 문서마다 있던 미정 항목은 D-019로 한 번에 정해졌다. 이 절은 색인이고, 결정 본문과 "정본 문서"는 `agent-docs/DECISIONS.md` 3절이다.

### 6.1 정해진 것 (D-번호 범위별)

- 정해진 값은 다시 묻지 않는다. 다르게 하려면 새 `D-nnn`을 받고 같은 PR에서 정본 문서와 이 문서의 해당 행을 고친다.
- 옛 번호(문서별 질문 번호 · 옛 DN 번호)와의 대응은 `agent-docs/DECISIONS.md` 3절 "옛 ID" 칸과 `00-conventions.md` 4절에 있다. 이 문서는 옛 번호를 쓰지 않는다.

| D 범위 | 처음 쓰이는 작업 | 무엇(요약) | 이 문서에서 걸리는 곳 |
| --- | --- | --- | --- |
| D-019~D-021 | 전체 | 일괄 확정 방침 · ID·이름·순서 규칙 · 기술 스택 확정 | 전체 표기 · 8절 |
| D-022~D-027 | P00 | `contracts/` 스키마 5종 · 권한 초안 위치 · 운영 기록 · `make`·마커·CI 잡 · 검사 4종 · 계약 하위 호환 | 3절 · NFR-EXT-01 · NFR-TEST-01 · RISK-05 · RISK-20 |
| D-028~D-037 | P02 | User-Agent · 1차는 허브 로직 없음 · `issuer`·관할 묶음 · 입력 64행 · `fetch_route` · `sample_s1.py` · `kind` · `LATEST` · 변경 골든 픽스처 · 머지 뒤 단계 S 확인 | F1-01 · F1-06 · F1-08 · RISK-11 · RISK-12 · RISK-26 |
| D-038 | P03 | `check_needed` 한 값과 우선순위 | F2-03 |
| D-039~D-041 | P04 | `parser_version` 문법 · 조항 수 급감 판은 싣지 않음 · Node 24.22.2 | F3-06 · F3-24 · RISK-17 |
| D-042~D-050 | P05 | 무효화는 Q09 · `valid_from` 센티널 · GR-01·03·05(B안) · 1차 TBox 최소 검사 · `presence.json`의 `run_id` · `force_reprocess` · SQL 테스트는 CI `pg` | F4-06 · F5-02 · NFR-TIME-02 · RISK-01 · RISK-02 · RISK-21 |
| D-051~D-062 | P06(D-053은 Q12) | S7 유형 3종 · 필터 완화는 Q11 · `review` 쓰기 권한 · SSE 오류 `detail` · `valid_to` 표기 · `as_of_source` · 조합 모델 · 1차 `abort` · `kb = compare` · 코드 조회 채널·허용 목록 · `sub_questions[].as_of` · 에이전트 안쪽 보강 | F6-02 · F7-02~F7-05 · RISK-03 · RISK-08 · RISK-18 · RISK-22 |
| D-063~D-066 | P07(D-066은 Q15) | `?ver=`만 · 토큰 `sessionStorage` · `/stop` 소유 확인 · 관리 화면 모델은 보기만 | F8-04 · NFR-SEC-04 · RISK-18 |
| D-067~D-070 | P08 | 골든셋 커밋 범위 · JSONL 형식 · v0.1 유형 대응 · 골든 선택 칸·거절 지표 분리 | F9-01~F9-03 · RISK-12 · RISK-13 |
| D-071~D-075 | Q01 · Q02 · Q06 | 2차 순서 · `same_label_policy` · S3 `review/` 접두사 · enum 값 추가는 MINOR · 사이드카 2차 칸 | F1-22 · F3-22 · RISK-16 |
| D-076~D-084 | Q09~Q14 | 다시 잇기·줄어듦 가드 · `ABOUT` 승계 · "틀림" 간선 닫기 · 존재표 읽기 · 시점 없는 노드 · `draft` 간선 · 중복 접기 · Q12 → Q13 · Memory 저장 범위 | F4-24 · F5-21~F5-23 · F7-21~F7-23 · RISK-02 · RISK-10 |
| D-085~D-091 | Q15~Q19 · R | 2차 화면 8개 · Trail 버킷 · CI 게이트 시작값 · 워크플로 수동 실행 · 반출본 만료 · 화면 승인 범위 · 새 작업 R19 | F8-21 · F0-22 · F2-22 · R19 · RISK-09 · RISK-13 |
| D-092 | 각 작업 | 보강안 GR 판정(채택·유지·실험) | 1.4절 · RISK-27 |
| D-093~D-098 | P01부터 | 배포 수명 · 1차 수용 기준 보정 · 계약·데이터 세부 · 에이전트·웹 세부 · AI-DLC 진행(D-106으로 대체) · 실험·3차 로드맵 | F1-02 · F2-03 · F4-07 · NFR-COST-01 · RISK-07 · RISK-29~RISK-32 |
| D-099 | P05 | 폐지 판도 `final` + `valid_to = 폐지일`(옛 DN-14) | GR-05 · NFR-TIME-01 · RISK-01 · RISK-05 |
| D-100 | P01부터 | 일과 뒤 기본 `make pause` · Cognito User Pool은 `RqaData` · 모델 ID 정본 `config/models.yaml`(옛 DN-71) | F0-01 · NFR-COST-01 · RISK-07 · RISK-22 · RISK-30 |
| D-101 | Q07 | 파싱 골든 원문 범위(옛 DN-72) | F3-23 · RISK-04 |
| D-102 | 전체 | 정합성 보정(재검토 2): P04 의존 P02 · Q18 += Q12 · R01 += Q10 · 단계 S는 다음 배포일에 · 계약은 04 정본 · 오류 코드 표는 05 정본 · CI 게이트는 커밋한 기준선 대비 | F1-09 · F9-02 · NFR-POL-01 · R01 · 2절 · 3절 · RISK-19 · RISK-20 · RISK-26 |
| D-103 | Q04~Q18 · R | 과도 정리(재검토 2): 권한 경계 묶음 없음 · 알람 3종 · Wilson 구간 · `app.feedback` 없음 · `ABOUT` 샘플 범위 · R12 배포일 전수 채점 · eCFR 어댑터 미룸 | F3-02 · F0-23 · R12 · GR-03 · GR-07 · GR-08 |

### 6.2 남은 사람 결정 (DN)

없음. 남아 있던 3건은 사람이 정해(DN-72·DN-71은 추천대로 위임) D-번호로 닫혔다(정본 `agent-docs/DECISIONS.md`). 새 `DN`이 생기면 `DN-73`부터 받고 이 절에 색인을 다시 둔다(`00-conventions.md` 1·4절).

| 옛 DN | 결정 | 확정값(짧게) | 걸리는 요구·위험 |
| --- | --- | --- | --- |
| DN-14 | D-099 | 폐지 판·조항도 `final` + `valid_to = 폐지일`, `withdrawn`은 문서 상태에만. P05부터 | GR-05 · NFR-TIME-01 · RISK-01 · RISK-05 |
| DN-71 | D-100 | 일과 뒤 기본 `make pause`(스택 전부 남김) · Cognito User Pool은 `RqaData` · 모델 ID 정본 `config/models.yaml` | NFR-COST-01 · RISK-07 · RISK-22 · RISK-30 |
| DN-72 | D-101 | 파싱 골든 원문은 `license`를 확인한 출처만 짧은 발췌, 그 밖은 합성 글. Q07부터 | F3-23 · NFR-SEC-01 · RISK-04 · RISK-14 |

## 7. 사람이 확인할 것 통합 (H)

근거: `HANDOFF.md` 1~6절 · `14-delivery-plan.md` 5·7절 · `01-requirements.md` 8절. 정본은 `HANDOFF.md`("할 일 → ✔ 체크 조건" 한 줄)이고 이 절은 요구·위험과 잇는 색인이다. 에이전트는 AWS 호출·배포를 하지 않으므로 아래는 모두 사람이 로컬(WSL)·콘솔에서 한다.

- 번호 대응(`00-conventions.md` 4절): 옛 `HANDOFF.md`의 원문자 1~15번 = `H-01`~`H-15`(번호 같음). 번호 없이 올렸던 구현 단계 항목 = `H-16`~`H-51`.

| H | 시점(작업 → 단계) | 무엇(짧게) | 걸리는 요구·위험 |
| --- | --- | --- | --- |
| H-01~H-05 | 리포 시작 | 기본 브랜치·머지 옵션과 ruleset·보안 설정·옛 초안 브랜치 삭제 | NFR-SEC-01 · RISK-04 |
| H-06 · H-09 | 내 PC 준비 | 훅 켜기·설계 문서 넣기(H-07·H-08은 AI-DLC 전용이라 없앰, D-105) | — |
| H-10~H-15 | P00 전(H-13은 P08 전) | 넣은 자료 훑기·CI gitleaks·P00 시작·골든셋 날짜 재확인·기준선 훑기·남은 결정(DN-14·DN-71·DN-72는 D-099~D-101로 닫힘) | RISK-12 |
| H-16~H-18 | P00 · 작업마다 | P00 계획 승인·구현 지시 · 작업마다 계획 승인 → 구현 지시 → PR 확인 → 머지 지시 · 새 CI 잡을 필수 체크에 | NFR-TEST-01 · RISK-29 · RISK-31 |
| H-19~H-23 | P01 머지 뒤, 첫 배포(S0) 전 | 계정 준비(MFA·플랜·Budgets 알람 3개) · SSO · Bedrock 모델·한도 · WSL 도구·`cdk bootstrap` · 계정 수준 가드 | F0-01 · F0-02 · NFR-COST-01 · RISK-07 · RISK-33 |
| H-24~H-29 | P02 → S1 | 법령 Open API 키 · `collector_contact` 값 · 표본 쏠림 · 손으로 받는 파일 · 출처별 이용 조건 · `tests/live` | F1-01~F1-09 · NFR-POL-01 · RISK-11 · RISK-14 |
| H-30 | P03 PR 리뷰 → S2 | `date_rules` 승인 | F2-01 · NFR-TIME-03 · RISK-23 |
| H-31 | P04 → S3 | 파싱 컨테이너 빌드·RIE 스모크 | F3-02 · RISK-17 |
| H-32 · H-33 | P05 → S4·S5 | KB 스모크·숫자 필터 + HYBRID · 0 ACU 재개 지연 측정(실험 X24를 흡수) | F4-07 · F6-01 · NFR-PERF-03 · RISK-06 · RISK-08 |
| H-34 | P06 → S6·S7 | 인증 방식(Cognito + Runtime JWT 인바운드) 배포 확인 | NFR-AUTH-01 · GR-33 |
| H-35 | P07 → S0·S8 | 웹 배포 확인(POST·SSE 왕복·403·401·CSV) | F8-01~F8-04 · NFR-PERF-02 · NFR-SEC-04 |
| H-36~H-38 | P08 → S9 | 골든셋 검수·보완 · 평가 실행·비용 · 조합 모델 비교 | F9-01~F9-03 · NFR-GND-02 · NFR-COST-03 · RISK-12 |
| H-39~H-41 | P09 | 배포 전 점검 · 전체 확인(태그 없음, D-173) · 쉬는 동안(`make pause`) 상시 비용 | NFR-PERF-04 · NFR-COST-01 · RISK-07 · RISK-30 |
| H-42 | Q03 · Q05 · Q13 · Q14 | Playwright·Harness·Gateway·Policy·Memory 배포 시험 | F1-21 · F1-25 · F7-22 · F7-23 · RISK-25 |
| H-43 · H-44 | Q04 · Q07 전 | 비용을 잰 뒤 Scheduler·247건 켜기 · 파싱 골든셋 검수(원문 범위 D-101) | F1-23 · F1-24 · F3-23 · NFR-COST-03 |
| H-45 | Q09 · Q10 · R05 · R09 | 알림 메일 확인 · 간선 표본 정밀도 판정 | F4-24 · F5-22 · GR-06 · GR-08 · GR-36 |
| H-46 · H-47 | Q15 · Q19 · Q16 | 2차 화면 확인 · promptfoo 실행 | F8-21 · F2-22 · F9-21 · NFR-A11Y-01 · GR-31 |
| H-48~H-50 | Q17 · Q18 | OIDC·GitHub 보안 설정(경계 부트스트랩은 만들지 않음, D-103) · 배포 후 평가 · 알람·반출 시험(Q01~Q19 머지 + H-50 뒤 `v0.2.0`) | F0-21~F0-23 · NFR-OPS-01 |
| H-51 | 각 R·X 전 | 리전·요금·한국어 품질·라이선스 확인, 순서 재확인 | R01~R19 · RISK-24 |

## 8. 결정 반영

이 문서에 반영된 결정이다. 전체 색인은 6.1절이다.

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-019 | 재검토·일괄 확정 | 문서별 미정 항목은 `D`·`DN`·`H`로 옮기고 여기에는 색인만. NFR 결번(NFR-SEC-02 · NFR-COST-02)은 재번호하지 않음. S7 지연 증거는 "점검 질문 전부 60초 안", Budgets 증거는 P09 사전 점검(H-19) | 0 · 1.1 · 1.2 · 6 · 7 |
| D-020 | ID·이름 규칙 | 구현 조각 ID(`CL-15` 등)·`Guardrails G3`·`받은 판단 C8`·`H-nn`·`Rqa…` 스택 이름. `RISK-nn`에 상태 칸 | 전체 · 4 |
| D-022 · D-026 · D-027 · D-050 | 계약 스키마 위치와 검사 | `contracts/`에 스키마 5종 추가 · `import-linter` · 하위 호환과 도구 입력 스키마 검사 · SQL 테스트는 CI `pg` | 3 · 4 |
| D-029 · D-031 · D-094 | 1차 수집 범위와 수용 기준 보정 | 입력 64행 · S1은 자동 대상 성공 수 + 손 파일로 8개 층 · S2는 `NEW`·`CHANGED`·`UNCHANGED` 행 기준 · KB 스모크 20개 중 19개 | 1.1 · 1.2 · 4 |
| D-037 · D-102 | 머지 뒤 단계 S 확인 | 머지한 작업의 단계 S를 다음 배포일에. 작업 → 단계 대응은 `14-delivery-plan.md` 5.1절 | 1 · 4 · 7 |
| D-042 · D-076 · D-083 | 2차 작업 배정 | 무효화·다시 잇기는 Q09(R10은 되돌리기·정정 알림만) · Q12 → Q13, 영향도 1건은 Q13 증거 | 1.1 · 1.3 · 1.4 |
| D-086 · D-093 | 운영 | Trail 버킷은 2차 최종도 SSE-S3 · 배포 수명 명령 | 4 · 5 |
| D-091 · D-098 | 새 작업·실험과 3차 순서 | R19 · X41~X44 · R 추천 순서 | 0 · 1.3 · 1.4 |
| D-092 | 보강안 판정 | 채택 35 · 실험만 1 · 유지 2. GR별 결정은 1.4절 | 1.4 · 2 |
| D-097 → D-106 | 작업 진행 | AI-DLC scope는 a에 없음(D-105). `AGENTS.md` 6절 흐름, 직렬 | 4 |
| D-099 | 폐지 문서의 판(옛 DN-14) | GR-05 A안 채택: 폐지 판도 `final` + `valid_to = 폐지일` | 1.4 · 2 · 4 · 6 |
| D-100 | 일과 뒤 기본(옛 DN-71) | `make pause` · 모델 ID 정본 `config/models.yaml` | 1.2 · 3 · 4 · 5 · 6 · 7 |
| D-101 | 파싱 골든 원문(옛 DN-72) | `license`를 확인한 출처만 짧은 발췌, 그 밖은 합성 글 | 4 · 6 · 7 |
| D-102 | 정합성 보정(재검토 2) | ※ 11행 · F1-09·NFR-POL-01에 Q02 · R01 의존 += Q10 · 2절을 `14-delivery-plan.md` 8절에 맞춤 · 3절 31행(10.1절 19행) · Budgets는 P01 머지 뒤 첫 배포 전 · NFR-PERF-01 5·12·60초 | 0 · 1 · 2 · 3 · 4 · 6 · 7 |
| D-103 | 과도 정리(재검토 2) | F0-23은 Q18만 · GR-03 Jaccard는 Q08 · `ABOUT` 샘플 범위(Opus 감사는 X41) · R12 배포일 전수 채점 | 1.1 · 1.3 · 1.4 · 2 · 5 · 6 · 7 |

- 남은 사람 결정: 없음(DN-14 → D-099 · DN-71 → D-100 · DN-72 → D-101). 6.2절.

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 추적표·위험 목록 | 단일 추적표 없음. 요구는 받은 01 §1, 위험·결정은 판단 목록·받은 14 §5에 흩어짐 | 기능 77·NFR 26·R 19·GR 38을 한 곳에서 1:1 추적하고 `RISK-nn`을 이 문서에 모음 | D-018 · D-020 |
| 위험 가능성 등급·상태 | 받은 문서에 위험 등급 없음(`10-graphrag-review.md`는 보강안 심각도만) | 가능성(높음·보통·낮음)은 이 문서의 판단으로 표시하고 상태(해소·완화·열림)를 결정 번호와 함께 적음 | 지어낸 사실을 받은 문서 사실처럼 쓰지 않기 위해 · D-020 |
| 사람이 정할 것 | 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`): 동률이 정함 | 추천대로 확정한 `D-nnn`. 남아 있던 `DN` 3건도 D-099~D-101로 닫혔다. 이 문서에는 색인만(6절) | D-019 · `AGENTS.md` 4절 |
| 확인할 것 | 받은 판단 C1~C10·받은 P09 날짜별 체크 | `H-nn`(`HANDOFF.md`)과 5절 통합표. 받은 판단 C7·C10은 해당 없음 | `02-resolutions.md` 4절 · `AGENTS.md` 3절 |
| 날짜·일정 | 받은 문서의 "12/7 확인" 같은 표기 | 작업 ID 기준("P09 전"·"Q17 전")으로 바꿔 씀 | `02-resolutions.md` 7절 |
| Map 종류(F1-02 · F4-02) | 받은 01: "Distributed Map"·"ResultWriter" | [1차] inline Map, [2차] Distributed Map(Q04·Q06) | `01-requirements.md` "받은 설계와 다른 곳"(1차 규모는 64행) |
| 1차 단계 증거 | 받은 01 §2: S1 "기관 8개 층 모두 1건 이상 `raw/`에 있음" | S1은 자동 대상 성공 수 + 직접 주소·`manual_put`으로 8개 층(수집 자동화율 기록). S7 지연은 "점검 질문 전부 60초 안", Budgets 알람은 P01 머지 뒤 첫 배포 전 | D-029 · D-094 · 점검 질문 4개로는 p95를 낼 수 없고 Budgets는 스택 밖 콘솔 설정이다 |
| 3차·실험 | 받은 14: R01~R18 · X01~X40 | R19와 X41~X44를 더하고 채택한 보강안을 요구로 추적(1.4절) | D-091 · D-092 · D-098 |
| 통합표 동기화 | 규칙 없음 | 영역 문서를 고치는 PR은 이 문서의 해당 행(요구 절·위험·확인 필요)도 같은 PR에서 고친다 | 통합표가 영역 문서와 어긋나지 않게 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 1절 개수(기능 77·NFR 26·R 19·GR 38)와 작업 열이 `01-requirements.md`·`10-graphrag-review.md`·`14-delivery-plan.md` 8절과 계속 같은지 | 그 문서를 고치는 모든 PR | ID를 다시 세어 이 문서를 맞춤 |
| 1절 "기준선 문서와 절" 포인터가 영역 문서 개정 뒤에도 맞는지 | 영역 문서를 고치는 모든 PR | 같은 PR에서 절 번호를 고침(이 세션은 영역 문서의 절 제목을 보고 정함) |
| 1.4절 증거의 테스트·지표 이름 | 해당 작업의 계획 | `10-graphrag-review.md` 4절 "효과 측정"에서 옮긴 것. 작업에서 이름이 달라지면 같은 PR에서 고침 |
| 4절 가능성 등급과 RISK-31·RISK-33의 (추정)(RISK-29는 해당 없음) | P05·P06 시작 전 · 두 번째 작업 뒤 | 사람이 다시 평가(받은 문서에 없는 판단) |
| 5절의 AWS·라이브러리 사실 | 5절의 각 작업 | 이 세션은 확인하지 않았다(받은 문서 기준). 공식 문서·실제 응답으로 확인 |

## 수용 기준

- [ ] 1절 표가 F-ID 77개·NFR-ID 26개·R01~R19를 한 행씩 담고 `01-requirements.md` 4·5절과 ID·개수·작업이 1:1이며 맨 위에 "빠진 것 0"이 적혀 있다.
- [ ] 1절 모든 행에 기준선 문서와 절·작업 ID·증거(S0~S9 또는 2차 증거)가 있다.
- [ ] 1.4절이 GR-01~GR-38을 한 행씩 담고 행마다 상태(`채택(D-nnn)`·`실험(Xnn)`·`유지`)·반영 작업·증거가 있으며, 작업이 `14-delivery-plan.md` 8절·`17-experiments.md` 4절과 같다.
- [ ] 2절이 P00~P09·Q01~Q19마다 요구 ID를 적고 "요구 없는 작업 0 · 작업 없는 요구 0"을 확인했다.
- [ ] 3절이 `05-contracts.md` 2절 목록과 10.1절 19행, 데이터 모델 계약을 모두 담고 계약 이름이 기준선과 글자까지 같다.
- [ ] 4절 RISK-01부터 번호가 이어지고 모든 행에 영향·가능성·완화·작업 ID·상태·출처가 있으며 가능성이 판단이라고 밝혔다.
- [ ] 5절이 배포·설치해 봐야 아는 사실만 작업 ID 순으로 담고, 사람이 확인하는 행에 `H-nn`이 있다.
- [ ] 6절이 D-019~D-103을 범위별로 빠짐없이 가리키고 남은 `DN`이 없다(`DECISIONS-NEEDED.md`와 같다). 옛 DN 번호·문서별 질문 번호가 없다.
- [ ] 7절이 H-01~H-51을 빠짐없이 가리키고 원문자가 없다.
- [ ] 새 계약을 만들거나 이름을 바꾸지 않았고 일정 약속·실제 계정 ID·ARN·`REF…` 코드·해커톤·Kiro·AI-DLC v1 전제가 없다.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
