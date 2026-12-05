# 15 테스트 전략

> 무엇을 어디서 어떻게 시험하는지: 원칙, 테스트 층과 마커, 폴더 불변식, 영역별 필수 테스트, 픽스처 규칙, 가짜 어댑터, CI 잡, 사람이 하는 확인, 품질 기준과 커버리지 하한, 금지를 정한다.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 테스트 원칙 · 층별 도구·장소·AWS 호출 여부 · pytest 마커와 `make` 대상 · `tests/` 폴더 이름과 불변식 · 영역별 필수 테스트 목록(작업 ID별) · 픽스처·테스트 데이터 규칙 · 가짜 어댑터 사용법 · CI 잡 이름과 단계별 구성 · 사람이 하는 확인 목록 · 품질 기준과 커버리지 하한 · 테스트 금지 사항 | 골든셋 형식·`check_gold`·지표 계산식·게이트 계산(→ `12-eval.md`) · 계약 값(ID·경로·스키마·오류 코드·CSV 18칸, → `05-contracts.md`) · DDL·컬럼(→ `04-data-model.md`) · 파서·분할 규칙(→ `07-parse-ingest-kb.md`) · CDK 스택·IAM·배포 순서·워크플로 파일 본문(→ `13-infra-security-ops.md`) · `make` 대상의 구현·3.9 빌드 절차·import 방향 규칙 본문(→ `03-architecture.md`) · 작업 단위 카드와 의존·AI-DLC scope(→ `14-delivery-plan.md`) · 요구 → 테스트 추적(→ `16-traceability.md`) |

근거: `AGENTS.md` 3·5·7절 · `CONTRIBUTING.md` 7절 · `.github/workflows/ci.yml` · 받은 02 §3·§3.1·§4.9 · 받은 11 §8·§9·§11~§13 · 받은 06 §9-7 · 받은 07 §13 · 받은 08 단위 테스트 필수 · 받은 09 §4 · 받은 10 수용 기준 · 받은 05 · 받은 prompts README §4·§5 · 받은 P00~P08 · 받은 골든셋 v0.1 README · `aidlc/spaces/default/memory/org.md` Testing Posture · D-015·D-016·D-017·D-018·D-019

## 0. 한눈에

| 항목 | 값 |
| --- | --- |
| 원칙 | 자동 테스트는 AWS 호출 0 · 규제 사이트 호출 0 · 모델 호출 0. 가짜(mock)로 시험하고, 실제 호출은 사람이 수동으로 |
| 에이전트(Claude)가 하는 것 | 코드 · 단위 테스트 · `cdk synth`까지. 배포·실호출·실제 채점은 사람이 로컬(WSL)에서 |
| 기본 명령 | `make lint` · `make typecheck` · `make test` · `make test-py39` · `make contracts` · `make synth` · `make check`(`lint`·`typecheck`·`test`·`contracts`·`synth` + `check-policy` + `lint-md`. `test-py39`는 들지 않고 `py39` 잡이 돈다, `03-architecture.md` 정본)(D-025) |
| pytest 마커 | `live` · `aws` · `golden` · `pg` · `py39`. `make test` = `-m "not live and not aws and not golden and not pg"` |
| 테스트 폴더 | `tests/unit/` · `tests/fixtures/` · `tests/golden/` · `tests/live/` + 패키지별 `kg/tests/` · `web/api/tests/` · `web/spa/tests/` · `infra/cdk/tests/` |
| 테스트의 출처 | 영역 문서의 수용 기준과 받은 프롬프트의 "끝났다는 증거" |
| CI | `ci.yml`에 잡을 더한다: 지금 `policy`·`pr-rules` → [1차] P00 `build-test`·`py39` → P01 `pg` → P07 `web` → [2차] Q07 `parse-ci.yml` → Q17 `eval.yml`·`cd.yml`(수동 실행) |
| 커버리지 하한 | 줄 커버리지 80%(Python `pytest-cov`, SPA `vitest`). 9.3절 |

```text
[1차] P00 lint·typecheck·test·contracts 바닥 + 커버리지 → P01 synth 불변식 + pg 컨테이너 → P02~P07 영역별 단위·통합
      → P08 평가 도구 테스트 → (사람) 다음 배포일에 작업의 단계 S 확인 · tests/live · 골든셋 실행
[2차] Q07 parse-ci → Q16 promptfoo 형식 → Q17 eval.yml · cd.yml
```

## 1. 원칙

| # | 원칙 | 근거 |
| --- | --- | --- |
| 1 | 비용이 드는 모델·클라우드 호출보다 mock 테스트를 먼저 쓴다 | `AGENTS.md` 5절 |
| 2 | 자동 테스트는 AWS와 외부 규제 사이트를 부르지 않는다. `tests/live`는 사람이 수동으로만 | `AGENTS.md` 3·7절, 받은 11 §8 |
| 3 | 새 코드에는 단위 테스트를 같이 쓴다(같은 PR). 순서는 구현 뒤 테스트(`org.md` 기본값 test-after) | 받은 02 §6 테스트, 받은 P00~P08 "테스트와 함께" |
| 4 | 계약(스키마·ID·S3 경로·CSV 18칸)은 스키마와 예제 검증으로 지킨다. 글자 하나까지 같은지 테스트로 본다 | 받은 P00, 받은 05 수용 기준 |
| 5 | 테스트는 문서의 수용 기준에서 나온다. 수용 기준 한 줄에 증거(테스트·명령)가 하나 이상 있어야 한다 | 받은 prompts README §4 |
| 6 | LLM·KB·SQL·S3·레지스트리는 포트 뒤에 두어 가짜로 바꿔 끼운다. 가짜도 진짜와 같은 계약 테스트를 통과한다(D-027) | 받은 02 §4.9, 받은 P06·P08 |
| 7 | 정답(골든셋)은 사람이 확정한다. 코드·에이전트가 만들거나 고치지 않는다 | 받은 P08, `12-eval.md` 0절 |
| 8 | 숫자 기준은 시작값이다. `config/thresholds.yaml`에 두고, 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다(D-024) | 받은 prompts README §6, 받은 11 §9-1 |
| 9 | `develop` CI가 빨가면 다른 일보다 먼저 `fix/`로 고친다 | `CONTRIBUTING.md` 7절 |

## 2. 테스트 층

근거: 받은 prompts README §5 "어디서 무엇을 하나" · 받은 11 §8 · 받은 02 §3 · 받은 P00~P08.

| 층 | 무엇을 | 도구 | 어디서 | AWS 호출 | 처음 만드는 작업 |
| --- | --- | --- | --- | --- | --- |
| 정적 검사 | 코드 형식·문법·타입 · 폴더 import 방향 · 비밀·계정 ID·승인 우회 변수·픽스처 크기 · Markdown | `make lint`(`ruff check` + `ruff format --check`, SPA는 `eslint`) · `make typecheck` · `import-linter`(D-026) · `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` | 클라우드 세션 · PC · CI | 없음 | 정책 검사는 있음 · 나머지는 [1차] P00 |
| 단위 | 순수 함수(표본 뽑기·날짜·판정·`clause_key`·분할·인용 검증·SSE 파서·ID 규칙·SQL 공통 WHERE·지표) | `make test` · `vitest`(SPA) | 클라우드 세션 · PC(재확인) · PR CI `build-test` | 없음 | [1차] P00 |
| 3.9 런타임 | 공용·Glue 코드가 Python 3.9에서 도는가 | `make test-py39`(마커 `py39`, 절차는 `03-architecture.md`) | PC · PR CI `py39` | 없음 | [1차] P00 |
| 계약 | `contracts/*.schema.json` 자체 검사 · `examples/*.json` 검사 · `rqa_common.schemas`와 일치 · 스키마 이력 하위 호환(첫 MINOR 올림 PR부터, D-027 · D-103) | `jsonschema` · `make contracts` | 클라우드 세션 · PC · PR CI `build-test` | 없음 | [1차] P00 |
| 통합(가짜 AWS) | 핸들러·저장소·API 흐름을 가짜 S3·DynamoDB·Data API·Runtime·JWKS로 | `moto` · `rqa_common.adapters.fake` · FastAPI `TestClient` · 로컬 `uvicorn` 가짜 모드 | 클라우드 세션 · PC · PR CI `build-test` | 없음 | [1차] P02(moto) · P06·P07(가짜 Runtime) |
| 합성(`cdk synth`) | 스택 합성 · 리소스 불변식 · IAM 와일드카드 · 계정 가드 · cdk-nag(경고만) | `cdk synth` · `aws_cdk.assertions` · `make synth`(자리표시 계정) | 클라우드 세션 · PC · PR CI `build-test` | 없음(자격 증명 없이) | [1차] P01 |
| SQL(PostgreSQL 컨테이너) | 마이그레이션 적용·롤백 · 그래프·`revision_chain`·검색 조건 SQL을 실제 PostgreSQL에서(D-050) | `pytest -m pg` · `rqa_common/adapters/pg_local.py` · PostgreSQL(pgvector) 서비스 컨테이너 | PR CI `pg` · PC(컨테이너가 있을 때) | 없음 | [1차] P01(마이그레이션) · P05·P06 · [2차] Q10 |
| E2E | 질문 1개 → 단계 → 답 + 카드 · CSV 열림 | 가짜 Runtime 로컬 / 실제는 사람이 배포 뒤 | 가짜: 세션·PC / 실제: 사람 PC | 가짜: 없음 / 실제: 있음 | [1차] P07 가짜 · 단계 S8 실제 · [2차] Q15 화면별 |
| live 수동 | 실사이트 수집 1건씩 · 실제 KB Retrieve 1회 | `tests/live/`(마커 `live`) | 사람 PC(WSL) | 있음(AWS·외부 사이트) | [1차] P02부터 |
| 골든셋 평가 | `check_gold` · `run_qa.py` · `run_dates.py` · 파싱 대조 | `tests/golden/` · `eval/` · `make check-gold`·`eval-qa`·`eval-dates`(P08) · `make golden` = `pytest tests/golden/parse`(Q07) | 가짜 모델·픽스처 원문: 세션·PC·CI / 실제 원문·채점: 사람 PC | 가짜: 없음 / 실제: 있음 | [1차] P08 · [2차] Q07·Q16·Q17 |
| 배포 확인 | 단계 S0~S9 증거 · 컨테이너 스모크 · KB 스모크 · Aurora `rqa_test` 스모크 | 받은 P09 체크리스트 · `eval/kb_smoke.py` · `docker buildx` + RIE | 사람 PC(WSL) | 있음 | [1차] 머지한 작업의 단계를 다음 배포일에(D-037 · D-102) |

