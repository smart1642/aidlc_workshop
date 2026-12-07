# 수집 대상 확대 조사 (테스트 브랜치)

> 조사·접속 시험만 했다(사람이 리스트에 추가할 때 고르는 자료). `config/`(계약)는 고치지 않았다. 실제로 넣으려면 범위 변경이라 사람 결정(새 D-번호)이 필요하다(`AGENTS.md` 7절 "범위").
> 기준일 2026-12-06. 클라우드 컨테이너(해외 IP)에서 시험.

## 1. 결론

- **추가 후보 52건**(문서 단위, 중요도 A 25 · B 22 · C 5): [`source-expansion-list.csv`](source-expansion-list.csv). 리스트에 넣을 때 이 파일에서 고르면 된다.
- 중요도: **A** = 핵심 법규·국제 공통 기준이거나 지금 목록의 옛 판을 대체 · **B** = 세부 영역·비교용 · **C** = 규정 아님(사례·메타데이터) 또는 수요 낮음.

### 1.1 꼭 넣을 것 (A, 이유별)

| 이유 | 대상 |
| --- | --- |
| **지금 목록이 옛 판** | ICH Q1 통합판(2026-11-17 확정, Q1A~Q1E 5건 대체) · EU 변경허가 새 지침(2026-01-15 시행, 지금은 '개정안' 3건만) |
| **최근·곧 시행** | EU 의약품 패키지(관보 2026-12-03, 발효 12-23) · CDMO 특별법(시행 2026-12-31) · 식약처 무균 이행 안내서 2종(PUPSIT·동결건조, 2026-11-27, 별표 1 시행 12-29) |
| **법 자체가 없음** | 미국 21 CFR 210·211·600·601·610(지금 FDA는 가이던스만) · EU Directive 2001/83 · Reg 726/2004 · 국내 첨단재생바이오법·대한민국약전 |
| **GMP 본문이 빠짐** | EU GMP Part I 1~9장 · Annex 11·15·16(지금은 Annex 1·2·13·21·Part IV만) · PIC/S PE 009-18 · WHO GMP 본문(TRS 986)·무균(TRS 1044)·생물(TRS 996) |
| **실무 핵심 원전** | FDA 공정 밸리데이션(2011) · OOS 조사(2022) · 데이터 무결성 Q&A(2018) · 식약처 데이터 완전성 평가지침 |
| **시리즈 구멍** | ICH Q5B(Q5 중 유일하게 없음) · ICH Q14(있는 Q2(R2)의 짝) |

### 1.2 분류별 보강 정도

| 분류 | 지금 목록 | 보강 판단 |
| --- | --- | --- |
| 0. 제약바이오 일반 | 허가·임상 문서 많음, **기본법 없음** | A: EU 기본법·패키지, 미국 CFR, 대한민국약전 |
| 1. 의약품 제조 | ICH Q·가이던스 위주, **GMP 본문·밸리데이션·DI 약함** | 가장 크게 보강 필요(A 17건) |
| 2. 백신 제조 | 식약처·WHO·EMA 백신 지침 **이미 충실** | 법조문(21 CFR 600·610)·WHO 생물 GMP·Q5B만 A. 출하승인 비교(EDQM·캐나다)와 백신별 WHO 권고는 B |
| 3. 추천 | 거의 없음 | ATMP(국내 첨단재생법·고시는 A), 데이터 무결성 3대 원전·GDP는 B |

### 1.3 지금 목록 점검 (고칠 만한 것)

| 행 | 문제 | 제안 |
| --- | --- | --- |
| PUB-ICH-001~005 (Q1A~Q1E) | 2026-11-17 통합 Q1으로 대체 | 새 Q1 추가 + 옛 판은 `version_of`(SUPERSEDES 사례로 좋음) |
| PUB-EMA-020 · 021 · 041 | '개정안' 화면. 최종 지침은 2026-01-15 시행 | 최종 지침 추가, 옛 행은 이력으로 |
| PUB-EMA-003 | `not_a_regulation`(Homepage)로 분류됐지만 실제로는 GMP·GDP Q&A 본문(16.5만 자) | `regulation`(해석)으로 재분류 검토 |
| PUB-LAW-015 | 별표 1 무균 기준 개정 2026-12-29 시행 | 행 그대로, 새 판 수집 확인 |
| PUB-MFDS-029 · 031 | 임상약 GMP 운영지침 개정(2026-12-03), 사전 GMP 평가 운영지침 전면 개정(2026-10-30) 보도 | 같은 문서의 새 판인지 확인 |
| PUB-FDA-016 | 의료기기 생체적합성 → 의약품 범위 밖 | 빼거나 낮은 우선순위 |
| PUB-EMA-024~038 (15행) | 같은 일정표 목록 화면 | 이미 `list_page`, 수집 가치 낮음 |

### 1.4 출처(수집 경로) 관점

