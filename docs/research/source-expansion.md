# 수집 대상 확대 조사 (테스트 브랜치)

> 조사·접속 시험만 했다. `config/`(계약)는 고치지 않았다. 실제로 넣으려면 범위 변경이라 사람 결정(새 D-번호)이 필요하다(`AGENTS.md` 7절 "범위").
> 기준일 2026-12-06. 클라우드 컨테이너(해외 IP)에서 시험.

## 1. 결론

| 구분 | 추천 | 이유 |
| --- | --- | --- |
| 바로 효과 큼 | **eCFR API**(21 CFR 210·211·600·610·1271) | 조항별 개정일이 API로 나옴 → 날짜·개정 이력(P03)에 딱 맞음. 키 없음 |
| 바로 효과 큼 | **PIC/S GMP 가이드 PE 009-18** | 제조 GMP의 국제 공통본. PDF 4개 텍스트 추출 OK |
| 바로 효과 큼 | **FDA 가이던스 전체 목록 JSON** | 2,790건, 초안/최종·발행일·센터 필드 → 지금 FDA 66행을 목록에서 고르고 상태·날짜 자동 판정 |
| 바로 효과 큼 | **MHRA(gov.uk Content API)** | 영국 규제. JSON에 최초 게시일·갱신일·변경 이력(15건) |
| 백신 특화 | **WHO 백신별 권고 목록** · **캐나다 Lot Release** · EDQM OCABR(403, 아래) | 백신 제조·국가출하승인 비교 질문용 |
| 국내 | 국가법령 API로 법령·고시 추가(첨단재생바이오법 등) | 이미 쓰는 경로라 추가 비용 작음. 단 이 컨테이너에서는 시험 불가 |
| 보류 | EDQM(403), EudraGMDP(TLS 오류), CDSCO(응답 없음), Swissmedic·PMDA 일부(404) | 2절 |

## 2. 접속 시험 결과

- 방법: `tests/live/probe_candidates.py`(수동, `RQA_LIVE=1`). 행마다 robots.txt 확인(수집기와 같은 규칙, `ingest/collect/robots.py`) → GET 1회 → 본문 검사(HTML 제목·글자 수·문서 링크 수 / PDF 쪽수·추출 글자 수 / JSON 키 / XML 절 수). FDA는 60초 간격(`sources.yaml` 그대로).
- 후보 58개 → **성공 47 · 실패 11**. 행별 원자료: [`source-expansion-probe.csv`](source-expansion-probe.csv), 후보 정의: [`tests/live/candidates.csv`](../../tests/live/candidates.csv).

### 2.1 성공 (robots 허용 + 200 + 본문 확인)

분류: 0 일반 · 1 의약품 제조 · 2 백신 · 3 추천(ATMP·바이오시밀러·유통·데이터 무결성)

