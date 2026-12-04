# 16 추적표·위험

> 목적: 요구 → 설계 → 작업 → 증거가 빠짐없이 이어지는지 보는 표와, 위험·확인 필요·사람이 정할 것·사람이 확인할 것의 통합 목록.
>
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 요구(기능 F-ID·NFR-ID·R01~R18)별 기준선 문서·절·작업·증거 추적표 · 작업(P00~P09·Q01~Q19) → 요구 역추적 · 계약 → 정본 위치 → 처음 만드는 작업 → 검사 방법 · 위험 목록 RISK-nn · 확인 필요 통합표 · 사람이 정할 것 통합(`DECISIONS-NEEDED.md`로 올릴 표) · 사람이 확인할 것 통합(`HANDOFF.md`로 올릴 표) | 요구 본문과 ID 정의(→ `01-requirements.md`) · 판정 통합과 임시 예외 해소(→ `02-resolutions.md`) · 계약 본문(→ `05-contracts.md`) · 작업 카드(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) · 보강안 상세(→ `10-graphrag-review.md`) · 영역별 설계 본문(→ `03-architecture.md` · `04-data-model.md` · `06-collect-dates.md` ~ `09-retrieval-agent.md` · `11-web.md` ~ `13-infra-security-ops.md`) |

근거: `01-requirements.md` 3~9절 · `14-delivery-plan.md` 2·7·8·13절 · `10-graphrag-review.md` 0·1·3·5절 · `05-contracts.md` 2·10.1절 · `04-data-model.md` 0·7절 · `15-test-strategy.md` 2~4·8절 · `02-resolutions.md` 5·9절 · 기준선 문서 01~15의 "받은 설계와 다른 곳·보강"·"확인 필요"·"열린 질문"·"수용 기준" 절 · 받은 01 §1~§3 · 받은 14 §1 · `HANDOFF.md` · `DECISIONS-NEEDED.md` · `AGENTS.md` 7절 · D-015~D-018

## 0. 한눈에

| 항목 | 값 |
| --- | --- |
| 추적 대상 | **기능 77개 · NFR 26개 · 3차 18개, 빠진 것 0**(`01-requirements.md` 4·5절 표와 ID·개수 1:1, 스크립트로 대조) |
| 기능 77개의 내역 | 순서 [1차] 46 · [2차] 31(F4-04·F4-06은 ※로 [2차]에 셈). 영역별 F0 6 · F1 14 · F2 7 · F3 10 · F4 11 · F5 6 · F6 6 · F7 8 · F8 5 · F9 4 |
| 역추적 | 작업 P00~P09·Q01~Q19 29개 모두 요구가 1개 이상 있고, 요구는 모두 작업이 있다(요구 없는 작업 0 · 작업 없는 요구 0, 2절) |
| 계약 | 계약 목록 26행(3절). 처음 만드는 작업은 P00(스키마·ID·키)이고 검사는 `make contracts`·단위 테스트·`cdk synth` |
| 위험 | RISK-01~RISK-28(4절). 가능성(높음·보통·낮음)은 이 문서의 판단이다 |
| 확인 필요 | 통합표 53행(5절). 받은 문서 기준 사실은 모두 이 세션에서 확인하지 않았다 |
| 사람이 정할 것 | DN-01~DN-70, 꼭 37건 · 추천대로 33건(6절, 루트 `DECISIONS-NEEDED.md`로 올림) |
| 사람이 확인할 것 | 33행(7절, 루트 `HANDOFF.md`로 올림) |
| 읽는 법 | 증거 열은 `01-requirements.md` 7절의 단계(S0~S9) 또는 2차 증거와 같은 말이다. 순서 표기 [1차]·[2차]·[3차]와 작업 ID를 같이 쓴다 |

## 1. 요구 → 설계 → 작업 → 증거 추적표

근거: `01-requirements.md` 4·5절 · `14-delivery-plan.md` 2절 · 영역 문서의 목차(절 번호). 작업 ID는 `01-requirements.md` 표의 "작업" 열 그대로이고 증거는 `01-requirements.md` 7절 S0~S9(1차) 또는 `14-delivery-plan.md` 2.2절(2차)의 한 줄 요약이다.

- 대조 결과: **기능 77개 · NFR 26개 · 3차 18개, 빠진 것 0**. 개수가 `01-requirements.md`와 다르면 이 표를 01에 맞춘다.
- "절"은 기준선 영역 문서의 절 번호다(받은 문서가 아니다). 원 근거는 `01-requirements.md` 4.x절의 "설계 문서" 열과 그 문서의 "근거:" 줄이다.
- ※는 받은 01과 순서가 다른 행이다(F4-04·F4-06, 열린 질문은 6절 DN의 무효화 행).

### 1.1 기능 요구 F-ID

