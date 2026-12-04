# P08 — 평가 (골든셋 형식 · 평가 스크립트 · LLM 채점)

**사람용 메모(앞)**
- 의존: P06 머지(에이전트 CLI·compose_output). P03의 결과 CSV 함수도 쓴다. P07과 병렬 가능.
- 골든셋 **정답은 사람이 검수**한다. 세션은 형식·검사·실행기만 만든다. 문항을 지어내지 않는다.
- 참조 목록 CSV는 저장소에 넣지 않는다. 날짜 골든셋은 동률 PC에서만 손 답과 대조한다.

```text
너는 이 저장소(rqa)의 평가 담당 개발자다. 이번 세션의 목표는 1차 평가 도구를 만드는 것이다: 골든셋 3종(Q&A · 날짜 · 파싱)의 파일 형식과 검사기, Q&A 골든셋 실행기(r@5 · 인용 정확도), LLM 채점 스크립트 1개(정확성 · 근거성), 날짜 골든셋 대조 스크립트. 결과는 파일과 Aurora app.eval_run · app.eval_item에 남긴다. AWS 자격 증명은 없으므로 가짜 모델·가짜 에이전트로 테스트한다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- CLAUDE.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md
- docs/inputs/design/04_contracts.md   ← compose_output, 결과 CSV
- docs/inputs/design/11_eval_ops.md   ← 이번 세션의 정본(골든셋 형식·지표·채점 기준·1차 범위)
- docs/inputs/design/03_data_model.md (app.eval_run · eval_item)
- P06의 agent.cli, P03의 results 모듈, P04의 report.json

## 범위
할 것
- tests/golden/qa/ 형식(11 문서대로: qid · type · agency · q_ko · q_en · gold[{doc, clause_key, page, quote}] · alt_gold · split 등)과 JSON Schema, 빈 틀 파일(자리표시 1행, status: draft).
- tests/golden/check_gold.py: 정답 인용문이 원문(meta.clause 또는 parsed/ 조항 본문)에 실제로 있는지 검사, 통과 문항만 점수에 넣도록 목록을 냄.
- eval/run_qa.py: 문항마다 에이전트 호출(로컬 CLI 또는 API, 포트 뒤로) → r@5(정답 조항이 상위 5에 있나) · 인용 정확도(답 인용이 gold 조항과 맞나) 계산, 엄격·관대(alt_gold) 두 점수. dev/test 분할 존중.
- eval/judge.py: LLM 채점(정확성 · 근거성) — 채점 모델 ID는 설정에서, 프롬프트는 eval/prompts/에, 출력은 구조화 JSON. 채점 기준표는 11 문서대로.
- eval/run_dates.py: 결과 CSV와 날짜 골든셋(사람 손 답 CSV, 저장소 밖 경로 인자)을 대조 — 날짜 일치 + date_snippet이 받은 원문에 있는지, check_needed 적절성.
- 파싱 골든셋 형식(tests/golden/parse/): 정답 칸(조항별 clause_key·경계·본문·표 개수 등 11·07 문서대로)과 대조 함수(조항 수 일치·경계). CI 게이트는 만들지 않는다.
- 결과 저장: 로컬 JSON(eval/results/{run_id}.json, git 제외) + Aurora app.eval_run · eval_item(Data API 어댑터, 테스트는 가짜).
- make eval-qa · make eval-dates · make check-gold 대상.
- 단위 테스트: 지표 계산(손으로 계산한 작은 예와 일치), check_gold 통과·탈락, 채점 JSON 파싱, 날짜 대조.
하지 않을 것
- 언어별·유형별 지표 전부, MRR·r@30 외 확장 보고서, 신뢰구간·검정, promptfoo 인젝션 세트, CI 평가 게이트, 그래프 사용률(모두 2차)
- 온라인 평가(3차), 평가 대시보드 화면(2차)
- 골든셋 문항·정답 지어내기, 참조 목록 파일 커밋

## 작업 목록
1. 11 문서의 1차 지표·형식을 10줄 이내로 제시
2. 골든셋 3종 스키마 + 빈 틀 + 스키마 테스트
3. check_gold.py + 테스트
4. 지표 함수(r@5 · 인용 정확도, 엄격·관대) + 손 계산 테스트
5. run_qa.py(에이전트 포트) + 가짜 에이전트 테스트
6. judge.py(LLM 포트, 구조화 출력) + 테스트
7. run_dates.py + 파싱 골든셋 대조 함수 + 테스트
8. 결과 저장(파일 + Aurora 어댑터) + make 대상
9. make lint · test · contracts

## 지킬 규칙
- 골든셋 칸 이름과 지표 정의를 11 문서와 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다.
- 정답은 사람이 확정한다. 코드가 정답을 만들거나 고치지 않는다.
- 계정 ID·리전·모델 ID 하드코딩 금지. 실제 AWS·모델 호출 금지(가짜로 테스트).
- 외부 사이트 호출 금지. 비공개 데이터 파일은 경로 인자로만 받고 저장소에 두지 않는다.
- 테스트와 함께, 작은 커밋, 브랜치 p08-eval, PR 1개.

## 끝났다는 증거
- make test → 지표·check_gold·채점 파싱·날짜 대조 테스트 통과
- make check-gold GOLD=tests/unit/fixtures/qa_sample.jsonl → 통과·탈락 문항 목록 출력
- make eval-qa GOLD=tests/unit/fixtures/qa_sample.jsonl FAKE=1 → r@5·인용 정확도(엄격·관대)가 든 결과 JSON
- make eval-dates CSV=tests/unit/fixtures/results.csv GOLD=tests/unit/fixtures/dates_gold.csv → 행별 일치·불일치 표

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일  2. 못 한 일  3. 설계 문서와 다르게 한 곳  4. 다음 세션에 넘길 것(WSL에서 실제로 돌릴 명령, 채점 비용 주의)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: 인용문 존재 검사를 통과한 문항만 점수에 들어가는가, 채점 모델이 설정 값인가.
- 머지 후 WSL에서 골든셋 검수 → `make eval-qa` → 수치를 "단계별 수치 기록 틀"에 기록(P09 S9).
