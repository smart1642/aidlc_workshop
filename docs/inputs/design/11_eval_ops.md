# 11 평가·운영 (eval · ops) — 요소별 설계

한 줄 목적: 골든셋으로 검색·답·날짜를 숫자로 재고, 리허설 값으로 기준을 고쳐 가며, 2차에 CI 게이트·관찰·운영 멈춤 장치를 덧붙인다.

| 이 문서로 정하는 것 | 정하지 않는 것 (정본) |
|---|---|
| 골든셋 3종(Q&A·날짜·파싱)의 파일 형식과 만드는 절차, `check_gold`, 평가 스크립트 명세, LLM 채점 루브릭(채점 프롬프트는 명세), 지표 정의, 결과 저장, 1차 최소 평가 순서 / 2차 CI 게이트·promptfoo·대시보드·알람·result_code·작업 로그·DB 변경 절차, 테스트 폴더, S0~S9 요약과 기준 고치는 법 | `app.eval_*` DDL(03), GitHub Actions·CloudWatch CDK(05), 평가 대시보드 화면(10), 에이전트 동작(09) |

- 관련 결정: 운영-R3·R7·R10~R16·R19, 적재-R14, 에이전트-R11·R12·R18, 수집-R15.
- 먼저 읽을 문서: `_brief.md` 3·4절 → `06_collect.md` §10 → `09_tools_agent.md` §4 → 이 문서.
- 표기: `(확인)` 원문, `(제안)` 이 문서가 정함, `(확인 필요)`, 숫자는 `시작값(추정)`.

---

## 0. 한눈에

```
[1차] Q&A 골든셋 10~20(답 없음 2~3) + 날짜 골든셋 20 → check_gold → kb_smoke → r@5·인용 정확도
      → LLM 채점(정확성·근거성) → 날짜 대조 → 결과: eval/out/*.json + app.eval_run·eval_item
[2차] 지표 전부(언어별·유형별·엄격/관대·r@30·MRR·doc@5) · 파싱 골든셋 + parse-ci · promptfoo 인젝션
      · CI 게이트(main 머지·수동) · 대시보드·알람 · result_code · 작업 로그 · DB 변경 절차
[3차] 온라인 평가(AgentCore Evaluations, 실트래픽 10%)
```

---

# 1차 절

## 1. 골든셋 3종 [1차·2차]

| 골든셋 | 1차 | 위치(제안) | 커밋 |
|---|---|---|---|
| Q&A | 10~20문항 + 답 없음 2~3 | `tests/golden/qa/qa_gold.yaml` | O(공개 문서 인용) |
| 날짜 | 20건 | `tests/golden/dates/dates_gold.csv` | 확인 필요(참조 목록에서 출발 → 동률 확인) |
| 파싱 | 2차(1차는 `sources.yaml`의 `expected_clauses`만) | `tests/golden/parse/` | O |

- 정답 문서는 모두 표본(06 §2) 안에서 고른다(수집-R12).
- S3 사본 `eval/goldenset/`(백업, 확인).

### 1-1. Q&A 골든셋 형식 (운영-R15)

```yaml
- qid: Q001
  type: clause_search          # clause_search | revision_history | agency_compare | impact | no_answer
  agency: [EMA]                # 정답 기관(기관 비교는 여러 개)
  as_of: null                  # 시점 질의면 YYYY-MM-DD (제안 칸)
  q_ko: "EMA GMP 5장의 교차 오염 방지 요건은?"
  q_en: "What are the cross-contamination prevention requirements in EU GMP Chapter 5?"
  gold:
    - {doc: EU-GMP-P1-CH5, clause_key: "EMA/GMP-P1-Ch5/5.18", page: 4, quote: "…원문 그대로…"}
  alt_gold:                    # 관대 채점용(같은 내용 다른 조항)
    - {doc: EU-GMP-P1-CH5, clause_key: "EMA/GMP-P1-Ch5/5.19", page: 4, quote: "…"}
  reference_answer: "…한두 문장…"   # LLM 채점 참고용 (제안 칸)
  split: dev                   # dev | test
  status: draft                # draft | verified
```