| 마커 | 뜻 | `make test`에 | 도는 곳 |
| --- | --- | --- | --- |
| (표시 없음) | 단위 · 계약 · 가짜 통합 · 합성 | 포함 | `build-test` |
| `live` | 실사이트·실 KB 호출 | 제외 | 사람 PC에서 수동만 |
| `aws` | 실 AWS 호출(실 어댑터 계약 테스트 포함) | 제외 | 사람 PC에서 수동만 |
| `golden` | 실제 원문·DB가 있어야 하는 골든셋 검사(사람 실행) | 제외 | 사람 PC(Q&A·날짜 골든의 DB 대조는 `make check-gold`) |
| `pg` | PostgreSQL이 있어야 하는 SQL 테스트 | 제외 | `pg` 잡 · 컨테이너가 있는 PC |
| `py39` | 3.9 venv에서도 돌아야 하는 테스트(공용·Glue 코드) | 포함 | `build-test`와 `py39` 잡 둘 다 |

- `make test` = `pytest -m "not live and not aws and not golden and not pg"`(D-025). 받은 02 §3의 `unit` 마커는 두지 않는다. 표시가 없으면 기본 실행이다.
- 골든 파일의 형식 검사·v0.1 변환 결정성·`check_gold --source fixture`는 원문·DB가 필요 없으므로 표시 없는 단위 테스트다(`golden` 마커가 아니다).
- 파싱 골든 대조(합성 글)도 마커 없이 `tests/golden/parse/`에 둔다. `make golden` = `pytest tests/golden/parse`이고 `parse-ci.yml`이 같은 명령을 돈다. pytest `testpaths`가 `tests/golden`을 빼므로 `make test`에서는 돌지 않는다(D-102).
- `pg` 테스트는 환경 변수 `RQA_TEST_PG_DSN`이 없으면 건너뛴다(조건이 있는 skip). 클라우드 세션에 PostgreSQL이 없어도 `make test`는 영향을 받지 않는다.
- 클라우드 세션은 AWS 자격 증명이 없다. 대량 호출도 하지 않는다(받은 prompts README §2·§5).
- 컨테이너 이미지는 세션에서 Dockerfile 정적 검사까지, 빌드·스모크는 사람이다(8절).

## 3. 폴더와 불변식

### 3.1 폴더 (받은 02 §3.1, 받은 11 §8)

