# rqa — 골든셋 v0.1 설명

- 기준 목록: `RA_mster.csv` (수집 대상 247건)
- 정답 확인일: 2026-12-04 (웹 원문 확인)
- 질문은 공개 원문을 보고 새로 씀. 내부 수치 없음

---

## 1. 압축 파일 안의 파일

| 파일 | 무엇 | 건수 |
|---|---|---|
| `README_golden_v0.1.md` | 이 설명서 | |
| `golden_set_v0.1.html` | 한눈에 보는 설명 페이지 (브라우저로 열기) | |
| `qa_gold_v0.1.jsonl` | 질문·답변 정답 | 19 |
| `dates_gold_v0.1.csv` | 수집·날짜 정답 | 19 |
| `changes_gold_v0.1.csv` | 변경 감지 정답 | 6 |
| `sample_list_v0.1.csv` | 해커톤 수집 표본 | 41 |
| `build_golden.py` | 위 파일들을 다시 만드는 스크립트 | |
| `RA_mster.csv` | 기준 목록 (스크립트 입력) | 247 |

다시 만들기: `python3 build_golden.py` (같은 폴더에 `RA_mster.csv` 필요)

---

## 2. 파일별 형식

### 2.1 `qa_gold_v0.1.jsonl` — 질문·답변 (한 줄에 한 문항)

| 필드 | 뜻 |
|---|---|
| `qid` | 문항 번호 G01~G19 |
| `type` | number(번호·수치) · definition(정의) · version(판·개정) · compare(기관 비교) · list(목록) · refuse(답하면 안 됨) |
| `demo` | true = 시연 질문 (G03·G05·G12) |
| `codes` | 관련 문서 코드 (`site_code`) |
| `q_ko` · `q_en` | 질문 (한국어·영어) |
| `answer` | 정답 (뜻이 같으면 맞음) |
| `gold[]` | 근거: `code` · `doc`(규정명) · `section` · `page`(있을 때) · `quote`(원문 인용) · `url` |
| `note` | 주의 사항 |
| `verified` · `checked_at` | 확인 방법 · 확인일 |

유형별 문항 수: 판·개정 7 · 번호·수치 5 · 기관 비교 2 · 정의 2 · 목록 1 · 답하면 안 됨 2

### 2.2 `dates_gold_v0.1.csv` — 수집·날짜

| 열 | 뜻 |
|---|---|
| `site_code` · `site` · `규정명` | RA_mster 값 그대로 |
| `version` | 판 표기 (예: Rev. 1, Q9(R1), 법률 제21692호) |
| `status` | EFFECTIVE(현행) · DRAFT(초안) · SUPERSEDED(대체됨). 빈칸 = 미확인 |
| `enacted_or_first` | 제정일 또는 첫 판 날짜 |
| `effective` | 시행일 |
| `revised_or_published` | 최신 개정일 또는 공개일 |
| `basis` | 날짜를 읽은 자리 (예: EMA "Legal effective date", 법령 머리글) |
| `history` | 판 이력 요약 |
| `source_url` · `verified` · `checked_at` | 확인한 원문 · web/draft · 확인일 |

`verified = draft` 2건(PUB-LAW-015 행정규칙, PUB-MFDS-012 식약처 게시판)은 웹으로 본문을 읽을 수 없어 **리허설 때 브라우저로 채움**.

### 2.3 `changes_gold_v0.1.csv` — 변경 감지

| ID | 대상 | 정답 판정 | 내용 |
|---|---|---|---|
| C01 | ICH Q1A~Q1E·Q5C (6건) | NEW_VERSION(대체) | ICH Q1 통합판 2026-11-17 Step 4 → 옛 6건 SUPERSEDED |
| C02 | FDA BIMO (PUB-FDA-001) | NEW_VERSION | 초안 2024-06 → 최종본 2025-12 |
| C03 | 약사법 시행규칙 (PUB-LAW-031) | NEW_VERSION | 2026-11-18 일부개정 |
| C04 | 약사법 (PUB-LAW-028) | NEW_VERSION | 2026-11-27 시행 |
| C05 | EMA 백신 임상 평가 (PUB-EMA-005) | META_UPDATED | 부록만 추가, 본문 판 같음 |
| C06 | EMA 어쥬번트 (PUB-EMA-006) | UNCHANGED | Last updated만 바뀜 → 새 판으로 잡으면 오답 |

### 2.4 `sample_list_v0.1.csv` — 수집 표본

| 열 | 뜻 |
|---|---|
| `in_golden` | Y = 골든셋에 쓰는 문서 |
| `why` | 고른 이유 (골든셋 문서 / 기관 균형 / 같은 URL 중복 사례) |
| `url_shared_by` | 같은 URL을 쓰는 코드 수 (2 이상이면 한 번만 받고 코드 여러 개 연결) |

기관별: ICH 10 · FDA 8 · 국가법령정보센터 6 · EMA 6 · 식약처 4 · WHO 3 · EC 2 · Health Canada 1 · ASEAN 1

---

## 3. 시연 질문 3개

| ID | 질문 | 보여 주는 것 |
|---|---|---|
| G03 | 무균공정 모의시험을 다시 하는 횟수는 FDA와 EU가 어떻게 다른가? | 기관 비교, 근거 2개 |
| G05 | ICH 안정성 가이드라인 현행판은? Q1A(R2)를 따르면 되나? | 최근 변경 알림 (2026-11-17) |
| G12 | FDA가 제시한 AI 모델 신뢰성 평가 절차는 몇 단계인가? | 목록형 답, 청중 관심 주제 |

---

## 4. 채점 방법

| 대상 | 정답 기준 | 지표 |
|---|---|---|
| 날짜 | 판·상태·날짜가 같고 `basis`가 같은 자리 | 일치율. 수집일로 내려가면 "확인 필요" |
| 검색 | 상위 5개 안에 정답 문서가 있고 청크에 `quote`가 들어 있음 | Recall@5, MRR |
| 답변 | `answer`와 뜻이 같음 (LLM 채점 + 사람 확인) | 정답률 |
| 거절 | G18·G19는 "근거 없음/그런 판 없음"이라고 답해야 정답 | 지어낸 답 0건 |
| 변경 감지 | `expected_status`와 같음 | 일치율 |

---

## 5. 알아 둘 것

- **RA_mster에서 같은 URL을 여러 코드가 쓰는 묶음이 11개.** 예: EMA Procedural timetables 15건, ICH 품질 목록 화면 24건, EC EudraLex 4건
- **ICH Q1 통합판(2026)은 목록에 아직 없음.** 수집이 새 판을 찾아 옛 판 행을 대체됨으로 바꿔야 G05·G19·C01이 정답
- 날짜는 **2026-12-04 기준**. 법령은 수시로 개정되므로 해커톤 전날 다시 확인

## 6. 남은 일

| 할 일 | 언제 |
|---|---|
| 국내 질문 4~5개 추가 (행정규칙·식약처 가이드라인, 브라우저로 수집한 원문 기준) | 리허설 |
| `dates` draft 2건 채우기 | 리허설 |
| G14: FDA BIMO 최종본의 483 답변 기한(초안 기준 15 영업일) 확인 | 리허설 |
| 전체 날짜 재확인 | 12/9 |