| 분류 | 기관 | 대상 | 형태 | 확인한 내용 |
| --- | --- | --- | --- | --- |
| 1 | PIC/S | GMP 가이드 PE 009-18(2026-09-23) | PDF 4개 | 4·57·284·55쪽, 텍스트 추출 OK. robots Crawl-delay 10 |
| 1 | PIC/S | 출판물 목록(GMP 분류) | HTML 목록 | 문서 링크 4개(= 위 PDF) |
| 1 | FDA(eCFR) | 21 CFR 211 개정 이력 | JSON API | 조항 78개 판, 최근 개정일 2025-12-18 등 |
| 1 | FDA(eCFR) | 21 CFR 211 특정 시점 전문 | XML API | 조항(DIV8) 60개 |
| 2 | FDA(eCFR) | 21 CFR 600 · 610 개정 이력 | JSON API | 30 · 39개 판 |
| 3 | FDA(eCFR) | 21 CFR 1271(세포·조직) | JSON API | 54개 판 |
| 0 | FDA | 가이던스 전체 목록 | JSON | 2,790건(최종 2,382 · 초안 408). CGMP 78 · 백신 20 · CBER 174 |
| 2 | FDA | CBER 생물의약품 가이던스 목록 | HTML 목록 | 본문 5천 자 |
| 3 | FDA | 세포·유전자치료 가이던스 목록 | HTML 목록 | 본문 1만 자 |
| 3 | FDA | Data Integrity CGMP Q&A | PDF | 17쪽, 추출 OK |
| 1 | FDA | Warning Letter 목록 | HTML 목록 | 실사 지적 사례 |
| 1 | openFDA | 의약품 회수(enforcement) | JSON API | Class I 1,764건, 사유·날짜 필드 |
| 0 | Federal Register | FDA GMP 관련 공고 | JSON API | 4,247건, 공고일·문서번호·PDF 주소 |
| 0 | EUR-Lex | Directive 2001/83 통합본 | HTML | 44만 자, 통합 기준일(01.01.2022) |
| 3 | EUR-Lex | Reg 1394/2007(ATMP) · GDP 가이드라인 | HTML | 5.6만 · 5.5만 자 |
| 1 | EC | EudraLex Vol.4 전체 | HTML 목록 | 문서 링크 40개(지금은 5행만 수집) |
| 1 | EMA | GMP·GDP Q&A | HTML | 16.5만 자(조항별 해석) |
| 3 | EMA | 바이오시밀러 · ATMP 개요 | HTML 목록 | 문서 링크 27 · 11개 |
| 1 | MHRA | GMP·GDP 안내 · GxP 데이터 무결성 | JSON API | 최초 2014-12-18, 갱신 2024-05-13, 변경 이력 15건 |
| 2 | MHRA | 문서 검색(vaccine · batch release) | JSON API | 결과·갱신일 |
| 1 | PMDA | GMP 성령 영문 가역 | PDF | 41쪽, 추출 OK |
| 0 | PMDA | GMP 실사 · 성령 목록 | HTML 목록 | 문서 링크 14 · 7개 |
| 1 | Health Canada | GMP 가이드 GUI-0001 | HTML | 요약 화면 |
| 2 | Health Canada | 생물의약품 Lot Release 가이던스(2026 개정) | HTML | 2.8만 자 |
| 2 | Health Canada | 계절 인플루엔자 백신 연간 변경 | HTML | 2.5만 자 |
| 2 | Health Canada | 생물의약품 가이던스 목록 | HTML 목록 | |
| 1 | TGA | PIC/S PE009-17 채택 안내 | HTML | 이전 메모의 "자동 확인 실패"와 달리 이번엔 열림 |
| 2 | WHO | 백신별 권고 목록(Guidelines for Biologicals) | HTML 목록 | 2.1만 자 |
| 2 | WHO | ECBS(생물학적 표준화 전문위) | HTML 목록 | 문서 링크 14개 |
| 2 | WHO | TRS 996 Annex 3(생물의약품 GMP) · B형간염 백신 권고 | HTML → PDF | 기존 WHO와 같은 구조 |
| 2 | WHO | PQ 백신 · PQ 쪽 TRS 목록 | HTML 목록 | extranet.who.int |
| 1 | WHO | GMP 규범 묶음 | HTML 목록 | |
| 0 | ICMRA | 첫 화면 | HTML | 공동 성명 위주(규정 아님) |
| 0 | HSA(싱가포르) | 가이던스 목록 | HTML 목록 | 50만 바이트 |
| 0 | NMPA(중국 영문) | 첫 화면 | HTML | 문서 링크 5개 |
| 0 | ANVISA(브라질) | 의약품 화면 | HTML | 본문 1.8천 자(JS 렌더 의심) |

### 2.2 실패·보류