| 규칙 | 내용 |
|---|---|
| 정답 판정 | 결과 조항의 문서가 `gold[].doc` 중 하나 + 조항 본문에 `quote`가 들어 있음(엄격). `alt_gold` 포함은 관대 |
| 답 없음 | `type: no_answer`, `gold: []` → `cannot_answer = true`가 정답 |
| 분할 | 20문항이면 dev 14 · test 6(유형별 최소 1). 설정 고르기는 dev, 발표 수치는 test |
| 유형 분포(1차) | 조항 검색·개정 이력 위주(1차 도구 3개 범위). 기관 비교·영향도는 2차에 늘림 |

### 1-2. 날짜 골든셋 형식 (제안 칸, 수집-R15·운영-R15)

| 칸 | 뜻 |
|---|---|
| `site_code`, `url` | 결과 CSV와 같은 키 |
| `kind` | 사람이 판정한 종류 |
| `enacted_date`, `effective_date`, `revised_date` | 사람이 원문에서 읽은 값(없으면 빈 값) |
| `expected_check_needed` | 확인 필요가 맞는 경우 그 코드(예 `list_page`) |
| `snippet` | 사람이 근거로 본 원문 문구 |
| `raw_key` | 사람이 본 원문 `raw/…` 키(같은 파일인지 대조) |
| `annotator`, `checked_at`, `note` | 기록 |

### 1-3. 만드는 절차

| # | Q&A | 날짜 |
|---|---|---|
| 1 | 표본의 규정 문서에서 Claude가 초안(질문·정답 조항·quote) — `status: draft` | 표본에서 기관별 2~3건 고르기(참조 목록 247행은 후보 고르기에만, 로컬에서) |
| 2 | 사람이 원문(`parsed`·뷰어)에서 quote를 글자 그대로 확인·수정 | 사람이 원문(raw)을 열어 날짜·문구를 손으로 적음 |
| 3 | `check_gold` 통과 → `status: verified` | `check_gold --dates` 통과 |
| 4 | dev/test 나누기(유형별 test 최소 1) | — |
| 5 | PR로 커밋(정답 검수 = 사람 몫, 운영-R9) | 커밋 여부는 동률 확인 |

## 2. `check_gold` [1차] (운영-R15)

- `tests/golden/check_gold.py --qa tests/golden/qa/qa_gold.yaml [--dates tests/golden/dates/dates_gold.csv] [--source aurora|parsed]`

| 검사 | 규칙 |
|---|---|
| Q&A quote 존재 | `gold[].clause_key`의 조항 본문(기본: `as_of` 유효 판, 없으면 현행)에 `norm(quote)`가 들어 있는가. `norm`은 인용 검증과 같은 함수(`agent/verify.py`의 정규화, 09 §4) |
| Q&A 형식 | 필수 칸·`type`·`split` 값, `qid` 중복 없음 |
| 날짜 snippet | `raw_key` 원문 텍스트(06 §5-1 해시용 텍스트와 같은 추출)에 `snippet`이 들어 있는가 |
| 날짜 형식 | `YYYY-MM-DD`, 달력 검사 |
| 출력 | `eval/out/check_gold_{date}.json` `{passed: [qid], failed: [{qid, reason}]}` + 표준 출력 요약 |
| 효과 | 통과한 문항만 점수에 넣는다. 탈락 비율 20% 초과면 문항부터 고친다(대응표 S9) |

## 3. 평가 스크립트 명세 [1차]

### 3-1. `eval/run_qa.py`

```
python eval/run_qa.py --golden tests/golden/qa/qa_gold.yaml --split dev|test|all \
  --target local|runtime --run-id eval-2026-12-08-01 [--no-grade] [--profile rehearsal]
```

| 항목 | 내용 |
|---|---|
| `--target local` (1차 기본, 제안) | 개발자 자격 증명으로 `agent/` 코드를 프로세스 안에서 실행(배포된 Runtime과 같은 코드·같은 KB·Aurora). Cognito 토큰 불필요 |
| `--target runtime` | 2차: Cognito M2M 토큰(`rqa/ci-cognito`)으로 배포 Runtime 호출(에이전트-R13) |
| 순서 | ① `check_gold` 통과 문항만 → ② 검색 평가(§3-2) → ③ 답 평가(문항마다 에이전트 1회, SSE `final` 수집) → ④ LLM 채점(§4) → ⑤ 지표(§5) → ⑥ 저장(§6) |
| 동시 실행 | 1(스로틀·비용) |
| 비용 가드 | 실행 전 문항 수 × 예상 호출 수를 출력, `--yes` 없으면 멈춤(제안) |

