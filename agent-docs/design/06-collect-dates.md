# 06 수집·날짜·결과 CSV

> 수집 파이프라인(`sources.yaml` · 표본 · 수집 SF와 Lambda · 판정 · 레지스트리 쓰기 · 파일 검사)과 날짜 식별 · 결과 CSV · 손으로 받은 파일 절차 · 2차·3차 확장을 정한다.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 입력 CSV 칸과 `fetch` 7종의 처리 경로 · `sources.yaml` 칸 전체 · 표본 알고리즘과 `eval/sample_s1.py` · 첫 실행 입력 · 수집 SF `rqa-collect` 상태 · Lambda 4개 입출력 · 판정 규칙과 `reason` 값 · 레지스트리에 쓰는 순서 · 파일 검사·격리 · 사이드카 · 버전 키 · 외부 사이트 예절 · 날짜 식별 모듈(근거 계층 · `date_rules` · 안전장치) · 결과 CSV 만드는 법 · 손으로 받은 파일 절차 · 2차(가짜 개정·차단 대응 · 브라우저 · 사유 요약 · Scheduler · Harness) · 3차 이름·증거 | 결과 CSV 18칸 정의와 `manifest`·`collect_result`·`sources`·`raw_meta` 스키마(→ `05-contracts.md`) · DynamoDB 키·속성·GSI·S3 접두사·ID 규칙(→ `04-data-model.md`) · Lambda·SF·IAM CDK(→ `13-infra-security-ops.md`) · 파싱·적재·KB(→ `07-parse-ingest-kb.md`) · CSV를 내려주는 웹 API와 패턴 승인 화면(→ `11-web.md`) · 날짜 골든셋 채점(→ `12-eval.md`) · 판정 전체(→ `02-resolutions.md`) · 작업 순서 전체(→ `14-delivery-plan.md`) · 테스트 전략(→ `15-test-strategy.md`) |

근거: 받은 06 전체(§0~§17 · 2차 구현 순서 · 3차) · 받은 12 #4·#5·#8·#19 · 받은 13 §1·§3·§4·§6·§7·§8 · 받은 P02 · 받은 P03 · 받은 P10(Q01~Q05·Q19) · 받은 14 §1(R01·R04·R05) · 받은 04 §1·§5 · 받은 03 §1·§2·§6 · 받은 05 §3.5 · 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`) 0절 · 받은 골든셋 v0.1 설명서 · `config/targets_notes.md` · `config/targets_public.csv`·`config/s1_sample.csv` 집계(이 문서의 "실측") · D-015·D-016·D-018~D-020·D-022·D-027~D-038·D-072·D-073·D-094·D-099·D-100·D-102·D-103

## 0. 한눈에

