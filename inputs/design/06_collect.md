# 06 수집 (collect) — 요소별 설계

한 줄 목적: 규제 사이트에서 문서를 받아 `raw/`에 남기고, 바뀐 것만 매니페스트로 적재 SF에 넘기며, 날짜·근거를 판별해 결과 CSV의 재료를 레지스트리에 쌓는다.

| 이 문서로 정하는 것 | 정하지 않는 것 (정본) |
|---|---|
| `sources.yaml` 칸 전체(뜻·타입·예·1차/2차), 표본 규칙과 `eval/sample_s1.py`, 수집 SF 상태, Lambda별 입출력, 판정 규칙, 버전 키, 날짜 식별 모듈, 결과 CSV 만드는 규칙, 파일 검사, 손으로 받은 파일 넣기, 2차 가짜 개정·차단 대응 | DynamoDB 키·GSI DDL(03), `manifest.schema.json`·`collect_result.schema.json` 본문(04), Lambda·SF·IAM CDK(05), 파싱·적재(07), CSV를 내려주는 API(10), 날짜 골든셋 평가(11) |

- 관련 결정: 수집-R4~R15, 적재-R8(형식 우선순위), 적재-R19(쓰기 대상 보호), 운영-R16(result_code), 운영-R19(S1·S2 대응표).
- 먼저 읽을 문서: `_brief.md` 3·4절 → `03_data_model.md`(레지스트리) → `04_contracts.md`(매니페스트·결과 CSV) → 이 문서 → `07_parse_ingest.md`.
- 표기: `(확인)` 원문에 있음, `(제안)` 원문에 없어 이 문서가 정함, `(확인 필요)` 불확실, 숫자는 `시작값(추정)`.

---

## 0. 한눈에

```
[1차] CLI: s1_sample.csv → S3 manifests/input/ → rqa-collect(manual)
  ① 대상 목록 → ② 출처별 탐색(Map, API·HTTP) → ③ 문서별 다운로드(Map, 검사·해시·판정·날짜·기록)
  → ④ 마무리(매니페스트·결과 코드) → ⑤ 적재 SF(rqa-ingest) StartExecution.sync
  브라우저가 필요한 사이트 = 사람이 받아 manual_put.py로 raw/에 넣음
[2차] + Playwright Lambda · Harness 수집 에이전트 · Scheduler(매일) · 247건 · Distributed Map
      · 가짜 개정·차단 대응 전부 · 사유 요약(LLM) · 운영 알림·지표·알람
[3차] 후보 탐색(S3 단계) · A2A · S3 Tables crawl_history
```

---

# 1차 절

## 1. `sources.yaml` 스키마 [1차·2차]

- 위치 `config/sources.yaml` (Git 정본, 수집-R7). Lambda에는 배포 번들로 들어간다(CDK 자산). 웹은 읽기만.
- 최상위: `schema_version`, `defaults`, `sources[]`(출처 행), `docs[]`(문서 행).
- 검사: `contracts/sources.schema.json` (제안 — 04에 추가 요청)로 PR CI와 ① 대상 목록 Lambda 시작 때 검사. 틀리면 실행 실패.
- 문서 행 값이 출처 행 값을 덮는다(같은 이름 칸). 출처 행 값이 `defaults`를 덮는다.

### 1-1. 출처 행 (`sources[]`)

| 칸 | 타입 | 뜻 | 예 | 단계 |
|---|---|---|---|---|
| `source` | str (대문자) | 출처 코드. S3 경로·`clause_key` 첫 마디·KB `agency` 값(03 §6) | `LAW` `MFDS` `FDA` `EMA` `ICH` `WHO` `EC` · 기타 `OTH-{국가}`(예 `OTH-AU`) | 1차 |
| `name` | str | 표시 이름 | `식품의약품안전처` | 1차 |
| `stratum` | str | 표본 층. 기타 8곳(출처 코드 `OTH-{국가}`)은 모두 `OTHER` | `MFDS` / `OTHER` | 1차 |
| `site_codes` · `site_code_pattern` | list[str] · regex | 입력 CSV `site_code`를 이 출처로 묶는 규칙(둘 중 하나). `site_code`가 행마다 다른 코드인지, 사이트 코드인지 실제 CSV로 확인 필요 | `["<code>"]` · `"^FDA"` | 1차 |
| `allowed_domains` | list[str] | 받을 수 있는 호스트(리다이렉트 끝 주소도 검사) | `[www.mfds.go.kr]` | 1차 |
| `trust` | enum `api_official`·`web_official`·`untrusted` | 출처 신뢰 등급(적재-R16) | `web_official` | 1차(저장), 2차(G3에 사용) |
| `license` | str | 이용 조건 메모 | `공공누리 1유형(확인 필요)` | 1차 |
| `attribution` | str | 인용 카드 출처 표기 | `출처: 식품의약품안전처` | 1차 |
| `user_agent` | str | UA + 연락처 | `rqa-collector/0.1 (+contact: <팀 메일>)` | 1차 |
| `rate_limit.min_interval_s` | float | 같은 호스트 요청 간격. 기본 0.4, robots Crawl-delay가 더 크면 그 값(최대 60) | `0.4` / FDA `60` | 1차 |
| `rate_limit.max_concurrency` | int | 출처 안 동시 다운로드 수 | `1` | 1차 |
| `rate_limit.per_run_max` | int | 실행당 최대 다운로드 건수 | FDA `15` | 2차(1차는 표본이라 무시) |
| `rate_limit.connect_timeout_s` | int | TCP 연결 확인 시간. 넘으면 BLOCKED | `10` | 1차 |
| `robots.respect` | bool | robots.txt Disallow·Crawl-delay 따름. 기본 true | `true` | 1차 |
| `api` | obj | API 출처 설정. `kind`: `law`·`admrul`·`ecfr`, `secret`: Secrets 이름(값 아님), `base_url` | `{kind: admrul, secret: rqa/law-api}` | 1차 |
| `formats` | list enum `api`·`hwpx`·`pdf`·`hwp`·`html`·`xml` | 판으로 인정할 형식 순서. 앞선 것 1개만 판(적재-R8) | `[api, hwpx, pdf, hwp]` | 1차 |
| `hash.mode` | enum `text`·`file`·`rows` | 내용 해시 방식(수집-R10) | `text` | 1차: `text`·`file` / 2차: `rows` |
| `hash.strip_patterns` | list[regex] | 해시 전에 지울 것(타임스탬프·토큰·조회수) | `["조회수\\s*\\d+"]` | 1차 |
| `block_patterns` | list[str] | 차단·점검 페이지 주소·본문 패턴 | FDA `abuse-detection-apology`, WHO·법제처 `/sorry` | 1차(단순 일치만), 2차(나머지 규칙) |
| `size.min_bytes` · `size.max_bytes` | int | 형식별 크기 범위 | `{pdf: [2000, 104857600]}` | 1차 |
| `size.drop_ratio` | float | 이전 판 대비 급감 기준 | `0.5` 시작값(추정) | 2차 |
| `scan.min_chars_per_page` | int | 이 미만 쪽 = 스캔 쪽 | `50` 시작값(추정) | 1차(표시만) |
| `unzip.max_bytes` | int | 압축 해제 상한(압축 폭탄) | `209715200` 시작값(추정) | 1차 |
| `cycle` | enum `daily`·`weekly`·`monthly` | 수집 주기 | `weekly` | 2차 |
| `date_rules` | obj | 날짜 패턴(§9-4). `approved: true`만 사용 | §9-4 | 1차 |
| `parse` | obj | 파싱 블록(07 §3): `method`, `header_patterns`, `footer_patterns`, `drop_lines`, `drop_ranges`, `drop_sections`, `part_patterns`, `known_gaps` | `{method: law_kr}` | 1차(`method`·머리글) / 2차(나머지) |
| `kind_default` | enum | 이 출처 문서 행의 기본 `kind` | `regulation` | 1차 |
| `discovery` | obj | 후보 탐색 규칙 | — | 3차 |