| 요구 ID | 요구(짧게) | 기준선 문서와 절 | 작업 ID | 증거 |
| --- | --- | --- | --- | --- |
| F1-01 | 입력 CSV 업로드·수집 SF `manual` | `06-collect-dates.md` 5.1절 | P02 | S1 표본 50건 30분 안 |
| F1-02 | 수집 SF 탐색·Distributed Map | `06-collect-dates.md` 5.2·6절 | P02 | S1 8개 층 `raw/` |
| F1-03 | 파일 검사·격리 | `06-collect-dates.md` 8.1절 | P02 | S1 검사 단위 테스트 |
| F1-04 | 해시로 NEW·CHANGED·UNCHANGED | `06-collect-dates.md` 7절 | P02 | S1 판정 테스트 |
| F1-05 | `raw/`+`.meta.json`·레지스트리 트랜잭션 | `06-collect-dates.md` 7.3·8.2절 · `04-data-model.md` 3절 | P02 | S1 행마다 `RES#` 결과 행 |
| F1-06 | 손으로 받은 파일 등록 | `06-collect-dates.md` 12절 | P02 | S1 `collector.stage=manual` |
| F1-07 | 매니페스트 생성 → 적재 SF | `06-collect-dates.md` 6.4절 | P02·P05 | S1 같은 매니페스트 적재 2회 건수 동일 |
| F1-08 | `kind` 판정·BLOCKED | `06-collect-dates.md` 7.2절·17절 #4 | P02 | S2 `kind` 빈 행 0 |
| F1-09 | robots·간격·UA·연속 실패 | `06-collect-dates.md` 9절 | P02 | S1 규칙별 단위 테스트 |
| F1-21 | Playwright Lambda | `06-collect-dates.md` 14.3절 | Q03 | 브라우저 기관 1건씩 자동 수집 |
| F1-22 | 가짜 개정·차단 대응 전부 | `06-collect-dates.md` 14.2절 | Q02 | 표본 재실행 시 가짜 새 판 0 |
| F1-23 | 247건 전체 날짜 식별 | `06-collect-dates.md` 14.1절 | Q04 | 247행 CSV·기관별 추출률 |
| F1-24 | Scheduler(기본 꺼짐)·조건부 요청 | `06-collect-dates.md` 14.1·14.6절 | Q04 | Scheduler 1회 실행 |
| F1-25 | Harness 수집 에이전트 | `06-collect-dates.md` 14.4절 | Q05 | CDK 한 번 배포해 보고 되면 |
| F2-01 | `date_rules` 승인된 패턴만 | `06-collect-dates.md` 10.4절 | P02·P03 | S2 승인 안 된 출처 `pattern_missing` |
| F2-02 | 근거 계층 `date_basis`·`date_snippet` | `06-collect-dates.md` 10.2절 | P03 | S2 6단계 테스트 |
| F2-03 | 날짜 안전장치 4개·`check_needed` | `06-collect-dates.md` 10.5절 | P03 | S2 날짜 또는 `check_needed` 없는 행 0 |
| F2-04 | 판 이력·유효 구간 | `07-parse-ingest-kb.md` 10절 | P03·P05 | S5 구간 겹침 0 |
| F2-05 | 결과 CSV 18칸·BOM·`results.csv` | `06-collect-dates.md` 11절 · `05-contracts.md` 4절 | P03·P07 | S2 18칸 순서·엑셀 한글 |
| F2-21 | 사유 요약+인용 대조+검증 | `06-collect-dates.md` 14.5절 | Q01 | 통과율 70% 이상(시작값) |
| F2-22 | 패턴 승인 화면·수집 결과 화면 | `11-web.md` 9.1·10절 | Q19·Q15 | 화면 승인 → PR 후보 |
| F3-01 | 형식 우선순위 1개만 판으로 | `07-parse-ingest-kb.md` 2절 | P04 | S3 어댑터 테스트 |
| F3-02 | 어댑터(API·eCFR·kordoc·pdfplumber·html) | `07-parse-ingest-kb.md` 2·2.1절 | P04 | S3 `blocks.json` 스키마 통과 |
| F3-03 | 분할 규칙 5종·`clause_key` 정규화 | `07-parse-ingest-kb.md` 4·5절 | P04 | S3 분할 테스트 |
| F3-04 | 품질 검사·coverage·`report.json` | `07-parse-ingest-kb.md` 6.2·7절 | P04 | S3 기대 조항 수 ±10% |
| F3-05 | 미달 → `review.item` 항목 | `07-parse-ingest-kb.md` 7절 · `04-data-model.md` 4.3절 | P04 | S3 미달 문서가 검토에 있음 |
| F3-06 | 파서 버전 고정 | `07-parse-ingest-kb.md` 7.1절 | P04 | S3 같은 입력 두 번 같은 `parser_version` |
| F3-21 | 스캔 Textract | `07-parse-ingest-kb.md` 14절 | Q06 | 스캔 PDF 골든셋 통과 |
| F3-22 | 표 규칙 전부·대비표·`parts_only` | `07-parse-ingest-kb.md` 14절 | Q06 | 스캔 PDF 골든셋 통과 |
| F3-23 | parse-ci | `07-parse-ingest-kb.md` 15절 · `15-test-strategy.md` 7절 | Q07 | 기준 미달 PR 실패 |
| F3-24 | `baseline` 대체 경로 자동 전환 | `07-parse-ingest-kb.md` 15절 | Q07 | 기준 미달 PR 실패 |
| F4-01 | 매니페스트 검사·잠금·계정 검사 | `07-parse-ingest-kb.md` 8절 | P05 | S4 적재 2회 건수 동일 |
| F4-02 | Map A 파싱 동시 5 | `07-parse-ingest-kb.md` 8.2절 | P05 | S4 실패 문서 0 |
| F4-03 | Glue `rqa-load` 1개 | `07-parse-ingest-kb.md` 9절 | P05 | S4 변환·구간·간선 테스트 |
| F4-04 | ※ 건수 게이트(10% 감소 보류) | `07-parse-ingest-kb.md` 17.1절 | Q09 | 게이트별 테스트 |
| F4-05 | KB 수집 1회·`ingested_at`·`result_code` | `07-parse-ingest-kb.md` 8.2절 | P05 | S4 스모크 통과 |
| F4-06 | ※ 무효화(OQ-1) | `07-parse-ingest-kb.md` 13·17.2절 | Q09 | 무효화 1건이 검색에서 빠짐 |
| F4-07 | KB 적재 후 스모크 | `07-parse-ingest-kb.md` 12.2절 | P05 | S4 자기 1위 0.95 이상 |
| F4-21 | Map B `clause_change` | `07-parse-ingest-kb.md` 16절 | Q08 | `change_type` 산출 |
| F4-22 | Glue 3종 분리 | `07-parse-ingest-kb.md` 16절 | Q08 | `rqa-load`와 같은 결과(지문) |
| F4-23 | 게이트 나머지·지문·일일 한도·G3 | `07-parse-ingest-kb.md` 17.1절 | Q09 | 게이트별 테스트 |
| F4-24 | 개정 알림 SNS·무효화 정리 | `07-parse-ingest-kb.md` 17.2·17.3절 | Q09 | 실질 변경 때만 메일 1통 |
| F6-01 | KB 메인 Aurora pgvector HYBRID | `07-parse-ingest-kb.md` 12.1절 | P05 | S4 숫자 필터+HYBRID 1회 |
| F6-02 | 메타 필터·시간·상태 강제 | `09-retrieval-agent.md` 2.2절 | P06 | S6 필터 강제 테스트 |
| F6-03 | `clause_ver_id`로 묶어 상위 k 조항 | `09-retrieval-agent.md` 2.1절 | P06 | S6 도구 정상·0건 응답 |
| F6-21 | 번역 질의 튜닝·필터 완화 재검색 | `09-retrieval-agent.md` 2.1·13절 | Q11 | 리랭크 앞뒤 r@5 |
| F6-22 | 도쿄 Rerank 3.5·`rerank_fallback` | `09-retrieval-agent.md` 2.1·13절 | Q11 | `rerank_fallback` 비율 |
| F6-23 | 중복 접기·`codes` 필터 | `09-retrieval-agent.md` 13절 | Q11 | 리랭크 앞뒤 r@5 |
| F5-01 | `kg` 노드 3종·간선 3종 | `08-graph.md` 2·5절 | P05 | S5 `revision_chain` 판 2개 이상 |
| F5-02 | TBox 검증 게이트·`presence.json` | `08-graph.md` 11절 | P05 | S5 게이트 0건 |
| F5-03 | 도구 `revision_chain` | `08-graph.md` 6·12절 | P06 | S5 구간 겹침 0·현행 판 1개 |
| F5-21 | YAML TBox·`tbox.py` | `08-graph.md` 7·8절 | Q10 | 적재 게이트 0건 |
| F5-22 | 간선 4종·Agency·Topic·ExternalRef | `08-graph.md` 2.2·9절 | Q10 | REFERENCES·ABOUT 정밀도 기록 |
| F5-23 | 그래프 도구 5종·구간 전부 | `08-graph.md` 10·12절 | Q10·Q13 | 도구마다 정상·0건 1회 |
| F7-01 | Runtime 위 Strands 에이전트·JWT | `09-retrieval-agent.md` 6·8절 | P06 | S7 질문 점검 |
| F7-02 | 질의 처리(번역·필터 추출) | `09-retrieval-agent.md` 4절 | P06 | S7 유형별 답 |
| F7-03 | 도구 3개(프로세스 안 함수) | `09-retrieval-agent.md` 3.2절 · `05-contracts.md` 8.2절 | P06 | S6 정상 1회·0건 1회 |
| F7-04 | 조합·인용 검증·찾을 수 없음 | `09-retrieval-agent.md` 5절 | P06 | S7 통과·탈락·전부 탈락 테스트 |
| F7-05 | 상한·`cannot_answer_reason`·`query_log` | `09-retrieval-agent.md` 1.2·8.3절 | P06 | S7 `query_log` 행·p95 60초 |
| F7-21 | Strands Graph 6노드 | `09-retrieval-agent.md` 9절 | Q12 | 유형 4종 답·라우터 재현율 |
| F7-22 | Gateway+Cedar·도구 10종 | `09-retrieval-agent.md` 3.4·10절 | Q13 | 허용·거부 시험 |
| F7-23 | Guardrails·Memory·예산 전부 | `09-retrieval-agent.md` 7·11절 | Q12·Q14 | 정상 질문 차단 0 |
| F8-01 | CloudFront+SPA+FastAPI+Cognito | `11-web.md` 1·6절 · `13-infra-security-ops.md` 3.6절 | P07 | S8 로그인→질문→답 |
| F8-02 | 채팅 화면·인용 카드·중단 | `11-web.md` 2.2·2.3·2.5절 | P07 | S8 첫 stage 5초 안 |
| F8-03 | 결과 CSV 내려받기 | `11-web.md` 2.4절 | P07 | S8 CSV 열림 |
| F8-04 | API 6개 | `11-web.md` 3절 · `05-contracts.md` 9.1절 | P07 | S8 직접 호출 403 |
| F8-21 | 2차 화면(뷰어·검토함 등) | `11-web.md` 9·10절 | Q15 | 화면별 E2E 1회 |
| F9-01 | Q&A 골든셋·`check_gold` | `12-eval.md` 1.1·2절 | P08 | S9 `check_gold` 통과 |
| F9-02 | r@5·인용 정확도·LLM 채점 | `12-eval.md` 4.1·5·6절 | P08 | S9 `app.eval_run` 기록 |
| F9-03 | 날짜 골든셋 대조 | `12-eval.md` 1.2·4.3절 | P08 | S9 날짜 대조 결과 |
| F9-21 | 지표 전부·promptfoo·CI 게이트 | `12-eval.md` 9절 | Q16 | 지표 전부·인젝션 20~30개 |
| F0-01 | CDK 스택 6개, 수동 배포 | `13-infra-security-ops.md` 3·6절 | P01·P02·P05·P06·P07 | S0 스택 배포 시간 기록 |
| F0-02 | 로그 14일·EMF 한 줄·Budgets | `13-infra-security-ops.md` 8.1·10절 | P01 | S0 Budgets 3개·로그 필드 |
| F0-03 | worklog 4칸·마이그레이션 롤백 짝 | `03-architecture.md` 7절 · `13-infra-security-ops.md` 11절 | P00·P01 | 모든 `.sql`에 짝 `_rollback.sql` |
| F0-21 | ObservabilityStack·알람 | `13-infra-security-ops.md` 8.2절 | Q18 | 알람 1회 발생 시험 |
| F0-22 | GitHub Actions CI/CD·OIDC | `13-infra-security-ops.md` 9절 | Q17 | PR 검사 통과·평가 미달 시 릴리즈 멈춤 |
| F0-23 | 권한 경계·반출·멈춤 장치 | `13-infra-security-ops.md` 6.1·11절 | Q17·Q18 | 반출 1회 실행 |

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
| NFR-GND-04 | 확신도 표시·temperature 0 | `09-retrieval-agent.md` 4절 · `11-web.md` 2.2절 | P06·P07 | 칩에 글자·`model_cfg` 로그 |
| NFR-TIME-01 | 시점 필터 강제(반열림) | `04-data-model.md` 9절 · `09-retrieval-agent.md` 2.2절 | P05·P06 | 과거 시점 질의가 과거 판 인용 |
| NFR-TIME-02 | 판 유효 구간 규칙 | `07-parse-ingest-kb.md` 10절 · `08-graph.md` 10절 | P05 | 구간 겹침 0·현행 판 1개 |
| NFR-TIME-03 | 날짜 안전·`collection_only` | `06-collect-dates.md` 10.5절 | P03 | 추출률 80% 이상 |
| NFR-PERF-01 | 요청 상한 5·10·60초 | `09-retrieval-agent.md` 1.2절 | P06 | 느린 도구 시험 60초 `abort` |
| NFR-PERF-02 | 응답 지연 ping 1초·p95 60초 | `11-web.md` 4.1·6절 | P07 | `curl` 시험·p95 |
| NFR-PERF-03 | 0 ACU 재개 백오프 | `09-retrieval-agent.md` 8.1절 | P06·P07 | 재개 시험·`sending` 표시 |
| NFR-PERF-04 | 배포 20분·수집 30분 시작값 | `13-infra-security-ops.md` 6.5절 | P09 | 배포·수집 시간 기록 |
| NFR-COST-01 | 쓰는 날만 배포·Budgets·고정비 0 | `13-infra-security-ops.md` 10절 | P01·P09 | Budgets 3개·상시 비용 후보 확인 |
| NFR-COST-03 | 모델 사용 규칙·Scheduler 꺼짐 | `13-infra-security-ops.md` 10절 · `09-retrieval-agent.md` 7절 | P06·P08·Q04 | 비용 칸 실측·추정 구분 |
| NFR-OPS-01 | 관찰·`query_log` | `13-infra-security-ops.md` 8절 | P01·P06·Q18 | 로그 필드·알람 1회 |
| NFR-OPS-02 | worklog 4칸·마이그레이션 짝 | `13-infra-security-ops.md` 11절 | P00·P01 | PR마다 worklog 줄 |
| NFR-REPRO-01 | 멱등·같은 입력 같은 표본 | `06-collect-dates.md` 7·4.2절 · `07-parse-ingest-kb.md` 8절 | P02·P04·P05 | 적재 2회 건수 동일 |
| NFR-EXT-01 | 계약은 덧붙이기만 | `05-contracts.md` 10.1절 | P00 | 2차 PR 1차 계약 diff는 추가만 |
| NFR-POL-01 | 외부 사이트 예절 | `06-collect-dates.md` 9절 | P02 | 규칙별 단위 테스트 |
| NFR-A11Y-01 | 접근성 | `11-web.md` 8절 | P07·Q15 | 화면별 항목 확인 |
| NFR-TEST-01 | AWS 없는 단위 테스트·mock 우선 | `15-test-strategy.md` 1·2절 | P00 | `make test` 실패 0·AWS 호출 0 |