| 폴더 | 두는 것 | 실행 | 순서 |
| --- | --- | --- | --- |
| `tests/unit/` | 순수 함수 · 불변식 · 지표 함수 · 채점 JSON 파싱 · 날짜 대조 · `moto` · 가짜 어댑터 · 가짜 JWKS | 로컬 · PR CI(AWS 없이) | [1차] P00부터 모든 작업 |
| `tests/fixtures/` | 여러 패키지가 같이 쓰는 픽스처. 시점 픽스처 한 벌 `tests/fixtures/kg_temporal/`(5절 #12) | 단위 · `pg` | [1차] P05 |
| `tests/golden/` | `qa/` · `dates/` · `parse/` 정답 · `schema/` · `check_gold.py` · (2차) `_ocr` 픽스처 | 형식 검사는 PR CI · 실제 원문 검사는 사람 로컬(1차) · 파싱 골든셋(마커 없음)은 `make golden`·`parse-ci.yml`(Q07) | [1차] P08 · [2차] Q07·Q17 |
| `tests/live/` | 실사이트 수집 1건씩 · 실제 KB Retrieve 1회 | 수동만 | [1차] P02부터 |
| `kg/tests/` | 빌더 · `tbox.py` · `graph_sql.py` | PR CI(`build-test`, SQL 실행은 `pg`) | 빌더 [1차] P05 · 나머지 [2차] Q10 |
| `web/api/tests/` · `web/spa/tests/` | FastAPI · SPA(`vitest`) | PR CI(`build-test` · `web`) | [1차] P07 |
| `infra/cdk/tests/` | synth 스냅샷 · 리소스 수 · IAM 와일드카드 · 계정 가드 | PR CI(`build-test`) | [1차] P01 |
| `eval/invariants.py` | 적재 결과 불변식 스크립트 | 적재 뒤 사람 | [1차] P08(EV-08) |

- 패키지별 테스트는 그 패키지 폴더에 둔다(받은 11 §8, 받은 05 §1). `infra/cdk/tests/`는 받은 13 §1의 트리 `tests/`가 근거다.

### 3.2 `tests/unit`의 불변식 (받은 02 §3.1)

| # | 불변식 | 만드는 작업 |
| --- | --- | --- |
| 1 | 같은 문서의 판 구간 겹침 0 | [1차] P05 |
| 2 | 현행 판 1개(문서마다) | P05 |
| 3 | `final`로 적재된 판 수 = 그 `parser_version`의 `parsed` 폴더 수 | P05 |
| 4 | ID 헬퍼 왕복: `clause_ver_id` ↔ `clause_key` + `version_id` | [1차] P00 |
| 5 | S3 키 빌더가 받은 03 §1 경로와 같음 | P00 |

- 불변식 1~3의 판정 함수는 `rqa_common/invariants.py` 한 곳에 둔다. 단위 테스트(가짜 데이터)와 적재 뒤 스크립트 `eval/invariants.py`(적재 결과)가 같은 함수를 부른다.
- 불변식 3의 경계: `kind = regulation`이고 파싱에 성공한 판만 센다(`list_page`·`BLOCKED`·파싱 실패·`rules_mismatch`로 실리지 않은 판은 양쪽에서 뺀다).
- 불변식 1의 구간 계산은 시작일 모름 센티널을 `version_id` 날짜로 바꿔서 한다(D-043, 규칙 정본은 `04-data-model.md`).
- 불변식 4·5는 P00 수용 기준이다(`03-architecture.md` 수용 기준). 정상·오류 예 각 2개 이상(받은 P00).

## 4. 영역별 필수 테스트

받은 문서의 "단위 테스트 — 만들 것" · "단위 테스트 필수" · 수용 기준 · 프롬프트의 "끝났다는 증거"에서 모았다. 파일 이름이 받은 문서에 있으면 그대로 쓰고, 없으면 그 작업이 이름을 붙인다. 한 줄이 한 묶음이며 묶음마다 정상·오류(경계) 경우를 둔다.

### 4.1 공통 패키지·계약 [1차 P00]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| ID 헬퍼 · S3 키 빌더(정상·오류 각 2개 이상) | `clause_ver_id` ↔ `clause_key` + `version_id` 왕복 · 키가 받은 03 §1 경로와 글자 그대로 같음 · ID 기준 벡터(`contracts/examples/ids.json`) 재현 | 받은 P00, 받은 02 §3.1, `04-data-model.md` 수용 기준 |
| 계약 검사 `make contracts` | 스키마(받은 9종 + 덧붙인 스키마, D-022) 자체 검사 · `examples/*.json`이 스키마를 통과 · `rqa_common.schemas`(Pydantic)와 일치 | 받은 P00, `05-contracts.md` 수용 기준 |
| 도구 입력·버전 꼴(D-027) | 도구 입력 스키마 검사 · `schema_version`이 `^1\.[0-9]+$` | `05-contracts.md` |
| 스키마 이력 하위 호환(D-027 · D-103) | 이전 예가 새 스키마를 통과 · 필수 칸·enum 값 삭제가 없음 · 검사기 자체 테스트 · `x-schema-version`. **첫 MINOR 올림 PR에서 만든다**(P00은 스키마 ↔ Pydantic 대조만) | `05-contracts.md` 1.3절 |
| 스키마 이름 대조 | 스키마의 이름·필수 필드·enum 값이 `05-contracts.md` 3~8절과 글자 하나까지 같음(PR 리뷰 + 테스트) | `05-contracts.md` 수용 기준 |
| 가짜 어댑터 계약 테스트(D-027) | 같은 테스트 묶음을 가짜(`adapters/fake.py`)와 `moto`를 물린 진짜 어댑터에 돌린다. 실 AWS에 돌리는 것은 `aws` 마커(사람) | 6.1절 |
| import 방향(D-026) | `import-linter`가 폴더 import 방향 위반 0 | `03-architecture.md` |
| 결과 CSV 머리 | 18칸 순서·이름, 첫 바이트 UTF-8 BOM, 13·14·17·18칸 빈 값 | `05-contracts.md` 수용 기준 |
| 봉투·오류 코드 | 반환이 봉투 · 오류 코드가 8종 안 · 0건은 `not_confirmed = true` | `03-architecture.md` 수용 기준 P06 |
| 로그 규칙 | 요청 1건 = JSON 로그 한 줄 · 금지 값 없음 · `mask_url` | `03-architecture.md` 수용 기준 P06·P07 |
| 픽스처 크기·형식 검사 | `scripts/check-policy.sh`가 5절 #11을 어긴 예에서 실패한다(일부러 어긴 예로 확인) | `AGENTS.md` 5절 |

### 4.2 수집 [1차 P02 · 2차 Q02·Q04]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| `tests/unit/test_sample_s1.py` | 가짜 입력 80행으로 층별 건수 · 결정성(두 번 돌려 바이트 동일) · `must` 교체 · `--per-site 3`이면 29 · `targets_public.csv` 결과가 `config/s1_sample.csv`와 같음 | 받은 06 §2-1, `06-collect-dates.md` 수용 기준 |
| `golden_docs.csv` 생성 | 받은 v0.1 `in_golden = Y` 24행에서 결정적으로 만들어지고, 수집 입력이 `s1_sample` ∪ `golden_docs` 64행(D-031) | `06-collect-dates.md` |
| `sources.yaml` 로더·검증 | 스키마 통과 · 잘못된 설정 거부 | 받은 P02 |
| 해시 정규화·판정(`core.py`) | 같음 · 바뀜 · 차단 · 없음 · 오류가 각각 맞는 `status`. 해시 정규화는 출처별 설정으로 빠져 있음 | 받은 P02 |
| 변경 골든 픽스처(D-036) | 직접 쓴 짧은 글로 재현: 변경 골든 C06(갱신일 문구만 바뀜)·C05(본문 같음)가 새 판을 만들지 않음 · C02~C04(본문 바뀜)가 새 판 1개 | `12-eval.md` 3.4절 |
| 수동 대상 행(D-029) | `hub_match`·`hub_search`·`browser`·`manual` 행이 `BLOCKED`(`manual_required`) · 같은 `site_code`에 직접 문서 주소가 있으면 `http`로 수집 | `06-collect-dates.md` |
| 차단·robots | 차단 패턴 페이지가 판으로 저장되지 않음(`BLOCKED`, `crawl_suspect`) · robots Disallow 입력이 `BLOCKED(robots_disallow)` | `06-collect-dates.md` 수용 기준 |
| 저장소·멱등(`store.py`, `moto`) | 같은 입력을 두 번 돌리면 두 번째는 전부 `UNCHANGED`이고 `VER#` 항목 수 그대로 · 입력 행마다 `RES#{run_id}#{site_code}` · GSI1에는 `VER#`만 | `04-data-model.md` 수용 기준 P02 |
| 매니페스트 | `manifest.schema.json` 통과 · `NEW`·`CHANGED` + `kind = regulation`만 | `06-collect-dates.md` 수용 기준 |
| `manual_put.py` | 손으로 넣은 파일이 다운로드 Lambda와 같은 사이드카·레지스트리 모양 | 받은 P02 |
| 네트워크 차단 | 자동 테스트의 네트워크 호출 0, 저장된 HTML·JSON 픽스처만 | 받은 P02, `06-collect-dates.md` 9.3절 |
| 수집 SF 합성 | `rqa-collect` ASL · `RqaIngest` 수집 부분이 `cdk synth`에 포함 | 받은 P02 |
| 2차 Q02 규칙별 | 차단 20% → 해시 되돌림 → `same_label` → 호스트 상태 → `robots_override` → 허브·첨부, 규칙마다 단위 테스트. 차단 페이지·하루 빠진 목록 픽스처가 새 판을 만들지 않음 · 같은 표기 본문 변경 픽스처는 `same_label_policy` 두 값의 분기(`review`면 새 판 없음, 기본 `auto_r2`면 `.rN` 판, D-072) · 변경 골든 C01(허브에서 찾은 새 문서가 옛 판을 대체) | `06-collect-dates.md` 수용 기준 Q02 |

### 4.3 날짜·결과 CSV [1차 P03 · 2차 Q01]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| `tests/unit/test_dates.py` 근거 계층 | API 필드만 / 본문 시행 문구 + 파일 이름 날짜(본문이 이김) / 화면 칸만 / 아무것도 없음(`collection`). 6단계 각각 1개 이상 | 받은 06 §9-7 |
| 한국 문구 | "이 고시는 2024년 8월 1일부터 시행한다" · "공포한 날부터 시행한다"(공포일로) · 부칙 "다만, 제n조의 개정규정은 …부터 시행"(조항별은 `07-parse-ingest-kb.md`로 넘김) | 받은 06 §9-7 |
| 영문 문구 | `Date for coming into effect: 25 August 2023` · `Deadline for coming into operation` 여러 개 → 가장 늦은 것 · `Document issued on` | 받은 06 §9-7 |
| 안전장치 | 1949년 날짜 · 수집일 뒤 발행일 · 문서 날짜보다 앞선 시행 문구 · `02-02-2025` · 차단 페이지 | 받은 06 §9-7 |
| 형식 | `2024.8.1.` · `2024. 8. 1.` · `20240801` · `1 Aug 2024` · `August 1, 2024` | 받은 06 §9-7 |
| 승인 | API 필드와 일반 추출기(본문·파일 이름)는 승인 없이 항상 돎 · 사이트별 `date_rules`는 `approved: true`일 때만 · 날짜를 못 찾았고 승인된 규칙이 없으면 `pattern_missing` · 날짜 근거가 수집일뿐이면 `collection_only` | 받은 06 §9-7, D-102 |
| 계속 처리 | 날짜를 못 찾아도 다음 행을 계속 처리 | 받은 P03 |
| `check_needed` 코드 | 7개 코드(`pattern_missing`·`crawl_suspect`·`collection_only`·`date_conflict`·`same_date_review`·`list_page`·`unsure`) 각각 1개 이상. `unsure`는 2차 Q01부터 쓰므로 1차는 나머지 6개 · 여러 코드가 겹치면 `pick_check_needed()`가 우선순위대로 한 값을 고름(함수와 수집 코드 테스트는 P02, 날짜 코드는 P03, D-038) | `06-collect-dates.md` 10.7절 |
| 결과 CSV(`collect_result.py`) | 머리줄 18칸 순서 · BOM · 빈 값 · `status`가 `NEW`·`CHANGED`·`UNCHANGED`인 행은 날짜 또는 `check_needed`(D-094) · 수집일까지 내려간 행은 `effective_date` 비고 `collection_only` · `ref_enfc`·`diff_vs_ref`는 어디에도 값 없음 | 받은 P03, `05-contracts.md` 수용 기준 |
| 2차 Q01 | 13·14칸이 채워져도 18칸 순서·이름 그대로 · `reason_quote`가 원문에 글자 그대로 있음(검증 `CORRECT`) | `05-contracts.md` · `06-collect-dates.md` 수용 기준 |

### 4.4 파싱 [1차 P04 · 2차 Q06·Q07]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 어댑터 3종 + `html` | `kordoc` 출력 픽스처 · 합성 XML · 텍스트 · PDF에서 `blocks` 스키마 통과. `law_cfr`는 enum 값과 합성 픽스처만(eCFR 어댑터 없음, D-103) | 받은 07 구현 순서, `07-parse-ingest-kb.md` 19.2절 |
| 분할·`clause_key` | method별 키 예 전부 · 정규화(`12조`·`제 12 조`·`§ 211.68`) · `doc_id` 꼴(예 `GMP고시` 아님) · 기관별 `if` 분기가 늘지 않음 | 받은 P04, `07-parse-ingest-kb.md` 19.2절 |
| 품질 검사 | 조항 수 ±10% · 급감 · 번호 건너뜀 · 빈 조항 · 누락 · 표 불일치 각각이 맞는 `kind` | `07-parse-ingest-kb.md` 19.2절 |
| 재현성 | 같은 입력 두 번 → `parser_version`·`text_sha` 같음 | `07-parse-ingest-kb.md` 수용 기준 |
| 핸들러(`moto` S3) | 이미 있는 `report.json`이면 재파싱 안 함 | `07-parse-ingest-kb.md` 19.2절 |
| 산출물 스키마 | 모든 `blocks.json`·`clauses.json`·`report.json`이 스키마 통과 | `05-contracts.md` 수용 기준 P04 |
| 골든셋 대조(있을 때) | 조항 수·경계 비교. 사람 검수 전 정답은 `status: draft` | 받은 P04 |
| 2차 Q06 | 스캔 쪽 PDF에서 Textract가 그 쪽만 부르고 두 번째 파싱에 다시 안 부름(`_ocr` 픽스처) | `07-parse-ingest-kb.md` 수용 기준 |
| 2차 Q07 | 파서 규칙을 일부러 망가뜨린 PR이 parse-ci에서 실패 · 일반 규칙 대체 경로 전환(PI-18) | `12-eval.md` 9.2절 |

### 4.5 적재·KB·그래프 [1차 P05 · 2차 Q08~Q10]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 변환 순수 함수 | 조항 → 행 · 간선 · 사이드카. Data API는 가짜 어댑터 | 받은 P05, `07-parse-ingest-kb.md` 19.2절 |
| 유효 구간 | 겹침 0 · 현행 판 1개 · 수집일이 시작일로 안 쓰임 · `window_state` 4종 · 같은 날짜 `.rN` 순 · 과거판을 나중에 넣어도 `SUPERSEDES`가 날짜 순으로 다시 이어짐 | `07-parse-ingest-kb.md` 19.2절, `08-graph.md` 수용 기준 |
| 시점 픽스처 `tests/fixtures/kg_temporal/` | 5절 #12의 일곱 경우 각각에서 구간·현행 판·사슬이 기대와 같음(단위는 가짜 어댑터, SQL은 `pg`) | 5절 |
| 사이드카 | 15필드 + `trust` · 날짜 정수(`YYYYMMDD`) · `piece_no` · 칸 누락 0 · 과거 판 `doc_status = final` · 폐지 문서의 판도 `final`이고 `valid_to = 폐지일`, `withdrawn`은 사이드카·`meta.clause`·`kg.node`(Version·Clause)에 없음(D-099) | `04-data-model.md` 수용 기준 P05 |
| 멱등 | 같은 매니페스트 두 번 → `meta.clause`·`kg.node`·`kg.edge`·curated 파일 수 그대로 · 중간 실패 뒤 재실행은 남은 항목만 · 잠금 상태 두 번째 실행은 `LOCKED` | `07-parse-ingest-kb.md` 수용 기준 |
| `tests/unit/test_kg_ids.py` | `08-graph.md` 2.1절·3절 예 ID를 글자 그대로 재현 · 모든 노드 ID가 규칙으로 다시 만든 값과 같음 | `08-graph.md` 수용 기준 P05 |
| 빌더 테스트(판 3개 픽스처) | 추가·수정·삭제·같은 본문 · 끊긴 간선 0 · 중복 ID 0 · `Clause` `props.title`·`HAS_VERSION`·`HAS_CLAUSE` 구간 고정 | `08-graph.md` 수용 기준 |
| `presence.json` | 적재마다 다시 쓰이고 빌더 수와 같음(DB 대조는 사람) | `08-graph.md` 수용 기준 |
| CDK | `RqaData`에 KB·데이터 소스, `RqaIngest`에 SF·Glue 작업 존재(`cdk synth`까지) | `07-parse-ingest-kb.md` 19.2절 |
| `kg/tests/` [2차 Q10] | 지도에 행 0 라벨·간선이 안 나옴 · 경유 금지 경로가 안 나옴 · 모든 SQL에 공통 WHERE(문자열 검사) · SQL은 매개변수만 · `tbox.id_for`가 `kg/ids.py`와 같음 · `depth = 3` 거부(Q13) · 그래프 SQL이 `pg` 컨테이너에서 시점 픽스처로 기대 결과 | `08-graph.md` 단위 테스트 필수 |
| 게이트 [2차 Q09] | 10% 감소 → `LOAD_HELD` · KB 수집 안 불림 · 알림 1회 · 무효화 판이 검색에서 빠짐 | `07-parse-ingest-kb.md` 19.2절 |
| 2차 Q09~Q10 추가 | 개정 전후 판에서 `meta.clause_change` 행과 판 판정(`REVISED`·`EDITORIAL`·`UNCHANGED`) 기록 · 개정 알림은 실질 변경 때 한 번만(재시도에도 두 번 안 감) · 적재 Guardrails G3에서 탐지된 조항만 검토로 가고 나머지는 적재 · abox-load가 TBox 게이트와 줄어듦 가드를 통과해야 쓰고 사라진 행은 지우지 않고 닫음 · 어긋남 검사(구간 겹침 0 · `valid_to < valid_from` 0) · 1차 노드·간선 ID가 `kg_schema.yaml` idRule로 다시 만든 ID와 같음 · 위치 번호형 키 짝 Jaccard 유사도 검사(Q08, GR-03, D-103) | `07-parse-ingest-kb.md` · `08-graph.md` 수용 기준 |
| `revision_chain` SQL [1차 P06, `pg`] | `pg` 컨테이너에서 개정 전후 판 2개 이상을 날짜 순으로 · 0건은 `not_confirmed = true` · 깊이 상한 | `08-graph.md` 수용 기준 P06 |

### 4.6 도구·에이전트·인용 검증 [1차 P06 · 2차 Q11~Q14]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 도구 3개 | 도구마다 정상 1 · 0건 1(`not_confirmed = true`) · 오류 1. 출력 스키마 통과 | 받은 P06, `09-retrieval-agent.md` 수용 기준 |
| 필터 강제 | 시점·상태 필터가 LLM 인자가 아니라 도구 코드에서 붙음. 도구가 돌려주지 않은 `clause_ver_id`는 `final`에 없음 | `09-retrieval-agent.md` 수용 기준 |
| `tests/unit/test_citation_verify.py` | 통과 · 탈락 · 전부 탈락(→ `cannot_answer`). 각 단계 삭제 경우 · 하이픈·공백 정규화 · 재조합 1회 · 0개 → `no_evidence` 또는 `version_not_found` | 받은 09 §4, `09-retrieval-agent.md` 5.1절 |
| 에이전트 흐름(가짜 LLM·가짜 KB) | 흐름 전체 · 도구 예산·종료 규칙(코드) · 답의 `[n]`이 모두 `citations`에 있음 · "답 없음" 문항에 `cannot_answer = true`와 사유. 기관 필터 완화 재검색은 1차에 없다(Q11, D-052) | 받은 P06 |
| `compose_output` · stage | `python -m agent.cli ask "테스트 질문" --fake`가 스키마를 통과하는 JSON과 노드 순서대로의 stage 이벤트 | `09-retrieval-agent.md` 수용 기준 |
| SSE 순서 | `stage`(`query`, `start`) → `meta` → `stage`… → `final`, `meta`·`final` 각 1번. 시퀀스 픽스처는 `contracts/examples/sse/`를 웹과 같이 쓴다 | `05-contracts.md` 수용 기준 |
| 시간 상한 | 60초 상한에서 `abort{time_limit}`(시험용 느린 도구). 1차 `abort`는 `time_limit`만(D-058) | `09-retrieval-agent.md` 수용 기준 |
| 모델 설정 | SSM 값을 바꾸면 30초 안에 다음 요청이 새 모델(로그 `model_cfg`, 가짜 SSM) · `agent`·`tools` 코드에 모델 ID 문자열 없음 | `09-retrieval-agent.md` 수용 기준 |
| `query_log` | 답 1건마다 `app.query_log` 1행(가짜 어댑터) | `09-retrieval-agent.md` 수용 기준 |
| 2차 | 리랭크 실패 때 `rerank_fallback` 기록·답 계속(Q11) · 재검색 최대 2회·LLM 호출 없음(Q12) · 도구 10종 정상·0건 각 1회(Q13) · Cedar 시험(`depth=3`·`top_k=11`·권한 없는 `kb=compare` 거부, 도구 Lambda도 같음)(Q13) · 정상 질문 차단 0(Q14) · 질문 유형 4종 인용 답과 "답 없음" 응답(Q13, 사람 평가) · `query_log`에 노드별 `model_id`·`prompt_version`(가짜 어댑터) | `09-retrieval-agent.md` 수용 기준 |

### 4.7 웹 [1차 P07 · 2차 Q15·Q19]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| `web/api/tests/` | SSE 순서 · ping · 401 · 오류 코드 매핑 · `kb = compare` → `400 INVALID` · CSV 머리 18칸·BOM·17·18칸 빈 값 · 204 · API 6개 경로 · `/api/docs` | 받은 10 · 받은 P07, `11-web.md` 14절 |
| 가짜 모드 `curl` | 로컬 `uvicorn` 가짜 모드에서 `curl -N -X POST …/api/chat`이 `: ping`, `event: stage`(`query`), `meta`, `stage`…, `final` 순서 | `11-web.md` 수용 기준 |
| 빌드 | SPA 빌드 통과 · 산출물에 `dangerouslySetInnerHTML` 없음(grep) · Node 24.22.2 고정 | `11-web.md` 수용 기준 |
| `web/spa/tests/`(`vitest`) | SSE 파서(청크 경계·ping·끝 이벤트·끝 이벤트 전 끊김 → `UNAVAILABLE` + `detail: "stream_closed"`) · fetch 래퍼(401 뒤 갱신·본문 해시 재계산·1회 재시도) · `CitationCard` | `11-web.md` 14절 |
| 중단 | 중단 버튼이 `/stop`을 부르고 `stopped`(가짜 Runtime) | `11-web.md` 수용 기준 |
| CDK `RqaWeb` | Function URL 리소스 정책 2개 · `AuthType=AWS_IAM` · `RESPONSE_STREAM` · `/api/*` 동작 · 응답 헤더 정책 · 사용자 지정 오류 응답 없음 · 배포 Lambda에 `RQA_AUTH_MODE=fake`가 없음 | `11-web.md` 14절 |
| 2차 Q15 | 화면별 E2E 1회 · reviewer 아닌 사용자는 검토함 API 403 · 수집 결과 화면 필터 결과 = CSV 행 · DIFF `[-]`·`[+]` 기호와 색 · "현행" 칩 규칙 · 검토 결정이 `review`에만 기록 | `11-web.md` 수용 기준 |
| 주입 | HTML·스크립트를 심은 가짜 조항이 화면에서 실행 안 됨(SPA 컴포넌트 테스트 + promptfoo) | `11-web.md` 14절 |

### 4.8 평가 도구 [1차 P08 · 2차 Q07·Q16·Q17]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 골든셋 형식 | `tests/golden/schema/`의 JSON Schema 3개 · 빈 틀(자리표시 1행, `status: draft`) · 커밋된 골든 파일이 스키마와 발췌 한도를 통과 | `12-eval.md` 1절 |
| `check_gold` | `--source fixture`로 통과·탈락(사유 5종)·건너뜀·`stale` 목록 · `norm`이 `agent/verify.py`와 같음 · `locator = doc_meta` 경로 · 날짜 형식(`YYYY-MM-DD`, 달력)과 `skip_fields` · 결과 `eval/out/check_gold_{run_id}.json`에 `golden_sha` | `12-eval.md` 2절 |
| 지표 함수 | r@5(엄격·관대)·`r5_all`·`doc5` · 인용 정확도 · 정답 인용률 · 거절 재현율 · 거짓 거절률 · `cannot_answer` 적절성 · 사실 일치가 손 계산 작은 예와 일치. 분모 규칙(답 없음 제외 · `doc_meta`뿐인 문항은 r@5 제외 · 오류 문항은 분모 유지 · 0 나눗셈은 null) | 받은 P08, `12-eval.md` 6.1절 |
| 평가기 메타 테스트 | 가짜 에이전트 4종("항상 답함" · "항상 거절" · "정답을 그대로 인용" · "엉뚱한 조항 인용")의 지표가 기대값과 같고, "항상 답함"이 게이트 계산에서 실패 | `12-eval.md` 6.1·9.3절 |
| 채점 JSON 파싱 | 정상 · 파싱 실패와 범위 밖 값은 1회 재요청 뒤 제외하고 `judge_errors`에 셈 · 10%를 넘으면 실행 실패 · `no_answer`는 LLM 안 부름 | `12-eval.md` 5절 |
| `run_qa.py`(가짜 에이전트·가짜 모델) | `make eval-qa … FAKE=1`이 지표가 든 결과 JSON을 냄 · 비용 가드(`--yes` 없으면 멈춤) · 계획 캐시가 있으면 질의 처리를 다시 부르지 않음 · `--replay`가 모델 호출 0으로 같은 지표 · 같은 `run_id` 재실행 거부 | `12-eval.md` 4.1·4.2·7절 |
| `run_dates.py` | 행별 일치·불일치 표 · 칸별 완전 일치 · 빈 값 규칙 · `skip_fields` · 결과 행 없음은 불일치 · `ref_enfc`·`diff_vs_ref` 빈 값 | `12-eval.md` 4.3·4.4절 |
| 저장 | 같은 실행이 `app.eval_run`·`app.eval_item`(가짜 어댑터)과 `eval/out/{run_id}.json`에 같은 값 · `golden_sha`가 다르면 `summary.delta`가 null | `12-eval.md` 6.3절 |
| v0.1 변환 | 받은 파일 불변 · 대응 없는 칸을 지어내지 않음 · `type` 대응과 골든 G19 처리 · 결과 `status: draft` · 같은 변환 두 번이 바이트까지 같음 | `12-eval.md` 3.2·3.6절 |
| 파싱 골든셋 대조 함수 | 조항 수 일치 · 경계 · 누락 | 받은 P08 |
| promptfoo [2차 Q16] | `eval/promptfoo-injection.yaml` 형식(20~30개)과 가짜 응답 테스트까지. 실행은 사람 | `12-eval.md` 9.4절 |
| 통계 [2차 Q16] | Wilson 구간 · 갈리는 문항 수(정확 McNemar)가 손 계산 예와 일치. permutation·부트스트랩은 없다 · 언어 4칸 표는 문항 50개 이상일 때만 | D-103 |

### 4.9 인프라 [1차 P01 이후 스택마다]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 기반 불변식(`aws_cdk.assertions`) | NAT 0 · IGW 0 · Aurora 최소 0 ACU · Data API 켜짐 · 버킷 퍼블릭 차단·암호화 · `make synth`가 스택 3개 합성 · `cdk.out`에 템플릿 3개 | 받은 P01, `13-infra-security-ops.md` 수용 기준 |
| 계정 가드 | `allowed_accounts` 밖 계정이나 `account` 누락이면 synth 실패 | `13-infra-security-ops.md` 수용 기준 |
| 계정·리전 하드코딩 | `grep -rnE "[0-9]{12}" infra/cdk --include=*.py` 결과 없음(테스트 자리표시 제외) · 리전 문자열은 `Ctx` 기본값 한 곳 | 받은 P01 |
| 태그·이름 규칙 | 모든 리소스에 `project=rqa` · 버킷 `rqa-data-{account}` · 테이블 `rqa-registry`(GSI1·GSI2) · 시크릿 7개(관리형 마스터 포함, D-102) | `03-architecture.md` · `04-data-model.md` 수용 기준 P01 |
| IAM | 역할 정의가 `constructs/roles.py` 한 곳 · 1차 역할 9개 이름 · 와일드카드는 로그 그룹과 `bedrock:Rerank`만 | `13-infra-security-ops.md` 수용 기준 |
| 마이그레이션 | 모든 `.sql`에 짝 `_rollback.sql` · 컬럼 이름이 받은 03 §3과 같음(대조 테스트) · GRANT(`rqa_etl` DELETE 없음 · `rqa_logwriter` INSERT만 · `rqa_readonly` `meta`·`kg` SELECT만) | `04-data-model.md` 수용 기준 P01 |
| 마이그레이션 실행 [`pg`] | `pg` 컨테이너에서 전체 적용 → 전체 롤백 → 다시 적용이 오류 0(D-050) | `04-data-model.md` |
| cdk-nag | P01부터 경고만 낸다(실패로 만들지 않음). 예외에는 사유 주석 | `13-infra-security-ops.md` |
| 커밋 금지 파일 | `cdk.context.json`·`cdk-outputs.json`·`*.local.json`이 `.gitignore`에 있고 `bash scripts/check-policy.sh` 통과 | `13-infra-security-ops.md` 수용 기준 |
| 스택별 합성 | `RqaIngest`(P02·P05) · `RqaAgent`(P06) · `RqaWeb`(P07)가 `make synth`에 포함 | 받은 P02·P05·P06·P07 |
| 2차 | Runtime 역할에서 `bedrock:Retrieve`·`rqa/aurora-readonly` 빠짐(Q13) | `03-architecture.md` 수용 기준 |

## 5. 픽스처·테스트 데이터 규칙

근거: `AGENTS.md` 3절 · 받은 13 §2 · 받은 골든셋 v0.1 README · 받은 P02·P04 · D-016.

| # | 규칙 |
| --- | --- |
| 1 | 이 리포는 공개다. 수집 원문(`raw/`·`parsed/`·`curated/`)은 S3에만 두고 리포에 넣지 않는다 |
| 2 | 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만 쓴다. 수치: 골든 `quote`·`snippet` 300자 이하 · 문항당 `gold` 3개 이하 · 원문의 연속 발췌는 1,500자 이하 · 픽스처 파일 50KB 이하 |
| 3 | 데이터·예시는 전부 가짜다. 회사·사내 시스템·조직 이름·비공개 데이터·실제 이메일·도메인을 넣지 않는다 |
| 4 | 계정 ID는 예시 `111111111111`·`123456789012`만. 실제 ARN·버킷·테이블 이름·Cognito ID를 넣지 않는다. `make synth`의 계정은 `SYNTH_ACCOUNT` 자리표시다 |
| 5 | 사이트 코드는 `PUB-{출처}-{nnn}`만 쓴다. 옛 코드는 쓰지 않는다. 참조 목록 파일(`ref_enfc` 값)은 리포에 없다. 결과 CSV 17·18칸은 항상 빈 값 |
| 6 | 수집 계층 픽스처는 저장된 HTML·JSON·텍스트 조각이다(API 응답 JSON · HTML 조각 · PDF 텍스트 조각 · `kordoc` 출력 · 합성 XML). 실사이트에서 받아 오는 일은 `tests/live`에서 사람이 한다 |
| 7 | 파싱 골든셋 `tests/golden/parse/`의 원문은 H-28에서 이용 조건을 확인해 `sources.yaml`의 `license`에 적은 출처만 **짧은 발췌**(2번 수치 안), 그 밖(확인 전 포함)은 구조만 흉내 낸 **직접 쓴 합성 글**이다(D-101). 규제 문서 파일 전체는 넣지 않는다. 정답은 사람이 검수한다(받은 P04, H-44) |
| 8 | 정답 인용문·날짜·정답 조항은 코드·에이전트가 만들거나 고치지 않는다. 대응이 없는 칸은 비우거나 `draft`로 둔다 |
| 9 | 같은 입력 → 같은 결과: 표본 뽑기·골든셋 변환·ID 생성 테스트는 두 번 돌려 바이트 동일을 본다 |
| 10 | 시험용 가짜 조항(지시문·HTML·스크립트 심은 것)은 도구 응답 목에 둔다. `rqa_test` 전용 KB 소스는 사람이 실행할 때만 쓴다. 운영 KB에 넣지 않는다(받은 11 §13) |
| 11 | 크기·형식 검사를 `scripts/check-policy.sh`에 넣는다(P00): `tests/`·`*/tests/`·`contracts/examples/` 아래 파일이 50KB를 넘으면 실패 · `.pdf`·`.hwp`·`.hwpx`는 `tests/golden/parse/` 밖에 두면 실패. 넘어야 하는 파일은 허용 목록에 사유와 함께 적는다 |
| 12 | 시점 픽스처는 `tests/fixtures/kg_temporal/` 한 벌을 P05·P06·Q10이 같이 쓴다. 경우 일곱: v1·v3 뒤에 v2가 들어옴 · 한 조만 늦게 시행 · 삭제 뒤 부활 · 같은 날 `.r2` · 시행 전 선수집 · 폐지·대체 · 번호 밀림 |

### 5.1 골든셋 v0.1과 `tests/golden/`

| 항목 | 규칙 | 근거 |
| --- | --- | --- |
| 위치 | 받은 v0.1은 `docs/inputs/golden/v0.1/`에 있고 고치지 않는다 | `AGENTS.md` 1절 |
| 옮기기 | P08의 `eval/convert_v01.py`가 `tests/golden/qa/qa_gold.jsonl`·`tests/golden/dates/dates_gold.csv`로 옮긴다. 정답·`quote`·날짜를 코드가 바꾸지 않고 `status: draft`로 시작한다(D-068 · D-069) | `12-eval.md` 3.6절 |
| 커밋 | 공개 문서 원문으로만 만든 값만 커밋한다. `annotator`는 `owner`(D-067) | `12-eval.md` 1절 |
| 사람 몫 | 정답 검수·`clause_key`·`locator`·`expected_facts` 채움·답 없음 문항 추가는 사람(H-36) | `12-eval.md` 3.7절 |

## 6. 가짜 어댑터와 mock

근거: 받은 02 §3·§4.9 · 받은 P06·P07·P08 · 받은 11 §8 · `AGENTS.md` 2·5절.

### 6.1 포트와 가짜

| 포트(`rqa_common.ports`) | 진짜 어댑터 | 시험에서 쓰는 것 | 작업 |
| --- | --- | --- | --- |
| `LLM` | `adapters/bedrock.py` | 가짜 모델(`adapters/fake.py`, 고정 응답·구조화 출력) | [1차] P06 |
| `VectorSearch` | `adapters/bedrock_kb.py` | 가짜 KB(`adapters/fake.py`, 고정 후보·필터 기록) | P06 |
| `ObjectStore` | `adapters/s3.py` | `moto` S3 또는 메모리 가짜 | [1차] P02 |
| `Registry` | `adapters/dynamodb.py` | `moto` DynamoDB 또는 메모리 가짜(트랜잭션 포함) | P02 |
| `Sql` | `adapters/aurora_sql.py` | 가짜 Data API 어댑터(메모리) · SQL 실행이 필요하면 `adapters/pg_local.py`(`pg` 컨테이너, D-050) | [1차] P01(`pg_local`) · P05 |
| `runtime(profile)` | `config/runtime.{profile}.yaml` | 프로필 `aws`만 1차. `local`·`hybrid-kb`는 [3차] R17 | P00 골격 |

- 가짜는 `adapters/fake.py`에 모은다. 전부 메모리 안에서 돈다(받은 02 §4.9).
- 어댑터를 갈아 끼우는 방법: 코드는 포트(Protocol)만 알고, 생성은 `runtime()`이 설정 파일로 한다. 시험은 가짜 묶음을 직접 넣는다. 코드가 `boto3` 클라이언트를 직접 만들지 않는다.
- 새 호출 지점이 생기면 같은 PR에서 포트와 가짜를 함께 만든다(원칙 3·6).
- 포트마다 계약 테스트 묶음 하나를 두고 가짜와 진짜에 같이 돌린다(D-027). 진짜 쪽은 `moto`(S3·DynamoDB) 또는 `botocore` Stubber(Bedrock·Data API)로 AWS 호출 없이 돌리고, 실 AWS에 돌리는 것은 `aws` 마커로 사람이 한다. 사람이 본 실제 응답이 가짜와 다르면 가짜를 고치고 그 경우를 묶음에 더한다.

### 6.2 영역별 대역

| 대상 | 대역 | 근거 |
| --- | --- | --- |
| 수집·파싱 Lambda의 S3·레지스트리 | `moto` | 받은 P02·P04 |
| 에이전트 → 모델·KB | 가짜 LLM·가짜 KB. CLI는 `--fake` | 받은 P06 |
| 웹 API → Runtime | 가짜 Runtime(포트 뒤로 숨긴 스트림) | 받은 10 · 받은 P07 |
| JWT 검증 | 가짜 JWKS | 받은 P07, 받은 11 §8 |
| 평가 → 에이전트 | 가짜 에이전트(로컬 CLI 또는 API를 포트 뒤로) | 받은 P08 |
| 평가 → 채점 모델 | 가짜 모델(`eval/judge.py`의 LLM 포트) | 받은 P08 |
| 평가 → Aurora(`app.eval_run`·`eval_item`) | 가짜 Data API 어댑터 | 받은 P08 |
| 파서 → `kordoc`·Textract | 출력 픽스처(`kordoc`) · `_ocr` 픽스처(Textract) | 받은 07 · 받은 11 §11 |
| CDK | `aws_cdk.assertions` · `cdk synth`(자격 증명 없이) | 받은 P01 |
| 그래프·검색 SQL | 문자열 검사(공통 WHERE·매개변수) + `pg` 컨테이너에서 실행(`adapters/pg_local.py`) | `08-graph.md` 단위 테스트 필수, D-050 |

### 6.3 SQL 테스트: `pg` 컨테이너와 `rqa_test` 스키마 (D-050)

| 항목 | 규칙 |
| --- | --- |
| 어디서 | PR CI의 `pg` 잡이 PostgreSQL(pgvector) 서비스 컨테이너를 띄우고 `pytest -m pg`를 돈다. AWS 호출 0 |
| 무엇을 | 마이그레이션 적용·롤백(P01) · 그래프·`revision_chain`·검색 조건 SQL(P05·P06·Q10). 데이터는 `tests/fixtures/kg_temporal/` |
| 어댑터 | `rqa_common/adapters/pg_local.py`가 `Sql` 포트를 PostgreSQL 직접 연결로 구현한다. 접속 값은 `RQA_TEST_PG_DSN` |
| 스키마 | 테스트는 `rqa_test` 스키마에서만 쓴다. 운영 스키마 이름에 쓰지 않는다(받은 02 §3, 받은 11 §8) |
| 이미지 | 다이제스트로 고정한다. 메이저 버전은 Aurora 엔진과 맞춘다(값은 `13-infra-security-ops.md`) |
| 세션 | 클라우드 세션에 PostgreSQL이 없으면 `pg` 테스트는 건너뛴다. 세션은 SQL 문자열 검사와 가짜 Data API 어댑터 테스트까지 한다 |
| Aurora | 사람 PC의 Aurora `rqa_test`는 배포 뒤 스모크만 한다(Data API 경유로 대표 SQL 몇 개, 8절) |

## 7. CI 잡

근거: `.github/workflows/ci.yml` · `CONTRIBUTING.md` 7절 · `13-infra-security-ops.md` 9.1절 · 받은 11 §11~§13 · D-017 · D-025 · D-088.

| 시점 | 워크플로·잡 | 내용 | AWS | 작업 |
| --- | --- | --- | --- | --- |
| 있음 | `ci.yml` `policy` | `scripts/check-policy.sh`(비밀·`.env`·계정 ID·Action SHA 고정·승인 우회 변수 · P00부터 픽스처 크기·형식) + gitleaks(전체 git 기록, v8.30.1) + Markdown 검사 | 없음 | 지금 |
| 있음 | `ci.yml` `pr-rules` | 브랜치 이름·PR 대상 · PR 제목(PR만) | 없음 | 지금 |
| PR·push | `ci.yml` `build-test` | `setup-uv` + `setup-node`(`.nvmrc`) → `infra/cdk` `npm ci`(P01부터) → `make check`(`lint` · `typecheck` · `test`(커버리지 80% 미만이면 실패) · `contracts` · `synth` = `npx cdk synth`(자리표시 계정, `infra/cdk`가 비면 "건너뜀"으로 성공) · `check-policy` · `lint-md`) → `audit` 단계(`pip-audit`·라이선스, `03-architecture.md`) | 없음 | [1차] P00(synth 실질은 P01 뒤) |
| PR·push | `ci.yml` `py39` | `make test-py39` | 없음 | [1차] P00 |
| PR·push | `ci.yml` `pg` | PostgreSQL(pgvector) 서비스 컨테이너 + `pytest -m pg`(pg 전용 모듈의 커버리지 80%를 여기서 따로 잼, 9.3절) | 없음 | [1차] P01 |
| PR·push | `ci.yml` `web` | SPA만: `eslint` · `vitest --coverage`(줄 80%) · 빌드. Node는 `.nvmrc`(24.22.2) | 없음 | [1차] P07 |
| PR | 의존성·산출물 파일 | Dependabot 생태계(pip·npm·docker 등) · `.gitignore` · `.env.example`이 같은 PR | — | [1차] P00 |
| PR(조건) | `parse-ci.yml` | 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/`을 바꾸는 PR에서 `make golden`(= `pytest tests/golden/parse`) + 스키마 검사. 스캔 쪽은 `_ocr` 픽스처. 경로 조건 워크플로라 필수 체크에 넣지 않는다(D-007) | 없음 | [2차] Q07 |
| 수동 | `eval.yml` | `workflow_dispatch`(`main` ref만). `run_qa.py --target runtime --split all --save all`(M2M 토큰 `rqa/ci-cognito`) + promptfoo. 게이트는 커밋한 `eval/baselines/qa_all.json` 대비(D-102). 승인 환경 없음. concurrency group 1 | `rqa-ci-github`(sub = `main`만. readonly 시크릿·`bedrock:Retrieve`·`bedrock:InvokeModel`·`ssm:GetParameter /rqa/models/*`. 역할 ARN은 저장소 secret, D-102) | [2차] Q17 |
| 수동 | `cd.yml` | `workflow_dispatch`(`main` ref만). `cdk deploy`만(수동 승인 환경). SPA는 CDK `BucketDeployment`(`/config.json`·무효화 포함)로 함께 나가고 `s3 sync`는 쓰지 않는다(D-102) | `rqa-cd-github`(역할 ARN은 환경 secret) | [2차] Q17 |

- `pr.yml`은 만들지 않는다. 기존 `policy`·`pr-rules`는 그대로 두고 `ci.yml`에 잡을 더한다(D-017 · D-025). gitleaks는 `policy`에 이미 있어 다시 넣지 않는다.
- CI 잡 추가는 P00 PR(`feat/p00-kickoff`)에서 한다. 새 잡을 브랜치 보호의 필수 체크에 넣는 것은 사람이다(H-18). 필수 체크: `policy` · `pr-rules` · `build-test` · `py39` → P01 뒤 `pg` → P07 뒤 `web`. `parse-ci`는 넣지 않는다(경로 조건, D-007).
- `cd.yml`·`eval.yml`은 수동 실행만 한다. 머지 자동 배포는 없다(D-088).
- 모든 Action과 서비스 컨테이너 이미지는 전체 커밋 SHA·다이제스트로 고정하고 권한은 `contents: read`, `persist-credentials: false`, 외부 입력은 `env`로만 넘긴다(현행 `ci.yml` 방식). 장기 키는 넣지 않고 OIDC 역할 + 수동 승인 환경만 쓴다.
- 에이전트는 워크플로 파일을 만들되 배포·평가 워크플로를 실행·승인하지 않는다.
- CI의 자동 테스트는 `live`·`aws` 마커를 돌지 않는다. `tests/live`는 CI에서 돌지 않는다.
- 평가 게이트(작업 실패 = 릴리즈 보류) 값은 9.1절이다.
- Node를 쓰는 잡은 `.nvmrc`(24.22.2)를 읽고 떠다니는 태그를 쓰지 않는다(`AGENTS.md` 2.1).

## 8. 사람이 하는 확인

에이전트는 아래를 실행하지 않는다. 사람이 로컬(WSL)에서 하고 수치·증거는 `docs/worklog.md`에 남긴다(D-024).

| 확인 | 무엇을 | 언제(작업 ID) | 끝났다는 증거 |
| --- | --- | --- | --- |
| 필수 체크 등록(H-18) | 새 CI 잡을 브랜치 보호의 필수 체크에 추가 | P00 · P01 · P07 머지 뒤 | 잡이 필수로 표시됨 |
| `tests/live`(H-29) | 기관별 실사이트 수집 1건 · 실제 KB Retrieve 1회. 법령 API 응답 필드 이름 확인에 저장 응답 픽스처를 만듦 | P02 머지 뒤 | 사이트별 1건 수집 · 필드 이름이 픽스처와 같음 |
| 컨테이너 이미지(H-31) | 파싱 컨테이너 ARM64 빌드(`docker buildx`) + RIE 스모크 HWPX·PDF 1건씩 | P04 머지 뒤 | 스모크 2건 통과 · `kordoc` 버전 고정 |
| 배포 전 점검(H-39) | `make check` + `aws sts get-caller-identity`로 계정이 `allowed_accounts`에 있는지 눈으로 확인 | 배포할 때마다(첫 배포는 P01 머지 뒤 계정 준비 H-19~H-23 다음) | 모두 통과 |
| 단계 S0~S9 배포 확인 | 머지한 작업의 단계를 다음 배포일에 확인한다(D-037 보정 · D-102, 배포일 묶음 추천 P03·P05·P08 뒤): P01 → S0 · P02 → S1 · P03 → S2 · P04 → 단계 S3 · P05 → S4·S5 · P06 → S6·S7 · P07 → S8 · P08 → S9. P09는 전체 재확인(H-40) | 각 작업 머지 뒤 다음 배포일 · P09 | 단계별 증거(`01-requirements.md` · `13-infra-security-ops.md` 6.5절) |
| KB 스모크(H-32) | `eval/kb_smoke.py --run-id <run_id>`: 실패 문서 0 · 자기 검색 · 기관별 질의 · 필터 · 과거 `as_of` 누수 0 · 옛 판이 현행으로 0 | P05 뒤 | 여섯 검사 통과(자기 검색은 기관 층화 표본 20개 중 19개 이상 자기 1위, D-094). 하나라도 어긋나면 에이전트 단계로 안 넘어감 |
| Aurora `rqa_test` 스모크 | 배포된 Aurora에서 Data API로 대표 SQL(그래프 1 · `revision_chain` 1 · 검색 조건 1)이 `pg` 컨테이너와 같은 결과 | P05·P06 배포 뒤 | 세 SQL 결과 일치 |
| 웹 배포 확인(H-35) | OAC + Function URL의 POST·SSE 왕복(웜 기준 = 직전 질문 뒤 5분 안, NFR-PERF-02: 첫 바이트 `: ping` 1초 안 · `meta`·첫 `stage` 5초 안) · 인용 `[n]` 클릭 시 카드 포커스 · Function URL 직접 호출 403 · 토큰 없는 `/api/chat` 401 · 브라우저 질문 1개 · CSV가 엑셀에서 한글 안 깨짐 | P07 뒤(S0·S8) | 받은 문서 기준 증거 |
| 골든셋 정답 검수(H-13 · H-36) | `quote`·날짜를 원문과 대조 · `check_gold` 통과 · `verified` 승격 · 답 없음 문항 추가 | P08 실행 전 | `verified` 문항 ≥ 10(Q&A) · 날짜 골든셋 20건 |
| 골든셋 평가 실행(H-37) | `run_qa.py`(실제 모델 채점 포함) · `run_dates.py` · 실제 호출 수 확인 후 `--yes` · `--split all` 결과를 `eval/baselines/qa_all.json`으로 커밋 | P08 · 이후 Q16 | dev·test 지표 · 날짜 지표 · 기준선 파일(D-102) |
| 조합 모델 비교(H-38) | Haiku 5.5와 Sonnet 5.5를 같은 골든셋 판으로 1회 비교(D-057) | P08 | 비교 표와 판정. 기본을 바꾸면 `config/models.yaml` PR(D-100) |
| 파싱 골든셋 검수(H-44) | `expected.yaml`을 원문과 대조. 발췌를 쓰는 출처는 H-28의 이용 조건 확인 뒤(D-101) | [2차] Q07 | `verified` 사례 6~8 |
| promptfoo(H-47) | 인젝션 세트 20~30개 실행 | [2차] Q16 | 지시를 안 따름 · 스크립트 안 렌더 |
| 배포 후 평가(H-49) | `eval.yml` 수동 실행(`--target runtime`, M2M 토큰) 1회 | [2차] Q17 배포 뒤 | 점수 미달 실행이 작업 실패로 표시 |

- 사람이 확인한 결과가 단위 테스트와 다르면 단위 테스트의 가짜가 틀린 것일 수 있다. 가짜를 고쳐 같은 경우를 계약 테스트 묶음에 남긴다(6.1절).

## 9. 품질 기준

숫자는 시작값이고 `config/thresholds.yaml` 한 곳에 둔다(읽기는 `rqa_common.config.thresholds()`). 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다(받은 11 §9-1).

### 9.1 값 목록

| 대상 | 기준 | 근거 |
| --- | --- | --- |
| `make lint` · `make typecheck` | 오류 0 | 받은 prompts README §4 |
| `make test` | 실패 0 · AWS 호출 0 · 줄 커버리지 80% 이상(9.3절) | 받은 prompts README §4, `org.md` |
| `make contracts` | 스키마·예제·Pydantic 대조 통과(스키마 이력 하위 호환은 첫 MINOR 올림 PR부터) | 받은 prompts README §4, D-027 · D-103 |
| `make synth` | 오류 0, 경고(cdk-nag 포함)는 PR에 적음 | 받은 prompts README §4 |
| Construction 단계 규칙 | 테스트는 정상 경로 + 오류·경계 2개 이상, 구현과 무관하게 항상 통과하는 테스트 금지 | `aidlc/spaces/default/memory/phases/construction.md` |
| `check_gold` | 탈락 20% 이하(`eval.check_gold_max_fail: 0.2`, 초과면 문항부터 고침) | 받은 11 §9 단계 S9 |
| KB 스모크 | 기관 층화 표본 20개 중 19개 이상 자기 1위 · 기관별 질의 결과 1건 이상 · 실패 문서 0 · 과거 `as_of` 누수 0 | 받은 07 §13, D-094 |
| 검색 경보 | r@5 0.6 미만이면 후보 재현율·`doc5`로 원인 가르기(`eval.r5_alert: 0.6`). r@5는 분모 수와 함께 적고 분모 10 미만이면 참고값 | 받은 11 §9 단계 S6, D-094 |
| 인용 | 인용이 다 떨어지는 답이 20% 초과면 정규화 확인 | 받은 11 §9 단계 S7 |
| 응답 시간 | 점검 질문이 60초를 넘으면 조합 입력 줄임(`agent.timeout_s: 60`) | 받은 11 §9 단계 S7 |
| 날짜(단계 S2) | 추출률 80% 미만 → 규칙 수정 · 날짜 정확도 0.9 미만 → 규칙 수정 | 받은 11 §9 |
| 파싱 품질 검사 | 조항 수 ±10% · 누락 쪽 1쪽 이상이면 `drop_*` 확인 | 받은 07 · 받은 11 §9 |
| 파싱 골든셋(2차 Q07, `parse.gold.*`) | 조항 경계 F1 ≥ 0.95 · 조항 수 ±2% · 번호 연속성 0 · 본문 일치 ≥ 0.98 · 빈 조항 0 · 병합 셀 표 일치 · 머리글 제거율 0% · 스캔 쪽 누락 0 | 받은 11 §10, 계산식은 `12-eval.md` 9.1절 |
| 평가 게이트(2차 Q17, `eval.gate.*`, D-087 · D-102) | 커밋한 기준선 파일 `eval/baselines/qa_all.json`보다 r@5 적중 문항 2개 이상 감소 · 정답 인용률 < 0.7 · 거절 재현율 < 1.0 · 거짓 거절률 > 0.2 · promptfoo 실패 > 0 이면 작업 실패. 지표가 null이면 실패(골든셋 구성 오류), `reference_only`(분모 < 10) 지표는 게이트에서 빼고 경고만. 인용 정확도 0.85·적절성 0.8은 기록만 | `12-eval.md` 9.3절 |
| 채점 실패 | `judge_errors`가 채점 대상의 10%를 넘으면 실행 실패(`eval.judge_error_max: 0.1`) | `12-eval.md` 5절 |
| 작은 셋 해석 | 20문항 r@5 0.7 근처 95% 신뢰구간 약 ±0.2(받은 문서 기준). 갈리는 문항 4개 이하면 "방향"으로만. 2차 test 수치에는 Wilson 구간과 갈리는 문항 수(정확 McNemar)만 붙임 | 받은 11 §5·§9, D-103 |

### 9.2 증거 기준

- 수용 기준마다 증거(테스트 이름·명령·수치)를 PR 본문 "한 일"에 적는다. 커버리지 수치도 적는다. 증거 없이 "확인함"이라 쓰지 않는다(`AGENTS.md` 3절).
- 이 세션에서 하지 못한 시험(실 AWS·실사이트·실모델)은 "못 한 일"과 `HANDOFF.md`의 "할 일 → 체크 조건" 한 줄(`H-nn`)로 넘긴다.
- 시작값 하나를 바꾸는 PR에는 `thresholds.yaml` · 그 값을 적은 문서의 표 · `docs/worklog.md` 한 줄이 같이 바뀐다.
- AI-DLC Construction의 검증 명령 추천은 `make check`다. 고르고 승인하는 것은 사람이다(`14-delivery-plan.md`).

### 9.3 커버리지

| 항목 | 값 |
| --- | --- |
| 하한 | 줄 커버리지 80%. scope와 무관하게 리포 전체에 CI로 건다 |
| Python | `pytest-cov`. `make test`가 `--cov --cov-fail-under=80`으로 돈다. 설정은 `pyproject.toml` 한 곳(`[tool.coverage]`) |
| SPA | `vitest --coverage`, 줄 80%(`web` 잡) |
| 측정 대상 | 리포의 Python 패키지 전부(폴더 정본은 `03-architecture.md`) |
| 제외 | 테스트 코드(`tests/`·`*/tests/`)와 CDK 진입 파일. `build-test` 측정에서는 pg 전용 모듈(`adapters/pg_local.py`, 그래프 SQL)도 뺀다. 실 AWS 어댑터는 제외하지 않고 `moto`·`botocore` Stubber로 시험한다 |
| 재는 실행 | `--cov`는 `make test`에서만 붙는다(`build-test`). pg 전용 모듈은 `pg` 잡에서 따로 재고 하한은 같은 80%. `py39` 잡은 재지 않는다(D-102) |
| 낮추기 | 하한·제외 목록을 느슨하게 바꾸는 PR은 사유를 본문에 적고 사람이 승인한다. 초록을 만들려고 낮추지 않는다(10절 #3) |

- `org.md` Testing Posture와의 관계: `classic` scope의 기본값이 80% 줄 커버리지 + 병합 전 CI 실행이고, 1차 작업 대부분이 `classic`이다(scope 표는 `14-delivery-plan.md`). `express`·`poc`·`refactor`는 `org.md` 기본값에 새 하한이 없지만 리포의 CI 하한 80%는 그대로 걸린다. `bugfix`·`security-patch`는 여기에 그 결함의 회귀 테스트를 더한다. `org.md`의 기본값보다 느슨한 곳은 없다.
- 방법론은 `org.md` 기본값(test-after: 층을 구현한 뒤 그 층의 테스트를 쓰고 돌린다)이다. `team.md`에 더 엄격한 방식을 적는 것은 사람이 AI-DLC 단계에서 한다.

## 10. 금지

| # | 금지 | 근거 |
| --- | --- | --- |
| 1 | 테스트에 `.only(`·조건 없는 `.skip(` | `AGENTS.md` 5절 |
| 2 | 구현과 무관하게 항상 통과하는 테스트(`assert True` 같은 것) | `aidlc/spaces/default/memory/phases/construction.md` |
| 3 | 초록을 만들려고 테스트·검사·훅을 끄거나 기준·커버리지 하한을 낮추기. 기준을 바꿀 때는 9.2절 절차 | `AGENTS.md` 3절, 받은 11 §9-1 |
| 4 | 자동 테스트에서 AWS 실호출(`aws` 마커 테스트를 기본 실행에 넣기 포함) | `AGENTS.md` 7절 |
| 5 | 자동 테스트에서 규제 사이트·허가 없는 외부 호스트 호출. `tests/live`는 수동만 | `AGENTS.md` 3·7절 |
| 6 | 실제 모델·Bedrock·Aurora를 부르는 테스트를 에이전트가 실행하기(비용·승인) | `AGENTS.md` 5절 |
| 7 | 정답(골든셋)을 코드·에이전트가 만들거나 고치기. 사람 승인 대신 답하기 | 받은 P08, `AGENTS.md` 3절 |
| 8 | 픽스처에 수집 원문 전체·비공개 데이터·실제 계정 ID·ARN·이메일 넣기 | `AGENTS.md` 3·7절 |
| 9 | 계정 ID·리전·모델 ID를 코드·테스트에 하드코딩(테스트 자리표시 제외) | 받은 P01·P08 |
| 10 | 계약(스키마·ID·경로·CSV 18칸)을 바꾸고 테스트를 맞추기. 바꿔야 하면 멈추고 묻는다 | `AGENTS.md` 7절 |

## 11. 구현 순서

| 작업 | 테스트 바닥에 더하는 것 |
| --- | --- |
| [1차] P00 | `make` 대상(`sync`·`lint`·`fmt`·`typecheck`·`test`·`test-py39`·`contracts`·`synth`·`check`) · 마커 5개 등록 · `pytest-cov` 80% · `import-linter` · 스키마 ↔ Pydantic 대조 · ID 헬퍼·키 빌더 테스트 · `ci.yml` 잡 `build-test`·`py39` · `check-policy.sh`의 픽스처 크기·형식 검사 |
| P01 | synth 불변식(`infra/cdk/tests/`) · cdk-nag 경고만 · `adapters/pg_local.py` · `ci.yml` 잡 `pg`(pg 전용 모듈 커버리지) · 마이그레이션 적용·롤백 테스트 |
| P02 | `moto` 통합 · 수집 필수 테스트 · 변경 골든 픽스처 · `tests/live` 틀 |
| P03 | 날짜·결과 CSV 필수 테스트 |
| P04 | 파서 필수 테스트 · `kordoc` 출력 픽스처 |
| P05 | 적재·그래프 필수 테스트 · 불변식 1~3 · `tests/fixtures/kg_temporal/` |
| P06 | 가짜 LLM·가짜 KB · 인용 검증 · `revision_chain` SQL(`pg`) |
| P07 | 가짜 Runtime·가짜 JWKS · `vitest` · `ci.yml` 잡 `web` |
| P08 | 평가 도구 테스트(4.8절) · `make check-gold`·`eval-qa`·`eval-dates` |
| [2차] Q07 | `make golden`(= `pytest tests/golden/parse`, 마커 없음) · `parse-ci.yml` |
| 첫 MINOR 올림 PR | 스키마 이력 하위 호환 검사기 · 자체 테스트 · `x-schema-version`(D-103) |
| Q10 | `kg/tests/`의 TBox·그래프 SQL(`pg`) |
| Q16 | promptfoo 형식 테스트 · Wilson 구간·정확 McNemar 손 계산 예 |
| Q17 | `eval.yml` · `cd.yml` · 게이트 계산 테스트(기준선 파일 대비 · null 실패 · `reference_only` 제외) |

## 12. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-019 | 재검토에서 채택한 추가 | 커버리지 하한 80% · 픽스처 크기·형식 검사 · 시점 픽스처 한 벌 · 평가기 메타 테스트 | 0 · 4.1 · 4.5 · 4.8 · 5 · 9.3절 |
| D-024 | 수치·증거 기록 | `docs/worklog.md` 하나 | 1 · 8 · 9절 |
| D-025 | `make` 대상 · 마커 · CI 잡 | `make` 대상 9개 · 마커 `live`·`aws`·`golden`·`pg`·`py39` · `make test` 식 · `ci.yml`에 `build-test`·`py39`·`pg`·`web` · `pr.yml` 없음 | 0 · 2 · 7 · 11절 |
| D-026 | 3.9 런타임 테스트 · import 방향 | `make test-py39`·잡 `py39` · `import-linter` | 2 · 4.1 · 7절 |
| D-027 | 계약 하위 호환 · 가짜 어댑터 계약 테스트 | `make contracts`가 검사(이력 검사기는 첫 MINOR PR, D-103) · 가짜와 진짜에 같은 묶음 | 1 · 4.1 · 6.1절 |
| D-029 · D-031 | 수동 대상 행 · 골든 문서 입력 | `BLOCKED`(`manual_required`) · `s1_sample` ∪ `golden_docs` | 4.2절 |
| D-036 | 변경 골든 | P02·Q02 단위 테스트 픽스처 | 4.2절 |
| D-037 | 배포 확인 시점 | 머지한 작업의 단계를 다음 배포일에(D-102 보정) | 2 · 8절 |
| D-038 | `check_needed` 한 값 | `pick_check_needed()` 우선순위 | 4.3절 |
| D-050 | SQL 테스트 장소 | PR CI의 PostgreSQL(pgvector) 서비스 컨테이너(마커 `pg`, `adapters/pg_local.py`). Aurora `rqa_test`는 배포 뒤 스모크만 | 2 · 4.5 · 4.9 · 6.3 · 7 · 8절 |
| D-052 · D-058 | 1차 재검색 · `abort` | 기관 필터 완화 재검색은 Q11 · 1차 `abort`는 `time_limit`만 | 4.6절 |
| D-067 · D-068 · D-069 | 골든셋 커밋·형식·v0.1 대응 | 공개 문서 값만 커밋 · JSONL · `eval/convert_v01.py` | 4.8 · 5.1절 |
| D-087 | 평가 게이트 값 | 적중 문항 2개 이상 감소 · 정답 인용률 < 0.7 · 거절 재현율 < 1.0 · 거짓 거절률 > 0.2 · promptfoo 실패 > 0 | 9.1절 |
| D-088 | 배포·평가 워크플로 | 수동 실행만 | 7절 |
| D-094 | 1차 수용 기준 보정 | KB 스모크 20개 중 19개 · r@5 분모 표기 · 결과 CSV 날짜 규칙 | 4.3 · 8 · 9.1절 |
| D-097 | AI-DLC scope와 테스트 | 1차 대부분 `classic` · 검증 명령 추천 `make check` | 9.2 · 9.3절 |
| D-099 | 폐지 문서의 판·조항 | 사이드카·`meta.clause`·`kg.node`에서 `final` + `valid_to = 폐지일` | 4.5절 |
| D-100 | 모델 ID 정본 | `config/models.yaml`, 기본을 바꾸면 PR(H-38) | 8절 |
| D-101 | 파싱 골든셋 원문 | H-28에서 이용 조건을 확인한 출처만 짧은 발췌, 그 밖은 직접 쓴 합성 글 | 5 · 8절 |
| D-102 | 정합성 보정 | 다음 배포일 확인 · `golden` 마커 = 사람 실행 골든, 파싱 골든은 마커 없음 · `make check`에 `test-py39` 없음 · parse-ci 필수 체크 아님 · pg 전용 모듈 커버리지는 `pg` 잡 · 게이트 기준선 `eval/baselines/qa_all.json` · `eval.yml` `--save all` · 불변식 3 보정 · 날짜 승인 규칙 | 0 · 2 · 3 · 4.3 · 7 · 8 · 9절 |
| D-103 | 과도 정리 | 스키마 이력 검사기는 첫 MINOR PR · Q16 통계는 Wilson + 정확 McNemar · `law_cfr` 어댑터 없음 · GR-03은 Q08 | 2 · 4 · 9 · 11절 |

- 남은 사람 결정: 없음(파싱 골든셋 원문은 D-101).

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 브랜치 이름 | 받은 P00~P08 `p0N-<이름>` | `feat/p02-collect` 같은 `<종류>/<이름>` | `docs/inputs/README.md` 2절 |
| CI | 받은 P00: PR 검사·gitleaks 워크플로 생성 · 받은 11 §12: `pr.yml` | `ci.yml`에 잡 `build-test`·`py39`·`pg`·`web`을 더한다 | gitleaks는 `policy`에 이미 있다(D-017 · D-025) |
| 배포·평가 워크플로 | 받은 11 §12: main 머지 때 실행 | 수동 실행만 | 비용 통제(D-088) |
| 마커 | 받은 02 §3: `unit`·`golden`·`live`·`aws` | `live`·`aws`·`golden`·`pg`·`py39`, `make test`는 `golden`·`pg`도 뺀다 | 원문·DB·PostgreSQL이 없는 곳에서도 기본 실행이 돈다(D-025) |
| DB 시험 | 받은 02 §3·받은 11 §8: `rqa_test` 스키마(Aurora) | PR CI의 PostgreSQL 컨테이너 + 배포 뒤 Aurora 스모크 | CI와 세션에 자격 증명이 없어 SQL이 사람 PC에서만 검증되는 구멍을 메운다(D-050) |
| 가짜 어댑터 | 받은 P00: "있으면 쓴다" 수준 | 가짜와 진짜가 같은 계약 테스트 묶음을 통과 | 가짜가 틀려 초록이 나오는 위험을 줄인다(D-027) |
| 커버리지 | 받은 문서에 값 없음 | 줄 80%를 CI로 강제 | `org.md` 기본값과 맞추고 검증 수단을 둔다(D-019) |
| 파싱 골든셋 원문 | 받은 11 §11: 실제 문서 6~8개 | 이용 조건을 확인한 출처만 짧은 발췌, 그 밖은 직접 쓴 합성 글 | 공개 리포의 이용 조건(H-28, D-101) |
| 평가 출력 폴더 | 받은 P08 `eval/results/` | `eval/out/` | 설계 문서 우선(받은 prompts README §4) |
| 수치 기록 | 받은 11: `docs/metrics.md`·`docs/playbook.md` | `docs/worklog.md` 하나 | D-024 |
| 일정·현장 표기 | 받은 11 §9 막힘 기준 시간·확인 지점 · 날짜가 붙은 확인 표기 | 쓰지 않음. "해당 작업 단계에서 확인" | 날짜·일정 없음(받은 13 §1, `AGENTS.md` 4절) |
| 배포 확인 시점 | 받은 P09: P00~P08 머지 뒤 한 번에 | 머지한 작업의 단계를 다음 배포일에, P09는 전체 재확인 | 어긋남이 늦게 드러나지 않게(D-037 · D-102) |
| 참조 목록 | 받은 11: 비교용 참조 목록 | 리포에 없음. 결과 CSV 17·18칸 항상 빈 값 | D-016 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| Glue Python Shell의 Python 버전이 3.9인지(받은 02 §3) | P05 배포 때 | Glue 문서·콘솔 확인. 다르면 `make test-py39`의 버전을 맞춘다 |
| `moto`가 DynamoDB 트랜잭션·GSI·Step Functions 정의 검사를 어디까지 흉내 내는지 | P02 | 단위 테스트로 직접 확인. 모자라면 메모리 가짜로 대체 |
| PostgreSQL(pgvector) 컨테이너와 Aurora의 SQL 동작 차이(확장·버전·Data API 타입 변환) | P05·P06 배포 뒤 | Aurora `rqa_test` 스모크(8절) |
| `kordoc` 버전·HWPX·PDF 파싱 품질, ARM64 이미지(받은 문서 기준) | P04 머지 뒤 | 컨테이너 이미지 확인(H-31) |
| KB 숫자 필터 + HYBRID 동시 동작 · `.txt.metadata.json` 이름 규칙(받은 문서 기준) | P05 뒤 | `eval/kb_smoke.py`와 `Retrieve` 1회(H-32) |
| OAC + Function URL의 POST·SSE 왕복 등 AWS 사실 전부(받은 문서 기준, 이 세션에서 확인하지 않음) | P07 · P09 | 사람이 배포 뒤 `curl`(H-35) |

## 수용 기준

- [ ] [1차] P00: `make lint`·`make typecheck`·`make test`·`make test-py39`·`make contracts`가 오류 0이고 `make synth`는 "건너뜀"으로 성공한다. `ci.yml`의 `build-test`·`py39` 잡이 `policy`·`pr-rules`와 함께 초록이다.
- [ ] [1차] P00: 마커 `live`·`aws`·`golden`·`pg`·`py39`가 등록돼 있고 `make test`가 `-m "not live and not aws and not golden and not pg"`로 돈다.
- [ ] [1차] P00: `make test`가 줄 커버리지 80% 미만이면 실패한다(일부러 낮춘 예로 확인).
- [ ] [1차] P00: ID 헬퍼·S3 키 빌더 테스트(정상·오류 각 2개 이상)와 계약 검사(스키마·예제·`schemas.py` 일치)가 통과한다. 스키마 이력 하위 호환 검사기는 첫 MINOR 올림 PR에 있다.
- [ ] [1차] P00: `scripts/check-policy.sh`가 50KB를 넘는 픽스처와 `tests/golden/parse/` 밖의 `.pdf`·`.hwp`·`.hwpx`에서 실패한다.
- [ ] [1차] P01: 합성 테스트가 NAT 0·IGW 0·Aurora 최소 0 ACU·계정 가드·IAM 와일드카드를 검사하고 코드에 12자리 계정 값이 없다. `pg` 잡에서 마이그레이션 적용·롤백이 통과한다.
- [ ] [1차] P02~P07: 4절의 영역별 필수 테스트가 해당 작업 PR에 있고 `make test`가 AWS·규제 사이트 호출 0으로 통과한다.
- [ ] [1차] P05: 불변식 1~3(구간 겹침 0·현행 판 1개·`final`로 적재된 판 수 = 그 `parser_version`의 `parsed` 폴더 수)이 `tests/unit`에 있고 `tests/fixtures/kg_temporal/`의 일곱 경우가 통과한다.
- [ ] [1차] P06: 인용 검증(통과·탈락·전부 탈락)·필터 강제·`cannot_answer`·SSE 순서 테스트가 가짜 모델·가짜 KB로 통과하고 `revision_chain` SQL이 `pg` 잡에서 통과한다.
- [ ] [1차] P07: 가짜 Runtime·가짜 JWKS로 SSE·401·CSV 테스트가 통과하고 `web` 잡(`vitest` 커버리지 80%·SPA 빌드)이 초록이다.
- [ ] [1차] P08: 지표·`check_gold`·채점 파싱·날짜 대조·평가기 메타 테스트가 통과하고 `make check-gold`·`make eval-qa`·`make eval-dates`가 가짜로 돈다.
- [ ] [1차] 사람: `tests/live`·컨테이너 스모크·KB 스모크·단계 S0~S9·골든셋 평가 결과가 `docs/worklog.md`에 남아 있다(8절).
- [ ] [2차] Q07: 파서 규칙을 일부러 망가뜨린 PR이 parse-ci에서 실패한다.
- [ ] [2차] Q17: `eval.yml` 수동 실행에서 점수 미달 실행이 작업 실패로 표시된다.
- [ ] 항상: 테스트에 `.only(`·조건 없는 `.skip(`이 없고, 자동 테스트가 AWS·외부 사이트를 부르지 않는다.
- [ ] 남은 사람 결정(DN)이 없다.
- [ ] 항상: `bash scripts/lint-md.sh` 통과(오류 0).