| 대상 | 결과 | 다음 |
| --- | --- | --- |
| EDQM OCABR 2개(백신 국가출하승인) | 403(자동 접근 거부) | 차단 우회는 하지 않음. 수동 넣기(`manual`) 또는 EDQM에 문의 |
| EudraGMDP(GMP 부적합 DB) | robots.txt TLS 오류 → 수집 규칙상 전면 금지 | 사람이 로컬에서 재확인 |
| CDSCO(인도) | robots 응답 없음 | 보류 |
| Swissmedic · PMDA 생물유래원료 PDF | 404(주소 틀림) | 주소 다시 찾기 |
| 국내 5곳(안전평가원·의약품안전나라·질병청·공공데이터포털·법령 Open API) | 연결 시간 초과 | **해외 IP 차단**(기존 확인과 같음). 사람이 로컬(국내 IP)에서 같은 스크립트 실행 → H 항목 |

### 2.3 시험 중 발견한 것

| 발견 | 내용 |
| --- | --- |
| PIC/S 판 변경 | 옛 PE 009-17 주소(`docview/6606`·`8881`)는 이제 **회원 로그인 화면**으로 감. 새 판 PE 009-18(2026-09-23)은 공개. 판 교체 = `SUPERSEDES` 사례 |
| WHO robots 오탐 | WHO robots.txt에 `User-agent: Collector`(차단 봇 목록)가 있음. Python 표준 `robotparser`는 부분 일치라 `rqa-collector`를 막힘으로 판정. **수집기 모듈은 RFC 9309 정확 일치라 문제없음**(이 스크립트도 그 모듈로 바꿈). 수집기 robots 판정을 표준 라이브러리로 바꾸지 말 것 |
| ICH Q1 통합 | (기존 메모의 미확인 항목) 이번 범위 밖, 그대로 |

## 3. 후보 정리 (분류별)

`fetch`는 지금 수집기 분류(`06-collect-dates.md`): `http`(1차 자동) · `hub_match`(목록에서 고르기, 2차 Q02) · `api`(새 어댑터 필요) · `manual`.

### 0. 제약바이오 일반

| 기관 | 대상 | fetch | 메모 |
| --- | --- | --- | --- |
| FDA | 가이던스 전체 목록 JSON | api(목록) | 기존 FDA 행의 상태(초안/최종)·발행일 판정에 바로 씀 |
| Federal Register | FDA 규칙·가이던스 공고 | api | 시행일·개정 공고 → 날짜 근거 |
| EUR-Lex | Directive 2001/83 통합본, 새 EU 의약품 패키지(채택 시) | http | 통합본마다 기준일 → 판 이력 |
| MHRA | gov.uk Content API | api | 갱신일·변경 이력 내장 |
| PMDA | 영문 성령·통지 | hub_match | 영문은 가역(일본어 우선) 표시 필요 |
| HSA · NMPA · ANVISA | 가이던스 목록 | hub_match / manual | 우선순위 낮음 |
| 국내 | 국가법령 API로 법령·고시 추가 | api_law · api_admrul | 4절 |

### 1. 의약품 제조 특화

| 기관 | 대상 | fetch | 메모 |
| --- | --- | --- | --- |
| eCFR | 21 CFR 210 · 211 | api | 조항 단위·시점별 전문. 개정 이력 정확 |
| PIC/S | PE 009-18 서문·Part I·II·Annexes | http | 상업 목적 재배포 금지·출처 표시 조건(이용 조건 확인 → D-101) |
| EC | EudraLex Vol.4 나머지 Annex | hub_match | 링크 40개 중 지금 5개만 |
| EMA | GMP·GDP Q&A | http | 한 화면에 조항별 해석 |
| FDA | Data Integrity Q&A, Warning Letter | http / hub_match | 경고장은 규정 아님(사례) → 별도 `kind` 필요 |
| openFDA | 회수 데이터 | api | 규정 아님(사례 데이터) |
| MHRA | GxP 데이터 무결성 | api | |
| WHO | GMP 규범 묶음(TRS 부속서) | hub_match | |
| PMDA | GMP 성령 영문 | http | |
| Health Canada · TGA | GUI-0001 · PIC/S 채택 안내 | http | |

### 2. 백신 제조 특화