### 1.3 3차 R01~R18

3차는 F-ID가 없고 R-ID가 요구 ID다(`01-requirements.md` 4.11절). 작업 ID 칸의 괄호는 의존이다. 3차의 새 계약은 그 작업의 설계 단계에서 덧붙이기로 정한다(`14-delivery-plan.md` 11절).

| 요구 ID | 요구(짧게) | 기준선 문서와 절 | 작업 ID | 증거 |
| --- | --- | --- | --- | --- |
| R01 | 후보 탐색 | `06-collect-dates.md` 15절 | R01(의존 Q05·Q15) | 후보 10건 이상·PR로 나감 |
| R02 | A2A | `09-retrieval-agent.md` 14절 | R02(의존 Q05·Q13) | A2A 왕복 1회 |
| R03 | 실행 이력 레이크(S3 Tables) | `07-parse-ingest-kb.md` 18절 | R03(의존 Q09) | 과거 시점 조회 1회 |
| R04 | 막힌 호스트 재시도 | `06-collect-dates.md` 15절 | R04(의존 Q02·Q04) | 시험 입력으로 단계별 동작 |
| R05 | 개정 중요도 | `07-parse-ingest-kb.md` 18절 | R05(의존 Q08·Q09) | 표본 20건 정밀도 기록 |
| R06 | 파서 비교 실습 | `07-parse-ingest-kb.md` 18절 | R06(의존 Q07) | 파서별 경계 F1 표 1장 |
| R07 | 비교 KB | `09-retrieval-agent.md` 14절 | R07(의존 Q11) | main·compare r@5·비용 비교 |
| R08 | 임베딩·KB 비교 | `12-eval.md` 10.1절 | R08(의존 R07) | 언어별 r@5·MRR 표 |
| R09 | EQUIVALENT_TO 간선 | `08-graph.md` 14절 | R09(의존 Q10) | 표본 20쌍 정밀도 0.75 이상 |
| R10 | 그래프 되돌리기·무효화 정리 | `08-graph.md` 14절 | R10(의존 Q09·Q10) | 사슬 원래대로·정정 메일 1통 |
| R11 | 모델 비교 | `12-eval.md` 10.1절 | R11(의존 Q16) | 조합별 점수·지연·비용 표 |
| R12 | 온라인 평가 | `12-eval.md` 10.1절 | R12(의존 Q16·Q18) | 일별 점수·알람 1회 |
| R13 | 업로드 | `11-web.md` 12절 | R13(의존 Q14·Q15) | 업로드 1건이 인용까지 |
| R14 | 모델 관리 고도화 | `11-web.md` 12절 | R14(의존 Q15) | 허용 밖 모델 거부 |
| R15 | 날짜 선택·비교 보기 | `11-web.md` 12절 | R15(의존 Q15) | 두 시점에 다른 인용 |
| R16 | 비용 레이어 L0~L8 | `13-infra-security-ops.md` 12절 | R16(의존 Q18) | 레이어별 시간·하루 비용 기록 |
| R17 | 로컬 구성 | `13-infra-security-ops.md` 12절 | R17(의존 R16) | 3 프로필에서 같은 골든셋 |
| R18 | 반출·재현 | `13-infra-security-ops.md` 12절 | R18(의존 R17) | 반출본 결과가 AWS판과 같음 |

- 실험 X01~X40은 요구가 아니라 선택 실험이다. 규칙은 `14-delivery-plan.md` 11.2절, 보강안과의 대응은 `10-graphrag-review.md` 7절.

## 2. 작업 → 요구 역추적

근거: 1절 표의 작업 ID 열을 거꾸로 모은 것이다. P09는 코드 작업이 아니라 사람의 배포 확인(S0~S9)이라 NFR과 단계 증거를 가리킨다. 3차 R은 1.3절에 있다.

| 작업 ID | 다루는 요구 ID |
| --- | --- |
| P00 | F0-03 · NFR-SEC-01 · NFR-SEC-03 · NFR-SEC-05 · NFR-OPS-02 · NFR-EXT-01 · NFR-TEST-01 |
| P01 | F0-01 · F0-02 · F0-03 · NFR-SEC-03 · NFR-COST-01 · NFR-OPS-01 · NFR-OPS-02 |
| P02 | F0-01 · F1-01 · F1-02 · F1-03 · F1-04 · F1-05 · F1-06 · F1-07 · F1-08 · F1-09 · F2-01 · NFR-REPRO-01 · NFR-POL-01 |
| P03 | F2-01 · F2-02 · F2-03 · F2-04 · F2-05 · NFR-TIME-03 |
| P04 | F3-01 · F3-02 · F3-03 · F3-04 · F3-05 · F3-06 · NFR-REPRO-01 |
| P05 | F0-01 · F1-07 · F2-04 · F4-01 · F4-02 · F4-03 · F4-05 · F4-07 · F6-01 · F5-01 · F5-02 · NFR-TIME-01 · NFR-TIME-02 · NFR-REPRO-01 |
| P06 | F0-01 · F6-02 · F6-03 · F5-03 · F7-01 · F7-02 · F7-03 · F7-04 · F7-05 · NFR-SEC-05 · NFR-AUTH-01 · NFR-GND-01 · NFR-GND-02 · NFR-GND-04 · NFR-TIME-01 · NFR-PERF-01 · NFR-PERF-03 · NFR-COST-03 · NFR-OPS-01 |
| P07 | F0-01 · F2-05 · F8-01 · F8-02 · F8-03 · F8-04 · NFR-SEC-04 · NFR-AUTH-01 · NFR-AUTH-02 · NFR-GND-04 · NFR-PERF-02 · NFR-PERF-03 · NFR-A11Y-01 |
| P08 | F9-01 · F9-02 · F9-03 · NFR-GND-02 · NFR-COST-03 |
| P09 | NFR-PERF-04 · NFR-COST-01 |
| Q01 | F2-21 · NFR-GND-03 |
| Q02 | F1-22 |
| Q03 | F1-21 |
| Q04 | F1-23 · F1-24 · NFR-COST-03 |
| Q05 | F1-25 |
| Q06 | F3-21 · F3-22 |
| Q07 | F3-23 · F3-24 |
| Q08 | F4-21 · F4-22 |
| Q09 | F4-04 · F4-06 · F4-23 · F4-24 |
| Q10 | F5-21 · F5-22 · F5-23 |
| Q11 | F6-21 · F6-22 · F6-23 |
| Q12 | F7-21 · F7-23 |
| Q13 | F5-23 · F7-22 · NFR-AUTH-02 |
| Q14 | F7-23 |
| Q15 | F2-22 · F8-21 · NFR-AUTH-02 · NFR-A11Y-01 |
| Q16 | F9-21 · NFR-SEC-04 |
| Q17 | F0-22 · F0-23 |
| Q18 | F0-21 · F0-23 · NFR-OPS-01 |
| Q19 | F2-22 |

- 확인 결과: **요구 없는 작업 0 · 작업 없는 요구 0**. 위 표에서 비는 작업이 없고, 1절 표에서 작업 ID가 빈 요구가 없다.
- P09는 F-ID를 만들지 않고 `01-requirements.md` 7절 S0~S9 증거 전체를 확인한다(`14-delivery-plan.md` 5절). 표의 P09 행은 단계 기준이 따로 있는 NFR만 적었다.
- 한 요구가 여러 작업에 걸리면 처음 만드는 작업이 앞이고 뒤 작업은 덧붙임·확인이다(예 F1-07 = P02가 매니페스트, P05가 소비).
- F-ID가 없는 선택 보강안(GR-01~GR-38)이 걸리는 작업은 `14-delivery-plan.md` 8절이 정본이고 채택은 6절 DN이 정한다.

## 3. 계약 → 정본 위치 → 처음 만드는 작업 → 검사 방법

근거: `05-contracts.md` 2절(계약 목록)·10.1절(바뀌지 않는 것 15행)·`04-data-model.md` 0·7절·`15-test-strategy.md` 2·3.2·4절. 계약은 덧붙이기만 한다(NFR-EXT-01). 이름·칸·값은 이 문서에서 다시 정의하지 않고 정본을 가리킨다. P00 전에는 받은 04가, P00 뒤에는 `contracts/`와 `rqa_common.schemas`가 정본이다(`05-contracts.md` 1.2절).

