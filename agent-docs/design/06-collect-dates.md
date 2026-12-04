# 06 수집·날짜·결과 CSV

> 수집 파이프라인(`sources.yaml` · 표본 · 수집 SF와 Lambda · 판정 · 레지스트리 쓰기 · 파일 검사)과 날짜 식별 · 결과 CSV · 손으로 받은 파일 절차 · 2차·3차 확장을 정한다.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 입력 CSV 칸과 `fetch` 7종의 처리 경로 · `sources.yaml` 칸 전체 · 표본 규칙과 `eval/sample_s1.py` · 수집 SF `rqa-collect` 상태 · Lambda 4개 입출력 · 판정 규칙과 레지스트리 트랜잭션 · 파일 검사·격리 · 사이드카 · 버전 키 · 외부 사이트 예절 · 날짜 식별 모듈(근거 계층 · `date_rules` · 안전장치) · 결과 CSV 만드는 법 · 손으로 받은 파일 절차 · 2차(가짜 개정·차단 대응 · 브라우저 · 사유 요약 · Scheduler · Harness) · 3차 이름·증거 | 결과 CSV 18칸 정의와 `manifest`·`collect_result` 스키마(→ `05-contracts.md`) · DynamoDB 키·GSI·S3 접두사·ID 규칙(→ `04-data-model.md`) · Lambda·SF·IAM CDK(→ `13-infra-security-ops.md`) · 파싱·적재·KB(→ `07-parse-ingest-kb.md`) · CSV를 내려주는 웹 API와 패턴 승인 화면(→ `11-web.md`) · 날짜 골든셋 채점(→ `12-eval.md`) · 판정 전체(→ `02-resolutions.md`) · 작업 순서 전체(→ `14-delivery-plan.md`) · 테스트 전략(→ `15-test-strategy.md`) |

근거: 받은 06 전체(§0~§17 · 2차 구현 순서 · 3차) · 받은 12 #4·#5·#8·#19 · 받은 13 §1·§3·§4·§6·§7·§8 · 받은 P02 · 받은 P03 · 받은 P10(Q01~Q05·Q19) · 받은 14 §1(R01·R04·R05) · 받은 04 §1·§5 · 받은 03 §1·§2·§6 · 받은 05 §3.5 · 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`) 0절 · 받은 골든셋 v0.1 설명서 · `config/targets_notes.md` · D-015·D-016·D-018

## 0. 한눈에

```text
[1차] CLI: config/s1_sample.csv → S3 manifests/input/ → rqa-collect(trigger=manual)
  ① Targets  : 대상 목록(입력 행 + sources.yaml 문서 행)
  ② Discover : 출처별 탐색(Map, API·HTTP) — 브라우저·robots·수동 대상은 skip 표시
  ③ Download : 문서 1건 = 호출 1번(검사 → 해시 → 판정 → 날짜 → raw/ + 사이드카 → 레지스트리 → 결과 행)
  ④ Finalize : 매니페스트(NEW·CHANGED + kind=regulation만) · 실행 요약 · result_code
  ⑤⑥ 적재 SF rqa-ingest StartExecution.sync
  결과 CSV: 레지스트리 RES#{run_id}#{site_code} → 요청 때 18칸 CSV(rqa-web-api)
  브라우저가 필요한 사이트 = 사람이 받아 manual_put.py 로 raw/ 에 넣음
[2차] + Playwright Lambda(Q03) · 가짜 개정·차단 대응 전부(Q02) · 사유 요약(Q01)
      · 247건 + Scheduler(Q04) · Harness 수집 에이전트(Q05) · 지표·알람 · 패턴 승인 화면(Q19)
[3차] R01 후보 탐색 · R04 막힌 호스트 시간 간격 재시도 · R05 개정 중요도
```

