# 06 Golden Set Template — 골든셋 3종 형식과 빈 틀

> 형식만 정한다. **문항·정답은 지어내지 않는다.** 아래 예시의 `<...>`는 자리표시다. 정답은 사람이 원문을 보고 채우고 검수한다(LLM 초안이면 `status: draft`). 근거: 원문 a9_08 평가 체계, a9_04 파싱 품질 평가, a9_03 날짜 평가. 칸 이름의 정본은 `docs/inputs/design/11_eval_ops.md`(있으면)이고, 다르면 그 문서를 따른다.

## 1. Q&A 골든셋 — `tests/golden/qa/qa.jsonl`

규모(1차): 10~20문항 + "답 없음" 2~3문항. 분할 dev/test(유형별 test 최소 1). 정답 문서는 수집 표본 안에서.

| 칸 | 형식 | 설명 |
|---|---|---|
| qid | 문자열 | 고유 ID |
| type | 문자열 | 질문 유형: 조항 검색 · 개정 이력 · 기관 비교 · 영향도 (1차 점검은 앞 셋) — 값 표기는 11 문서 |
| agency | 문자열 | 기관(필터 오라클 실험용) |
| q_ko · q_en | 문자열 | 한국어 질문 · 영어 질문(번역 오라클용) |
| gold | 배열 | `{doc, clause_key, page, quote}` — 정답 조항과 원문 인용문 |
| alt_gold | 배열 | 관대 점수용 대체 정답(같은 형식) |
| split | `dev` \| `test` | 설정 고르기는 dev, 발표 수치는 test |
| status | `draft` \| `final` | 사람 검수 뒤 final |

빈 틀(한 줄 = 한 문항):
```json
{"qid":"<qa-001>","type":"<유형>","agency":"<기관>","q_ko":"<한국어 질문>","q_en":"<영어 질문>","gold":[{"doc":"<doc_id>","clause_key":"<clause_key>","page":"<쪽>","quote":"<원문 그대로의 구절>"}],"alt_gold":[],"split":"<dev|test>","status":"draft"}
```
"답 없음" 문항: `gold: []`, 기대 동작은 `cannot_answer`.

채점 규칙: 정답 = 결과 조항의 문서가 gold 중 하나 + 조항 본문에 `quote`가 들어 있음. 엄격·관대(alt_gold) 두 점수. `check_gold`(인용문 원문 존재 검사)를 통과한 문항만 점수에 넣는다.

1차 지표: r@5 · 인용 정확도 + LLM 채점(정확성 · 근거성).

LLM 채점 출력 틀(문항마다):
```json
{"qid":"<qa-001>","correctness":"<점수 또는 등급>","groundedness":"<점수 또는 등급>","reason":"<한두 줄>","judge_model":"<설정 값>","prompt_version":"<버전>"}
```
점수 척도는 11 문서의 채점 기준표를 따른다(확인 필요: 척도 미정이면 동률 결정).

## 2. 날짜 골든셋 — 손 답 CSV (저장소 밖 또는 `tests/golden/dates/`)

규모: 20건, 수집 표본 안에서 기관별 2~3건. 출발점 후보는 참조 목록 247행이지만 **비공개 데이터라 저장소에 커밋하지 않는다** — 손 답은 사람이 원문을 직접 보고 만든다.

| 칸 | 설명 |
|---|---|
| site_code · url | 결과 CSV와 맞추는 키 |
| kind | 사람이 본 종류(regulation · list_page · not_a_regulation · version_of) |
| enacted_date · effective_date · revised_date | 사람이 원문에서 읽은 날짜(YYYY-MM-DD, 없으면 빈 값) |
| expected_basis | 그 날짜를 읽은 곳(date_basis 값) |
| evidence_text | 사람이 본 원문 구절 |
| expect_check_needed | 확인 필요가 맞는 행이면 그 사유 코드 |
| note | 판단 메모 |

빈 틀:
```csv
site_code,url,kind,enacted_date,effective_date,revised_date,expected_basis,evidence_text,expect_check_needed,note
<site_code>,<url>,<kind>,<YYYY-MM-DD 또는 빈 값>,<YYYY-MM-DD 또는 빈 값>,<YYYY-MM-DD 또는 빈 값>,<date_basis>,<원문 구절>,<코드 또는 빈 값>,<메모>
```
대조: 날짜 일치 + 결과 CSV의 `date_snippet`이 받은 원문에 있음 + check_needed 적절성.

## 3. 파싱 골든셋 — `tests/golden/parse/{doc}/`

규모: 6~8개 문서, 수집 표본 안에서, 개정 전후 쌍 포함. 원문 a9_04가 든 문서 종류: 식약처 고시 HWPX · 예전 고시 HWP5 · 게시판 PDF · 행정규칙 API XML · eCFR 21 CFR 211 일부 · EMA·WHO PDF 각 1 · 스캔 섞인 PDF(스캔은 2차).

폴더 틀:
```text
tests/golden/parse/<doc_key>/
  source.<ext>          # 공개 문서 원문(소용량)
  meta.json             # source, doc_id, 기대 조항 수, 검사 포인트, status
  expected_clauses.json # 조항별 정답
```
`expected_clauses.json` 한 항목 틀:
```json
{"clause_key":"<clause_key>","start":"<시작 위치 또는 첫 구절>","text":"<정규화한 본문 또는 해시>","tables":<표 개수>,"merged_cells":<true|false>}
```

지표(원문 a9_04, 기준은 시작값): 조항 경계 F1 0.95 이상(목표) · 조항 수 정답 ±2% · 번호 건너뜀·중복 0 · 본문 유사도 0.98 이상 · 빈 조항 0 · 반복 머리글 잔존 0%. 1차는 조항 수·경계·누락만 쓰고, 나머지와 CI 게이트는 2차.
