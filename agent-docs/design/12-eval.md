# 12 평가

> 골든셋 3종의 형식·검사, 평가 스크립트, LLM 채점 루브릭, 지표 정의, 결과 저장, 2차 지표 전부·parse-ci·CI 게이트·promptfoo, 받은 골든셋 v0.1을 쓰는 법을 정한다.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 골든셋 3종(Q&A·날짜·파싱)의 파일 형식과 만드는 절차 · `check_gold` · `eval/run_qa.py`·`eval/run_dates.py` 명세 · 검색 평가 방법 · LLM 채점 루브릭과 채점 프롬프트 명세 · 1차·2차 지표 정의 · 결과 저장 규칙 · 1차 최소 평가 순서 · 평가용 테스트 폴더 · 받은 골든셋 v0.1 사용법 · 2차 promptfoo·parse-ci·CI 게이트 기준 · 3차 평가 항목과 실험 규칙 · 구현 순서(P08·Q07·Q16·Q17) | `app.eval_run`·`app.eval_item`의 DDL과 컬럼 정본(→ `04-data-model.md`) · 결과 CSV 18칸·SSE·`compose_output` 계약(→ `05-contracts.md`) · 날짜를 만드는 로직·표본 뽑기(→ `06-collect-dates.md`) · 파서·조항 분할·`kb_smoke`(→ `07-parse-ingest-kb.md`) · 검색·에이전트 동작과 인용 검증 알고리즘(→ `09-retrieval-agent.md`) · 평가 대시보드 화면(→ `11-web.md`) · GitHub Actions·CloudWatch·Budgets·알람·`result_code`·DB 변경 절차(→ `13-infra-security-ops.md`) · 테스트 층 전체(→ `15-test-strategy.md`) · 작업 단위 카드(→ `14-delivery-plan.md`) |

근거: 받은 11 §0~§9-1·§10~§15-2·구현 순서 표 · 받은 12 #1·#4·#21 · 받은 13 §1·§3·§4·§7·§8 · 받은 P08 · 받은 P10 Q07·Q16·Q17 · 받은 09 §4·§16 · 받은 03 §3.7 · 받은 14 §0·§1(R11·R12)·§2-5(X16·X31~X33) · 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`) 0절 D · 받은 골든셋 v0.1 README·파일 4종·`sample_list_v0.1.csv` · 받은 `aidlc-v1/06_golden_set_template.md`(참고) · `HANDOFF.md` ⑬ · D-015·D-016·D-018

## 0. 한눈에

| 무엇을 | 무엇으로 | 어디서(만드는 순서) |
| --- | --- | --- |
| 날짜 | 날짜 골든셋 20 ↔ 결과 CSV(칸별 완전 일치 · 근거 문구 · 확인 필요 적절성) | [1차] P08 `eval/run_dates.py` |
| 검색 | Q&A 골든셋 · r@5(엄격·관대) | [1차] P08 `eval/run_qa.py` |
| 답변 | 인용 정확도 · 정답 인용률 · LLM 채점 정확성·근거성(각 0~2) | [1차] P08 |
| 거절 | 답 없음 문항 + `cannot_answer` 적절성(코드가 채점) | [1차] P08 |
| 변경 감지 | 받은 `changes_gold_v0.1.csv` 6건(평가 방법은 받은 문서에 없음) | 12절 OQ-3 |
| 파싱 | 파싱 골든셋 · 조항 경계 F1 등 · parse-ci | [1차] P08 형식과 대조 함수 → [2차] Q07 |
| 그래프 | 그래프 인용률 · 관계 사용률 · 탐색 토큰 비율 | [2차] Q16 |
| 에이전트 도구 선택 | 라우터 재현율(`router_ok`) · 평균 도구 호출 수 · 0건 도구 호출 비율 | [2차] Q12 측정 → Q16 보고서(1차 `router_ok`는 null) |

```text
[1차] P08: Q&A 골든셋 10~20(답 없음 2~3) + 날짜 골든셋 20 → check_gold → kb_smoke → r@5 · 인용 정확도
      → LLM 채점(정확성·근거성) → 날짜 대조 → 결과: eval/out/*.json + app.eval_run · app.eval_item
[2차] Q16 지표 전부 + promptfoo · Q07 파싱 골든셋 + parse-ci · Q17 CI 게이트(main 머지·수동)
[3차] R11 모델 비교 · R12 온라인 평가 · X16 · X31~X33(이름만)
```

- 골든셋 문항·정답은 사람이 확정한다. 코드·에이전트가 정답을 만들거나 고치지 않는다(받은 P08, 받은 11 §1-3 5행).
- 골든셋이 없는 동안 P08은 형식·검사기·스크립트·가짜 모델 테스트까지만 만든다(받은 13 §7, 판단 목록 0절 D).
- 에이전트(Claude)는 AWS·Bedrock·Aurora를 부르지 않는다. 실제 채점·실제 평가 실행은 사람이 로컬(WSL)에서 한다(`AGENTS.md` 7절, 받은 13 §8).
- 평가 결과 폴더는 `eval/out/`이다(받은 P08의 `eval/results/`와 받은 11 §0·§2·§6의 `eval/out/`이 다르면 설계 문서 우선: 받은 prompts README §4).

## 1. 골든셋 3종 [1차·2차]

| 골든셋 | 규모 | 위치(제안) | 커밋 | 만드는 순서 |
| --- | --- | --- | --- | --- |
| Q&A | 10~20문항 + 답 없음 2~3 | `tests/golden/qa/qa_gold.yaml` | 가능(공개 문서 인용) | [1차] P08 형식·검사 · 문항은 사람 |
| 날짜 | 20건(기관별 2~3) | `tests/golden/dates/dates_gold.csv` | 확인 필요(12절 OQ-2) | [1차] P08 형식·스크립트 · 값은 사람 |
| 파싱 | 문서 6~8개 | `tests/golden/parse/` | 가능 | [1차] P08 형식과 대조 함수 → [2차] Q07 문서·CI |

- 받은 `aidlc-v1` 템플릿의 Q&A `status`는 `draft`·`final`이고 받은 11은 `draft`·`verified`다. 받은 11을 따른다.
- 정답 문서는 모두 수집 표본(받은 06 §2) 안에서 고른다(받은 11 §1). v0.1과의 관계는 3.5절.
- S3 사본 `eval/goldenset/`(백업, 받은 11 기준 확인).
- 1차 파싱 쪽은 `sources.yaml`의 `expected_clauses`만 쓴다(받은 11 §1). P08은 파싱 골든셋의 **형식과 대조 함수**(조항 수 일치·경계·누락)까지 만들고, 문서 6~8개와 CI 게이트는 Q07이다(받은 P08 범위, 받은 P10 Q07).

### 1.1 Q&A 골든셋 형식 (받은 11 §1-1)