| 계약 | 정본 위치 | 처음 만드는 작업 | 검사 방법 |
| --- | --- | --- | --- |
| manifest | `contracts/manifest.schema.json` · `05-contracts.md` 3.1절 | [1차] P00(스키마) · P02(쓰기) · P05(읽기) | `make contracts`(스키마·예제·`schemas.py` 일치) · P02 매니페스트 테스트 |
| blocks · clauses · report | `contracts/{blocks,clauses,report}.schema.json` · `05-contracts.md` 3.2절 | [1차] P00 · P04 | `make contracts` · P04 로컬 파싱 산출물 스키마 통과 |
| collect_result | `contracts/collect_result.schema.json` · `05-contracts.md` 2절 | [1차] P00 · P03 | `make contracts` · P03 CLI로 CSV 생성(헤더 18칸) |
| sse_events | `contracts/sse_events.schema.json` · `05-contracts.md` 5절 | [1차] P00 · P06 | `make contracts` · P07 SSE 순서·ping 테스트 |
| compose_output | `contracts/compose_output.schema.json` · `05-contracts.md` 6절 | [1차] P00 · P06 | `make contracts` · P06 가짜 모드 CLI가 `compose_output` 통과 JSON 출력 |
| envelope | `contracts/envelope.schema.json` · `05-contracts.md` 7절 | [1차] P00 · P06 | `make contracts` · 도구 정상·0건(`not_confirmed`) 테스트 |
| tool_outputs | `contracts/tool_outputs/*.schema.json` · `05-contracts.md` 8절 | [1차] 3종 P00·P06 · [2차] 7종 Q13 | `make contracts` · 도구 단독 호출 |
| sources (제안) | `contracts/sources.schema.json` · `06-collect-dates.md` 3절 | [1차] P02 | 로더 검증 · 247행 대조(DN의 새 스키마 지위 행) |
| query_plan (제안) | `contracts/query_plan.schema.json` · `09-retrieval-agent.md` 4절 | [1차] P06 | `make contracts` · 질의 처리 노드 단위 테스트 |
| ID 규칙 | `rqa_common` ID 헬퍼 · `04-data-model.md` 7절 | [1차] P00 | `tests/unit` ID 왕복(`clause_ver_id` ↔ `clause_key` + `version_id`) 정상·오류 각 2개 이상 |
| S3 접두사·파일 이름 | `rqa_common` S3 키 빌더 · `04-data-model.md` 2절 | [1차] P00 | 키 빌더 테스트(받은 03 §1 경로와 같음) · S3 산출물 `parsed/…/{parser_version}/` |
| 레지스트리 키·인덱스 | `04-data-model.md` 3절 | [1차] P01(테이블) · P02(쓰기) | P02 키·트랜잭션 테스트(moto) · DynamoDB 합성 불변식 |
| Aurora 스키마·테이블·컬럼 | `db/migrations/*.sql` · `04-data-model.md` 4절 | [1차] P01 | 모든 `.sql`에 짝 `_rollback.sql` · 픽스처 DB 테스트(`rqa_test`, 사람 PC) |
| DB 사용자 5개·시크릿 | `04-data-model.md` 5절 · `13-infra-security-ops.md` 5절 | [1차] P01 | `cdk synth` IAM 와일드카드·계정 가드 검사 |
| KB `.metadata.json` | `04-data-model.md` 6절 · `07-parse-ingest-kb.md` 11.4절 | [1차] P05 | 사이드카 예제 테스트 · KB 스모크(사람) |
| 도구 이름·인자·Gateway 타깃 | `tools/gateway_tools.json` · `05-contracts.md` 8절 | [1차] P06 | 도구 테스트 · (보강 제안) 입력 스키마도 `make contracts` |
| 오류 코드 8종 · `cannot_answer_reason` 5종 · SSE 이벤트 5종 | `05-contracts.md` 5~7절 | [1차] P00 · P06 | 인용 검증 테스트·SSE 테스트 · 고정(허용되는 변경 없음) |
| 웹 API 경로·요청·헤더 | FastAPI 라우터 · `05-contracts.md` 9절 | [1차] P07 | 라우터 테스트·`/api/openapi.json` · 직접 호출 403 · 401 |
| 인증 사슬 | `05-contracts.md` 9.3절 · `13-infra-security-ops.md` 7절 | [1차] P06 · P07 | 토큰 없는 호출 거부 · 401 뒤 갱신 1회 재시도 테스트 |
| 결과 CSV 18칸 | `05-contracts.md` 4절 | [1차] P03 | 헤더 18칸 순서·BOM 테스트 · `ref_enfc`·`diff_vs_ref` 항상 빈 값 |
| 폴더 정본 트리 · `rqa_common` 모듈 | `03-architecture.md` 3·5절 | [1차] P00 | 폴더 목록이 3절 트리와 같음 · (보강 제안) import 방향 검사 |
| 리소스 이름(스택 7개·`rqa-*`) | `03-architecture.md` 4.1절 · `13-infra-security-ops.md` 3절 | [1차] P01 | `aws_cdk.assertions` 불변식 · `cdk synth` |
| 그래프 간선 이름·idRule | `kg/ids.py` · `08-graph.md` 2·3절 | [1차] P05 | 빌더·idRule 테스트 · TBox 게이트 0건 |
| `.meta.json` 사이드카 | `06-collect-dates.md` 8.2절(스키마 파일 없음) | [1차] P02 | P02 단위 테스트(스키마 지위는 DN) |
| `kg/presence.json` | `08-graph.md` 11절(스키마 파일 없음) | [1차] P05 | 게이트 테스트 · 생성 확인 |
| 모델 설정 키 `/rqa/models/*` | `09-retrieval-agent.md` 7절 · `13-infra-security-ops.md` 2절 | [1차] P01 · P06 | 코드에 모델 ID 문자열 0(grep) · 모델 바꾸면 30초 안 반영(사람) |

- 위 표 26행은 `05-contracts.md` 2절 목록(JSON 계약 9종 + 제안 2종)과 10.1절 15행을 겹치는 것끼리 묶고, 스키마 파일이 없는 계약 3개(`.meta.json`·`presence.json`·모델 설정 키)를 더한 것이다.
- 2차 덧붙임(새 칸·새 값·새 도구)은 작업 PR마다 `05-contracts.md` 10.2절 장부에 한 줄을 더한다(`14-delivery-plan.md` 6절).
- 계약을 바꿔야 하면 코드를 쓰기 전에 멈추고 묻는다(`05-contracts.md` 11절, `AGENTS.md` 7절).

## 4. 위험 목록

근거: `10-graphrag-review.md` 1·3절(큰 위험 3개와 심각도 높음 보강안) · `02-resolutions.md` 5절(1차 임시 예외) · `01-requirements.md` 8·9절 · 영역 문서의 열린 질문·확인 필요 · `14-delivery-plan.md` 3.2절 · `15-test-strategy.md` 11절.

- 위험은 기준선 문서에 적힌 것만 모았고 새로 지어내지 않았다. **가능성(높음·보통·낮음)은 받은 문서에 없는 이 문서의 판단**이다. 영향은 문서가 쓴 말을 줄였다.
- 이 세션은 AWS·라이브러리 동작을 확인하지 않았다. 아래 "완화"의 사실은 모두 받은 문서 기준이다.

