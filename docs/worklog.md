# 작업 로그

운영 기록은 이 파일 하나다(D-024). 측정값 · 시작값 변경 · 실험 결과 · 배포 확인 수치를 적는다. 한 일은 `CHANGELOG.md` · `agent-docs/PROGRESS.md`에 적는다.

## 쓰는 법

| 규칙 | 내용 |
| --- | --- |
| 덧붙이기만 | 아래 "기록"의 맨 끝에 한 건씩 더한다. 앞 기록은 고치지 않는다 |
| 한 건 | 제목 줄 `## YYYY-MM-DD HH:MM · S{n}`(실행한 때, 단계 코드 S0~S9) + 4칸(배경 · 작업 · 결과 · 후속) 순서대로. 형식은 `agent-docs/design/13-infra-security-ops.md` 11절 |
| 결과 | 수치로 쓴다. 시작값(`config/thresholds.yaml`)을 바꿨으면 키 · 값 · 이유를 후속에 |
| 실험 | 이 파일의 "실험" 표에 실행 한 번 = 한 줄. 표 머리는 첫 실험이 만든다(`agent-docs/design/17-experiments.md` 7절) |
| 공개 리포 | 계정 ID · ARN · 실제 리소스 이름 · 비밀값 · 회사 정보를 쓰지 않는다(`AGENTS.md` 3절) |
| 검사 | `tests/unit/repo/test_worklog.py`가 제목 줄과 4칸 순서를 본다(`make test`) |

한 건 예시(값은 가짜다):

```markdown
## YYYY-MM-DD HH:MM · S4
- 배경: KB 숫자 필터 + HYBRID 0건
- 작업: 필터를 도구 후처리로, 후보 30 → 60
- 결과: 자기 검색 통과 수, 기관별 질의 통과 수(수치로)
- 후속: thresholds.yaml search.retrieve_n = 60
```

## 기록

## 2026-12-06 14:00 · S9

- 배경: Q13 도구 Lambda·Gateway·Policy 구현(D-163). 배포 전
- 작업: 시작값 추가, MCP 왕복(프로세스 안 서버)으로 도구 10종 호출 경로 실행(`tests/unit/agent/test_tools_gateway.py`)
- 결과: 로컬 도구와 같은 봉투·이름(경로 확인용, 실측 아님). Gateway 실제 지연은 배포 뒤(H-179)
- 후속: thresholds.yaml 새 키 agent.tool_timeout_s = 15(MCP 한 호출 읽기 제한, 도구 Lambda 제한 20초 안: KB 5 + SQL 5 + 리랭크 2 + 여유)

## 2026-12-06 13:00 · S8

- 배경: Q14 Guardrails G1·G2·Memory 구현(D-142~D-144). 실제 가드·Memory 호출 전(가짜 어댑터)
- 작업: 시작값 추가, 가짜 데이터로 골든·표본 + 가짜 말뭉치 질문 65개를 근거 일치 차단을 켠 채 실행(`tests/unit/agent/test_q14_guard_memory.py`)
- 결과: 가드 차단 0, G2를 거친(답이 나온) 44개의 가짜 근거 일치 점수 최소 0.94(규칙 기반 가짜 점수, 실측 아님). 실측 전 가짜 말뭉치 질문 1개가 0.69로 막혔던 원인은 가짜 조합의 머리말 단어였고 가짜 점수에서 뺌
- 후속: thresholds.yaml 새 키 guardrails.grounding_min = 0.7(09 11.1 시작값) · guardrails.grounding_enforce = false(기록 먼저) · guardrails.timeout_s = 3 · guardrails.max_source_chars = 100000 · max_query_chars = 1000 · max_answer_chars = 5000(한도 확인 필요) · memory.max_turns = 3 · memory.timeout_s = 2. 실측은 H-135 · H-138

## 2026-12-06 13:00 · S7