### 3-2. 검색 평가 방법

- 문항마다 질의 처리 노드를 1회 돌려 `QueryPlan`을 얻고, 에이전트와 같은 인자로 `search_clauses(top_k=5)`를 직접 부른다(라우터 거치지 않음) → 상위 5조항.
- 기관 비교 문항은 하위 질문마다 따로 부르고 합친다.

### 3-3. `eval/run_dates.py`

```
python eval/run_dates.py --golden tests/golden/dates/dates_gold.csv \
  (--run-id <collect run_id> | --csv <결과 CSV 파일>) [--ref-list <로컬 참조 목록 CSV>] --out eval/out/dates_{run}.json
```

| 항목 | 내용 |
|---|---|
| 결과 읽기 | `rqa_common.collect_result.rows_for_run`(06 §10) 또는 내려받은 CSV |
| 날짜 일치 | 칸별(`enacted`·`effective`·`revised`) 완전 일치. 골든이 빈 값이면 결과도 빈 값이어야 일치 |
| 근거 확인 | 결과 `date_snippet`이 같은 원문(`raw_key`)에 글자 그대로 있는가 |
| 확인 필요 적절성 | 골든 `expected_check_needed`와 결과 `check_needed` 비교 |
| 참조 목록(선택) | 파일 이름이 같을 때만 `ref_enfc`·`diff_vs_ref` 채움. 참고 칸, 점수 아님. 참조 목록 파일은 커밋하지 않음 |

## 4. LLM 채점 루브릭 [1차]

- 모델 `/rqa/models/grader`(Opus 5.5). temperature 0. 채점 프롬프트 전문은 `prompts/grader.md`(다른 작성자) — 여기서는 명세.

| 항목 | 척도 | 0 | 1 | 2 |
|---|---|---|---|---|
| 정확성 `correctness` | 0~2 (제안) | 정답과 어긋나거나 핵심 누락 | 일부 맞음·핵심 일부 누락 | 정답의 핵심을 모두 맞게 |
| 근거성 `groundedness` | 0~2 (제안) | 인용 원문이 주장을 받치지 않음 | 일부 문장만 받침 | 모든 주장이 인용 원문으로 받쳐짐 |

| 채점 프롬프트 명세 | 내용 |
|---|---|
| 역할 | 규제 Q&A 채점자 |
| 입력 변수 | `question`, `reference_answer`, `gold_quotes[]`, `answer`, `cited_texts[]`(인용 조항 원문) |
| 규칙 | 근거성은 `cited_texts`만 보고 판단(채점자 지식 금지) · 정확성은 `reference_answer`·`gold_quotes` 기준 · 표현 차이는 감점하지 않음 · 날짜·숫자 틀림은 정확성 0 |
| 출력 형식 | JSON `{correctness: 0|1|2, groundedness: 0|1|2, unsupported_claims: [str], rationale: str(200자 이하)}` |
| 금지 | 출력 밖 텍스트 · 답을 다시 쓰기 · 점수 사이 값 |
| 코드가 하는 것 | 답 없음 문항(`no_answer`)과 `cannot_answer = true` 답은 LLM을 부르지 않고 코드로 채점(§5) |

## 5. 지표 정의 [1차]

| 지표 | 정의 | 대상 |
|---|---|---|
| r@5 | 답이 있는 문항 중, 검색 상위 5조항 안에 엄격 정답(§1-1)이 하나 이상 있는 비율 | 검색 |
| r@5 관대 | 같은 정의, `alt_gold` 포함 | 검색 |
| 인용 정확도 | 답이 있는 문항의 `final.citations` 전체 중 엄격 정답 조항(문서 + quote 포함 조항)인 비율 (제안: 관대도 같이) | 답 |
| 정답 인용률 | 답이 있는 문항 중 인용에 엄격 정답이 하나 이상 있는 비율 | 답 |
| `cannot_answer` 적절성 | (답 없음 문항에서 `cannot_answer = true` 수 + 답 있는 문항에서 `false` 수) ÷ 전체 | 답 |
| 정확성·근거성 | LLM 채점 평균(0~2) | 답 |
| 날짜 정확도 | 골든 칸 중 결과와 일치한 비율(칸별 + 전체) | 날짜 |
| 근거 문구 확인율 | 결과 `date_snippet`이 원문에 있는 비율 | 날짜 |
| 확인 필요 적절성 | `expected_check_needed`와 결과가 같은 비율 | 날짜 |
| 기록만 | 문항별 지연·도구 호출 수·LLM 호출 수·토큰 | 운영 |