| 기관 | 대상 | fetch | 메모 |
| --- | --- | --- | --- |
| WHO | 백신별 제조·관리 권고(TRS), ECBS, PQ | hub_match | 기존 WHO 15행 확장. 국가출하승인·PQ 비교 |
| eCFR | 21 CFR 600 · 610 | api | 생물학적제제 일반 기준 |
| FDA | CBER 가이던스 목록 | hub_match | 목록 JSON에서 CBER 174건 고르기로 대체 가능 |
| Health Canada | Lot Release(2026 개정) · 인플루엔자 연간 변경 | http | 국가출하승인 비교 |
| EDQM | OCABR 백신별 가이드라인 | manual | 403 → 자동 수집 불가 |
| MHRA | 배치 출하 관련 | api | |
| 국내 | 국가출하승인 고시(이미 있음), 질병청 예방접종 기준 | api_admrul / 확인 필요 | |

### 3. 추천 (세분 영역)

| 영역 | 대상 | 이유 |
| --- | --- | --- |
| 세포·유전자치료(ATMP) | eCFR 1271, FDA CGT 목록, EUR-Lex 1394/2007, EMA ATMP, (국내) 첨단재생바이오법·첨단바이오의약품 허가·심사 규정 | 규제 변화가 빠르고 국내외 비교 질문이 많음 |
| 바이오시밀러 | EMA 바이오시밀러, FDA 목록에서 biosimilar, (국내) 동등생물의약품 | 바이오 제조사 실무 |
| 유통(GDP) | EU GDP 2013/C 343/01, WHO GDP, (국내) 의약품 유통품질관리기준 | 콜드체인(백신)과 연결 |
| 데이터 무결성 | FDA DI Q&A, MHRA GxP DI, PIC/S PI 041 | 실사 단골 주제 |
| 집행 사례 | FDA Warning Letter, openFDA 회수 | 규정 아님 → 별도 층(답변 근거가 아니라 사례 참고) |

## 4. 국내 추가 후보 (이 컨테이너에서 시험 불가)

국가법령 Open API(이미 쓰는 경로)로 넣을 수 있는 이름. **이름은 검색으로만 확인**했고 API 조회는 못 했다.

| 종류 | 이름 | 분류 |
| --- | --- | --- |
| 법률·시행령·시행규칙 | 첨단재생의료 및 첨단바이오의약품 안전 및 지원에 관한 법률 | 3(ATMP) |
| 총리령 | 첨단바이오의약품의 안전 및 지원에 관한 규칙 | 3 |
| 고시 | 첨단바이오의약품의 품목허가·심사 규정 | 3 |
| 고시 | 대한민국약전 | 0·1 |
| 고시 | 의약품동등성시험기준 | 0 |
| 법률 | 감염병의 예방 및 관리에 관한 법률(예방접종) | 2 |
| 공공데이터포털 | 식약처 의약품 허가정보·회수정보·GMP 지정 현황 API | 1(서비스키 필요) |

## 5. 다음에 할 일

| 할 일 | 체크 조건 |
| --- | --- |
| 국내 IP에서 스크립트 실행: `RQA_LIVE=1 PYTHONPATH=. uv run python tests/live/probe_candidates.py --only KR-NIFDS,KR-NEDRUG,KR-KDCA,KR-DATAGO,KR-LAWAPI` | 5행 robots·상태가 채워짐 |
| 어디까지 넣을지 정하기(범위 변경) | 새 DN → D-번호. 추천: eCFR · PIC/S · FDA 목록 JSON · MHRA 먼저 |
| `api` 형태(eCFR·gov.uk·FR·openFDA) 어댑터 설계 | 기준선 06에 `api_*` 종류 추가(계약은 덧붙이기만) |
| PIC/S·EUR-Lex·gov.uk 이용 조건 확인 | D-101(조건 확인된 출처만 발췌) |
| EDQM 403 · EudraGMDP TLS | 로컬에서 재확인 후 `manual` 여부 결정 |