- 배경: Q16 평가 지표 전부·promptfoo 인젝션 세트 구현(D-145~D-147). 실제 모델·promptfoo 실행 전
- 작업: 시작값 추가, 가짜 데이터로 보고서·인젝션 경로 실행(`make eval-qa GOLD=tests/unit/fixtures/qa_sample.jsonl SPLIT=all FAKE=1 YES=1` · `make eval-injection`)
- 결과: 가짜 말뭉치·규칙 모델 기준 8문항 r10_strict 0.8 · mrr10_strict 0.7 · cand_recall_strict 0.8 · clause_key_acc 0.8 · graph_cite_rate 0.1429 · explore_token_ratio 0.0349 · 인젝션 25건 통과 23 · 실패 0 · 건너뜀 2(Q13 방어층)(경로 확인용 값, 실측 아님)
- 후속: thresholds.yaml 새 키 eval.compare.min_discordant = 4(갈리는 문항 4개 이하는 유의하지 않음, 12 9.1) · eval.compare.alpha = 0.05 · eval.wilson_z = 1.96(95% 구간) · eval.lang_cells_min_items = 50(D-103). 실측은 H-141 · H-142 · H-47

## 2026-12-06 13:00 · S5

- 배경: Q10 그래프 TBox·간선 4종 구현(D-151~D-153). 실제 적재·모델 호출 전
- 작업: 시작값 추가·이동, 가짜 간선으로 표본 판정 경로 실행(`tests/unit/eval/test_kg_sample.py`: 가짜 `REFERENCES` 38개 → 층 3개 순환 추출)
- 결과: 가짜 판정 17/20 → `more`, 10건 더 27/30 → `enable`, 해석 성공률 0과 1 사이(경로 확인용 값, 실측 아님). 시점 픽스처 11종 전부 TBox 게이트 0건(`tests/unit/glue/test_kg_gate_fixtures.py`)
- 후속: thresholds.yaml 새 키 kg.presence_ttl_s = 300 · kg.about_max_topics = 3 · kg.about_max_calls = 400(kg-propose 한 실행의 모델 호출 상한, 실측 전 시작값) · kg.about_text_max_chars = 4000(compare.text_max_chars와 같게) · kg.gate.references_precision = 0.9 · kg.gate.about_precision = 0.8(08 13.2 시작값). tools.revision_max_depth는 지우고 kg/kg_schema.yaml defaults.revisionMaxDepth = 20으로 옮김(D-153 ③)

## 2026-12-06 12:00 · S7

- 배경: Q12 Strands Graph 6노드 + 호출 예산 구현(D-133~D-135). 실제 모델 호출 전
- 작업: 시작값 추가, 가짜 데이터로 라우터 재현율 경로 실행(`make eval-qa GOLD=tests/unit/fixtures/qa_sample.jsonl SPLIT=all FAKE=1`)
- 결과: 가짜 말뭉치·규칙 모델 기준 `expected_tools`가 있는 3문항 `router_recall` 0.8333 · `router_ok_rate` 0.6667(경로 확인용 값, 실측 아님)
- 후속: thresholds.yaml 새 키 agent.max_tokens_total = 120000(골든 평균 × 3 실측 전 시작값) · agent.max_research = 2 · agent.max_evaluate_calls = 2 · agent.max_node_executions = 8 · agent.llm_timeout_s.evaluate = 10. agent.max_llm_calls 12는 그대로(노드별 몫만 질의 2 · 라우터 4 · 평가 2 · 조합 3 · 여유 1). 실측은 H-121 · H-122

## 2026-12-06 11:30 · S6

- 배경: Q11 검색 품질 구현(D-130~D-132). 리랭크는 코드만 있고 실측 전
- 작업: 시작값 변경과 추가, 가짜 데이터로 비교 경로 실행(`make eval-rerank GOLD=tests/unit/fixtures/qa_sample.jsonl FAKE=1 FAIL_EVERY=3`)
- 결과: 가짜 KB·가짜 리랭커 기준 7문항 r@5 0.5714 → 0.5714, `rerank_fallback` 2/6 = 0.3333(경로 확인용 값, 실측 아님)
- 후속: thresholds.yaml search.rerank.enabled = true(Q11 기능 켬, 리랭크 어댑터가 있을 때만 돈다) · 새 키 search.rerank_timeout_s = 2 · search.rerank.query = original · search.rerank.retries = 1 · search.rerank.doc_chars = 6000. 실측은 H-115 · H-116