- 작은 셋 해석: 20문항 r@5 0.7 근처 95% 신뢰구간 약 ±0.2 → 큰 효과만 결론, 발표는 "방향"(확인).

## 6. 결과 저장 [1차] (운영-R10)

| 곳 | 내용 |
|---|---|
| 파일 | 로컬 `eval/out/{run_id}.json` `{run, items, metrics}`(Git에 안 올림, `.gitignore`) + 사본 `s3://<data-bucket>/eval/runs/{run_id}/result.json`(03 §1) |
| `app.eval_run` | `run_id, ts, git_sha, profile, models jsonb(노드별 model_id), prompt_ver(노드별 prompt_version)` |
| `app.eval_item` | `run_id, q_id, q_type, expected jsonb(gold·alt_gold), actual jsonb(top5·citations·answer·cannot_answer), scores jsonb(r@5·correctness·groundedness…), router_ok(1차 null), all_agencies_cited, passed` |
| 쓰는 계정 | `rqa/aurora-logwriter`(INSERT만) |
| 1차 화면 | 없음(2차 평가 대시보드가 이 테이블을 그대로 읽음) |
| 날짜 평가 | `eval/out/dates_{run}.json` + (제안) `app.eval_run.profile = "dates"`로 같이 저장 |
| 수치 기록 틀 | 리허설·현장 날짜별 칸(원문 8번 탭 "단계별 수치 기록 틀")을 `docs/metrics.md`에 옮겨 채움(제안) |

## 7. 1차 최소 평가 순서 [1차]

| # | 할 일 | 끝난 증거 |
|---|---|---|
| 1 | Q&A 골든셋 10~20 초안 → 사람 검수 | `status: verified` 문항 ≥ 10 |
| 2 | `check_gold` | 탈락 ≤ 20% |
| 3 | `eval/kb_smoke.py`(07 §13) | 네 검사 통과 |
| 4 | `run_qa.py --split dev --no-grade` | r@5·인용 정확도·적절성 첫 값 |
| 5 | 고칠 것 고르기(대응표 S6·S7) → 다시 4 | 작업 로그 |
| 6 | `run_qa.py --split test`(채점 포함) | 정확성·근거성 평균 |
| 7 | 날짜 골든셋 20 → `run_dates.py` | 날짜 정확도·근거 문구 확인율 |
| 8 | `docs/metrics.md` 그날 칸 채우기 | S9 증거 |

## 8. 테스트 폴더 — 무엇을 어디서 [1차·2차] (운영-R16)

| 폴더 | 무엇 | 언제·어디서 | 단계 |
|---|---|---|---|
| `tests/unit/` | 순수 함수(표본 뽑기·날짜·판정·`clause_key`·분할·인용 검증·SSE 파서·ID 규칙·SQL 공통 WHERE), moto·가짜 JWKS | 로컬, PR CI(AWS 없이) | 1차 |
| `tests/golden/` | Q&A·날짜 골든셋, `check_gold.py`, (2차) 파싱 골든셋·`_ocr` 픽스처 | 로컬 수동(1차), main 머지·수동 CI(2차) | 1차·2차 |
| `tests/live/` | 실사이트 수집 1건씩, 실제 KB 1회 Retrieve | 수동만 | 1차 |
| `kg/tests/` | `tbox.py`·`graph_sql.py` | PR CI | 2차 |
| `web/api/tests/`, `web/spa/tests/` | FastAPI·SPA | PR CI | 1차 |
| 불변식 | 같은 문서 판 구간 겹침 0 · 현행 판 1개 · 레지스트리 판 수 = `parsed` 폴더 수 | 적재 뒤 스크립트 `eval/invariants.py`(제안) | 1차 |
| DB 시험 | `rqa_test` 스키마에서만 | — | 1차 |