| 묻는 것 | 답 |
| --- | --- |
| [1차] 흐름 | 실행 CLI가 `s1_sample` ∪ `golden_docs`(64행)를 `manifests/input/{run_id}.csv`로 올림 → `rqa-collect`(`trigger=manual`): `Targets`(대상 목록) → `Discover`(출처별 탐색, robots·API) → `Download`(문서 1건 = 호출 1번: 검사 → 해시 → 판정 → 날짜 → `raw/` + 사이드카 → 레지스트리 → 결과 행) → `Finalize`(매니페스트 · 실행 요약 · `result_code`) → `ShouldIngest` · `StartIngest`(적재 SF `rqa-ingest`) |
| 자동·수동 | 자동 대상 = `fetch_route`가 `api_law`·`api_admrul`·`http`. 나머지(`hub_match`·`hub_search`·`browser`·`manual`)는 `BLOCKED`로 두고 사람이 직접 주소를 `docs[]`에 넣거나 `manual_put.py`로 넣는다(D-029 · H-27). 표본 50행 중 자동 28·수동 대상 22, 첫 실행 64행 중 자동 34·수동 대상 30(실측). H-27의 손으로 받을 행은 표본 기준 22 / 첫 실행 기준 30, 수집 자동화율 분모는 34 |
| 날짜 | 코드 규칙이 정한다. LLM이 낸 날짜는 쓰지 않는다(받은 06 §9-5). 사유 요약만 2차에서 LLM(Q01) |
| 결과 | 레지스트리 `RES#{run_id}#{site_code}` → 요청 때 18칸 CSV(`rqa-web-api`). `status` 7값 · `check_needed`는 한 값(D-038) · 17·18칸 `ref_enfc`·`diff_vs_ref`는 항상 빈 값(받은 13 §1) |
| 입력 | 291행(`config/targets_public.csv`, 기준 247 + 확대 A 44행 D-174) · 표본 50행(`config/s1_sample.csv`, 국내 12 · 해외 38) · 골든 정답 문서 24행(`config/golden_docs.csv`). `site_code`는 행마다 다른 `PUB-{출처}-{nnn}`(받은 12 #4 · 받은 13 §3) |
| [2차] | Playwright Lambda(Q03) · 가짜 개정·차단 대응 전부와 허브 매칭(Q02) · 사유 요약(Q01) · 247건 + Scheduler(Q04) · Harness 수집 에이전트(Q05) · 지표·알람(Q18) · 패턴 승인 화면(Q19) |
| [3차] | R01 후보 탐색 · R04 막힌 호스트 시간 간격 재시도 · R05 개정 중요도 |
| 하지 않는 것 | 에이전트(Claude)는 AWS와 외부 규제 사이트를 호출하지 않는다. 코드·단위 테스트·`cdk synth`까지(`AGENTS.md` 7절). 실제 사이트는 `tests/live`에서 사람이 수동으로(H-29) |

이 문서에서 같은 낱말을 구분해 쓰는 법:

| 낱말 | 뜻 |
| --- | --- |
| `fetch_route` | 입력 CSV `fetch` 칸의 값(7종). 문서 행의 `fetch.*` 칸(브라우저 설정)과 구분해 부르는 이름이다. 계약 이름은 그대로 `fetch`(D-032) |
| `manual` | `trigger=manual`(사람이 시작한 실행) · `fetch_route=manual`(늘 손으로 받는 행) · `collector.stage=manual`(`manual_put.py`가 넣음) · `skip: manual_required`(이번 실행에서 자동으로 받지 않음) |
| `kind` · `api_kind` | 문서 종류(4값) · 법령 API 종류(`law`·`admrul`·`ecfr`) |
| `status` 계열 | CSV `status`(7값, 레지스트리 속성 `row_status`) · 판 항목 `status`(GSI1) · 출처 탐색 결과 `status`(`OK`·`FAILED`) · 문서 상태 `last_status` · `doc_status` |
| `reason` | 결과·매니페스트 항목의 사유 코드(7.4절). `docs[]`의 `reason`은 `robots_override` 사유 글 |
| `s1` | 실행 묶음 이름(`sets: [s1]`, `s1_sample.csv`). 확인 단계는 "단계 S1"로 쓴다 |

## 1. 만드는 순서와 작업 ID

조각 ID(`CL-nn`)의 내용은 16.1절.

| 순서 | 작업 | 조각 | 이 문서의 내용 |
| --- | --- | --- | --- |
| [1차] | P02 | CL-01 · CL-02 · CL-04~CL-08 | `sources.yaml` 스키마·로더 · `sample_s1.py` · `s1_must.csv`·`golden_docs.csv` · 수집 Lambda 4개 · 판정 · 레지스트리 · `manual_put.py` · 매니페스트 · 실행 요약 · `rqa-collect` ASL · 실행 CLI |
| [1차] | P03 | CL-03 · CL-09 | `dates.py` · 근거 계층 · 안전장치 · `collect_result.py` · 결과 CSV |
| [1차] | 사람 | CL-10 | 머지한 작업의 단계(P02 → S1, P03 → S2)를 다음 배포일에 확인. 배포일 묶음 추천은 P03·P05·P08 뒤, P09는 전체 재확인(D-037 · D-102) |
| [2차] | Q01 | CL-17 | 사유 요약(LLM) + 인용 대조 + 검증 호출 |
| [2차] | Q02 | CL-12 | 가짜 개정·차단 대응 전부 · 허브 매칭 · `robots_override` 예외 PR |
| [2차] | Q03 | CL-13 | Playwright Lambda |
| [2차] | Q04 | CL-11 · CL-15 | 247건 전체 날짜 식별 + Distributed Map + Scheduler |
| [2차] | Q05 | CL-14 | Harness 수집 에이전트 |
| [2차] | Q18 | CL-16 | 수집 지표·알람(`RqaObservability`) |
| [2차] | Q19 | — | 패턴 승인 화면(→ `11-web.md`) |
| [3차] | R01 · R04 · R05 | — | 후보 탐색 · 시간 간격 재시도 · 개정 중요도 |

- P04(파싱)는 P02에만 의존한다(P03 ∥ P04). P04는 P02의 `raw/`·`.meta.json`·`sources.yaml`·레지스트리 판 항목을 읽고, 날짜는 P02의 자리 함수 `identify_dates`(6.3절)를 부르며 P03이 그 함수를 채운다(D-102).

## 2. 입력 파일

### 2.1 입력·표본 파일

근거: 받은 13 §3 · `config/targets_notes.md` · 받은 06 §2 · D-031 · D-033.

| 파일 | 행 | 칸 | 만드는 곳 |
| --- | --- | --- | --- |
| `config/targets_public.csv` | 291 (247 + D-174 44) | `site_code, url, source, stratum, category, title, kind, doc_type, fetch, dup_of, note` | 리포에 있음 |
| `config/s1_sample.csv` | 50 (국내 12 · 해외 38) | 위 11칸 + `pick, pick_reason` | 리포에 있음. 고치지 않는다(표본 대조 테스트의 기준, D-031) |
| `config/s1_must.csv` | 14 | `site_code, reason` | P02가 `s1_sample.csv`의 `pick=must` 행에서 만들어 커밋(D-033) |
| `config/golden_docs.csv` | 24 | 위 11칸 | P02의 `eval/golden_docs.py`가 받은 골든셋 v0.1 `sample_list_v0.1.csv`의 `in_golden = Y` 행 `site_code`로 `targets_public.csv`에서 골라 입력 행 순서로 쓴다(결정적, D-031). 24행 중 10행은 표본과 겹친다(실측) |

| 칸 | 뜻·규칙 |
| --- | --- |
| `site_code` | 행마다 다른 코드 `PUB-{출처}-{nnn}`(예 `PUB-OTH-AU-001`). 247행에서 유일(실측). 결합·결과 행의 키다 |
| `source` | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{AU,CA,PH,SA,MX,MY,CN,ASEAN,PICS}`(PICS는 D-174). 출처의 정본은 이 칸이다(`sources.yaml`의 `site_code_pattern`은 검증용). 값은 수집 목록 그대로 ID에 들어간다(D-030) |
| `stratum` | 표본 층. 기타 8곳은 모두 `OTHER`. 층의 정본도 이 칸 |
| `category` | `국내`·`해외` |
| `kind` | `regulation`·`list_page`·`not_a_regulation`·`version_of` |
| `doc_type` | `regulation`·`guidance`·`guideline`(이 파일에 있는 값, 실측). 문서 행의 5값은 3.3절 |
| `fetch` | 2.2절 7값. 설명·코드에서는 `fetch_route`(D-032) |
| `dup_of` | 같은 주소·같은 제목이면 첫 행 코드(19행, 표본·첫 실행 입력에는 0행 — 실측). 결과 CSV에는 행마다 나오지만 판·KB는 하나 |
| `pick` · `pick_reason` | 표본 파일에만. `equal_interval`·`must`·`swap`과 이유 |

- `kind`·`fetch`·`dup_of`는 받은 13 §3이 "초안"이라 한 값이다. 수집 코드는 이 값을 그대로 쓰고 응답으로 다시 분류하지 않는다. 실제와 어긋난 행은 실행 요약(6.4절)에 적고, 값은 사람이 PR로 고친다(D-034).
- 입력 CSV는 UTF-8(BOM 허용). 입력 행 1개 = 결과 CSV 행 1개.
- 공개 리포 규칙: 입력 원본(옛 코드·참조 값)은 저장소에 없다. 저장소에는 `targets_public.csv`만(D-016).
- 주소는 247행에 192개다. 66행이 11묶음으로 주소를 함께 쓰고(ICH 34행 = 주소 3개, EC 4행 = 1개) 그중 `dup_of`가 적힌 것은 19행뿐이다(실측). 그래서 주소는 키로 쓰지 않는다.

### 2.2 `fetch_route` 7종과 처리 경로

근거: 받은 13 §3 · `config/targets_notes.md` · 받은 06 §4-2 · D-029. 건수는 실측(전체 247 / 표본 50 / 첫 실행 64).

| `fetch_route` | 건수 | [1차] 처리 | 문서 항목에 붙는 값 | 자동화 |
| --- | --- | --- | --- | --- |
| `api_law` | 13 / 3 / 4 | 국가법령 Open API `law`(법령). `rqa-collect-discover`가 날짜 필드를 읽고 다운로드로 넘김 | `api_kind: law` | [1차] P02 |
| `api_admrul` | 27 / 3 / 4 | 국가법령 Open API `admrul`(행정규칙). 같은 경로 | `api_kind: admrul` | [1차] P02 |
| `http` | 127 / 22 / 26 | 정적 HTTP. 화면이 본체가 아니면 링크 한 단계(6.3절 5b) | — | [1차] P02 |
| `hub_match` | 38 / 10 / 18 | 받지 않음. 목록(허브) 화면에서 코드·이름으로 문서 찾기는 Q02 | `skip: manual_required` | [2차] Q02 |
| `hub_search` | 34 / 6 / 6 | 받지 않음. 식약처 게시판 검색 결과 → 글 1건 → 첨부. 화면 구조 미확인 | `skip: manual_required` | [2차] Q02 |
| `browser` | 5 / 4 / 4 | 받지 않음. Playwright는 Q03 | `skip: manual_required` | [2차] Q03 |
| `manual` | 3 / 2 / 2 | 받지 않음. 항상 손으로(OTH-CN · OTH-ASEAN) | `skip: manual_required` | 없음 |

- 직접 주소 규칙(D-029): `skip: manual_required`가 붙을 행이라도 같은 `site_code`의 `docs[]` 행에 `url`(문서 직접 주소)이 있으면 `http`로 자동 수집한다. 직접 주소는 사람이 화면을 보고 PR로 넣는다(H-27). 에이전트는 주소를 지어내지 않는다.
- 층별 자동 대상(표본 50, 실측): LAW 6 · WHO 6 · FDA 6 · EMA 6 · EC 2 · OTHER 2(OTH-CA·OTH-MY) · **MFDS 0 · ICH 0**. MFDS·ICH 층은 직접 주소나 `manual_put.py`가 있어야 `raw/`에 들어간다.
- 자동 대상 `http` 22행 중 16행(FDA 6 · EMA 4 · WHO 4 · EC 1 · OTH-MY 1)은 화면에서 PDF로 한 단계 더 가야 본체다(`note` 칸 기준 분류, 추정). 링크 패턴이 없으면 `BLOCKED(link_rule_missing)`로 남는다(6.3절).
- 받은 06의 `api.kind = ecfr`(eCFR API)는 `targets_public.csv`에 대응 행이 없다(FDA CFR 행은 `http`). 스키마에는 값만 두고, eCFR 어댑터·API 호출은 입력에 21 CFR 본문 행이 생길 때 만든다(작업 미정, 3차 후보, D-103).

### 2.3 출처별 건수와 사이트 유형

근거: `config/targets_notes.md`(2026-12-04 확인, 일부만 직접 열어 확인하고 나머지는 같은 유형으로 추정) · 호스트는 실측.

| source | 전체 | 표본 | 사이트 유형 | 주 `fetch_route` | 입력 주소의 호스트 |
| --- | --- | --- | --- | --- | --- |
| LAW | 40 | 6 | 웹 화면은 본문을 JS로 불러옴(확인) → 국가법령 Open API. 입력 주소는 이름 꼴(`…/법령/약사법`)이라 ID가 없다(실측) | `api_law`·`api_admrul` | `www.law.go.kr` |
| MFDS | 34 | 6 | 게시판 **검색 결과 목록** 주소(`srchWord=제목`) → 글 1건·첨부로 풀어야 함. 자동 확인 못 함 | `hub_search` | `www.mfds.go.kr` |
| FDA | 66 | 6 | 가이던스 화면 + PDF 링크. 초안 표시 있음(211.110은 Draft, 확인) | `http` | `www.fda.gov` |
| EMA | 42 | 6 | scientific guideline 화면에 Legal effective date·판 이력·PDF(확인). Homepage·뉴스·위원회 화면은 규정 아님 | `http` | `www.ema.europa.eu` |
| ICH | 34 | 6 | 목록(허브) 화면 3개를 34행이 공유. 화면에 개별 PDF·날짜 없음(확인) | `hub_match` | `ich.org` |
| WHO | 15 | 6 | publication 화면 → cdn PDF, 발행일 있음(확인) | `http` | `www.who.int` 13 · `extranet.who.int` 1 · `iris.who.int` 1 |
| EC | 6 | 6 | EudraLex Vol.4 허브(4행 공유) → Annex PDF, 적용일 문구 있음(확인). EUR-Lex HTML 1건 | `hub_match`·`http` | `health.ec.europa.eu` 5 · `eur-lex.europa.eu` 1 |
| OTH-* | 10 | 8 | 곳마다 다름(아래) | — | 출처마다 1개 |

- 위 표·건수·`kind` 분포·주소 수는 **기준 247행 실측**이다. 확대 A 44행(248~291행, D-174: LAW 7 · MFDS 3 · FDA 8 · EMA 1 · ICH 3 · WHO 3 · EC 16 · OTH-PICS 3)은 `config/targets_notes.md` "확대 A"와 `docs/research/source-expansion.md`. 표본 50행은 기준 247행에서 뽑은 그대로다.

| OTH 출처 | 확인 결과 | `fetch_route` |
| --- | --- | --- |
| OTH-CA | HTML 본문 + PDF, 번호 절, 개정 이력 표(확인) | `http` |
| OTH-MY | 목록 화면 → PDF 1개(확인) | `http` |
| OTH-AU · OTH-PH · OTH-MX · OTH-SA | 자동 확인 실패(클라이언트 오류·`robots` 응답 없음) | `browser` |
| OTH-CN | 화면이 난독화 JS뿐(확인) | `manual` |
| OTH-ASEAN | 문서 저장소 첫 화면 주소뿐 | `manual` |

- 한 호스트는 한 출처에만 나온다(실측). 출처 단위 순차 실행이 곧 호스트 단위 간격이 되는 전제이므로 로더가 검사한다(3.1절).
- 원본 라벨과 다르게 둔 것: 원본 1건(라벨 EC, 주소 EMA) → `EMA`. `Oman (GCC region)`(주소 sfda.gov.sa) → `OTH-SA`.
- 중복·목록 행: 같은 주소·제목 → `dup_of`(19행). EMA Procedural timetables 15행 = 같은 목록 화면(XLSX 위주, 자주 바뀜) → `list_page`. WHO 인플루엔자 권고 2행 → `list_page`. EMA Homepage·뉴스·Working Party → `not_a_regulation`.
- `kind` 분포(247행): `regulation` 219 · `list_page` 17 · `not_a_regulation` 10 · `version_of` 1.
- 확인 못 한 것(식약처 게시판 화면 구조 · ICH Q1A~Q1E의 통합 Q1 여부 · 기타 4곳의 실제 차단 여부)은 "확인 필요" 표.

## 3. `sources.yaml` 스키마 [1차]·[2차]

근거: 받은 06 §1 · 받은 13 §6 · 받은 판단 A10 · 받은 12 #2 · D-022 · D-028 · D-030. 구현: P02(CL-01).

### 3.1 파일 규칙

| 항목 | 규칙 |
| --- | --- |
| 위치 | `config/sources.yaml`(Git 정본). Lambda에는 배포 번들로 들어간다(CDK 자산). 웹은 읽기만 |
| 최상위 | `schema_version`(패턴 `^1\.[0-9]+$`, D-027), `defaults`, `sources[]`(출처 행), `docs[]`(문서 행) |
| 검사 | `contracts/sources.schema.json`(MINOR 덧붙임 계약, D-022)으로 PR CI와 `rqa-collect-targets` 시작 때 검사. 틀리면 실행 실패. 모든 객체는 `additionalProperties: false`(모르는 칸 = 오류) |
| 덮어쓰기 | 문서 행 → 출처 행 → `defaults` 순으로 같은 이름 칸을 덮는다. 객체는 잎 단위로 합치고 목록은 통째로 바꾼다 |
| 층 | `defaults`에는 `user_agent`·`rate_limit`·`robots`·`hash`·`formats`·`size`·`scan`·`unzip`·`block_patterns`만. `date_rules`·`api`·`allowed_domains`는 출처 행에만. `doc_id`·`site_code`·`url`·`api_params`·`backfill`·`version_of`·`issuer`·`doc_status`·`sets`는 문서 행에만. `formats`·`match`·`parse`·`trust`·`hash`는 출처·문서 행 모두 |
| 로더 검사 | 한 호스트가 두 출처의 `allowed_domains`에 있으면 오류 · `site_code_pattern`이 입력 CSV `source` 칸과 어긋나면 오류 · `doc_id`·`site_code` 중복 오류 · `kind: version_of`인데 `version_of`가 가리키는 문서 행이 없으면 오류 |
| 정책 검사 | `scripts/check-policy.sh`(P02에서 추가, 일부러 어긴 예로 실패를 확인): `robots.respect: false` · Q02 전의 `robots_override` · `user_agent` 안의 이메일 꼴 · `allowed_domains`의 와일드카드 |
| 초안이 없을 때 | 형식만 만들고 실제 주소·패턴은 지어내지 않는다(받은 P02). P02가 넣는 값은 `targets_public.csv`·`targets_notes.md`에서 온 것만: 출처 15행, 입력 주소의 호스트, `formats`(notes가 "화면 → PDF"라 적은 FDA·EMA·WHO는 `[pdf]`) |
| 외부 호스트 | `allowed_domains`·`user_agent`·간격·robots는 `sources.yaml` 값으로만(받은 P02) |

### 3.2 출처 행 `sources[]`

| 칸 | 타입 | 뜻 | 예 | 단계 |
| --- | --- | --- | --- | --- |
| `source` | str(대문자) | 출처 코드. S3 경로·`clause_key` 첫 마디·KB `agency` 값 | `LAW` `MFDS` `FDA` `EMA` `ICH` `WHO` `EC` `OTH-AU` | 1차 |
| `name` | str | 표시 이름 | `식품의약품안전처` | 1차 |
| `stratum` | str | 표본 층. 기타 8곳은 `OTHER` | `MFDS` / `OTHER` | 1차 |
| `site_code_pattern` (또는 `site_codes`) | regex (또는 list[str]) | 입력 `site_code`가 이 출처인지 검증하는 규칙(둘 중 하나). 출처의 정본은 입력 CSV `source` 칸 | `"^PUB-OTH-AU-"` | 1차 |
| `allowed_domains` | list[str] | 받을 수 있는 호스트. 정확히 일치(와일드카드 없음). 리다이렉트 끝 주소와 링크 한 단계의 본체 호스트도 여기 있어야 한다(예 WHO의 `cdn.who.int`, ICH의 `database.ich.org` — 실제 값은 사람이 확인해 PR로, H-27) | `[www.mfds.go.kr]` | 1차 |
| `trust` | enum `api_official`·`web_official`·`untrusted` | 출처 신뢰 등급 | `web_official` | 1차 저장 · 2차 Guardrails G3(`rqa-ingest-guard`, Q09)가 읽음 |
| `license` | str | 이용 조건 메모(미확인이면 "확인 필요") | `공공누리 1유형(확인 필요)` | 1차 |
| `attribution` | str | 인용 카드 출처 표기(받은 판단 A10) | `출처: 식품의약품안전처` | 1차 |
| `user_agent` | str | 틀 `rqa-collector/{version} (+{contact})`. `{contact}`는 CDK context `collector_contact` → Lambda 환경 변수 `RQA_COLLECTOR_CONTACT`로만 넣는다(커밋 금지). 비면 `rqa-collector/{version}`만 쓰고 실행 요약에 경고(D-028 · H-25) | `rqa-collector/{version} (+{contact})` | 1차 |
| `rate_limit.min_interval_s` | float | 같은 출처(= 호스트) 요청 간격. 기본 0.4, robots `Crawl-delay`가 더 크면 그 값(최대 60). FDA는 1차부터 60 | `0.4` / FDA `60` | 1차 |
| `rate_limit.max_concurrency` | int | 출처 안 동시 다운로드 수. 1차는 `1`만 허용(간격을 SF `Wait`로 지키기 때문, 5.2절) | `1` | 1차 |
| `rate_limit.per_run_max` | int | 실행당 최대 다운로드 건수 | FDA `15` | 2차(1차는 표본이라 무시) |
| `rate_limit.connect_timeout_s` | int | TCP 연결 확인 시간. 넘으면 `BLOCKED` | `10` | 1차 |
| `robots.respect` | bool | robots.txt Disallow·Crawl-delay 따름. `true`만 허용 | `true` | 1차 |
| `api` | obj | `secret`: Secrets 이름(값 아님), `base_url`, `kind`(선택, 출처 기본값 `law`·`admrul`·`ecfr`). 문서 항목의 `api_kind`는 `fetch_route`에서 정하고 이 값보다 앞선다(LAW 출처에 법령 13행·행정규칙 27행이 함께 있다) | `{secret: rqa/law-api}` | 1차 |
| `formats` | list enum `api`·`hwpx`·`pdf`·`hwp`·`html`·`xml` | 판으로 인정할 형식 순서. 앞선 것 1개만 판(받은 결정 적재-R8) | `[api, hwpx, pdf, hwp]` | 1차 |
| `match.link_pattern` | regex | 화면에서 본체 링크를 고르는 규칙(href 또는 링크 글자에 맞는 첫 `<a>`). 있으면 링크 한 단계를 따라간다(6.3절 5b). 값은 사람이 화면을 보고 PR로 | `"\\.pdf$"` | 1차(정적 HTML) · 2차 Playwright |
| `hash.mode` | enum `text`·`file`·`rows` | 내용 해시 방식 | `text` | 1차 `text`·`file` · 2차 `rows` |
| `hash.strip_patterns` | list[regex] | 해시 전에 지울 것(타임스탬프·토큰·조회수·`Last updated` 줄). Python `re`, `MULTILINE` | `["조회수\\s*\\d+"]` | 1차 |
| `block_patterns` | list[str] | 차단·점검 페이지 표시. 최종 주소와 본문 앞 4KB에 대소문자 무시 부분 문자열로 찾는다 | FDA `abuse-detection-apology`, WHO·법제처 `/sorry` | 1차(단순 일치만) · 2차(나머지 규칙, 14.2절) |
| `size` | obj | 형식별 크기 범위 `{<format>: [min_bytes, max_bytes]}`. 시작값 `pdf [2000, 104857600]` · `hwpx [1000, 104857600]` · `hwp [2000, 104857600]` · `html [500, 10485760]` · `api [200, 52428800]` | `{pdf: [2000, 104857600]}` | 1차 |
| `size.drop_ratio` | float | 이전 판 대비 급감 기준. 시작값 0.5 | `0.5` | 2차 |
| `scan.min_chars_per_page` | int | 이 미만 쪽 = 스캔 쪽. 시작값 50 | `50` | 1차(표시만) |
| `unzip.max_bytes` | int | 압축 해제 상한(압축 폭탄). 시작값 209715200 | `209715200` | 1차 |
| `cycle` | enum `daily`·`weekly`·`monthly` | 수집 주기 | `weekly` | 2차 |
| `date_rules` | obj | 날짜 패턴(10.4절). `approved: true`만 사용 | 10.4절 | 1차 |
| `parse` | obj | 파싱 블록(→ `07-parse-ingest-kb.md`): `method`, `header_patterns`, `footer_patterns`, `drop_lines`, `drop_ranges`, `drop_sections`, `part_patterns`, `known_gaps` | `{method: law_kr}` | 1차(`method`·머리글) · 2차(나머지) |
| `kind_default` | enum | 이 출처 문서 행의 기본 `kind` | `regulation` | 1차 |
| `hub` | obj | 허브·검색 화면 매칭 규칙(14.2절) | — | 2차 Q02 |
| `discovery` | obj | 후보 탐색 규칙 | — | 3차 R01 |

### 3.3 문서 행 `docs[]`

| 칸 | 타입 | 뜻 | 예 | 단계 |
| --- | --- | --- | --- | --- |
| `doc_id` | str `^[A-Za-z0-9]([A-Za-z0-9-]{0,62}[A-Za-z0-9])?$` | 문서 ID. 파일 이름이 아님, 판이 바뀌어도 같음. 전체에서 유일(대소문자 무시). 문법 정본은 `04-data-model.md` | `LAW-PHARM-ACT`, `21CFR211` | 1차 |
| `source` | str | 출처 행 `source` | `LAW` | 1차 |
| `title` | str | 문서 제목 | `약사법` | 1차 |
| `site_code` | str | 입력 CSV `site_code`. **입력 행과 문서 행을 잇는 키**(6.1절) | `PUB-LAW-028` | 1차 |
| `url` | str | 현행 주소(판 주소 아님). 문서 직접 주소를 적으면 수동 대상 행도 `http`로 받는다(D-029). 없으면 입력 행의 주소 | — | 1차 |
| `kind` | enum | `regulation`·`list_page`·`not_a_regulation`·`version_of`. 판·KB·그래프 대상은 `regulation`과 `version_of`(부모 문서의 과거판) | `regulation` | 1차 |
| `version_of` | str | `kind=version_of`일 때 부모 문서 `doc_id`. 필수 | `LAW-PHARM-ACT` | 1차 |
| `issuer` | str | 발행 기관 코드(선택, 기본 = `source`). `ISSUED_BY`·Agency 노드는 이 값으로 만든다(→ `08-graph.md`, D-030). 예: `source: LAW`인 식약처 고시는 `MFDS` | `MFDS` | 1차 |
| `doc_type` | enum `regulation`·`guidance`·`guideline`·`annex`·`webpage` | KB `doc_type` 값. 없으면 입력 행의 값 | `regulation` | 1차 |
| `doc_status` | enum `final`·`draft` | 판의 문서 상태(선택, 기본 `final`). FDA 초안 가이던스처럼 초안인 문서만 `draft`를 적는다(사람이 PR로). 폐지는 이 칸이 아니라 폐지일로 다룬다(10.3절, D-099). 덧붙임(`05-contracts.md` 장부, D-102) | `draft` | 1차 |
| `lang` | enum `ko`·`en` | 본문 언어 | `ko` | 1차 |
| `formats` | list | 출처 행 덮어쓰기 | `[api]` | 1차 |
| `api_params` | obj | API 조회 값(법령 ID·행정규칙 ID·CFR part). 있으면 이름 검색을 건너뛴다(6.2절) | `{admRulId: "<id>"}` | 1차 |
| `backfill.versions` | list[{url, label?}] | 과거판 주소(아카이브·연혁) | `[{url: <url>, label: "2008"}]` | 1차(개정 쌍 문서만) |
| `match.link_pattern` | regex | 출처 행 덮어쓰기 | `"\\.pdf$"` | 1차 |
| `match.attach_pattern` | regex | 첨부 고르기(EMA "View" 대응) | — | 2차 |
| `parse` | obj | 출처 행 덮어쓰기. 한 출처에 method가 둘 이상일 때(MFDS API와 게시판 파일 등) 문서 행에 적는다(→ `07-parse-ingest-kb.md`) | `{method: numbered}` | 1차 |
| `hash.mode` · `hash.strip_patterns` | enum · list[regex] | 출처 행 덮어쓰기(7.1절) | `{mode: file}` | 1차 |
| `fetch.browser` | bool | 브라우저 필요. 1차(와 feature `playwright` 꺼짐)에서 true면 `skip: manual_required`(12절), 켜지면 14.3절 | `false` | 1차(분기만) · 2차 Playwright |
| `fetch.wait_for` | str | 표·본문 CSS 선택자. 붙으면(attached) 읽는다(14.3절) | `"table.docs"` | 2차 Q03 |
| `fetch.main_link` | str | 본체 링크 글자(대소문자·공백 무시 부분 일치, 브라우저 화면). `match.link_pattern`보다 앞선다(D-139) | `"Download the Final Guidance Document"` | 2차 Q03 |
| `fetch.version` | str | 판 표기 읽는 CSS 선택자(`rqa_common.dates.select` 부분집합) → `version_label` | `"#revision"` | 2차 Q03 |
| `expected_clauses` | int | 기대 조항 수(파싱 검사) | `57` | 1차 |
| `reviewed_hash` | str | 규칙을 검토한 판의 `content_hash` | — | 2차 |
| `robots_override` · `reason` | bool · str | robots 예외(9.2절). Q02 이후 사유와 함께 PR로만 | `true`, `"API 없음"` | 2차 |
| `replaces` | list[str] | 이 문서가 대체하는 옛 문서의 `doc_id` 목록(선택). 사람이 PR로 넣는다. 폐지·대체 안내와 `REPLACES` 간선의 원천이다(D-045, 덧붙임 — `05-contracts.md` 10.2절). 스키마 칸은 Q10이 넣었다(`sources` 1.2, D-153 ②) | `[OLD-DOC-ID]` | 1차(P05) · 스키마 Q10 |
| `sets` | list[str] | 실행 묶음 | `[s1]` | 1차 |
| `trust` | enum | 출처 행 덮어쓰기(업로드 등) | — | 2차 |

- 예(1차에 쓰는 칸만): `schema_version: "1.0"` · `defaults`에 `user_agent` 틀 · `rate_limit {min_interval_s: 0.4, max_concurrency: 1, connect_timeout_s: 10}` · `robots {respect: true}` · `hash {mode: text}` · `formats [api, hwpx, pdf, hwp, html]` · 출처 행 `LAW`(`allowed_domains [www.law.go.kr]`, `trust: api_official`, `attribution`, `api {secret: rqa/law-api}`, `block_patterns ["/sorry"]`, `date_rules {approved: false, fields: []}`, `parse {method: law_kr}`) · 문서 행 2개(`doc_id: LAW-PHARM-ACT`, `site_code: PUB-LAW-028`, `kind: regulation`, `sets: [s1]` / `doc_id: LAW-PHARM-ACT-20592`, `site_code: PUB-LAW-029`, `kind: version_of`, `version_of: LAW-PHARM-ACT`). 받은 06 §1-3의 예는 행정규칙 API를 MFDS 출처에 두지만 이 리포의 행정규칙 27행은 모두 `source = LAW`다(실측).

### 3.4 `attribution`·`license`·`robots_override`·연락처

| 칸 | 규칙 |
| --- | --- |
| `attribution` · `license` | 출처 행에 둔다. 수집 때 `.meta.json`(8.2절)에 복사한다. 인용 카드 표기는 웹이 번들의 `sources.yaml` 값과 Aurora `meta.clause`의 원문 주소로 만든다(웹은 S3를 읽지 않는다, D-102). 이용 조건을 확인 못 한 사이트의 원문은 S3에만 두고 저장소·화면 캡처로 내보내지 않는다(받은 판단 A10). 이용 조건 확인과 `license` 값은 사람(H-28) |
| `robots_override` · `reason` | 기본 없음(= Disallow는 막음). 쓰려면 Q02 이후 사유와 함께 PR로만. 예외 건수를 결과·보고서에 남긴다(9.2절) |
| 연락처 | 커밋하는 `user_agent`는 틀뿐이다. 실제 이메일·조직 이름을 커밋하지 않는다(`AGENTS.md` 3절). 값은 사람이 배포 때 context로(H-25) |

### 3.5 형식 → 확장자·mime

| `formats` 값 | 확장자 | `mime` | 앞 바이트 |
| --- | --- | --- | --- |
| `api` · `xml` | `.xml` | `application/xml` | `<?xml` |
| `hwpx` | `.hwpx` | `application/hwp+zip` | `PK\x03\x04` |
| `pdf` | `.pdf` | `application/pdf` | `%PDF` |
| `hwp` | `.hwp` | `application/x-hwp` | `D0 CF 11 E0` |
| `html` | `.html` | `text/html` | `<!DOCTYPE`·`<html`(앞 1KB, 대소문자 무시) |

## 4. 표본 뽑기와 `eval/sample_s1.py` [1차]

근거: 받은 06 §2 · 받은 12 #5 · 받은 13 §3 · `config/targets_notes.md` · D-031 · D-033. 구현: P02(CL-02).

### 4.1 규칙

| 항목 | 규칙 |
| --- | --- |
| 층 | 8개: 국가법령정보센터(`LAW`) · 식약처(`MFDS`) · FDA · EMA · ICH · WHO · EC · 기타 8곳(`OTHER`) |
| 층별 건수 | 기관마다 6건(6 이하면 전부). `OTHER`는 곳(출처)마다 1건. 합계 50(국내 12 · 해외 38) |
| 줄인 표본 | `--per-site 3` → 7×3+8 = 29건(받은 12 #5). `--must` 없이 돌린다(4.2절 규칙 7) |
| 층 안에서 | 정렬 → 등간격 추출, 시작점 고정 → 다시 뽑아도 같은 목록(4.2절) |
| 꼭 넣는 것 | 기관마다 목록 페이지 1건(있을 때) · 개정 전후 판을 구할 수 있는 문서 1건 → `config/s1_must.csv` |
| 쏠림 보정 | 문서 유형·형식이 한쪽으로 쏠리면 1~2건 교체하고 이유를 적는다(`--swap`). 지금 표본은 교체 0건. 쏠림 확인은 사람(H-26) |
| 같이 쓰는 곳 | 날짜 골든셋 · 파싱 골든셋 6~8(2차) · Q&A 골든셋 정답 문서. 골든 정답 문서는 수집 입력 집합 안에 둔다(4.4절, D-031) |

`config/s1_sample.csv`는 이미 뽑혀 있다: `pick=equal_interval` 36 · `pick=must` 14(실측).

| must 이유(`reason`) | 건수 | 대상(`config/targets_notes.md`) |
| --- | --- | --- |
| `revision_pair` | 6 | LAW 약사법 현행 + 과거판 주소(`version_of`) · EMA Clinical evaluation of new vaccines(2007 첫 판 → 2023 Rev.1, 확인) · ICH Q2(R2) · ICH M4Q(R1) + M4Q(R2) |
| `list_page` | 2 | EMA Procedural timetables · WHO 인플루엔자 권고 |
| `not_a_regulation` | 1 | EMA GMP Homepage |
| `draft_status` | 1 | FDA 21 CFR 211.110 Considerations(Draft) |
| `core_gmp` · `core` | 3 · 1 | 식약처 완제의약품 GMP 가이던스 · FDA Aseptic Processing · ICH Q9(R1) · WHO Stability of Vaccines |

### 4.2 `eval/sample_s1.py` 명세

```bash
python eval/sample_s1.py \
  --input config/targets_public.csv \
  --per-site 6 --other-per-source 1 \
  [--must config/s1_must.csv] [--swap <swap CSV>] \
  --out <출력 CSV>
```

| 인자 | 내용 |
| --- | --- |
| `--input`(별칭 `--in`) | 입력 CSV. 최소 칸 `site_code`, `url`, `source`, `stratum`, `dup_of`. 다른 칸은 그대로 옮김. UTF-8(BOM 허용) |
| `--must` | 칸 `site_code, reason`. `reason`은 자유 문자열(지금 값 6종은 4.1절) |
| `--swap` | 칸 `out_site_code, in_site_code, reason`. 사람이 적은 그대로 적용하고 `pick=swap` |
| `--per-site` · `--other-per-source` | 층별 건수 k · `OTHER` 출처별 건수(1만 지원) |
| `--sources`(선택) | `sources.yaml`을 주면 `site_code_pattern`으로 `source` 칸을 검증만 한다 |

알고리즘. 아래 규칙은 `targets_public.csv` + `s1_must.csv`에서 `config/s1_sample.csv`를 **바이트까지** 다시 만든다(이 기준선을 고칠 때 확인, 17,370바이트).

| # | 규칙 |
| --- | --- |
| 1 층 순서 | 입력에서 `stratum`이 처음 나온 순서(지금 입력: LAW · MFDS · WHO · OTHER · ICH · FDA · EMA · EC) |
| 2 모집단 | 층의 행 중 `dup_of`가 빈 행. `(site_code, url)` 오름차순 정렬. 크기 n |
| 3 등간격 | n ≤ k면 전부. 아니면 `i = floor(n/k/2 + j·n/k)` (j = 0..k-1) |
| 4 `OTHER` | 출처마다 규칙 2의 첫 행 1개. 출처 순서는 입력에서 처음 나온 순서. `pick=equal_interval`, `pick_reason = "곳(출처)마다 1건"` |
| 5 must | 층마다 must 행을 `site_code` 순으로 처리한다. 이미 뽑힌 행이면 `pick`만 `must`로 바꾼다. 아니면 남은 `equal_interval` 행 중 **층 전체 정렬(중복 행 포함) 인덱스의 거리**가 가장 가까운 행과 바꾼다. 거리가 같으면 인덱스가 작은 행. 한 번 바뀐 자리는 다시 고르지 않는다 |
| 6 swap | 규칙 5 뒤에 적용. `out_site_code`가 뽑힌 목록에 없거나 `in_site_code`가 같은 층이 아니면 오류 |
| 7 오류 | 층의 must 수가 k보다 많으면 오류로 끝낸다(`--per-site 3`에 지금 must 목록을 주면 ICH가 4건). `stratum`·`source`가 빈 행, 모르는 `site_code`의 must도 오류(어느 행인지 출력) |
| 8 출력 | 층은 규칙 1의 순서, 층 안은 입력 행 순서. 칸 = 입력 11칸 + `pick` + `pick_reason`(must는 `reason`, 규칙 4는 고정 글, 나머지 빈 값). UTF-8 BOM · 줄바꿈 LF · 필요한 칸만 따옴표(Python `csv` 기본) · 마지막 줄 끝에 LF |
| 9 표준 출력 | 층별 n·k·뽑은 수, 합계, 국내/해외 수 |
| 10 결정성 | 무작위 없음. 같은 입력·인자 → 같은 출력(바이트 동일) |

| 테스트(`tests/unit/test_sample_s1.py`) | 내용 |
| --- | --- |
| 가짜 입력 80행 | 층별 건수 · 결정성(두 번 실행 바이트 동일) · must 교체(이미 뽑힌 행 · 동률 · 연속 must) · `dup_of` 행 제외 · 규칙 7의 오류 |
| 대조 | `targets_public.csv` + `s1_must.csv` → 출력이 `config/s1_sample.csv`와 바이트 동일(받은 13 §3) |
| 줄인 표본 | `--per-site 3`(must 없음) → 29행 |

### 4.3 표본 → 문서 행

- `kind = regulation`이고 조항까지 적재할 문서는 `docs[]`에 행을 만든다(사람 + Claude 초안). `sets: [s1]`. 문서 행이 있어야 `parse`·`expected_clauses`·`lang`·`doc_status`를 정확히 줄 수 있다.
- `kind = version_of` 행은 `docs[]` 행이 반드시 있어야 한다(입력 CSV에는 부모를 가리키는 칸이 없고 `note` 글뿐이다). 지금 입력에서는 PUB-LAW-029(약사법 과거판) 1행이고, P02가 부모(PUB-LAW-028)와 함께 문서 행 2개를 만든다(3.3절 예).
- 그 밖의 행(목록 페이지 · 규정 아님 · 날짜만 볼 문서)은 문서 행 없이 입력 행만으로 수집한다(임시 문서 행, `doc_id` = `site_code` — 받은 03 §2.1 · 받은 12 #4). `kind = regulation`인 임시 문서 행도 판이 생기면 매니페스트로 적재되고, 적재가 쓰는 `title`·`doc_type`·`lang`·`issuer`는 매니페스트 항목 칸으로 넘긴다(6.4절, D-102).
- `dup_of`가 있는 행은 받지 않는다. 결과 행은 행마다 만들되(`RES#…#{site_code}`) 값은 첫 행의 결과를 복사하고 `linked_sk`도 같다(6.4절). 판·KB는 첫 행 하나이고, 판 항목 `source_keys[]`에 두 코드를 다 넣는다(받은 03 §2.2).

### 4.4 첫 실행 입력 (D-031)

| 항목 | 규칙 |
| --- | --- |
| 집합 | `s1_sample.csv`(50) ∪ `golden_docs.csv`(24) = 64행(겹침 10, 실측). 골든 정답 문서는 수집 입력 집합 안에 있어야 한다 |
| 만드는 법 | 실행 CLI(6.5절)가 두 파일의 `site_code` 합집합을 `targets_public.csv` 행 순서로, 입력 11칸만 담아 `manifests/input/{run_id}.csv`로 만든다 |
| 구성(실측) | `http` 26 · `hub_match` 18 · `hub_search` 6 · `api_law` 4 · `api_admrul` 4 · `browser` 4 · `manual` 2 → 자동 34 · 수동 대상 30. `kind`: `regulation` 60 · `list_page` 2 · `version_of` 1 · `not_a_regulation` 1. `dup_of` 0 |
| 손으로 넣는 순서 | MFDS·ICH 층 → 골든 정답 문서 → 나머지(H-27). 실행 요약의 "손으로 받을 행" 목록이 이 순서로 나온다(6.4절) |

## 5. 수집 SF `rqa-collect` [1차]

근거: 받은 06 §3 · 받은 12 #8 · 받은 05 §3.5. 구현: P02(CL-07). ASL은 `ingest/sfn/collect.asl.json`, CDK 본문은 `13-infra-security-ops.md`(`RqaIngest`).

### 5.1 실행 입력

```json
{
  "run_id": "collect-2026-12-04",
  "trigger": "manual",
  "input_csv": "manifests/input/collect-2026-12-04.csv",
  "doc_ids": null,
  "target_account": "<account>",
  "start_ingest": true
}
```

| 칸 | 규칙 |
| --- | --- |
| `run_id` | `collect-YYYY-MM-DD[-n]`(받은 03 §6, 정규식은 `04-data-model.md` 7.1절 — 그날 첫 실행은 접미 없음, 다음부터 `-2`). 실행 종류는 `trigger` 칸으로 구분. SF 실행 이름 = `run_id` → 같은 이름 거부로 겹침 방지. 정기 실행(2차)은 `-n` 없이 하루 1개 |
| `trigger` | [1차] `manual`·`backfill`. `reprocess`는 [2차] Q09(→ `07-parse-ingest-kb.md`). 매니페스트 enum 전체는 `05-contracts.md` |
| `input_csv` | `manifests/input/` 아래 키. 없으면 `doc_ids` 또는 `sets` 기준(결과 행의 `site_code`는 문서 행의 값) |
| `target_account` | 1차부터 검사: Lambda가 `sts:GetCallerIdentity`와 비교, 다르면 실패(받은 결정 적재-R19). 값은 실행 입력에서만(커밋 금지) |
| `start_ingest` | `false`면 `Finalize` 뒤에 끝난다 |

- 수집 쪽 미리 보기는 실행 CLI `plan`(6.5절) 하나다. SF 입력에 `dry_run`을 두지 않는다(D-103). 적재 쪽 Glue `--dry_run`은 그대로(→ `07-parse-ingest-kb.md`).

- 올리는 법(1차, 사람이 WSL에서): 실행 CLI `start`(6.5절)가 입력 CSV를 올리고 `rqa-collect`를 `--name <run_id>`로 시작한다. 에이전트는 실행하지 않는다.

### 5.2 상태 정의

| # | 상태 | 종류 | 입력 → 출력 | Retry | Catch |
| --- | --- | --- | --- | --- | --- |
| 1 | `Targets` | Task `rqa-collect-targets` | 실행 입력 → `{run_id, targets_key, sources:[{source, n}], expected_count}`. 대상 목록은 `staging/crawl/run_id=…/targets.json` | 2회, 2초·2배 | 실패 → `Fail`(result_code `COLLECT_FAILED`) |
| 2 | `Discover` | Map(inline, `ItemsPath $.sources`, MaxConcurrency 8) → Task `rqa-collect-discover` | 출처 1개 → `{source, items:[문서 항목], status}` | 3회, 5초·2배·지터 | `States.ALL` → Pass `{source, status: FAILED, items: []}`(다른 출처 계속) |
| 3 | `Download` | Map(inline, 출처별 묶음, MaxConcurrency = context `map_concurrency`) 안에 Map(MaxConcurrency 1) → `Wait`(`SecondsPath $.wait_s`) → Task `rqa-collect-download` | 문서 항목 1개 → 결과 항목 1개 | 3회, 5초·2배·지터(`Lambda.ServiceException`·`Lambda.TooManyRequestsException`·`States.Timeout`만) | `States.ALL` → Pass `{doc_id, site_code, status: ERROR, reason: lambda_error}` |
| 4 | `Finalize` | Task `rqa-collect-finalize` | `Download` 결과 전부 → `{manifest_key, summary_key, n_items, counts, result_code}` | 2회 | 실패 → `Fail` |
| 5 | `ShouldIngest` | Choice | `n_items > 0 && start_ingest && result_code ≠ COLLECT_FAILED` → `StartIngest`, 아니면 `Succeed` | — | — |
| 6 | `StartIngest` | Task `arn:aws:states:::states:startExecution.sync:2` → `rqa-ingest`. 실행 이름 = `ingest_run_id` = 수집 `run_id`의 `collect-`를 `ingest-`로 바꾼 값(날짜·접미 그대로, 예 `collect-2026-12-04-2` → `ingest-2026-12-04-2`, D-102) | `{manifest_key, ingest_run_id}` → 적재 결과 | 2회 | 실패해도 수집 결과는 유지. 실행은 `Fail`(result_code는 적재 쪽 값) |

- 요청 간격은 SF `Wait`가 지킨다. 한 출처의 문서는 한 줄로 서고(안쪽 Map 동시 수 1) 문서마다 `wait_s`초를 기다린 뒤 받는다. `wait_s = ceil(max(min_interval_s, Crawl-delay))`, 최대 60(시작값 `collect.crawl_delay_max_s`), `skip`이 붙은 항목은 0. `Wait`는 정수 초만 받으므로 기본 0.4초는 1초가 된다(추정). Lambda 컨테이너가 바뀌어도 간격이 유지되고, 대기하는 동안 Lambda 시간이 들지 않는다.
- [1차] 규모(64건)라 Distributed Map을 쓰지 않는다. Q04에서 같은 상태 이름으로 Distributed Map + `ResultWriter`로 바꾼다(14.1절). Q04부터 `Discover`는 `Download` 자식 실행의 첫 상태 `DiscoverSource`가 된다(D-157).
- "오류 없이 0건" 방지: `Finalize`가 결과 수 < `expected_count`면 `COLLECT_FAILED`가 아니라 부분 실패로 표시(`counts.partial = true`)하고 빠진 행의 결과 행을 만든다(6.4절, 받은 결정 수집-R9).

### 5.3 실행 결과 코드

| result_code | 조건 |
| --- | --- |
| `OK` | `Finalize` 완료. `ERROR`·`QUARANTINED`·`BLOCKED`가 있어도 문서 단위 실패면 `OK` + `counts` |
| `COLLECT_FAILED` | `Targets` 또는 `Finalize` 실패, 또는 `FAILED` 출처 수 ÷ 전체 출처 수 ≥ 0.5(시작값 `collect.failed_source_ratio`) |
| `LOCKED` | (적재 쪽 값) 적재 잠금으로 거부 |

- 레지스트리 실행 요약에는 `LOAD_HELD`·`LOAD_FAILED`도 올 수 있다(받은 03 §2.2, 받은 결정 운영-R16). 전체 집합은 `04-data-model.md`.

## 6. Lambda 4개 [1차]

근거: 받은 06 §4 · 받은 12 #8 · 받은 05 §3.5. 구현: P02(CL-06). 공통: Python 3.12, ARM64, `rqa_common`(envelope·logging·enums), 실행 역할 `rqa-collect-lambda`(→ `13-infra-security-ops.md`). 문서 1건 = JSON 로그 1줄(13절).

### 6.1 `rqa-collect-targets`

| 항목 | 내용 |
| --- | --- |
| 하는 일 | `sources.yaml` 검사 → 입력 CSV 행과 문서 행 결합 → 문서 항목 목록 |
| 결합 규칙 | 입력 행 `site_code` = 문서 행 `site_code`면 그 문서 행. 없으면 임시 문서 행(`doc_id = site_code`, 나머지는 입력 행 + 출처 행 값). 주소로는 결합하지 않는다(2.1절) |
| `kind` | 문서 행 값 → 입력 행 값 → `kind_default` 순. 응답으로 바꾸지 않는다(D-034) |
| `fetch_route` → 항목 | 2.2절 표. 문서 행에 직접 주소가 있으면 `http`. 문서 행 `fetch.browser: true`면 `skip: manual_required` — [2차] feature `playwright`(환경 변수 `RQA_COLLECT_BROWSER=on`)면 그 행과 입력 `browser` 행(직접 주소 없음)은 skip 없이 `browser`(14.3절, D-139) |
| `version_of` 행 | 항목 `doc_id` = 부모 `doc_id`(판을 부모 문서에 붙인다), `kind = version_of` 유지 |
| `dup_of` 행 | 항목을 만들지 않고 `dups:[{site_code, dup_of}]`로 따로 넘긴다(`rqa-collect-finalize`가 복사) |
| 문서 항목 | `{doc_id, source, site_code, url, kind, title, doc_type, lang, issuer, doc_status, fetch_route, formats, link_pattern, api_kind, api_params, fetch_browser, backfill_versions, expected_clauses, skip}` |
| 문서 정보 칸 | `title`·`doc_type`: 문서 행 → 입력 행. `issuer`: 문서 행 → `source`. `lang`: 문서 행 → 출처가 `LAW`·`MFDS`면 `ko`, 그 밖은 `en`. `doc_status`: 문서 행 → `final`(폐지 문서의 판도 `final`, D-099). 매니페스트 항목에 그대로 실린다(6.4절) |
| `expected_count` | 입력 행 수(= 결과 CSV 행 수 기대값) |
| 오류 | 스키마 위반 · 모르는 `site_code`·`source` · `version_of` 행에 문서 행 없음 → 예외(실행 실패) |

### 6.2 `rqa-collect-discover`

| 대상 | 하는 일 | 단계 |
| --- | --- | --- |
| `api_kind = law`·`admrul` | 국가법령 Open API로 현행판·연혁(`backfill`이면 모든 판)과 시행일자·공포(발령)일자·공포번호·제개정구분·폐지일자 읽기. 인증값은 Secrets `rqa/law-api`(H-24), URL 로그 마스킹. robots 검사 대상이 아니다(공식 API) | 1차 |
| 법령 ID 찾기 | `api_params`가 있으면 그대로. 없으면 입력 행 `title`로 이름 검색 → 정확히 같은 이름 1건이면 사용 · 0건 `NOT_FOUND`(`api_no_match`) · 2건 이상 `ERROR`(`api_ambiguous`, 사람이 `api_params`를 넣는다). 과거판 주소의 `(20592,20241220)` 꼴은 (공포번호, 공포일자)로 연혁에서 그 판을 고른다. 판 쌍이 없고 같은 법령 ID의 판만 여럿이면 공포일이 가장 늦은 판(서로 다른 ID가 여럿일 때만 `api_ambiguous`, D-112). 응답 필드 이름은 확인 필요(H-29). `api.base_url`이 비어 있으면 API를 부르지 않고 `BLOCKED`(`api_not_configured`, H-61 · D-112) | 1차 |
| `api_kind = ecfr` | 값만 둔다. 지금 입력에 21 CFR 본문 행이 없어 eCFR API 조회 코드는 만들지 않는다(입력에 행이 생길 때, 작업 미정 · 3차 후보, D-103). 이 값이 오면 `skip: manual_required` | 값만 |
| `http` | 문서 항목을 그대로 넘김. 출처의 `allowed_domains` 호스트마다 `robots.txt`를 실행당 1번 읽어(9.2절) 규칙을 `staging/crawl/run_id=…/robots/{host}.txt`에 두고, 항목 주소가 Disallow면 `skip: robots_disallow`, 읽지 못하면 `skip: robots_unreachable` | 1차 |
| `skip: manual_required` | 그대로 넘김 → 결과 `status=BLOCKED`, 사람에게(12절) | 1차 |
| 허브·검색 매칭 | 14.2절 | 2차 Q02 |
| Playwright 목록 탐색 | 목록 페이지 → URL만 | 2차 Q03 |

- 출력 항목에 `wait_s`(5.2절)와, API 출처면 `api_fields`(dict)를 붙인다. 다운로드 Lambda가 `api_fields`를 날짜 근거 `api_field`로 쓴다.

### 6.3 `rqa-collect-download` (문서 1건 = 호출 1번)

입력: 문서 항목 + `{run_id, trigger, api_fields, wait_s}`(예는 받은 06 §4-3).

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 건너뛰기 | `skip`이 있으면 바로 결과만 만들고 기록 |
| 2 | 간격 | 첫 요청 전 대기는 SF `Wait`가 했다. 같은 호출 안의 둘째 요청(5b)과 재시도 전에는 Lambda가 `wait_s`초 쉰다 |
| 3 | 연결 | TCP `connect_timeout_s` 안에 안 되면 `BLOCKED`(`connect_timeout`) |
| 4 | 조건부 요청 | [1차]는 쓰지 않는다(늘 전체를 받는다). `ETag`·`If-Modified-Since` 조건부 요청과 304 → `UNCHANGED`는 Q04(14.1절, D-103). 응답의 `etag`·`last_modified`는 1차부터 저장한다 |
| 5 | 받기 | 아래 HTTP 대응표. `allowed_domains` 밖으로 리다이렉트되면 중단(`QUARANTINED`, `domain`). 리다이렉트는 최대 5회 |
| 5b | 화면 → 본체 | `kind`가 `regulation`·`version_of`이고 `link_pattern`이 있으면: 받은 화면(HTML)에서 href 또는 링크 글자가 정규식에 맞는 첫 `<a>`를 고른다 → 상대 주소를 풀고 → `allowed_domains`·robots(그 호스트의 캐시, 없으면 읽음)를 검사 → `wait_s` 대기 → 본체를 받는다. 일치 0건 = `NOT_FOUND`(`link_not_found`). `link_pattern`이 없으면 화면이 본체다. `list_page`·`not_a_regulation`은 링크를 따라가지 않고 화면 자체를 받는다 |
| 5c | 형식 | 본체 형식이 `formats`에 없으면 판을 만들지 않고 `BLOCKED`(`link_rule_missing`) — 예: `formats: [pdf]`인 출처에서 링크 패턴 없이 HTML 화면만 받은 경우. `list_page`·`not_a_regulation`은 이 검사를 하지 않는다. 사람이 고른 본체(문서 행 `url`)나 5b로 고른 본체는 이 검사 대신 8.1절(`html_disguise` 격리)로 간다 — 링크 규칙이 없어서가 아니므로(D-112) |
| 6 | 차단 | 최종 주소나 본문 앞 4KB(시작값 `collect.block_scan_bytes`)에 `block_patterns` 일치 → `BLOCKED`(`block_pattern`), `check_needed=crawl_suspect`, 저장 안 함, 날짜 안 씀 |
| 7 | 파일 검사 | 8.1절 |
| 8 | 해시 | `file_sha` = 바이트 sha256 hex. `content_hash` = 7.1절 정규화 텍스트 sha256 hex. `file_sha`가 이전과 같으면 텍스트 추출을 건너뛴다 |
| 9 | 판정 | 7.2절 |
| 10 | 날짜 | 판 대상(`regulation`·`version_of`)만 10절 모듈 호출(API 필드·일반 추출기는 늘, 사이트별 `date_rules`는 승인된 것만) → 임시 버전 키(8.3절). P02 단계에서는 자리 함수(아래). 판이 없는 행(`list_page`·`not_a_regulation`)은 날짜를 계산하지 않고 날짜 칸을 비운다(`05-contracts.md`) |
| 11 | 기록 | 판 대상(`kind`가 `regulation`·`version_of`)의 `NEW`·`CHANGED`만 `raw/` + `.meta.json`(8.2절) → 레지스트리(7.3절) → 결과 행(11절). `list_page`·`not_a_regulation`은 `raw/`에 두지 않고 `DOC`의 비교 값(`last_file_sha`·`content_hash`)만 갱신한다(D-112) |

| HTTP 응답 | 처리 |
| --- | --- |
| 200 | 계속 |
| 304 | `UNCHANGED`([2차] Q04부터, 1차는 조건부 요청을 보내지 않는다) |
| 401 · 403 · 429 · 451 | `BLOCKED`(`http_{code}`). 재시도 없음 |
| 404 · 410 | `NOT_FOUND`(`http_{code}`) |
| 그 밖 4xx | `ERROR`(`http_{code}`). 재시도 없음 |
| 5xx · 읽기 타임아웃(30초, 시작값 `collect.read_timeout_s`) | 2회 재시도(시작값 `collect.retry_max`, 대기는 `wait_s`와 2초·4초 중 큰 값) 뒤 `ERROR`(`http_{code}`·`read_timeout`) |
| DNS·TLS 실패 | `ERROR`(`dns`·`tls`) |

- 출력(= 매니페스트 항목 재료, `manifest` 칸 이름 그대로 → `05-contracts.md`): `source, doc_id, url, s3_key, meta_key, mime, file_sha, content_hash, prev_content_hash, change_type, version_id_provisional, version_basis_provisional, action, doc_status, needs_ocr, ai_assisted, kind, status, reason` + 덧붙임 `title, doc_type, lang, issuer`(6.1절, 적재가 임시 문서 행에도 쓰는 문서 정보, D-102) + 매니페스트에 넣지 않는 `site_code`.
- 판의 `doc_status`는 문서 항목 값(`final`·`draft`)이다. 폐지된 문서의 판도 `final`이고 폐지일은 `repealed_date` → `valid_to`로만 닫는다. `withdrawn`은 레지스트리 `DOC`·`LATEST`의 문서 상태에만 쓴다(D-099).
- 앱 오류(받기 실패 등)는 예외로 던지지 않고 `status`로 돌려준다(문서 하나 실패가 전체를 멈추지 않음, 받은 결정 수집-R4). Retry는 Lambda 자체 오류에만 걸린다.
- 메모리 1,024MB · 제한 시간 300초 · `/tmp` 2GB(시작값, CDK context. FDA는 60초 대기 뒤 둘째 요청을 보낸다).
- P02의 날짜 자리 함수: `rqa_common.dates.identify_dates`가 P03에서 채워지기 전에는 날짜 칸을 비우고 `date_basis=collection` · `check_needed=pattern_missing` · `version_basis=collection`을 돌려주는 같은 이름·같은 시그니처의 함수를 둔다. 자리 함수의 날짜 모듈 버전 상수(`DATES_VERSION`)는 P03 값과 달라서, P03 뒤 첫 실행에서 판의 날짜가 다시 계산된다(7.2절 `dates_sig`). `rqa_common.enums.pick_check_needed()`(10.5절)는 P02 CL-04가 만들고 P03은 날짜 코드만 더한다(`crawl_suspect`·`same_date_review`·`list_page`는 수집 쪽이 내는 코드다, D-102).

### 6.4 `rqa-collect-finalize` (매니페스트 작성자 — 받은 12 #8)

| 항목 | 내용 |
| --- | --- |
| 매니페스트 | `change_type ∈ {NEW, CHANGED}`이고 판 대상(`kind`가 `regulation`·`version_of`)인 항목만 → `manifests/{run_id}.json`. 이것이 적재 범위다(문서 행이 없는 임시 문서 행 포함, 문서 정보는 항목 칸 `title`·`doc_type`·`lang`·`issuer`로). `version_of` 행의 항목은 부모 `doc_id`에 `kind: regulation`으로 넣는다(매니페스트는 `regulation`만 담는다는 계약 그대로). `contracts/manifest.schema.json`으로 검사한 뒤 쓰기(받은 결정 수집-R6) |
| `schema_version` · `target_account` | 매니페스트 스키마의 현재 판(`"1.1"` — 항목 칸 `title`·`doc_type`·`lang`·`issuer` 덧붙임, D-102 · D-112) · 실행 입력 값을 최상위에 넣음(적재 SF가 다시 비교). `target_account`는 받은 04 §1에 선택 필드로 이미 있다 |
| 실행 요약(레지스트리) | `PK=RUN#{run_id}, SK=META`에 `counts{discovered,new,changed,unchanged,quarantined,blocked,not_found,error,partial}`·`result_code`·`finished_at`. `result_code ≠ COLLECT_FAILED`이면 `PK=RUN, SK=LATEST`에 `run_id`(조건부, `04-data-model.md` 3.5절) |
| 실행 요약(파일) | `staging/crawl/run_id=…/summary.json`·`summary.md`: 층 × `status` 표 · `reason`별 건수 · 수집 자동화율(자동 대상 중 `NEW`·`CHANGED`·`UNCHANGED` 수 ÷ 자동 대상 수 — 첫 실행 64행이면 분모 34, D-094) · `raw/`에 1건 이상 있는 층 목록 · **손으로 받을 행 목록**(`site_code`·`url`·`reason`·골든 정답 문서 여부, 4.4절 순서, `manual_put.py` 명령 틀 포함) · 경고(`user_agent` 연락처 빔, 입력 `kind`·`fetch_route`와 어긋난 응답) |
| 빠진 행 | `Discover`가 `FAILED`인 출처의 행 = `ERROR`(`discover_failed`). SF Catch가 돌려준 행(레지스트리 기록 없음) = `ERROR`(`lambda_error`)를 여기서 기록(D-112). 그 밖에 결과가 없는 입력 행 = `NOT_FOUND`(`missing_result`) |
| `dup_of` 행 | 첫 행의 결과 행을 `site_code`·`url`만 바꿔 복사한다. 매니페스트에는 문서를 한 번만 넣는다 |
| 출력 | `{manifest_key, summary_key, n_items, counts, result_code}` |
| 권한 | `manifests/*`·`staging/crawl/*` 쓰기 — `rqa-collect-lambda`(받은 03 §1은 SF ResultWriter가 쓴다고 했으나 Lambda가 쓴다, 받은 12 #8). [2차] Q04부터 `Download` Distributed Map의 `ResultWriter` 파일(`staging/crawl/run_id=…/{map run id}/`)은 SF 역할 `rqa-sfn-collect`가 쓰고, finalize는 입력 `map_result`(`ResultWriterDetails`)로 그 파일을 읽는다(D-157) |

### 6.5 실행 CLI `ingest/collect/cli.py`

| 명령 | 하는 일 | 누가 |
| --- | --- | --- |
| `plan --input config/s1_sample.csv --input config/golden_docs.csv --run-id <id> [--no-ingest]` | 합집합 입력 CSV(4.4절)와 실행 입력 JSON을 로컬에 만들고(`--no-ingest`면 `start_ingest: false` — `rqa-ingest`가 생기는 P05 전, D-112) `sources.yaml`·결합을 검사해 대상 수(자동·수동 대상·층별)를 출력. AWS·외부 호출 없음 | 에이전트·사람 |
| `start --plan <폴더>` | 입력 CSV를 `manifests/input/{run_id}.csv`로 올리고 `rqa-collect`를 시작. 계정 확인(`sts:GetCallerIdentity`) 뒤에만 | 사람(WSL) |

## 7. 판정 규칙 [1차]

근거: 받은 06 §5 · 받은 03 §2.1·§2.2·§2.3 · D-035. 구현: P02(CL-04·CL-05).

### 7.1 내용 해시 정규화

| 형식 | 해시용 텍스트 |
| --- | --- |
| API XML | 조문 본문 요소 텍스트를 문서 순서로. 요소 이름을 픽스처로 확인하기 전에는 모든 텍스트 노드(확인 필요) |
| HWPX | ZIP 안 `Contents/section{n}.xml`의 텍스트 노드. `n`의 숫자 순 |
| PDF | pdfplumber 쪽별 텍스트 |
| HTML | `<main>` 또는 `<article>`이 있으면 그 안, 없으면 `<body>`. 거기서 `script`·`style`·`nav`·`header`·`footer`·`aside`·`form`·`noscript`·주석을 뺀 보이는 텍스트. 인코딩은 응답 헤더 → `<meta>` → UTF-8 |
| HWP5 | 해시 = `file_sha`([1차]), [2차]에 kordoc 텍스트 |

- 공통 순서: NFKC → `strip_patterns` 제거 → 공백류 하나로 → 앞뒤 공백 제거. 이 텍스트는 변경 감지에만 쓰고, 검색용 조항은 적재에서 원본을 다시 파싱한다.
- `hash_basis`: 정규화 텍스트로 냈으면 `text`. 스캔본이거나 정규화 텍스트가 200자 미만(시작값 `collect.hash_min_text_chars`)이면 `content_hash = file_sha`, `hash_basis = file`.
- `hash_norm_version`: 정규화 규칙·추출 라이브러리 묶음의 버전 문자열(코드 상수, 예 `n1`). 추출 라이브러리 잠금이 바뀌면 올린다. 판 항목·`DOC`에 `hash_basis`와 함께 적는다(`DOC`의 값은 덧붙임 속성, `04-data-model.md` 3절). [1차]는 적기만 한다. 이전 값과 다를 때 이전 판의 `raw/` 원문을 새 규칙으로 다시 정규화해 비교하는 것(라이브러리를 올렸다고 전부 `CHANGED`가 되지 않게)은 Q04다(14.1절, D-103). 그 전에 값을 올리면 그 실행은 해시가 다른 판을 `CHANGED`로 낸다.
- 해시 정규화는 출처별 설정(`hash.mode`·`strip_patterns`)으로 빠져 있어야 한다(받은 P02 리뷰 포인트).
- 변경 골든 C05·C06(본문은 같고 `Last updated`만 바뀜)을 직접 쓴 짧은 글 픽스처로 재현해 `UNCHANGED`가 나오는지 본다(D-036).

### 7.2 판정 표

위에서부터 처음 맞는 줄. `reason` 값은 7.4절.

| 순서 | 조건 | `status` | 레지스트리 | 매니페스트 |
| --- | --- | --- | --- | --- |
| 1 | `skip` 3종 · 연결 실패 · 차단 패턴 · 401·403·429·451 · `link_rule_missing` | `BLOCKED` | `DOC` 항목 `last_status` 갱신 + 결과 행 | 안 넣음 |
| 2 | 404·410 · `link_not_found` · `api_no_match` | `NOT_FOUND` | 위와 같음 | 안 넣음 |
| 3 | 재시도 뒤 받기 실패 · 그 밖 4xx · `api_ambiguous` | `ERROR` | 위와 같음 | 안 넣음 |
| 4 | 파일 검사 실패(8.1절) · 허용 도메인 밖 리다이렉트 | `QUARANTINED` | 판 항목을 만들지 않고 `last_status=QUARANTINED` + 결과 행 | 안 넣음 |
| 5 | `file_sha`가 이전과 같음 · `content_hash`가 이전과 같음 · 같은 `PK`에 같은 `content_hash`의 판 항목이 이미 있음 · (Q04부터) 304 | `UNCHANGED` | `LATEST`의 `url`·`etag`·`last_modified`, `DOC`의 `last_status`·`last_checked_at`·`last_run_id` + 결과 행(`04-data-model.md` 3.5절). 판 항목과 `raw/`는 건드리지 않는다 | 안 넣음 |
| 6 | 비교할 이전 값이 없음 | `NEW` | 판 추가 + `LATEST`(더 새 판일 때) + 결과 행 | 넣음 |
| 7 | 이전 값과 해시 다름 | `CHANGED` | 판 추가, `LATEST`는 더 새 판일 때만 + 결과 행 | 넣음 |

| 행 종류 | "이전 값"을 읽는 곳 | 판 항목 |
| --- | --- | --- |
| `regulation` | `LATEST` 항목 + 같은 `PK`의 판 항목들 | 만든다 |
| `version_of` 행 · `backfill.versions`의 판 | 같은 `PK`(부모 문서)의 판 항목들만. `LATEST`와는 비교하지 않는다 → 같은 해시가 있으면 `UNCHANGED`, 없으면 `NEW` | 부모 문서에 만든다 |
| `list_page` · `not_a_regulation` | `DOC` 항목의 `content_hash`·`last_file_sha`·`etag`·`last_modified`(`last_file_sha`는 덧붙임 속성) | 만들지 않는다(결과 행만. 판·KB·그래프 대상 아님, 받은 결정 수집-R10) |

- `REVISED`·`EDITORIAL`은 적재가 확정한다. [1차]는 Map B가 없으므로 `CHANGED` 그대로 둔다.
- `UNCHANGED`의 결과 행 날짜 칸은 가리키는 판(`linked_sk`)에서 복사한다. 판이 없는 행(`list_page`·`not_a_regulation`)은 날짜 칸을 비운다(`05-contracts.md`, D-102).
- 날짜 서명 `dates_sig` = sha256(날짜 모듈 버전 상수 `DATES_VERSION` + 적용한 `date_rules`의 `approved` + `fields`) 앞 8자. 판 항목에 저장한 값과 다르면 저장된 원문(`raw/`)으로 날짜만 다시 계산해 판 항목과 결과 행을 갱신한다. 새 판은 만들지 않는다 — 패턴을 승인한 뒤, 또는 P02 자리 함수에서 P03 모듈로 바뀐 뒤 다시 돌리면 날짜가 채워지게 하는 장치다(D-102).
- 판 항목 `status`의 `FAILED`(파싱 실패, 적재 SF가 씀)는 결과 CSV에 나오지 않는다. 받기 실패는 처음부터 결과 행 `ERROR`다(`04-data-model.md` 8.1절).
- 같은 입력으로 두 번 돌리면 첫 실행에서 `NEW`·`CHANGED`였던 행은 전부 `UNCHANGED`가 되고 판 수가 그대로다(수용 기준).

### 7.3 레지스트리에 쓰는 순서 (받은 결정 수집-R6)

키·속성·트랜잭션 꼴의 정본은 `04-data-model.md` 3절(D-095 · D-102). 여기는 수집이 읽고 쓰는 것만 적는다.

| 순서 | 하는 일 |
| --- | --- |
| 1 읽기 | `LATEST`(강한 일관성) · `DOC` · `Query begins_with(SK, 'VER#')`(같은 해시의 판 찾기) |
| 2 판정 | 7.2절. 쓸 항목과 트랜잭션 꼴을 정한다 |
| 3 쓰기 | `TransactWriteItems` 1건(아래 두 꼴 중 하나). 반쯤 기록된 상태를 만들지 않는다 |
| 4 취소되면 | 취소 사유를 항목별로 본다. 판 Put의 조건 실패(같은 판이 이미 있음) = 중복 → 오류가 아니고 결과 행·`DOC`만 다시 Put한다(더 새 판 꼴에서는 이미 그 판을 가리키는 `LATEST` Put의 조건 실패도 함께 중복으로 본다, D-112). 그 밖(`LATEST` 경합 포함)은 다시 시도하지 않고 결과 행·`DOC`만 써서 `ERROR`(`registry_conflict`) |

| 꼴 | 언제 | 넣는 항목 |
| --- | --- | --- |
| 더 새 판 | 판 대상이고 `LATEST`가 없거나 새 판의 `version_ord`가 더 클 때 | 판 Put + `LATEST` Put + 직전 `LATEST` 판 닫기 Update + 결과 행 Put + `DOC` Put |
| 과거 판 | 판 대상이고 새 판의 `version_ord`가 `LATEST` 이하일 때(`version_of` 행 · `backfill` 판) | 판 Put + 결과 행 Put + `DOC` Put |
| 판 없음 | `UNCHANGED` · 판을 만들지 않는 `status` · `list_page`·`not_a_regulation` | 7.2절 표의 갱신 + 결과 행 Put + `DOC` Put |

| 항목 | 키 | 조건 · 값 |
| --- | --- | --- |
| 판 | `PK=DOC#{source}#{doc_id}`, `SK=VER#{version_id_provisional}#{content_hash}` | `attribute_not_exists(SK)`. 임시 구간 `valid_from` = 임시 `version_id` 날짜(`version_basis = collection`이면 센티널 `10000101`), `valid_to = 99991231`(폐지일이 있으면 그 날짜, D-099). 확정 구간은 적재가 다시 계산한다 |
| `LATEST` | `SK=LATEST` | `attribute_not_exists(SK) OR version_ord < :new`. 판이 폐지일을 가지면 `doc_status = withdrawn`, 아니면 판의 `doc_status`(D-099) |
| 직전 `LATEST` 판 닫기 | 읽은 `LATEST`의 `ver_sk` | `valid_to` = 새 판의 `version_id` 날짜(임시) |
| 결과 행 | `SK=RES#{run_id}#{site_code}` | 무조건 덮어쓰기. 속성은 `04-data-model.md` 3.3절 + 덧붙임 `reason`(7.4절) |
| 문서 상태 | `SK=DOC` | 무조건 덮어쓰기. `last_status`·`last_checked_at`·`last_run_id`. 판이 없는 행은 `content_hash`·`etag`·`last_modified` + 덧붙임 `last_file_sha`·`hash_norm_version`도. 판이 폐지일을 가지면 `doc_status = withdrawn`(D-099) |

- 판·`LATEST`·문서 상태·결과 행의 `PK`는 모두 `DOC#{source}#{doc_id}`(받은 03 §2.1). `version_of` 행의 결과 행도 부모 문서의 `PK` 아래에 있다. 실행 요약만 `PK=RUN#{run_id}`.
- `version_ord`(N) = 날짜 8자리 × 1000 + rN(접미사가 없으면 1). 예 `2024-08-01` → `20240801001`, `2024-08-01.r2` → `20240801002`. 문자열 비교로는 `.r10`이 `.r2`보다 앞서기 때문에 둔다(D-035).
- `LATEST` 속성은 `04-data-model.md` 3.3절이 정본이다. 수집은 `ver_sk`·`version_id`·`version_ord`·`content_hash`·`file_sha`·`etag`·`last_modified`·`url`·`valid_from`·`doc_status`·`run_id`·`updated_at`을 읽고 쓴다.
- 판 항목 속성은 `04-data-model.md` 3.2절이 정본이다. 수집이 채우는 것은 그 표의 수집 칸 + 날짜 칸(10.6절)이고, 수집이 덧붙인 속성은 `repealed_date`·`dates_sig`다(`05-contracts.md` 장부, D-102).
- `version_id`가 적재에서 확정돼 바뀌어도 `SK`는 다시 쓰지 않는다. 확정 값은 `version_id` 속성에 둔다(받은 03 §2.1, 판 순서는 `valid_from`·`version_id` 속성).

### 7.4 `reason` 값

결과 행·로그·실행 요약·매니페스트 항목의 `reason`(문자열)에 쓰는 값. 계약 enum이 아니라 수집 코드의 상수다.

| `status` | `reason` |
| --- | --- |
| `BLOCKED` | `manual_required` · `robots_disallow` · `robots_unreachable` · `connect_timeout` · `block_pattern` · `http_401`·`http_403`·`http_429`·`http_451` · `link_rule_missing` · `api_not_configured`(덧붙임, D-112) · [2차] `ai_assist_blocked`(Q05, 14.4절, D-160) |
| `NOT_FOUND` | `http_404`·`http_410` · `link_not_found` · `api_no_match` · `missing_result` |
| `ERROR` | `http_{code}` · `read_timeout` · `dns` · `tls` · `api_ambiguous` · `lambda_error` · `discover_failed` · `registry_conflict` · [2차] `browser_error`·`browser_wait_timeout`·`browser_page_too_large`(Q03, 14.3절, D-139) · `ai_assist_failed`(Q05, 14.4절, D-160) |
| `QUARANTINED` | `domain` · `signature` · `html_disguise` · `size` · `unreadable` · `encrypted` · `zip_bomb` |
| `UNCHANGED` | [2차] Q04: `not_modified`(조건부 요청 304) · `not_due`(`cycle`이 안 됨) · `deferred`(`per_run_max` 넘음) (D-158) |

## 8. 파일 검사 · 사이드카 · 버전 키 [1차]

근거: 받은 06 §6~§8 · 받은 12 #19 · 받은 03 §1·§6 · D-022. 구현: P02(CL-04).

### 8.1 파일 검사 (받은 결정 수집-R8)

| 검사 | 방법 | 실패하면 |
| --- | --- | --- |
| 실제 형식 | 앞 바이트(3.5절) | 격리(`signature`) |
| HTML 위장 | Content-Type `text/html`인데 기대 형식이 아님, 또는 앞 1KB에 `<html`·`<!DOCTYPE` | 격리(`html_disguise`) |
| 크기 | `size`의 형식별 범위 | 격리(`size`) |
| 열림·암호 | PDF 열기·쪽 수·암호, HWPX 압축 해제 | 격리(`unreadable`·`encrypted`) |
| 압축 폭탄 | 해제 합계 > `unzip.max_bytes` | 격리(`zip_bomb`) |
| 스캔본 | 쪽당 글자 수 < `scan.min_chars_per_page`인 쪽이 있으면 `needs_ocr=true` | 표시만(1차는 적재에서 검토 처리) |
| 같은 문서인가 | 제목 유사도 | 2차 |
| DRM·오류 응답이 문서 확장자로 저장 | 위 형식·열림 검사로 잡힘 | 격리(이전 판으로 넘어가지 않음, 받은 결정 적재-R18) |

- 격리 경로: `raw/_quarantine/{run_id}/{source}/{doc_id}/{file_sha}.{ext}` + `.reason.json`(`{checks, reason, url}`). 수명 주기 30일 삭제(→ `13-infra-security-ops.md`). 허용 도메인 밖 리다이렉트(`domain`)는 받은 파일이 없으므로 `.reason.json`만 쓴다.
- 파일 경로·URL을 입력으로 받는 코드는 작업 폴더·허용 호스트 안인지 검증한다(`AGENTS.md` 2절).

### 8.2 원문·메타 사이드카 (받은 결정 수집-R8)

- 원문: `raw/{source}/{doc_id}/{file_sha}.{ext}` — 덮어쓰기 없음(같은 파일 = 같은 경로). 원문 경로에는 버전을 넣지 않는다.
- 사이드카: `raw/{source}/{doc_id}/{file_sha}.meta.json`. 스키마 `contracts/raw_meta.schema.json`(D-022, P02). 칸:

| 칸 | 내용 |
| --- | --- |
| `url` · `final_url` | 요청 주소(입력 행의 주소) · 실제로 본체를 받은 주소 |
| `file_name` | 날짜 근거 `file_name`이 읽은 파일 이름(`Content-Disposition` → `final_url`의 마지막 마디). 적재가 날짜를 다시 확정할 때 같은 값을 쓰게 남긴다(덧붙임, D-102) |
| `http` | `{status, content_type, etag, last_modified, length}`. 손으로 받은 파일은 `null` |
| `fetched_at` · `run_id` · `trigger` | 받은 시각 · 실행 · 실행 종류 |
| `collector` | `{stage, version, image}`. `stage` 값: `api`·`download`·`manual`·`playwright`(2차)·`harness`(2차) |
| `ai_assisted` | bool |
| `checks` | `{signature, pages, encrypted, scan_pages}` |
| `hash` | `{content_hash, hash_basis, hash_norm_version}` |
| `version_provisional` | `{version_id, version_basis, version_label}` |
| `dates` | `{effective_date, date_basis, date_snippet, confidence}`(받은 06 §7 예) |
| `page` | 화면에서 본체로 넘어간 경우만: `{url, file_sha, s3_key}`. 화면 HTML은 같은 접두사에 `raw/{source}/{doc_id}/{page_sha}.html`로 저장한다(판 항목은 만들지 않음). `page_field` 근거의 `date_snippet`이 원문에 있는지 평가가 대조할 수 있게 하는 값이다 |
| `license` · `attribution` | `sources.yaml` 값(3.4절) |

- 원문 `raw/`·`parsed/`·`curated/`는 S3에만 둔다. 테스트 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만(`AGENTS.md` 7절).

### 8.3 버전 키 규칙 (받은 결정 수집-R5 · 받은 12 #19)

| 순위 | `version_basis` | 날짜 출처 | 예 |
| --- | --- | --- | --- |
| 1 | `effective` | 시행일(부칙 시행일, coming into operation) | `2024-08-01` |
| 2 | `issue` | 공포·발행일 | FDA 가이던스 발행일 |
| 3 | `label` | 출처 표기에서 날짜를 얻은 경우(Rev.2, 제2024-30호, TRS 호수에 딸린 날짜) | — |
| 4 | `collection` | 수집일(KST `YYYY-MM-DD`). 시점 질의에서 제외(받은 12 #19) | `2026-12-04` |

- 형식 `version_id = YYYY-MM-DD`. 같은 문서·같은 날짜에 다른 `content_hash`가 오면 `.r2`, `.r3`…(조용한 정정). [1차]는 자동으로 붙이고 결과 행 `check_needed=same_date_review`. [2차] Q02의 동작은 14.2절(D-072). 적재가 날짜를 확정한 뒤의 번호는 Map A가 다시 매긴다(`04-data-model.md` 7.3절).
- 수집은 임시(`*_provisional`), 적재(Map A)가 본문 날짜로 확정한다(→ `07-parse-ingest-kb.md`).
- `version_label`은 판 표기 원문 그대로(`제2024-30호`, `Rev.2`).

## 9. 외부 사이트 예절 [1차]

근거: 받은 06 §1-1·§4-3·§15 · 받은 13 §6 · 받은 판단 A10·A11 · 받은 P02 · `AGENTS.md` 7절 · D-028.

### 9.1 요청 간격 · User-Agent · 도메인

| 항목 | 규칙 |
| --- | --- |
| 요청 간격 | 기본 0.4초, robots `Crawl-delay`가 더 크면 그 값(최대 60). FDA 60초. SF `Wait`가 정수 초로 올려 지킨다(5.2절). FDA 실행당 15건 상한은 2차 |
| 동시 수 | 출처 안 1(1차 고정). 한 호스트는 한 출처에만 있으므로 호스트 단위로도 1이다 |
| User-Agent | `sources.yaml`의 틀 + 배포 때 넣는 연락처(D-028). robots 규칙을 고를 때의 제품 토큰은 `rqa-collector` |
| 도메인 | `allowed_domains` 밖 리다이렉트·링크는 중단(`QUARANTINED`, `domain`) |
| 수집 페이지 | 신뢰 불가 입력. 페이지 안 지시문을 따르지 않는다 |
| 로그인·CAPTCHA | 받지 않는다(받은 결정 수집-R9). 그 행은 `BLOCKED` |

### 9.2 robots

| 규칙 | 내용 |
| --- | --- |
| 기본 | `robots.respect: true`만. Disallow는 예외 없이 `BLOCKED(robots_disallow)`(받은 판단 A11) |
| 읽는 때 | `rqa-collect-discover`가 호스트마다 실행당 1번. 다운로드 Lambda는 그 캐시를 읽고, 링크 한 단계로 새 호스트가 나오면 그때 1번 읽는다 |
| 규칙 고르기 | `User-agent: rqa-collector` 묶음 → 없으면 `*` 묶음. 경로 일치는 가장 긴 규칙 우선(RFC 9309) |
| `robots.txt` 응답 | 200 = 그 규칙 · 4xx = 제한 없음 · 5xx·타임아웃·연결 실패 = 전부 막힌 것으로 보고 `BLOCKED(robots_unreachable)`(RFC 9309). 본문은 500KB까지만 읽는다(시작값 `collect.robots_max_bytes`) |
| 대상 아님 | 국가법령 Open API 호출(공식 API·인증 키) · `manual_put.py`(사람이 브라우저로 받음) |
| 예외 | Q02 이후, `robots_override: true` + `reason`을 PR로만. 예외 건수를 결과·보고서에 남긴다 |

### 9.3 연속 실패와 자동 테스트

- 같은 호스트 연속 실패 시 남은 요청 생략은 [2차] Q02(14.2절, 호스트 상태 표가 그때 생긴다). [1차]는 `BLOCKED`·`ERROR`로 문서 단위 기록만.
- 자동 테스트(`tests/unit` 등)는 네트워크를 막고 저장된 HTML·JSON 픽스처만 쓴다. 규제 사이트는 부르지 않는다. 실사이트 호출은 `tests/live`에서 사람이 수동으로(기본 실행에서 제외, 마커 `live`. 받은 P02). P02는 기관별 1건씩 받는 수동 스크립트를 `tests/live/`에 두고, 시험은 머지 뒤 사람이 WSL에서 한다(H-29).

## 10. 날짜 식별 모듈 [1차]

근거: 받은 06 §9(받은 결정 수집-R13·R14) · 받은 P03 · 받은 13 §7 · D-035 · D-038. 구현: P03(CL-03). 날짜는 코드가 정하고 LLM은 쓰지 않는다.

### 10.1 위치·인터페이스

- 모듈 `common/rqa_common/dates.py` — 수집 Lambda(임시)와 파싱 Lambda(확정)가 같은 코드를 쓴다. `common/`은 3.9 문법(받은 02 §3). 파싱 Lambda는 수집 때와 같은 입력 묶음(`api_fields`·`page_html`·`text_head`·`text_tail`·`file_name`·`fetched_at`)을 넘긴다(`page_html`은 `.meta.json` `page.s3_key`, `file_name`은 `.meta.json` `file_name`, D-102).

```python
def identify_dates(
    source_cfg: dict, doc_row: dict,
    *, api_fields: Optional[dict], page_html: Optional[str],
    text_head: Optional[str],          # 본문 앞 약 6,000자
    text_tail: Optional[str] = None,   # 본문 끝 약 3,000자
    file_name: Optional[str], fetched_at: datetime, suspect_block: bool,
    limits: Optional[DateLimits] = None,  # 덧붙임(D-113): 기본은 thresholds.yaml dates.*
) -> DateResult
```

| `DateResult` 칸 | 뜻 |
| --- | --- |
| `enacted_date` · `effective_date` · `revised_date` · `published_at` · `version_label` | 날짜 칸(없으면 None) |
| `repealed_date` | 폐지일(법령 API 폐지일자, 없으면 None). 판의 `valid_to`가 된다(D-099 · D-102) |
| `date_basis` | `api_field`·`text_effective`·`page_field`·`text`·`file_name`·`collection` |
| `date_snippet` | 읽은 글(원문 그대로, 최대 300자 — 코드포인트 기준, D-035) |
| `confidence` | float. `config/thresholds.yaml` 값(10.2절) |
| `check_needed` | 코드 목록(10.5절). 한 값으로 줄이는 것은 `pick_check_needed()` |
| `candidates` | 찾은 후보 전부 `{field, value, basis, snippet, rejected}`. `rejected`는 버린 이유(`before_min_year`·`future`·`old_history`·`ambiguous_order`·`month_only`·`relative`·`lower_rank`) 또는 `null`(채택). 같은 순위에서 `pick` 규칙으로 밀린 후보는 `not_picked`(D-113 ①). 후보마다 `rule`(어느 추출기·규칙) 칸을 덧붙인다 |

- `text_head`·`text_tail` 길이는 시작값 `dates.text_head_chars: 6000` · `dates.text_tail_chars: 3000`. 한국 고시의 부칙 시행일과 영문 문서의 Document history는 문서 끝에 있어 앞부분만 보면 놓친다. 본문이 두 길이의 합보다 짧으면 `text_tail`은 비운다(같은 글을 두 번 읽지 않게).
- 설명 CLI: `python -m rqa_common.dates explain --source <SRC> --page <html> --text <txt> [--api <json>]` — 후보 전부와 버린 이유, 고른 값을 표로 출력한다. `date_rules` 초안과 승인 PR에서 사람이 "왜 이 날짜인가"를 보는 도구다. 로컬 파일만 읽는다(작업 폴더 안만). 덧붙인 선택 인자(D-113 ⑦): `--file-name` · `--fetched-at` · `--sources` · `--preview-draft`(그 출처의 초안 규칙을 승인한 듯 미리 돌려 봄. 아무것도 승인하지 않는다).

### 10.2 근거 계층 (받은 06 §9-2)

| 순위 | `date_basis` | 읽는 곳 | `confidence` 시작값(`dates.confidence.{date_basis}`) | 처리 |
| --- | --- | --- | --- | --- |
| 1 | `api_field` | 법령·행정규칙·eCFR API 날짜 필드 | 0.95 | 그대로 |
| 2 | `text_effective` | 본문 앞·끝(`text_head`·`text_tail`)의 시행 문구 | 0.95 | 그대로 |
| 3 | `page_field` | 웹 화면 날짜 칸 | 0.9 | 그대로 |
| 4 | `text` | 그 밖 본문·표지 문서 날짜 | 0.8 | 발행일(`published_at`)로 |
| 5 | `file_name` | 파일 이름 날짜. `YYYYMMDD`·`YYYY-MM-DD`·`YYYY_MM_DD`·`YYYY.MM.DD`(연도가 앞인 꼴)만. 파일 이름은 `Content-Disposition` → 주소의 마지막 마디 | 0.7 | 노란 표시 |
| 6 | `collection` | 수집일 | 0.3 | 시행일 칸 비움 + `pattern_missing` 또는 `collection_only`(10.5절) |

- 칸마다 가장 높은 순위 근거 하나를 쓴다.
- 누가 도나(D-102): API 필드(1)와 코드에 내장된 일반 추출기(2·4·5 — 본문 시행 문구·본문 날짜·파일 이름의 10.7절 날짜 꼴)는 승인 없이 늘 돈다. 사이트별 `date_rules.fields`(화면 칸 3과 출처 전용 본문 규칙)는 `approved: true`일 때만 쓴다(10.4절).
- 일반 추출기의 문구 목록(본문 시행 문구 · 본문 날짜 · 한국 머리글 · 이름표 없는 본문 앞 첫 날짜 · `다만` 조항 건너뜀 · `공포한 날부터`)과 API 필드 이름은 D-113 ③④, 코드 상수 `GENERIC_RULES`·`API_FIELD_MAP`이 정본이다.
- 행의 대표 근거(`date_basis`·`date_snippet`·`confidence`)는 채워진 칸 중 `effective_date` → `revised_date` → `enacted_date` → `published_at` 순으로 처음 나오는 칸의 근거다. 아무 칸도 없으면 `collection`.
- `confidence < 0.8`(시작값 `dates.low_confidence`)은 화면 노란 표시, 답에서는 "가능성"으로만.
- 비교 기준선(받은 06 기준): 이전 검증에서 본문 시행 문구 144/144, 파일 이름 6/13 일치 → 본문이 파일 이름보다 앞.
- `confidence` 값은 코드 상수가 아니라 `config/thresholds.yaml`에 둔다(받은 P03 리뷰 포인트).

### 10.3 기관별 규칙표 (받은 06 기준, 실제 화면은 `date_rules` 초안 작업 때 확인)

| 출처 | 제정일 | 시행일 | 개정일·판 | 비고 |
| --- | --- | --- | --- | --- |
| LAW(법령·행정규칙) | 연혁의 "제정" 판 | API 시행일자(부칙 시행일) | 공포(발령)일자·공포(발령)번호·제개정구분 | 폐지일자 → `repealed_date` → 판 `valid_to`. 판은 `final` 그대로, `withdrawn`은 `DOC`·`LATEST` 문서 상태에만(D-099, → `07-parse-ingest-kb.md`) |
| MFDS(게시판 글·첨부) | — | — | 고시번호·고시일, 없으면 등록번호·등록일. 첨부 PDF 표지·개정 이력 | 이 리포의 MFDS 34행은 모두 게시판 경로다. 행정규칙은 LAW 출처에 있다(실측) |
| FDA | First published(있으면) | — (가이던스는 시행일 개념 약함) | 화면 `Content current as of`, 표지 연월·Revision, 본문 `Document issued on` | Docket `Posted`는 새로 만듦. 표지가 연·월뿐이면 10.5절 "연·월만" |
| EMA | First published | PDF 본문 `Date for coming into effect`, 화면 `Legal effective date` | 표지 날짜, `Document history Revision N` | |
| ICH | — | — | 목록 갱신 시각, PDF `Step 4 version dated`·`Adopted on` | R2·R3은 다른 규정이 아니라 판 |
| WHO | `First issued` | — | TRS 호수·Annex·연도, `Updated` | |
| EC | — | EudraLex 표지 `Deadline for coming into operation`(가장 늦은 것) | 관보 게재일 | |
| 기타(`OTH-*`) | — | — | — | 사이트별 규칙 없음 → 일반 추출기만. 못 찾으면 `pattern_missing` |

### 10.4 `date_rules` 형식과 승인 (받은 결정 수집-R14)

```yaml
date_rules:
  approved: false            # 사람이 결과 CSV·화면을 보고 PR로 true
  approved_by: null          # 승인 PR 번호
  fields:
    - {name: effective_date, where: page, selector: "<css>", label: "Legal effective date", basis: page_field}
    - {name: effective_date, where: text, regex: "Date (?:for|of) coming into effect\\s*:?\\s*(?P<date>.+)", pick: latest, basis: text_effective}
    - {name: effective_date, where: api, field: "시행일자", format: "%Y%m%d", basis: api_field}
  history: {where: page, selector: "<css>", row: "Revision (\\d+)"}        # 2차(판 이력 화면)
  listing: {rows: {selector: "<css>", cols: {title: 1, date: 3, status: 6}, col_links: {pdf_url: 2}}}  # 2차
```

| 칸 | 값 |
| --- | --- |
| `name` | `enacted_date`·`effective_date`·`revised_date`·`published_at`·`version_label` |
| `where` | `api`·`page`([1차] 정적 HTML의 CSS 선택자, [2차] Playwright)·`text`(본문 앞·끝)·`file_name` |
| `selector` · `label` | `selector`는 [1차] 정적 HTML의 작은 부분집합(태그 · `.class` · `#id` · `[attr]` · `[attr=v]` · 자손 결합)만, 그 밖은 로더 오류(D-113 ⑥). `selector`가 고른 요소의 글에서 읽는다. `label`이 있으면 그 글자 뒤 120자(시작값 `dates.label_window_chars`) 안의 첫 날짜, 없으면 요소 글의 첫 날짜 |
| `regex` | 날짜가 든 자리는 이름 그룹 `(?P<date>…)`로 적는다(필수). 그룹 안에서 10.7절 "형식"의 날짜 꼴을 찾는다 |
| `pick` | `first`(기본)·`latest`·`earliest` — 한 규칙에 여러 개가 맞을 때 |
| `basis` | 10.2절 값 중 하나 |
| 승인 | `approved: false`인 출처는 `fields`를 실행하지 않는다. `where: api`(API 필드 매핑)와 코드에 내장된 일반 추출기는 승인 없이 늘 쓴다(10.2절, D-102) |
| 초안·승인 흐름 | Claude가 `approved: false` 초안 → 사람(동률)이 화면·결과 CSV를 보고 PR로 `approved: true`(받은 13 §7 · H-30). 실제 패턴을 지어내 `true`로 넣지 않는다(받은 P03). 에이전트는 사이트를 호출하지 않으므로 화면 확인은 사람이 WSL에서 한다 |
| 승인 뒤 | 다시 돌리면 본문이 `UNCHANGED`여도 날짜를 다시 계산한다(7.2절 `dates_sig`) |
| 승인 화면 | Q19(→ `11-web.md`). 화면은 사람이 올릴 패치 글·링크와 결정 기록까지 만들고 Git에 쓰지 않는다. 반영은 여전히 PR(D-090) |

### 10.5 안전장치와 `check_needed` 코드

| 장치 | 규칙 | 후보의 `rejected` |
| --- | --- | --- |
| 날짜를 만들지 않음 | 달력 검사, 1950-01-01 이후만(시작값 `dates.min_year`). LLM이 낸 날짜는 쓰지 않음 | `before_min_year` |
| 미래 날짜 | 수집일(KST)보다 뒤는 시행 문구(`text_effective`·`api_field` 시행일)일 때만 받음 | `future` |
| 옛 판 이력 | 같은 글의 문서 날짜보다 앞선 시행 문구는 옛 판 이력 → 버림 | `old_history` |
| 순서 모호 | `02-02-2025`·`01/08/2024`처럼 일·월 순서를 모르는 꼴은 읽지 않음 | `ambiguous_order` |
| 연·월만 | `October 2004`·`2025-01`처럼 일이 없는 날짜는 날짜 칸에 쓰지 않는다(일을 지어내지 않음). 원문 표기를 `version_label`에 남기고 다음 순위 근거로 내려간다 | `month_only` |
| 상대 표현 | "공포 후 6개월이 경과한 날"·"게재일부터 1년" 같은 문구는 계산하지 않는다 | `relative` |

| `check_needed` 코드 | 조건 | 내는 곳 |
| --- | --- | --- |
| `crawl_suspect` | 차단 패턴 일치(`suspect_block=True`). 날짜를 쓰지 않음 | 수집(P02) |
| `list_page` | `kind=list_page`. 날짜 하나로 답하지 않음(D-034) | 수집(P02) |
| `date_conflict` | 같은 칸에 순위가 같은 근거가 서로 다른 날짜를 냄. 차이가 7일 이하(시작값 `dates.conflict_days`)면 `pick` 규칙대로 고르고 코드를 내지 않는다. 넘으면 `pick` 규칙대로 고르되 코드를 낸다. 단, 같은 순위 후보가 `pick: latest`·`earliest` 규칙 하나에서만 나왔으면 여러 값이 정상이라 코드를 내지 않는다(D-113 ②) | 날짜(P03) |
| `same_date_review` | 같은 날짜 다른 해시(8.3절) | 수집(P02) |
| `pattern_missing` | 날짜 칸이 하나도 채워지지 않았고(API 필드·일반 추출기도 못 찾음) 승인된 사이트별 규칙이 없음(승인 전이거나 규칙 없는 출처) | 날짜(P03). P02 자리 함수도 이 값 |
| `collection_only` | 날짜 칸이 하나도 채워지지 않았는데 승인된 사이트별 규칙은 있음 → 날짜 근거가 수집일뿐 | 날짜(P03) |
| `unsure` | 사유 요약 검증 UNSURE | 2차 Q01 |

- 7개 코드는 `05-contracts.md`의 `check_needed` enum과 같다(빈 값 포함 8값).
- 결과 행·CSV의 `check_needed`는 **한 값**이다(D-038). 여러 코드가 나오면 우선순위 `crawl_suspect` > `list_page` > `date_conflict` > `same_date_review` > `pattern_missing` > `collection_only` > `unsure`에서 가장 앞선 것. 고르는 함수는 `rqa_common.enums.pick_check_needed(codes) -> str`(빈 목록이면 `""`). 전체 목록은 레지스트리 속성 `check_codes`(L)에 남긴다.
- 우선순위의 뜻: 행 전체를 믿을 수 없음 → 날짜 하나로 답하지 않는 행 → 날짜 값이 틀릴 수 있음 → 판 식별을 사람이 봐야 함 → 원인(패턴 없음) → 증상(수집일) → 요약만 불확실.
- `status`가 `BLOCKED`·`NOT_FOUND`·`ERROR`·`QUARANTINED`인 행은 날짜를 계산하지 않는다. `check_needed`는 차단 패턴(`crawl_suspect`)과 `kind=list_page`일 때만 채우고 나머지는 비운다 — 이 행들은 `status`와 `reason`이 사유다(D-094).

### 10.6 저장

- 판 항목(레지스트리)에 `enacted_date, effective_date, revised_date, published_at, version_label, date_basis, date_snippet, confidence, check_needed, check_codes` + 덧붙임 `repealed_date, dates_sig` 저장. `check_needed`는 문자열 한 값(S), `check_codes`는 목록(L). `date_basis`(어디서 읽었나)와 `version_basis`(무슨 날짜인가)를 둘 다 저장한다.
- 결과 행 `RES#…`에도 같은 칸(7.3절, `repealed_date`·`dates_sig` 제외). 판이 없는 행은 날짜 칸을 비운다(`05-contracts.md`).
- `version_basis` 정하기: `effective_date`가 있으면 `effective` → `published_at`·`revised_date`가 있으면 `issue` → 판 표기에서 얻은 날짜면 `label` → 없으면 `collection`(8.3절).

### 10.7 만들 단위 테스트 (`tests/unit/test_dates.py`, 예문은 구현 때 작성)

| 묶음 | 경우 |
| --- | --- |
| 근거 계층 | API 필드만 / 본문 시행 문구 + 파일 이름 날짜(본문이 이김) / 화면 칸만 / 아무것도 없음(`collection`). 6단계 각각 1개 이상 |
| 한국 문구 | "이 고시는 2024년 8월 1일부터 시행한다" / "공포한 날부터 시행한다"(API 공포일자가 있으면 그 값, 없으면 버림) / 부칙 "다만, 제n조의 개정규정은 …부터 시행"(조항별 — `07-parse-ingest-kb.md`로 넘김) / 문서 끝 부칙만 있는 글(`text_tail`) |
| 영문 문구 | `Date for coming into effect: 25 August 2023` / `Deadline for coming into operation` 여러 개 → 가장 늦은 것 / `Document issued on` |
| 안전장치 | 1949년 날짜 / 수집일 뒤 발행일 / 문서 날짜보다 앞선 시행 문구 / `02-02-2025` / `October 2004`(연·월만) / "공포 후 6개월이 경과한 날" / 차단 페이지. 후보마다 `rejected` 값 확인 |
| 형식 | `2024.8.1.` · `2024. 8. 1.` · `2024년 8월 1일` · `20240801` · `2024-08-01` · `1 Aug 2024` · `1 August 2024` · `August 1, 2024` |
| 승인 | `approved: false`이고 일반 추출기도 못 찾음 → `pattern_missing` · API 필드·일반 추출기는 승인 없이 사용(채워지면 코드 없음) · 승인된 규칙이 있는데 못 찾음 → `collection_only` |
| 코드 | `check_needed` 코드 각각 1개 이상(`unsure`는 Q01). `pick_check_needed` 우선순위 7단계 · `date_conflict` 7일 경계 |
| 계속 처리 | 날짜를 못 찾아도 다음 행을 계속 처리 |
| 재계산 | `dates_sig`가 바뀌면(규칙 승인 · `DATES_VERSION` 변경) `UNCHANGED` 행의 날짜가 다시 계산된다 · 폐지일자가 `repealed_date`로 간다 |

## 11. 결과 CSV 만들기 [1차]

근거: 받은 06 §10(받은 결정 수집-R15) · 받은 04 §5 · 받은 03 §2.1·§2.2 · 받은 13 §1 · D-038 · D-094. 구현: P03(CL-09). 칸 정의 정본은 `05-contracts.md`(18칸 · 순서 고정).

| 칸(순서) | [1차] 채우는 값 |
| --- | --- |
| 1 `site_code` · 2 `url` | 입력 행 그대로 |
| 3 `kind` | 입력·문서 행의 값(`regulation`·`list_page`·`not_a_regulation`·`version_of`) |
| 4 `version_name` | 판 표기(`version_label`) |
| 5 `enacted_date` | `enacted_date` |
| 6 `effective_date` | `effective_date`. `date_basis=collection`이면 빈 값 |
| 7 `revised_date` | `revised_date`(개정일). 없으면 빈 값 — `published_at`으로 채우지 않는다(받은 정의 그대로, D-102) |
| 8 `date_basis` · 9 `date_snippet` · 10 `confidence` | 행의 대표 근거(10.2절). `confidence`는 소수 2자리 |
| 11 `is_current` | 가리키는 판(`linked_sk`)이 `doc_status = final`이고 `valid_from ≤ 오늘(KST) < valid_to`면 `true`, 판이 없는 행은 `false`(정본 `05-contracts.md`). 적재 전에는 수집이 쓴 임시 구간(7.3절)으로 계산한다 |
| 12 `status` | `NEW`·`CHANGED`·`UNCHANGED`·`QUARANTINED`·`BLOCKED`·`NOT_FOUND`·`ERROR` |
| 13 `reason_summary` · 14 `reason_quote` | **1차는 빈 값**(2차 Q01) |
| 15 `source_url` | 실제로 읽은 주소(`final_url`). 받지 않은 행은 빈 값 |
| 16 `check_needed` | 한 값 또는 빈 값(10.5절) |
| 17 `ref_enfc` · 18 `diff_vs_ref` | **항상 빈 값**. 비공개 참조 목록은 저장소에 없다(받은 13 §1) |

| 항목 | 규칙 |
| --- | --- |
| 저장 | 값은 레지스트리 `RES#{run_id}#{site_code}`에 저장. CSV는 요청 때 만든다(새 Lambda 없음, `rqa-web-api`가 만듦 → `11-web.md`) |
| 읽기 | 한 실행의 행은 GSI2(`res_run_id`, `site_code`) Query 1번(받은 03 §2.1). 행 순서는 `site_code` 오름차순 |
| `is_current` | 저장하지 않고 CSV를 만들 때 계산(받은 03 §2.2) |
| 공통 함수 | `common/rqa_common/collect_result.py`: `rows_for_run(run_id=None, *, registry, today=None) -> list[dict]`(run_id 없으면 `RUN/LATEST`, 실행 없음 = 빈 목록) · `to_csv(rows) -> bytes` · `check_rows(rows) -> list[str]`(D-094 검사, D-113 ⑦⑧). 웹 API와 평가 스크립트가 같이 쓴다. 로컬 확인용 CLI는 `python -m rqa_common.collect_result --rows <json> --out <csv>`(픽스처 행 → CSV), 사람이 단계 S2에서 한 실행을 뽑을 때는 `--run <run_id\|latest>`(`make env` 뒤 WSL). D-094를 어긴 행이 있으면 종료 코드 1 |
| `ref_enfc` · `diff_vs_ref` 인자 | 참조 파일이 주어질 때만 채우는 선택 인자(받은 P03). 이 리포는 참조 파일이 없으므로 쓰지 않는다 |
| 행 단위 | 입력 행 1개 = CSV 행 1개. 기본은 가장 최근 실행(`RUN/LATEST`). 판이 없는 행(`list_page`·`not_a_regulation`·`BLOCKED`·`NOT_FOUND` 등)은 `version_name`과 날짜 칸이 빈 값이다(`05-contracts.md`) |
| 파일 | UTF-8 **BOM 포함**(엑셀 한글), 줄바꿈 CRLF, RFC 4180 따옴표. 결과 행이 없으면 머리 행만. 글 칸의 수식 주입 방어 등 표기 세부는 `05-contracts.md` |
| API 경로 | `GET /api/collect/results.csv`(→ `05-contracts.md` · 구현은 P07). 이 문서 범위(P03)는 함수만 제공 |

## 12. 손으로 받은 파일 절차 [1차]

근거: 받은 06 §11 · 받은 13 §6 · 받은 판단 A10 · D-029. 구현: P02(CL-08) `ingest/collect/manual_put.py`.

| 항목 | 규칙 |
| --- | --- |
| 대상 | `skip: manual_required` 행 가운데 직접 주소를 넣지 못한 것: `fetch_route`가 `manual`(OTH-CN · OTH-ASEAN) · `browser`(Q03 전) · `hub_match`·`hub_search`(Q02 전). 안 받으면 그 행은 `BLOCKED`로 남는다. 목록은 실행 요약의 "손으로 받을 행"(H-27) |
| 직접 주소가 먼저 | 문서 주소를 알면 `docs[]`에 넣는 쪽이 낫다. 다음 실행부터 자동으로 받고 변경 감지도 된다. `manual_put.py`는 넣을 때마다 한 번이다 |
| 출처 표기 | `sources.yaml`의 `attribution`·`license` → `.meta.json`. 이용 조건을 확인 못 한 사이트의 원문은 S3에만 두고 저장소·화면 캡처로 내보내지 않는다(H-28) |
| 받지 않는 것 | 로그인·CAPTCHA가 필요한 페이지(받은 결정 수집-R9) |

| # | 할 일 | 명령·규칙 |
| --- | --- | --- |
| 1 | 사람이 브라우저로 파일을 받는다 | 로그인·CAPTCHA 필요 페이지는 받지 않는다 |
| 2 | 넣기 | `python ingest/collect/manual_put.py --site-code <코드> --url <원 주소> --file <경로> [--doc-id <id> --source <SRC>] [--result-run-id collect-YYYY-MM-DD-n] [--run-id collect-YYYY-MM-DD-n] [--note "…"] [--emit-manifest]` |
| 3 | 스크립트가 하는 일 | 다운로드 Lambda와 **같은 함수**로 8.1절 검사 → 7절 해시·판정 → 10절 날짜 → 8.2절 원문·사이드카(`collector.stage = "manual"`, `trigger = "manual"`, `ai_assisted = false`, `http = null`) → 7.3절 쓰기 → 결과 행 |
| 4 | 매니페스트 | `--emit-manifest`면 NEW·CHANGED만 `manifests/{run_id}.json`으로 쓰고 경로를 출력. 같은 `--run-id`로 여러 파일을 넣고 마지막에 한 번 |
| 5 | 적재 | `rqa-ingest`를 `{"manifest_key": "manifests/<run_id>.json"}`로 시작(사람이 로컬에서). 실행 이름은 5.2절과 같은 규칙(`collect-…` → `ingest-…`)으로 CLI가 만든다(D-102) |
| 6 | 기록 | `docs/worklog.md`에 어느 주소에서 받았는지(사람 이름 없이 날짜·주소·`run_id`) |

| 인자 | 규칙 |
| --- | --- |
| `--site-code` | 필수. `doc_id`·`source`는 `sources.yaml`·입력 CSV에서 찾는다(6.1절 결합 규칙). 못 찾을 때만 `--doc-id`·`--source`를 받는다 |
| `--result-run-id` | 그 수집 실행의 결과 행(`RES#{수집 run_id}#{site_code}`)을 덮어쓴다. `BLOCKED`였던 행이 같은 CSV 한 장에서 `NEW`로 보인다. 없으면 `--run-id` 아래에 결과 행을 만든다 |
| `--run-id` | 손으로 넣는 묶음의 실행 ID. `collect-YYYY-MM-DD[-n]` 꼴이고 `trigger = manual`로 구분한다(`04-data-model.md` 7.1절 정규식 그대로, D-102). 기본은 그날 다음 빈 번호: `RUN#{run_id}`/`META`를 `attribute_not_exists`로 넣고 충돌하면 번호를 올린다. 매니페스트는 이 이름으로 쓰므로 수집 실행의 매니페스트를 덮지 않는다. `RUN/LATEST`는 바꾸지 않는다 |

- 권한: 사람이 자기 Identity Center 권한으로 실행한다(`rqa-developer` 역할은 없다). 필요한 권한 목록은 `13-infra-security-ops.md`. `sts:GetCallerIdentity`가 `allowed_accounts`(CDK context와 같은 곳에서 읽음, `13-infra-security-ops.md`)에 없으면 중단. 에이전트는 실행하지 않는다(D-102).
- 같은 함수를 쓰므로 `manual_put.py`로 넣은 파일은 다운로드 Lambda로 받은 파일과 같은 사이드카·레지스트리 모양이어야 한다(수용 기준).

## 13. 관찰 [1차]

- CloudWatch 기본 로그만. 문서당 JSON 한 줄 `{run_id, source, doc_id, site_code, stage, status, reason, file_sha, ms}`. 지표·알람·대시보드는 2차(14.6절).
- 실행마다 `summary.json`·`summary.md`(6.4절)가 사람이 보는 첫 화면이다.
- 확인 쿼리(Logs Insights): `fields source, status, reason | stats count() by source, status, reason`.
- API URL의 인증값은 로그에서 마스킹(6.2절).

## 14. 2차 [2차]

만드는 순서는 Q01 → Q02 → Q03 → Q04 → Q05, 그 뒤 Q18 · Q19다(의존은 16.1절). 이 절의 숫자는 모두 시작값이고 `config/thresholds.yaml`에 둔다. 바꾸면 값과 이유를 `docs/worklog.md`에 한 줄 남긴다. `sources.yaml`·레지스트리·S3에 더하는 칸은 덧붙임이고, 그 작업의 PR에서 `05-contracts.md` 장부에 올린다.

### 14.1 구조 변경 — 247건 전체와 일정 실행 (Q04 · CL-11 · CL-15)

근거: 받은 06 §13 · 받은 13 §8 · 받은 P10 Q04. 의존 P03 · Q02.

| 항목 | 1차 | 2차 |
| --- | --- | --- |
| `Download` 상태 | inline Map(출처 묶음) 안의 순차 Map + `Wait` | 같은 상태 이름의 Distributed Map: `ItemReader`(S3 JSON, `staging/crawl/run_id=…/targets.json`) · `ItemBatcher` · `ToleratedFailurePercentage` 20(`collect.tolerated_failure_pct`) · 동시 수 = context `map_concurrency` · `ResultWriter` → `staging/crawl/run_id=…/`. 한 출처의 문서는 한 자식 실행 안에서 한 줄로 서고 `Wait`로 간격을 지킨다(5.2절 규칙 그대로) |
| 실행 시작 | 사람이 실행 CLI로 | EventBridge Scheduler `rqa-collect-daily`: 새벽 1회(`Asia/Seoul`) · `trigger = schedule` · 실행 이름 `collect-YYYY-MM-DD`(같은 이름 거부 → 하루에 두 번 시작되지 않음) · 재시도 2회. **기본 꺼짐**. 켜는 것은 비용을 잰 뒤 사람이 한다(받은 13 §8 · H-43) |
| 범위 | 첫 실행 입력 64행 | 247건 전체의 날짜 식별·결과 CSV. 조항 적재는 판 대상(`regulation`·`version_of`)만 |
| 주기 | — | 출처 행 `cycle` + 레지스트리 `last_checked_at`으로 `rqa-collect-discover`가 거른다 |
| 건수 상한 | 무시 | `rate_limit.per_run_max`(FDA 15). 넘는 문서는 다음 실행으로 넘긴다 |
| 조건부 요청 | 없음(늘 전체를 받음) | 이전 `etag`·`last_modified`(규정은 `LATEST`, 그 밖은 `DOC`)로 `If-None-Match`·`If-Modified-Since`. 304 → `UNCHANGED`. `version_of`·`backfill` 판은 쓰지 않는다(D-103) |
| `hash_norm_version`이 바뀜 | 적기만 함(7.1절) | 이전 판의 `raw/` 원문을 새 규칙으로 다시 정규화해 비교한다. 라이브러리를 올렸다고 전부 `CHANGED`가 되지 않게(D-103) |
| 운영 알림 | — | 수집 SF의 실패·부분 실패(`counts.partial`)만 운영 SNS `rqa-ops`로. 토픽이 없으면(Q18 전) 게시를 건너뛴다. 개정 알림은 적재 SF(→ `07-parse-ingest-kb.md`) |
| 이력 | — | [3차] R03(S3 Tables `crawl_history`) |

- 주기가 안 됐거나 건수 상한을 넘어 이번에 받지 않은 문서도 결과 행은 만든다(입력 행 1개 = 결과 행 1개). 직전 실행의 값을 복사하고 `status = UNCHANGED`, `reason`은 `not_due`·`deferred`.
- 출처 묶음을 Distributed Map 항목으로 넘기는 모양(`ItemBatcher`로 출처 1개 = 배치 1개가 되는지, 60초 간격인 FDA의 자식 실행이 Standard여야 하는지)은 확인 필요다. 안 되면 항목을 출처 단위로 만들고 `ItemBatcher`를 뺀다. 어느 쪽이든 "한 호스트에 동시 요청 1, 간격은 `Wait`"는 지킨다.
- **구현(Q04, D-157)**: 항목 = 출처 1개(`ItemBatcher` 없음, 위 대안), 자식 실행은 `STANDARD`. `ItemReader`는 `rqa-collect-targets`가 `targets.json` 옆에 쓰는 출처 목록 `sources.json`(`[{source, n, run_id, targets_key}]`)을 읽는다(`targets.json`은 문서 항목 객체라 출처 단위 항목이 되지 않음). 자식 실행 = `DiscoverSource` → `SourceQueue`(1차와 같은 순차 Map + `Wait`) → `SourceResults`라서 문서 항목 목록이 최상위 상태 페이로드(256KB)를 지나지 않는다. `ResultWriter`의 접두사는 `staging/crawl/run_id={run_id}`이고, finalize가 `manifest.json`의 `SUCCEEDED` 파일에서 출처별 결과를, `FAILED` 파일에서 잃은 출처를 읽는다(그 출처의 행은 `missing_result`, `counts.partial`, 요약 경고에 출처 이름). `ToleratedFailurePercentage`는 ASL 값이고 단위 테스트가 `collect.tolerated_failure_pct`와 같은지 검사한다.
- **Scheduler 시작(Q04, D-157)**: Scheduler는 SF를 입력 `{trigger: schedule, scheduled_time: <aws.scheduler.scheduled-time>}`로 시작한다(실행 이름은 Scheduler가 정함). `Targets`가 `run_id` 없는 `schedule` 입력이면 아무것도 만들지 않고 `{handoff: {run_id: collect-YYYY-MM-DD(예정 시각의 서울 날짜), input}}`을 돌려주고, SF가 `aws-sdk:sfn:startExecution`으로 자기 자신을 그 이름으로 다시 시작한다. 같은 날 두 번째 시작은 이름이 거부되어(`Sfn.ExecutionAlreadyExistsException` → `AlreadyStarted` 성공 종료) 하루에 한 번만 돈다. 정기 실행의 입력은 `config/targets_public.csv` 전체(247행)다. Scheduler 시각 시작값은 `cron(0 3 * * ? *)` Asia/Seoul.
- **운영 알림(Q04, D-157)**: `COLLECT_FAILED`(Targets·Download·Finalize 실패 포함)는 `AlertFailed`, `counts.partial`은 `AlertPartial`이 `rqa-ops`에 게시한다. 토픽은 이름 규칙 ARN으로 가리키고, 없으면(Q18 전) 게시 실패를 Catch해 건너뛴다.
- CDK assertions로 Scheduler가 꺼진 상태(`DISABLED`)로 합성되는지 검사한다(`infra/cdk/tests/test_cdk_ingest.py`, 모든 프로필).
- 증거: 247행 결과 CSV · 기관별 추출률 · `check_needed` 분포 · 걸린 시간 · 1회 실행 비용을 `docs/worklog.md`에(사람, H-43).

### 14.2 가짜 개정·차단 대응 전부와 허브 매칭 (Q02 · CL-12)

근거: 받은 06 §8·§15(받은 결정 수집-R10) · 받은 P10 Q02 · 받은 판단 A11 · D-072 · D-073. 의존 P02. 규칙을 하나씩 넣고 규칙마다 단위 테스트를 둔다.

| 상황 | 규칙 | 결과 |
| --- | --- | --- |
| 차단·점검 페이지 | `block_patterns`(1차)에 더해, 이전 본문이 2,000자 이상(`collect.shrink_prev_min_chars`)인데 새 본문이 그 20% 미만(`collect.shrink_ratio`)이면 새 판을 만들지 않는다. 형식이 바뀐 첫 실행만 `content_verified` 예외(받은 06 §15) | `BLOCKED`(`shrink`) + `crawl_suspect`. 재시도·새 판 없음 |
| 목록·허브에서 하루 빠졌다 돌아옴 | `LATEST`와 해시가 다르면 같은 `PK`의 과거 판 중 같은 `content_hash`를 먼저 찾는다(`Query begins_with(SK, 'VER#')`, 받은 03 §2.3). 있으면 새 판을 만들지 않고 `LATEST`를 그 판으로 되돌린다 | `UNCHANGED`(`reverted`), 알림 없음 |
| 판 날짜·표기는 같고 본문만 바뀜 | `same_label_policy`(아래 표, D-072) | 아래 표 |
| 공식판 ≠ 현행본(eCFR 연간판) | 현행 시행일이 더 늦으면 검토 항목으로(실행 묶음에 CFR 문서가 있을 때만) | 검토 |
| 해시 흔들림 | `hash.mode: rows`(표 화면: 행을 정렬한 텍스트로 해시). `wait_for`가 필요한 화면은 Q03. PDF는 `file_sha`가 달라도 정규화 텍스트가 같으면 `UNCHANGED`(1차와 같음) | — |
| 같은 호스트 연속 실패 | 한 실행에서 같은 호스트가 연속 2회(`collect.host_fail_streak`) 실패하면(차단 페이지·429·연결 실패. 403은 세지 않음) 그 실행의 남은 요청을 생략하고 기록한다. 호스트 상태는 레지스트리 `PK=HOST#{host}`, `SK=STATE`(→ `04-data-model.md`). 본문이 200자 미만(`collect.browser_retry_min_chars`)일 때 브라우저로 다시 받는 것은 Q03(14.3절, 구현됨) | `BLOCKED`(`host_skipped`) |
| robots 예외 | 기본은 따른다. 다른 길이 없을 때만 문서 행 `robots_override: true` + `reason`을 PR로(판단은 사람, H-28). `scripts/check-policy.sh`의 검사를 "Q02 전 금지"에서 "`reason` 없는 예외 금지"로 바꾼다. 예외 건수를 실행 요약·결과에 남긴다 | — |
| 허브·검색 매칭 | 아래 "허브 매칭" | 자동 수집 또는 `BLOCKED`(`hub_mapping_missing`) |
| 첨부 | 첨부 키 `{doc_id}#{기관 파일 ID}` → 레지스트리 `SK=ATT#{기관 파일 ID}`. 받은 첨부는 다시 받지 않는다 | — |
| 파일 크기 급감 | 이전 판의 `size.drop_ratio`(0.5) 미만이면 실행 요약에 경고만(판정은 본문 길이 규칙) | 경고 |
| 폐지 | 목록에서 3회 연속(`collect.withdrawn_missing_runs`) 사라지면 `WITHDRAWN` 후보 → 검토 항목. 확정은 사람. 확정되면 `DOC`·`LATEST`의 `doc_status = withdrawn`, 판은 `final` 그대로 `valid_to` = 폐지일(D-099) | 검토 |
| 출처별 | 법령: 판 주소(`admRulSeq`)가 아닌 현행 주소(`admRulId`), `[별표 N]`만 받고 `[별지 서식]` 제외 · 식약처 게시판: 같은 문서가 법령 API에 있으면 API 먼저, 첨부 중 "이전 이력" 제외 · FDA: "내보내기" 버튼 화면을 피하고 JS가 필요한 화면은 Q03 · EMA: 판 날짜는 서버 `Last-Modified` · WHO: `/sorry` 패턴, IRIS는 REST 또는 Q03 | — |

| `same_label_policy` | 동작 | 결과 행 |
| --- | --- | --- |
| `auto_r2`(Q02 기본, 코드 기본) | 1차와 같다. `.rN` 판을 자동으로 만든다(8.3절) | `NEW`·`CHANGED` + `check_needed = same_date_review` |
| `review` | 새 판을 만들지 않는다. 새 본문을 `review/same_label/run_id={run_id}/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json`에 보관하고(D-073, 결정 뒤 90일 삭제) 검토 항목 `same_label_changed`를 낸다. 승인되면 `.rN` 판 | `UNCHANGED`(`same_label_held`) + `check_needed = same_date_review` |

- Q02는 두 방식을 모두 구현하고 분기 테스트를 둔다. 값은 `sources.yaml` `defaults.same_label_policy`(출처 행에서 덮어쓸 수 있음, Q02 덧붙임)이고 Q02 기본은 `auto_r2`였고, 검토함(WB-12)이 생긴 Q15에서 `config/sources.yaml` `defaults`를 `review`로 바꿨다(D-072 · D-169 ⑫). 코드의 값 없음 기본은 `auto_r2` 그대로다.
- `review`에서 같은 본문이 다음 실행에 다시 오면 다시 보관하지 않는다(`DOC` 항목에 `pending_review{file_sha, content_hash, s3_key, run_id}` 덧붙임).
- 수집 Lambda는 Aurora에 쓰지 않는다. 수집 쪽 검토 항목(`same_label_changed` · `hub_mapping_missing` · eCFR 현행본 · 폐지 후보)은 `review.item` 줄 형식(→ `04-data-model.md`)으로 `staging/crawl/run_id={run_id}/review.jsonl`에 쓰고 실행 요약에 목록으로 낸다. `review.item`에 싣는 것은 Q15에서 이었다: 다음 적재(`glue/load.py`)가 `staging/crawl/` 아래 `review.jsonl`을 모두 읽어 멱등으로 넣는다(`run_id`는 수집 실행, 깨진 줄은 요약 `collect_review_bad`, D-170). `staging/` 수명 7일 안에 적재가 돌지 않으면 줄이 사라진다(H-190).
- 승인 반영은 사람이 보관된 파일을 `manual_put.py`로 넣는 것이다(같은 함수 → `.rN` 판 → 매니페스트 → 적재. 사람이 넣는 것이 승인이므로 정책과 상관없이 `.rN`을 붙인다). 검토함 버튼으로 바로 실행하는 것은 [3차] R19.

허브 매칭(1차에 `skip: manual_required`였던 `hub_match`·`hub_search` 행):

| 항목 | 규칙 |
| --- | --- |
| 먼저 | 사람이 넣은 직접 주소(`docs[].url`)가 있으면 그것을 쓴다(D-029). 허브 매칭은 직접 주소가 없는 행만 |
| 허브 화면 | 실행당 주소마다 1번 읽는다(ICH는 34행이 주소 3개를 함께 쓴다). `raw/`에 저장하지 않는다(실행 사본 `staging/crawl/run_id={run_id}/hub/{sha256(url) 16자}.html`). robots·간격·도메인 검사는 1차와 같다 |
| 문서 찾기 | 문서 코드(예 `Q2(R2)`) 또는 제목으로 링크를 고른다. 1건이면 그 주소를 `http` 경로로 받는다(6.3절 5b·5c 검사 포함). 0건·2건 이상이면 받지 않고 `BLOCKED`(`hub_mapping_missing`) + 검토 항목 — 주소를 지어내지 않는다 |
| `hub_search`(식약처 게시판) | 검색 결과 → 글 1건 → 첨부. 첨부는 `match.attach_pattern`으로 고른다. 화면이 서버 렌더링이 아니면 Q03으로 넘긴다 |
| 새 문서 | 허브에 있는데 `docs[]`·입력에 없는 문서는 실행 요약에 후보로만 낸다(자동 반영 없음). 옛 문서를 대체하는 새 문서(변경 골든 C01)는 사람이 문서 행 `replaces`(list[`doc_id`])로 PR — 칸은 `contracts/sources.schema.json`의 선택 칸이고(스키마에는 Q10이 넣음, sources 1.2, D-153 ②, D-045, `05-contracts.md` 10.2절), `REPLACES` 간선은 Q10(→ `08-graph.md`) |
| `hub` 칸 | 출처 행 `hub{code_pattern, file_id_pattern}`(Q02, `sources.schema.json` 1.1, D-122). `code_pattern`은 입력 제목에서 문서 코드를 찾는 규칙(그룹 `code`), 허브 링크 글·주소에서 단어 경계로 고른다. 코드가 없으면 접은 제목이 같은 링크. `file_id_pattern`은 첨부 주소의 기관 파일 ID(그룹 `id`) → `ATT#{id}`. 값은 화면을 본 사람이 PR로(H-29 · H-98). `hub` 칸이 없는 출처의 허브 행은 1차처럼 `manual_required` |

- 증거: 규칙별 단위 테스트 · 같은 픽스처로 두 번 실행해 가짜 새 판 0 · `same_label_policy` 두 값의 분기 테스트(받은 P10 Q02). 허브 매칭으로 자동이 된 행 수는 사람이 다시 실행해 `docs/worklog.md`에 적는다.
- Q02 구현 범위(D-122): 급감 · 되돌림 · `same_label_policy` · 해시 `rows` · 호스트 상태 · `robots_override`(코드·스키마) · 허브 매칭·첨부 · 크기 급감 경고 · `review.jsonl`. 급감 비교값은 VER·`LATEST`의 `text_chars`·`fmt`·`bytes`(Q02부터 씀, 그 전 항목은 규칙 밖), 결과 `reason` 덧붙임 `shrink`·`reverted`·`same_label_held`·`host_skipped`·`hub_mapping_missing`·`known_attachment`(받은 첨부라 받지 않음). 아직 없는 것: eCFR 현행본 검토 · 폐지 후보(`collect.withdrawn_missing_runs`) · 출처별 규칙 행 · 허브의 "새 문서 후보" 목록 · `scripts/check-policy.sh`의 "`reason` 없는 예외 금지" 완화(안전 검사라 사람, H-100).

### 14.3 브라우저 수집 (Q03 · CL-13)

근거: 받은 06 §14 · 받은 P10 Q03. 의존 P02.

| 항목 | 규칙 |
| --- | --- |
| Playwright Lambda | 컨테이너 Lambda `rqa-collect-browser`(ARM64, Chromium + 한글 폰트 — FDA headless 크래시 대응). 실행 역할은 `rqa-collect-lambda` 그대로. 메모리 2GB, 실패하면 4GB(CDK context) |
| 언제 | `fetch_route = browser` 또는 문서 행 `fetch.browser: true`인 항목만. 1차의 `skip: manual_required`가 이 분기로 바뀐다. `fetch_route = manual` 행은 그대로 사람이 넣는다 |
| 나눠 맡기 | 브라우저 Lambda는 렌더링한 화면 HTML과 본체 링크만 돌려준다(S3·레지스트리 쓰기 없음). 본체가 파일이면 `rqa-collect-download`가 받고, 화면이 본체면 렌더링한 HTML을 본체로 쓴다. 검사·해시·판정·기록은 1차와 같은 함수다 |
| `fetch.*` · `match.*` | `fetch.wait_for`가 뜬 뒤 읽기 · `fetch.main_link`로 본체 링크 · `match.link_pattern`·`match.attach_pattern`으로 첨부 고르기(EMA "View") · `fetch.version`으로 판 표기 · `date_rules`의 `where: page`·`history`·`listing`을 렌더링한 화면에서 |
| 예절 | 브라우저가 여는 주소도 `allowed_domains`·robots·간격 검사를 거친다. 로그인·CAPTCHA는 받지 않는다 |
| 새 URL | 목록 탐색에서 나온 새 주소는 `sources.yaml` PR 후보로만(자동 반영 없음) |
| 사이드카 | `collector.stage = "playwright"` |
| 증거 | 핸들러 단위 테스트(가짜 브라우저 포트) · `make synth`에 컨테이너 함수 · 브라우저 필요 기관 1건씩 자동 수집(사람, H-42) |

- Q03 구현 값(D-139):

| 항목 | 값 |
| --- | --- |
| 코드 | `ingest/collect/browser/render.py`(포트·본체 링크·판 표기·상태 묶음, 순수) · `browser/chromium.py`(Playwright 어댑터) · `handlers/browser.py`(Lambda) · `pipeline.fetch_browser`(다운로드 쪽) |
| 이미지 | `ingest/collect/browser/Dockerfile`: `mcr.microsoft.com/playwright/python:v1.65.3-noble-arm64`(digest 고정, Chromium 포함) + `fonts-noto-cjk`·`fonts-nanum` + 그룹 `browser`(`playwright==1.65.3` — 이미지 버전과 같아야 함 · `awslambdaric`). Lambda 베이스 이미지가 아니므로 런타임 클라이언트로 띄운다 |
| CDK | feature `playwright`(phase 2 켜짐): `DockerImageFunction` arm64, 역할 `rqa-collect-lambda`, 제한 시간 120초, `/tmp` 1,024MB, 메모리 context `browser_memory_mb`(2048 · 3008 · 4096, 기본 2048). 환경 변수는 `RQA_ENV`·`RQA_LOG_LEVEL`·`RQA_COLLECTOR_CONTACT`만(S3·레지스트리 이름 없음). 수집 Lambda에 `RQA_COLLECT_BROWSER=on`. 꺼지면 ASL에서 브라우저 상태 3개를 잘라 1차 동작 |
| SF | `Spacing` → `NeedsBrowser`(`fetch_route = browser`이고 skip 없음) → `RenderPage`(`$.rendered`, 실패는 Catch → `$.rendered_error`) → `DownloadDocument` → `NeedsRender`(`render_again`이고 아직 렌더링 안 함 → `RenderPage`) → `NeedsReason` |
| 렌더 | 주 프레임이 `allowed_domains` 밖으로 가면 막고 `domain`(→ `QUARANTINED`). 하위 프레임 밖 주소는 조용히 막음, 이미지·미디어는 받지 않음, 다운로드·서비스 워커 끔. `wait_for`는 `attached`, 없으면 network idle(최대 `collect.browser_idle_timeout_s`) 뒤 읽기 |
| 상태 크기 | 렌더한 HTML은 UTF-8 → gzip → base64로 `$.rendered.html_gz`(상한 `collect.browser_max_payload_bytes` 200,000 — SF 256KiB). 넘거나 HTML이 `collect.browser_max_html_bytes`를 넘으면 `ERROR`(`browser_page_too_large`). `<meta charset>`는 utf-8로 바꾼다(DOM을 UTF-8로 내므로) |
| 본체 링크 | 규칙 하나만: `fetch.main_link`(글자) → 없으면 `match.link_pattern` → 없으면 `match.attach_pattern`. 정한 규칙이 못 찾으면 `NOT_FOUND`(`link_not_found`) — 다음 규칙으로 넘어가지 않는다. 링크는 다운로드가 허용 도메인·robots·`wait_s` 뒤 HTTP로 받고 렌더 화면은 `page`로 `raw/`에 둔다. 규칙이 없으면 화면이 본체(5c `link_rule_missing` 그대로) |
| 날짜·판 표기 | `date_rules`의 `where: page`는 렌더 화면에(화면이 본체일 때도). `fetch.version` 글자는 `version_label`(라벨만, 날짜 아님) |
| 짧은 HTML | http 행에서 받은 HTML 본문 글자가 `collect.browser_retry_min_chars`(200) 미만이면 기록 없이 `render_again`으로 돌려 브라우저로 한 번 다시 받는다(결과 `rendered_again`, `fetch_route`는 `http` 그대로) |
| 실행 요약 | `browser{rows, auto, ok, rendered_again}`. 자동으로 받은 browser 행(`browser_auto`)은 자동화율 분모에 들어간다 |
| 아직 없는 것 | 목록 탐색(6.2절 "Playwright 목록 탐색" — 새 URL 후보 목록) · 로그인·CAPTCHA 자동 판별(`block_patterns`로만 막음) · browser 행의 사이트 값(`wait_for`·`main_link`·`link_pattern`·`version`·`allowed_domains`, H-130) |

### 14.4 Harness 수집 에이전트 (Q05 · CL-14)

근거: 받은 06 §14(받은 결정 수집-R11) · 받은 13 §4 · 받은 판단 C8 · 받은 P10 Q05. 의존 Q03.

| 항목 | 규칙 |
| --- | --- |
| 조건 | CDK로 한 번 배포해 보고 되면 넣는다. 안 되면 기능을 끄고 뺀다(받은 판단 C8 · H-42). 빼도 규칙 수집 경로는 그대로 돈다 |
| 리소스 | Harness `rqa_collect_harness`(서비스 이름 제약으로 밑줄, D-160. 리소스는 `RqaAgent`, 역할 `rqa-collect-runtime`, 제한 시간 15분 이하 → `13-infra-security-ops.md`) |
| 보완 순서 | 1 HTTP 직접 → 2 Playwright → 3 Harness 수집 에이전트 + Browser가 URL·날짜·선택자 **후보만** JSON으로 반환(쓰기 권한 0) → 4 `rqa-collect-download`가 허용 도메인·형식 검사 뒤 다시 받는다 → 5 그래도 실패하면 `ERROR`(`ai_assist_failed`), 로그인·CAPTCHA면 `BLOCKED` + 운영 알림 |
| 호출 | SF `arn:aws:states:::bedrockagentcore:invokeHarness`(Request Response만, Task 최대 15분, 반환은 마지막 답 텍스트 — 받은 06 기준, 확인 필요). 지시문에 "JSON 한 덩어리로 답"을 고정한다. SF 역할에 InvokeHarness + InvokeAgentRuntime |
| 날짜 | Harness가 낸 날짜는 후보일 뿐이다. 날짜 칸은 다시 받은 원문에서 10절 모듈이 정한다 |
| 신뢰 | 수집 페이지는 신뢰 불가 입력이다. 페이지 안 지시문을 따르지 않고 허용 도메인만 연다 |
| 표시 | `ai_assisted = true` · `collector.stage = "harness"`. 손으로 넣은 파일(`manual`)과 구분해 보인다 |
| 구현(D-160) | 보완 대상: 규칙 경로가 `link_not_found`·`link_rule_missing`·`http_404`·`http_410`·`browser_error`·`browser_wait_timeout`로 끝난 판 문서(http·browser 행), 한 번만. 다운로드가 기록 없이 `assist{status,reason,prompt}`를 돌려주면 `Download` 자식 실행(Q04 Distributed Map `ItemProcessor` → `SourceQueue`) 안에서 `NeedsAssist` → `AskHarness`(결과 `$.harness`, 실패 `$.harness_error`) → 다시 `DownloadDocument`. 답 JSON `status·url·page_url·date·selector`(답 4000자 · 주소 2048자 상한, `collect.harness_*`). 지시문 `ingest/collect/prompts/harness.md`(`harness@1`). 모델은 `config/models.yaml` `harness`, 도구는 관리형 Browser 하나(`allowedTools: ["@browser"]`), CDK context `harness_timeout_seconds`(600, ≤900)·`harness_max_iterations`(30). feature `harness`가 꺼지면 두 상태·환경 변수 `RQA_COLLECT_HARNESS`·InvokeHarness 권한이 없다. 실행 요약 `harness{tried,ok,failed,blocked,rows}`·"AI 보완" 절 |
| 증거 | 분기 단위 테스트 · `make synth` 통과 · 배포 시험 결과(포함·제외)를 `docs/worklog.md`에(H-170) |

### 14.5 사유 요약 (Q01 · CL-17)

근거: 받은 06 §16(받은 결정 수집-R15) · 받은 P10 Q01 · 받은 판단 B15. 의존 P03. 날짜는 코드가 정하고 요약만 LLM이 쓴다.

| 단계 | 규칙 |
| --- | --- |
| 재료 | 기관이 쓴 개정 이유(법령 API 제·개정 이유, EMA Document history 설명, FDA 표지 개정 메모). 수집 시점에 있는 것만 쓴다(조항 비교 `meta.clause_change`는 그 뒤 적재에서 생기므로 쓰지 않는다). 재료가 없으면 빈 값으로 둔다. 구현: 본문의 첫 사유 제목(제·개정이유 · 개정사유 · reasons for revision · summary of changes · document/revision/change history)부터 `reason.material_max_chars`(4000)자, 제목이 없으면 호출하지 않음(D-121) |
| 생성 | 모델은 SSM `/rqa/models/reason`(값의 정본은 `config/models.yaml`, 배포 때 SSM을 만든다 — D-100). 1~2줄 `reason_summary` + `reason_quote`. 출력은 JSON `{summary, quote}` |
| 인용 대조 | `reason_quote`가 원문에 글자 그대로 없으면 버리고 한 번만 다시 요청한다. 8자 미만(`reason.quote_min_chars`) 인용은 거부. 요약이 비었거나 `reason.summary_max_chars`(300)를 넘거나 재료에 없는 숫자열이 있어도 같은 처리(D-121) |
| 검증 | 다른 호출에 원문 구절 + 요약만 준다 → `CORRECT`·`WRONG`·`UNSURE`. `WRONG`은 요약·인용을 버린다. `UNSURE`는 싣고 `check_needed`에 `unsure`를 더한다. 판 항목 `reason_verdict`에 남긴다. 세 값 밖의 답은 `UNSURE`(D-121) |
| 신구조문 대비표 | 현행 본문이 아니라 변경 정보로만 쓴다(받은 결정 적재-R18) |
| 실행 위치 | 수집 SF `rqa-collect`의 날짜 단계 뒤(`Download` 안쪽 Map에서 `rqa-collect-download` 다음, `NEW`·`CHANGED` 판만 Choice `NeedsReason`로 거름)에 도는 Lambda 한 단계 `rqa-collect-reason`(1024MB·120초, 역할 `rqa-collect-reason`, D-121). Lambda 실패는 Catch로 다운로드 결과를 그대로 넘기고 모델 오류는 빈 칸으로 둔다(행을 막지 않음). 레지스트리 판 항목과 결과 행 13·14칸에만 쓴다(Aurora·`kg.judgement`에 쓰지 않음, D-102). 적재 SF에는 없다 |
| 프롬프트 | `ingest/collect/prompts/reason.md`(역할 · 입력 · 규칙 · 출력 JSON · 금지: 날짜를 만들기)와 검증용 `reason_verify.md`. 정본은 Git, 판은 `versions.lock`(sha256, 파일만 바뀌면 로드 거부, D-121) |
| 증거 | 인용 대조·검증 분기 단위 테스트(가짜 모델) · 사람이 잰 인용 대조 통과율(시작값 0.7 이상, `reason.quote_pass_min`)을 `docs/worklog.md`에(H-96). 실행 요약 `reason`·"사유 요약 (Q01)" 절이 통과율을 내고 기준 미만이면 경고 |

- 결과 CSV의 칸 수·순서·이름은 그대로다(13·14칸 값만 채움).

### 14.6 관찰·알람과 패턴 승인 화면 (Q18 · CL-16 · Q19)

근거: 받은 06 §17(받은 결정 수집-R9) · 받은 P10 Q18·Q19.

| 알람(수집) | 조건(시작값) | 키 | 만드는 때 |
| --- | --- | --- | --- |
| SF 실패 | 수집 SF 실행 실패(기본 지표) | — | Q18 |
| Lambda 오류 | 수집 Lambda `Errors` ≥ 1(기본 지표) | `ops.alarm.collect_failed` | Q18 |
| 신선도 | `freshness_hours > 48` | `ops.alarm.freshness_hours` | Scheduler를 켤 때(H-43) |
| 탐색 급감 | 지난 실행보다 50% 넘게 감소 | `ops.alarm.collect_discovered_drop` | Scheduler를 켤 때(H-43) |
| 기대 건수 | 탐색 수 < 실행 입력 행 수(`expected_count`) | — | Scheduler를 켤 때(H-43) |
| AI 보완 반복 | 같은 출처 3회 연속 | `ops.alarm.collect_ai_repeat` | Scheduler를 켤 때(H-43) |

- 2차 알람은 Lambda `Errors`·SF 실패·Budgets만 만든다(Budgets는 `13-infra-security-ops.md`). 신선도·탐색 수·AI 보완 연속은 정기 실행이 있어야 뜻이 있으므로 Scheduler를 켜는 PR에서 만든다(D-103).

- 지표(EMF, 네임스페이스 `RQA`, 차원 `source`): `discovered, new, changed, unchanged, failed, quarantined, blocked, ai_assisted, download_ms, bytes, freshness_hours`. 내는 곳은 `rqa-collect-finalize`. Q18은 결과 행으로 셀 수 있는 앞 8개를 낸다(`failed` = ERROR + NOT_FOUND, `ingest/collect/metrics.py`). `download_ms`·`bytes`·`freshness_hours`는 Scheduler를 켜는 PR에서 알람과 함께(D-155). 알람·대시보드는 `RqaObservability`(→ `13-infra-security-ops.md` 8.2절), 알람은 운영 SNS `rqa-ops`로 간다.
- 알람 1회 발생 시험(SF 실패 또는 Lambda 오류)이 Q18의 증거다(사람, H-50).
- 패턴 승인 화면(Q19, 의존 Q15)은 `11-web.md`. 화면은 `date_rules` 초안·승인 상태·추출률을 보여 주고, 승인하면 사람이 올릴 패치 글·링크와 결정 기록을 만든다. 웹은 Git에 쓰지 않고 반영은 PR이다(D-090 · H-46).

## 15. 3차 (이름·증거만) [3차]

근거: 받은 06 3차 절 · 받은 14 §1. 3차는 받은 설계에 이름과 증거만 있다. 설계는 그 작업의 계획 단계(`AGENTS.md` 6절 ①)에서 한다(받은 13 §1 · D-106). 순서는 `14-delivery-plan.md`.

| 작업 | 이름 | 증거(받은 14) | 의존 |
| --- | --- | --- | --- |
| R01 | 후보 탐색 단계: `sources.yaml` `discovery` 칸 · `meta.source_candidate` · `topics.yaml` 관련도. 웹 검색은 AgentCore Web Search(X05) 또는 출처별 목록 화면. Q05가 빠졌으면 목록 화면 경로만 | 후보 10건 이상이 검토함에 뜨고, 승인한 후보가 `sources.yaml` 패치로 나간다(자동 반영 없음) | Q05 · Q15 |
| R04 | 막힌 호스트 시간 간격 재시도: 6 → 12 → 24 → 48 → 72시간, 1건씩 | 호스트 상태 표(`HOST#{host}`)에 재시도 시각, 시험 입력으로 단계별 동작 | Q02 · Q04 |
| R05 | 개정 중요도: `clause_change`를 규칙 + LLM으로 높음·보통·낮음 분류 → 알림·영향 화면 | 판정 근거(인용) 첨부 · 표본 20건 사람 대조 정밀도 기록(H-45) | Q08 · Q09 |

- R02(A2A) · R03(S3 Tables `crawl_history`) · R19(검토함 버튼으로 실행)는 이름만 가리킨다(→ `14-delivery-plan.md`).

## 16. 구현 순서와 골든셋

### 16.1 구현 조각 → 작업

근거: 받은 06 "1차·2차 구현 순서" · 받은 P02 · 받은 P03 · 받은 P10. 조각 번호는 받은 06의 PR 번호를 그대로 잇는다. 브랜치는 `feat/p02-collect` · `feat/p03-dates-csv` 등(`14-delivery-plan.md`), PR 대상은 `develop`.

| 조각 | 만드는 것 | 의존 | 작업 |
| --- | --- | --- | --- |
| CL-01 | `config/sources.yaml` 골격(출처 15행 + 문서 행 2개) + `contracts/sources.schema.json` + 로더 `ingest/collect/config.py` + `scripts/check-policy.sh` 정책 검사 + 테스트 | `05-contracts.md` | P02 |
| CL-02 | `eval/sample_s1.py` + `config/s1_must.csv` + `eval/golden_docs.py` → `config/golden_docs.csv` + 표본 대조 테스트 | CL-01 | P02 |
| CL-03 | `common/rqa_common/dates.py`(설명 CLI 포함) + `tests/unit/test_dates.py` + `config/thresholds.yaml`의 `dates.*` | CL-01 | P03 |
| CL-04 | 파일 검사·해시·판정 순수 함수 `ingest/collect/core.py`(AWS 없이) + `rqa_common.enums.pick_check_needed()` + 날짜 자리 함수 + 변경 골든 픽스처 테스트 | CL-01 | P02 |
| CL-05 | 레지스트리·S3 기록 `ingest/collect/store.py`(읽기 → 판정 → 트랜잭션, `version_ord`) + `contracts/raw_meta.schema.json` + moto 테스트 | CL-04 | P02 |
| CL-06 | Lambda 4개 핸들러 `ingest/collect/handlers/*.py`(robots · 링크 한 단계 · 실행 요약 `summary.{json,md}`) | CL-04 · CL-05 | P02 |
| CL-07 | `rqa-collect` ASL `ingest/sfn/collect.asl.json` + `RqaIngest` 수집 부분 + 실행 CLI `ingest/collect/cli.py` | CL-06 | P02 |
| CL-08 | `ingest/collect/manual_put.py` + `tests/live/` 수동 스크립트 | CL-04 · CL-05 | P02 |
| CL-09 | `common/rqa_common/collect_result.py` + CSV 테스트 | CL-03 · CL-05 | P03 |
| CL-10 | 첫 실행(64행)과 결과 정리(`docs/worklog.md`): 머지한 작업의 단계(P02 → S1, P03 → S2)를 다음 배포일에 확인, P09 전체 재확인(D-037 · D-102) | CL-01~CL-09 | 사람(WSL) · P09 |
| CL-11 | `Download` 상태를 Distributed Map + `ResultWriter`로, 247건 · 조건부 요청 · `hash_norm_version` 재정규화(14.1절) | P03 · Q02 | Q04 |
| CL-12 | 가짜 개정·차단 규칙을 하나씩(차단 급감 → 해시 되돌림 → `same_label_policy` → 호스트 상태 → `robots_override` → 허브 매칭·첨부) + 규칙별 단위 테스트(14.2절) | P02 | Q02 |
| CL-13 | Playwright Lambda 컨테이너 `rqa-collect-browser` + `fetch.*`·`match.*` 칸(14.3절) | P02 | Q03 |
| CL-14 | Harness 수집 에이전트 + SF `invokeHarness` 분기(14.4절) | Q03 | Q05 |
| CL-15 | Scheduler `rqa-collect-daily` + `cycle` 거름 + 운영 알림(14.1절) | P03 · Q02 | Q04 |
| CL-16 | 수집 EMF 지표 · SF 실패·Lambda 오류 알람(14.6절) | P05 · P06 | Q18 |
| CL-17 | 사유 요약 + 인용 대조 + 검증 호출(14.5절) | P03 | Q01 |

- 패턴 승인 화면(Q19)은 조각 WB-14다(→ `11-web.md`).
- 작업마다 "하지 않을 것"과 "다음에 넘길 것"은 `14-delivery-plan.md`의 카드가 정본이다. `date_rules`의 실제 패턴을 지어내 `approved: true`로 넣지 않는다(받은 P03).

### 16.2 골든셋과의 관계

근거: 받은 골든셋 v0.1 설명서 §2.2·§2.3·§4 · 받은 13 §7 · D-031 · D-036. 채점·형식은 `12-eval.md`.

| 받은 골든셋 파일 | 건수 | 이 문서와의 관계 |
| --- | --- | --- |
| `dates_gold_v0.1.csv` | 19 | 날짜 식별 평가의 정답(P08). 판·상태·날짜가 같고 `basis`가 같은 자리면 일치. 수집일까지 내려간 행은 일치로 세지 않는다. 2건(`PUB-LAW-015` · `PUB-MFDS-012`)은 `verified = draft`이고 사람이 채운다(H-36) |
| `changes_gold_v0.1.csv` | 6 | 변경 감지 정답. 평가 스크립트 없이 단위 테스트 픽스처(직접 쓴 짧은 글)로 재현한다(D-036) |
| `sample_list_v0.1.csv` | 41 | `in_golden = Y` 24행이 `config/golden_docs.csv`가 된다(2.1절). 골든 정답 문서는 수집 입력 집합 안에 있다(D-031) |

| 변경 골든 | 받은 기대 판정 | 수집 판정 | 재현하는 곳 |
| --- | --- | --- | --- |
| C01 ICH Q1A~Q1E·Q5C(6건) | `NEW_VERSION(대체)` | 통합판 새 문서를 허브에서 찾아 후보로 내고, 대체는 문서 행 `replaces`로 잇는다(14.2절) | Q02 |
| C02 FDA BIMO | `NEW_VERSION` | 본문이 바뀜 → `CHANGED`, 새 판 1개 | P02 |
| C03 약사법 시행규칙 · C04 약사법 | `NEW_VERSION` | 본문이 바뀜 → `CHANGED`, 새 판 1개 | P02 |
| C05 EMA 백신 임상 평가 | `META_UPDATED` | 본문은 같고 딸린 정보만 바뀜 → `UNCHANGED`, 새 판 없음 | P02 |
| C06 EMA 어쥬번트 | `UNCHANGED` | `Last updated` 문구만 바뀜 → `UNCHANGED`(`strip_patterns` · 7.1절). 새 판으로 잡으면 오답 | P02 |

- 골든셋 정답은 사람이 원문으로 확인한 값이다. 일치율 같은 수치는 검수가 끝난 골든셋으로만 낸다(받은 13 §7). 그 전의 P08은 형식·스크립트까지다.
- 날짜 골든셋은 받은 v0.1 파일 기준 19건이다. 요구(20건)에 모자란 1건은 사람이 더한다(H-36, → `12-eval.md`).
- 날짜·변경 정답은 2026-12-04 기준이다. 법령은 수시로 바뀌므로 평가 전에 다시 확인한다(받은 골든셋 §5).

## 17. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-016 | 입력 목록 | 공개용 `config/targets_public.csv` 247행만 저장소에 둔다 | 2.1 |
| D-022 | 받은 04 목록 밖 스키마 | `contracts/sources.schema.json` · `contracts/raw_meta.schema.json`(P02, MINOR 덧붙임) | 3.1 · 8.2 · 16.1 |
| D-027 | `schema_version` | 패턴 `^1\.[0-9]+$` | 3.1 |
| D-028 | User-Agent | 틀 `rqa-collector/{version} (+{contact})`. 연락처는 context `collector_contact` → 환경 변수로만. 비면 이름·버전만 + 경고 | 3.2 · 3.4 · 9.1 |
| D-029 | 허브·브라우저·수동 행 | 1차는 `skip: manual_required` → `BLOCKED`. `docs[]`에 직접 주소가 있으면 `http`로 수집. 허브 매칭 Q02, 브라우저 Q03 | 0 · 2.2 · 3.3 · 6.1 · 12 · 14.2 |
| D-030 | `source`와 발행 기관 | `source`는 수집 목록 값 그대로. 문서 행 선택 칸 `issuer`(기본 = `source`) | 2.1 · 3.3 |
| D-031 | 첫 실행 입력 | `s1_sample`(50, 그대로) ∪ `golden_docs`(24) = 64행 | 2.1 · 4.1 · 4.4 · 16.2 |
| D-032 | `fetch` 이름 | 계약 이름은 그대로, 설명·코드에서 입력 값은 `fetch_route` | 0 · 2.1 · 2.2 |
| D-033 | `sample_s1.py` | `--input`(별칭 `--in`) · `--must config/s1_must.csv` · `--swap` · `--per-site`. `s1_sample.csv`를 바이트까지 재현하는 알고리즘 | 2.1 · 4.2 |
| D-034 | `kind` | 입력·`docs[]` 값 그대로(응답으로 다시 분류하지 않음). `list_page`면 `check_needed = list_page` | 2.1 · 6.1 · 10.5 |
| D-035 | `LATEST`·`version_ord`·`date_snippet` | `version_ord` = 날짜 8자리 × 1000 + rN · `LATEST` 속성 · `date_snippet` 300자 | 7.3 · 10.1 |
| D-036 | 변경 골든 | 평가 스크립트 없이 P02·Q02 단위 테스트 픽스처 | 7.1 · 14.2 · 16.2 |
| D-037 | 머지 뒤 단계 확인 | P02 → 단계 S1 · P03 → 단계 S2 · P09 전체 재확인. 확인은 머지 뒤 다음 배포일에(D-102 보정) | 1 · 16.1 |
| D-038 | `check_needed` | 한 값. 우선순위 7단계 · `pick_check_needed()` · 전체 목록은 `check_codes` | 0 · 10.5 · 10.6 · 11 |
| D-072 | 판 표기는 같고 본문만 바뀜 | Q02가 `same_label_policy`(`auto_r2`·`review`)를 둘 다 구현, 기본 `auto_r2`. Q15 PR에서 기본을 `review`로 | 8.3 · 14.2 |
| D-073 | `review/` 접두사 | `review/same_label/run_id={run_id}/{source}/{doc_id}/{file_sha}.{ext}` + `.meta.json`, 결정 뒤 90일 삭제 | 14.2 |
| D-090 | 패턴 승인 화면 | 사람이 올릴 패치 글·링크와 결정 기록까지. 웹은 Git에 쓰지 않는다 | 10.4 · 14.6 |
| D-094 | 1차 수용 기준 | 단계 S1 = 자동 대상 성공 수 + 직접 주소·`manual_put.py`로 8개 층 충족, 수집 자동화율 기록 · 단계 S2 = `status`가 `NEW`·`CHANGED`·`UNCHANGED`인 행은 날짜 또는 `check_needed` | 6.4 · 10.5 · 11 · 수용 기준 |
| D-095 | 레지스트리 쓰기 모양 | 읽기 → 판정 → `TransactWriteItems` 1건, 조건은 경합 방지용. 키·속성 정본은 `04-data-model.md` | 7.3 |
| D-099 | 폐지 문서의 판(DN-14) | 판은 `final` 그대로 `valid_to` = 폐지일(`DateResult.repealed_date`). `withdrawn`은 레지스트리 `DOC`·`LATEST` 문서 상태에만 | 6.1 · 6.3 · 7.3 · 10.1 · 10.3 · 14.2 |
| D-100 | 모델 ID 정본 | `config/models.yaml`. SSM `/rqa/models/*`는 배포 때 그 값으로 만든다 | 14.5 |
| D-102 | 정합성 보정 | P04 의존 = P02 · 배포 확인은 다음 배포일에 · 레지스트리 이름과 트랜잭션 두 꼴은 `04-data-model.md`(취소는 판 중복만 넘어가고 그 밖은 `ERROR`, 임시 구간·직전 판 닫기) · 덧붙임 `DOC.last_file_sha`·`DOC.hash_norm_version`·`VER.dates_sig`·`VER.repealed_date`·`RES.reason`·`.meta.json` `file_name`·`docs[].doc_status`·매니페스트 `title`·`doc_type`·`lang`·`issuer` · 판 없는 행의 날짜 칸은 빈 값 · `revised_date` 대체 규칙 삭제 · `is_current`는 `05-contracts.md` 정의 · `pattern_missing`·`collection_only` 한 규칙(API 필드·일반 추출기는 승인 없이) · `dates_sig`에 `DATES_VERSION` · `ShouldIngest`가 `COLLECT_FAILED`를 거름 · 적재 `run_id`는 수집 `run_id`에서 · `manual_put` `run_id`는 `collect-…` + `trigger = manual`, 권한은 사람의 Identity Center · 사유 요약은 수집 SF에서 레지스트리·CSV에만 · 웹은 S3를 읽지 않음 | 1 · 3.3 · 3.4 · 4.3 · 5 · 6 · 7 · 8.2 · 10 · 11 · 12 · 14.5 |
| D-103 | 과도 정리 | 조건부 요청·`hash_norm_version` 재정규화는 Q04 · eCFR은 값만(어댑터는 입력에 행이 생길 때) · 수집 쪽 `dry_run` 삭제(CLI `plan`만) · 2차 수집 알람은 SF 실패·Lambda 오류만, 나머지는 Scheduler를 켤 때 | 2.2 · 5.1 · 6.2 · 6.3 · 7.1 · 14.1 · 14.6 |
| D-113 | P03 구현 값 | `not_picked` · 규칙 하나의 `latest`·`earliest`는 충돌 아님 · 일반 추출기 목록 · API 이름 · 연·월만 → 판 표기 · 선택자 부분집합 · 함수 모양 · D-094 읽기(발행일만 찾은 행) · `DATES_VERSION` | 10.1 · 10.2 · 10.4 · 10.5 · 11 |

- 재검토(D-019)에서 더한 것: 요청 간격을 SF `Wait`로(5.2절) · 실행 요약 파일(6.4절) · `sources.yaml` 정책 검사(3.1절) · 화면 → 본체 링크 한 단계를 1차로(6.3절) · `version_of` 행을 부모 문서의 판으로(6.1·7.2절) · 과거판·비규정 행의 `UNCHANGED` 판정(7.2절) · `hash_basis`·`hash_norm_version`(7.1절) · `text_tail`과 후보의 `rejected`·설명 CLI(10.1절) · `dates_sig` 재계산(7.2절).
- 남은 사람 결정: 없음(DN-14 → D-099). 사람이 넣는 값과 확인은 `HANDOFF.md`의 H-24~H-30 · H-42 · H-43 · H-46 · H-50이다("확인 필요" 표).

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 입력 목록 | 원본 247행 CSV(옛 코드), 입력을 저장소에 커밋 금지(받은 06 §2-2) | `config/targets_public.csv` 247행, `site_code = PUB-{출처}-{nnn}`. 표본은 `config/s1_sample.csv` | 받은 13 §3 · D-016 |
| `site_code` 패턴 | `site_code_pattern` 예 `^FDA` | `^PUB-FDA-` 꼴. 출처의 정본은 입력 `source` 칸이고 패턴은 검증용 | `site_code`가 `PUB-…`로 바뀜(받은 13 §3) |
| 표본 스크립트 | 등간격 수식만(받은 06 §2). 인자 `--in`(받은 P02) / `--input`(받은 06). `kind`·`doc_id` 칸을 비워 둠 | `dup_of` 행 제외 · must 교체 규칙(키 `site_code`) · 출력 순서·형식까지 정함. `--input` + 별칭 `--in`. 입력의 `kind`를 그대로 옮기고 `doc_id` 칸은 없음 | 적힌 수식만으로는 커밋된 표본이 다시 나오지 않는다(D-033) |
| 첫 실행 입력 | 표본 50건 | 표본 50 ∪ 골든 정답 문서 24 = 64행 | 골든 정답 문서가 표본 밖에 있으면 평가를 못 한다(D-031) |
| 입력 행 ↔ 문서 행 | 주소로 결합 | `site_code`로 결합 | 66행이 주소를 함께 쓴다(실측) |
| 허브·브라우저 행 | 1차 처리 규칙 없음(허브 처리는 받은 06 §15의 2차 칸) | 1차는 `BLOCKED`(`manual_required`), 직접 주소가 있으면 `http` | D-029 |
| 화면 → 본체 링크 | `match.link_pattern`은 2차 | 정적 HTML의 링크 한 단계는 1차 | 표본 `http` 22행 중 16행이 화면 → PDF다(추정) |
| `api.kind` | 출처마다 하나, 예는 행정규칙을 MFDS 출처에 | 문서 항목 `api_kind`를 `fetch_route`에서 정함. 행정규칙은 LAW 출처 | LAW에 법령 13행·행정규칙 27행이 함께 있다(실측) |
| `kind` 다시 분류 | 응답이 다르면 실제 값을 쓰고 기록(받은 13 §3) | 입력·`docs[]` 값 그대로, 고치는 것은 사람이 PR로 | D-034 |
| `version_of` 행 | `kind ≠ regulation`은 결과 행만 | 부모 문서의 판으로 기록하고 매니페스트에 넣음 | 개정 쌍(약사법 현행 + 과거판)이 판으로 들어가야 사슬을 확인할 수 있다 |
| `UNCHANGED` 판정 | `LATEST`하고만 비교 | 같은 `PK`의 같은 해시 판 · `DOC` 항목의 직전 해시도 본다 | 과거판·비규정 행이 두 번째 실행에서 다시 `NEW`·`CHANGED`가 되지 않게 |
| 레지스트리 쓰기 | 조건 2개를 한 트랜잭션에 | 먼저 읽고 판정한 뒤 `04-data-model.md`의 두 꼴 중 하나로 쓴다. 취소되면 판 중복만 넘어가고 그 밖은 `ERROR` | 조건 실패가 결과 행까지 취소하지 않게(D-095 · D-102) |
| 폐지 | 폐지일자 → `doc_status=withdrawn`(받은 06 §9 표) | 판은 `final` + `valid_to` = 폐지일, `withdrawn`은 `DOC`·`LATEST`에만 | 폐지 전 시점 질의에 그 판으로 답한다(D-099) |
| 조건부 요청 · eCFR · `dry_run` | 1차에 조건부 요청(받은 06 §4-3) · `api.kind = ecfr` 1차 · SF 입력 `dry_run` | 조건부 요청은 Q04 · eCFR은 값만 · 미리 보기는 CLI `plan` 하나 | 1차 표본 규모에 불필요, 입력에 21 CFR 본문 행이 없다(D-103) |
| 요청 간격 | Lambda 안에서 호스트별로 쉼 | SF `Wait`(출처마다 한 줄) | 컨테이너가 바뀌어도 지켜지고 대기 시간에 Lambda 요금이 들지 않는다 |
| 계약에 더해 달라던 것 | `sources.schema.json` · `target_account` 칸을 "04에 추가 요청" | 스키마는 `contracts/`에 MINOR 덧붙임. `target_account`는 받은 04 §1에 선택 필드로 이미 있음 | D-022 |
| `check_needed` 여러 코드 | `;`로 잇기(받은 06 §10-1) | 한 값(우선순위) + 레지스트리 `check_codes` | 받은 04 §5의 enum 한 값을 지킨다(D-038) |
| 결과 CSV 세부 | `published_at`의 자리 없음 · `date_snippet` 200자·300자가 섞임 | 7칸 `revised_date`는 개정일만(없으면 빈 값) · 300자 | 받은 정의 그대로(D-102) · D-035 |
| 수용 기준(단계 S1·S2) | 8개 층 모두 자동 수집 · 모든 행에 날짜 또는 `check_needed` | 자동 대상 + 직접 주소·`manual_put.py`로 8개 층 · `NEW`·`CHANGED`·`UNCHANGED` 행만 | MFDS·ICH 층은 전부 수동 대상이다(실측, D-094) |
| 조용한 정정 | 검토 승인 뒤에만 `.r2`(받은 06 §8·§15) | 1차는 자동 `.r2` + `same_date_review`. Q02는 두 방식, 기본 `auto_r2` | 검토함이 Q15에 생긴다(D-072) |
| `review/` 접두사 | 받은 06 §15에만 있고 받은 03 §1 목록에 없음 | `review/same_label/…` 덧붙임 | D-073 |
| 같은 호스트 연속 실패 | [1차] 요구(받은 01 F1-09) / 2차 규칙(받은 06 §15) | Q02 | 호스트 상태 표가 Q02에 생긴다 |
| 수집 지표·알람 조각 | 받은 P10에 정확한 짝이 없음 | CL-16 = Q18 | `RqaObservability`가 Q18에 생긴다 |
| `date_rules` 승인 | 사람이 PR로(받은 06 §9-4) | 1인(동률)이 PR로 승인, 에이전트는 초안만. 승인 화면은 패치 글까지 | 받은 13 §1·§7 · D-090 |
| 날짜 골든셋 건수 | 20건(받은 12 · 받은 13 §7) | 받은 v0.1 파일은 19건. 1건은 사람이 더함 | 받은 골든셋 v0.1 |
| Q05 조건 · 일정 표기 | 날짜가 붙은 배포 성공 조건·확인 표기 | "CDK로 한 번 배포해 보고 되면" · "해당 작업에서 확인" | 받은 13 §1·§4, 날짜 없음 |
| 사람·팀 표기 | User-Agent에 `<팀 메일>`, "누가·언제" 기록 | User-Agent는 틀만 커밋하고 연락처는 배포 때 context로. 기록은 사람 이름 없이 날짜·주소·`run_id` | 공개 리포(`AGENTS.md` 3절) · D-028 |
| 실행 시작 | `aws s3 cp`·`start-execution` 예 | 사람이 로컬(WSL)에서 실행 CLI로. 에이전트는 코드·단위 테스트·`cdk synth`까지 | `AGENTS.md` 7절 |

## 확인 필요

배포·설치하거나 실제 사이트를 봐야 아는 것만 적는다.

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 법령 Open API 응답 필드 이름(시행일자·공포일자·공포번호·제개정구분·폐지일자)과 이름 검색의 정확 일치 동작 | P02 머지 뒤 | `tests/live`로 1건 받아 짧은 픽스처로 줄인다 (H-29) |
| 자동 대상 `http` 행의 "화면 → PDF" 분류(추정)와 출처별 `match.link_pattern`·본체 호스트(`allowed_domains`) 값 | P02 뒤 첫 배포일 | 실행 요약의 `link_rule_missing`·`domain` 행을 보고 사람이 PR (H-27) |
| 식약처 게시판 검색 화면 구조(서버 렌더링 여부) · 기타 4곳(AU·PH·MX·SA)의 차단·`robots.txt` 응답 | P02 뒤 첫 배포일 | `tests/live` 수동 확인 → `docs/worklog.md` (H-29) |
| ICH Q1A~Q1E의 통합 Q1 여부(변경 골든 C01) | 첫 실행 뒤 | 허브 화면 확인 (H-27) |
| 기관별 규칙표(10.3절)의 실제 화면 날짜 칸 | P03 `date_rules` 초안 | 화면을 보고 초안(`approved: false`) → 결과 CSV 대조 → PR (H-30) |
| 출처별 이용 조건과 `license` 값 | P02 · Q02 | 확인 전에는 "확인 필요"로 두고 원문은 S3에만 (H-28) |
| SF `Wait`의 `SecondsPath`가 정수 초만 받는지 · 64건 실행이 실행 이력 한도 안인지(추정) | P02 | `cdk synth` + 첫 실행의 실행 이력 |
| 조건부 요청(`ETag`·`Last-Modified`)을 주는 사이트 범위 | Q04 | 1차 실행에 저장된 `etag`·`last_modified` 값이 있는 행 수 → Q04 뒤 두 번째 실행 로그의 304 수 |
| 다운로드 Lambda 1,024MB · 300초 · `/tmp` 2GB | P02 뒤 첫 배포일 | 첫 실행에서 실측 |
| 시작값 전부(`collect.*` · `dates.*` · `reason.*` · `ops.alarm.*` · `size.*` · `scan.*` · `unzip.*`) | 해당 작업 | 실행 결과를 보고 조정, 바꾸면 `docs/worklog.md`에 값과 이유 |
| Distributed Map에서 출처 단위 순차를 지키는 구성(`ItemBatcher` · 자식 실행 종류) | Q04 | `cdk synth` + 배포 시험 (H-43) |
| Playwright 컨테이너 빌드 · 한글 폰트 · 메모리 2GB → 4GB | Q03 | `cdk synth` + 사람의 배포 확인 (H-42) |
| Harness `invokeHarness` 통합과 InvokeHarness 권한의 실제 동작(받은 06 기준) | Q05 | CDK로 한 번 배포. 안 되면 뺀다 (H-42) |
| 사유 요약의 인용 대조 통과율·호출 비용 | Q01 | 사람이 표본으로 실측 → `docs/worklog.md` |
| 수집 알람이 시험 입력으로 울리는지 | Q18 | 알람 1회 발생 시험 (H-50) |

- 사람이 실행할 것(본문에 적은 자리): 법령 Open API 키(H-24, 6.2절) · 수집기 연락처 값(H-25, 3.2절) · 표본 쏠림 확인(H-26, 4.1절) · 손으로 넣을 문서(H-27, 12절) · 이용 조건(H-28, 3.4절) · 실사이트 1건씩(H-29, 9.3절) · `date_rules` 승인(H-30, 10.4절) · Scheduler 켜기(H-43, 14.1절) · 패턴 승인 화면에서 승인(H-46, 14.6절).

## 수용 기준

[1차] P02

- [ ] `sample_s1.py`를 두 번 돌리면 같은 파일(바이트 동일)이 나오고 층별 건수가 4.1절과 같다(50 · `--per-site 3`에 `--must` 없이 29).
- [ ] `targets_public.csv` + `s1_must.csv`의 출력이 `config/s1_sample.csv`와 바이트까지 같다(대조 테스트).
- [ ] `config/golden_docs.csv`(24행)가 결정적으로 만들어지고, 실행 CLI `plan`이 64행(자동 34 · 수동 대상 30)을 낸다.
- [ ] 판정·해시·키·매니페스트 단위 테스트가 통과하고 네트워크 호출이 0이다.
- [ ] 수동 대상 행이 `BLOCKED`(`manual_required`)가 되고, 같은 `site_code`의 문서 행에 직접 주소가 있으면 `http`로 수집된다.
- [ ] 링크 한 단계 픽스처 3종이 본체 수집 · `NOT_FOUND`(`link_not_found`) · `BLOCKED`(`link_rule_missing`)가 된다.
- [ ] 같은 입력으로 수집을 두 번 돌리면 첫 실행의 `NEW`·`CHANGED` 행이 전부 `UNCHANGED`가 되고 레지스트리 판 수가 그대로다(과거판·비규정 행 포함).
- [ ] 트랜잭션이 판 중복으로 취소되면 결과 행·`DOC`만 써지고, 그 밖의 취소는 `ERROR`(`registry_conflict`)가 된다. 더 새 판은 직전 `LATEST` 판의 임시 `valid_to`를 닫는다(moto).
- [ ] 매니페스트가 `contracts/manifest.schema.json`을 통과하고 `NEW`·`CHANGED` + `kind = regulation`만 담는다(`version_of` 행은 부모 `doc_id`로).
- [ ] 차단 패턴 페이지가 판으로 저장되지 않는다(`BLOCKED`, `crawl_suspect`).
- [ ] `robots` Disallow 시험 입력이 `BLOCKED(robots_disallow)`가 되고, `robots.txt` 5xx 입력이 `BLOCKED(robots_unreachable)`가 된다.
- [ ] 변경 골든 C05·C06 픽스처가 `UNCHANGED`(새 판 없음), C02~C04 픽스처가 새 판 1개를 낸다.
- [ ] `manual_put.py`로 넣은 파일이 다운로드 Lambda로 받은 파일과 같은 사이드카·레지스트리 모양이고, `--result-run-id`가 그 실행의 `BLOCKED` 결과 행을 덮어쓴다.
- [ ] `scripts/check-policy.sh`가 일부러 어긴 `sources.yaml` 예(`robots.respect: false` · 이메일이 든 `user_agent` · 도메인 와일드카드)에서 실패한다.
- [ ] `make contracts`에서 예제 매니페스트 · `.meta.json` · `sources.yaml`이 스키마를 통과한다.
- [ ] `make synth`가 성공한다(`RqaIngest` 수집 부분). 에이전트는 AWS와 외부 사이트를 호출하지 않았다.
- [ ] (사람, 단계 S1) 첫 실행 뒤 입력 행마다 `status`가 있고, 실행 요약에 자동 대상 성공 수와 수집 자동화율이 적혀 있으며, 직접 주소·`manual_put.py`를 더해 8개 층 모두 `raw/`에 1건 이상 있다(D-094 · H-27).

[1차] P03

- [ ] 근거 계층 6단계 각각, `check_needed` 코드 각각 1개 이상 테스트가 통과한다. `test_dates.py`가 10.7절 묶음을 모두 덮는다.
- [ ] 여러 코드가 겹치면 `pick_check_needed()`가 우선순위대로 한 값을 고르고 전체 목록이 `check_codes`에 남는다.
- [ ] API 필드와 일반 추출기는 승인 없이 쓰이고, 사이트별 `date_rules`는 `approved: true`일 때만 쓰인다. 날짜를 못 찾은 행은 승인된 규칙이 없으면 `pattern_missing`, 있으면 `collection_only`다(10.5절).
- [ ] 연·월만 있는 날짜 · 순서가 모호한 날짜 · 상대 표현이 날짜 칸에 들어가지 않고 후보의 `rejected`에 이유가 남는다.
- [ ] `date_rules`를 승인한 뒤 다시 돌리면 `UNCHANGED` 행의 날짜가 다시 계산된다(`dates_sig`).
- [ ] 결과 CSV 머리줄이 `05-contracts.md`의 18칸 순서와 같고, 첫 바이트가 UTF-8 BOM이며 줄바꿈이 CRLF다.
- [ ] (단계 S2) `status`가 `NEW`·`CHANGED`·`UNCHANGED`인 행은 날짜(날짜 칸 또는 `collection`이 아닌 `date_basis`, D-113 ⑧) 또는 `check_needed`가 있다. 나머지 `status`의 행은 `status`와 `reason`이 사유다(D-094). `reason_summary`·`reason_quote`·`ref_enfc`·`diff_vs_ref`는 빈 값이다.
- [ ] 수집일까지 내려간 행은 `effective_date`가 빈다. 판이 없는 행은 날짜 칸·`version_name`이 비고 `is_current = false`다. `revised_date`가 없는 행의 7칸은 빈 값이다(`published_at`으로 채우지 않음).
- [ ] 폐지일자가 있는 법령 픽스처에서 판 `doc_status`는 `final`, `repealed_date`가 판 `valid_to`로, `DOC`·`LATEST`는 `withdrawn`이 된다(D-099).
- [ ] `make contracts`에서 `collect_result` 예제가 통과한다.
- [ ] (사람) 엑셀에서 한글이 깨지지 않는다.

[2차]

- [ ] Q01: 사유 요약이 실린 행은 모두 `reason_quote`가 원문에 글자 그대로 있다. `WRONG`은 버려지고 `UNSURE`는 `check_needed = unsure`가 된다. 인용 대조 통과율 측정값이 `docs/worklog.md`에 있다. 결과 CSV 18칸의 순서·이름이 그대로다.
- [ ] Q02: 규칙(14.2절)마다 단위 테스트가 있고, 차단 페이지·하루 빠진 목록 픽스처가 새 판을 만들지 않는다. 같은 픽스처로 두 번 실행해 가짜 새 판 0.
- [ ] Q02: `same_label_policy = review`면 새 판 없이 `review/same_label/…`에 보관되고, `auto_r2`면 `.rN` 판 + `same_date_review`가 된다. 기본값이 `auto_r2`다(D-072 · D-073).
- [ ] Q02: 허브 매칭 0건·2건 이상이 `BLOCKED`(`hub_mapping_missing`)가 되고 주소를 지어내지 않는다. 변경 골든 C01 픽스처가 새 문서를 후보로 낸다.
- [ ] Q03: 브라우저 필요 기관 1건씩 자동 수집된다(사람, H-42). 브라우저 Lambda에 S3·레지스트리 쓰기 권한이 없다.
- [ ] Q04: 247건 날짜 식별이 끝나고 기관별 추출률·`check_needed` 분포·걸린 시간이 `docs/worklog.md`에 있다(사람, H-43). Scheduler가 꺼진 채 합성되고, 같은 날 두 번 시작되지 않는다(이름 거부).
- [ ] Q05: Harness가 반환한 URL은 허용 도메인 검사를 거쳐 다운로드 Lambda가 받았고, Harness 역할에 쓰기 권한이 없다. 보완 결과가 손으로 넣은 파일과 구분 표시된다.
- [ ] Q18: SF 실패·Lambda 오류 알람이 시험 입력으로 울린다(사람, H-50). 신선도·탐색 급감·기대 건수·AI 보완 반복 알람은 Scheduler를 켤 때 만든다.
- [ ] Q19: 화면에서 승인하면 사람이 올릴 패치 글·링크가 나온다(H-46).

[3차]

- [ ] R01: 후보 10건 이상이 검토함에 뜨고 승인한 후보가 `sources.yaml` 패치로 나간다. R04: 시험 입력으로 단계별 재시도 동작. R05: 판정 근거 인용 첨부 · 표본 20건 사람 대조 정밀도 기록.

공통

- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