### 1-2. 문서 행 (`docs[]`)

| 칸 | 타입 | 뜻 | 예 | 단계 |
|---|---|---|---|---|
| `doc_id` | str `[A-Za-z0-9._-]+` | 문서 ID. 파일 이름이 아님, 판이 바뀌어도 같음 | `MFDS-GMP-REG`, `21CFR211` | 1차 |
| `source` | str | 출처 행 `source` | `MFDS` | 1차 |
| `title` | str | 문서 제목 | `의약품 제조 및 품질관리기준` | 1차 |
| `url` | str | 현행 주소(판 주소 아님. 법령은 `admRulId`, 수집-R10) | `https://…` | 1차 |
| `site_code` | str | 입력 CSV `site_code` | — | 1차 |
| `kind` | enum `regulation`·`list_page`·`not_a_regulation`·`version_of` | 문서 종류(수집-R10·R15). `regulation`만 판·KB·그래프 대상 | `regulation` | 1차 |
| `version_of` | str | `kind=version_of`일 때 본 문서 `doc_id` | `MFDS-GMP-REG` | 1차 |
| `doc_type` | enum `regulation`·`guidance`·`guideline`·`annex`·`webpage` (03 §5 제안 + `webpage`) | KB `doc_type` 값 | `regulation` | 1차 |
| `lang` | enum `ko`·`en` | 본문 언어 | `ko` | 1차 |
| `formats` | list | 출처 행 덮어쓰기 | `[api]` | 1차 |
| `api_params` | obj | API 조회 값(법령 ID·행정규칙 ID·CFR part) | `{admRulId: "…"}` | 1차 |
| `backfill.versions` | list[{url, label?}] | 과거판 주소(아카이브·연혁) | `[{url: …, label: "2008"}]` | 1차(개정 쌍 문서만) |
| `fetch.browser` | bool | 브라우저 필요. 1차에서 true면 손으로 받음(§11) | `false` | 1차(분기만) / 2차(Playwright) |
| `fetch.wait_for` | str | 표·본문 선택자 | `"table.docs"` | 2차 |
| `fetch.main_link` | str | 본체 링크 문구·선택자 | `"Download the Final Guidance Document"` | 2차 |
| `fetch.version` | str | 판 표기 읽는 곳 | `"#revision"` | 2차 |
| `match.link_pattern` · `match.attach_pattern` | regex | 링크·첨부 고르기(EMA "View" 대응) | `"\\.pdf$"` | 2차 |
| `expected_clauses` | int | 기대 조항 수(파싱 검사) | `57` | 1차 |
| `reviewed_hash` | str | 규칙을 검토한 판의 `content_hash` | — | 2차 |
| `robots_override` · `reason` | bool · str | robots 예외(12/03 결정) | `true`, `"API 없음"` | 2차 |
| `sets` | list[str] | 실행 묶음 | `[s1]` | 1차 |
| `trust` | enum | 출처 행 덮어쓰기(업로드 등) | — | 2차 |

### 1-3. 예 (1차에 쓰는 칸만)

```yaml
schema_version: "1.0"
defaults:
  rate_limit: {min_interval_s: 0.4, max_concurrency: 1, connect_timeout_s: 10}
  robots: {respect: true}
  hash: {mode: text, strip_patterns: []}
  formats: [api, hwpx, pdf, hwp, html]
sources:
  - source: MFDS
    name: 식품의약품안전처
    stratum: MFDS
    site_codes: ["<site_code>"]          # 확인 필요
    allowed_domains: [www.mfds.go.kr, www.law.go.kr]
    trust: web_official
    attribution: "출처: 식품의약품안전처"
    user_agent: "rqa-collector/0.1 (+contact: <team-mail>)"
    api: {kind: admrul, secret: rqa/law-api}
    block_patterns: ["/sorry"]
    date_rules: {approved: false, fields: []}
    parse: {method: numbered}
docs:
  - doc_id: MFDS-GMP-REG
    source: MFDS
    kind: regulation
    doc_type: regulation
    lang: ko
    url: "https://www.law.go.kr/…admRulId=…"
    formats: [api, hwpx, pdf, hwp]
    expected_clauses: 57
    sets: [s1]
```

---

## 2. 표본 뽑기와 `eval/sample_s1.py` [1차]

### 2-1. 규칙 (수집-R12, 확인)