| 구분 | 추천 | 이유 |
| --- | --- | --- |
| 날짜·개정 이력에 유리 | eCFR API · gov.uk(MHRA) API · FDA 가이던스 목록 JSON | 개정일·초안/최종이 필드로 나옴 |
| 자동 수집 불가 | EDQM(403) · EudraGMDP(TLS 오류) · CDSCO(무응답) | 수동 넣기 또는 보류 |
| 국내 | 국내 IP 시험 15/16 정상, 의약품안전나라만 robots 전체 차단. 식약처 검색 화면은 서버 렌더링 | 2.4절 |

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
| 국내 16곳(클라우드에서) | 연결 끊김 | **해외 IP 차단**. 국내 IP 결과는 2.4절 |

### 2.3 시험 중 발견한 것

| 발견 | 내용 |
| --- | --- |
| PIC/S 판 변경 | 옛 PE 009-17 주소(`docview/6606`·`8881`)는 이제 **회원 로그인 화면**으로 감. 새 판 PE 009-18(2026-09-23)은 공개. 판 교체 = `SUPERSEDES` 사례 |
| WHO robots 오탐 | WHO robots.txt에 `User-agent: Collector`(차단 봇 목록)가 있음. Python 표준 `robotparser`는 부분 일치라 `rqa-collector`를 막힘으로 판정. **수집기 모듈은 RFC 9309 정확 일치라 문제없음**(이 스크립트도 그 모듈로 바꿈). 수집기 robots 판정을 표준 라이브러리로 바꾸지 말 것 |
| ICH Q1 통합 | (기존 메모의 미확인 항목) 이번 범위 밖, 그대로 |

### 2.4 국내 IP 시험 (동률 PC, Windows)

`tests/live/kr_check.py`(단일 파일, 표준 라이브러리만). 3회 실행, 결과 **200 OK 17/18**(마지막 회차, 데이터 완전성 공지 2건 포함).

| 대상 | robots | 상태 | 판단 |
| --- | --- | --- | --- |
| 국가법령정보센터: 약사법 · GMP 규정 · 첨단재생바이오법 · CDMO 특별법 · 대한민국약전 | allow | 200 | 차단 없음. 후보 3건(첨단재생법·CDMO 특별법·약전) **법령 화면 존재 확인**(제목 일치). 본문은 JS라 Open API로 |
| 국가법령 첫 화면 · Open API 안내 | allow | 200 | 작은 이동 화면 → `/main.html` · `/LSO/main.do` |
| 식약처 첫 화면 | allow | 200 | 차단 없음 |
| 식약처 민원인안내서 검색 4개 | allow | 200 | **검색 결과 제목이 HTML에 들어 있음(서버 렌더링)** → `hub_search` 행을 브라우저 없이 처리할 수 있음(기존 메모의 미확인 항목). 총 건수 문구는 못 찾음 |
| ↳ 완제의약품 GMP 가이던스(기존 PUB-MFDS-012) | | | 같은 제목 1건 확인 |
| ↳ PUPSIT · 동결건조 | | | 후보 19·20번 **게시 확인**: 「필터 사용 전 멸균 후 완전성 시험(PUPSIT) 수행 시 고려사항」 · 「동결건조공정 중 작업원 간섭 최소화 관련 고려사항」 |
| ↳ 데이터 완전성 | | | 민원인안내서 게시판에는 「첨단바이오의약품 데이터 완전성 안내서」만 나옴. 후보 21번은 **공지 게시판(`m_74`)의 행정지시 첨부**로 있음: 제정 `seq=43915`(2020-10-29), 적용 확대 `seq=44308`(2022) — 국내 IP에서 두 게시글 모두 200. 첨부파일 이름은 아직 미확인 |
| 식품의약품안전평가원 · 질병관리청 | allow | 200 | 작은 이동 화면 → `/index.do` · `/kdca/index.do` |
| 공공데이터포털 | allow | 200 | 정상 |
| **의약품안전나라(nedrug)** | **disallow** | — | **robots.txt `Disallow: /`(전체)** → 자동 수집 불가. 필요한 정보는 공공데이터포털 API로 대신 |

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

## 4. 국내 추가 후보

국가법령 Open API(이미 쓰는 경로)로 넣을 수 있는 이름. 첨단재생바이오법·CDMO 특별법·대한민국약전은 국내 IP 시험에서 법령 화면 제목까지 확인(2.4절), 나머지는 검색으로만 확인.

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
| 데이터 완전성 평가지침(후보 21) 공지 2건을 국내 IP에서 열기(`kr_check.py`의 MFDS-DI-ORIG · MFDS-DI-EXT) | 게시글 200 확인됨. 남은 것: 첨부 이름(`-> 첨부:` 줄) · 이후 개정 공지 여부 |
| 어디까지 넣을지 정하기(범위 변경) | 새 DN → D-번호. 추천: eCFR · PIC/S · FDA 목록 JSON · MHRA 먼저 |
| `api` 형태(eCFR·gov.uk·FR·openFDA) 어댑터 설계 | 기준선 06에 `api_*` 종류 추가(계약은 덧붙이기만) |
| PIC/S·EUR-Lex·gov.uk 이용 조건 확인 | D-101(조건 확인된 출처만 발췌) |
| EDQM 403 · EudraGMDP TLS | 로컬에서 재확인 후 `manual` 여부 결정 |
