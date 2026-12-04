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
| `site_code` | 행마다 다른 코드 `PUB-{출처}-{nnn}`(예 `PUB-OTH-AU-001`). 옛 `REF…` 꼴은 쓰지 않는다 |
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
- 공개 리포 규칙: 입력 원본(`REF…` 코드·참조 값)은 저장소에 없다. 저장소에는 `targets_public.csv`만(D-016).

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
| `robots_override` · `reason` | bool · str | robots 예외(9.2절). 원문은 "12/03 결정"이나 이 리포는 Q02 이후 PR로만 | `true`, `"API 없음"` | 2차 |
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
- 자동 테스트(`tests/unit` 등)는 네트워크를 막고 저장된 HTML·JSON 픽스처만 쓴다. 규제 사이트는 부르지 않는다. 실사이트 호출은 `tests/live`에서 사람이 수동으로(기본 실행에서 제외, 표시만. 받은 P02).