| 항목 | 규칙 |
|---|---|
| 층 | 8개: 국가법령정보센터(`LAW`) · 식약처(`MFDS`) · FDA · EMA · ICH · WHO · EC · 기타 8곳(`OTHER`) |
| 층별 건수 | 기관마다 6건(6 이하면 전부). `OTHER`는 곳(출처)마다 1건. 합계 50(국내 12 · 해외 38) |
| 줄인 표본 | `--per-site 3`. 7×3+8 = 29건(`12_rulings.md` #5) |
| 층 안에서 | `site_code` 순(같으면 `url` 순) 정렬 → 등간격 추출, 시작점 고정 → 다시 뽑아도 같은 목록 |
| 꼭 넣는 것 | 기관마다 목록 페이지 1건(있을 때) · 개정 전후 판을 구할 수 있는 문서 1건 |
| 쏠림 보정 | 문서 유형·형식이 한쪽으로 쏠리면 1~2건 교체, 이유를 적는다 |
| 같이 쓰는 곳 | 날짜 골든셋 20(기관별 2~3) · 파싱 골든셋 6~8(2차) · Q&A 골든셋 정답 문서 — 모두 표본 안에서 |

### 2-2. `eval/sample_s1.py` 명세

```
python eval/sample_s1.py \
  --input "<path>/1차 수집 대상.csv" \
  --sources config/sources.yaml \
  --per-site 6 --other-per-source 1 \
  [--must config/s1_must.csv] [--swap config/s1_swaps.csv] \
  --out config/s1_sample.csv
```

| 항목 | 내용 |
|---|---|
| 입력 CSV | 최소 칸 `site_code`, `url`. 다른 칸은 그대로 옮김. 인코딩 UTF-8(BOM 허용) |
| 층 결정 | `site_code` → `sources.yaml`의 `site_codes`·`site_code_pattern`으로 출처 찾기 → 출처 `stratum`. 못 찾으면 실패(어느 행인지 출력) |
| 등간격 (제안) | 층 크기 n, 뽑을 수 k. n ≤ k면 전부. 아니면 `step = n / k`, `i = floor(step/2 + j*step)` (j = 0..k-1) |
| `--must` | 칸 `url, reason(list_page·revision_pair)`. 같은 층에서 인덱스가 가장 가까운 등간격 행과 바꾼다 |
| `--swap` | 칸 `out_url, in_url, reason`. 쏠림 보정을 사람이 적은 그대로 적용 |
| 출력 칸 | `site_code, url, source, stratum, pick(equal_interval·must·swap), pick_reason, kind, doc_id, note` + 입력의 나머지 칸 |
| `kind`·`doc_id` | 비워 둔다. 사람이 채운다(목록 페이지는 사람이 미리 `list_page`, 수집 대응표 S2) |
| 표준 출력 | 층별 n·k·뽑은 수, 합계, 국내/해외 수 |
| 결정성 | 무작위 없음. 같은 입력·인자 → 같은 출력(바이트 동일) |
| 금지 | 입력 CSV를 저장소에 커밋하지 않는다(비공개 자료 여부 동률 확인). 출력 `config/s1_sample.csv`만 커밋 |
| 테스트 | `tests/unit/test_sample_s1.py`: 가짜 입력 80행으로 층별 건수·결정성·must 교체 |

### 2-3. 표본 → 문서 행

- `kind = regulation`이고 조항까지 적재할 문서는 `docs[]`에 행을 만든다(사람 + Claude 초안). `sets: [s1]`.
- 그 밖의 행(목록 페이지·규정 아님·날짜만 볼 문서)은 문서 행 없이 CSV 행만으로 수집한다. 이때 `doc_id` = `site_code`(03 §2.1 제안 채택 — `site_code`가 행마다 다른 코드일 때만 성립, 확인 필요).

---

## 3. 수집 SF `rqa-collect` [1차]

### 3-1. 실행 입력

```json
{
  "run_id": "collect-2026-12-07-1",
  "trigger": "manual",
  "input_csv": "manifests/input/s1_sample.csv",
  "doc_ids": null,
  "target_account": "<account>",
  "start_ingest": true,
  "dry_run": false
}
```

| 칸 | 규칙 |
|---|---|
| `run_id` | `collect-YYYY-MM-DD[-n]`(03 §6, 매니페스트 스키마 패턴). 실행 종류는 `trigger` 칸으로 구분. SF 실행 이름 = `run_id` → 같은 이름 거부로 겹침 방지. 정기 실행(2차)은 `-n` 없이 하루 1개 |
| `trigger` | 1차: `manual`·`backfill`. `reprocess`는 07 §11(2차) |
| `input_csv` | `manifests/input/` 아래 키. 없으면 `doc_ids` 또는 `sets` 기준 |
| `target_account` | 1차부터 검사: Lambda가 `sts:GetCallerIdentity`와 비교, 다르면 실패(적재-R19) |

- 올리는 법(1차, 수집-R12 FR1): `aws s3 cp config/s1_sample.csv s3://<data-bucket>/manifests/input/s1_sample.csv` → `aws stepfunctions start-execution --name <run_id> --input file://run.json`.

### 3-2. 상태 정의

| # | 상태(이름) | 종류 | 입력 → 출력 | Retry | Catch |
|---|---|---|---|---|---|
| ① | `Targets` | Task Lambda `rqa-collect-targets` | 실행 입력 → `{run_id, targets_key, sources:[{source, n}], expected_count}`. 대상 목록은 `staging/crawl/run_id=…/targets.json` | 2회, 2초·2배 | 실패 → `Fail`(실행 실패, result_code `COLLECT_FAILED`) |
| ② | `Discover` | Map(inline, `ItemsPath $.sources`, MaxConcurrency 8) → Task `rqa-collect-discover` | 출처 1개 → `{source, items:[문서 항목], status}` | 3회, 5초·2배·지터 | `States.ALL` → Pass `{source, status: FAILED, items: []}` (다른 출처 계속) |
| ③ | `Download` | Map(inline, 출처별 묶음) 안에 Map(`MaxConcurrencyPath $.max_concurrency`) → Task `rqa-collect-download` | 문서 항목 1개 → 결과 항목 1개 | 3회, 5초·2배·지터 (`Lambda.ServiceException`, `Lambda.TooManyRequestsException`, `States.Timeout`만) | `States.ALL` → Pass `{doc_id, status: ERROR, reason: lambda_error}` |
| ④ | `Finalize` | Task `rqa-collect-finalize` | ③ 결과 전부 → `{manifest_key, n_items, counts, result_code}` | 2회 | 실패 → `Fail` |
| ⑤ | `ShouldIngest` | Choice | `n_items > 0 && start_ingest && !dry_run` → ⑥, 아니면 `Succeed` | — | — |
| ⑥ | `StartIngest` | Task `arn:aws:states:::states:startExecution.sync:2` → `rqa-ingest` | `{manifest_key}` → 적재 결과 | 2회 | 실패해도 수집 결과는 유지. 실행은 `Fail`(result_code는 적재 쪽 값) |

- 1차 규모(50건)라 Distributed Map을 쓰지 않는다(제안). 2차에 같은 상태 이름으로 Distributed Map + `ItemBatcher` + `ResultWriter`로 바꾼다(§13).
- 출처별 동시 수: ③ 바깥 Map은 출처 단위, 안쪽 Map은 `rate_limit.max_concurrency`. 요청 간격은 다운로드 Lambda가 지킨다(§4-3).
- "오류 없이 0건" 방지: ④가 `discovered < expected_count`면 result_code를 `COLLECT_FAILED`가 아니라 부분 실패로 표시(`counts.partial = true`)하고 빠진 행을 `NOT_FOUND`로 만든다(수집-R9, 대응표 S1).

### 3-3. 실행 결과 코드 (운영-R16)

| result_code | 조건 |
|---|---|
| `OK` | ④ 완료, ERROR·QUARANTINED가 있어도 문서 단위 실패면 OK + `counts` |
| `COLLECT_FAILED` | ① 또는 ④ 실패, 또는 출처 절반 이상 FAILED |
| `LOCKED` | (적재 쪽 값) 적재 잠금으로 거부 |

---

## 4. Lambda별 입출력 [1차]

공통: Python 3.12(02 §3), ARM64, `rqa_common`(envelope·logging·enums) 사용. 실행 역할 `rqa-collect-lambda`(05 정본). 문서 1건 = JSON 로그 1줄(`run_id, source, doc_id, stage, status, reason, file_sha, ms`).

### 4-1. `rqa-collect-targets`

| 항목 | 내용 |
|---|---|
| 하는 일 | `sources.yaml` 검사 → 입력 CSV 행과 문서 행 결합 → 문서 항목 목록 |
| 결합 규칙 | CSV 행의 `url`이 문서 행 `url`과 같으면 그 문서 행. 아니면 §2-3 규칙으로 임시 문서 행 |
| 문서 항목 | `{doc_id, source, site_code, url, kind, formats, fetch_browser, api_kind, backfill_versions, expected_clauses}` |
| `expected_count` | 입력 행 수(= 결과 CSV 행 수 기대값) |
| 오류 | 스키마 위반·모르는 `site_code` → 예외(실행 실패) |

### 4-2. `rqa-collect-discover`

| 출처 종류 | 하는 일 | 1차/2차 |
|---|---|---|
| `api.kind = law`·`admrul` | 국가법령 Open API로 현행판·연혁(backfill이면 모든 판), 시행일자·공포(발령)일자·공포번호·제개정구분·폐지일자 읽기. 인증값은 Secrets `rqa/law-api`, URL 로그 마스킹 | 1차 |
| `api.kind = ecfr` | eCFR API로 현행·시점 지정 조회(backfill이면 `backfill.versions`의 날짜) | 1차 |
| 그 밖(HTTP) | 문서 항목을 그대로 넘김. `robots.txt`를 실행당 1번 읽어 Disallow면 항목에 `skip: robots_disallow` | 1차 |
| `fetch.browser = true` | 1차: 항목에 `skip: manual_required` → 결과 CSV `status=BLOCKED`, `check_needed` 비움, 사람에게(§11) | 1차 |
| Playwright 목록 탐색 | 목록 페이지 → URL만 | 2차 |

- 출력 항목에 API 값을 `api_fields`(dict)로 붙여 다운로드 Lambda가 날짜 근거 `api_field`로 쓴다.

### 4-3. `rqa-collect-download` (문서 1건 = 호출 1번)

입력 예:
```json
{"run_id":"collect-2026-12-07-1","trigger":"manual",
 "doc_id":"MFDS-GMP-REG","source":"MFDS","site_code":"<sc>","url":"https://…",
 "kind":"regulation","formats":["api","hwpx","pdf","hwp"],
 "api_fields":{"시행일자":"20240801","발령일자":"20240725","발령번호":"제2024-30호"}}
```

처리 순서:

| # | 단계 | 규칙 |
|---|---|---|
| 1 | 건너뛰기 | `skip` 있으면 바로 결과(§4-3 출력)만 만들고 기록 |
| 2 | 간격 | 같은 호스트 마지막 요청 시각(Lambda 메모리) 기준 `min_interval_s` 대기. 컨테이너가 바뀌면 처음 1건은 대기 없음(1차 허용, 2차는 DynamoDB 호스트 상태) |
| 3 | 연결 | TCP 연결 `connect_timeout_s` 안에 안 되면 `BLOCKED`(reason `connect_timeout`) |
| 4 | 조건부 요청 | 레지스트리 LATEST의 `etag`·`last_modified`로 `If-None-Match`·`If-Modified-Since`. 304 → `UNCHANGED` |
| 5 | 받기 | `allowed_domains` 밖으로 리다이렉트되면 중단(`QUARANTINED`, reason `domain`). 404 → `NOT_FOUND`, 그 밖 4xx·5xx는 재시도 뒤 `ERROR` |
| 6 | 차단 | 최종 주소나 본문 앞 4KB에 `block_patterns` 일치 → `BLOCKED`, `check_needed=crawl_suspect`, 저장 안 함, 날짜 안 씀 |
| 7 | 파일 검사 | §6 |
| 8 | 해시 | `file_sha` = 바이트 sha256 hex. `content_hash` = §5-1 정규화 텍스트 sha256 hex. 스캔본·텍스트 없음이면 `content_hash = file_sha`, `hash_basis = file` |
| 9 | 판정 | §5 |
| 10 | 날짜 | §9 모듈 호출(승인된 `date_rules`만) → 임시 버전 키(§8) |
| 11 | 기록 | `raw/` + `.meta.json`(§7) → 레지스트리 트랜잭션(§5-3) → 결과 행(§10-2) |

출력(= 매니페스트 항목 재료, 04 `manifest.schema.json` 칸 이름 그대로):
```json
{"source":"MFDS","doc_id":"MFDS-GMP-REG","url":"https://…",
 "s3_key":"raw/MFDS/MFDS-GMP-REG/9f2c….hwpx","meta_key":"raw/MFDS/MFDS-GMP-REG/9f2c….meta.json",
 "mime":"application/hwp+zip","file_sha":"9f2c…","content_hash":"41be…",
 "prev_content_hash":"77ac…","change_type":"CHANGED",
 "version_id_provisional":"2024-08-01","version_basis_provisional":"effective",
 "action":"ingest","doc_status":"final","needs_ocr":false,"ai_assisted":false,
 "kind":"regulation","status":"CHANGED","reason":null}
```

- 앱 오류(받기 실패 등)는 예외로 던지지 않고 `status`로 돌려준다(문서 하나 실패가 전체를 멈추지 않음, 수집-R4). Retry는 Lambda 자체 오류에만 걸린다.
- 메모리 1,024MB · 제한 시간 120초 · `/tmp` 2GB 시작값(추정).

### 4-4. `rqa-collect-finalize`

| 항목 | 내용 |
|---|---|
| 매니페스트 | `change_type ∈ {NEW, CHANGED}` 이고 `kind = regulation`인 항목만 → `manifests/{run_id}.json` (04 스키마로 검사 후 쓰기, 수집-R6) |
| `schema_version` | `"1.0"` |
| `target_account` | 실행 입력 값을 매니페스트 최상위에 넣음(적재 SF가 다시 비교) (제안: 04에 칸 추가) |
| 실행 요약 | 레지스트리 `PK=RUN#{run_id}, SK=META`에 `counts{discovered,new,changed,unchanged,quarantined,blocked,not_found,error}`, `result_code`, `finished_at`. `PK=RUN, SK=LATEST`에 `run_id` (03 §2.1) |
| 빠진 행 | 입력 행 중 결과가 없는 것은 `NOT_FOUND` 결과 행을 만든다 |
| 출력 | `{manifest_key, n_items, counts, result_code}` |
| 권한 | `manifests/*` 쓰기 — 05 §5.1 `rqa-collect-lambda`에 반영됨(원문은 SF ResultWriter가 씀, 제안으로 바꿈) |

---

## 5. 판정 규칙 [1차]

### 5-1. 내용 해시 정규화 (제안)

| 형식 | 해시용 텍스트 |
|---|---|
| API XML | 조문 본문 요소 텍스트를 문서 순서로 |
| HWPX | ZIP 안 `Contents/section*.xml`의 텍스트 노드 |
| PDF | pdfplumber 쪽별 텍스트 |
| HTML | `<script>`·`<style>`·`<nav>` 뺀 보이는 텍스트 |
| HWP5 | 해시 = `file_sha` (1차), 2차에 kordoc 텍스트 |

공통: NFKC → `strip_patterns` 제거 → 공백류 하나로 → 앞뒤 공백 제거. 이 텍스트는 변경 감지에만 쓰고 검색용 조항은 적재에서 원본을 다시 파싱한다(확인).

### 5-2. 판정 표

| 순서 | 조건 | status | 레지스트리 | 매니페스트 |
|---|---|---|---|---|
| 1 | `skip: manual_required` / `robots_disallow` / 연결 실패 / 차단 패턴 | `BLOCKED` | `SK=DOC` 항목 `last_status` 갱신만 | 안 넣음 |
| 2 | 404 | `NOT_FOUND` | 위와 같음 | 안 넣음 |
| 3 | 재시도 뒤 받기 실패 | `ERROR` | 위와 같음 | 안 넣음 |
| 4 | 파일 검사 실패(§6) | `QUARANTINED` | 판 항목을 만들지 않고 `last_status=QUARANTINED` | 안 넣음 |
| 5 | 304 또는 `content_hash == LATEST.content_hash` | `UNCHANGED` | `url`·`etag`·`last_modified`·`last_checked_at`만 갱신 | 안 넣음 |
| 6 | LATEST 없음 | `NEW` | 판 추가 + LATEST | 넣음 |
| 7 | LATEST와 해시 다름 | `CHANGED` | 판 추가, LATEST는 더 새 버전일 때만 | 넣음 |

- `REVISED`·`EDITORIAL`은 적재가 확정한다(1차는 Map B가 없으므로 `CHANGED` 그대로 둔다).
- `kind ≠ regulation`이면 5~7을 계산하되 판 항목 대신 `RES#…` 결과 행만 남긴다(판·KB·그래프 대상 아님, 수집-R10).
- 레지스트리 `status` 값과 결과 CSV `status` 값 대응: `FAILED` → `ERROR` (제안).

### 5-3. 레지스트리 트랜잭션 (수집-R6)

| 항목 | 키 | 조건 |
|---|---|---|
| 판 추가 | `PK=DOC#{source}#{doc_id}`, `SK=VER#{version_id_provisional}#{content_hash}` | `attribute_not_exists(SK)` — 이미 있으면 오류가 아니라 중복 |
| LATEST | `SK=LATEST` | `attribute_not_exists(SK) OR version_id < :new` (더 새 버전일 때만) |
| 결과 행 | `SK=RES#{run_id}#{site_code}` (03 §2.1) — 속성은 CSV 칸 + `row_status`(CSV `status` 값, GSI1에 안 들어가게 이름만 다름) + `linked_sk` + `res_run_id`(GSI2) | 무조건 덮어쓰기 |
| 문서 상태 | `SK=DOC` — `last_status`·`last_checked_at`·`last_run_id` | 무조건 덮어쓰기 |

- 한 `TransactWriteItems`로(반쯤 기록된 상태 없음). 판 항목 칸은 원문 표 그대로: `file_sha, content_hash, version_id, version_basis, version_label, published_at, effective_at, doc_status, status, url, etag, last_modified, s3_key, meta_key, run_id, fetched_at` + 날짜 칸(§9-6).
- `version_id`가 적재에서 확정돼 바뀌어도 `SK`는 다시 쓰지 않는다. 확정 값은 `version_id` 속성에 둔다(제안, 03 확인 필요).

---

## 6. 파일 검사 [1차] (수집-R8)

| 검사 | 방법 | 실패하면 |
|---|---|---|
| 실제 형식 | 앞 바이트: `%PDF` · ZIP `PK\x03\x04`(HWPX) · OLE `D0 CF 11 E0`(HWP5) · `<?xml` | 격리 |
| HTML 위장 | Content-Type `text/html`인데 기대 형식이 아님, 또는 앞 1KB에 `<html`·`<!DOCTYPE` | 격리(reason `html_disguise`) |
| 크기 | `size.min_bytes`·`max_bytes` | 격리 |
| 열림·암호 | PDF 열기·쪽 수·암호, HWPX 압축 해제 | 격리 |
| 압축 폭탄 | 해제 합계 > `unzip.max_bytes` | 격리 |
| 스캔본 | 쪽당 글자 수 < `scan.min_chars_per_page`인 쪽이 있으면 `needs_ocr=true` | 표시만(1차는 적재에서 검토 처리, 07) |
| 같은 문서인가 | 제목 유사도 | 2차 |
| DRM·오류 응답이 문서 확장자로 저장 | 위 형식·열림 검사로 잡힘 | 격리(이전 판으로 넘어가지 않음, 적재-R18) |

- 격리 경로: `raw/_quarantine/{run_id}/{source}/{doc_id}/{file_sha}.{ext}` + `.reason.json`(`{checks, reason, url}`). 수명 주기 30일 삭제(05).

## 7. 원문·메타 사이드카 [1차] (수집-R8)

- 원문: `raw/{source}/{doc_id}/{file_sha}.{ext}` — 덮어쓰기 없음(같은 파일 = 같은 경로).
- 사이드카: `raw/{source}/{doc_id}/{file_sha}.meta.json`

```json
{"url":"https://…","final_url":"https://…",
 "http":{"status":200,"content_type":"application/pdf","etag":"\"abc\"","last_modified":"Tue, 01 Oct 2024 00:00:00 GMT","length":123456},
 "fetched_at":"2026-12-07T01:23:45Z","run_id":"collect-2026-12-07-1","trigger":"manual",
 "collector":{"stage":"download","version":"collect-0.1.0","image":null},
 "ai_assisted":false,"checks":{"signature":"pdf","pages":42,"encrypted":false,"scan_pages":[]},
 "version_provisional":{"version_id":"2024-08-01","version_basis":"effective","version_label":"제2024-30호"},
 "dates":{"effective_date":"2024-08-01","date_basis":"api_field","date_snippet":"시행일자 20240801","confidence":0.95},
 "license":"…","attribution":"출처: 식품의약품안전처"}
```

- `collector.stage` 값: `api`·`download`·`manual`(§11)·`playwright`(2차)·`harness`(2차).

## 8. 버전 키 규칙 [1차] (수집-R5)

| 순위 | `version_basis` | 날짜 출처 | 예 |
|---|---|---|---|
| 1 | `effective` | 시행일(부칙 시행일, coming into operation) | `2024-08-01` |
| 2 | `issue` | 공포·발행일 | FDA 가이던스 발행일 |
| 3 | `label` | 출처 표기에서 날짜를 얻은 경우(Rev.2, 제2024-30호, TRS 1033에 딸린 날짜) | — |
| 4 | `collection` | 수집일(KST 날짜). 시점 질의에 안 씀, 확인 필요 | `2026-12-07` |

- 형식 `version_id = YYYY-MM-DD`. 같은 문서·같은 날짜에 다른 `content_hash`가 오면 `.r2`, `.r3`…(조용한 정정). 1차는 자동으로 붙이고 결과 행 `check_needed=same_date_review` (제안: 2차에는 검토 승인 뒤에만 붙임, §14).
- 수집은 임시(`*_provisional`), 적재(Map A)가 본문 날짜로 확정한다(07 §2).
- `version_label`은 판 표기 원문 그대로(`제2024-30호`, `Rev.2`).
- 원문 경로에는 버전을 넣지 않는다(파일 해시 경로).

## 9. 날짜 식별 모듈 [1차] (수집-R13·R14)

### 9-1. 위치·인터페이스 (제안)

- 모듈 `common/rqa_common/dates.py` — 수집 Lambda(임시)와 파싱 Lambda(확정)가 같은 코드를 쓴다. `common/`은 3.9 문법(02 §3).

```python
def identify_dates(
    source_cfg: dict, doc_row: dict,
    *, api_fields: dict | None, page_html: str | None,
    text_head: str | None,        # 본문 앞 약 6,000자
    file_name: str | None, fetched_at: datetime, suspect_block: bool,
) -> DateResult

@dataclass
class DateResult:
    enacted_date: str | None; effective_date: str | None; revised_date: str | None
    published_at: str | None; version_label: str | None
    date_basis: str | None        # api_field|text_effective|page_field|text|file_name|collection
    date_snippet: str | None      # 읽은 글(원문 그대로, 최대 200자)
    confidence: float | None
    check_needed: list[str]       # §9-5 코드
    candidates: list[dict]        # {field, value, basis, snippet} 전부(디버그·평가)
```

### 9-2. 근거 계층 (확인)

| 순위 | `date_basis` | 읽는 곳 | `confidence` 시작값(추정) | 처리 |
|---|---|---|---|---|
| 1 | `api_field` | 법령·행정규칙·eCFR API 날짜 필드 | 0.95 | 그대로 |
| 2 | `text_effective` | 본문 앞 약 6,000자의 시행 문구 | 0.95 | 그대로 |
| 3 | `page_field` | 웹 화면 날짜 칸 | 0.9 | 그대로 |
| 4 | `text` | 그 밖 본문·표지 문서 날짜 | 0.8 | 발행일 칸으로 |
| 5 | `file_name` | 파일 이름 날짜(연도가 앞인 꼴만) | 0.7 | 노란 표시 |
| 6 | `collection` | 수집일 | 0.3 | 시행일 칸 비움 + `collection_only` |

- 칸마다 가장 높은 순위 근거 하나를 쓴다. `date_basis`·`confidence`는 `effective_date`를 고른 근거 기준(없으면 그다음 채운 칸) (제안).
- `confidence < 0.8`은 화면 노란 표시, 답에서는 "가능성"으로만.
- 비교 기준선: 이전 검증에서 본문 시행 문구 144/144, 파일 이름 6/13 일치(확인) → 본문이 파일 이름보다 앞.

### 9-3. 기관별 규칙표 (확인, 실제 화면은 12/7 확인)

| 출처 | 제정일 | 시행일 | 개정일·판 | 비고 |
|---|---|---|---|---|
| LAW | 연혁의 "제정" 판 | API 시행일자 | 공포일자·공포번호·제개정구분 | 폐지일자 → `doc_status=withdrawn`(07) |
| MFDS | 행정규칙 연혁 "제정" | API 시행일자(부칙 시행일) | 발령일자·발령번호. 게시판은 고시번호·고시일, 없으면 등록번호·등록일 | 행정규칙 API 우선 |
| FDA | First published(있으면) | — (가이던스는 시행일 개념 약함) | 화면 `Content current as of`, 표지 연월·Revision, 본문 `Document issued on` | Docket `Posted`는 새로 만듦 |
| EMA | First published | PDF 본문 `Date for coming into effect`, 화면 `Legal effective date` | 표지 날짜, `Document history Revision N` | |
| ICH | — | — | 목록 갱신 시각, PDF `Step 4 version dated`·`Adopted on` | R2·R3은 다른 규정이 아니라 판 |
| WHO | `First issued` | — | TRS 호수·Annex·연도, `Updated` | |
| EC | — | EudraLex 표지 `Deadline for coming into operation`(가장 늦은 것) | 관보 게재일 | |
| 기타(`OTH-*`) | — | — | — | 규칙 없음 → `pattern_missing` |

### 9-4. `date_rules` 형식 (수집-R14)

```yaml
date_rules:
  approved: false            # 사람이 화면 보고 PR로 true
  approved_by: null          # PR 번호(제안)
  fields:
    - {name: effective_date, where: page, selector: "…", label: "Legal effective date", basis: page_field}
    - {name: enacted_date,  where: page, selector: "…", label: "First published", basis: page_field}
    - {name: effective_date, where: text, regex: "Date (for|of) coming into effect\\s*:?\\s*(.+)", pick: latest, basis: text_effective}
    - {name: effective_date, where: api, field: "시행일자", format: "%Y%m%d", basis: api_field}
  history: {where: page, selector: "…", row: "Revision (\\d+)"}     # 2차(판 이력 화면)
  listing: {rows: {selector: "…", cols: {title: 1, date: 3, status: 6}, col_links: {pdf_url: 2}}}  # 2차
```

| 칸 | 값 |
|---|---|
| `name` | `enacted_date`·`effective_date`·`revised_date`·`published_at`·`version_label` |
| `where` | `api`·`page`(1차는 정적 HTML의 CSS 선택자, 2차는 Playwright)·`text`(본문 앞)·`file_name` |
| `pick` | `first`(기본)·`latest`·`earliest` |
| `basis` | §9-2 값 중 하나 |
| 승인 | `approved: false`인 출처는 날짜를 뽑지 않고 `pattern_missing`. 단 `api_field`는 API 필드라 승인 없이 사용(제안) |
| 초안 | Claude가 페이지를 보고 만들고 사람이 PR로 승인(FR8) |

### 9-5. 안전장치와 `check_needed` 코드 (확인)

| 장치 | 규칙 | 결과 |
|---|---|---|
| 날짜를 만들지 않음 | 달력 검사, 1950-01-01 이후만. LLM이 낸 날짜는 쓰지 않음 | 버림 |
| 미래 날짜 | 수집일보다 뒤는 시행 문구(`text_effective`·`api_field` 시행일)일 때만 받음 | 버림 |
| 옛 판 이력 | 같은 글의 문서 날짜보다 앞선 시행 문구는 옛 판 이력 → 버림 | 버림 |
| 순서 모호 | `02-02-2025`처럼 일·월 순서를 모르는 꼴은 읽지 않음 | 버림 |
| 차단 의심 | `suspect_block=True`면 날짜를 쓰지 않음 | `crawl_suspect` |
| 수집일까지 내려감 | — | `collection_only` |
| 근거끼리 충돌 | 같은 칸에 순위 같은 근거가 다른 날짜(제안: 7일 넘게 차이) | `date_conflict` |
| 같은 날짜 다른 해시 | §8 | `same_date_review` |
| 목록 페이지 | `kind=list_page`면 날짜 하나로 답하지 않음 | `list_page` |
| 패턴 없음 | 승인 전·규칙 없는 출처 | `pattern_missing` |
| 사유 요약 검증 UNSURE | 2차 | `unsure` |

### 9-6. 저장

- 판 항목(레지스트리)에 `enacted_date, effective_date, revised_date, published_at, version_label, date_basis, date_snippet, confidence, check_needed[]` 저장. `date_basis`(어디서 읽었나)와 `version_basis`(무슨 날짜인가)를 둘 다 저장(확인).

### 9-7. 단위 테스트 — 만들 것 (예문은 구현 때 작성)

`tests/unit/test_dates.py`에 아래 경우마다 예문 1개 이상을 만든다.

| 묶음 | 경우 |
|---|---|
| 근거 계층 | API 필드만 / 본문 시행 문구 + 파일 이름 날짜(본문이 이김) / 화면 칸만 / 아무것도 없음(collection) |
| 한국 문구 | "이 고시는 2024년 8월 1일부터 시행한다" / "공포한 날부터 시행한다"(공포일로) / 부칙 "다만, 제n조의 개정규정은 …부터 시행"(조항별 — 07로 넘김) |
| 영문 문구 | `Date for coming into effect: 25 August 2023` / `Deadline for coming into operation` 여러 개 → 가장 늦은 것 / `Document issued on` |
| 안전장치 | 1949년 날짜 / 수집일 뒤 발행일 / 문서 날짜보다 앞선 시행 문구 / `02-02-2025` / 차단 페이지 |
| 형식 | `2024.8.1.` `2024. 8. 1.` `20240801` `1 Aug 2024` `August 1, 2024` |
| 승인 | `approved: false` → `pattern_missing`, API 필드는 사용 |

## 10. 결과 CSV 만들기 [1차] (수집-R15)

### 10-1. 칸 (18칸, 순서 고정, 정본 `contracts/collect_result.schema.json`)

| 칸 | 1차 채우는 값 |
|---|---|
| `site_code` · `url` | 입력 행 그대로 |
| `kind` | `regulation`·`list_page`·`not_a_regulation`·`version_of` |
| `version_name` | 판 표기(`version_label`) |
| `enacted_date` · `effective_date` · `revised_date` | `YYYY-MM-DD` 또는 빈 값 |
| `date_basis` · `date_snippet` · `confidence` | §9. `confidence`는 소수 2자리 |
| `is_current` | LATEST 판이고 `doc_status=final`이면 `true` |
| `status` | `NEW`·`CHANGED`·`UNCHANGED`·`QUARANTINED`·`BLOCKED`·`NOT_FOUND`·`ERROR` |
| `reason_summary` · `reason_quote` | **1차는 비움**(2차 §15) |
| `source_url` | 실제로 읽은 주소(`final_url`) |
| `check_needed` | 코드 여러 개면 `;`로 잇기(제안). 빈 값 = 확인 불필요 |
| `ref_enfc` · `diff_vs_ref` | 웹 CSV에서는 비움. 평가 스크립트가 참조 목록 CSV를 로컬에서 읽을 때만 채움(11) |

### 10-2. 만드는 법

- 값은 레지스트리 `RES#{run_id}#{site_code}` 결과 행에 저장, CSV는 요청 때 만든다(새 Lambda 없음, `rqa-web-api`가 만듦 — 10 문서). 한 실행의 행은 GSI2(`res_run_id`, `site_code`) Query 1번으로 읽는다(03 §2.1).
- `is_current`는 저장하지 않고 CSV를 만들 때 계산: `LATEST`가 가리키는 판 + `doc_status = final` + `valid_to = 99991231`(03 §2.2).
- 공통 함수 `common/rqa_common/collect_result.py` (제안): `rows_for_run(run_id) -> list[dict]`, `to_csv(rows) -> bytes`. 웹 API와 평가 스크립트가 같이 쓴다.
- 행 단위: 입력 행 1개 = CSV 행 1개. 기본은 가장 최근 실행(`RUN/LATEST`).
- 파일: UTF-8 **BOM 포함**(엑셀 한글 깨짐 방지, 대응표 S2), 줄바꿈 CRLF, RFC 4180 따옴표.
- 결과 행이 하나도 없으면 머리 행만.

## 11. 손으로 받은 파일을 `raw/`에 넣는 절차 [1차]

브라우저가 필요한 사이트(FDA 목록·EMA 일부 등, `fetch.browser: true`)와 1차에서 막힌 사이트는 사람이 받아 넣는다.

| # | 할 일 | 명령·규칙 |
|---|---|---|
| 1 | 사람이 브라우저로 파일을 받는다 | 로그인·CAPTCHA가 필요한 페이지는 수집하지 않는다(수집-R9) |
| 2 | 넣기 | `python ingest/collect/manual_put.py --doc-id <id> --source <SRC> --url <원 주소> --file <경로> [--run-id collect-YYYY-MM-DD-n] [--note "…"]` |
| 3 | 스크립트가 하는 일 | 다운로드 Lambda와 **같은 함수**로 §6 검사 → §5 해시·판정 → §9 날짜 → §7 원문·사이드카(`collector.stage = "manual"`, `trigger = "manual"`, `ai_assisted = false`, `http = null`) → §5-3 레지스트리 트랜잭션 → 결과 행 |
| 4 | 매니페스트 | `--emit-manifest`면 NEW·CHANGED만 `manifests/{run_id}.json`으로 쓰고 경로를 출력 |
| 5 | 적재 | `aws stepfunctions start-execution --state-machine-arn <rqa-ingest> --input '{"manifest_key":"manifests/<run_id>.json"}'` |
| 6 | 기록 | `docs/worklog.md`에 누가·언제·어느 주소에서 받았는지 |

- 같은 `--run-id`로 여러 파일을 넣고 마지막에 한 번 `--emit-manifest`(제안).
- 권한: 개발자 역할(`rqa-developer`)로 실행. 계정 확인(`sts:GetCallerIdentity`)이 `allowed_accounts`에 없으면 중단.

## 12. 관찰 [1차]

- CloudWatch 기본 로그만(문서당 JSON 한 줄, §4). 지표·알람·대시보드는 2차.
- 확인 쿼리(Logs Insights, 제안): `fields source, status | stats count() by source, status`.

## 1차 구현 순서 (PR 단위)

| PR | 내용 | 의존 |
|---|---|---|
| C1 | `config/sources.yaml` 골격 + `contracts/sources.schema.json`(04에 요청) + 로더 `ingest/collect/config.py` + 테스트 | 04 |
| C2 | `eval/sample_s1.py` + 테스트 → `config/s1_sample.csv` | C1 |
| C3 | `common/rqa_common/dates.py` + `tests/unit/test_dates.py` | C1 |
| C4 | 파일 검사·해시·판정 순수 함수 `ingest/collect/core.py`(AWS 없이) + 테스트 | C1 |
| C5 | 레지스트리·S3 기록 `ingest/collect/store.py`(트랜잭션) + moto 테스트 | 03, C4 |
| C6 | Lambda 4종 핸들러 `ingest/collect/handlers/*.py` | C3~C5 |
| C7 | `rqa-collect` ASL(`ingest/collect/statemachine.asl.json`) — CDK는 05 | C6, 05 |
| C8 | `ingest/collect/manual_put.py` | C4, C5 |
| C9 | `common/rqa_common/collect_result.py` + CSV 테스트 | C5 |
| C10 | 표본 50건 실행·결과 정리(`docs/worklog.md`) | 전부 |

## 1차 끝났다는 증거 (수용 기준)

- [ ] `sample_s1.py`를 두 번 돌리면 같은 파일이 나오고, 층별 건수가 §2-1과 맞다.
- [ ] 표본 실행 뒤 기관 8개 층 모두 1건 이상 `raw/`에 있고, 입력 행마다 `status`가 있다(S1).
- [ ] 결과 CSV(표본 50행)의 모든 행에 날짜 또는 `check_needed`가 있다(S2).
- [ ] 같은 입력으로 수집을 두 번 돌리면 두 번째는 전부 `UNCHANGED`이고 레지스트리 판 수가 그대로다.
- [ ] 매니페스트가 `contracts/manifest.schema.json`을 통과하고 NEW·CHANGED + `kind=regulation`만 담는다.
- [ ] 차단 패턴 페이지가 판으로 저장되지 않는다(`BLOCKED`, `crawl_suspect`).
- [ ] `manual_put.py`로 넣은 파일이 다운로드 Lambda로 받은 파일과 같은 사이드카·레지스트리 모양이다.
- [ ] `test_dates.py`의 모든 묶음(§9-7)이 통과한다.
- [ ] CSV가 엑셀에서 한글이 깨지지 않는다(BOM).

---

# 2차 절

## 13. 2차 구조 변경 [2차]

| 항목 | 1차 | 2차 |
|---|---|---|
| ③ 다운로드 | inline Map | Distributed Map(`ItemReader` S3 JSON, `ItemBatcher`, `ToleratedFailurePercentage` 시작값 20(추정)) + `ResultWriter` → `staging/crawl/run_id=…/` |
| 실행 시작 | 수동 | EventBridge Scheduler 매일 KST 새벽 1회(`Asia/Seoul`), 이름 `collect-YYYY-MM-DD`(같은 이름 거부), 재시도 2회 |
| 범위 | 표본 50 | 247건 전체(날짜 식별·결과 CSV), 조항 적재는 `kind=regulation`만 |
| 주기 | — | `cycle` + 레지스트리 `last_checked_at`로 탐색 단계에서 거름 |
| 운영 알림 | — | SNS 운영 토픽(실패·부분 실패만). 개정 알림은 적재 SF(07) |
| 이력 | — | 3차: S3 Tables `crawl_history`(`MERGE INTO`, run_id 키) |

## 14. 브라우저 수집 [2차]

| 항목 | 규칙 |
|---|---|
| Playwright Lambda | 컨테이너(ARM64, Chromium + 한글 폰트 — FDA headless 크래시 대응), 목록·JS가 필요할 때만. 메모리 2GB → 실패 시 4GB |
| `fetch.*`·`match.*` | `wait_for` 뜬 뒤 읽기, `main_link`로 본체 링크, `link_pattern`·`attach_pattern`으로 첨부 고르기(EMA "View") |
| AI 보완 순서 | ① HTTP 직접 → ② Playwright 셀렉터 → ③ Harness 수집 에이전트 + Browser가 URL·날짜·셀렉터 후보만 JSON으로 반환(쓰기 권한 0) → ④ 다운로드 Lambda가 허용 도메인·형식 검사 뒤 다시 받기 → ⑤ 실패·로그인·CAPTCHA면 FAILED + 알림 |
| Harness 호출 | `arn:aws:states:::bedrockagentcore:invokeHarness`(Request Response만, Task 최대 15분, 반환은 마지막 답 텍스트). 지시문에 JSON 한 덩어리 답 고정, 제한 시간 15분 이하, SF 역할에 InvokeHarness + InvokeAgentRuntime(수집-R11) |
| 새 URL | `sources.yaml` PR 후보로만(자동 반영 없음) |
| 수집 페이지 | 신뢰 불가 입력. 페이지 안 지시문을 따르지 않고 허용 도메인만 연다 |

## 15. 가짜 개정·차단 대응 전부 [2차] (수집-R10, 문턱값 = 시작값)

| 상황 | 규칙 | 결과 |
|---|---|---|
| 차단·점검 페이지 | `block_patterns`(1차) + 이전 본문 ≥ 2,000자인데 새 본문 < 20%면 새 판 없음. 형식을 바꾼 첫 실행만 `content_verified` 예외 | `BLOCKED`, 재시도·새 판 없음 |
| 목록·허브가 하루 빠졌다 돌아옴 | 현재 판과 해시가 다르면 과거 판 중 같은 `content_hash`를 먼저 찾아 그 판으로 되돌림 | `UNCHANGED`, 알림 없음 |
| 판 표기 같고 본문만 바뀜 | 새 판을 만들지 않고 새 본문을 `review/`에 보관 → 검토함 `same_label_changed`. 승인되면 `.r2` 판 | 검토 |
| 매일 바뀌는 목록 | `kind: list_page`는 판·KB·그래프·알림 대상 아님 | 레지스트리만 |
| 공식판 ≠ 현행본(eCFR 연간판) | 현행 시행일이 더 늦으면 검토함(S1에 CFR이 있을 때만) | 검토 |
| 해시 흔들림 | `hash.mode: rows`(표 화면: `wait_for` 뒤 행 정렬 텍스트), PDF는 파일 해시가 달라도 텍스트 같으면 `UNCHANGED` | — |
| 같은 호스트 연속 실패 | 연속 2회(안내 페이지·429·연결 실패, 403 제외)면 그 실행 남은 요청 생략 + 생략 기록(DynamoDB 호스트 상태 `PK=HOST#{host}`, 제안). 본문 200자 미만이면 브라우저로 다시 | 생략 |
| robots.txt | 기본 따름. 다른 길이 없을 때만 `robots_override: true` + `reason`, 예외 건수를 결과·보고서에 | — |
| 허브(목록) 페이지 | 실행당 1번 읽고 `raw/`에 저장 안 함. 매칭 0건이면 실패가 아니라 검토함 `hub_mapping_missing` | 검토 |
| 첨부 | 키 `{doc_id}#{기관 파일 ID}`, 받은 첨부는 다시 안 받음 | — |
| 요청 간격 | 기본 0.4초, Crawl-delay가 크면 그 값(최대 60). FDA 60초·실행당 15건 | — |
| 막힌 호스트 재시도 | 6 → 12 → 24 → 48 → 72시간 뒤 1건씩 | 3차 |
| 폐지 | 목록에서 3회 연속 사라지면 `WITHDRAWN` 후보 → 검토함 | 검토 |
| 출처별 | 법령: 판 주소(`admRulSeq`) 아닌 현행 주소(`admRulId`), `[별표 N]`만 받고 `[별지 서식]` 제외 · 식약처 게시판: 법령 API 먼저, 첨부 중 "이전 이력" 제외 · FDA: 처음부터 Playwright, "내보내기" 버튼 화면 피함 · EMA: 판 날짜는 서버 Last-Modified · WHO: `/sorry` 패턴, IRIS는 REST 또는 브라우저 | — |

- 문턱값을 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다.

## 16. 사유 요약 [2차] (수집-R15)

| 단계 | 규칙 |
|---|---|
| 재료 | ① 기관이 쓴 개정 이유(법령 API 제·개정 이유, EMA Document history 설명, FDA 표지 개정 메모) ② 판이 2개 이상이면 `meta.clause_change` 요약을 판 단위로 모음(07 Map B) ③ 둘 다 없으면 빈 값 |
| 생성 | LLM(`/rqa/models/compose` 계열, 제안: 별도 키 `/rqa/models/reason`) 1~2줄 + `reason_quote` |
| 인용 대조 | `reason_quote`가 원문에 글자 그대로 없으면 버리고 한 번만 다시. 8자 미만 인용 거부 |
| 검증 | 다른 호출에 원문 구절 + 요약만 → `CORRECT`·`WRONG`·`UNSURE`. WRONG 버림, UNSURE → `check_needed=unsure` |
| 신구조문 대비표 | 현행 본문이 아니라 변경 정보로만(적재-R18) |
| 실행 위치 | 적재 SF의 abox-load 뒤(07 §13) — 날짜는 코드, 요약만 LLM |
| 프롬프트 | `prompts/`에 프롬프트 명세(역할·입력·규칙·출력 JSON `{summary, quote}`·금지: 날짜 생성) |

## 17. 관찰·알람 [2차] (수집-R9)

| 알람 | 조건 시작값(추정) |
|---|---|
| 신선도 | `freshness_hours > 48` |
| 탐색 급감 | 지난 실행 대비 50% 넘게 감소 |
| 기대 건수 | 탐색 < S1 고정 목록 |
| 실패·격리 | > 0 |
| AI 보완 반복 | 같은 출처 3회 연속 |
| SF·Scheduler 실패 | 기본 지표 |

- 지표(EMF, 차원 `source`): `discovered, new, changed, unchanged, failed, quarantined, blocked, ai_assisted, download_ms, bytes, freshness_hours`.
- 패턴 승인 화면(웹 2차)은 10 문서. 승인 결과는 여전히 PR로 `sources.yaml`에 반영.

## 2차 구현 순서 (PR 단위)

| PR | 내용 |
|---|---|
| C11 | 다운로드 Map을 Distributed Map + ResultWriter로 교체, 247건 실행 |
| C12 | §15 규칙 1개씩(차단 20% → 해시 되돌림 → same_label → 호스트 상태 → robots_override → 허브·첨부) + 각 단위 테스트 |
| C13 | Playwright Lambda 컨테이너 + `fetch`·`match` 칸 |
| C14 | Harness 수집 에이전트(CDK는 05) + SF invokeHarness 분기 |
| C15 | Scheduler + `cycle` 거름 + SNS 운영 알림 |
| C16 | EMF 지표·알람(Observability 스택은 05) |
| C17 | 사유 요약 + 인용 대조 + 검증 호출 |

## 2차 끝났다는 증거 (수용 기준)

- [ ] 247건 날짜 식별이 끝나고 사이트별 추출률·`check_needed` 분포·걸린 시간이 작업 로그에 있다.
- [ ] §15의 각 규칙에 단위 테스트가 있고, 차단 페이지·하루 빠진 목록·같은 표기 본문 변경 픽스처가 새 판을 만들지 않는다.
- [ ] Scheduler 실행이 같은 날 두 번 시작되지 않는다(이름 거부).
- [ ] 사유 요약이 실린 행은 모두 `reason_quote`가 원문에 글자 그대로 있고 검증이 CORRECT다.
- [ ] 신선도·탐색 급감·기대 건수 알람이 시험 입력으로 울린다.
- [ ] Harness가 반환한 URL은 허용 도메인 검사를 거쳐 다운로드 Lambda가 받았고, Harness 역할에 쓰기 권한이 없다.

## 3차 (이름만)

후보 탐색(S3 단계, `meta.source_candidate`, `topics.yaml` 관련도) · A2A · S3 Tables `crawl_history` · 막힌 호스트 시간 간격 재시도 · 개정 중요도.