| 번호 | 위험 | 영향 | 가능성 | 완화 | 작업 ID | 출처 문서 |
| --- | --- | --- | --- | --- | --- | --- |
| RISK-01 | 시점의 가장자리: 조항별 시행일 구간 구멍·폐지 문서·사이드카와 Aurora 불일치·`as_of` 개정 질문의 인용 삭제 | 인용은 통과하는데 시점만 틀린 답이 조용히 나감 | 보통 | 보강안 GR-02·05·16·24·28 채택 여부를 정하고(DN), 구간 불변식 테스트·검색 뒤 재확인 | P05·P06·P08 | `10-graphrag-review.md` 1절 |
| RISK-02 | 시간이 지나며 낡는 그래프: 닫기가 2차·다시 잇기가 3차, 위치 번호형 키, 공통 WHERE의 구조적 0건 | 1차 핵심 유형인 개정 이력이 조용히 틀어짐 | 보통 | GR-01·03·04·09 채택 결정(DN), P05 픽스처("v1·v3 뒤 v2 삽입" 등) | P05·Q09·Q10 | `10-graphrag-review.md` 1절 |
| RISK-03 | 정확 일치와 노드 사이의 빈틈: 기관 필터가 정답을 걸러냄·조항번호 조회가 LLM 조립에 기댐·조합이 발췌 600자만 봄·장애가 "근거 없음"으로 보임·거절 지표가 무딤 | 그럴듯한 오답과 거짓 거절 | 보통 | GR-14·15·23·25·34(P06 코드 네 군데 고정: 근거 묶음·검증 2단계·Budget·오류 구분) | P06·P08 | `10-graphrag-review.md` 1·0절 |
| RISK-04 | 공개 리포에 비밀·계정 ID·실제 이름·비공개 데이터가 들어감 | 되돌릴 수 없는 노출 | 낮음 | `check-policy.sh`·gitleaks·`cdk.context.json` 등 커밋 금지 · 수집 원문은 S3에만 · 예시 계정 `111111111111`·`123456789012` | P00 · 상시 | `01-requirements.md` 5절 NFR-SEC-01 · `13-infra-security-ops.md` 7.1절 |
| RISK-05 | 계약을 바꿔야 하는데 코드가 먼저 나감(breaking) | 2차·3차에서 다시 짬 · 점수 비교 불가 | 보통 | 계약은 덧붙이기만(NFR-EXT-01), 바꿀 일이면 멈추고 묻는다. GR-05 A안은 사람 결정 전 사용 금지 | 전 작업 | `05-contracts.md` 10.1·11절 · `10-graphrag-review.md` 5절 |
| RISK-06 | 받은 문서 기준 AWS·라이브러리 사실이 틀림(KB 숫자 필터 + HYBRID·사이드카 이름·Glue Python 버전·AgentCore·Gateway·Policy·Memory·Harness의 CDK 지원·서울 제공) | 설계 일부 재작업 | 높음 | 설정값으로 빼고 `TODO(확인 필요)`, 안 되면 도구 후처리·CLI·기능 제외 폴백. 5절 통합표로 추적 | P05·P06·Q05·Q13·Q14 | `02-resolutions.md` 확인 필요 · `01-requirements.md` 9.1절 |
| RISK-07 | 상시 비용·사용 비용 폭주(Aurora 저장소·KB·KMS 키·Secrets·CloudTrail 버킷, 채점·일괄 평가, 247건 전체 수집) | 월 예산 초과 | 보통 | Budgets 20·50·100 USD 먼저 · 쓰는 날만 배포·`cdk destroy` · Scheduler 기본 꺼짐 · 50 USD 알림 때 채점 중단 | P01·P09·Q04·Q18 | `13-infra-security-ops.md` 10절 · `14-delivery-plan.md` 5절 |
| RISK-08 | Aurora 0 ACU 재개 지연이 첫 요청 지연·수집 마감 초과로 이어짐 | 60초 상한에 닿아 답 없이 끝남 | 보통 | 지수 백오프 3회·"DB 깨우는 중" 안내 · GR-25(요청 시작 때 깨움) · 재개 시간은 사람이 재서(X24) 맞춤 | P06·P07·Q18 | `01-requirements.md` NFR-PERF-03 · `10-graphrag-review.md` GR-25 |
| RISK-09 | 1차 임시 예외 중 해소 작업이 정해지지 않은 것(Trail 버킷 SSE-S3·production 키 이동) | 2차 최종에서도 예외가 남음 | 낮음 | 2차 최종도 SSE-S3 유지(임시 읽기), 6절 DN에서 정함 | Q17 전 | `02-resolutions.md` 5·9절 OQ-2 |
| RISK-10 | 1차 임시 예외의 권한 폭: Runtime이 Aurora 시크릿 2개(`logwriter`·`readonly`)와 `bedrock:Retrieve`를 가짐 · 역할 판정이 `cognito:groups` 직접 확인 | 최소 권한 원칙의 한시적 예외 | 낮음 | Q13에서 도구를 Lambda 2개로 옮기고 Runtime 권한을 뺌 · Pre-token Lambda + Cedar | Q13·Q15 | `02-resolutions.md` 5절 |
| RISK-11 | 표본 50행 중 16행이 허브·검색 경로(`hub_match` 10 · `hub_search` 6)인데 P02 처리가 미정 | 표본 실행 결과·`date_rules` 초안 범위가 바뀜 | 높음 | DN에서 P02 전 결정, 안 정하면 `BLOCKED`로 두고 `manual_put.py` | P02 | `06-collect-dates.md` 17절 #1 |
| RISK-12 | 골든셋이 작고 어긋남: 정답 문서 24건 중 14건이 `s1_sample` 밖 · 날짜 골든 19건(요구 20) · `verified=draft` 2건 · 20문항 r@5 신뢰구간 ±0.2 | 점수를 실제보다 좋게 읽거나 비교 불가 | 높음 | 점수는 `check_gold` 통과 문항만 · "방향"으로 읽음 · draft 2건 사람이 채움 · DN 결정 | P02·P08 | `12-eval.md` 12절 OQ-7 · `01-requirements.md` 9.1절 |
| RISK-13 | 게이트 지표가 무뎌 한 번도 거절하지 않아도 통과(0.8) · 게이트 기준값이 근거 없는 시작값 | 거짓 거절·과신 답이 릴리즈를 통과 | 보통 | GR-34(거절 재현율·거짓 거절률 분리) · "항상 답하는" 가짜 에이전트가 게이트에서 실패 | P08·Q16·Q17 | `10-graphrag-review.md` GR-34 · `12-eval.md` 12절 OQ-10 |
| RISK-14 | 외부 사이트 차단·이용 조건 미확인(식약처 검색 화면·기타 4곳 AU·PH·MX·SA 차단 여부·출처별 `license`) | 수집 불가·이용 조건 위반 | 보통 | robots Disallow는 예외 없이 `BLOCKED` · 이용 조건 미확인 원문은 S3에만 · `tests/live`는 수동 | P02·Q02 | `06-collect-dates.md` 확인 필요 · `01-requirements.md` NFR-POL-01 |
| RISK-15 | 가짜 개정(해시가 매번 바뀌는 화면)·조용한 정정 오탐으로 가짜 새 판이 생김 | 판 사슬·유효 구간 오염 | 보통 | 해시 정규화·Q02 규칙 전부(20%·`.r2`·과거 해시 복귀) · 표본 재실행 시 가짜 새 판 0 | P02·Q02 | `06-collect-dates.md` 7·14.2절 |
| RISK-16 | `.r2` 자동 부여를 Q02에서 끄면 Q15 전까지 승인 경로가 없음 | 같은 날짜·다른 본문의 새 판이 반영되지 않음 | 보통 | Q02는 `review/` 보관·`same_label_changed` 기록까지(임시 읽기), DN | Q02·Q15 | `02-resolutions.md` 9절 OQ-3 |
| RISK-17 | 파싱 품질: HWP·HWPX·스캔 PDF·표 · 조항 수 급감 · `kordoc`가 Node 24.22.2에서 안 돌 수 있음 | 조항 누락·오분할이 인용 정확도에 번짐 | 보통 | coverage·`report.json`·검토 항목 · 파싱 골든셋·parse-ci(Q07) · 안 돌면 P04에서 사람에게 묻는다 | P04·Q06·Q07 | `07-parse-ingest-kb.md` 확인 필요 · `03-architecture.md` 10절 OQ-4 |
| RISK-18 | 답변·원문·조항 속 지시문·HTML(주입)과 SPA 토큰 보관(XSS가 곧 토큰 탈취) | 답 내용·세션 탈취 | 보통 | 마크다운 HTML 끔·`dangerouslySetInnerHTML` 금지·CSP·구분자 무해화(GR-31)·결정적 주입 테스트 1차 · promptfoo 20~30개 | P06·P07·Q16 | `11-web.md` 8절 · `10-graphrag-review.md` GR-31 |
| RISK-19 | 병렬 작업의 파일 충돌(`infra/cdk/app.py`·`contracts/`·`db/migrations/`·`config/sources.yaml`) | 머지 충돌·계약 어긋남 | 보통 | 다른 폴더만 병렬(P02∥P04, P07∥P08) · 먼저 머지된 쪽 위에 `merge origin/develop` | P02~P08·Q | `14-delivery-plan.md` 3.2절 |
| RISK-20 | 가짜 어댑터가 틀려 단위 테스트가 초록인데 실제와 다름 | 실제 연결(S1~S9)에서 늦게 드러남 | 보통 | 사람 확인 결과가 어긋나면 가짜를 고쳐 단위 테스트로 남김 · (보강 제안) 가짜도 같은 계약 테스트 · 작업 머지 직후 해당 S 단계 확인 | P00·P09 | `15-test-strategy.md` 8절·11절 보강 제안 · `14-delivery-plan.md` 보강 제안 |
| RISK-21 | 그래프·검색 SQL의 픽스처 DB 테스트(`rqa_test`)를 돌릴 곳이 없음(CI·클라우드 세션 모두 불가) | 그래프 SQL 검증 공백 | 보통 | 사람 PC에서 수동 실행, 장소를 DN에서 정함 | P05·P06·Q10 | `15-test-strategy.md` 11절 OQ-1 |
| RISK-22 | 모델 설정 값 오류·프롬프트 버전·평가 기준선이 `cdk destroy`로 끊김 | 잘못된 모델이 그대로 쓰임 · 점수 비교 불가 | 낮음 | 정본은 Git·기준선은 리포·SSM 값은 허용 목록과 대조(GR-38) · 코드에 모델 ID 문자열 금지 | P06·P08·R14 | `10-graphrag-review.md` GR-38 |
| RISK-23 | `date_rules` 승인 지연·오류로 `collection_only`·`pattern_missing`이 늘어 날짜 정확도가 떨어짐 | 결과 CSV의 날짜 칸이 빔 | 보통 | Claude 초안 `approved: false`, 사람이 PR로 승인, API 필드는 승인 없이 | P03 | `01-requirements.md` 8절 · `06-collect-dates.md` 10.4절 |
| RISK-24 | 프리뷰·3차 서비스의 서울 미제공·요금·한국어 품질·라이선스 | 실험·3차 일부 보류 | 보통 | 공식 페이지를 다시 보고, 서울에 없으면 도쿄에서 실험만 | R01~R18·X | `14-delivery-plan.md` 11.2절 · `01-requirements.md` 4.11절 |
| RISK-25 | Gateway·Policy·Memory·Harness가 CDK로 배포되지 않음(C8) | 2차 일부 기능 제외 | 보통 | 한 번 배포해 보고 안 되면 제외(CLI·Pre-token Lambda 대체) | Q05·Q13·Q14 | `01-requirements.md` 9.1절 · `13-infra-security-ops.md` 확인 필요 |
| RISK-26 | 에이전트가 AWS를 호출·배포하지 못해 실제 동작이 늦게 확인됨 | S0~S9 증거가 P09까지 미뤄짐 | 높음 | 사람이 로컬(WSL)에서 단계별 배포 확인 · 측정값은 `docs/worklog.md` · `HANDOFF.md`에 확인 항목 | P09 | `14-delivery-plan.md` 5절 · `AGENTS.md` 7절 |
| RISK-27 | 구현 방식 선택(직접 구현 그래프·규칙 구조 그래프·라우터 에이전트)이 규모·질문 유형 가정에 기댐 | 가정이 깨지면 재설계 | 낮음 | 다시 볼 조건을 숫자로 둠(골든셋 20% 이상 가변 길이 경로·요약형 질문 등), 실험 X29·X21 | Q10·Q16 | `10-graphrag-review.md` 6절 |
| RISK-28 | 시작값(0.8·0.5·70%·0.95·20%·문턱값)을 근거 없이 굳힘 | 점수·알람 기준이 부정확 | 보통 | 실측 후 바꾸고 값과 이유를 `docs/worklog.md`에 | P06·P08·Q01·Q16 | `01-requirements.md` 5·확인 필요 |

