# 수집 대상 메모 (2026-12-04 확인)

`targets_public.csv`(291행 = 기준 247 + 확대 A 44, D-174)와 `s1_sample.csv`(50행)의 근거. 일부 사이트만 직접 열어 확인했고, 나머지는 같은 유형으로 추정했다.

- 1차 처리: `fetch`가 `api_law`·`api_admrul`·`http`인 행만 자동 수집. `hub_match`·`hub_search`·`browser`·`manual`은 손으로 넣거나 직접 주소로(D-029, `HANDOFF.md` H-27). 2차에서 허브(Q02)·브라우저(Q03)를 자동화.
- 처리 규칙 전체는 [`06-collect-dates.md`](../agent-docs/design/06-collect-dates.md). 첫 실행은 표본 50행 + 골든 정답 문서(`golden_docs.csv`, P02) = 64행.

## 출처별 건수

| source | 전체 | 표본 | 사이트 유형 | `fetch` |
|---|---|---|---|---|
| LAW | 40 | 6 | law.go.kr 웹 화면은 본문을 JS로 불러옴(확인) → 국가법령 Open API | `api_law`·`api_admrul` |
| MFDS | 34 | 6 | 게시판 **검색 결과 목록** 주소(srchWord=제목) → 글 1건·첨부로 풀어야 함. 자동 확인 못함(robots 응답 없음) | `hub_search` |
| FDA | 66 | 6 | 가이던스 화면 + PDF 링크. 초안 표시 있음(211.110은 Draft, 확인) | `http` |
| EMA | 42 | 6 | scientific guideline 화면에 Legal effective date·판 이력·PDF(확인). Homepage·뉴스·위원회 화면은 규정 아님 | `http` |
| ICH | 34 | 6 | 목록(허브) 화면 3개를 34행이 공유. 화면에 개별 가이드라인 PDF·날짜 없음(확인) → 코드로 가이드라인 화면 찾기 | `hub_match` |
| WHO | 15 | 6 | publication 화면 → cdn PDF, 발행일 있음(확인) | `http` |
| EC | 6 | 6 | EudraLex Vol.4 허브(4행 공유) → Annex PDF, 적용일 문구 있음(확인). EUR-Lex HTML 1건 | `hub_match`·`http` |
| OTH-* | 10 | 8 | 곳마다 다름(아래) | — |

위 표는 기준 247행. 확대 A 44행은 아래 "확대 A".

원본 라벨과 다르게 둔 것: 원본 1건(라벨 EC, 주소 EMA) → `EMA`. `Oman (GCC region)`(주소 sfda.gov.sa) → `OTH-SA`.

## 기타 8곳

| source | 확인 결과 | `fetch` |
|---|---|---|
| OTH-CA | HTML 본문 + PDF, 번호 절, 개정 이력 표(확인) | `http` |
| OTH-MY | 목록 화면 → PDF 1개(2017-01-19 게시, 확인) | `http` |
| OTH-AU · OTH-PH · OTH-MX · OTH-SA | 자동 확인 실패(클라이언트 오류·robots 응답 없음) | `browser` |
| OTH-CN | 화면이 난독화 JS뿐(확인) | `manual` |
| OTH-ASEAN | 문서 저장소 첫 화면 주소뿐 | `manual` |

## 중복·목록 행

- 같은 주소·같은 제목 중복 → `dup_of`에 첫 행 코드. 결과 CSV에는 행마다 나오지만 판·KB는 하나.
- EMA Procedural timetables 15행 = 같은 목록 화면(XLSX 위주, 자주 바뀜) → `list_page`.
- WHO 인플루엔자 권고 2행 = 같은 화면 → `list_page`.
- EMA Homepage·뉴스·Working Party → `not_a_regulation`.

## 표본에서 꼭 넣은 것 (`pick=must`)

| 이유 | 행 |
|---|---|
| 개정 쌍(그래프 `SUPERSEDES` 확인) | LAW 약사법 현행 + 과거판 주소(`version_of`) · EMA Clinical evaluation of new vaccines(2007 첫 판 → 2023 Rev.1, 확인) · ICH Q2(R2) · ICH M4Q(R1) + M4Q(R2) |
| 목록 화면 | EMA Procedural timetables · WHO 인플루엔자 권고 |
| 규정 아님 | EMA GMP Homepage |
| 초안 상태 | FDA 21 CFR 211.110 Considerations(Draft) |
| GMP 핵심 | 식약처 완제의약품 GMP 가이던스 · FDA Aseptic Processing · ICH Q9(R1) · WHO Stability of Vaccines |

## 확인 못 한 것

- 식약처 게시판 검색 화면 구조(서버 렌더링 여부).
- ICH Q1A~Q1E가 통합 Q1로 바뀌었는지(허브 화면에 `Q1` 카드가 보임) → `version_of` 후보.
- 기타 4곳(AU·PH·MX·SA)의 실제 차단 여부.

## 확대 A (D-174)

248~291행. 고른 근거·접속 시험은 [`docs/research/source-expansion.md`](../docs/research/source-expansion.md)(우선순위 A 25건 → 44행). `note` 끝에 `확대 A(D-174)`. 표본(`s1_sample.csv`)에는 넣지 않았다.

| source | 행 | 내용 | `fetch` | 수집 전 확인 |
|---|---|---|---|---|
| LAW | 7 | CDMO 특별법 · 첨단재생법 법·시행령·규칙 2 · 첨단바이오 품목허가·심사 규정 · 대한민국약전 | `api_law`·`api_admrul` | CDMO 시행령·시행규칙은 공포 뒤 추가 |
| MFDS | 3 | PUPSIT · 동결건조 작업원 간섭 · 데이터 완전성 평가지침(공지 seq=44308) | `hub_search`·`http` | 국내 IP 실행으로 접속·검색 확인(`tests/live/kr_check.py`) |
| FDA | 8 | 21 CFR 210·211·600·601·610(eCFR) · 공정 밸리데이션 · OOS · 데이터 무결성 Q&A | `http` | eCFR은 HTML인데 FDA `formats: [pdf]` → H-197 |
| EMA | 1 | 개정 변경 체계 적용 지침(EMA-020·021·041 대체) | `http` | — |
| ICH | 3 | Q1(Q1A~E·Q5C 통합) · Q14 · Q5B | `hub_match` | — |
| WHO | 3 | TRS 986 An.2 GMP 본문 · TRS 1044 An.2 무균 · TRS 996 An.3 바이오 GMP | `http` | — |
| EC | 16 | EU 의약품 패키지 2026/2648·2026/2649 · 2001/83 통합본 · 726/2004 · EudraLex Vol.4 Part I 1~9장 · Annex 11·15·16 | `http`·`hub_match` | EUR-Lex 202(봇 확인) → H-197 |
| OTH-PICS | 3 | PIC/S PE 009-18 Part I · Part II · Annexes (PDF 직접, 첫 쪽으로 판 확인) | `http` | robots Crawl-delay 10 |

- 옛 행(ICH Q1A~E·Q5C, EMA-020·021·041)은 지우지 않았다(날짜 비교·이력용). 대체 관계는 새 행 `note`에.
- 새 출처 `OTH-PICS`(D-174): `sources.yaml` · `Agency` enum · `sources.schema.json` 패턴에 덧붙임. FDA `allowed_domains`에 `www.ecfr.gov`.