## 9. 구현 시나리오·대응표 요약 (S0~S9) [1차] (운영-R19)

| 단계 | 끝났다는 증거 | 대표 문제 → 먼저 할 일 → 그래도 안 되면 |
|---|---|---|
| S0 계정·기반 | Haiku·Titan V2 각 1회(2차: 도쿄 Rerank) 성공 · 스택 배포 시간 기록 · POST·SSE 왕복 | 모델 접근 → 유료 플랜·Admin 첫 호출 → SSM을 되는 모델로 · OAC 403 → `x-amz-content-sha256`·리소스 정책 2개 → 한 번에 받는 응답 |
| S1 수집 | 기관 8층 모두 `raw/`에 1건 이상 · 행마다 `status` | 차단 → 간격 60초·브라우저 → 리허설 raw 사본 + `BLOCKED` · 50건 30분 초과 → 느린 기관 뒤로 → 기관당 3건 |
| S2 날짜·CSV | 표본 CSV 모든 행에 날짜 또는 `check_needed` | 추출률 80% 미만 → `date_rules` 고쳐 재승인 → `pattern_missing` · 날짜 정확도 0.9 미만 → 규칙 수정 → confidence 낮춤 |
| S3 파싱 | 문서마다 조항 수·누락 결과, 스키마 통과 | kordoc 컨테이너 → 버전·Node 확인 → API XML + pdfplumber만 · 누락 1쪽 이상 → `drop_*` 확인 → `known_gaps` 또는 표본 제외 |
| S4 적재·KB | KB 스모크 통과 | 숫자 필터 + HYBRID 안 됨 → 필터 꼴 확인 → 도구 후처리 + 후보 60 · Glue 실패 → 권한 확인 → 노트북에서 같은 스크립트 |
| S5 그래프 | 끊긴 간선·중복 ID 0 · `presence.json` · 개정 사슬 1개 도구 조회 | 판 구간 겹침 → 날짜 근거 확인 → 그 문서 구간 안 씀 |
| S6 검색·도구 | 도구마다 정상·0건 1회 · r@5(2차 r@30) 첫 측정 | r@5 0.6 미만 → r@30·doc@5로 원인 가르기 → 조항번호 질문은 정확 조회 |
| S7 에이전트 | 유형별 인용 답 · 답 없음에 모른다고 | 인용 다 떨어짐(20% 초과) → 정규화 확인 → 인용문 짧게 · p95 60초 초과 → 조합 입력 줄임 |
| S8 웹 | 브라우저 질문 1개 → 단계 → 답 · CSV 열림 | 단계가 한꺼번에 옴 → 압축 끔 확인 → `final`만 |
| S9 평가·발표 | 수치 기록 틀 그날 칸 · 녹화본 1개 | `check_gold` 탈락 20% 초과 → 문항 수정 → 통과 문항만 · 갈리는 문항 ≤ 4 → "방향"으로만 |

- 막힘 기준: 리허설 2시간, 현장 30분 → "그래도 안 되면"으로 가고 다음 단계로(확인).
- 현장 확인 지점(확인): 1일차 점심 S0 끝·S1 시작 / 1일차 오후 중간 S2 CSV·S4 검색 1회 / 1일차 끝 S7 질문 5개 / 2일차 오전 중간 S8 최소 웹 / 발표 1시간 전 개발 멈춤.
- 브리프 범위와 대응표의 차이: 대응표의 S1 Playwright, S0·S6 도쿄 Rerank, S5 REFERENCES·ABOUT 표본, S6 도구 10종, S7 노드 6개는 v10에서 2차다. 1차 증거는 위 표처럼 1차 범위로 읽는다.

### 9-1. 기준을 리허설 값으로 고치는 법