## 5. 확인 필요 통합표

근거: 기준선 문서 01~15의 "확인 필요" 표. 작업 ID 순(P00 → P09 → Q → R)으로 묶고 같은 내용은 합쳤다. 이 세션에서 직접 확인한 AWS·라이브러리 사실은 없다(받은 문서 기준). 시작값(추정) 수치의 조정은 맨 아래 한 행으로 묶었다.

| 무엇 | 언제 | 어떻게 | 출처 문서 |
| --- | --- | --- | --- |
| AI-DLC 2.11.3의 계획(scope) 이름(짧은 계획 `express` 적합성) | P00 | `.claude/scopes/` 파일 이름·`/aidlc --help`(사람, VS Code) | `02-resolutions.md` · `14-delivery-plan.md` |
| `make` 대상 이름·`pytest` 마커 구성·CI `pr-rules`가 `feat/p00-kickoff` 꼴을 통과시키는지 | P00 | P00 PR이 확정하고 PR 보고에 적음 | `14-delivery-plan.md` · `15-test-strategy.md` |
| 커버리지 하한 값 | 각 intent 시작(P00부터) | `15-test-strategy.md` 9.3절에서 intent가 확정 | `15-test-strategy.md` |
| Claude Code 권한 설정 문법 · `uv` 작업 공간의 `rqa_common` 휠 번들 방식 | P00·P01 | 설치 시점 문서 · `uv build` 산출물로 `cdk synth` | `03-architecture.md` |
| `schema_version` 필수 범위(받은 04 §10 문장 대 스키마 본문) · JSON Schema draft·`additionalProperties` 기본 | P00 | 스키마 본문(필수 목록)대로 옮기고 차이를 PR 보고에 적음 | `05-contracts.md` |
| AWS CDK CLI 고정 버전 · Data API 결과 크기 한도 · 수명 주기 일수·PITR | P01 | `Makefile`·CI에 버전 적음 · 문서 확인 → 나눠 읽기 · CDK context 값 | `03-architecture.md` · `04-data-model.md` |
| `(제안)` 항목 전부(추가 컬럼·`RES#`·`DOC` 항목·GSI2·DB 사용자 이름·`ATT`·`HOST` 키) · `bedrock_integration` 컬럼 이름 | P01·P02·Q02 | 구현 PR에서 확정, 바뀌면 `04-data-model.md`를 같은 PR에서 고침 · AWS 문서와 한 줄씩 대조 | `04-data-model.md` |
| `site_code` ↔ 출처 매핑이 실제 247행과 맞는지 · 출처별 `license` | P02 | `sources.yaml` 로더 테스트·`s1_sample.csv` 대조 · 이용 조건 확인 전에는 "확인 필요", 원문은 S3에만 | `06-collect-dates.md` · `04-data-model.md` |
| `manifest.trigger = email`을 쓰는 곳(받은 문서에 설명이 없음) | 쓰는 작업이 생길 때 | 값만 유지하고 쓰게 되면 `05-contracts.md` 10.2절 장부에 적음 | `05-contracts.md` |
| 법령 API 응답 필드(시행일자·공포일자·공포번호·제개정구분·폐지일자) · 제·개정 이유 필드 · EMA 화면 날짜 칸 · FDA Docket 선택자 | P02·P03(Q01 전) | 사람이 `tests/live`로 1건 수집해 응답 픽스처 | `06-collect-dates.md` · `01-requirements.md` 9.1절 |
| 식약처 게시판 검색 화면 구조 · 기타 4곳(AU·PH·MX·SA) 차단 여부 · ICH Q1A~Q1E 통합 여부 | P02 배포 뒤 | 사람이 수동 확인 → `docs/worklog.md` | `06-collect-dates.md` |
| `LATEST` 항목 속성 목록 · `RUN#` `counts` 칸과 `partial` 표시 위치 · 호스트 요청 간격의 컨테이너 간 공유 | P02 | 받은 06 §4-3·§5가 읽는 값으로 표를 만들어 `04-data-model.md` 3절에 반영 · 표본 실행 로그 | `04-data-model.md` · `06-collect-dates.md` |
| `moto`가 DynamoDB 트랜잭션·GSI·Step Functions 검사를 어디까지 흉내 내는지 | P02 | 단위 테스트로 직접 확인, 모자라면 가짜 어댑터 | `15-test-strategy.md` |
| 기관별 규칙표의 실제 화면 날짜 칸 | P03 이후 `date_rules` 초안 | 화면을 보고 초안(`approved: false`) → 결과 CSV 대조 → PR | `06-collect-dates.md` |
| `check_gold` 날짜 검사에서 `raw_key` 텍스트 추출이 해시용 텍스트와 같은지 | P02·P08 | 같은 추출 함수를 쓰는 단위 테스트 | `12-eval.md` |
| `html` 어댑터 1차 포함(받은 12 #20 동률 확인) · 표본의 EMA·FDA 웹 규정 | P04 | 표본을 보고 확정 | `01-requirements.md` |
| `kordoc` 버전·HWPX·PDF 품질·Node 24.22.2 동작·ARM64 빌드(20분 넘으면 arm64 러너) · Lambda 메모리 3,008MB·900초·`/tmp` 4GB(시작값) · 의존성 라이선스 · `allowScripts` | P04 머지 뒤(P09 S3) | 사람이 WSL에서 `docker buildx` + RIE 스모크 1건씩 · 표본 실행 실측 · `docs/licenses.md` 표 | `07-parse-ingest-kb.md` · `03-architecture.md` · `13-infra-security-ops.md` |
| 표본에 같은 문서 개정 전후 판 쌍이 있는지 · `numbered` 개정 쌍 수·인용 단위 분포·조항 길이 p95 | P04·P05 | `config/s1_sample.csv`·`report.json` 집계. 쌍이 없으면 `SUPERSEDES`가 0이라 직접 쓴 픽스처로만 검증하고 `HANDOFF.md`에 올림 | `08-graph.md` · `10-graphrag-review.md` |
| 받은 07 §10의 조항 `valid_to` 해석(GR-02) · 받은 09 §1과 다른 장애 처리(GR-25) · 받은 09 §2-1과 다른 두 번 조회 위치(GR-26) | P05·P06 설계 단계 | 사람이 `/aidlc` 질문에서 답함 | `10-graphrag-review.md` |
| KB 숫자 필터 + HYBRID 동시 동작 · 사이드카 이름 `X.txt.metadata.json` · 사이드카만 바뀐 파일의 재임베딩 · KB 질의 꼴·HYBRID 점수 범위 | P05 첫 적재(C2) | `Retrieve` 1회와 통계(사람). 안 되면 도구 후처리 + 후보 60 | `04-data-model.md` · `07-parse-ingest-kb.md` · `10-graphrag-review.md` |
| Glue Python Shell의 Python 버전(3.9 문법 규칙 유지 여부) · 1 DPU·Data API 묶음 크기 200(시작값) | P05 배포(C3) | Glue 문서·작업 실행 로그, 더 높으면 규칙 완화를 사람이 결정 | `03-architecture.md` · `07-parse-ingest-kb.md` |
| 조각 상한 1,500토큰 대 800 · 토큰 추정 | P05 뒤 | 같은 골든셋으로 비교 | `07-parse-ingest-kb.md` |
| `Clause` `props.title` 원천 · `HAS_VERSION`·`HAS_CLAUSE` 간선 구간 · `presence.json`의 `run_id` | P05 | 빌더 테스트로 고정 · 적재 실행 ID로 쓰는지 정함 | `08-graph.md` · `04-data-model.md` |
| KB L1 리소스 이름·필드 매핑 속성 · `AuroraDdl` → KB 순서 · 0 ACU 재개 시간과 일시정지 중 `Retrieve` 실패 방식 | P05 배포(Q18까지) | 합성 후 배포 1회(안 되면 KB만 콘솔로) · 사람이 첫 요청 지연을 잼(X24) | `13-infra-security-ops.md` · `10-graphrag-review.md` |
| 글로벌 추론 프로파일(Claude 5.5) 프리 플랜 호출·프로파일 ID·서울 단가·프롬프트 캐시·구조화 출력 | P06 배포 전(C1·C9) | 서울 콘솔·요금 페이지(사람) → `config/models.yaml` | `09-retrieval-agent.md` · `13-infra-security-ops.md` · `10-graphrag-review.md` |
| Strands·AgentCore SDK·`mcp` 버전 고정(MCP SDK 2.x `MCPServer`) · Strands hook의 호출 세기·병렬 도구 호출·Graph 코드 노드 | P06·Q13(C6) | 설치 시점 릴리스 문서 → `uv.lock` · 작은 시험 코드 | `02-resolutions.md` · `09-retrieval-agent.md` · `10-graphrag-review.md` |
| AgentCore L2 alpha 패키지 이름·Runtime 속성(JWT 인바운드·Authorization 헤더 허용·유휴 900초)·Runtime 호출 URL·헤더 이름 | P06(synth) · 배포 뒤 | 배포 때 문서 확인, 막히면 그 부분만 AgentCore CLI | `03-architecture.md` · `09-retrieval-agent.md` |
| `get_clause`의 `NOT_FOUND`와 `found = false` 경계 · `abort.reason`(`token_budget`·`llm_calls`) 조건 · 조항번호 → `clause_key` 변환 방법 · `revision_chain` 파일 이름 · 리랭크 자리·진입점 둘 | P06 | 단위 테스트 두 경우 · 작업 설계 단계에서 정함(`09-retrieval-agent.md` 규칙대로) | `05-contracts.md` · `09-retrieval-agent.md` · `08-graph.md` |
| botocore 재시도·읽기 제한 시간 · Data API 문장 제한 시간·응답 크기·배열 파라미터 | P06 | 문서 확인 + 가짜 어댑터 테스트 | `10-graphrag-review.md` |
| OAC + Function URL의 POST·SSE 왕복(`x-amz-content-sha256`·리소스 정책 2개·ping) · `AllViewerExceptHostHeader` 필요 여부 · 첫 `stage` 버퍼링 · 요청 헤더 `X-Auth-Token` | P07 · P09 S0·S8 | 사람이 배포 뒤 `curl`: 403 없이 SSE, 첫 바이트 1초 안, `meta`·첫 `stage` 5초 안 | `11-web.md` · `05-contracts.md` · `13-infra-security-ops.md` |
| Function URL 응답 스트리밍·LWA 설정 값(`AWS_LWA_INVOKE_MODE`) 등 AWS 사실 전부 | P07 · P09 | 이 세션에서 확인하지 않음(받은 문서 기준). 사람이 배포 뒤 SSE 왕복으로 확인 | `11-web.md` |
| Amplify Auth 등 SPA 라이브러리 버전이 Node 24.22.2에서 설치·빌드되는지 | P07 | `npm ci` + 빌드, `allowScripts` 항목은 사람이 확인 뒤 승인 | `11-web.md` · `03-architecture.md` |
| 채점 모델(Opus 5.5)·Titan·Haiku 접근·SSM `/rqa/models/grader` 값 · 20문항 r@5 신뢰구간 ±0.2 해석 · 날짜 골든셋 `verified=draft` 2건 | P08 실행 전 | 배포 뒤 SSM 값·모델 접근 확인(사람) · 실제 문항 수로 재계산 · 브라우저로 채움(`HANDOFF.md` ⑬) | `12-eval.md` |
| 상시 비용 후보 실제 금액 · 전체 삭제 → 재배포 시간·태그 조회 0 · Lambda·Bedrock·Textract 한도 · 유료 플랜 글로벌 추론 호출 | P09 · 첫 `cdk destroy` 다음 날 | Cost Explorer·Service Quotas 화면·`converse` ping(사람) | `13-infra-security-ops.md` · `02-resolutions.md` |
| `/rqa/models/reason` 키 이름과 사유 요약 모델 | Q01 | `13-infra-security-ops.md`·`09-retrieval-agent.md` 모델 설정과 맞춤 | `06-collect-dates.md` |
| `review/` 접두사 · `status` 값 `REVIEW` 쓰는 조건 · `guardrails`(G3) 검토 항목을 만드는 작업 | Q02 · Q08 · Q06~Q14 | 구현 PR에서 `04-data-model.md` 8절에 적음 · `14-delivery-plan.md`에서 정함(G3는 Q09 또는 Q14) | `04-data-model.md` · `05-contracts.md` |
| Playwright Lambda 컨테이너·한글 폰트·메모리 2GB → 4GB · C15·C16의 Q 번호 짝 | Q03 · Q04 시작 때 | `cdk synth`와 사람의 배포 확인 · `14-delivery-plan.md`와 맞춤 | `06-collect-dates.md` |
| Harness `invokeHarness`·`CfnHarness` 1회 배포 | Q05 | 한 번 배포해 보고 안 되면 제외(C8) | `06-collect-dates.md` · `13-infra-security-ops.md` |
| `clauses.json` `method` enum에 `outline`·`parts_only`·`table_rows`·`webpage` 추가 · KB 사이드카 `rules_reviewed` | Q06 · Q07 | `05-contracts.md`에 덧붙이기로 기록, 바꿔야 하면 멈추고 묻기 | `07-parse-ingest-kb.md` · `05-contracts.md` |
| TBox 게이트가 막는 범위·줄어듦 가드 비교 기준과 첫 적재 처리 · `revision_chain` 깊이 20·`hopLimit` 4·`transitMaxDegree` 200(시작값) · `cite_patterns.yaml` `{doc_key}` · `kg_schema.yaml`의 `date?` 따옴표(PyYAML 6.0.3이 읽지 못함) · `REFERENCES`·`ABOUT` 포함 기준 | Q10 | G9 테스트로 고정 · 적재 뒤 판 수·차수 조회 · `tbox.load` 테스트 · 표본 20건 사람 대조 | `08-graph.md` |
| kg-propose 프롬프트 명세를 둘 폴더(받은 08은 `prompts/`) | Q10 | 폴더 정본 트리에 맞춰 정함 | `08-graph.md` |
| 도쿄 Rerank 모델 접근·문맥 4,096토큰·타임아웃 2초 · `bedrock:Rerank` 권한을 둘 역할 · `rerank_fallback` 칸 위치 | Q11 | 리랭크 앞뒤 r@5·`rerank_fallback` 비율 · `13-infra-security-ops.md` IAM 표 · 선택 필드 추가(MINOR) | `09-retrieval-agent.md` · `05-contracts.md` |
| τ·`low_evidence` 0.5·토큰 예산·호출 상한·라우터 모델 유지 기준 | Q12 · Q16 | 골든셋으로 정해 `config/thresholds.yaml` | `09-retrieval-agent.md` |
| 도구 Lambda·Runtime의 `kg/presence.json` 읽기 권한 · NetworkX가 필요한 알고리즘이 있는지 | Q13 | `13-infra-security-ops.md` IAM 표에서 정함 | `08-graph.md` |
| Cedar 문법·`cognito:groups` 직접 비교·Gateway·Policy CDK 지원·Gateway 도구 이름 구분자 `___`·호출자 claim 전달·Pre-token 트리거·도구 7종 출력 스키마 전문 · MCP 서버 클래스 | Q13 | 정책 엔진 검증·`cdk synth` 1회·허용/거부 시험(배포 뒤 사람) · `mcp` 버전 고정 후 import 확인 | `09-retrieval-agent.md` · `05-contracts.md` · `11-web.md` · `10-graphrag-review.md` |
| Guardrails Standard tier·프로파일 `apac.guardrail.v1:0`·근거 일치 임계 0.7 · Memory 장기 추출 지연·SUMMARIZATION 내용·과금 | Q14 | 골든셋 정상 질문 차단 0으로 보정 · 문서 확인 + 기록만 모드 | `09-retrieval-agent.md` · `10-graphrag-review.md` |
| promptfoo 설정 형식·`rqa_test` 전용 KB 소스 · 파싱 골든셋 문서 6~8개를 공개 리포에 넣어도 되는지 | Q16 · Q07 전 | 형식은 단위 테스트, 실행은 사람 · 출처별로 사람이 확인 | `12-eval.md` · `15-test-strategy.md` |
| M2M 토큰 경로 `rqa/ci-cognito`로 Runtime 호출 · cdk-nag 규칙 묶음·예외·`prodlike` 키 이름 · arm64 러너 필요 여부 | Q17 배포 뒤 | `--target runtime` 1회(사람) · `cdk synth` 결과 | `12-eval.md` · `13-infra-security-ops.md` |
| `/aidlc`의 active intent가 하나뿐이라 번갈아 열기가 되는지(추정) | 두 번째 intent | `aidlc/spaces/default/intents/active-intent`와 `/aidlc --status`로 확인 | `14-delivery-plan.md` |
| 전문가가 근거로 든 받은 원문의 결정 기록(형태소 분석 메모·버린 라우팅 대안·중복 접기 기준) | 해당 작업 설계 단계 | `docs/inputs/reference/`에서 확인(이 세션은 읽지 않았음) | `10-graphrag-review.md` |
| 서울 제공·요금·한국어 품질·라이선스(프리뷰 기능·AgentCore Evaluations·S3 Tables·Strands Evals·실험 도구) | 각 R·X 시작 전 | 공식 페이지를 다시 본다(받은 14는 2026-12-03·04 조사 기준). 서울에 없으면 도쿄에서 실험만 | `01-requirements.md` · `12-eval.md` · `14-delivery-plan.md` |
| 비교 KB·관리형 대안의 사실(Neptune 최소 과금·Bedrock KB GraphRAG 서울 제공·Aurora Apache AGE·`pg_bigm`·`pg_trgm` 지원) | 6.1절 다시 볼 조건을 넘을 때 | 공식 문서 | `10-graphrag-review.md` |
| 시작값 수치(문턱값 전부·`size.drop_ratio` 0.5·차단 20%·0.8·0.5·70%·0.95·20%·`revision_chain` 한도 등) | 해당 측정 작업 | 실측 후 조정, 바꾸면 값과 이유를 `docs/worklog.md`에 | `01-requirements.md` · `06-collect-dates.md` · `08-graph.md` |

## 6. 사람이 정할 것 통합

근거: 기준선 문서 01~15의 "열린 질문"(OQ)·"보강 제안(결정 필요)"과 `10-graphrag-review.md` 5절(19행). 같은 질문이 여러 문서에 있으면 한 행으로 합치고 출처를 모두 적었다. 표는 루트 `DECISIONS-NEEDED.md` 1절로 올렸고(이 문서에는 ID 색인만 둔다), 정해지면 `agent-docs/DECISIONS.md`에 D-번호로 기록한 뒤 행을 지운다.

- **구분**: 꼭 = 추천만으로 진행하면 안 되는 것(계약을 바꾸거나 덧붙이는 선택지·받은 문서끼리 어긋나 범위가 달라짐·정책·비용·공개 범위·권한 판단). 추천대로 = 사람 답이 없으면 추천대로 진행해도 되는 것. 이 분류는 이 문서의 판단이다.
- **언제까지**: 그 결정이 필요한 가장 이른 작업 ID. 정렬은 꼭 먼저, 그 안에서 작업 순서(P00 → P08 → Q01 → Q19 → R).
- **추천** 칸의 (판단)·(추정)은 받은 문서에 추천이 없어 이 문서가 단 것이다. 사람이 정하기 전의 추천은 구속력이 없다.
- 계약 이름·타입을 바꾸는 선택지는 추천하지 않았다(GR-05의 A안은 추천 없음). 정해진 뒤 영역 문서를 같은 PR에서 고친다(D-018).
- 사슬이 이미 정한 것은 표에서 뺐다(예 권한 경계 정책 생성 시점 = [2차] Q17, `13-infra-security-ops.md` 다른 곳 표).

**꼭 37건 · 추천대로 33건**

| 언제까지 | 꼭 | 추천대로 |
| --- | --- | --- |
| P00 전 | DN-01 · DN-02 | DN-38 · DN-39 · DN-40 · DN-41 |
| P02 전 | DN-03 · DN-04 · DN-05 · DN-06 · DN-07 | DN-42 · DN-43 · DN-44 · DN-45 |
| P03 전 | DN-08 | — |
| P04 전 | DN-09 · DN-10 | DN-47 |
| P05 전 | DN-11 · DN-12 · DN-13 · DN-14 · DN-15 | DN-48 · DN-49 · DN-50 · DN-51 |
| P06 전 | DN-16 · DN-17 · DN-18 · DN-19 · DN-20 · DN-21 · DN-22 | DN-52 · DN-53 · DN-54 · DN-55 · DN-56 |
| P07 전 | DN-23 · DN-24 | DN-57 · DN-58 |
| P08 전 | DN-25 | DN-59 · DN-60 · DN-61 |
| Q02 전 | DN-26 | DN-63 |
| Q06 전 | DN-27 · DN-28 | — |
| Q09 전 | DN-29 | — |
| Q10 전 | DN-30 · DN-31 · DN-32 | DN-64 · DN-65 |
| Q14 전 | DN-33 | — |
| Q17 전 | DN-34 · DN-35 · DN-36 | — |
| Q19 전 | DN-37 | — |
| P02 머지 뒤 | — | DN-46 |
| Q01 전 | — | DN-62 |
| Q11 전 | — | DN-66 |
| Q12 전 | — | DN-67 |
| Q15 전 | — | DN-68 |
| Q18 전 | — | DN-69 |
| R 작업을 정할 때 | — | DN-70 |

## 7. 사람이 확인할 것 통합

근거: `01-requirements.md` 8절 · `14-delivery-plan.md` 5·7절 · `15-test-strategy.md` 8절 · `13-infra-security-ops.md` 13절 · `12-eval.md` 3.7절. 표는 루트 `HANDOFF.md` 4절로 올렸다(이 문서에는 두지 않는다). 형식은 "할 일 → 체크 조건"(`HANDOFF.md`와 같음). 기존 `HANDOFF.md` ①~⑬(리포 시작·내 PC 준비)은 그대로 두고 아래를 덧붙인다. 에이전트는 AWS 호출·배포를 하지 않으므로 아래는 모두 사람이 로컬(WSL)에서 한다.

- 항목 33개: 작업 시점(P00 → P09 → Q → R·X)마다 "할 일 → 체크 조건" 한 줄. 정본은 `HANDOFF.md` 4절.

## 8. 열린 질문

받은 문서끼리 어긋나는데 우선순위 사슬로도 정해지지 않은 것은 6절 DN이 정본이다(이 문서가 스스로 정하지 않았다). 아래는 6절로 올리지 않은, 기준선 문서 사이의 정리 사항이다.

| # | 어긋남 | 임시 읽기 | 정할 곳 |
| --- | --- | --- | --- |
| OQ-1 | `/rqa/models/evaluate`: `05-contracts.md` 10.2절은 Q12에서 더한다고 적었고 `09-retrieval-agent.md`는 받은 05 §3.4대로 1차에 5개 파라미터를 함께 만들고 읽기는 Q12부터라고 적음 | `09`(받은 05 §3.4가 우선)대로 1차 생성, Q12부터 읽음 | 정리함: `05-contracts.md` 10.2절을 `09` 쪽 읽기로 고침 |
| OQ-2 | 권한 경계 정책 `rqa-boundary` 생성 시점: `03-architecture.md` 10절 OQ-3의 추천은 정책 생성 [1차] P01, `13-infra-security-ops.md`·`14-delivery-plan.md`는 [2차] Q17이고 P01은 만들지 않음 | 사슬(받은 12 #15)대로 [2차] Q17 | 정리함: `03-architecture.md` 1.2절·10절 OQ-3을 [2차] Q17로 고침 |
| OQ-3 | NFR 번호가 비어 있음: `01-requirements.md` 5절에 NFR-SEC-02·NFR-COST-02가 없다 | 번호를 채우지 않고 01의 26개를 추적 | `01-requirements.md`(번호는 추적용 색인이라 계약 아님) |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 추적표·위험 목록 | 단일 추적표 없음. 요구는 받은 01 §1, 위험·결정은 판단 목록·받은 14 §5에 흩어짐 | 기능 77·NFR 26·R 18을 한 곳에서 1:1 추적하고 RISK-nn을 이 문서에 모음 | D-018(설계 기준선), `01-requirements.md` |
| 위험 가능성 등급 | 받은 문서에 위험 등급 없음(`10-graphrag-review.md`는 보강안 심각도만) | 가능성(높음·보통·낮음)은 이 문서의 판단으로 표시 | 지어낸 사실을 받은 문서 사실처럼 쓰지 않기 위해 |
| 사람이 정할 것 | 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`): 동률이 정함 | 6절 DN-nn(루트 `DECISIONS-NEEDED.md`로 올림), 정해지면 D-번호 | `AGENTS.md` 4절 · D-018 |
| 확인할 것 | 받은 판단 C1~C10·받은 P09 날짜별 체크 | 7절 "할 일 → 체크 조건"(루트 `HANDOFF.md`로 올림). C7·C10은 해당 없음 | `02-resolutions.md` 4절 · `AGENTS.md` 3절 |
| 날짜·일정 | 받은 문서의 "12/7 확인" 같은 표기 | 작업 ID 기준("P09 전"·"Q17 전")으로 바꿔 씀 | `02-resolutions.md` 7절 |
| 보강 제안(결정 필요) | — | 6절 DN에 모은 결정(꼭 37 · 추천대로 33)은 모두 추천이고 이 문서가 계약을 바꾸지 않는다 | 계약 변경 금지(`AGENTS.md` 7절) |
| 보강 제안(결정 필요) | — | 영역 문서를 고치는 PR은 이 문서의 해당 행(요구 절·위험·확인 필요·DN)도 같은 PR에서 고친다 | 통합표가 영역 문서와 어긋나지 않게 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 1절 개수(기능 77·NFR 26·R 18)가 `01-requirements.md`와 계속 같은지 | 01을 고치는 모든 PR | ID를 다시 세어 이 문서를 01에 맞춤 |
| 1절 "기준선 문서와 절" 포인터가 영역 문서 개정 뒤에도 맞는지 | 영역 문서를 고치는 모든 PR | 같은 PR에서 절 번호를 고침(이 세션은 영역 문서의 절 제목을 보고 정함) |
| 4절 가능성 등급 | P05·P06 시작 전 | 사람이 다시 평가(받은 문서에 없는 판단) |
| 6절 추천의 (판단)·(추정) 표시 항목과 구분(꼭·추천대로) | 각 DN의 "언제까지" 전 | 사람이 `DECISIONS-NEEDED.md`에서 확인하고 정함 |
| 5절의 AWS·라이브러리 사실 | 5절의 각 작업 | 이 세션은 확인하지 않았다(받은 문서 기준). 공식 문서·실제 응답으로 확인 |
| 8절 OQ-1~OQ-3 문서 정리 | `14-delivery-plan.md` 개정·P00 | 해당 문서를 같은 PR에서 고침 |

## 수용 기준

- [ ] 1절 표가 F-ID 77개·NFR-ID 26개·R01~R18을 한 행씩 담고 `01-requirements.md` 4·5절과 ID·개수가 1:1이며 맨 위에 "빠진 것 0"이 적혀 있다.
- [ ] 1절 모든 행에 기준선 문서와 절·작업 ID·증거(S0~S9 또는 2차 증거)가 있다.
- [ ] 2절이 P00~P09·Q01~Q19마다 요구 ID를 적고 "요구 없는 작업 0 · 작업 없는 요구 0"을 확인했다.
- [ ] 3절이 `05-contracts.md` 2절 목록과 10.1절 15행, 데이터 모델 계약을 모두 담고 계약 이름이 기준선과 글자까지 같다.
- [ ] 4절 RISK-01부터 번호가 이어지고 모든 행에 영향·가능성·완화·작업 ID·출처가 있으며 가능성이 판단이라고 밝혔다.
- [ ] 5절이 기준선 문서 01~15의 "확인 필요" 표를 작업 ID 순으로 모두 담았다.
- [ ] 6절이 기준선 문서 01~15의 열린 질문·보강 제안(결정 필요)과 `10-graphrag-review.md` 5절 19행을 빠짐없이 담고, 칸 순서·"꼭 n건 · 추천대로 n건"·정렬 규칙을 지켰다.
- [ ] 7절이 사람이 하는 확인을 "할 일 → 체크 조건"으로 담았다.
- [ ] 새 계약을 만들거나 이름을 바꾸지 않았고 일정 약속·실제 계정 ID·ARN·`REF…` 코드·해커톤·Kiro·AI-DLC v1 전제가 없다.
- [ ] `npx --yes markdownlint-cli2@0.24.2 "agent-docs/design/16-traceability.md"` 오류 0.