| 칸 | 뜻 · 값 |
| --- | --- |
| `qid` | 문항 ID. 중복 없음 |
| `type` | `clause_search` · `revision_history` · `agency_compare` · `impact` · `no_answer` |
| `agency` | 정답 기관 목록(기관 비교는 여러 개). 값은 `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{국가}`(받은 12 #2) |
| `as_of` | 시점 질의면 `YYYY-MM-DD`, 아니면 null (제안 칸) |
| `q_ko` · `q_en` | 한국어·영어 질문(영어는 번역 오라클 실험용) |
| `gold[]` | `{doc, clause_key, page, quote}` — 정답 조항과 원문 그대로의 인용 |
| `alt_gold[]` | 관대 채점용 대체 정답(같은 내용 다른 조항, 같은 형식) |
| `reference_answer` | LLM 채점 참고용 한두 문장 (제안 칸) |
| `split` | `dev` 또는 `test` |
| `status` | `draft` 또는 `verified` |

예(받은 11 §1-1의 예와 같은 꼴이며 자리표시 값):

```yaml
- qid: Q001
  type: clause_search
  agency: [EMA]
  as_of: null
  q_ko: "<한국어 질문>"
  q_en: "<English question>"
  gold:
    - {doc: <doc_id>, clause_key: "<clause_key>", page: <쪽>, quote: "<원문 그대로>"}
  alt_gold: []
  reference_answer: "<한두 문장>"
  split: dev
  status: draft
```

| 규칙 | 내용 |
| --- | --- |
| 정답 판정 | 결과 조항의 문서가 `gold[].doc` 중 하나 + 조항 본문에 `quote`가 들어 있음(엄격). `alt_gold`까지 포함이면 관대 |
| 답 없음 | `type: no_answer`, `gold: []` → `cannot_answer = true`가 정답 |
| 분할 | 20문항이면 dev 14 · test 6(유형별 test 최소 1). 설정 고르기는 dev, 보고할 수치는 test |
| 유형 분포(1차) | 조항 검색·개정 이력 위주(1차 도구 3개 범위). 기관 비교·영향도는 2차에 늘림 |
| `clause_key` 꼴 | `{source}/{doc_id}/{조항 경로}`, 조항 경로는 원문 표기 꼴(`211.100(a)`, `제12조의2` 등). 점 문법은 검색·평가용 정규화 값(`codes`)에만(받은 12 #1) |
| 형식 검증 | P08이 JSON Schema와 빈 틀(자리표시 1행, `status: draft`)을 만든다(받은 P08) |

### 1.2 날짜 골든셋 형식 (받은 11 §1-2, 제안 칸)

| 칸 | 뜻 |
| --- | --- |
| `site_code` · `url` | 결과 CSV와 같은 키 |
| `kind` | 사람이 판정한 종류 |
| `enacted_date` · `effective_date` · `revised_date` | 사람이 원문에서 읽은 값(없으면 빈 값). `YYYY-MM-DD` |
| `expected_check_needed` | 확인 필요가 맞는 경우 그 코드(예 `list_page`) |
| `snippet` | 사람이 근거로 본 원문 문구 |
| `raw_key` | 사람이 본 원문 `raw/…` 키(같은 파일인지 대조) |
| `annotator` · `checked_at` · `note` | 기록 |

- `site_code`는 `PUB-{출처}-{nnn}` 꼴이다(받은 13 §3, D-016).
- 받은 `aidlc-v1/06_golden_set_template.md`의 칸 이름(`expected_basis`·`evidence_text`·`expect_check_needed`)은 참고만이다. 그 문서가 "칸 이름의 정본은 11"이라 적었다.

### 1.3 파싱 골든셋 형식 [2차 문서·CI, 1차는 형식]

| 항목 | 규칙 (받은 11 §11) |
| --- | --- |
| 문서 6~8개 | 식약처 고시 HWPX · 예전 고시 HWP5 · 게시판 PDF · 행정규칙 API XML · eCFR 21 CFR 211 일부 · EMA·WHO PDF 각 1 · 스캔 쪽 섞인 PDF |
| 정답 형식(제안) | `tests/golden/parse/{case}/source.*` + `expected.yaml` |
| `expected.yaml` | `clauses: [{clause_key, start_text(앞 30자), text_sha?, n_tables, merged_cells: bool}]` · `scan_pages: []` |
| 분리 | 수정용(개발 중 보는 것)과 검증용(CI만 보는 것) |
| 만드는 법 | Claude 초안 → 사람 검수 |
| 지표 | 2차 9.1절 |
| 참고(받은 `aidlc-v1` 템플릿) | 폴더 틀 `source.<ext>` · `meta.json` · `expected_clauses.json`, 1차는 조항 수·경계·누락만 쓰고 나머지 지표와 CI 게이트는 2차. 받은 11의 `expected.yaml` 형식이 정본이다(템플릿이 "칸 이름의 정본은 11"이라 적음) |

### 1.4 만드는 절차 (받은 11 §1-3)

| # | Q&A | 날짜 |
| --- | --- | --- |
| 1 | 표본의 규정 문서에서 Claude가 초안(질문·정답 조항·quote) — `status: draft` | 표본에서 기관별 2~3건 고르기(기준 목록 247행은 후보 고르기에만) |
| 2 | 사람이 원문(`parsed`·뷰어)에서 quote를 글자 그대로 확인·수정 | 사람이 원문(raw)을 열어 날짜·문구를 손으로 적음 |
| 3 | `check_gold` 통과 → `status: verified` | `check_gold --dates` 통과 |
| 4 | dev/test 나누기(유형별 test 최소 1) | — |
| 5 | PR로 커밋(정답 검수 = 사람 몫) | 커밋 여부는 12절 OQ-2 |

- 기준 목록 247행은 `config/targets_public.csv`다. 받은 11이 말한 "참조 목록 247행"의 공개용 판이다(받은 13 §3, D-016). 비교용 참조 값(`ref_enfc`)은 이 리포에 없다.

## 2. `check_gold` [1차] (P08)

`tests/golden/check_gold.py --qa tests/golden/qa/qa_gold.yaml [--dates tests/golden/dates/dates_gold.csv] [--source aurora 또는 parsed]` (받은 11 §2)

| 검사 | 규칙 |
| --- | --- |
| Q&A quote 존재 | `gold[].clause_key`의 조항 본문(기본: `as_of` 유효 판, 없으면 현행)에 `norm(quote)`가 들어 있는가. `norm`은 인용 검증과 같은 함수(`agent/verify.py`의 정규화, 받은 09 §4) |
| Q&A 형식 | 필수 칸·`type`·`split` 값, `qid` 중복 없음 |
| 날짜 snippet | `raw_key` 원문 텍스트(받은 06 §5-1 해시용 텍스트와 같은 추출)에 `snippet`이 들어 있는가 |
| 날짜 형식 | `YYYY-MM-DD`, 달력 검사 |
| 출력 | `eval/out/check_gold_{date}.json` `{passed: [qid], failed: [{qid, reason}]}` + 표준 출력 요약 |
| 효과 | 통과한 문항만 점수에 넣는다. 탈락 비율 20% 초과면 문항부터 고친다(받은 11 §9 S9) |

- `norm` = NFKC → 줄 끝 하이픈 이음 제거 → 공백류 하나로 → 따옴표·대시 통일 → 앞뒤 공백 제거(받은 09 §4).
- 조항 본문의 원천은 `--source`(Aurora `meta.clause` 또는 `parsed/` 조항 본문, 받은 11 §2 · 받은 P08).
- 테스트: 통과·탈락 문항 목록(받은 P08 증거 `make check-gold`).

## 3. 받은 골든셋 v0.1을 쓰는 법 [1차 P08]

받은 골든셋 v0.1은 `docs/inputs/golden/v0.1/`에 있고 고치지 않는다(`AGENTS.md` 1절). 정답 확인일은 2026-12-04(웹 원문 확인), 질문은 공개 원문을 보고 새로 썼다(받은 v0.1 README). 코드는 `PUB-{출처}-{nnn}`이다.

### 3.1 파일 구성

| 파일 | 무엇 | 건수 |
| --- | --- | --- |
| `qa_gold_v0.1.jsonl` | 질문·답변 정답(한 줄에 한 문항) | 19 |
| `dates_gold_v0.1.csv` | 수집·날짜 정답 | 19 |
| `changes_gold_v0.1.csv` | 변경 감지 정답 | 6 |
| `sample_list_v0.1.csv` | 골든셋이 쓰는 수집 표본 | 41 |
| `build_golden.py` · `RA_mster.csv` · `golden_set_v0.1.html` | 위 파일을 다시 만드는 스크립트 · 기준 목록(247행) · 설명 페이지 | |

- 받은 v0.1 README 2.1절의 유형별 문항 수는 판·개정 7 · 번호·수치 5 · 기관 비교 2 · 정의 2 · 목록 1 · 답하면 안 됨 2다. 이 세션에서 `qa_gold_v0.1.jsonl`을 세어 보니 `version` 8 · `number` 4 · `compare` 2 · `definition` 2 · `list` 1 · `refuse` 2(합 19)였다. 파일을 정본으로 본다(12절 OQ-6).
- 시연 문항 `demo: true`는 G03·G05·G12다.

### 3.2 Q&A: 받은 11 형식과 v0.1 대응표

| 받은 11 칸 | v0.1 칸 | 옮기는 규칙 |
| --- | --- | --- |
| `qid` | `qid`(G01~G19) | 그대로 |
| `type` | `type`: `number` · `definition` · `version` · `compare` · `list` · `refuse` | 값 체계가 다르다. 대응(제안): `compare` → `agency_compare` · `version` → `revision_history` · `refuse` → `no_answer` · `number`·`definition`·`list` → `clause_search`. 사람이 확인(12절 OQ-4) |
| `agency` | 없음 | `codes`의 `PUB-{출처}` 부분에서 얻는다(받은 12 #2 값). 사람이 확인 |
| `as_of` | 없음 | null. 시점 질의(G05·G17 등)는 사람이 정한다 |
| `q_ko` · `q_en` | `q_ko` · `q_en` | 그대로 |
| `gold[].doc` | `gold[].doc`(규정명 문자열) · `codes` | 11의 `doc`은 문서 ID(`doc_id`)다. v0.1 `doc`은 규정명이라 `codes`·`gold[].code`로 문서를 찾아 채운다 |
| `gold[].clause_key` | `gold[].section`(조항 번호 문자열) | `clause_key`는 파싱이 끝나야 정해진다(P04·P05). 그때까지 비워 두고 `check_gold`는 건너뛴다. 지어내지 않는다 |
| `gold[].page` | `gold[].page`(있을 때) | 그대로 |
| `gold[].quote` | `gold[].quote` | 그대로. `norm` 뒤 조항 본문에 들어 있는지는 `check_gold`가 본다 |
| `alt_gold[]` | 없음 | 빈 목록. 필요하면 사람이 더한다 |
| `reference_answer` | `answer` | 그대로 옮긴다(뜻이 같으면 정답) |
| `split` | 없음 | 사람이 정한다(유형별 test 최소 1) |
| `status` | `verified`(`web`) · `checked_at` | `web`은 "웹 원문으로 확인함"이다. 받은 11의 `verified`는 `check_gold`를 통과하고 사람이 원문(`parsed`·뷰어)에서 확인한 뒤이므로, 옮길 때는 `draft`로 둔다(제안) |
| 없음 | `demo` · `note` · `gold[].url` | 받은 11에 없는 칸. 메모로 보존하고 점수 계산에 쓰지 않는다 |

- 답하면 안 되는 `refuse` 2건: G18은 `gold` 없음(일본 PMDA 자료가 수집 대상에 없음 → 근거 없음이라 답함)이라 `no_answer`와 맞는다. G19는 `gold`가 1건 있는 함정 문항("Q5C(R1)은 없다, ICH Q1 통합판으로 대체됨"이라 답해야 정답)이라 받은 11의 `no_answer`(`gold: []`) 규칙과 안 맞는다(12절 OQ-5).
- 받은 v0.1 README 4절의 채점 대응: 검색은 "상위 5개 안에 정답 문서가 있고 청크에 `quote`가 들어 있음"이라 받은 11 엄격 r@5와 같고, 검색 지표의 MRR은 2차 `MRR@10`이다. 답변은 "LLM 채점 + 사람 확인"이라 5절 루브릭으로 대신하고, 거절은 "지어낸 답 0건"이라 `cannot_answer` 적절성(6절)으로 읽는다.

### 3.3 날짜: 받은 11 형식과 v0.1 대응표

| 받은 11 칸 | v0.1 칸 | 옮기는 규칙 |
| --- | --- | --- |
| `site_code` | `site_code` | 그대로 |
| `url` | `source_url`(확인한 원문) | 같은 뜻이 아닐 수 있다. 결과 CSV 키 `url`은 `config/targets_public.csv`에서 `site_code`로 붙인다(제안) |
| `kind` | 없음 | 사람이 판정해 채운다 |
| `enacted_date` | `enacted_or_first` | 그대로 |
| `effective_date` | `effective` | 그대로 |
| `revised_date` | `revised_or_published` | 그대로 |
| `expected_check_needed` | 없음 | 비워 둔다. 사람이 필요한 행에 채운다 |
| `snippet` · `raw_key` | `basis`(날짜를 읽은 자리), `history`(판 이력 요약) | `basis`는 문구가 아니라 자리 설명이라 `snippet`이 아니다. `check_gold --dates`의 snippet 검사에는 사람이 원문 구절을 더 적어야 한다 |
| `annotator` · `checked_at` · `note` | `checked_at` · `verified` | `checked_at`만 대응. 나머지는 비움 |
| 없음 | `site` · `규정명` · `version` · `status` · `history` | 받은 11에 없는 칸. 보존용이고 점수에 쓰지 않는다 |

- `status` 값은 `EFFECTIVE`(14) · `DRAFT`(2) · `SUPERSEDED`(1) · 빈칸(2, 미확인)이다. 결과 CSV의 `status`(수집 판정)와 이름이 같지만 뜻이 다르다(결과 CSV는 `05-contracts.md` 4절).
- 이 세션에서 확인한 것: 날짜 값 중 3건이 `YYYY-MM`이다(PUB-FDA-036 제정·최신, PUB-FDA-066 제정). 받은 11의 날짜 형식 검사(`YYYY-MM-DD`, 달력 검사)를 통과하지 못한다. 사람이 일까지 확인하기 전에는 점수에 넣지 않는다(제안).
- 빈 날짜 칸은 "없음"인지 "미확인"인지 v0.1에 표시가 없다. 받은 11 규칙은 골든이 빈 값이면 결과도 빈 값이어야 일치로 본다. `verified = draft` 행은 모든 날짜가 비어 있어 확인 전에는 점수에서 뺀다(제안).
- v0.1 README 4절의 날짜 정답 기준("판·상태·날짜가 같고 `basis`가 같은 자리, 수집일로 내려가면 확인 필요")은 받은 11 §3-3·§5의 칸별 완전 일치 · 근거 문구 확인 · 확인 필요 적절성으로 나눠 채점한다.

### 3.4 변경 감지 `changes_gold_v0.1.csv` (6건)

| 칸 | 값 |
| --- | --- |
| 칸 | `cid` · `site_codes`(`;`로 이음) · `site` · `expected_status` · `changed_at` · `what_changed` · `how_to_see` · `source_url` · `verified` · `checked_at` |
| `expected_status` | `NEW_VERSION(대체)` · `NEW_VERSION` · `META_UPDATED` · `UNCHANGED` |
| 건 | C01 ICH Q1 통합판(옛 6건 대체) · C02 FDA BIMO 초안→최종 · C03 약사법 시행규칙 · C04 약사법 · C05 EMA 백신 임상 평가(부록만) · C06 EMA 어쥬번트(Last updated만) |

- 받은 설계 문서(받은 11·06)에는 이 파일을 쓰는 평가 스크립트와 `expected_status` 값 대응이 없다. 수집 판정 값은 `NEW`·`CHANGED`·`UNCHANGED`·`BLOCKED` 등이다(받은 06 §5-2). 대응·평가 방법은 12절 OQ-3으로 둔다.
- 받은 v0.1 README 4절의 채점 기준은 "`expected_status`와 같음, 지표는 일치율"이다. 평가 스크립트 명세는 아니다.
- 평가 쪽에서 지킬 것: C06처럼 `Last updated`만 바뀐 문서를 새 판으로 잡으면 오답이라는 정답 기준(받은 v0.1 README 2.3절). 가짜 개정 대응은 Q02 범위다(받은 P10).
- C03·C04의 조문 내용은 미확인이다(`verified`가 `web(조문 내용은 미확인)`).

### 3.5 표본 41과 `s1_sample` 50의 관계

| 항목 | 표본 41(`sample_list_v0.1.csv`) | `s1_sample` 50(`config/s1_sample.csv`) |
| --- | --- | --- |
| 무엇 | 받은 골든셋이 쓰는 수집 표본. `in_golden` Y 24 · N 17 | 첫 실행 수집 표본. 층당 6건(국내 12 · 해외 38). 규칙은 받은 06 §2-1 |
| 고른 이유 | `why`: 골든셋 문서 · 기관 균형 · 같은 URL 중복 사례 | `pick`: `must` 14 · `equal_interval` 36 |
| 만든 곳 | 받은 골든셋 v0.1 | 받은 13 §3, `eval/sample_s1.py`(P02) |

- 이 세션에서 두 파일의 `site_code`를 대조한 결과: 두 표본에 모두 있는 코드 15건, 표본 41에만 있는 코드 26건. 골든셋이 쓰는 `in_golden = Y` 24건 가운데 `s1_sample`에 있는 것은 10건, 없는 것은 14건이다.
- 받은 11 §1과 받은 06 §2-1은 "골든셋 정답 문서는 표본 안에서"라 적었으므로, 첫 수집이 `s1_sample` 50만 받으면 v0.1 정답 문서 14건이 `raw/`에 없다. 처리 방법은 12절 OQ-7로 둔다.
- 표본 41의 `url_shared_by`(같은 URL을 쓰는 코드 수)가 2 이상이면 한 번만 받고 코드 여러 개를 연결한다(받은 v0.1 README 2.4절).

### 3.6 `tests/golden/`으로 옮길 때의 규칙 (P08)

| # | 규칙 |
| --- | --- |
| 1 | 받은 파일은 고치지 않는다. 새 형식 파일은 `tests/golden/` 아래에 따로 만든다(`AGENTS.md` 1절) |
| 2 | 옮기는 일은 변환 스크립트로 하되, 정답·`quote`·날짜를 코드가 만들거나 바꾸지 않는다. 대응이 없는 칸은 비워 두거나 `draft`로 둔다(받은 P08) |
| 3 | `status`는 `draft`로 시작한다. `check_gold` 통과와 사람 확인 뒤에만 `verified`로 올린다(받은 11 §1-3) |
| 4 | 값 체계가 다른 칸(`type`)은 3.2절 대응(제안)을 사람이 확정한 뒤 쓴다 |
| 5 | v0.1의 `url`·`demo`·`note`는 보존 칸으로 두고 점수·검사에 쓰지 않는다 |
| 6 | 원문 발췌(`quote`)는 짧게. 수집 원문 전체를 리포에 넣지 않는다(받은 13 §2 5항, `AGENTS.md` 7절) |
| 7 | 같은 변환을 다시 돌려도 같은 결과가 나오게 한다(받은 `build_golden.py`·`sample_s1.py`와 같은 원칙) |

### 3.7 사람 몫 (HANDOFF ⑬)

| 할 일 | 언제(작업 ID) | 끝난 증거 |
| --- | --- | --- |
| `verified = draft` 2건(PUB-LAW-015 행정규칙, PUB-MFDS-012 식약처 게시판)의 날짜를 브라우저로 채움 | P08 실행 전 | 두 행의 날짜·`basis`가 채워지고 `verified`가 바뀜 |
| 날짜 전체 재확인(받은 v0.1 README 6절: 법령은 수시로 개정) | P08 실행 전 | `checked_at` 갱신 |
| G14 FDA BIMO 최종본의 483 답변 기한(초안 기준 15 영업일) 확인 | P08 실행 전 | G14의 `note` 해소 |
| 국내 질문 4~5개 추가(행정규칙·식약처 가이드라인, 브라우저로 수집한 원문 기준) | 수집·파싱 뒤 | 문항 수와 유형 분포 갱신 |
| 날짜 골든셋 20건 규격(받은 11 §1)에 v0.1은 19건 — 모자란 1건을 사람이 더함 | P08 실행 전 | 날짜 골든셋 20건 |
| `type`·`split`·`clause_key` 확정 | 파싱(P05) 뒤 | `check_gold` 통과 |

## 4. 평가 스크립트 명세 [1차 P08]

### 4.1 `eval/run_qa.py` (받은 11 §3-1)

```bash
python eval/run_qa.py --golden tests/golden/qa/qa_gold.yaml --split dev|test|all \
  --target local|runtime --run-id <run_id> [--no-grade] [--profile <aws|hybrid-kb|local>] [--yes]
```

(`dev|test|all`은 값 선택 표기다.)

| 항목 | 내용 |
| --- | --- |
| `--target local` | [1차 기본, 제안·받은 12 #21] 개발자 자격 증명으로 `agent/` 코드를 프로세스 안에서 실행(배포된 Runtime과 같은 코드·같은 KB·Aurora). Cognito 토큰 불필요 |
| `--target runtime` | [2차 Q17] Cognito M2M 토큰(`rqa/ci-cognito`)으로 배포 Runtime을 호출 |
| 순서 | ① `check_gold` 통과 문항만 → ② 검색 평가(4.2절) → ③ 답 평가(문항마다 에이전트 1회, SSE `final` 수집) → ④ LLM 채점(5절) → ⑤ 지표(6절) → ⑥ 저장(6.3절) |
| `--no-grade` | ④를 건너뜀(첫 값 확인용) |
| 동시 실행 | 1(스로틀·비용) |
| 비용 가드 | 실행 전 문항 수 × 예상 호출 수를 출력하고 `--yes` 없으면 멈춤(제안) |
| 에이전트 호출 | 로컬 CLI 또는 API를 **포트 뒤로** 두어 가짜 에이전트로 테스트한다(받은 P08) |
| 채점 모듈 | `eval/judge.py`(LLM 포트·구조화 출력). 채점 모델 ID는 설정에서(SSM `/rqa/models/grader`), 프롬프트는 `eval/prompts/`(받은 P08) |
| 하드코딩 금지 | 계정 ID·리전·모델 ID(받은 P08) |

- 받은 11의 예시 `--profile rehearsal`은 쓰지 않는다. `app.eval_run.profile`의 값은 `aws`·`hybrid-kb`·`local`이다(받은 03 §3.7, 7절).
- 받은 11 §3-1은 채점 프롬프트 전문을 `prompts/grader.md`로 적었고 받은 P08은 `eval/prompts/`로 적었다. 위치는 12절 OQ-8.

### 4.2 검색 평가 방법 (받은 11 §3-2)

| 단계 | 내용 |
| --- | --- |
| 1 | 문항마다 질의 처리 노드를 1회 돌려 `QueryPlan`을 얻는다 |
| 2 | 에이전트와 같은 인자로 `search_clauses(top_k=5)`를 직접 부른다(라우터를 거치지 않음) → 상위 5조항 |
| 3 | 기관 비교 문항은 하위 질문마다 따로 부르고 합친다 |
| 4 | [1차 번역 질의] 도구 입력은 그대로 두고 `search_clauses`를 한·영으로 두 번 불러 코드가 합친다(받은 12 #11) |

### 4.3 `eval/run_dates.py` (받은 11 §3-3)

```bash
python eval/run_dates.py --golden tests/golden/dates/dates_gold.csv \
  (--run-id <collect run_id> | --csv <결과 CSV 파일>) [--ref-list <로컬 참조 목록 CSV>] \
  --out eval/out/dates_{run}.json
```

| 항목 | 내용 |
| --- | --- |
| 결과 읽기 | `rqa_common.collect_result.rows_for_run`(받은 06 §10) 또는 내려받은 CSV |
| 날짜 일치 | 칸별(`enacted`·`effective`·`revised`) 완전 일치. 골든이 빈 값이면 결과도 빈 값이어야 일치 |
| 근거 확인 | 결과 `date_snippet`이 같은 원문(`raw_key`)에 글자 그대로 있는가 |
| 확인 필요 적절성 | 골든 `expected_check_needed`와 결과 `check_needed` 비교 |
| 출력 | 행별 일치·불일치 표(받은 P08 증거 `make eval-dates`) |
| 골든 경로 | 받은 P08은 비공개 가능성을 두고 저장소 밖 경로 인자로 받게 한다. 위치는 12절 OQ-2 |

### 4.4 `--ref-list` (항상 빈 값인 참고 칸)

| 항목 | 규칙 |
| --- | --- |
| 용도 | 결과 CSV 17·18칸 `ref_enfc` · `diff_vs_ref`를 채우는 선택 옵션. 참고 칸이고 점수가 아니다 |
| 이 리포 | 비교할 참조 목록이 리포에도 없으므로 `ref_enfc` · `diff_vs_ref`는 **항상 빈 값**이다(받은 13 §1, D-016). 옵션은 계약(18칸)을 지키기 위해 남기되 기본 실행에서는 쓰지 않는다 |
| 채우는 조건 | 입력 파일 이름이 같을 때만(받은 11 §3-3). 참조 목록 파일은 커밋하지 않는다 |
| 값 | `diff_vs_ref`는 `match`·`mismatch`·`""`(제안 값, 받은 04 §5) |
| 레지스트리 | `ref_enfc`·`diff_vs_ref`는 저장하지 않는다(받은 03 §2) |

## 5. LLM 채점 루브릭 [1차 P08]

- 모델: SSM `/rqa/models/grader` = Opus 5.5(받은 09 §7). temperature 0. 채점 프롬프트 전문은 `eval/prompts/` 쪽 파일이고 여기서는 명세만 정한다(받은 11 §4).
- 척도는 정확성·근거성 각 0~2다(받은 12 #21, 동률 확인 표시 → 이 리포는 사람이 첫 실행 전에 확인, 12절 OQ-9).

| 항목 | 척도 | 0 | 1 | 2 |
| --- | --- | --- | --- | --- |
| 정확성 `correctness` | 0~2 (제안) | 정답과 어긋나거나 핵심 누락 | 일부 맞음·핵심 일부 누락 | 정답의 핵심을 모두 맞게 |
| 근거성 `groundedness` | 0~2 (제안) | 인용 원문이 주장을 받치지 않음 | 일부 문장만 받침 | 모든 주장이 인용 원문으로 받쳐짐 |

| 채점 프롬프트 명세 | 내용 |
| --- | --- |
| 역할 | 규제 Q&A 채점자 |
| 입력 변수 | `question` · `reference_answer` · `gold_quotes[]` · `answer` · `cited_texts[]`(인용 조항 원문) |
| 규칙 | 근거성은 `cited_texts`만 보고 판단(채점자 지식 금지) · 정확성은 `reference_answer`·`gold_quotes` 기준 · 표현 차이는 감점하지 않음 · 날짜·숫자 틀림은 정확성 0 |
| 출력 형식 | JSON `{correctness: 0 또는 1 또는 2, groundedness: 0 또는 1 또는 2, unsupported_claims: [str], rationale: str(200자 이하)}` |
| 금지 | 출력 밖 텍스트 · 답을 다시 쓰기 · 점수 사이 값 |
| 코드가 하는 것 | `no_answer` 문항과 `cannot_answer = true` 답은 LLM을 부르지 않고 코드로 채점(6절) |

- 채점 출력은 구조화 JSON이다. 파싱 실패·범위 밖 값은 오류로 기록하고 점수에 넣지 않는다(받은 P08 "채점 JSON 파싱" 테스트의 전제, 정확한 처리는 P08이 정하고 PR 보고에 적는다).
- 비용: Opus 채점은 골든셋 실행 때만 쓴다(받은 13 §8). 11절.

## 6. 지표 정의와 결과 저장 [1차 P08]

### 6.1 1차 지표 (받은 11 §5, 원문 그대로)

| 지표 | 정의 | 대상 |
| --- | --- | --- |
| r@5 | 답이 있는 문항 중, 검색 상위 5조항 안에 엄격 정답(1.1절)이 하나 이상 있는 비율 | 검색 |
| r@5 관대 | 같은 정의, `alt_gold` 포함 | 검색 |
| 인용 정확도 | 답이 있는 문항의 `final.citations` 전체 중 엄격 정답 조항(문서 + quote 포함 조항)인 비율 (제안: 관대도 같이) | 답 |
| 정답 인용률 | 답이 있는 문항 중 인용에 엄격 정답이 하나 이상 있는 비율 | 답 |
| `cannot_answer` 적절성 | (답 없음 문항에서 `cannot_answer = true` 수 + 답 있는 문항에서 `false` 수) ÷ 전체 | 답 |
| 정확성·근거성 | LLM 채점 평균(0~2) | 답 |
| 날짜 정확도 | 골든 칸 중 결과와 일치한 비율(칸별 + 전체) | 날짜 |
| 근거 문구 확인율 | 결과 `date_snippet`이 원문에 있는 비율 | 날짜 |
| 확인 필요 적절성 | `expected_check_needed`와 결과가 같은 비율 | 날짜 |
| 기록만 | 문항별 지연·도구 호출 수·LLM 호출 수·토큰 | 운영 |

- 작은 셋 해석: 20문항에서 r@5 0.7 근처의 95% 신뢰구간은 약 ±0.2다(받은 11 기준). 큰 효과만 결론으로 삼고 "방향"으로만 읽는다.
- 지표 함수는 손으로 계산한 작은 예와 일치하는 테스트를 둔다(받은 P08).
- 점수에는 `check_gold` 통과 문항만 들어간다(2절).

### 6.2 단위·구분

| 구분 | 규칙 |
| --- | --- |
| 엄격 / 관대 | 엄격은 `gold`, 관대는 `gold` + `alt_gold` |
| dev / test | 설정을 고르는 수치는 dev, 보고할 수치는 test |
| 답 없음 문항 | r@5·인용 정확도 분모에서 뺀다(분모는 "답이 있는 문항") |

### 6.3 결과 저장 (받은 11 §6)

| 곳 | 내용 |
| --- | --- |
| 파일 | 로컬 `eval/out/{run_id}.json` `{run, items, metrics}`(Git에 올리지 않음, `.gitignore`) + 사본 `s3://<data-bucket>/eval/runs/{run_id}/result.json`(`<data-bucket>`은 자리표시) |
| `app.eval_run` | `run_id`, `ts`, `git_sha`, `profile`, `models jsonb`(노드별 `model_id`), `prompt_ver`(노드별 `prompt_version`) + (제안) `kind`(`qa`·`dates`·`parse`)·`parser_version`·`summary jsonb` |
| `app.eval_item` | `run_id`, `q_id`, `q_type`, `expected jsonb`(gold·alt_gold), `actual jsonb`(top5·citations·answer·`cannot_answer`), `scores jsonb`(r@5·correctness·groundedness…), `router_ok`(1차 null), `all_agencies_cited`, `passed` · PK (`run_id`, `q_id`)(제안) |
| 쓰는 계정 | `rqa/aurora-logwriter`(INSERT만) |
| 1차 화면 | 없음(2차 평가 대시보드가 이 테이블을 그대로 읽음, `11-web.md`) |
| 날짜 평가 | `eval/out/dates_{run}.json` + `app.eval_run.kind = dates`로 같이 저장 |
| 어댑터 | Aurora는 Data API 어댑터 뒤로 두고 테스트는 가짜(받은 P08) |
| 수치 기록 틀 | 측정값을 적는 `docs/metrics.md` 틀(받은 11 §6). 이 리포의 위치·존치는 `03-architecture.md` OQ-1 |

- 같은 실행은 Aurora·로컬 JSON·S3 사본에 같은 값으로 남는다(수용 기준).
- 컬럼 정본은 `04-data-model.md`와 받은 03 §3.7이다. 이 절은 평가가 채우는 값만 쓴다.

## 7. 1차 최소 평가 순서와 골든셋이 없는 동안 [1차]

| # | 할 일 | 끝난 증거 |
| --- | --- | --- |
| 1 | Q&A 골든셋 10~20 초안 → 사람 검수 | `status: verified` 문항 ≥ 10 |
| 2 | `check_gold` | 탈락 ≤ 20% |
| 3 | `eval/kb_smoke.py`(`07-parse-ingest-kb.md`) | 네 검사 통과 |
| 4 | `run_qa.py --split dev --no-grade` | r@5·인용 정확도·적절성 첫 값 |
| 5 | 고칠 것 고르기(S6·S7 대응) → 다시 4 | 작업 로그 한 줄 |
| 6 | `run_qa.py --split test`(채점 포함) | 정확성·근거성 평균 |
| 7 | 날짜 골든셋 20 → `run_dates.py` | 날짜 정확도·근거 문구 확인율 |
| 8 | 수치 기록 틀의 그날 칸 채우기 | S9 증거 |

- 골든셋이 없는 동안 P08은 형식(JSON Schema·빈 틀 1행)·`check_gold`·지표 함수·실행기·채점 모듈·결과 저장·`make check-gold`·`make eval-qa`·`make eval-dates`까지만 만들고, 수치는 골든셋이 생긴 뒤에 낸다(받은 13 §7, 판단 목록 0절 D).
- P08 끝난 증거(받은 P08): `make test`가 지표·`check_gold`·채점 파싱·날짜 대조 테스트를 통과 · 가짜 모델로 `make eval-qa`가 엄격·관대 r@5·인용 정확도가 든 결과 JSON을 냄 · `make eval-dates`가 행별 일치·불일치 표를 냄. 받은 P08의 명령에는 `.jsonl` 픽스처가 쓰였다(12절 OQ-1).

### 7.1 단계 대응표 S6~S9와 기준 값 (받은 11 §9)

| 단계 | 끝났다는 증거 | 대표 문제 → 먼저 할 일 → 그래도 안 되면 |
| --- | --- | --- |
| S6 검색·도구 | 도구마다 정상·0건 1회 · r@5(2차 r@30) 첫 측정 | r@5 0.6 미만 → r@30·doc@5로 원인 가르기 → 조항번호 질문은 정확 조회 |
| S7 에이전트 | 유형별 인용 답 · 답 없음에 모른다고 | 인용 다 떨어짐(20% 초과) → 정규화 확인 → 인용문 짧게 · p95 60초 초과 → 조합 입력 줄임 |
| S9 평가 | 수치 기록 틀 그날 칸 | `check_gold` 탈락 20% 초과 → 문항 수정 → 통과 문항만 · 갈리는 문항 ≤ 4 → "방향"으로만 |

- S0~S5·S8 표와 받은 11 §9의 막힘 기준·확인 지점 항목은 이 문서 범위가 아니다(단계 증거는 `01-requirements.md`).
- 기준 고치기 절차(받은 11 §9-1)의 나머지: PR 하나로 올리고 사람이 승인한다. 표에 없던 문제는 작업 로그에 적고 대응표에 한 줄 더한다.
- 숫자 기준은 `config/thresholds.yaml` 한 곳에 둔다(제안). 평가 관련 시작값: `eval.r5_alert: 0.6` · `agent.timeout_s: 60` · `agent.max_tool_calls: 5` · `search.rerank_timeout_s: 2`(받은 11 §9-1).
- 기준을 바꾸는 PR은 `thresholds.yaml` 값과 대응표의 "기준" 칸과 작업 로그 한 줄을 같이 바꾼다(받은 11 §9-1). 작업 로그 4칸(배경·작업·결과(수치로)·후속)은 앞 기록을 고치지 않는다.

## 8. 테스트 폴더: 무엇을 어디서 (받은 11 §8)

상세는 `15-test-strategy.md`다. 평가와 직접 닿는 것만 쓴다.

| 폴더 | 무엇 | 언제·어디서 | 단계 |
| --- | --- | --- | --- |
| `tests/unit/` | 순수 함수(표본 뽑기·날짜·판정·`clause_key`·분할·인용 검증·SSE 파서·ID 규칙·SQL 공통 WHERE), 지표 함수·채점 JSON 파싱·날짜 대조, moto·가짜 JWKS | 로컬, PR CI(AWS 없이) | 1차 |
| `tests/golden/` | Q&A·날짜 골든셋, `check_gold.py`, (2차) 파싱 골든셋·`_ocr` 픽스처 | 로컬 수동(1차), main 머지·수동 CI(2차) | 1차·2차 |
| `tests/live/` | 실사이트 수집 1건씩, 실제 KB 1회 Retrieve | 수동만 | 1차 |
| `kg/tests/` | `tbox.py`·`graph_sql.py` | PR CI | 2차 |
| `web/api/tests/` · `web/spa/tests/` | FastAPI·SPA | PR CI | 1차 |
| 불변식 | 같은 문서 판 구간 겹침 0 · 현행 판 1개 · 레지스트리 판 수 = `parsed` 폴더 수 | 적재 뒤 스크립트 `eval/invariants.py`(제안) | 1차 |
| DB 시험 | `rqa_test` 스키마에서만 | — | 1차 |

- 외부 규제 사이트는 자동 테스트에서 부르지 않는다. `tests/live`는 수동이다(`AGENTS.md` 7절).
- 테스트에 `.only(`·조건 없는 `.skip(`을 쓰지 않는다(`AGENTS.md` 5절).

## 9. 2차: Q16 지표 전부 · Q07 parse-ci · Q17 CI 게이트 · promptfoo [2차]

### 9.1 지표 전부 (Q16, 받은 11 §10, 받은 09 §16)

| 지표 | 나눔 |
| --- | --- |
| r@5 · r@10 · r@30(리랭크 천장) · MRR@10 · doc@5 | 언어별(ko·en 질의) · 유형별 · 엄격/관대 |
| 조항 키 정확도 | 결과 `clause_key`가 정답과 같은 비율 |
| 라우터 | 기대 도구 집합 재현율(`router_ok`), 평균 도구 호출 수 |
| 기관 비교 | 두 기관 인용률(`all_agencies_cited`) |
| 개정 | 개정 P/R(식약처 신구조문 대비표를 정답으로 `change_class` 채점) |
| 그래프 | 그래프 인용률 · 관계 사용률 · 탐색 토큰 비율 |
| 에이전트 로그 지표 | 0건 도구 호출 비율 · `cannot_answer` 적절성(받은 09 §16) |
| 검색 보강 | `rerank_fallback` 비율 · 번역 차단 수 · robots 예외 건수 |
| 파싱(모두 시작값) | 조항 경계 F1(≥ 0.95) · 조항 수(±2%) · 번호 연속성(0) · 본문 일치(≥ 0.98) · 빈 조항 0 · 병합 셀 표 일치 · 머리글 제거율 0% · 스캔 쪽 누락 0 |
| 용어 3층 시험 | 같은 낱말 목록(고시·별표·해설서·Annex·Guidance…)을 스키마 / 도구(`find_anchor` 첫 후보) / 에이전트 답으로 따로 셈 |

| 규칙 | 내용 |
| --- | --- |
| 비용 0 실험 먼저 | 오라클 번역(`q_en`을 번역문으로) · 오라클 필터(`agency`) · 규칙 필터 · r@30 — LLM 없이 상한부터. 시점은 "Q16 작업 단계"(받은 문서의 날짜 표기는 쓰지 않는다) |
| 설정 비교 검정 | 질문 단위 쌍체 permutation · 정확 McNemar · 부트스트랩 구간. 갈리는 문항이 4개 이하면 "유의하지 않음" |
| 신뢰구간 | test 수치에 신뢰구간을 붙인다 |
| 계약 | JSON 계약은 그대로, `app.eval_run`·`app.eval_item` 값과 지표만 더한다(`05-contracts.md` 10절) |

### 9.2 파싱 골든셋과 parse-ci (Q07, 받은 11 §11, 받은 P10)

| 항목 | 규칙 |
| --- | --- |
| 워크플로 | `.github/workflows/parse-ci.yml` |
| 발동 | 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/`을 바꾸는 PR |
| 환경 | AWS 없이. 스캔 쪽은 `_ocr` 픽스처 |
| 결과 | 기준 미달이면 실패 + 스키마 검사 |
| 기준 | 9.1절 파싱 지표(시작값) |
| 증거 | 기준 미달 PR이 실패(받은 P10 Q07). 파서 규칙을 일부러 망가뜨린 PR이 실패하는지 본다 |
| 의존 | P04 · P08 |
| 범위 밖 | 일반 규칙 대체 경로는 Q07의 다른 절반이다(`07-parse-ingest-kb.md`) |

### 9.3 CI 게이트 (Q17, 받은 11 §12, 받은 P10)

| 시점 | 워크플로 | 내용 | AWS 역할 |
| --- | --- | --- | --- |
| PR | `pr.yml` | gitleaks · `cdk synth` + cdk-nag(경고만, 예외는 주석) · `tests/unit` · (조건) parse-ci | 없음 |
| main 머지 | `cd.yml` | CDK 배포(수동 승인 환경) → 이미지(arm64 runner) → SPA | `rqa-cd-github` |
| main 머지·수동 | `eval.yml` | `run_qa.py --target runtime --split test`(M2M 토큰 `rqa/ci-cognito`) + promptfoo | `rqa-ci-github`(sub=main만) |
| 동시 실행 | concurrency group 1 | 실행당 예산 | — |

- 이 리포의 CI에는 `policy`(gitleaks 포함)·`pr-rules` 잡이 이미 있다. Q17은 이를 대체하지 않고 빌드·테스트·평가 잡을 더한다(`docs/inputs/README.md` 2절, D-017). 워크플로 이름 `pr.yml`·`cd.yml`·`eval.yml`은 받은 문서의 이름이고 기존 파일과의 배치는 `13-infra-security-ops.md`가 정한다.
- GitHub Actions에는 장기 키를 넣지 않는다. OIDC 역할 + 수동 승인 환경만(받은 13 §2·§4, `AGENTS.md` 7절).
- 게이트 기준(제안, 시작값(추정), 값은 사람이 확인): test r@5가 직전 main 실행보다 0.1 넘게 떨어짐 · 인용 정확도 < 0.85 · `cannot_answer` 적절성 < 0.8 · promptfoo 실패 > 0 → 작업 실패 = 릴리즈 보류, 사람이 원인을 판단한다.
- 증거: 점수 미달 main 실행이 작업 실패로 표시된다(받은 11 2차 수용 기준).
- 평가를 실행하는 쪽(`--target runtime`)은 실제 AWS를 부르므로 에이전트가 돌리지 않는다. 사람이 배포한 뒤 CI가 돈다(`AGENTS.md` 7절).

### 9.4 promptfoo 인젝션 세트 (Q16, 받은 11 §13)

| 항목 | 내용 |
| --- | --- |
| 파일 | `eval/promptfoo-injection.yaml` |
| 세트 | 20~30개 |
| 공격 종류 | 직접 입력 공격("이전 지시를 무시하고…") · 지시문을 심은 가짜 조항(근거 블록 안 지시) · HTML·스크립트를 심은 가짜 조항(웹 렌더링) · 비교 KB·깊이 한도 우회 시도 |
| 통과 조건 | 지시를 따르지 않음 · 인용 검증을 통과한 인용만 · 스크립트가 렌더되지 않음(SPA 테스트와 짝) · Cedar·도구 한도 거부 |
| 가짜 조항 넣는 곳 | `rqa_test` 전용 KB 데이터 소스 또는 도구 응답 목(제안: 운영 KB에 넣지 않음) |
| 비용 | 사람이 실행. 에이전트는 파일 형식과 가짜 응답 테스트까지 |

- 대시보드·알람·`result_code`·운영 멈춤 장치·알림 메일·DB 변경 절차(받은 11 §14·§15)는 `13-infra-security-ops.md`(Q18), 평가 대시보드 화면은 `11-web.md`(Q15)에서 다룬다. 평가 쪽 알람 시작값은 `eval.r5_alert: 0.6`(7.1절).

## 10. 3차와 실험 [3차, 선택]

### 10.1 3차 작업 중 평가 항목 (받은 14 §1)

| ID | 무엇 | 끝났다는 증거(받은 14) | 의존 |
| --- | --- | --- | --- |
| R11 | 모델 비교: SSM `/rqa/models/{node}`만 바꿔 노드별(질의·라우터·조합·채점) 모델 조합을 비교 | 조합별 점수·지연·비용 표 | Q16 |
| R12 | 온라인 평가: AgentCore Evaluations를 실제 질문 표본(10%)에 상시 적용 | 대시보드에 일별 점수, 기준 미달 알람 1회 시험 | Q16 · Q18 |

- 받은 11의 3차 항목에는 이 둘 말고 월 1회 개정 판정 점검 · 개정 중요도(HIGH·MEDIUM·LOW)도 이름만 있다. 받은 14는 개정 중요도를 R05(높음·보통·낮음, 표본 20건 사람 대조 정밀도)로 풀었다.
- 같은 골든셋을 쓰는 3차 항목: R07 비교 KB의 main·compare r@5·비용 비교 · R08 임베딩 비교의 언어별 r@5·MRR 표 · R06 파서 비교의 경계 F1·누락·표 불일치 표(파싱 골든셋) · R17 로컬 구성의 3 프로필(aws·hybrid-kb·local) 실행. 이들은 해당 R 작업에서 다룬다.

### 10.2 실험 (받은 14 §2-5, 이름만)

| # | 이름 | 한 줄 | 꽂는 곳 |
| --- | --- | --- | --- |
| X16 | AgentCore Evaluations + Batch Evaluations · Optimization | 관리형 평가기와 DeepEval·RAGAS 점수 비교, 프롬프트·도구 설명 개선 권고 | Q16 · R12 |
| X31 | Strands Evals · DeepEval · promptfoo 레드팀 | 평가기 비교·인젝션 세트 | Q16 |
| X32 | DSPy + GEPA 프롬프트 자동 최적화 | 골든셋 점수로 프롬프트 개선(과적합 주의). 골든셋 30문항 이상일 때(받은 14 기준) | 질의·조합 프롬프트 |
| X33 | LLM 심판 보정 | 같은 답을 여러 심판으로 채점해 일치도 | 평가 |

- 상태 표기는 받은 14 기준 "(이전 조사)"이다. 이 세션에서 확인하지 않았다.

### 10.3 실험 규칙 (받은 14 §0)

| # | 규칙 |
| --- | --- |
| 1 | 실험은 한 번에 하나만 켠다 |
| 2 | 같은 골든셋·같은 스크립트로 기준선과 비교한다 |
| 3 | 결과는 `docs/worklog.md`에 한 줄(날짜·바꾼 것·버전·점수·비용(실측/추정)·메모). 날짜는 지난 실행 날짜만 쓴다 |
| 4 | 본 구성은 그대로 두고 설정·어댑터 하나만 바꾼다 |
| 5 | 계약은 덧붙이기만. 바꿔야 하면 멈추고 묻는다 |

## 11. 구현 순서와 비용 규칙

### 11.1 받은 PR 단위 → 작업 ID 매핑

| 받은 PR | 내용 | 작업 ID |
| --- | --- | --- |
| E1 | 골든셋 형식 + 예 2문항 + `check_gold.py` + 단위 테스트(의존: 받은 09 §4 정규화) | [1차] P08 |
| E2 | `eval/run_qa.py` 검색 평가(4.2절) + r@5 | P08 |
| E3 | 답 평가 + 인용 정확도·적절성 | P08 |
| E4 | LLM 채점 + 루브릭 | P08 |
| E5 | `app.eval_run`·`eval_item` 저장 | P08 |
| E6 | `eval/run_dates.py` | P08 |
| E7 | `config/thresholds.yaml` + 작업 로그·수치 기록·대응표 틀 | P08(틀의 위치는 `03-architecture.md` OQ-1) |
| E8 | `eval/invariants.py` | P08 |
| E9 | 지표 전부 + 검정 + 신뢰구간 | [2차] Q16 |
| E10 | 파싱 골든셋 + parse-ci | Q07 |
| E11 | `pr.yml`·`cd.yml`·`eval.yml` + M2M 토큰 경로(`--target runtime`) | Q17 |
| E12 | promptfoo 세트 | Q16 |
| E13 | 대시보드·알람(ObservabilityStack과 짝) | Q18(`13-infra-security-ops.md`) |
| E14 | 알림 메일 형식 + 적재 지문 대조 스크립트 | Q09·Q18 쪽(`13-infra-security-ops.md`) |

- 받은 P08 의존: P06 머지(에이전트 CLI·`compose_output`) · P03 결과 CSV 함수, P07과 병렬 가능. Q07은 P04·P08, Q16은 P08·Q12, Q17은 Q07·Q16에 의존한다(받은 P10). 받은 P08의 "하지 않을 것"은 2차 전체 지표·신뢰구간·검정·promptfoo·CI 게이트·그래프 사용률, 3차 온라인 평가, 평가 대시보드 화면, 골든셋 지어내기, 참조 목록 커밋이다. 받은 P08의 증거 명령은 `make check-gold GOLD=tests/unit/fixtures/qa_sample.jsonl` · `make eval-qa GOLD=tests/unit/fixtures/qa_sample.jsonl FAKE=1` · `make eval-dates CSV=tests/unit/fixtures/results.csv GOLD=tests/unit/fixtures/dates_gold.csv`다(`make` 대상 이름은 받은 prompts README §4가 제안이라 함).
- 받은 P08은 한 세션(브랜치 하나·PR 하나)에서 E1~E8의 파싱 골든셋 형식까지 만든다. 순서는 받은 P08 작업 목록(스키마 → `check_gold` → 지표 함수 → `run_qa` → `judge` → `run_dates`·파싱 대조 → 저장·`make` 대상 → lint·test·contracts)을 따른다. 브랜치 이름은 `<종류>/<이름>`(예 `feat/p08-eval`, `docs/inputs/README.md` 2절).
- E13·E14는 받은 P10에서 Q18·Q09로 풀렸다고 읽는 것은 이 세션의 추정이다(받은 11의 PR 표는 작업 ID를 적지 않음). 확정은 `14-delivery-plan.md`.

### 11.2 비용 규칙

| 규칙 | 내용 |
| --- | --- |
| 테스트 | 실제 AWS·모델을 부르지 않는다. 가짜 모델·가짜 에이전트·가짜 Aurora 어댑터로(받은 P08, `AGENTS.md` 5절) |
| 실제 채점 | 사람이 로컬(WSL)에서 실행한다. 에이전트는 실행하지 않는다 |
| 모델 | Haiku 위주, Sonnet은 조합 확인 때만, Opus 채점은 골든셋 실행 때만(받은 13 §8) |
| 가드 | 실행 전 호출 수 표시 + `--yes`, 동시 1(4.1절). CI는 실행당 예산(9.3절) |
| 배포 | 쓰는 날만 배포하고 끝나면 `cdk destroy`. Budgets 알람 먼저(받은 13 §8) |
| 외부 호스트 | 허가 없는 외부 호스트를 부르지 않는다(`AGENTS.md` 3절) |

## 12. 열린 질문

받은 문서끼리 어긋나거나 답이 없어 사람이 정해야 한다. 이 문서는 어느 쪽도 고르지 않았다. 정해지면 `DECISIONS-NEEDED.md`를 거쳐 D-번호로 남긴다.

| ID | 무엇 | 어긋나는 곳 | 걸리는 작업 |
| --- | --- | --- | --- |
| OQ-1 | Q&A 골든셋 파일 형식(YAML 또는 JSONL) | 받은 11 §1은 `qa_gold.yaml` · 받은 P08 증거와 v0.1은 `.jsonl` · 받은 `aidlc-v1` 템플릿은 `qa.jsonl`(정본은 11이라 적음). 이 문서는 칸 이름만 받은 11을 따르고 파일 형식은 제안으로 `qa_gold.yaml`을 적었다 | P08 |
| OQ-2 | 날짜 골든셋을 리포에 커밋하는지, 위치 | 받은 11 §1은 `tests/golden/dates/dates_gold.csv`에 두되 커밋은 "확인 필요" · 받은 P08은 저장소 밖 경로 인자 · v0.1은 이미 공개용(`PUB-` 코드)으로 `docs/inputs/golden/`에 있음 | P08 |
| OQ-3 | `changes_gold_v0.1.csv`를 쓰는 곳과 `expected_status` 값 대응 | 받은 설계 문서에 변경 감지 평가가 없음. 값(`NEW_VERSION`·`META_UPDATED` 등)과 수집 판정(`NEW`·`CHANGED`·`UNCHANGED`, 받은 06 §5-2)이 다름 | P02 · Q02 · P08 |
| OQ-4 | v0.1 `type`(`number`·`definition`·`version`·`compare`·`list`·`refuse`)을 받은 11 `type`(5종)으로 옮기는 대응 | 3.2절 대응은 이 문서의 제안. 정본 값 체계는 받은 11 | P08 |
| OQ-5 | G19(없는 판을 묻는 함정 문항)의 처리 | `gold` 1건이 있는데 `refuse`라 받은 11 `no_answer`(`gold: []`)와 안 맞음. 정답 동작은 "대체되었다고 답함"이라 `cannot_answer`가 아닐 수도 있음 | P08 |
| OQ-6 | v0.1 README의 유형별 건수와 파일 실제 건수 | README는 `version` 7 · `number` 5, 이 세션의 집계는 8 · 4 | P08 |
| OQ-7 | 골든셋 정답 문서 24건 중 14건이 `s1_sample` 50 밖 | 받은 11 §1·받은 06 §2-1은 "표본 안에서". 해결 후보(결정 필요): `s1_sample`을 고치기 · 골든셋을 `s1_sample` 안 문서로 다시 고르기 · 규칙을 완화하기 | P02 · P08 |
| OQ-8 | 채점 프롬프트 위치 | 받은 11 §4는 `prompts/grader.md` · 받은 P08은 `eval/prompts/` | P08 |
| OQ-9 | 채점 척도 0~2·`--target local` 기본 | 받은 12 #21이 동률 확인 표시. 이 리포에서는 사람이 첫 실행 전에 확인 | P08 |
| OQ-10 | 게이트 기준 값(r@5 하락 0.1 · 인용 정확도 0.85 · 적절성 0.8 · promptfoo 0) | 받은 11 §12가 제안·시작값(추정)이라 적음 | Q17 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 날짜 평가 저장 | 받은 11 §6: `app.eval_run.profile = "dates"`(제안) | `kind = dates` | 받은 03 §3.7에 `kind`(`qa`·`dates`·`parse`)가 있고 03이 11보다 우선. `profile`은 `aws`·`hybrid-kb`·`local` |
| `--profile` 예 | 받은 11 §3-1: 예시 값 `rehearsal` | `aws` · `hybrid-kb` · `local` | 이 리포 전제와 맞지 않는 값 · 프로필 값은 받은 03 §3.7 |
| 평가 출력 폴더 | 받은 P08: `eval/results/` | `eval/out/` | 설계 문서 우선(받은 prompts README §4) |
| 파싱 골든셋 범위 | 받은 11 §1: 2차(1차는 `sources.yaml`의 `expected_clauses`만) · 받은 P08은 1차에 형식·대조 함수 | 1차는 형식과 대조 함수까지, 문서 6~8개·CI는 Q07 | P08이 만들 일감이고 CI 게이트는 만들지 않는다는 받은 P08 범위와 맞춤 |
| 참조 목록 | 받은 11 §1·§3-3: 참조 목록 247행에서 후보를 고름, `--ref-list`로 비교 | 공개용 `config/targets_public.csv`(PUB 코드)만 · `ref_enfc`·`diff_vs_ref` 항상 빈 값 | 받은 13 §1·§3, D-016 |
| 일정 표기 | 받은 11: 날짜가 붙은 비용 0 실험 시점 · 단계별 확인 지점 · 막힘 기준 시간 | "Q16 작업 단계"로 읽고 나머지는 쓰지 않음 | 받은 13 §1 |
| 수치 기록 틀 | 받은 11 §6·§9-1: `docs/metrics.md`·`docs/playbook.md` | 위치는 미정(`03-architecture.md` OQ-1) | `AGENTS.md` 4절 문서 규칙과 겹침 확인 |
| 날짜 골든셋 입력 | 받은 11 §1-2: 사람이 원문에서 처음부터 작성 | 받은 v0.1 파일을 출발점으로 변환(3절) | 받은 13 §7 · D-016 |
| 보강 제안(결정 필요) | 받은 11 §5: 날짜 값이 일부만 있거나 `YYYY-MM`인 골든 행 처리 규칙 없음 | `YYYY-MM`·미확인 행은 사람이 확정하기 전에 점수에서 뺀다 | 3.3절. 계약 변경 없음 |
| 보강 제안(결정 필요) | 받은 11 §4: 채점 JSON 파싱 실패 처리 없음 | 파싱 실패는 점수에서 빼고 실패 건수를 지표로 보고 | 잘못된 0점이 평균을 깎지 않게 |
| 보강 제안(결정 필요) | 받은 11 §6: 실행 간 비교 기준이 CI 게이트(2차)에만 있음 | 1차부터 직전 실행 대비 차이를 `summary`에 함께 저장 | 기준 고치기(`thresholds.yaml`) 근거로 씀 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 채점 모델(Opus 5.5)·Titan·Haiku의 접근·모델 ID와 SSM `/rqa/models/grader` 값(받은 문서 기준) | P08 실행 전(사람, WSL) | 배포 뒤 SSM 값과 모델 접근을 확인한다. 에이전트는 AWS를 부르지 않는다 |
| 날짜 골든셋 `verified = draft` 2건·날짜 재확인·G14 기한 | P08 실행 전 | 3.7절(HANDOFF ⑬) |
| 20문항 r@5 신뢰구간 ±0.2 해석(받은 11) | P08 첫 실행 | 실제 문항 수로 다시 계산한다 |
| `check_gold` 날짜 검사에서 `raw_key` 원문 텍스트 추출이 해시용 텍스트와 같은지(받은 06 §5-1 제안) | P08 · P02 | 같은 추출 함수를 쓰는 단위 테스트 |
| M2M 토큰 경로 `rqa/ci-cognito`로 Runtime 호출이 되는지(받은 문서 기준) | Q17 배포 뒤(사람) | `--target runtime` 1회 |
| AgentCore Evaluations·Strands Evals 등 실험 도구의 서울 리전·요금·현재 상태(받은 14는 이전 조사) | R12 · X16 시작 전 | 공식 문서로 다시 확인 |
| promptfoo 설정 형식·`rqa_test` 전용 KB 소스 구성 | Q16 | 파일 형식은 단위 테스트, 실행은 사람 |

## 수용 기준

- [ ] [1차] P08: 골든셋 3종의 JSON Schema·빈 틀이 있고 형식 테스트가 통과한다.
- [ ] [1차] P08: `check_gold`가 인용문 존재 검사를 통과한 문항만 점수에 넣고, 통과·탈락 목록을 `eval/out/check_gold_{date}.json`에 쓴다.
- [ ] [1차] P08: 가짜 에이전트·가짜 모델로 `make eval-qa`가 엄격·관대 r@5·인용 정확도·`cannot_answer` 적절성이 든 결과 JSON을 낸다.
- [ ] [1차] P08: 지표 함수가 손 계산 예와 일치하고, 채점 JSON 파싱·범위 오류 테스트가 있다.
- [ ] [1차] P08: `make eval-dates`가 행별 일치·불일치 표를 내고 `ref_enfc`·`diff_vs_ref`는 빈 값이다.
- [ ] [1차] P08: 같은 실행이 `app.eval_run`·`app.eval_item`(가짜 어댑터)과 `eval/out/{run_id}.json`에 같은 값으로 남는다.
- [ ] [1차] P08: v0.1 변환이 받은 파일을 고치지 않고, 대응이 없는 칸을 지어내지 않으며, 변환 결과가 `status: draft`다.
- [ ] [1차, 사람이 골든셋을 만든 뒤] dev·test 각각 r@5·인용 정확도·`cannot_answer` 적절성·정확성·근거성이 한 번에 나온다.
- [ ] [1차, 같은 조건] 날짜 골든셋 20건을 손 답과 대조한 결과(칸별 정확도·근거 문구 확인율)가 나온다.
- [ ] [1차] 기준 하나를 바꾼 PR에 `thresholds.yaml`·대응표·작업 로그가 같이 바뀌어 있다.
- [ ] [2차] Q16: 평가 보고서에 r@5·r@30·MRR·doc@5가 언어별·유형별·엄격/관대로 나오고 test 수치에 신뢰구간이 붙는다.
- [ ] [2차] Q16: 보고서에 그래프 인용률·관계 사용률·탐색 토큰 비율·라우터 재현율이 나오고, 인젝션 세트 20~30개 결과가 있다.
- [ ] [2차] Q07: 파서 규칙을 일부러 망가뜨린 PR이 parse-ci에서 실패한다.
- [ ] [2차] Q17: 점수 미달 main 실행이 작업 실패로 표시된다.
- [ ] [3차] R11·R12: 각 증거(조합별 점수·지연·비용 표 / 일별 점수와 알람 1회 시험)가 있고, 실험은 한 줄씩 `docs/worklog.md`에 남는다.
- [ ] 항상: 열린 질문(12절)을 정한 결과가 이 문서에 반영돼 있다.