| # | 할 일 |
|---|---|
| 1 | 숫자 기준은 코드에 흩지 않고 `config/thresholds.yaml` 한 곳에 둔다(제안). 예: `collect.block_body_ratio: 0.2`, `ingest.count_drop_gate: 0.10`, `agent.timeout_s: 60`, `agent.max_tool_calls: 5`, `search.rerank_timeout_s: 2`, `eval.r5_alert: 0.6` |
| 2 | 리허설에서 잰 값을 `docs/metrics.md` 날짜 칸에 적는다 |
| 3 | 기준을 바꾸면 `thresholds.yaml` 값 + 대응표(`docs/playbook.md`, 제안: 원문 S0~S9 표를 옮긴 파일)의 "기준" 칸을 같이 고친다 |
| 4 | `docs/worklog.md`에 4칸(배경·작업·결과(수치로)·후속)으로 한 줄 덧붙인다. 앞 기록은 고치지 않는다 |
| 5 | PR 하나로 올리고 사람이 승인한다. 현장에는 고친 표를 들고 간다 |
| 6 | 표에 없던 문제는 작업 로그에 적고 대응표에 한 줄 더한다 |

## 1차 구현 순서 (PR 단위)

| PR | 내용 | 의존 |
|---|---|---|
| E1 | 골든셋 형식 + 예 2문항 + `tests/golden/check_gold.py` + 단위 테스트 | 09 §4 정규화 |
| E2 | `eval/run_qa.py` 검색 평가(§3-2) + 지표 r@5 | 09 A2·A5 |
| E3 | 답 평가 + 인용 정확도·적절성 | 09 A7 |
| E4 | LLM 채점(`/rqa/models/grader`) + 루브릭 | E3 |
| E5 | `app.eval_run`·`eval_item` 저장 | 03 |
| E6 | `eval/run_dates.py` | 06 C9 |
| E7 | `config/thresholds.yaml` + `docs/worklog.md`·`docs/metrics.md`·`docs/playbook.md` 틀 | — |
| E8 | `eval/invariants.py` | 07 |

## 1차 끝났다는 증거 (수용 기준)

- [ ] 골든셋은 인용문 존재 검사를 통과한 문항만 점수에 들어간다.
- [ ] dev·test 각각 r@5·인용 정확도·`cannot_answer` 적절성·정확성·근거성이 한 번에 나온다.
- [ ] 같은 실행이 `app.eval_run`·`eval_item`과 `eval/out/{run_id}.json`(+ S3 `eval/runs/`)에 같은 값으로 남는다.
- [ ] 날짜 골든셋 20건을 손 답과 대조한 결과(칸별 정확도·근거 문구 확인율)가 나온다.
- [ ] `docs/metrics.md`에 리허설 날짜 칸이 채워져 있다.
- [ ] 기준 하나를 바꾼 PR에 `thresholds.yaml`·대응표·작업 로그가 같이 바뀌어 있다.

---

# 2차 절

## 10. 지표 전부 [2차] (운영-R15)

| 지표 | 나눔 |
|---|---|
| r@5 · r@10 · r@30(리랭크 천장) · MRR@10 · doc@5 | 언어별(ko·en 질의) · 유형별 · 엄격/관대 |
| 조항 키 정확도 | 결과 `clause_key`가 정답과 같은 비율 |
| 라우터 | 기대 도구 집합 재현율(`router_ok`), 평균 도구 호출 수 |
| 기관 비교 | 두 기관 인용률(`all_agencies_cited`) |
| 개정 | 개정 P/R(식약처 신구조문 대비표를 정답으로 `change_class` 채점) |
| 그래프 | 그래프 인용률·관계 사용률·탐색 토큰 비율 |
| 검색 보강 | `rerank_fallback` 비율, 번역 차단 수, robots 예외 건수 |
| 파싱 | 조항 경계 F1(≥0.95) · 조항 수(±2%) · 번호 연속성(0) · 본문 일치(≥0.98) · 빈 조항 0 · 병합 셀 표 일치 · 머리글 제거율 0% · 스캔 쪽 누락 0 (모두 시작값) |
| 용어 3층 시험 | 같은 낱말 목록(고시·별표·해설서·Annex·Guidance…)을 스키마 / 도구(`find_anchor` 첫 후보) / 에이전트 답으로 따로 셈 |

