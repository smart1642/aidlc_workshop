# P10 — 2차 백로그 (PR 단위)

결론: 2차는 1차 계약(ID·스키마·폴더·API)을 **바꾸지 않고 덧붙이기만** 한다. 프롬프트 전문 대신 이 목록을 쓰고, 세션을 열 때 P0N 프롬프트 틀(역할·먼저 읽을 파일·범위·규칙·증거·보고)에 아래 한 행을 채워 넣는다. 순서는 위에서 아래가 기본이고 "의존"이 우선이다. 범위는 브리프 3절의 2차 칸.

| ID | 목표 | 읽을 문서 | 끝났다는 증거 | 의존 |
|---|---|---|---|---|
| Q01 | 사유 요약: LLM 요약 + 인용 대조(8자 이상, 원문 글자 그대로) + 별도 검증 호출(CORRECT·WRONG·UNSURE) → reason_summary·reason_quote | 06_collect · 04_contracts | 인용 대조 통과율 측정값 · WRONG은 버려지고 UNSURE는 check_needed=unsure | P03 |
| Q02 | 가짜 개정·차단 대응 전부(급감 20%·조용한 정정 `.r2`·과거 해시 찾기·연속 실패 백오프) | 06_collect | 규칙별 단위 테스트 · 표본 재실행 시 가짜 새 판 0 | P02 |
| Q03 | Playwright Lambda(컨테이너, 폰트·wait_for) | 06_collect · 05_iac_cdk | 브라우저 필요 기관 1건씩 자동 수집 | P02 |
| Q04 | 247건 전체 날짜 식별 + EventBridge Scheduler 일정 실행 | 06_collect | 247행 CSV · 기관별 추출률·걸린 시간 기록 | P03·Q02 |
| Q05 | Harness 수집 에이전트(SF invokeHarness, 실패 시 AI 보완) | 06_collect · 09_tools_agent | 12/9 CDK 1회 배포 성공 시에만 · 보완 결과 manual과 구분 표시 | Q03 |
| Q06 | 파싱: 스캔 쪽 Textract(SF 비동기, `_ocr/` 재사용) · 표 규칙 전부 | 07_parse_ingest | 스캔 섞인 PDF 골든셋 통과 · 스로틀 시 동시 수 낮춤 | P04 |
| Q07 | parse-ci(GitHub Actions, AWS 없이 파싱 골든셋 회귀) + 일반 규칙 대체 경로 | 07_parse_ingest · 11_eval_ops | 기준 미달 PR이 실패 | P04·P08 |
| Q08 | 적재: Map B(조항 비교·`clause_change`) + Glue 3종 분리(kg-propose·abox-load·curated-build) | 07_parse_ingest · 08_graph | 판 2개 문서의 change_type 산출 · rqa-load와 같은 결과(지문 대조) | P05 |
| Q09 | 적재 게이트 전부(10% 감소 보류 · 지문 · 일일 한도) + 개정 알림 SNS + 무효화 | 07_parse_ingest · 11_eval_ops | 게이트별 테스트 · 실질 변경 있을 때만 메일 | Q08 |
| Q10 | 그래프: YAML TBox + tbox.py 지도, 간선 ISSUED_BY·REPLACES·REFERENCES·ABOUT(리허설 기준 통과분만), 판 유효 구간 전부 | 08_graph | 적재 게이트 0건 · REFERENCES·ABOUT 표본 정밀도 기록 | Q08 |
| Q11 | 검색: 도쿄 Cohere 리랭크(폴백 포함) · 번역 질의 튜닝 · 중복 접기 · codes 필터 | 09_tools_agent | 리랭크 앞뒤 r@5 비교 · rerank_fallback 비율 기록 | P06 |
| Q12 | 에이전트: Strands Graph 6노드(질의 처리·라우터·평가·조합·인용 검증·사람 확인) + 호출 예산 | 09_tools_agent | 질문 유형 4종 각 1개 인용 답 · 라우터 재현율 측정 | P06·Q11 |
| Q13 | 도구 10종 Lambda 2개 + Gateway(MCP) + Policy(Cedar) | 09_tools_agent · 05_iac_cdk | 도구마다 정상·0건 1회 · 허용·거부 시험 기대대로 | Q12·Q10 |
| Q14 | Guardrails(Standard) · Memory | 09_tools_agent | 골든셋 정상 질문 차단 0 · 대화 이어가기 1회 | Q12 |
| Q15 | 웹 2차: 조항 뷰어·개정 비교·검토함·평가 대시보드·수집 결과 화면·관리 | 10_web | 화면별 E2E 1회 · 접근성 메모 항목 확인 | P07·Q08 |
| Q16 | 평가 지표 전부(언어별·유형별·엄격/관대·MRR·r@30·신뢰구간·검정) + promptfoo 인젝션 + 그래프 사용률 | 11_eval_ops | 보고서에 지표 전부 · 인젝션 세트 20~30개 결과 | P08·Q12 |
| Q17 | GitHub Actions CI/CD(OIDC 역할, PR: gitleaks·synth+cdk-nag·parse-ci / main: 배포·평가 게이트) + 권한 경계 | 05_iac_cdk · 11_eval_ops | PR 검사 통과 · main 평가 기준 미달 시 릴리즈 멈춤 | Q07·Q16 |
| Q18 | ObservabilityStack(대시보드·알람) + 운영 멈춤 장치 전부(result_code·잠금) + 반출 스크립트 | 05_iac_cdk · 11_eval_ops | 알람 1회 발생 시험 · 반출 1회 실행 | P05·P06 |
| Q19 | 패턴 승인 화면(date_rules 초안 검토) | 06_collect · 10_web | 화면에서 승인 → PR 후보 생성 | Q15 |

메모
- 3차(후보 탐색·A2A·S3 Tables 이력·비교 KB·모델 비교·온라인 평가·로컬 비용 레이어)는 이 목록에 넣지 않는다.
- 리허설에서 "가능하면" 범위로 현장 포함 여부를 정하는 항목(REFERENCES·ABOUT·라우터 모델·Harness)은 a9_08 결정 대기 표의 기준을 따른다.