- 날짜는 코드 규칙이 정한다. LLM이 낸 날짜는 쓰지 않는다(받은 06 §9-5). 사유 요약만 2차에서 LLM(Q01).
- 입력 247행(`config/targets_public.csv`) · 첫 실행 표본 50행(`config/s1_sample.csv`, 국내 12 · 해외 38). 줄인 표본은 29건.
- `status` 7값 · 결과 행 키 `RES#{run_id}#{site_code}` · `site_code`는 행마다 다른 `PUB-{출처}-{nnn}`(받은 12 #4 · 받은 13 §3).
- 결과 CSV 17·18칸 `ref_enfc` · `diff_vs_ref`는 항상 빈 값(받은 13 §1).
- 에이전트(Claude)는 AWS와 외부 규제 사이트를 호출하지 않는다. 코드·단위 테스트·`cdk synth`까지(`AGENTS.md` 7절). 실제 사이트는 `tests/live`에서 사람이 수동으로.
- 열린 질문 5건(17절)은 사람이 정한다. 이 문서는 정하지 않았다.

## 1. 만드는 순서와 작업 ID

| 순서 | 작업 ID | 이 문서의 내용 |
| --- | --- | --- |
| [1차] | P02 | `sources.yaml` 로더 · `sample_s1.py` · 수집 Lambda 4개 · 판정 · 레지스트리 · `manual_put.py` · 매니페스트 · `rqa-collect` ASL (받은 06 C1·C2·C4~C8) |
| [1차] | P03 | `dates.py` · 근거 계층 · 안전장치 · `collect_result.py` · 결과 CSV (받은 06 C3·C9) |
| [2차] | Q01 | 사유 요약(LLM) + 인용 대조 + 검증 호출 |
| [2차] | Q02 | 가짜 개정·차단 대응 전부 · `robots_override` 예외 PR |
| [2차] | Q03 | Playwright Lambda |
| [2차] | Q04 | 247건 전체 날짜 식별 + Scheduler |
| [2차] | Q05 | Harness 수집 에이전트 |
| [2차] | Q19 | 패턴 승인 화면(→ `11-web.md`) |
| [3차] | R01 · R04 · R05 | 후보 탐색 · 시간 간격 재시도 · 개정 중요도 |

## 2. 입력 파일

### 2.1 `config/targets_public.csv`와 `config/s1_sample.csv`

근거: 받은 13 §3 · `config/targets_notes.md` · 받은 06 §2.

| 파일 | 행 | 칸 |
| --- | --- | --- |
| `config/targets_public.csv` | 247 | `site_code, url, source, stratum, category, title, kind, doc_type, fetch, dup_of, note` |
| `config/s1_sample.csv` | 50 (국내 12 · 해외 38) | 위 11칸 + `pick, pick_reason` |

| 칸 | 뜻·규칙 |
| --- | --- |
| `site_code` | 행마다 다른 코드 `PUB-{출처}-{nnn}`(예 `PUB-OTH-AU-001`). 옛 원본 코드 꼴은 쓰지 않는다 |
| `source` | `LAW`·`MFDS`·`FDA`·`EMA`·`ICH`·`WHO`·`EC`·`OTH-{AU,CA,PH,SA,MX,MY,CN,ASEAN}` (`OTH-ASEAN`은 나라가 아니지만 같은 규칙) |
| `stratum` | 표본 층. 기타 8곳은 모두 `OTHER` |
| `category` | `국내`·`해외` |
| `kind` | `regulation`·`list_page`·`not_a_regulation`·`version_of` (초안) |
| `doc_type` | `regulation`·`guidance`·`guideline` 등 KB `doc_type` 값(`sources.yaml` 칸은 3.2절) |
| `fetch` | 아래 2.2절 7값 (초안) |
| `dup_of` | 같은 주소·같은 제목이면 첫 행 코드 (초안). 결과 CSV에는 행마다 나오지만 판·KB는 하나 |
| `pick` · `pick_reason` | 표본 파일에만. `equal_interval`·`must`·`swap`과 이유 |

- `kind`·`fetch`·`dup_of`는 초안이다. 수집 코드는 이 값을 시작값으로 쓰고, 실제 응답으로 판정한 값이 다르면 실제 값을 쓰고 `docs/worklog.md`에 남긴다(받은 13 §3).
- 입력 CSV는 UTF-8(BOM 허용). 입력 행 1개 = 결과 CSV 행 1개.
- 공개 리포 규칙: 입력 원본(옛 코드·참조 값)은 저장소에 없다. 저장소에는 `targets_public.csv`만(D-016).

### 2.2 `fetch` 값 7종과 처리 경로

근거: 받은 13 §3 · `config/targets_notes.md` · 받은 06 §4-2. 건수는 `targets_public.csv` 247행 기준(이 세션에서 센 값).

| `fetch` | 건수(전체 / 표본 50) | 처리 경로 | 단계 |
| --- | --- | --- | --- |
| `api_law` | 13 / 3 | 국가법령 Open API `law`(법령) → `rqa-collect-discover`가 날짜 필드 읽기 → 다운로드 | [1차] P02 |
| `api_admrul` | 27 / 3 | 국가법령 Open API `admrul`(행정규칙). 같은 경로 | [1차] P02 |
| `http` | 127 / 22 | 정적 HTTP 받기(외부 사이트 예절 9절). 화면 날짜 칸은 `date_rules`(`where: page`) | [1차] P02 |
| `hub_match` | 38 / 10 | 목록(허브) 화면에서 코드·이름으로 개별 문서 찾기. ICH(34)·EC(일부) | 17절 열린 질문 1 |
| `hub_search` | 34 / 6 | 식약처 게시판 검색 결과 → 글 1건 → 첨부. 구조 확인 못 함(`robots` 응답 없음) | 17절 열린 질문 1 |
| `browser` | 5 / 4 | Playwright 필요. [1차]는 `skip: manual_required` → `BLOCKED` → 사람이 `manual_put.py`. [2차] Q03에서 자동 | [1차] 수동 · [2차] Q03 |
| `manual` | 3 / 2 | 항상 손으로 받음(OTH-CN · OTH-ASEAN) → `manual_put.py` | [1차] |

- `hub_match`·`hub_search`는 받은 06이 `fetch` 값으로 다루지 않는다(받은 06은 `fetch.browser`와 `api.kind`만, 허브는 §15 2차 칸). 1차 처리는 열린 질문 1.
- 받은 06의 `api.kind = ecfr`(eCFR API)는 `targets_public.csv`의 `fetch` 값에 대응이 없다(FDA CFR 행은 `http`). `sources.yaml` 스키마에는 값만 둔다.

### 2.3 출처별 건수와 사이트 유형

근거: `config/targets_notes.md`(2026-12-04 확인, 일부만 직접 열어 확인하고 나머지는 같은 유형으로 추정).

| source | 전체 | 표본 | 사이트 유형 | 주 `fetch` |
| --- | --- | --- | --- | --- |
| LAW | 40 | 6 | 웹 화면은 본문을 JS로 불러옴(확인) → 국가법령 Open API | `api_law`·`api_admrul` |
| MFDS | 34 | 6 | 게시판 **검색 결과 목록** 주소(`srchWord=제목`) → 글 1건·첨부로 풀어야 함. 자동 확인 못 함 | `hub_search` |
| FDA | 66 | 6 | 가이던스 화면 + PDF 링크. 초안 표시 있음(211.110은 Draft, 확인) | `http` |
| EMA | 42 | 6 | scientific guideline 화면에 Legal effective date·판 이력·PDF(확인). Homepage·뉴스·위원회 화면은 규정 아님 | `http` |
| ICH | 34 | 6 | 목록(허브) 화면 3개를 34행이 공유. 화면에 개별 PDF·날짜 없음(확인) → 코드로 가이드라인 화면 찾기 | `hub_match` |
| WHO | 15 | 6 | publication 화면 → cdn PDF, 발행일 있음(확인) | `http` |
| EC | 6 | 6 | EudraLex Vol.4 허브(4행 공유) → Annex PDF, 적용일 문구 있음(확인). EUR-Lex HTML 1건 | `hub_match`·`http` |
| OTH-* | 10 | 8 | 곳마다 다름(아래) | — |

| OTH 출처 | 확인 결과 | `fetch` |
| --- | --- | --- |
| OTH-CA | HTML 본문 + PDF, 번호 절, 개정 이력 표(확인) | `http` |
| OTH-MY | 목록 화면 → PDF 1개(확인) | `http` |
| OTH-AU · OTH-PH · OTH-MX · OTH-SA | 자동 확인 실패(클라이언트 오류·`robots` 응답 없음) | `browser` |
| OTH-CN | 화면이 난독화 JS뿐(확인) | `manual` |
| OTH-ASEAN | 문서 저장소 첫 화면 주소뿐 | `manual` |

- 원본 라벨과 다르게 둔 것: 원본 1건(라벨 EC, 주소 EMA) → `EMA`. `Oman (GCC region)`(주소 sfda.gov.sa) → `OTH-SA`.
- 중복·목록 행: 같은 주소·제목 → `dup_of`(19행). EMA Procedural timetables 15행 = 같은 목록 화면(XLSX 위주, 자주 바뀜) → `list_page`. WHO 인플루엔자 권고 2행 → `list_page`. EMA Homepage·뉴스·Working Party → `not_a_regulation`.
- `kind` 분포(247행): `regulation` 219 · `list_page` 17 · `not_a_regulation` 10 · `version_of` 1.
- 확인 못 한 것: 식약처 게시판 검색 화면 구조(서버 렌더링 여부) · ICH Q1A~Q1E가 통합 Q1로 바뀌었는지(`version_of` 후보) · 기타 4곳(AU·PH·MX·SA)의 실제 차단 여부 → 이 문서의 "확인 필요" 표.

## 3. `sources.yaml` 스키마 [1차]·[2차]

근거: 받은 06 §1 · 받은 13 §6(A10) · 받은 12 #2. 구현 작업: P02(C1).

### 3.1 파일 규칙

| 항목 | 규칙 |
| --- | --- |
| 위치 | `config/sources.yaml`(Git 정본). Lambda에는 배포 번들로 들어간다(CDK 자산). 웹은 읽기만 |
| 최상위 | `schema_version`, `defaults`, `sources[]`(출처 행), `docs[]`(문서 행) |
| 덮어쓰기 순서 | 문서 행 → 출처 행 → `defaults` 순으로 같은 이름 칸을 덮는다 |
| 검사 | `contracts/sources.schema.json`(제안, 받은 04에 추가 요청 → 새 계약이므로 사람 확인 후, 17절 열린 질문 5)으로 PR CI와 `rqa-collect-targets` 시작 때 검사. 틀리면 실행 실패 |
| 초안이 없을 때 | 형식만 만들고 실제 URL·패턴은 지어내지 않는다(받은 P02) |
| 외부 호스트 | `allowed_domains`·`user_agent`·간격·robots는 `sources.yaml` 값으로만(받은 P02) |

### 3.2 출처 행 `sources[]`

| 칸 | 타입 | 뜻 | 예 | 단계 |
| --- | --- | --- | --- | --- |
| `source` | str(대문자) | 출처 코드. S3 경로·`clause_key` 첫 마디·KB `agency` 값 | `LAW` `MFDS` `FDA` `EMA` `ICH` `WHO` `EC` `OTH-AU` | 1차 |
| `name` | str | 표시 이름 | `식품의약품안전처` | 1차 |
| `stratum` | str | 표본 층. 기타 8곳은 `OTHER` | `MFDS` / `OTHER` | 1차 |
| `site_codes` · `site_code_pattern` | list[str] · regex | 입력 CSV `site_code`를 이 출처로 묶는 규칙(둘 중 하나). 입력의 `site_code`는 `PUB-{출처}-{nnn}`이므로 패턴은 `^PUB-LAW-` 꼴(제안) | `"^PUB-OTH-AU-"` | 1차 |
| `allowed_domains` | list[str] | 받을 수 있는 호스트(리다이렉트 끝 주소도 검사) | `[www.mfds.go.kr]` | 1차 |
| `trust` | enum `api_official`·`web_official`·`untrusted` | 출처 신뢰 등급 | `web_official` | 1차 저장 · 2차 Guardrails에 사용 |
| `license` | str | 이용 조건 메모(미확인이면 "확인 필요") | `공공누리 1유형(확인 필요)` | 1차 |
| `attribution` | str | 인용 카드 출처 표기(받은 13 §6 A10) | `출처: 식품의약품안전처` | 1차 |
| `user_agent` | str | UA + 연락처. 연락처는 공개 리포라 실제 이메일을 넣지 않는다(placeholder) | `rqa-collector/0.1 (+contact: <placeholder>)` | 1차 |
| `rate_limit.min_interval_s` | float | 같은 호스트 요청 간격. 기본 0.4, robots `Crawl-delay`가 더 크면 그 값(최대 60) | `0.4` / FDA `60` | 1차 |
| `rate_limit.max_concurrency` | int | 출처 안 동시 다운로드 수 | `1` | 1차 |
| `rate_limit.per_run_max` | int | 실행당 최대 다운로드 건수 | FDA `15` | 2차(1차는 표본이라 무시) |
| `rate_limit.connect_timeout_s` | int | TCP 연결 확인 시간. 넘으면 `BLOCKED` | `10` | 1차 |
| `robots.respect` | bool | robots.txt Disallow·Crawl-delay 따름. 기본 true | `true` | 1차 |
| `api` | obj | `kind`: `law`·`admrul`·`ecfr`, `secret`: Secrets 이름(값 아님), `base_url` | `{kind: admrul, secret: rqa/law-api}` | 1차 |
| `formats` | list enum `api`·`hwpx`·`pdf`·`hwp`·`html`·`xml` | 판으로 인정할 형식 순서. 앞선 것 1개만 판(적재-R8) | `[api, hwpx, pdf, hwp]` | 1차 |
| `hash.mode` | enum `text`·`file`·`rows` | 내용 해시 방식 | `text` | 1차 `text`·`file` · 2차 `rows` |
| `hash.strip_patterns` | list[regex] | 해시 전에 지울 것(타임스탬프·토큰·조회수) | `["조회수\\s*\\d+"]` | 1차 |
| `block_patterns` | list[str] | 차단·점검 페이지 주소·본문 패턴 | FDA `abuse-detection-apology`, WHO·법제처 `/sorry` | 1차(단순 일치만) · 2차(나머지 규칙, 14.2절) |
| `size.min_bytes` · `size.max_bytes` | int | 형식별 크기 범위 | `{pdf: [2000, 104857600]}` | 1차 |
| `size.drop_ratio` | float | 이전 판 대비 급감 기준 | `0.5` 시작값(추정) | 2차 |
| `scan.min_chars_per_page` | int | 이 미만 쪽 = 스캔 쪽 | `50` 시작값(추정) | 1차(표시만) |
| `unzip.max_bytes` | int | 압축 해제 상한(압축 폭탄) | `209715200` 시작값(추정) | 1차 |
| `cycle` | enum `daily`·`weekly`·`monthly` | 수집 주기 | `weekly` | 2차 |
| `date_rules` | obj | 날짜 패턴(10.4절). `approved: true`만 사용 | 10.4절 | 1차 |
| `parse` | obj | 파싱 블록(→ `07-parse-ingest-kb.md`): `method`, `header_patterns`, `footer_patterns`, `drop_lines`, `drop_ranges`, `drop_sections`, `part_patterns`, `known_gaps` | `{method: law_kr}` | 1차(`method`·머리글) · 2차(나머지) |
| `kind_default` | enum | 이 출처 문서 행의 기본 `kind` | `regulation` | 1차 |
| `discovery` | obj | 후보 탐색 규칙 | — | 3차 R01 |

### 3.3 문서 행 `docs[]`

| 칸 | 타입 | 뜻 | 예 | 단계 |
| --- | --- | --- | --- | --- |
| `doc_id` | str `[A-Za-z0-9._-]+` | 문서 ID. 파일 이름이 아님, 판이 바뀌어도 같음 | `MFDS-GMP-REG`, `21CFR211` | 1차 |
| `source` | str | 출처 행 `source` | `MFDS` | 1차 |
| `title` | str | 문서 제목 | `의약품 제조 및 품질관리기준` | 1차 |
| `url` | str | 현행 주소(판 주소 아님. 법령은 `admRulId`) | — | 1차 |
| `site_code` | str | 입력 CSV `site_code` | `PUB-MFDS-001` | 1차 |
| `kind` | enum | `regulation`·`list_page`·`not_a_regulation`·`version_of`. `regulation`만 판·KB·그래프 대상 | `regulation` | 1차 |
| `version_of` | str | `kind=version_of`일 때 본 문서 `doc_id` | `MFDS-GMP-REG` | 1차 |
| `doc_type` | enum `regulation`·`guidance`·`guideline`·`annex`·`webpage` | KB `doc_type` 값(받은 03 §5 제안 + `webpage`) | `regulation` | 1차 |
| `lang` | enum `ko`·`en` | 본문 언어 | `ko` | 1차 |
| `formats` | list | 출처 행 덮어쓰기 | `[api]` | 1차 |
| `api_params` | obj | API 조회 값(법령 ID·행정규칙 ID·CFR part) | `{admRulId: "<id>"}` | 1차 |
| `backfill.versions` | list[{url, label?}] | 과거판 주소(아카이브·연혁) | `[{url: <url>, label: "2008"}]` | 1차(개정 쌍 문서만) |
| `fetch.browser` | bool | 브라우저 필요. 1차에서 true면 손으로 받음(12절) | `false` | 1차(분기만) · 2차 Playwright |
| `fetch.wait_for` | str | 표·본문 선택자 | `"table.docs"` | 2차 |
| `fetch.main_link` | str | 본체 링크 문구·선택자 | `"Download the Final Guidance Document"` | 2차 |
| `fetch.version` | str | 판 표기 읽는 곳 | `"#revision"` | 2차 |
| `match.link_pattern` · `match.attach_pattern` | regex | 링크·첨부 고르기(EMA "View" 대응) | `"\\.pdf$"` | 2차 |
| `expected_clauses` | int | 기대 조항 수(파싱 검사) | `57` | 1차 |
| `reviewed_hash` | str | 규칙을 검토한 판의 `content_hash` | — | 2차 |
| `robots_override` · `reason` | bool · str | robots 예외(9.2절). 이 리포는 Q02 이후 사유와 함께 PR로만 | `true`, `"API 없음"` | 2차 |
| `sets` | list[str] | 실행 묶음 | `[s1]` | 1차 |
| `trust` | enum | 출처 행 덮어쓰기(업로드 등) | — | 2차 |

- 입력 CSV `fetch` 값(2.2절)과 `docs[]`의 `fetch.*` 칸은 다른 것이다. 입력 `fetch`는 처리 경로 초안이고, `fetch.browser`·`wait_for` 등은 문서 행 설정이다. 둘의 대응(예 `fetch=browser` → `fetch.browser: true`)은 `rqa-collect-targets`가 결합할 때 만든다(제안).
- 예(1차에 쓰는 칸만, 받은 06 §1-3 요약): `schema_version: "1.0"` · `defaults`에 `rate_limit {min_interval_s: 0.4, max_concurrency: 1, connect_timeout_s: 10}` · `robots {respect: true}` · `hash {mode: text}` · `formats [api, hwpx, pdf, hwp, html]` · 출처 행 `MFDS`(`allowed_domains`, `trust: web_official`, `attribution`, `api {kind: admrul, secret: rqa/law-api}`, `block_patterns ["/sorry"]`, `date_rules {approved: false, fields: []}`) · 문서 행(`doc_id`, `kind`, `doc_type`, `lang`, `formats`, `expected_clauses`, `sets: [s1]`). 전체 예는 받은 06 §1-3.

### 3.4 `attribution`·`license`·`robots_override`

| 칸 | 규칙 |
| --- | --- |
| `attribution` · `license` | 출처 행에 둔다. 수집 때 `.meta.json`(8.2절)에 복사 → 인용 카드 표기. 이용 조건을 확인 못 한 사이트의 원문은 S3에만 두고 저장소·화면 캡처로 내보내지 않는다(받은 13 §6 A10) |
| `robots_override` · `reason` | 기본 없음(= Disallow는 막음). 쓰려면 Q02 이후 사유와 함께 PR로만. 예외 건수를 결과·보고서에 남긴다(9.2절) |
| 연락처 | `user_agent`의 연락처는 placeholder. 실제 이메일·조직 이름을 커밋하지 않는다(`AGENTS.md` 3절) |

## 4. 표본 뽑기와 `eval/sample_s1.py` [1차]

근거: 받은 06 §2 · 받은 12 #5 · 받은 13 §3 · `config/targets_notes.md`. 구현 작업: P02(C2).

### 4.1 규칙

| 항목 | 규칙 |
| --- | --- |
| 층 | 8개: 국가법령정보센터(`LAW`) · 식약처(`MFDS`) · FDA · EMA · ICH · WHO · EC · 기타 8곳(`OTHER`) |
| 층별 건수 | 기관마다 6건(6 이하면 전부). `OTHER`는 곳(출처)마다 1건. 합계 50(국내 12 · 해외 38) |
| 줄인 표본 | `--per-site 3` → 7×3+8 = 29건(받은 12 #5. 이전 문서의 "26건"은 계산 실수) |
| 층 안에서 | `site_code` 순(같으면 `url` 순) 정렬 → 등간격 추출, 시작점 고정 → 다시 뽑아도 같은 목록 |
| 꼭 넣는 것 | 기관마다 목록 페이지 1건(있을 때) · 개정 전후 판을 구할 수 있는 문서 1건 |
| 쏠림 보정 | 문서 유형·형식이 한쪽으로 쏠리면 1~2건 교체, 이유를 적는다 |
| 같이 쓰는 곳 | 날짜 골든셋 · 파싱 골든셋 6~8(2차) · Q&A 골든셋 정답 문서 — 모두 표본 안에서 |

- 이 리포의 표본(`config/s1_sample.csv`)은 이미 뽑혀 있다: `pick=equal_interval` 36 · `pick=must` 14(이 세션에서 센 값). `must` 이유와 대상은 아래 표.

| 이유 | 대상(`config/targets_notes.md`) |
| --- | --- |
| 개정 쌍(그래프 `SUPERSEDES` 확인) | LAW 약사법 현행 + 과거판 주소(`version_of`) · EMA Clinical evaluation of new vaccines(2007 첫 판 → 2023 Rev.1, 확인) · ICH Q2(R2) · ICH M4Q(R1) + M4Q(R2) |
| 목록 화면 | EMA Procedural timetables · WHO 인플루엔자 권고 |
| 규정 아님 | EMA GMP Homepage |
| 초안 상태 | FDA 21 CFR 211.110 Considerations(Draft) |
| GMP 핵심 | 식약처 완제의약품 GMP 가이던스 · FDA Aseptic Processing · ICH Q9(R1) · WHO Stability of Vaccines |

### 4.2 `eval/sample_s1.py` 명세

```bash
python eval/sample_s1.py \
  --input config/targets_public.csv \
  --sources config/sources.yaml \
  --per-site 6 --other-per-source 1 \
  [--must <must 목록>] [--swap <swap 목록>] \
  --out <출력 CSV>
```

| 항목 | 내용 |
| --- | --- |
| 입력 CSV | `config/targets_public.csv`(받은 13 §3). 최소 칸 `site_code`, `url`. 다른 칸은 그대로 옮김. UTF-8(BOM 허용) |
| 층 결정 | `site_code` → `sources.yaml`의 `site_codes`·`site_code_pattern`으로 출처 찾기 → 출처 `stratum`. 못 찾으면 실패(어느 행인지 출력) |
| 등간격(제안) | 층 크기 n, 뽑을 수 k. n ≤ k면 전부. 아니면 `step = n / k`, `i = floor(step/2 + j*step)` (j = 0..k-1) |
| `--must` | 칸 `url, reason`(`list_page`·`revision_pair`). 같은 층에서 인덱스가 가장 가까운 등간격 행과 바꾼다. 이 리포에서는 `s1_sample.csv`의 `pick=must` 행이 must 목록이다(받은 13 §3) |
| `--swap` | 칸 `out_url, in_url, reason`. 쏠림 보정을 사람이 적은 그대로 적용 |
| 출력 칸 | 입력 11칸 + `pick`(`equal_interval`·`must`·`swap`)·`pick_reason`. 받은 06은 `kind`·`doc_id`를 비워 둔다고 했으나 이 리포 입력에는 `kind`(초안)가 이미 있다 → 입력 값을 그대로 옮긴다(17절 열린 질문 4는 `kind` 판정 규칙) |
| 표준 출력 | 층별 n·k·뽑은 수, 합계, 국내/해외 수 |
| 결정성 | 무작위 없음. 같은 입력·인자 → 같은 출력(바이트 동일) |
| 테스트 | `tests/unit/test_sample_s1.py`: 가짜 입력 80행으로 층별 건수·결정성·must 교체. 추가로 `targets_public.csv` → 결과가 `config/s1_sample.csv`와 같은지 대조(받은 13 §3) |
| 인자 이름 | 받은 06은 `--input`, 받은 P02는 `--in`. P02 작업에서 하나로 정하고 보고(17절 열린 질문 3) |

### 4.3 표본 → 문서 행

- `kind = regulation`이고 조항까지 적재할 문서는 `docs[]`에 행을 만든다(사람 + Claude 초안). `sets: [s1]`.
- 그 밖의 행(목록 페이지 · 규정 아님 · 날짜만 볼 문서)은 문서 행 없이 CSV 행만으로 수집한다. 이때 `doc_id` = `site_code`(받은 03 §2.1). `site_code`가 행마다 다른 코드이므로 성립한다(받은 12 #4).
- `dup_of`가 있는 행: 결과 행은 행마다 만들고(`RES#…#{site_code}`) 판·KB는 첫 행 하나만 쓴다. 두 코드가 같은 규정을 가리키면 판 항목 `source_keys[]`에 둘 다 넣는다(받은 03 §2.2).

## 5. 수집 SF `rqa-collect` [1차]

근거: 받은 06 §3 · 받은 12 #8 · 받은 05 §3.5. 구현 작업: P02(C7). CDK 본문은 `13-infra-security-ops.md`.

### 5.1 실행 입력

```json
{
  "run_id": "collect-2026-12-04-1",
  "trigger": "manual",
  "input_csv": "manifests/input/s1_sample.csv",
  "doc_ids": null,
  "target_account": "<account>",
  "start_ingest": true,
  "dry_run": false
}
```

| 칸 | 규칙 |
| --- | --- |
| `run_id` | `collect-YYYY-MM-DD[-n]`(받은 03 §6, 매니페스트 스키마 패턴). 실행 종류는 `trigger` 칸으로 구분. SF 실행 이름 = `run_id` → 같은 이름 거부로 겹침 방지. 정기 실행(2차)은 `-n` 없이 하루 1개 |
| `trigger` | [1차] `manual`·`backfill`. `reprocess`는 → `07-parse-ingest-kb.md`(2차). 매니페스트 enum 전체는 `05-contracts.md` |
| `input_csv` | `manifests/input/` 아래 키. 없으면 `doc_ids` 또는 `sets` 기준 |
| `target_account` | 1차부터 검사: Lambda가 `sts:GetCallerIdentity`와 비교, 다르면 실패(적재-R19). 값은 실행 입력에서만(커밋 금지) |

- 올리는 법(1차, 사람이 WSL에서): 표본 CSV를 `manifests/input/`에 올리고 실행 입력으로 `rqa-collect`를 시작한다(받은 06 §3-1의 `aws s3 cp` → `aws stepfunctions start-execution --name <run_id>`). 에이전트는 실행하지 않는다.

### 5.2 상태 정의

| # | 상태 | 종류 | 입력 → 출력 | Retry | Catch |
| --- | --- | --- | --- | --- | --- |
| ① | `Targets` | Task `rqa-collect-targets` | 실행 입력 → `{run_id, targets_key, sources:[{source, n}], expected_count}`. 대상 목록은 `staging/crawl/run_id=…/targets.json` | 2회, 2초·2배 | 실패 → `Fail`(result_code `COLLECT_FAILED`) |
| ② | `Discover` | Map(inline, `ItemsPath $.sources`, MaxConcurrency 8) → Task `rqa-collect-discover` | 출처 1개 → `{source, items:[문서 항목], status}` | 3회, 5초·2배·지터 | `States.ALL` → Pass `{source, status: FAILED, items: []}`(다른 출처 계속) |
| ③ | `Download` | Map(inline, 출처별 묶음) 안에 Map(`MaxConcurrencyPath $.max_concurrency`) → Task `rqa-collect-download` | 문서 항목 1개 → 결과 항목 1개 | 3회, 5초·2배·지터(`Lambda.ServiceException`·`Lambda.TooManyRequestsException`·`States.Timeout`만) | `States.ALL` → Pass `{doc_id, status: ERROR, reason: lambda_error}` |
| ④ | `Finalize` | Task `rqa-collect-finalize` | ③ 결과 전부 → `{manifest_key, n_items, counts, result_code}` | 2회 | 실패 → `Fail` |
| ⑤ | `ShouldIngest` | Choice | `n_items > 0 && start_ingest && !dry_run` → ⑥, 아니면 `Succeed` | — | — |
| ⑥ | `StartIngest` | Task `arn:aws:states:::states:startExecution.sync:2` → `rqa-ingest` | `{manifest_key}` → 적재 결과 | 2회 | 실패해도 수집 결과는 유지. 실행은 `Fail`(result_code는 적재 쪽 값) |

- [1차] 규모(50건)라 Distributed Map을 쓰지 않는다(제안). Q04에서 같은 상태 이름으로 Distributed Map + `ItemBatcher` + `ResultWriter`로 바꾼다(14.1절).
- 동시 수: ③ 바깥 Map은 출처 단위, 안쪽 Map은 `rate_limit.max_concurrency`. 요청 간격은 다운로드 Lambda가 지킨다(9.1절). 실행 동시 수 상한은 CDK context `map_concurrency`(받은 P02).
- "오류 없이 0건" 방지: ④가 `discovered < expected_count`면 `COLLECT_FAILED`가 아니라 부분 실패로 표시(`counts.partial = true`)하고 빠진 행을 `NOT_FOUND`로 만든다(수집-R9, 대응표 S1).

### 5.3 실행 결과 코드

| result_code | 조건 |
| --- | --- |
| `OK` | ④ 완료. `ERROR`·`QUARANTINED`가 있어도 문서 단위 실패면 `OK` + `counts` |
| `COLLECT_FAILED` | ① 또는 ④ 실패, 또는 출처 절반 이상 `FAILED` |
| `LOCKED` | (적재 쪽 값) 적재 잠금으로 거부 |

- 레지스트리 실행 요약에는 `LOAD_HELD`·`LOAD_FAILED`도 올 수 있다(받은 03 §2.2, 운영-R16). 전체 집합은 `04-data-model.md`.

## 6. Lambda 4개 [1차]

근거: 받은 06 §4 · 받은 12 #8 · 받은 05 §3.5. 구현 작업: P02(C6). 공통: Python 3.12, ARM64, `rqa_common`(envelope·logging·enums), 실행 역할 `rqa-collect-lambda`(→ `13-infra-security-ops.md`). 문서 1건 = JSON 로그 1줄(13절).

### 6.1 `rqa-collect-targets`

| 항목 | 내용 |
| --- | --- |
| 하는 일 | `sources.yaml` 검사 → 입력 CSV 행과 문서 행 결합 → 문서 항목 목록 |
| 결합 규칙 | CSV 행 `url`이 문서 행 `url`과 같으면 그 문서 행. 아니면 4.3절 규칙으로 임시 문서 행 |
| 문서 항목 | `{doc_id, source, site_code, url, kind, formats, fetch_browser, api_kind, backfill_versions, expected_clauses}` |
| `expected_count` | 입력 행 수(= 결과 CSV 행 수 기대값) |
| 오류 | 스키마 위반·모르는 `site_code` → 예외(실행 실패) |

### 6.2 `rqa-collect-discover`

| 출처 종류 | 하는 일 | 단계 |
| --- | --- | --- |
| `api.kind = law`·`admrul` | 국가법령 Open API로 현행판·연혁(`backfill`이면 모든 판)과 시행일자·공포(발령)일자·공포번호·제개정구분·폐지일자 읽기. 인증값은 Secrets `rqa/law-api`, URL 로그 마스킹 | 1차 |
| `api.kind = ecfr` | eCFR API로 현행·시점 지정 조회(`backfill`이면 `backfill.versions`의 날짜) | 1차 |
| 그 밖(HTTP) | 문서 항목을 그대로 넘김. `robots.txt`를 실행당 1번 읽어 Disallow면 항목에 `skip: robots_disallow` | 1차 |
| `fetch.browser = true` | 항목에 `skip: manual_required` → 결과 `status=BLOCKED`, `check_needed` 비움, 사람에게(12절) | 1차 |
| 허브·검색(`hub_match`·`hub_search`) | 1차 처리 미정(17절 열린 질문 1) | — |
| Playwright 목록 탐색 | 목록 페이지 → URL만 | 2차 Q03 |

- 출력 항목에 API 값을 `api_fields`(dict)로 붙여 다운로드 Lambda가 날짜 근거 `api_field`로 쓴다.

### 6.3 `rqa-collect-download` (문서 1건 = 호출 1번)

입력: `{run_id, trigger, doc_id, source, site_code, url, kind, formats, api_fields}`(예는 받은 06 §4-3).

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 건너뛰기 | `skip`이 있으면 바로 결과만 만들고 기록 |
| 2 | 간격 | 같은 호스트 마지막 요청 시각(Lambda 메모리) 기준 `min_interval_s` 대기. 컨테이너가 바뀌면 처음 1건은 대기 없음([1차] 허용, [2차] 호스트 상태 표, 14.2절) |
| 3 | 연결 | TCP `connect_timeout_s` 안에 안 되면 `BLOCKED`(reason `connect_timeout`) |
| 4 | 조건부 요청 | 레지스트리 `LATEST`의 `etag`·`last_modified`로 `If-None-Match`·`If-Modified-Since`. 304 → `UNCHANGED` |
| 5 | 받기 | `allowed_domains` 밖으로 리다이렉트되면 중단(`QUARANTINED`, reason `domain`). 404 → `NOT_FOUND`, 그 밖 4xx·5xx는 재시도 뒤 `ERROR` |
| 6 | 차단 | 최종 주소나 본문 앞 4KB에 `block_patterns` 일치 → `BLOCKED`, `check_needed=crawl_suspect`, 저장 안 함, 날짜 안 씀 |
| 7 | 파일 검사 | 8.1절 |
| 8 | 해시 | `file_sha` = 바이트 sha256 hex. `content_hash` = 7.1절 정규화 텍스트 sha256 hex. 스캔본·텍스트 없음이면 `content_hash = file_sha`, `hash_basis = file` |
| 9 | 판정 | 7.2절 |
| 10 | 날짜 | 10절 모듈 호출(승인된 `date_rules`만) → 임시 버전 키(8.3절) |
| 11 | 기록 | `raw/` + `.meta.json`(8.2절) → 레지스트리 트랜잭션(7.3절) → 결과 행(11절) |

- 출력(= 매니페스트 항목 재료, `manifest` 칸 이름 그대로 → `05-contracts.md`): `source, doc_id, url, s3_key, meta_key, mime, file_sha, content_hash, prev_content_hash, change_type, version_id_provisional, version_basis_provisional, action, doc_status, needs_ocr, ai_assisted, kind, status, reason`.
- 앱 오류(받기 실패 등)는 예외로 던지지 않고 `status`로 돌려준다(문서 하나 실패가 전체를 멈추지 않음, 수집-R4). Retry는 Lambda 자체 오류에만 걸린다.
- 메모리 1,024MB · 제한 시간 120초 · `/tmp` 2GB 시작값(추정).

### 6.4 `rqa-collect-finalize` (매니페스트 작성자 — 받은 12 #8)

| 항목 | 내용 |
| --- | --- |
| 매니페스트 | `change_type ∈ {NEW, CHANGED}` 이고 `kind = regulation`인 항목만 → `manifests/{run_id}.json`. `contracts/manifest.schema.json`으로 검사한 뒤 쓰기(수집-R6) |
| `schema_version` · `target_account` | `"1.0"` · 실행 입력 값을 최상위에 넣음(적재 SF가 다시 비교). `target_account`는 받은 04 §1에 선택 필드로 이미 있다 |
| 실행 요약 | 레지스트리 `PK=RUN#{run_id}, SK=META`에 `counts{discovered,new,changed,unchanged,quarantined,blocked,not_found,error}`·`result_code`·`finished_at`. `PK=RUN, SK=LATEST`에 `run_id` |
| 빠진 행 | 입력 행 중 결과가 없는 것은 `NOT_FOUND` 결과 행을 만든다 |
| 출력 | `{manifest_key, n_items, counts, result_code}` |
| 권한 | `manifests/*` 쓰기 — `rqa-collect-lambda`(원문은 SF ResultWriter가 쓴다고 했으나 이 설계는 Lambda, 받은 12 #8) |

## 7. 판정 규칙 [1차]

근거: 받은 06 §5 · 받은 03 §2.1·§2.2·§2.3. 구현 작업: P02(C4·C5).

### 7.1 내용 해시 정규화(제안)

| 형식 | 해시용 텍스트 |
| --- | --- |
| API XML | 조문 본문 요소 텍스트를 문서 순서로 |
| HWPX | ZIP 안 `Contents/section*.xml`의 텍스트 노드 |
| PDF | pdfplumber 쪽별 텍스트 |
| HTML | `<script>`·`<style>`·`<nav>` 뺀 보이는 텍스트 |
| HWP5 | 해시 = `file_sha`([1차]), [2차]에 kordoc 텍스트 |

- 공통 순서: NFKC → `strip_patterns` 제거 → 공백류 하나로 → 앞뒤 공백 제거. 이 텍스트는 변경 감지에만 쓰고, 검색용 조항은 적재에서 원본을 다시 파싱한다.
- 해시 정규화는 출처별 설정(`hash.mode`·`strip_patterns`)으로 빠져 있어야 한다(받은 P02 리뷰 포인트).

### 7.2 판정 표

| 순서 | 조건 | `status` | 레지스트리 | 매니페스트 |
| --- | --- | --- | --- | --- |
| 1 | `skip: manual_required` / `robots_disallow` / 연결 실패 / 차단 패턴 | `BLOCKED` | `SK=DOC` 항목 `last_status` 갱신만 | 안 넣음 |
| 2 | 404 | `NOT_FOUND` | 위와 같음 | 안 넣음 |
| 3 | 재시도 뒤 받기 실패 | `ERROR` | 위와 같음 | 안 넣음 |
| 4 | 파일 검사 실패(8.1절) | `QUARANTINED` | 판 항목을 만들지 않고 `last_status=QUARANTINED` | 안 넣음 |
| 5 | 304 또는 `content_hash == LATEST.content_hash` | `UNCHANGED` | `url`·`etag`·`last_modified`·`last_checked_at`만 갱신 | 안 넣음 |
| 6 | `LATEST` 없음 | `NEW` | 판 추가 + `LATEST` | 넣음 |
| 7 | `LATEST`와 해시 다름 | `CHANGED` | 판 추가, `LATEST`는 더 새 버전일 때만 | 넣음 |

- `REVISED`·`EDITORIAL`은 적재가 확정한다. [1차]는 Map B가 없으므로 `CHANGED` 그대로 둔다.
- `kind ≠ regulation`이면 5~7을 계산하되 판 항목 대신 `RES#…` 결과 행만 남긴다(판·KB·그래프 대상 아님, 수집-R10).
- 레지스트리 `status` 값과 결과 CSV `status` 값 대응: `FAILED` → `ERROR`(제안).

### 7.3 레지스트리 트랜잭션 (수집-R6)

| 항목 | 키 | 조건 |
| --- | --- | --- |
| 판 추가 | `PK=DOC#{source}#{doc_id}`, `SK=VER#{version_id_provisional}#{content_hash}` | `attribute_not_exists(SK)` — 이미 있으면 오류가 아니라 중복 |
| `LATEST` | `SK=LATEST` | `attribute_not_exists(SK) OR version_id < :new`(더 새 버전일 때만) |
| 결과 행 | `SK=RES#{run_id}#{site_code}` — 속성은 CSV 칸 + `row_status`(CSV `status` 값, GSI1에 안 들어가게 이름만 다름) + `linked_sk` + `res_run_id`(GSI2) | 무조건 덮어쓰기 |
| 문서 상태 | `SK=DOC` — `last_status`·`last_checked_at`·`last_run_id` | 무조건 덮어쓰기 |

- 판·`LATEST`·문서 상태·결과 행의 `PK`는 모두 `DOC#{source}#{doc_id}`(받은 03 §2.1). 실행 요약만 `PK=RUN#{run_id}`.
- 한 `TransactWriteItems`로(반쯤 기록된 상태 없음). 판 항목 칸: `file_sha, content_hash, version_id, version_basis, version_label, published_at, effective_at, doc_status, status, url, etag, last_modified, s3_key, meta_key, run_id, fetched_at` + 날짜 칸(10.7절). 칸 전체 정의는 `04-data-model.md`.
- `version_id`가 적재에서 확정돼 바뀌어도 `SK`는 다시 쓰지 않는다. 확정 값은 `version_id` 속성에 둔다(받은 03 §2.1, 판 순서는 `valid_from`·`version_id` 속성).

## 8. 파일 검사 · 사이드카 · 버전 키 [1차]

근거: 받은 06 §6~§8 · 받은 12 #19 · 받은 03 §1·§6. 구현 작업: P02(C4).

### 8.1 파일 검사 (수집-R8)

| 검사 | 방법 | 실패하면 |
| --- | --- | --- |
| 실제 형식 | 앞 바이트: `%PDF` · ZIP `PK\x03\x04`(HWPX) · OLE `D0 CF 11 E0`(HWP5) · `<?xml` | 격리 |
| HTML 위장 | Content-Type `text/html`인데 기대 형식이 아님, 또는 앞 1KB에 `<html`·`<!DOCTYPE` | 격리(reason `html_disguise`) |
| 크기 | `size.min_bytes`·`max_bytes` | 격리 |
| 열림·암호 | PDF 열기·쪽 수·암호, HWPX 압축 해제 | 격리 |
| 압축 폭탄 | 해제 합계 > `unzip.max_bytes` | 격리 |
| 스캔본 | 쪽당 글자 수 < `scan.min_chars_per_page`인 쪽이 있으면 `needs_ocr=true` | 표시만(1차는 적재에서 검토 처리) |
| 같은 문서인가 | 제목 유사도 | 2차 |
| DRM·오류 응답이 문서 확장자로 저장 | 위 형식·열림 검사로 잡힘 | 격리(이전 판으로 넘어가지 않음, 적재-R18) |

- 격리 경로: `raw/_quarantine/{run_id}/{source}/{doc_id}/{file_sha}.{ext}` + `.reason.json`(`{checks, reason, url}`). 수명 주기 30일 삭제(→ `13-infra-security-ops.md`).
- 파일 경로·URL을 입력으로 받는 코드는 작업 폴더·허용 호스트 안인지 검증한다(`AGENTS.md` 2절).

### 8.2 원문·메타 사이드카 (수집-R8)

- 원문: `raw/{source}/{doc_id}/{file_sha}.{ext}` — 덮어쓰기 없음(같은 파일 = 같은 경로). 원문 경로에는 버전을 넣지 않는다.
- 사이드카: `raw/{source}/{doc_id}/{file_sha}.meta.json`. 칸:

| 칸 | 내용 |
| --- | --- |
| `url` · `final_url` | 요청 주소 · 리다이렉트 끝 주소 |
| `http` | `{status, content_type, etag, last_modified, length}`. 손으로 받은 파일은 `null` |
| `fetched_at` · `run_id` · `trigger` | 받은 시각 · 실행 · 실행 종류 |
| `collector` | `{stage, version, image}`. `stage` 값: `api`·`download`·`manual`·`playwright`(2차)·`harness`(2차) |
| `ai_assisted` | bool |
| `checks` | `{signature, pages, encrypted, scan_pages}` |
| `version_provisional` | `{version_id, version_basis, version_label}` |
| `dates` | `{effective_date, date_basis, date_snippet, confidence}` |
| `license` · `attribution` | `sources.yaml` 값(3.4절) |

- 원문 `raw/`·`parsed/`·`curated/`는 S3에만 둔다. 테스트 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만(`AGENTS.md` 7절).

### 8.3 버전 키 규칙 (수집-R5 · 받은 12 #19)

| 순위 | `version_basis` | 날짜 출처 | 예 |
| --- | --- | --- | --- |
| 1 | `effective` | 시행일(부칙 시행일, coming into operation) | `2024-08-01` |
| 2 | `issue` | 공포·발행일 | FDA 가이던스 발행일 |
| 3 | `label` | 출처 표기에서 날짜를 얻은 경우(Rev.2, 제2024-30호, TRS 호수에 딸린 날짜) | — |
| 4 | `collection` | 수집일(KST `YYYY-MM-DD`). 시점 질의에서 제외(받은 12 #19) | `2026-12-04` |

- 형식 `version_id = YYYY-MM-DD`. 같은 문서·같은 날짜에 다른 `content_hash`가 오면 `.r2`, `.r3`…(조용한 정정). [1차]는 자동으로 붙이고 결과 행 `check_needed=same_date_review`(제안). [2차]는 검토 승인 뒤에만 붙인다(14.2절).
- 수집은 임시(`*_provisional`), 적재(Map A)가 본문 날짜로 확정한다(→ `07-parse-ingest-kb.md`).
- `version_label`은 판 표기 원문 그대로(`제2024-30호`, `Rev.2`).

## 9. 외부 사이트 예절 [1차]

근거: 받은 06 §1-1·§4-3·§15 · 받은 13 §6(A11) · 받은 P02 · `AGENTS.md` 7절.

### 9.1 요청 간격 · User-Agent · 도메인

| 항목 | 규칙 |
| --- | --- |
| 요청 간격 | 기본 0.4초. robots `Crawl-delay`가 더 크면 그 값(최대 60). FDA 60초·실행당 15건(2차) |
| 동시 수 | 출처 안 `rate_limit.max_concurrency`(기본 1) |
| User-Agent | `sources.yaml`의 `user_agent` 값만 사용. 연락처는 placeholder(공개 리포) |
| 도메인 | `allowed_domains` 밖 리다이렉트는 중단(`QUARANTINED`, reason `domain`) |
| 수집 페이지 | 신뢰 불가 입력. 페이지 안 지시문을 따르지 않는다 |
| 로그인·CAPTCHA | 받지 않는다(수집-R9). 그 행은 `BLOCKED` |

### 9.2 robots

| 규칙 | 내용 |
| --- | --- |
| 기본 | `robots.respect: true`. Disallow는 예외 없이 `BLOCKED(robots_disallow)`(받은 13 §6 A11) |
| 읽는 때 | `rqa-collect-discover`가 실행당 1번 읽고 항목에 `skip: robots_disallow` |
| 예외 | Q02 이후, `robots_override: true` + `reason`을 PR로만. 예외 건수를 결과·보고서에 남긴다 |

### 9.3 연속 실패와 자동 테스트

- 같은 호스트 연속 실패 시 남은 요청 생략 규칙은 [2차] Q02(14.2절). [1차]는 `BLOCKED`·`ERROR`로 문서 단위 기록만.
- 자동 테스트(`tests/unit` 등)는 네트워크를 막고 저장된 HTML·JSON 픽스처만 쓴다. 규제 사이트는 부르지 않는다. 실사이트 호출은 `tests/live`에서 사람이 수동으로(기본 실행에서 제외, 표시만. 받은 P02). P02는 기관별 1건씩 받는 수동 스크립트를 `tests/live/`에 두고, 시험은 머지 뒤 사람이 WSL에서 한다(P09).

## 10. 날짜 식별 모듈 [1차]

근거: 받은 06 §9(수집-R13·R14) · 받은 P03 · 받은 13 §7. 구현 작업: P03(C3). 날짜는 코드가 정하고 LLM은 쓰지 않는다.

### 10.1 위치·인터페이스(제안)

- 모듈 `common/rqa_common/dates.py` — 수집 Lambda(임시)와 파싱 Lambda(확정)가 같은 코드를 쓴다. `common/`은 3.9 문법(받은 02 §3).

```python
def identify_dates(
    source_cfg: dict, doc_row: dict,
    *, api_fields: dict | None, page_html: str | None,
    text_head: str | None,        # 본문 앞 약 6,000자
    file_name: str | None, fetched_at: datetime, suspect_block: bool,
) -> DateResult
```

| `DateResult` 칸 | 뜻 |
| --- | --- |
| `enacted_date` · `effective_date` · `revised_date` · `published_at` · `version_label` | 날짜 칸(없으면 None) |
| `date_basis` | `api_field`·`text_effective`·`page_field`·`text`·`file_name`·`collection` |
| `date_snippet` | 읽은 글(원문 그대로, 최대 200자) |
| `confidence` | float. 설정 파일 값(시작값) |
| `check_needed` | 코드 목록(10.5절) |
| `candidates` | `{field, value, basis, snippet}` 전부(디버그·평가) |

### 10.2 근거 계층 (받은 06 기준 확인)

| 순위 | `date_basis` | 읽는 곳 | `confidence` 시작값(추정) | 처리 |
| --- | --- | --- | --- | --- |
| 1 | `api_field` | 법령·행정규칙·eCFR API 날짜 필드 | 0.95 | 그대로 |
| 2 | `text_effective` | 본문 앞 약 6,000자의 시행 문구 | 0.95 | 그대로 |
| 3 | `page_field` | 웹 화면 날짜 칸 | 0.9 | 그대로 |
| 4 | `text` | 그 밖 본문·표지 문서 날짜 | 0.8 | 발행일 칸으로 |
| 5 | `file_name` | 파일 이름 날짜(연도가 앞인 꼴만) | 0.7 | 노란 표시 |
| 6 | `collection` | 수집일 | 0.3 | 시행일 칸 비움 + `collection_only` |

- 칸마다 가장 높은 순위 근거 하나를 쓴다. `date_basis`·`confidence`는 `effective_date`를 고른 근거 기준(없으면 그다음 채운 칸)(제안).
- `confidence < 0.8`은 화면 노란 표시, 답에서는 "가능성"으로만.
- 비교 기준선(받은 06 기준): 이전 검증에서 본문 시행 문구 144/144, 파일 이름 6/13 일치 → 본문이 파일 이름보다 앞.
- `confidence` 값은 코드 상수가 아니라 설정 파일에 둔다(받은 P03 리뷰 포인트).

### 10.3 기관별 규칙표 (받은 06 기준 확인, 실제 화면은 `date_rules` 초안 작업 때 확인)

| 출처 | 제정일 | 시행일 | 개정일·판 | 비고 |
| --- | --- | --- | --- | --- |
| LAW | 연혁의 "제정" 판 | API 시행일자 | 공포일자·공포번호·제개정구분 | 폐지일자 → `doc_status=withdrawn`(→ `07-parse-ingest-kb.md`) |
| MFDS | 행정규칙 연혁 "제정" | API 시행일자(부칙 시행일) | 발령일자·발령번호. 게시판은 고시번호·고시일, 없으면 등록번호·등록일 | 행정규칙 API 우선 |
| FDA | First published(있으면) | — (가이던스는 시행일 개념 약함) | 화면 `Content current as of`, 표지 연월·Revision, 본문 `Document issued on` | Docket `Posted`는 새로 만듦 |
| EMA | First published | PDF 본문 `Date for coming into effect`, 화면 `Legal effective date` | 표지 날짜, `Document history Revision N` | |
| ICH | — | — | 목록 갱신 시각, PDF `Step 4 version dated`·`Adopted on` | R2·R3은 다른 규정이 아니라 판 |
| WHO | `First issued` | — | TRS 호수·Annex·연도, `Updated` | |
| EC | — | EudraLex 표지 `Deadline for coming into operation`(가장 늦은 것) | 관보 게재일 | |
| 기타(`OTH-*`) | — | — | — | 규칙 없음 → `pattern_missing` |

### 10.4 `date_rules` 형식과 승인 (수집-R14)

```yaml
date_rules:
  approved: false            # 사람이 결과 CSV·화면을 보고 PR로 true
  approved_by: null          # PR 번호(제안)
  fields:
    - {name: effective_date, where: page, selector: "<css>", label: "Legal effective date", basis: page_field}
    - {name: effective_date, where: text, regex: "Date (for|of) coming into effect\\s*:?\\s*(.+)", pick: latest, basis: text_effective}
    - {name: effective_date, where: api, field: "시행일자", format: "%Y%m%d", basis: api_field}
  history: {where: page, selector: "<css>", row: "Revision (\\d+)"}        # 2차(판 이력 화면)
  listing: {rows: {selector: "<css>", cols: {title: 1, date: 3, status: 6}, col_links: {pdf_url: 2}}}  # 2차
```

| 칸 | 값 |
| --- | --- |
| `name` | `enacted_date`·`effective_date`·`revised_date`·`published_at`·`version_label` |
| `where` | `api`·`page`([1차] 정적 HTML의 CSS 선택자, [2차] Playwright)·`text`(본문 앞)·`file_name` |
| `pick` | `first`(기본)·`latest`·`earliest` |
| `basis` | 10.2절 값 중 하나 |
| 승인 | `approved: false`인 출처는 날짜를 뽑지 않고 `pattern_missing`. 단 `api_field`는 API 필드라 승인 없이 사용(제안) |
| 초안·승인 흐름 | Claude가 화면을 보고 `approved: false` 초안 → 사람(동률)이 결과 CSV를 보고 PR로 `approved: true`(받은 13 §7). 실제 패턴을 지어내 `true`로 넣지 않는다(받은 P03). 에이전트는 사이트를 호출하지 않으므로 초안 작성 화면 확인은 사람이 WSL에서(P09 작업, → `14-delivery-plan.md`) |
| 승인 화면 | Q19(→ `11-web.md`). 결과는 여전히 PR로 `sources.yaml`에 반영 |

### 10.5 안전장치와 `check_needed` 코드 (받은 06 기준 확인)

| 장치 | 규칙 | 결과 |
| --- | --- | --- |
| 날짜를 만들지 않음 | 달력 검사, 1950-01-01 이후만. LLM이 낸 날짜는 쓰지 않음 | 버림 |
| 미래 날짜 | 수집일보다 뒤는 시행 문구(`text_effective`·`api_field` 시행일)일 때만 받음 | 버림 |
| 옛 판 이력 | 같은 글의 문서 날짜보다 앞선 시행 문구는 옛 판 이력 → 버림 | 버림 |
| 순서 모호 | `02-02-2025`처럼 일·월 순서를 모르는 꼴은 읽지 않음 | 버림 |

| `check_needed` 코드 | 조건 |
| --- | --- |
| `crawl_suspect` | `suspect_block=True`면 날짜를 쓰지 않음 |
| `collection_only` | 수집일까지 내려감 |
| `date_conflict` | 같은 칸에 순위 같은 근거가 다른 날짜(제안: 7일 넘게 차이) |
| `same_date_review` | 같은 날짜 다른 해시(8.3절) |
| `list_page` | `kind=list_page`면 날짜 하나로 답하지 않음 |
| `pattern_missing` | 승인 전·규칙 없는 출처 |
| `unsure` | 사유 요약 검증 UNSURE(2차 Q01) |

- 7개 코드는 `05-contracts.md`의 `check_needed` enum과 같다(빈 값 포함 8값).

### 10.6 저장

- 판 항목(레지스트리)에 `enacted_date, effective_date, revised_date, published_at, version_label, date_basis, date_snippet, confidence, check_needed[]` 저장. `date_basis`(어디서 읽었나)와 `version_basis`(무슨 날짜인가)를 둘 다 저장한다.
- `date_snippet`은 300자 상한(받은 03 §2.2 제안). 결과 행 `RES#…`에도 같은 칸(7.3절).

### 10.7 만들 단위 테스트 (`tests/unit/test_dates.py`, 예문은 구현 때 작성)

| 묶음 | 경우 |
| --- | --- |
| 근거 계층 | API 필드만 / 본문 시행 문구 + 파일 이름 날짜(본문이 이김) / 화면 칸만 / 아무것도 없음(`collection`). 6단계 각각 1개 이상 |
| 한국 문구 | "이 고시는 2024년 8월 1일부터 시행한다" / "공포한 날부터 시행한다"(공포일로) / 부칙 "다만, 제n조의 개정규정은 …부터 시행"(조항별 — 07로 넘김) |
| 영문 문구 | `Date for coming into effect: 25 August 2023` / `Deadline for coming into operation` 여러 개 → 가장 늦은 것 / `Document issued on` |
| 안전장치 | 1949년 날짜 / 수집일 뒤 발행일 / 문서 날짜보다 앞선 시행 문구 / `02-02-2025` / 차단 페이지 |
| 형식 | `2024.8.1.` · `2024. 8. 1.` · `20240801` · `1 Aug 2024` · `August 1, 2024` |
| 승인 | `approved: false` → `pattern_missing`, API 필드는 사용 |
| 코드 | `check_needed` 코드 7개 각각 1개 이상 |
| 계속 처리 | 날짜를 못 찾아도 다음 행을 계속 처리 |

## 11. 결과 CSV 만들기 [1차]

근거: 받은 06 §10(수집-R15) · 받은 04 §5 · 받은 03 §2.1·§2.2 · 받은 13 §1. 구현 작업: P03(C9). 칸 정의 정본은 `05-contracts.md`(18칸 · 순서 고정).

| 칸(순서) | [1차] 채우는 값 |
| --- | --- |
| 1 `site_code` · 2 `url` | 입력 행 그대로 |
| 3 `kind` | `regulation`·`list_page`·`not_a_regulation`·`version_of` |
| 4 `version_name` | 판 표기(`version_label`) |
| 5 `enacted_date` · 6 `effective_date` · 7 `revised_date` | `YYYY-MM-DD` 또는 빈 값(`collection`이면 `effective_date` 비움) |
| 8 `date_basis` · 9 `date_snippet` · 10 `confidence` | 10절. `confidence`는 소수 2자리 |
| 11 `is_current` | `LATEST`가 가리키는 판 + `doc_status = final` + `valid_to = 99991231`이면 `true` |
| 12 `status` | `NEW`·`CHANGED`·`UNCHANGED`·`QUARANTINED`·`BLOCKED`·`NOT_FOUND`·`ERROR` |
| 13 `reason_summary` · 14 `reason_quote` | **1차는 빈 값**(2차 Q01) |
| 15 `source_url` | 실제로 읽은 주소(`final_url`) |
| 16 `check_needed` | 코드. 여러 개일 때 잇는 법은 17절 열린 질문 2 |
| 17 `ref_enfc` · 18 `diff_vs_ref` | **항상 빈 값**. 비공개 참조 목록은 저장소에 없다(받은 13 §1) |

| 항목 | 규칙 |
| --- | --- |
| 저장 | 값은 레지스트리 `RES#{run_id}#{site_code}`에 저장. CSV는 요청 때 만든다(새 Lambda 없음, `rqa-web-api`가 만듦 → `11-web.md`) |
| 읽기 | 한 실행의 행은 GSI2(`res_run_id`, `site_code`) Query 1번(받은 03 §2.1) |
| `is_current` | 저장하지 않고 CSV를 만들 때 계산(받은 03 §2.2) |
| 공통 함수 | `common/rqa_common/collect_result.py`(제안): `rows_for_run(run_id) -> list[dict]` · `to_csv(rows) -> bytes`. 웹 API와 평가 스크립트가 같이 쓴다. 로컬 확인용 얇은 CLI는 P03이 이름을 정해 보고 |
| `ref_enfc` · `diff_vs_ref` 인자 | 참조 파일이 주어질 때만 채우는 선택 인자(받은 P03). 이 리포는 참조 파일이 없으므로 쓰지 않는다 |
| 행 단위 | 입력 행 1개 = CSV 행 1개. 기본은 가장 최근 실행(`RUN/LATEST`) |
| 파일 | UTF-8 **BOM 포함**(엑셀 한글), 줄바꿈 CRLF, RFC 4180 따옴표. 결과 행이 없으면 머리 행만 |
| API 경로 | `GET /api/collect/results.csv`(→ `05-contracts.md` · 구현은 P07). 이 문서 범위(P03)는 함수만 제공 |

## 12. 손으로 받은 파일 절차 [1차]

근거: 받은 06 §11 · 받은 13 §6(A10). 구현 작업: P02(C8) `ingest/collect/manual_put.py`.

| 항목 | 규칙 |
| --- | --- |
| 대상 | `fetch=manual`(OTH-CN · OTH-ASEAN) + Q03 전까지의 `fetch=browser` 행(받은 13 §6 A10). 안 받으면 그 행은 `BLOCKED`로 남는다 |
| 출처 표기 | `sources.yaml`의 `attribution`·`license` → `.meta.json`. 이용 조건을 확인 못 한 사이트의 원문은 S3에만 두고 저장소·화면 캡처로 내보내지 않는다 |
| 받지 않는 것 | 로그인·CAPTCHA가 필요한 페이지(수집-R9) |

| # | 할 일 | 명령·규칙 |
| --- | --- | --- |
| 1 | 사람이 브라우저로 파일을 받는다 | 로그인·CAPTCHA 필요 페이지는 받지 않는다 |
| 2 | 넣기 | `python ingest/collect/manual_put.py --doc-id <id> --source <SRC> --url <원 주소> --file <경로> [--run-id collect-YYYY-MM-DD-n] [--note "…"] [--emit-manifest]` |
| 3 | 스크립트가 하는 일 | 다운로드 Lambda와 **같은 함수**로 8.1절 검사 → 7절 해시·판정 → 10절 날짜 → 8.2절 원문·사이드카(`collector.stage = "manual"`, `trigger = "manual"`, `ai_assisted = false`, `http = null`) → 7.3절 트랜잭션 → 결과 행 |
| 4 | 매니페스트 | `--emit-manifest`면 NEW·CHANGED만 `manifests/{run_id}.json`으로 쓰고 경로를 출력. 같은 `--run-id`로 여러 파일을 넣고 마지막에 한 번(제안) |
| 5 | 적재 | `rqa-ingest`를 `{"manifest_key": "manifests/<run_id>.json"}`로 시작(사람이 로컬에서) |
| 6 | 기록 | `docs/worklog.md`에 어느 주소에서 받았는지(사람 이름 없이 날짜·주소·`run_id`) |

- 권한: 개발자 역할(`rqa-developer`)로 사람이 실행. `sts:GetCallerIdentity`가 `allowed_accounts`에 없으면 중단. 에이전트는 실행하지 않는다.
- 같은 함수를 쓰므로 `manual_put.py`로 넣은 파일은 다운로드 Lambda로 받은 파일과 같은 사이드카·레지스트리 모양이어야 한다(수용 기준).

## 13. 관찰 [1차]

- CloudWatch 기본 로그만. 문서당 JSON 한 줄 `{run_id, source, doc_id, stage, status, reason, file_sha, ms}`. 지표·알람·대시보드는 2차(14.6절).
- 확인 쿼리(Logs Insights, 제안): `fields source, status | stats count() by source, status`.
- API URL의 인증값은 로그에서 마스킹(6.2절).

## 14. 2차 [2차]

### 14.1 구조 변경 (Q04)

근거: 받은 06 §13 · 받은 13 §8.

| 항목 | 1차 | 2차 |
| --- | --- | --- |
| ③ 다운로드 | inline Map | Distributed Map(`ItemReader` S3 JSON, `ItemBatcher`, `ToleratedFailurePercentage` 시작값 20(추정)) + `ResultWriter` → `staging/crawl/run_id=…/` |
| 실행 시작 | 수동 | EventBridge Scheduler `rqa-collect-daily`, 새벽 1회(`Asia/Seoul`), 실행 이름 `collect-YYYY-MM-DD`(같은 이름 거부), 재시도 2회. **기본 꺼짐**, 비용을 잰 뒤 켠다 |
| 범위 | 표본 50 | 247건 전체(날짜 식별·결과 CSV). 조항 적재는 `kind=regulation`만 |
| 주기 | — | `cycle` + 레지스트리 `last_checked_at`로 탐색 단계에서 거름 |
| 운영 알림 | — | SNS 운영 토픽(실패·부분 실패만). 개정 알림은 적재 SF(→ `07-parse-ingest-kb.md`) |
| 이력 | — | 3차 R03(S3 Tables `crawl_history`) |

- 247건 전체 수집과 Scheduler는 비용을 잰 뒤 켠다(받은 13 §8).

### 14.2 가짜 개정·차단 대응 전부 (Q02, 문턱값 = 시작값)

근거: 받은 06 §15(수집-R10) · 받은 P10 Q02 · 받은 13 §6 A11.

| 상황 | 규칙 | 결과 |
| --- | --- | --- |
| 차단·점검 페이지 | `block_patterns`(1차) + 이전 본문 ≥ 2,000자인데 새 본문 < 20%면 새 판 없음. 형식을 바꾼 첫 실행만 `content_verified` 예외 | `BLOCKED`, 재시도·새 판 없음 |
| 목록·허브가 하루 빠졌다 돌아옴 | 현재 판과 해시가 다르면 과거 판 중 같은 `content_hash`를 먼저 찾아 그 판으로 되돌림 | `UNCHANGED`, 알림 없음 |
| 판 표기 같고 본문만 바뀜 | 새 판을 만들지 않고 새 본문을 `review/`에 보관 → 검토함 `same_label_changed`. 승인되면 `.r2` 판 | 검토 |
| 매일 바뀌는 목록 | `kind: list_page`는 판·KB·그래프·알림 대상 아님 | 레지스트리만 |
| 공식판 ≠ 현행본(eCFR 연간판) | 현행 시행일이 더 늦으면 검토함(S1에 CFR이 있을 때만) | 검토 |
| 해시 흔들림 | `hash.mode: rows`(표 화면: `wait_for` 뒤 행 정렬 텍스트). PDF는 파일 해시가 달라도 텍스트 같으면 `UNCHANGED` | — |
| 같은 호스트 연속 실패 | 연속 2회(안내 페이지·429·연결 실패, 403 제외)면 그 실행 남은 요청 생략 + 생략 기록(DynamoDB 호스트 상태 `PK=HOST#{host}`(제안), `SK=STATE`, 받은 03 §2.1). 본문 200자 미만이면 브라우저로 다시 | 생략 |
| robots.txt | 기본 따름. 다른 길이 없을 때만 `robots_override: true` + `reason`을 PR로. 예외 건수를 결과·보고서에 | — |
| 허브(목록) 페이지 | 실행당 1번 읽고 `raw/`에 저장 안 함. 매칭 0건이면 실패가 아니라 검토함 `hub_mapping_missing` | 검토 |
| 첨부 | 키 `{doc_id}#{기관 파일 ID}`(레지스트리 SK `ATT#{기관 파일 ID}`), 받은 첨부는 다시 안 받음 | — |
| 요청 간격 | 기본 0.4초, Crawl-delay가 크면 그 값(최대 60). FDA 60초·실행당 15건 | — |
| 막힌 호스트 재시도 | 6 → 12 → 24 → 48 → 72시간 뒤 1건씩 | 3차 R04 |
| 폐지 | 목록에서 3회 연속 사라지면 `WITHDRAWN` 후보 → 검토함 | 검토 |
| 출처별 | 법령: 판 주소(`admRulSeq`) 아닌 현행 주소(`admRulId`), `[별표 N]`만 받고 `[별지 서식]` 제외 · 식약처 게시판: 법령 API 먼저, 첨부 중 "이전 이력" 제외 · FDA: 처음부터 Playwright, "내보내기" 버튼 화면 피함 · EMA: 판 날짜는 서버 Last-Modified · WHO: `/sorry` 패턴, IRIS는 REST 또는 브라우저 | — |

- 문턱값을 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다.
- 증거: 규칙별 단위 테스트 · 표본 재실행 시 가짜 새 판 0(받은 P10 Q02).
- 해시 되돌림 쓰기는 `Query begins_with(SK,'VER#')`(받은 03 §2.3).

### 14.3 브라우저 수집 (Q03)

근거: 받은 06 §14 · 받은 P10 Q03.

| 항목 | 규칙 |
| --- | --- |
| Playwright Lambda | 컨테이너(ARM64, Chromium + 한글 폰트 — FDA headless 크래시 대응) `rqa-collect-browser`(제안). 목록·JS가 필요할 때만. 메모리 2GB → 실패 시 4GB |
| `fetch.*`·`match.*` | `wait_for` 뜬 뒤 읽기, `main_link`로 본체 링크, `link_pattern`·`attach_pattern`으로 첨부 고르기(EMA "View") |
| 새 URL | `sources.yaml` PR 후보로만(자동 반영 없음) |
| 증거 | 브라우저 필요 기관 1건씩 자동 수집 |

### 14.4 Harness 수집 에이전트 (Q05)

근거: 받은 06 §14 · 받은 13 §4 · 받은 P10 Q05.

| 항목 | 규칙 |
| --- | --- |
| 조건 | 원문의 날짜가 붙은 배포 성공 조건은 "CDK 배포를 한 번 해 보고 되면"으로 읽는다(받은 13 §4). 의존 Q03 |
| AI 보완 순서 | ① HTTP 직접 → ② Playwright 셀렉터 → ③ Harness 수집 에이전트 + Browser가 URL·날짜·셀렉터 후보만 JSON으로 반환(쓰기 권한 0) → ④ 다운로드 Lambda가 허용 도메인·형식 검사 뒤 다시 받기 → ⑤ 실패·로그인·CAPTCHA면 `FAILED` + 알림 |
| Harness 호출 | `arn:aws:states:::bedrockagentcore:invokeHarness`(Request Response만, Task 최대 15분, 반환은 마지막 답 텍스트). 지시문에 JSON 한 덩어리 답 고정, 제한 시간 15분 이하. SF 역할에 InvokeHarness + InvokeAgentRuntime(수집-R11, 받은 06 기준) |
| 신뢰 | 수집 페이지는 신뢰 불가 입력. 지시문을 따르지 않고 허용 도메인만 연다. `ai_assisted=true`는 `manual`과 구분 표시 |

### 14.5 사유 요약 (Q01)

근거: 받은 06 §16(수집-R15) · 받은 P10 Q01. 의존 P03.

| 단계 | 규칙 |
| --- | --- |
| 재료 | ① 기관이 쓴 개정 이유(법령 API 제·개정 이유, EMA Document history 설명, FDA 표지 개정 메모) ② 판이 2개 이상이면 `meta.clause_change` 요약을 판 단위로 모음(→ `07-parse-ingest-kb.md` Map B) ③ 둘 다 없으면 빈 값 |
| 생성 | LLM(`/rqa/models/compose` 계열, 제안: 별도 키 `/rqa/models/reason`) 1~2줄 + `reason_quote` |
| 인용 대조 | `reason_quote`가 원문에 글자 그대로 없으면 버리고 한 번만 다시. 8자 미만 인용 거부 |
| 검증 | 다른 호출에 원문 구절 + 요약만 → `CORRECT`·`WRONG`·`UNSURE`. WRONG 버림, UNSURE → `check_needed=unsure` |
| 신구조문 대비표 | 현행 본문이 아니라 변경 정보로만(적재-R18) |
| 실행 위치 | 적재 SF의 abox-load 뒤 — 날짜는 코드, 요약만 LLM |
| 프롬프트 | `prompts/`에 명세(역할·입력·규칙·출력 JSON `{summary, quote}`·금지: 날짜 생성) |
| 증거 | 인용 대조 통과율 측정값 · WRONG은 버려지고 UNSURE는 `check_needed=unsure` |

### 14.6 관찰·알람·패턴 승인 화면

근거: 받은 06 §17(수집-R9) · 받은 P10 Q19.

| 알람 | 조건 시작값(추정) |
| --- | --- |
| 신선도 | `freshness_hours > 48` |
| 탐색 급감 | 지난 실행 대비 50% 넘게 감소 |
| 기대 건수 | 탐색 < S1 고정 목록 |
| 실패·격리 | > 0 |
| AI 보완 반복 | 같은 출처 3회 연속 |
| SF·Scheduler 실패 | 기본 지표 |

- 지표(EMF, 차원 `source`): `discovered, new, changed, unchanged, failed, quarantined, blocked, ai_assisted, download_ms, bytes, freshness_hours`. 스택은 `RqaObservability`(→ `13-infra-security-ops.md`).
- 패턴 승인 화면(Q19, 의존 Q15)은 → `11-web.md`. 화면에서 승인하면 PR 후보가 만들어지고, 승인 결과는 여전히 PR로 `sources.yaml`에 반영한다.

## 15. 3차 (이름·증거만) [3차]

근거: 받은 06 3차 절 · 받은 14 §1. 3차는 설계가 없으므로 2차가 끝난 뒤 새로 정한다(받은 13 §1).

| ID | 이름 | 증거(받은 14) | 의존 |
| --- | --- | --- | --- |
| R01 | 후보 탐색(S3 단계): `sources.yaml` `discovery` 칸 · `meta.source_candidate` · `topics.yaml` 관련도. 웹 검색은 AgentCore Web Search(X05) 또는 출처별 목록 화면 | 후보 10건 이상이 검토함에 뜨고, 승인한 후보가 `sources.yaml` PR로 나감(자동 반영 없음) | Q05·Q15 |
| R04 | 막힌 호스트 시간 간격 재시도: 6 → 12 → 24 → 48 → 72시간, 1건씩 | 호스트 상태 표에 재시도 시각, 시험 입력으로 단계별 동작 | Q02·Q04 |
| R05 | 개정 중요도: `clause_change`를 규칙 + LLM으로 높음·보통·낮음 분류 → 알림·영향 화면 | 판정 근거(인용) 첨부 · 표본 20건 사람 대조 정밀도 기록 | Q08·Q09 |

- R03(S3 Tables `crawl_history`)·R02(A2A)는 이 문서에서 이름만 가리킨다(→ `14-delivery-plan.md`).

## 16. 구현 순서와 골든셋

### 16.1 PR 단위 → 작업 ID

근거: 받은 06 "1차·2차 구현 순서" · 받은 P02 · 받은 P03 · 받은 P10. 브랜치·PR 이름은 `CONTRIBUTING.md`를 따른다(예 `feat/p02-collect`, 대상 `develop`).

| 받은 PR | 내용 | 작업 ID | 의존 |
| --- | --- | --- | --- |
| C1 | `config/sources.yaml` 골격 + 스키마 + 로더 `ingest/collect/config.py` + 테스트 | P02 | `05-contracts.md` |
| C2 | `eval/sample_s1.py` + 테스트 → 표본 대조 | P02 | C1 |
| C3 | `common/rqa_common/dates.py` + `tests/unit/test_dates.py` | P03 | C1 |
| C4 | 파일 검사·해시·판정 순수 함수 `ingest/collect/core.py`(AWS 없이) | P02 | C1 |
| C5 | 레지스트리·S3 기록 `ingest/collect/store.py`(트랜잭션) + moto 테스트 | P02 | C4 |
| C6 | Lambda 4종 핸들러 `ingest/collect/handlers/*.py` | P02 | C3~C5 |
| C7 | `rqa-collect` ASL `ingest/collect/statemachine.asl.json` + IngestStack 수집 부분 | P02 | C6 |
| C8 | `ingest/collect/manual_put.py` | P02 | C4·C5 |
| C9 | `common/rqa_common/collect_result.py` + CSV 테스트 | P03 | C5 |
| C10 | 표본 50건 실행·결과 정리(`docs/worklog.md`) | 사람 실행(P09 배포 뒤) | 전부 |
| C11 | 다운로드 Map → Distributed Map + ResultWriter, 247건 | Q04 | P03 · Q02 |
| C12 | 가짜 개정·차단 규칙 1개씩(차단 20% → 해시 되돌림 → `same_label` → 호스트 상태 → `robots_override` → 허브·첨부) + 단위 테스트 | Q02 | P02 |
| C13 | Playwright Lambda 컨테이너 + `fetch`·`match` 칸 | Q03 | P02 |
| C14 | Harness 수집 에이전트 + SF `invokeHarness` 분기 | Q05 | Q03 |
| C15 | Scheduler + `cycle` 거름 + SNS 운영 알림 | Q04 | P03 · Q02 |
| C16 | EMF 지표·알람 | Q04 후속(2차 관찰, 14.6절) | — |
| C17 | 사유 요약 + 인용 대조 + 검증 호출 | Q01 | P03 |
| (받은 06 §17) | 패턴 승인 화면 | Q19 | Q15 |

- C11~C17을 받은 P10의 Q 항목에 맞춘 것은 이 기준선의 정리다. C15·C16의 Q 번호는 받은 P10에 정확한 짝이 없다(17절 확인 필요).
- P02 범위 밖: Playwright · Harness · Scheduler · 247건 전체 · 가짜 개정·차단 대응 전부 · 후보 탐색(S3 단계) · A2A · SQS·Pipes·SNS 알림 · S3 Tables 이력 · 날짜 식별·결과 CSV(P03) · 파싱(P04) · 적재 SF(P05)(받은 P02).
- P03 범위 밖: 사유 요약 · 패턴 승인 화면 · 개정 중요도 · 247건 전체 실행 설정 · `GET /api/collect/results.csv`(P07) · `date_rules` 실제 패턴을 지어내 `approved: true`로 넣는 것(받은 P03).
- 보고 4칸(한 일 / 못 한 일 / 설계와 다르게 한 곳 / 다음에 넘길 것)에 P02는 "P03이 읽을 레지스트리 필드 · P05가 읽을 매니페스트", P03은 "P07이 부를 함수 이름·인자 · P08 날짜 평가가 읽을 필드"를 적는다(받은 P02·P03).

### 16.2 골든셋과의 관계

근거: 받은 골든셋 v0.1 설명서 §2.2·§2.3·§4 · 받은 13 §7. 골든셋 채점은 → `12-eval.md`.

| 골든셋 파일 | 건수 | 이 문서와의 관계 |
| --- | --- | --- |
| `dates_gold_v0.1.csv` | 19 | 날짜 식별 평가의 정답. 판·상태·날짜가 같고 `basis`가 같은 자리면 일치. 수집일로 내려가면 "확인 필요". 2건(`PUB-LAW-015`·`PUB-MFDS-012`)은 `verified=draft`(웹으로 본문을 못 읽어 브라우저로 채움) |
| `changes_gold_v0.1.csv` | 6 | 변경 감지 정답(C01~C06). 기대 판정과 같으면 일치 |

| 변경 감지 | 기대 판정 | 수집 쪽 의미 |
| --- | --- | --- |
| C01 ICH Q1A~Q1E·Q5C(6건) | NEW_VERSION(대체) | 통합 Q1 새 판을 찾아 옛 판을 `SUPERSEDED`로. 목록에 아직 없음 → 새 판 탐색이 필요(`version_of` 후보) |
| C02 FDA BIMO | NEW_VERSION | 초안 → 최종본 |
| C03 약사법 시행규칙 · C04 약사법 | NEW_VERSION | 법령 개정 |
| C05 EMA 백신 임상 평가 | META_UPDATED | 부록만 추가, 본문 판 같음 |
| C06 EMA 어쥬번트 | UNCHANGED | `Last updated`만 바뀜 → 새 판으로 잡으면 오답(해시 정규화·`strip_patterns` 점검 사례) |

- 골든셋 정답은 사람이 원문으로 확인한 값이다. 수치(일치율)는 골든셋이 생긴 뒤에만 낸다(받은 13 §7). 없는 동안 P08은 형식·스크립트만.
- 날짜 골든셋 건수: 받은 13 §7과 받은 12는 "20건", 받은 골든셋 v0.1은 19건. 수치는 실제 파일 기준(19건)으로 쓴다.
- 날짜·변경 판정은 모두 2026-12-04 기준 정답이다(법령은 수시로 개정되므로 평가 전에 다시 확인, 받은 골든셋 §5).

## 17. 열린 질문 (사람이 정한다)

받은 문서끼리 어긋나거나 답이 없어, 우선순위 사슬로도 정해지지 않은 것. 이 문서는 정하지 않았다. 사람이 결정하면 `DECISIONS-NEEDED.md`에 올려 D-번호로 기록한다.

| # | 질문 | 선택지 · 영향 |
| --- | --- | --- |
| 1 | `fetch=hub_match`(38행, 표본 10)와 `hub_search`(34행, 표본 6)를 [1차] P02에서 어떻게 처리하나. 받은 06 §4-2는 `fetch.browser`·`api.kind`만 정의하고 허브 처리(§15)는 2차 칸이며, 받은 P02는 06의 2차 칸(가짜 개정·차단 대응 전부)을 이번 몫이 아니라고 한다. 그런데 표본 50행 중 16행이 허브·검색 경로다 | (가) P02에 최소 허브 처리를 넣는다 · (나) 1차는 `BLOCKED`(사유 `manual_required` 유사)로 두고 사람이 `manual_put.py`로 넣는다 · (다) Q02로 미룬다. 표본 실행 결과(수용 기준)와 `date_rules` 초안 범위가 바뀐다 |
| 2 | 결과 CSV `check_needed`는 받은 04 §5에서 enum 한 값(`""` 포함)인데, 받은 06 §10-1은 "코드 여러 개면 `;`로 잇기(제안)"라 한다. 계약을 바꾸지 않으려면 둘 중 하나여야 한다 | (가) 한 값만 쓰고 우선순위를 정한다 · (나) 계약에 덧붙이기(MINOR)로 구분자 허용 명시. 계약 변경이므로 코드 전에 사람이 정한다 |
| 3 | `sample_s1.py` 입력 인자 이름이 받은 06 `--input`과 받은 P02 `--in`으로 다르다. `must`·`swap` 목록 파일 형식도 이 리포에서는 `s1_sample.csv`의 `pick` 칸으로 대신할지 별도 CSV로 둘지 미정 | P02 작업에서 하나로 정하고 보고. 호환을 위해 둘 다 받는 방법도 가능 |
| 4 | `kind` 판정(`regulation`·`list_page`·`not_a_regulation`·`version_of`)의 "최소 규칙"이 받은 P03에는 언급만 있고 받은 06에는 입력 값 우선 말고 규칙이 없다. 응답이 입력 `kind`와 다를 때(받은 13 §3: 실제 값을 쓰고 `docs/worklog.md`에 남김) 무엇을 "실제 값"으로 볼지 기준이 없다 | 예: 해시가 매 실행 바뀌는 화면 → `list_page` 후보. 기준을 정하거나 `check_needed=list_page`로만 표시 |
| 5 | `contracts/sources.schema.json`은 받은 06이 "04에 추가 요청(제안)"한 새 계약 파일이다. "계약은 덧붙이기만"(`AGENTS.md` 7절) 규칙상 새 JSON Schema 계약을 추가해도 되는지 | (가) 추가를 승인한다(MINOR 덧붙이기) · (나) 계약이 아닌 로더 내부 검증(pydantic)으로 둔다 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 입력 목록 | 원본 247행 CSV(옛 코드), 입력을 저장소에 커밋 금지(받은 06 §2-2) | `config/targets_public.csv` 247행, `site_code = PUB-{출처}-{nnn}`. 표본은 저장소의 `config/s1_sample.csv` | 받은 13 §3 · D-016 |
| `site_code` 패턴 | `site_code_pattern` 예 `^FDA` | `^PUB-FDA-` 꼴 | `site_code`가 `PUB-…`로 바뀜(받은 13 §3) |
| `kind`·`doc_id` 출력 칸 | `sample_s1.py`가 비워 둠(받은 06 §2-2) | 입력의 `kind`(초안)를 그대로 옮기고 `doc_id` 칸은 없음 | 입력 CSV에 `kind`가 이미 있음(받은 13 §3) |
| 표본 파일 위치 | `1차 수집 대상.csv`를 `<path>`에서 읽음 | `config/targets_public.csv` → `config/s1_sample.csv` 대조 테스트 | 받은 13 §3 |
| `date_rules` 승인 | 사람이 PR로(받은 06 §9-4) | 전부 동률인 1인이 PR로 승인. 에이전트는 초안만 | 받은 13 §1·§7 |
| 일정 표기 | 날짜가 붙은 확인 표기 | "해당 작업 단계에서 확인"(확인 필요 표) | 받은 13 §1, 날짜 없음 |
| 로그인·팀 표기 | `<팀 메일>`·"누가·언제" 기록 | placeholder 연락처, 사람 이름 없이 날짜·주소·`run_id` | 공개 리포(`AGENTS.md` 3절) |
| 실행 시작 | `aws s3 cp`·`start-execution` 예를 문서가 직접 실행 | 사람이 로컬(WSL)에서만 실행. 에이전트는 코드·단위 테스트·`cdk synth`까지 | `AGENTS.md` 7절 |
| `target_account` | "04에 칸 추가(제안)" | 받은 04 §1에 선택 필드로 이미 있음 | 받은 04 §1 |
| 날짜 골든셋 건수 | 20건(받은 12 · 받은 13 §7) | 실제 파일 19건 기준 | 받은 골든셋 v0.1 |
| Q05 조건 | 날짜가 붙은 배포 성공 조건 | "CDK 배포를 한 번 해 보고 되면" | 받은 13 §4 |
| 보강 제안(결정 필요) | — | 입력 `fetch`(7값)와 `docs[]`의 `fetch.*` 칸이 이름이 겹쳐 혼동되므로, 구현 때 두 칸을 코드·문서에서 구분해 부르는 것을 검토 | 계약 이름 변경이라 이 문서는 바꾸지 않음. 사람이 정함 |
| 보강 제안(결정 필요) | — | `hub_match`·`hub_search` 처리를 `sources.yaml`에 `discovery` 이전 단계 칸으로 두는 것 | 새 칸이므로 17절 열린 질문 1과 함께 결정 |
| 보강 제안(결정 필요) | — | 해시 정규화 점검용 변경 감지 골든셋 C06을 P02 단위 테스트 픽스처 유형(짧은 직접 쓴 글)으로 재현 | 계약 변경 없음. 추가 테스트 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| `site_code` ↔ 출처 매핑 규칙(패턴 vs 목록)이 실제 247행과 맞는지 | P02(C1) | `sources.yaml` 로더 테스트 + `s1_sample.csv` 대조 |
| 법령 API 응답 필드 이름(시행일자·공포일자·공포번호·제개정구분·폐지일자) | P02(C6) | 저장된 응답 픽스처(사람이 `tests/live`로 1건 수집) |
| 기관별 규칙표(10.3절)의 실제 화면 날짜 칸 | P03 이후 `date_rules` 초안 작업(사람) | 화면을 보고 초안(`approved: false`) → 결과 CSV 대조 → PR |
| 식약처 게시판 검색 화면 구조(서버 렌더링 여부), 기타 4곳(AU·PH·MX·SA) 실제 차단 여부 | P02 배포 뒤 `tests/live` | 사람이 수동 확인 → `docs/worklog.md` |
| ICH Q1A~Q1E의 통합 Q1 여부(`version_of` 후보) | 표본 실행 뒤(사람) | 허브 화면 확인 |
| 출처별 `license`(예 공공누리 유형) | P02 | 이용 조건 확인 전에는 "확인 필요"로 두고 원문은 S3에만 |
| 문턱값 시작값 전부(`size.drop_ratio` 0.5 · `scan.min_chars_per_page` 50 · `unzip.max_bytes` 209715200 · `ToleratedFailurePercentage` 20 · 차단 20% · 7일 · 알람 값 · 메모리 1,024MB·120초) | 해당 작업(P02·Q02·Q04) | 표본 실행 결과를 보고 조정, 바꾸면 `docs/worklog.md`에 값과 이유 |
| 같은 호스트 요청 간격의 컨테이너 간 공유(1차는 메모리, 2차는 호스트 상태 표) | P02 · Q02 | 표본 실행 로그에서 간격 위반 여부 |
| `/rqa/models/reason` 키 이름과 사유 요약 모델 | Q01 | `13-infra-security-ops.md`·`09-retrieval-agent.md` 모델 설정과 맞춤. 이 세션에서 확인하지 않았다 |
| Harness `invokeHarness` 통합·InvokeHarness 권한의 실제 동작(받은 06 기준) | Q05 | CDK 배포 한 번 해 본 뒤 사람이 확인. 이 세션에서 확인하지 않았다 |
| Playwright Lambda 컨테이너·한글 폰트·메모리 2GB → 4GB(받은 06 기준) | Q03 | `cdk synth`와 사람의 배포 확인 |
| C15·C16의 Q 번호 짝(받은 P10에 정확한 짝 없음) | Q04 시작 때 | `14-delivery-plan.md`와 맞춤 |
| 받은 06이 말한 `RUN#…` `counts` 칸(`discovered,new,changed,unchanged,quarantined,blocked,not_found,error`)과 `partial` 표시 위치 | P02(C6) | `04-data-model.md`·계약과 맞춤 |

## 수용 기준

[1차] P02

- [ ] `sample_s1.py`를 두 번 돌리면 같은 파일(바이트 동일)이 나오고, 층별 건수가 4.1절과 같다(50 · `--per-site 3`이면 29).
- [ ] `targets_public.csv` 입력 결과가 `config/s1_sample.csv`와 같다(대조 테스트).
- [ ] 판정·해시·키·매니페스트 단위 테스트가 통과하고 네트워크 호출이 0이다.
- [ ] 표본 실행 뒤(사람) 기관 8개 층 모두 1건 이상 `raw/`에 있고 입력 행마다 `status`가 있다(S1).
- [ ] 같은 입력으로 수집을 두 번 돌리면 두 번째는 전부 `UNCHANGED`이고 레지스트리 판 수가 그대로다.
- [ ] 매니페스트가 `contracts/manifest.schema.json`을 통과하고 `NEW`·`CHANGED` + `kind=regulation`만 담는다.
- [ ] 차단 패턴 페이지가 판으로 저장되지 않는다(`BLOCKED`, `crawl_suspect`).
- [ ] `manual_put.py`로 넣은 파일이 다운로드 Lambda로 받은 파일과 같은 사이드카·레지스트리 모양이다.
- [ ] `robots` Disallow 시험 입력이 `BLOCKED(robots_disallow)`가 된다.
- [ ] `make contracts`에서 만든 예제 매니페스트·`.meta.json`이 스키마를 통과한다.
- [ ] `make synth` 합성이 성공한다(IngestStack 수집 부분). 에이전트는 AWS를 호출하지 않았다.

[1차] P03

- [ ] 근거 계층 6단계 각각, `check_needed` 코드 각각 1개 이상 테스트가 통과한다. `test_dates.py`가 10.7절 묶음을 모두 덮는다.
- [ ] `approved: false` 출처는 `pattern_missing`으로 남고, API 필드는 승인 없이 쓰인다.
- [ ] 결과 CSV 머리줄이 `05-contracts.md`의 18칸 순서와 같고, 첫 바이트가 UTF-8 BOM이다.
- [ ] 표본 결과 CSV의 모든 행에 날짜 또는 `check_needed`가 있다(S2). `reason_summary`·`reason_quote`·`ref_enfc`·`diff_vs_ref`는 빈 값이다.
- [ ] 수집일까지 내려간 행은 `effective_date`가 비고 `collection_only`가 붙는다.
- [ ] `make contracts`에서 `collect_result` 예제가 통과한다.
- [ ] 엑셀에서 한글이 깨지지 않는다(BOM).

[2차] Q01~Q05·Q19

- [ ] Q02: 규칙(14.2절)마다 단위 테스트가 있고, 차단 페이지·하루 빠진 목록·같은 표기 본문 변경 픽스처가 새 판을 만들지 않는다. 표본 재실행 시 가짜 새 판 0.
- [ ] Q03: 브라우저 필요 기관 1건씩 자동 수집된다.
- [ ] Q04: 247건 날짜 식별이 끝나고 사이트별 추출률·`check_needed` 분포·걸린 시간이 작업 로그에 있다. Scheduler 실행이 같은 날 두 번 시작되지 않는다(이름 거부). 신선도·탐색 급감·기대 건수 알람이 시험 입력으로 울린다.
- [ ] Q01: 사유 요약이 실린 행은 모두 `reason_quote`가 원문에 글자 그대로 있고 검증이 `CORRECT`다. 인용 대조 통과율 측정값이 있다.
- [ ] Q05: Harness가 반환한 URL은 허용 도메인 검사를 거쳐 다운로드 Lambda가 받았고, Harness 역할에 쓰기 권한이 없다. 보완 결과가 `manual`과 구분 표시된다.
- [ ] Q19: 화면에서 승인하면 PR 후보가 만들어진다.

[3차]

- [ ] R01: 후보 10건 이상이 검토함에 뜨고 승인한 후보가 `sources.yaml` PR로 나간다. R04: 시험 입력으로 단계별 재시도 동작. R05: 판정 근거 인용 첨부 · 표본 20건 사람 대조 정밀도 기록.