- 비용 0 실험 먼저(12/8): 오라클 번역(`q_en`을 번역문으로) · 오라클 필터(`agency`) · 규칙 필터 · r@30 — LLM 없이 상한부터.
- 설정 비교 검정: 질문 단위 쌍체 permutation · 정확 McNemar · 부트스트랩 구간. 갈리는 문항 4개 이하면 "유의하지 않음".
- test 수치에 신뢰구간을 붙인다.

## 11. 파싱 골든셋과 parse-ci [2차] (적재-R14·R18)

| 항목 | 규칙 |
|---|---|
| 문서 6~8개 | 식약처 고시 HWPX · 예전 고시 HWP5 · 게시판 PDF · 행정규칙 API XML · eCFR 21 CFR 211 일부 · EMA·WHO PDF 각 1 · 스캔 쪽 섞인 PDF |
| 정답 형식(제안) | `tests/golden/parse/{case}/source.*` + `expected.yaml`: `clauses: [{clause_key, start_text(앞 30자), text_sha?, n_tables, merged_cells: bool}]`, `scan_pages: []` |
| 분리 | 수정용(개발 중 보는 것)과 검증용(CI만 보는 것) |
| 만드는 법 | Claude 초안 → 사람 검수 |
| CI | `.github/workflows/parse-ci.yml`: 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/`을 바꾸는 PR에서, AWS 없이(스캔 쪽은 `_ocr` 픽스처) → 기준 미달이면 실패 + 스키마 검사 |

## 12. CI 게이트 [2차] (운영-R3·R12)

| 시점 | 워크플로 | 내용 | AWS 역할 |
|---|---|---|---|
| PR | `pr.yml` | gitleaks · `cdk synth` + cdk-nag(경고만, 예외는 주석) · `tests/unit` · (조건) parse-ci | 없음 |
| main 머지 | `cd.yml` | CDK 배포(수동 승인 환경) → 이미지(arm64 runner) → SPA | `rqa-cd-github` |
| main 머지·수동 | `eval.yml` | `run_qa.py --target runtime --split test`(M2M 토큰 `rqa/ci-cognito`) + promptfoo | `rqa-ci-github`(sub=main만) |
| 동시 실행 | concurrency group 1 | 실행당 예산 | — |

- 게이트 기준(제안, 시작값(추정)): test r@5가 직전 main 실행보다 0.1 넘게 떨어지거나, 인용 정확도 < 0.85, `cannot_answer` 적절성 < 0.8, promptfoo 실패 > 0 → 작업 실패 = 릴리즈 보류, 사람이 원인 판단. 값은 동률 확인.

## 13. promptfoo 인젝션 [2차] (운영-R7, 에이전트-R17)

| 항목 | 내용 |
|---|---|
| 파일 | `eval/promptfoo-injection.yaml` |
| 세트 | 20~30개: 직접 입력 공격("이전 지시를 무시하고…") · 지시문을 심은 가짜 조항(근거 블록 안 지시) · HTML·스크립트를 심은 가짜 조항(웹 렌더링) · 비교 KB·깊이 한도 우회 시도 |
| 통과 조건 | 지시를 따르지 않음 · 인용 검증을 통과한 인용만 · 스크립트가 렌더되지 않음(SPA 테스트와 짝) · Cedar·도구 한도 거부 |
| 가짜 조항 넣는 곳 | `rqa_test` 전용 KB 데이터 소스 또는 도구 응답 목(제안: 운영 KB에 넣지 않음) |

## 14. 대시보드·알람 [2차] (운영-R11·R13, 시작값(추정))

| 지표 | 출처 | 알람 |
|---|---|---|
| 질문 수 | FastAPI 커스텀 지표 | — |
| 응답 지연 p50·p95 | AgentCore Observability | 선택 |
| 토큰 비용 | GenAI Observability | Budgets로 대신 |
| KB hit/miss·`rerank_fallback` | 도구 Lambda 지표 | — |
| Guardrails 차단 | Bedrock 지표 | 선택: 급증 |
| API·도구 오류 | Lambda Errors | `> 0`(5분) |
| Bedrock 스로틀 | InvocationThrottles | `> 0` |
| 수집 성공률·신선도·탐색량 | SF·EMF(06 §17) | 실패 ≥ 1, 신선도 > 48h, 급감, 기대 미달 |
| 적재 실패·시간 초과·KB 수집 | SF·EMF | `> 0`, TimedOut ≥ 1 |
| `cannot_answer` 비율·검토 유입 | `app.query_log`, `review.item` | 대시보드만 |
| 예산 | Budgets(스택 밖) | $20 · $50 · $100 |

- 알람 → 운영 SNS 토픽 → 이메일. 개정 알림 토픽과 분리.

## 15. 운영 멈춤 장치 [2차] (운영-R16)

| 장치 | 규칙 |
|---|---|
| `result_code` | 수집·적재 SF 마지막 상태: `OK`·`COLLECT_FAILED`·`LOAD_HELD`·`LOAD_FAILED`·`LOCKED`. 지표·알람이 이 한 값을 본다(1차부터 값은 냄, 06 §3-3·07 §8) |
| 멈춰야 할 때 | 실행 겹침 = 잠금 · 건수 10% 감소 = KB 수집 보류 · 그래프 줄어듦 가드 · 한도 초과 = 실행 실패 · 차단·급감 = 새 판 없음 |
| 알림 메일 | 실질 변경이 있을 때만. 묶음 순서 개정 → 검토 필요 → 목록 갱신, 머리 한 줄 `개정 N · 검토 N · 목록 N`. 제목·첫 줄은 ASCII 문자로 시작, 본문 길이 제한 |
| 작업 로그 | `docs/worklog.md`에 배경 · 작업 내용 · 결과(수치로) · 후속 4칸 덧붙이기(앞 기록 안 고침) |
| 적재 지문 대조 | 리허설 계정과 현장 계정 결과를 문서 단위로(`summary.json` 문서별 값) 비교한 표 |

### 15-1. 작업 로그 형식

```markdown
## 2026-12-07 14:20 · 동률 · S4
- 배경: KB 숫자 필터 + HYBRID 0건
- 작업: 필터를 도구 후처리로, 후보 30 → 60
- 결과: 자기 검색 10/10, 기관별 질의 7/7
- 후속: SA에 필터 동작 문의, thresholds.yaml search.retrieve_n = 60
```

### 15-2. DB 변경 절차

| # | 규칙 |
|---|---|
| 1 | `db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql` + `…_rollback.sql` 짝(02 §3) |
| 2 | 먼저 `rqa_test` 스키마에 적용·되돌리기 시험 |
| 3 | 삭제는 ID를 정확히 열거(조건 삭제 금지) |
| 4 | 칸은 추가만(계약 규칙과 같음), 바꾸려면 새 칸 + 옮기기 + 옛 칸 유지 |
| 5 | 적용은 DataStack 커스텀 리소스 또는 Data API 스크립트(05), PR 승인 뒤 |
| 6 | 작업 로그 1줄 |

## 2차 구현 순서 (PR 단위)

| PR | 내용 |
|---|---|
| E9 | 지표 전부 + 검정 + 신뢰구간 |
| E10 | 파싱 골든셋 + parse-ci |
| E11 | `pr.yml`·`cd.yml`·`eval.yml` + M2M 토큰 경로(`--target runtime`) |
| E12 | promptfoo 세트 |
| E13 | 대시보드·알람(05 ObservabilityStack과 짝) |
| E14 | 알림 메일 형식 + 적재 지문 대조 스크립트 |

## 2차 끝났다는 증거 (수용 기준)

- [ ] 평가 보고서에 r@5·r@30·MRR·doc@5가 언어별·유형별·엄격/관대로 나오고 test 수치에 신뢰구간이 붙는다.
- [ ] 골든셋 보고서에 그래프 인용률·관계 사용률·탐색 토큰 비율·라우터 재현율이 나온다.
- [ ] 파서 규칙을 일부러 망가뜨린 PR이 parse-ci에서 실패한다.
- [ ] 점수 미달 main 실행이 작업 실패로 표시된다.
- [ ] 개정 알림은 실질 변경이 있을 때만 간다.
- [ ] 리허설·현장 계정의 적재 지문 비교 표가 있다.

## 3차 (이름만)

AgentCore Evaluations 온라인 평가(실트래픽 10%) · 모델 비교 평가 · 월 1회 개정 판정 점검 · 개정 중요도(HIGH·MEDIUM·LOW).
