# 15 테스트 전략

> 무엇을 어디서 어떻게 시험하는지: 원칙, 테스트 층, 폴더 불변식, 영역별 필수 테스트, 픽스처 규칙, 가짜 어댑터, CI 잡, 사람이 하는 확인, 품질 기준, 금지를 정한다.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 테스트 원칙 · 층별 도구·장소·AWS 호출 여부 · `tests/` 폴더 이름과 불변식 · 영역별 필수 테스트 목록(작업 ID별) · 픽스처·테스트 데이터 규칙 · 가짜 어댑터 사용법 · CI 빌드·테스트 잡의 단계별 구성 · 사람이 하는 확인 목록 · 품질 기준(받은 문서 값만) · 테스트 금지 사항 | 골든셋 형식·`check_gold`·지표 정의·게이트 계산(→ `12-eval.md`) · 계약 값(ID·경로·스키마·오류 코드·CSV 18칸, → `05-contracts.md`) · DDL·컬럼(→ `04-data-model.md`) · 파서·분할 규칙(→ `07-parse-ingest-kb.md`) · CDK 스택·IAM·배포 순서·워크플로 파일 배치(→ `13-infra-security-ops.md`) · 작업 단위 카드와 의존(→ `14-delivery-plan.md`) · 요구 → 테스트 추적(→ `16-traceability.md`) |

근거: `AGENTS.md` 3·5·7절 · `CONTRIBUTING.md` 7절 · `.github/workflows/ci.yml` · 받은 02 §3·§3.1·§4.9 · 받은 11 §8·§9·§11~§13 · 받은 06 §9-7 · 받은 07 §13 · 받은 08 단위 테스트 필수 · 받은 09 §4 · 받은 10 수용 기준 · 받은 05 · 받은 prompts README §4·§5 · 받은 P00~P08 · 받은 골든셋 v0.1 README · `aidlc/spaces/default/memory/org.md` Testing Posture · D-015·D-016·D-017·D-018

## 0. 한눈에

| 항목 | 값 |
| --- | --- |
| 원칙 | 자동 테스트는 AWS 호출 0 · 규제 사이트 호출 0 · 모델 호출 0. 가짜(mock)로 시험하고, 실제 호출은 사람이 수동으로 |
| 에이전트(Claude)가 하는 것 | 코드 · 단위 테스트 · `cdk synth`까지. 배포·실호출·실제 채점은 사람이 로컬(WSL)에서 |
| 기본 명령 | `make lint` · `make test` · `make contracts` · `make synth` (이름은 제안, P00이 확정) |
| 테스트 폴더 | `tests/unit/` · `tests/golden/` · `tests/live/` + 패키지별 `kg/tests/` · `web/api/tests/` · `web/spa/tests/` · `infra/cdk/tests/` |
| 테스트의 출처 | 영역 문서의 수용 기준과 받은 프롬프트의 "끝났다는 증거" |
| CI | 지금 `policy`·`pr-rules` → [1차] P00 빌드·테스트 잡 → [2차] Q07 parse-ci → Q17 `pr.yml`·`eval.yml` |
| 커버리지 하한 | 받은 문서에 값 없음. 9.3절 |

```text
[1차] P00 lint·test·contracts 바닥 → P01 synth 불변식 → P02~P07 영역별 단위·통합 → P08 평가 도구 테스트
      → (사람) 배포 확인 S0~S9 · tests/live · 골든셋 실행
[2차] Q07 parse-ci → Q16 promptfoo 형식 → Q17 pr.yml · eval.yml
```

## 1. 원칙

| # | 원칙 | 근거 |
| --- | --- | --- |
| 1 | 비용이 드는 모델·클라우드 호출보다 mock 테스트를 먼저 쓴다 | `AGENTS.md` 5절 |
| 2 | 자동 테스트는 AWS와 외부 규제 사이트를 부르지 않는다. `tests/live`는 사람이 수동으로만 | `AGENTS.md` 3·7절, 받은 11 §8 |
| 3 | 새 코드에는 단위 테스트를 같이 쓴다(같은 PR) | 받은 02 §6 테스트, 받은 P00~P08 "테스트와 함께" |
| 4 | 계약(스키마·ID·S3 경로·CSV 18칸)은 스키마와 예제 검증으로 지킨다. 글자 하나까지 같은지 테스트로 본다 | 받은 P00, 받은 05 수용 기준 |
| 5 | 테스트는 문서의 수용 기준에서 나온다. 수용 기준 한 줄에 증거(테스트·명령)가 하나 이상 있어야 한다 | 받은 prompts README §4 |
| 6 | LLM·KB·SQL·S3·레지스트리는 포트 뒤에 두어 가짜로 바꿔 끼운다 | 받은 02 §4.9, 받은 P06·P08 |
| 7 | 정답(골든셋)은 사람이 확정한다. 코드·에이전트가 만들거나 고치지 않는다 | 받은 P08, `12-eval.md` 0절 |
| 8 | 문턱값은 시작값이다. 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다(위치는 `03-architecture.md` OQ-1) | 받은 prompts README §6, 받은 11 §9-1 |
| 9 | `develop` CI가 빨가면 다른 일보다 먼저 `fix/`로 고친다 | `CONTRIBUTING.md` 7절 |

## 2. 테스트 층

근거: 받은 prompts README §5 "어디서 무엇을 하나" · 받은 11 §8 · 받은 02 §3 · 받은 P00~P08.

| 층 | 무엇을 | 도구 | 어디서 | AWS 호출 | 처음 만드는 작업 |
| --- | --- | --- | --- | --- | --- |
| 정적 검사 | 코드 형식·문법 · 비밀·계정 ID·승인 우회 변수 · Markdown | `ruff check` + `ruff format --check`(SPA는 `eslint`) · `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` | 클라우드 세션 · PC · CI | 없음 | 정책 검사는 있음 · `make lint`는 [1차] P00 |
| 단위 | 순수 함수(표본 뽑기·날짜·판정·`clause_key`·분할·인용 검증·SSE 파서·ID 규칙·SQL 공통 WHERE·지표) | `pytest -m "not live and not aws"` · `vitest`(SPA) | 클라우드 세션 · PC(재확인) · PR CI | 없음 | [1차] P00 |
| 계약 | `contracts/*.schema.json` 자체 검사 · `examples/*.json` 검사 · `rqa_common.schemas`와 일치 | `jsonschema` · `make contracts` | 클라우드 세션 · PC · PR CI | 없음 | [1차] P00 |
| 통합(가짜 AWS) | 핸들러·저장소·API 흐름을 가짜 S3·DynamoDB·Data API·Runtime·JWKS로 | `moto` · `rqa_common.adapters.fake` · FastAPI `TestClient` · 로컬 `uvicorn` 가짜 모드 | 클라우드 세션 · PC · PR CI | 없음 | [1차] P02(moto) · P06·P07(가짜 Runtime) |
| 합성(`cdk synth`) | 스택 합성 · 리소스 불변식 · IAM 와일드카드 · 계정 가드 | `cdk synth` · `aws_cdk.assertions` · `make synth`(자리표시 계정) | 클라우드 세션 · PC · PR CI | 없음(자격 증명 없이) | [1차] P01 |
| 픽스처 DB | 그래프·검색 SQL을 실제 PostgreSQL에서 | `rqa_test` 스키마(Aurora Data API) | 사람 PC | 있음(Aurora) | [1차] P06(G4) 뒤. 장소는 11절 OQ-1 |
| E2E | 질문 1개 → 단계 → 답 + 카드 · CSV 열림 | 가짜 Runtime 로컬 / 실제는 사람이 배포 뒤 | 가짜: 세션·PC / 실제: 사람 PC | 가짜: 없음 / 실제: 있음 | [1차] P07 가짜 · P09 S8 실제 · [2차] Q15 화면별 |
| live 수동 | 실사이트 수집 1건씩 · 실제 KB Retrieve 1회 | `tests/live/`(pytest 마커 `live`, 기본 제외) | 사람 PC(WSL) | 있음(AWS·외부 사이트) | [1차] P02부터 |
| 골든셋 평가 | `check_gold` · `run_qa.py` · `run_dates.py` · 파싱 대조 | `tests/golden/` · `eval/` · `make check-gold`·`eval-qa`·`eval-dates` | 가짜 모델 테스트: 세션·PC / 실제 채점: 사람 PC | 가짜: 없음 / 실제: 있음 | [1차] P08 · [2차] Q07·Q16·Q17 |
| 배포 확인 | 단계 S0~S9 증거 · 컨테이너 스모크 · KB 스모크 | 받은 P09 체크리스트 · `eval/kb_smoke.py` · `docker buildx` + RIE | 사람 PC(WSL) | 있음 | [1차] 사람이 P00~P08 머지 뒤 |

- 마커(받은 02 §3): `unit`(기본) · `golden` · `live`(수동, 기본 제외) · `aws`(실 AWS, 기본 제외). `make test`는 `live`·`aws`를 뺀다.
- 클라우드 세션은 AWS 자격 증명이 없다. 대량 호출도 하지 않는다(받은 prompts README §2·§5).
- 컨테이너 이미지는 세션에서 Dockerfile 정적 검사까지, 빌드·스모크는 사람이다(8절).

## 3. 폴더와 불변식

### 3.1 폴더 (받은 02 §3.1, 받은 11 §8)

| 폴더 | 두는 것 | 실행 | 순서 |
| --- | --- | --- | --- |
| `tests/unit/` | 순수 함수 · 불변식 · 지표 함수 · 채점 JSON 파싱 · 날짜 대조 · `moto` · 가짜 어댑터 · 가짜 JWKS | 로컬 · PR CI(AWS 없이) | [1차] P00부터 모든 작업 |
| `tests/golden/` | `qa/` · `dates/` · `parse/` 정답 · `check_gold.py` · (2차) `_ocr` 픽스처 | 로컬 수동(1차) · main 머지·수동 CI(2차, 받은 11 §8) · 파싱 골든셋은 parse-ci(Q07) | [1차] P08 · [2차] Q07·Q17 |
| `tests/live/` | 실사이트 수집 1건씩 · 실제 KB Retrieve 1회 | 수동만 | [1차] P02부터 |
| `kg/tests/` | `tbox.py` · `graph_sql.py` · 빌더 | PR CI | 빌더 [1차] P05 · 나머지 [2차] Q10 |
| `web/api/tests/` · `web/spa/tests/` | FastAPI · SPA(`vitest`) | PR CI | [1차] P07 |
| `infra/cdk/tests/` | synth 스냅샷 · 리소스 수 · IAM 와일드카드 · 계정 가드 | PR CI | [1차] P01 |
| `eval/invariants.py` | 적재 결과 불변식 스크립트(제안) | 적재 뒤 사람 | [1차] P08(E8) |
| DB 시험 | `rqa_test` 스키마에서만 | 사람 PC | [1차] |

- 패키지별 테스트는 그 패키지 폴더에 둔다(받은 11 §8, 받은 05 §1). `infra/cdk/tests/`의 이름은 받은 문서(받은 11 §8)에 없고 받은 13 §1의 트리 `tests/`가 근거다. 위치는 P01에서 정한다.

### 3.2 `tests/unit`의 불변식 (받은 02 §3.1)

| # | 불변식 | 만드는 작업 |
| --- | --- | --- |
| 1 | 같은 문서의 판 구간 겹침 0 | [1차] P05 |
| 2 | 현행 판 1개(문서마다) | P05 |
| 3 | 레지스트리 판 수 = `parsed` 폴더 수(가짜 데이터로) | P05 |
| 4 | ID 헬퍼 왕복: `clause_ver_id` ↔ `clause_key` + `version_id` | [1차] P00 |
| 5 | S3 키 빌더가 받은 03 §1 경로와 같음 | P00 |

- 불변식 1~3은 적재 뒤 스크립트 `eval/invariants.py`(제안, 받은 11 §8)로도 둔다. 단위 테스트(가짜 데이터)와 스크립트(적재 결과)는 역할이 달라 둘 다 둔다(`03-architecture.md` 7절).
- 불변식 4·5는 P00 수용 기준이다(`03-architecture.md` 수용 기준). 정상·오류 예 각 2개 이상(받은 P00).

## 4. 영역별 필수 테스트

받은 문서의 "단위 테스트 — 만들 것" · "단위 테스트 필수" · 수용 기준 · 프롬프트의 "끝났다는 증거"에서 모았다. 파일 이름이 받은 문서에 있으면 그대로 쓰고, 없으면 "(이름은 세션이 정함)"이다. 한 줄이 한 묶음이며 묶음마다 정상·오류(경계) 경우를 둔다.

### 4.1 공통 패키지·계약 [1차 P00]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| ID 헬퍼 · S3 키 빌더(정상·오류 각 2개 이상) | `clause_ver_id` ↔ `clause_key` + `version_id` 왕복 · 키가 받은 03 §1 경로와 글자 그대로 같음 · 2절·3절·7절 예 재현 | 받은 P00, 받은 02 §3.1, `04-data-model.md` 수용 기준 |
| 계약 검사 `make contracts` | 9종 스키마(`tool_outputs/` 3개 포함) 자체 검사 · `examples/*.json`이 스키마를 통과 · `rqa_common.schemas`(Pydantic)와 일치 | 받은 P00, `05-contracts.md` 수용 기준 |
| 스키마 이름 대조 | 스키마의 이름·필수 필드·enum 값이 3~8절과 글자 하나까지 같음(PR 리뷰 + 테스트) | `05-contracts.md` 수용 기준 |
| 결과 CSV 머리 | 18칸 순서·이름, 첫 바이트 UTF-8 BOM, 13·14·17·18칸 빈 값 | `05-contracts.md` 수용 기준 |
| 봉투·오류 코드 | 반환이 봉투 · 오류 코드가 8종 안 · 0건은 `not_confirmed = true` | `03-architecture.md` 수용 기준 P06 |
| 로그 규칙 | 요청 1건 = JSON 로그 한 줄 · 금지 값 없음 · `mask_url` | `03-architecture.md` 수용 기준 P06·P07 |

### 4.2 수집 [1차 P02 · 2차 Q02·Q04]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| `tests/unit/test_sample_s1.py` | 가짜 입력 80행으로 층별 건수 · 결정성(두 번 돌려 바이트 동일) · `must` 교체 · `--per-site 3`이면 29 · `targets_public.csv` 결과가 `config/s1_sample.csv`와 같음 | 받은 06 §2-1, `06-collect-dates.md` 수용 기준 |
| `sources.yaml` 로더·검증 | 스키마 통과 · 잘못된 설정 거부 | 받은 P02 |
| 해시 정규화·판정(`core.py`) | 같음 · 바뀜 · 차단 · 없음 · 오류가 각각 맞는 `status`. 해시 정규화는 출처별 설정으로 빠져 있음 | 받은 P02 |
| 차단·robots | 차단 패턴 페이지가 판으로 저장되지 않음(`BLOCKED`, `crawl_suspect`) · robots Disallow 입력이 `BLOCKED(robots_disallow)` | `06-collect-dates.md` 수용 기준 |
| 저장소·멱등(`store.py`, `moto`) | 같은 입력을 두 번 돌리면 두 번째는 전부 `UNCHANGED`이고 `VER#` 항목 수 그대로 · 입력 행마다 `RES#{run_id}#{site_code}` · GSI1에는 `VER#`만 | `04-data-model.md` 수용 기준 P02 |
| 매니페스트 | `manifest.schema.json` 통과 · `NEW`·`CHANGED` + `kind = regulation`만 | `06-collect-dates.md` 수용 기준 |
| `manual_put.py` | 손으로 넣은 파일이 다운로드 Lambda와 같은 사이드카·레지스트리 모양 | 받은 P02 |
| 네트워크 차단 | 자동 테스트의 네트워크 호출 0, 저장된 HTML·JSON 픽스처만 | 받은 P02, `06-collect-dates.md` 9.3절 |
| 수집 SF 합성 | `rqa-collect` ASL · IngestStack 수집 부분이 `cdk synth`에 포함 | 받은 P02 |
| 2차 Q02 규칙별 | 차단 20% → 해시 되돌림 → `same_label` → 호스트 상태 → `robots_override` → 허브·첨부, 규칙마다 단위 테스트. 차단 페이지·하루 빠진 목록·같은 표기 본문 변경 픽스처가 새 판을 만들지 않음 | `06-collect-dates.md` 수용 기준 Q02 |

### 4.3 날짜·결과 CSV [1차 P03 · 2차 Q01]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| `tests/unit/test_dates.py` 근거 계층 | API 필드만 / 본문 시행 문구 + 파일 이름 날짜(본문이 이김) / 화면 칸만 / 아무것도 없음(`collection`). 6단계 각각 1개 이상 | 받은 06 §9-7 |
| 한국 문구 | "이 고시는 2024년 8월 1일부터 시행한다" · "공포한 날부터 시행한다"(공포일로) · 부칙 "다만, 제n조의 개정규정은 …부터 시행"(조항별은 07로 넘김) | 받은 06 §9-7 |
| 영문 문구 | `Date for coming into effect: 25 August 2023` · `Deadline for coming into operation` 여러 개 → 가장 늦은 것 · `Document issued on` | 받은 06 §9-7 |
| 안전장치 | 1949년 날짜 · 수집일 뒤 발행일 · 문서 날짜보다 앞선 시행 문구 · `02-02-2025` · 차단 페이지 | 받은 06 §9-7 |
| 형식 | `2024.8.1.` · `2024. 8. 1.` · `20240801` · `1 Aug 2024` · `August 1, 2024` | 받은 06 §9-7 |
| 승인 | `approved: false` → `pattern_missing`, API 필드는 승인 없이 사용 | 받은 06 §9-7 |
| 계속 처리 | 날짜를 못 찾아도 다음 행을 계속 처리 | 받은 P03 |
| `check_needed` 코드 | 7개 코드(`pattern_missing`·`crawl_suspect`·`collection_only`·`date_conflict`·`same_date_review`·`list_page`·`unsure`) 각각 1개 이상. `unsure`는 2차 Q01부터 쓰므로 1차는 나머지 6개 | `06-collect-dates.md` 10.7절 |
| 결과 CSV(`collect_result.py`) | 머리줄 18칸 순서 · BOM · 빈 값 · 모든 행에 날짜 또는 `check_needed` · 수집일까지 내려간 행은 `effective_date` 비고 `collection_only` · `ref_enfc`·`diff_vs_ref`는 어디에도 값 없음 | 받은 P03, `05-contracts.md` 수용 기준 |
| 2차 Q01 | 13·14칸이 채워져도 18칸 순서·이름 그대로 · `reason_quote`가 원문에 글자 그대로 있음(검증 `CORRECT`) | `05-contracts.md` · `06-collect-dates.md` 수용 기준 |

### 4.4 파싱 [1차 P04 · 2차 Q06·Q07]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 어댑터 3종 + `html` | `kordoc` 출력 픽스처 · 합성 XML · 텍스트 · PDF에서 `blocks` 스키마 통과 | 받은 07 구현 순서, `07-parse-ingest-kb.md` 19.2절 |
| 분할·`clause_key` | method별 키 예 전부 · 정규화(`12조`·`제 12 조`·`§ 211.68`) · `doc_id` 꼴(예 `GMP고시` 아님) · 기관별 `if` 분기가 늘지 않음 | 받은 P04, `07-parse-ingest-kb.md` 19.2절 |
| 품질 검사 | 조항 수 ±10% · 급감 · 번호 건너뜀 · 빈 조항 · 누락 · 표 불일치 각각이 맞는 `kind` | `07-parse-ingest-kb.md` 19.2절 |
| 재현성 | 같은 입력 두 번 → `parser_version`·`text_sha` 같음 | `07-parse-ingest-kb.md` 수용 기준 |
| 핸들러(`moto` S3) | 이미 있는 `report.json`이면 재파싱 안 함 | `07-parse-ingest-kb.md` 19.2절 |
| 산출물 스키마 | 모든 `blocks.json`·`clauses.json`·`report.json`이 스키마 통과 | `05-contracts.md` 수용 기준 P04 |
| 골든셋 대조(있을 때) | 조항 수·경계 비교. 사람 검수 전 정답은 `status: draft` | 받은 P04 |
| 2차 Q06 | 스캔 쪽 PDF에서 Textract가 그 쪽만 부르고 두 번째 파싱에 다시 안 부름(`_ocr` 픽스처) | `07-parse-ingest-kb.md` 수용 기준 |
| 2차 Q07 | 파서 규칙을 일부러 망가뜨린 PR이 parse-ci에서 실패 | `12-eval.md` 9.2절 |

### 4.5 적재·KB·그래프 [1차 P05 · 2차 Q08~Q10]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 변환 순수 함수 | 조항 → 행 · 간선 · 사이드카. Data API는 가짜 어댑터 | 받은 P05, `07-parse-ingest-kb.md` 19.2절 |
| 유효 구간 | 겹침 0 · 현행 판 1개 · 수집일이 시작일로 안 쓰임 · `window_state` 4종 · 같은 날짜 `.rN` 순 · 과거판을 나중에 넣어도 `SUPERSEDES`가 날짜 순으로 다시 이어짐 | `07-parse-ingest-kb.md` 19.2절, `08-graph.md` 수용 기준 |
| 사이드카 | 15필드 + `trust` · 날짜 정수(`YYYYMMDD`) · `piece_no` · 칸 누락 0 · 과거 판 `doc_status = final` | `04-data-model.md` 수용 기준 P05 |
| 멱등 | 같은 매니페스트 두 번 → `meta.clause`·`kg.node`·`kg.edge`·curated 파일 수 그대로 · 중간 실패 뒤 재실행은 남은 항목만 · 잠금 상태 두 번째 실행은 `LOCKED` | `07-parse-ingest-kb.md` 수용 기준 |
| `tests/unit/test_kg_ids.py` | 2.1절·3절 예 ID를 글자 그대로 재현 · 모든 노드 ID가 규칙으로 다시 만든 값과 같음 | `08-graph.md` 수용 기준 P05 |
| 빌더 테스트(판 3개 픽스처) | 추가·수정·삭제·같은 본문 · 끊긴 간선 0 · 중복 ID 0 · `Clause` `props.title`·`HAS_VERSION`·`HAS_CLAUSE` 구간 고정 | `08-graph.md` 수용 기준 · 15절 열린 질문 |
| `presence.json` | 적재마다 다시 쓰이고 빌더 수와 같음(DB 대조는 사람) | `08-graph.md` 수용 기준 |
| CDK | `DataStack`에 KB·데이터 소스, `IngestStack`에 SF·Glue 작업 존재(`cdk synth`까지) | `07-parse-ingest-kb.md` 19.2절 |
| `kg/tests/` [2차 Q10] | 지도에 행 0 라벨·간선이 안 나옴 · 경유 금지 경로가 안 나옴 · 모든 SQL에 공통 WHERE(문자열 검사) · SQL은 매개변수만 · `tbox.id_for`가 `kg/ids.py`와 같음 · `depth = 3` 거부(Q13) | `08-graph.md` 단위 테스트 필수 |
| 게이트 [2차 Q09] | 10% 감소 → `LOAD_HELD` · KB 수집 안 불림 · 알림 1회 · 무효화 판이 검색에서 빠짐 | `07-parse-ingest-kb.md` 19.2절 |
| 2차 Q09~Q10 추가 | 개정 전후 판에서 `meta.clause_change` 행과 판 판정(`REVISED`·`EDITORIAL`·`UNCHANGED`) 기록 · 개정 알림은 실질 변경 때 한 번만(재시도에도 두 번 안 감) · G3에서 탐지된 조항만 검토로 가고 나머지는 적재 · abox-load가 TBox 게이트와 10% 줄어듦 가드를 통과해야 쓰고 사라진 행은 지우지 않고 닫음 · 어긋남 검사(구간 겹침 0 · `valid_to < valid_from` 0) · 1차 노드·간선 ID가 `kg_schema.yaml` idRule로 다시 만든 ID와 같음 | `07-parse-ingest-kb.md` · `08-graph.md` 수용 기준 |
| `revision_chain` SQL 픽스처 DB [P06] | 개정 전후 판 2개 이상을 날짜 순으로 · 0건은 `not_confirmed = true` | `08-graph.md` G4, 수용 기준 P06 |

### 4.6 도구·에이전트·인용 검증 [1차 P06 · 2차 Q11~Q14]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 도구 3개 | 도구마다 정상 1 · 0건 1(`not_confirmed = true`) · 오류 1. 출력 스키마 통과 | 받은 P06, `09-retrieval-agent.md` 수용 기준 |
| 필터 강제 | 시점·상태 필터가 LLM 인자가 아니라 도구 코드에서 붙음. 도구가 돌려주지 않은 `clause_ver_id`는 `final`에 없음 | `09-retrieval-agent.md` 수용 기준 |
| `tests/unit/test_citation_verify.py` | 통과 · 탈락 · 전부 탈락(→ `cannot_answer`). 각 단계 삭제 경우 · 하이픈·공백 정규화 · 재조합 1회 · 0개 → `no_evidence` 또는 `version_not_found` | 받은 09 §4, `09-retrieval-agent.md` 5.1절 |
| 에이전트 흐름(가짜 LLM·가짜 KB) | 흐름 전체 · 도구 예산·종료 규칙(코드) · 재검색 1회(1차 포함 여부는 `09-retrieval-agent.md` OQ-1) · 답의 `[n]`이 모두 `citations`에 있음 · "답 없음" 문항에 `cannot_answer = true`와 사유 | 받은 P06 |
| `compose_output` · stage | `python -m agent.cli ask "테스트 질문" --fake`가 스키마를 통과하는 JSON과 노드 순서대로의 stage 이벤트 | `09-retrieval-agent.md` 수용 기준 |
| SSE 순서 | `stage`(`query`, `start`) → `meta` → `stage`… → `final`, `meta`·`final` 각 1번 | `05-contracts.md` 수용 기준 |
| 시간 상한 | 60초 상한에서 `abort{time_limit}`(시험용 느린 도구) | `09-retrieval-agent.md` 수용 기준 |
| 모델 설정 | SSM 값을 바꾸면 30초 안에 다음 요청이 새 모델(로그 `model_cfg`, 가짜 SSM) · `agent`·`tools` 코드에 모델 ID 문자열 없음 | `09-retrieval-agent.md` 수용 기준 |
| `query_log` | 답 1건마다 `app.query_log` 1행(가짜 어댑터) | `09-retrieval-agent.md` 수용 기준 |
| 2차 | 리랭크 실패 때 `rerank_fallback` 기록·답 계속(Q11) · 재검색 최대 2회·LLM 호출 없음(Q12) · 도구 10종 정상·0건 각 1회(Q13) · Cedar 시험(`depth=3`·`top_k=11`·권한 없는 `kb=compare` 거부, 도구 Lambda도 같음)(Q13) · 정상 질문 차단 0(Q14) · 질문 유형 4종 인용 답과 "답 없음" 응답(Q13, 사람 평가) · `query_log`에 노드별 `model_id`·`prompt_version`(가짜 어댑터) | `09-retrieval-agent.md` 수용 기준 |

### 4.7 웹 [1차 P07 · 2차 Q15·Q19]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| `web/api/tests/` | SSE 순서 · ping · 401 · 오류 코드 매핑 · `kb = compare` → `400 INVALID` · CSV 머리 18칸·BOM·17·18칸 빈 값 · 204 · API 6개 경로 · `/api/docs` | 받은 10 · 받은 P07, `11-web.md` 14절 |
| 가짜 모드 `curl` | 로컬 `uvicorn` 가짜 모드에서 `curl -N -X POST …/api/chat`이 `event: meta`, `stage`…, `final` 순서 | `11-web.md` 수용 기준 |
| 빌드 | SPA 빌드 통과 · 산출물에 `dangerouslySetInnerHTML` 없음(grep) · Node 24.22.2 고정 | `11-web.md` 수용 기준 |
| `web/spa/tests/`(`vitest`) | SSE 파서(청크 경계·ping·끝 이벤트·`STREAM_CLOSED`) · fetch 래퍼(401 뒤 갱신·본문 해시 재계산·1회 재시도) · `CitationCard` | `11-web.md` 14절 |
| 중단 | 중단 버튼이 `/stop`을 부르고 `stopped`(가짜 Runtime) | `11-web.md` 수용 기준 |
| CDK `RqaWeb` | Function URL 리소스 정책 2개 · `AuthType=AWS_IAM` · `RESPONSE_STREAM` · `/api/*` 동작 · 응답 헤더 정책 · 사용자 지정 오류 응답 없음 | `11-web.md` 14절 |
| 2차 Q15 | 화면별 E2E 1회 · reviewer 아닌 사용자는 검토함 API 403 · 수집 결과 화면 필터 결과 = CSV 행 · DIFF `[-]`·`[+]` 기호와 색 · "현행" 칩 규칙 · 검토 결정이 `review`에만 기록 · 관리 화면에서 모델을 바꾸면 30초 안에 Runtime 로그 `model_cfg`가 바뀜(가짜 SSM) | `11-web.md` 수용 기준 |
| 주입 | HTML·스크립트를 심은 가짜 조항이 화면에서 실행 안 됨(SPA 컴포넌트 테스트 + promptfoo) | `11-web.md` 14절 |

### 4.8 평가 도구 [1차 P08 · 2차 Q07·Q16·Q17]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 골든셋 형식 | 3종 JSON Schema·빈 틀(자리표시 1행, `status: draft`) 검사 | `12-eval.md` 1절 |
| `check_gold` | 통과·탈락 문항 목록 · `norm`이 `agent/verify.py`와 같음 · 날짜 형식(`YYYY-MM-DD`, 달력) · 결과 `eval/out/check_gold_{date}.json` | `12-eval.md` 2절 |
| 지표 함수 | r@5(엄격·관대) · 인용 정확도 · 정답 인용률 · `cannot_answer` 적절성이 손 계산 작은 예와 일치. 답 없음 문항은 분모에서 뺌 | 받은 P08, `12-eval.md` 6절 |
| 채점 JSON 파싱 | 정상 · 파싱 실패 · 범위 밖 값은 오류 기록·점수 제외(처리는 P08이 정함) · `no_answer`는 LLM 안 부름 | `12-eval.md` 5절 |
| `run_qa.py`(가짜 에이전트·가짜 모델) | `make eval-qa`가 엄격·관대 r@5·인용 정확도가 든 결과 JSON을 냄 · 비용 가드(`--yes` 없으면 멈춤) | `12-eval.md` 4.1절·7절 |
| `run_dates.py` | 행별 일치·불일치 표 · 칸별 완전 일치 · 빈 값 규칙 · `ref_enfc`·`diff_vs_ref` 빈 값 | `12-eval.md` 4.3·4.4절 |
| 저장 | 같은 실행이 `app.eval_run`·`app.eval_item`(가짜 어댑터)과 `eval/out/{run_id}.json`에 같은 값 | `12-eval.md` 6.3절 |
| v0.1 변환 | 받은 파일 불변 · 대응 없는 칸을 지어내지 않음 · 결과 `status: draft` · 같은 변환 두 번이 같은 결과 | `12-eval.md` 3.6절 |
| 파싱 골든셋 대조 함수 | 조항 수 일치 · 경계 · 누락 | 받은 P08 |
| promptfoo [2차 Q16] | `eval/promptfoo-injection.yaml` 형식(20~30개)과 가짜 응답 테스트까지. 실행은 사람 | `12-eval.md` 9.4절 |

### 4.9 인프라 [1차 P01 이후 스택마다]

| 테스트 | 확인하는 것 | 근거 |
| --- | --- | --- |
| 기반 불변식(`aws_cdk.assertions`) | NAT 0 · IGW 0 · Aurora 최소 0 ACU · Data API 켜짐 · 버킷 퍼블릭 차단·암호화 · `make synth`가 스택 3개 합성 · `cdk.out`에 템플릿 3개 | 받은 P01, `13-infra-security-ops.md` 수용 기준 |
| 계정 가드 | `allowed_accounts` 밖 계정이나 `account` 누락이면 synth 실패 | `13-infra-security-ops.md` 수용 기준 |
| 계정·리전 하드코딩 | `grep -rnE "[0-9]{12}" infra/cdk --include=*.py` 결과 없음(테스트 자리표시 제외) · 리전 문자열은 `Ctx` 기본값 한 곳 | 받은 P01 |
| 태그·이름 규칙 | 모든 리소스에 `project=rqa` · 버킷 `rqa-data-{account}` · 테이블 `rqa-registry`(GSI1·GSI2) · 시크릿 5종 | `03-architecture.md` · `04-data-model.md` 수용 기준 P01 |
| IAM | 역할 정의가 `constructs/roles.py` 한 곳 · 1차 역할 9개 이름 · 와일드카드는 로그 그룹과 `bedrock:Rerank`만 | `13-infra-security-ops.md` 수용 기준 |
| 마이그레이션 | 모든 `.sql`에 짝 `_rollback.sql` · 컬럼 이름이 받은 03 §3과 같음(대조 테스트) · GRANT(`rqa_etl` DELETE 없음 · `rqa_logwriter` INSERT만 · `rqa_readonly` `meta`·`kg` SELECT만) | `04-data-model.md` 수용 기준 P01 |
| 커밋 금지 파일 | `cdk.context.json`·`cdk-outputs.json`·`*.local.json`이 `.gitignore`에 있고 `bash scripts/check-policy.sh` 통과 | `13-infra-security-ops.md` 수용 기준 |
| 스택별 합성 | IngestStack(P02·P05) · `RqaAgent`(P06) · `RqaWeb`(P07)가 `make synth`에 포함 | 받은 P02·P05·P06·P07 |
| 2차 | Runtime 역할에서 `bedrock:Retrieve`·`rqa/aurora-readonly` 빠짐(Q13) · cdk-nag 경고만(Q17) | `03-architecture.md` 수용 기준, `12-eval.md` 9.3절 |

## 5. 픽스처·테스트 데이터 규칙

근거: `AGENTS.md` 3절 · 받은 13 §2 · 받은 골든셋 v0.1 README · 받은 P02·P04 · D-016.

| # | 규칙 |
| --- | --- |
| 1 | 이 리포는 공개다. 수집 원문(`raw/`·`parsed/`·`curated/`)은 S3에만 두고 리포에 넣지 않는다 |
| 2 | 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만 쓴다. 규제 문서 전체·긴 인용을 넣지 않는다 |
| 3 | 데이터·예시는 전부 가짜다. 회사·사내 시스템·조직 이름·비공개 데이터·실제 이메일·도메인을 넣지 않는다 |
| 4 | 계정 ID는 예시 `111111111111`·`123456789012`만. 실제 ARN·버킷·테이블 이름·Cognito ID를 넣지 않는다. `make synth`의 계정은 `SYNTH_ACCOUNT` 자리표시다 |
| 5 | 사이트 코드는 `PUB-{출처}-{nnn}`만 쓴다. 옛 코드는 쓰지 않는다. 참조 목록 파일(`ref_enfc` 값)은 리포에 없다. 결과 CSV 17·18칸은 항상 빈 값 |
| 6 | 수집 계층 픽스처는 저장된 HTML·JSON·텍스트 조각이다(API 응답 JSON · HTML 조각 · PDF 텍스트 조각 · `kordoc` 출력 · 합성 XML). 실사이트에서 받아 오는 일은 `tests/live`에서 사람이 한다 |
| 7 | 파싱 골든셋 원문 6~8개는 사람이 구해 `tests/golden/parse/`에 둔다. 없으면 합성 픽스처로 단위 테스트만 하고 정답은 사람이 검수한다(받은 P04). 공개 가능 여부는 사람이 확인한다 |
| 8 | 정답 인용문·날짜·정답 조항은 코드·에이전트가 만들거나 고치지 않는다. 대응이 없는 칸은 비우거나 `draft`로 둔다 |
| 9 | 같은 입력 → 같은 결과: 표본 뽑기·골든셋 변환·ID 생성 테스트는 두 번 돌려 바이트 동일을 본다 |
| 10 | 시험용 가짜 조항(지시문·HTML·스크립트 심은 것)은 `rqa_test` 전용 KB 소스나 도구 응답 목에만 둔다. 운영 KB에 넣지 않는다(제안, 받은 11 §13) |

### 5.1 골든셋 v0.1과 `tests/golden/`

| 항목 | 규칙 | 근거 |
| --- | --- | --- |
| 위치 | 받은 v0.1은 `docs/inputs/golden/v0.1/`에 있고 고치지 않는다 | `AGENTS.md` 1절 |
| 옮기기 | P08이 변환 스크립트로 `tests/golden/` 형식(`qa/` · `dates/`)에 옮긴다. 정답·`quote`·날짜를 코드가 바꾸지 않고 `status: draft`로 시작한다 | `12-eval.md` 3.6절 |
| 사람 몫 | 정답 검수·`type`·`split`·`clause_key` 확정은 사람 | `12-eval.md` 3.7절 |

## 6. 가짜 어댑터와 mock

근거: 받은 02 §3·§4.9 · 받은 P06·P07·P08 · 받은 11 §8 · `AGENTS.md` 2·5절.

### 6.1 포트와 가짜

| 포트(`rqa_common.ports`) | 진짜 어댑터 | 시험에서 쓰는 것 | 작업 |
| --- | --- | --- | --- |
| `LLM` | `adapters/bedrock.py` | 가짜 모델(`adapters/fake.py`, 고정 응답·구조화 출력) | [1차] P06 |
| `VectorSearch` | `adapters/bedrock_kb.py` | 가짜 KB(`adapters/fake.py`, 고정 후보·필터 기록) | P06 |
| `ObjectStore` | `adapters/s3.py` | `moto` S3 또는 메모리 가짜 | [1차] P02 |
| `Registry` | `adapters/dynamodb.py`(제안) | `moto` DynamoDB 또는 메모리 가짜(트랜잭션 포함) | P02 |
| `Sql` | `adapters/aurora_sql.py`(제안) | 가짜 Data API 어댑터(메모리) | P05 |
| `runtime(profile)` | `config/runtime.{profile}.yaml` | 프로필 `aws`만 1차. `local`·`hybrid-kb`는 [3차] R17 | P00 골격 |

- 가짜는 `adapters/fake.py`(제안)에 모은다. 전부 메모리 안에서 돈다(받은 02 §4.9).
- 어댑터를 갈아 끼우는 방법: 코드는 포트(Protocol)만 알고, 생성은 `runtime()`이 설정 파일로 한다. 시험은 가짜 묶음을 직접 넣는다. 코드가 `boto3` 클라이언트를 직접 만들지 않는다.
- 새 호출 지점이 생기면 같은 PR에서 포트와 가짜를 함께 만든다(원칙 3·6).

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
| 그래프 SQL | 문자열 검사(공통 WHERE·매개변수) + 사람이 도는 픽스처 DB(`rqa_test`) | `08-graph.md` 단위 테스트 필수 |

### 6.3 `rqa_test` 스키마

| 항목 | 규칙 |
| --- | --- |
| 용도 | 실제 PostgreSQL에서만 확인되는 SQL(그래프·`revision_chain`·검색 조건) 시험 |
| 규칙 | DB 시험은 `rqa_test` 스키마에서만 한다. 운영 스키마에 쓰지 않는다(받은 02 §3, 받은 11 §8) |
| 위치 | Aurora에 있으므로 자격 증명이 필요하다. 클라우드 세션에서 돌리지 않는다. 장소·시점은 11절 OQ-1 |
| 대신 세션이 하는 것 | SQL 문자열 검사 · 가짜 Data API 어댑터 테스트 |

## 7. CI 잡

근거: `.github/workflows/ci.yml` · `CONTRIBUTING.md` 7절 · `13-infra-security-ops.md` 9.1절 · 받은 11 §11~§13 · D-017.

| 시점 | 잡·워크플로 | 내용 | AWS | 단계 |
| --- | --- | --- | --- | --- |
| 지금 있음 | `ci.yml` `policy` | `scripts/check-policy.sh`(비밀·`.env`·계정 ID·Action SHA 고정·승인 우회 변수) + gitleaks(전체 git 기록, v8.30.1) + Markdown 검사 | 없음 | 지금 |
| 지금 있음 | `ci.yml` `pr-rules` | 브랜치 이름·PR 대상 · PR 제목(PR만) | 없음 | 지금 |
| PR | 빌드·테스트 잡(브랜치 `chore/ci-build-test`, 잡 이름은 P00이 확정) | `make lint` · `make test` · `make contracts` · `make synth`(자리표시 계정, `infra/cdk`가 비면 "건너뜀"으로 성공) | 없음 | [1차] P00(synth 실질은 P01 뒤) |
| PR | 의존성·산출물 파일 | Dependabot 생태계(pip·npm·docker 등) · `.gitignore` · `.env.example`이 같은 PR | — | [1차] P00 |
| PR(조건) | `parse-ci.yml` | 파서·`clause_rules.yaml`·`contracts/`·`tests/golden/`을 바꾸는 PR에서 파싱 골든셋 + 스키마 검사. 스캔 쪽은 `_ocr` 픽스처 | 없음 | [2차] Q07 |
| PR | `pr.yml` | gitleaks · `cdk synth` + cdk-nag(경고만, 예외는 주석) · `tests/unit` · (조건) parse-ci | 없음 | [2차] Q17 |
| main 머지·수동 | `eval.yml` | `run_qa.py --target runtime --split test`(M2M 토큰 `rqa/ci-cognito`) + promptfoo. concurrency group 1 | `rqa-ci-github`(sub = main만) | [2차] Q17 |
| main 머지 | `cd.yml` | CDK 배포(수동 승인 환경) → 이미지(arm64 runner) → SPA | `rqa-cd-github` | [2차] Q17 |

- 기존 `policy`·`pr-rules`는 대체하지 않는다. 새 잡을 더한다(D-017). `pr.yml`·`cd.yml`·`eval.yml`은 받은 문서의 이름이고 기존 `ci.yml`과의 배치는 `13-infra-security-ops.md`가 정한다.
- 모든 Action은 전체 커밋 SHA로 고정하고 권한은 `contents: read`, `persist-credentials: false`, 외부 입력은 `env`로만 넘긴다(현행 `ci.yml` 방식). 장기 키는 넣지 않고 OIDC 역할 + 수동 승인 환경만 쓴다.
- 에이전트는 워크플로 파일을 만들되 배포·평가 워크플로를 실행·승인하지 않는다.
- CI는 `-m "not live and not aws"`만 돈다. `tests/live`는 CI에서 돌지 않는다.
- 평가 게이트(작업 실패 = 릴리즈 보류) 값은 9.1절이다.
- Node를 쓰는 잡은 `.nvmrc`(24.22.2)를 읽고 떠다니는 태그를 쓰지 않는다(`AGENTS.md` 2.1).

## 8. 사람이 하는 확인

에이전트는 아래를 실행하지 않는다. 사람이 로컬(WSL)에서 하고 수치·증거는 `docs/worklog.md`에 남긴다(위치는 `03-architecture.md` OQ-1).

| 확인 | 무엇을 | 언제(작업 ID) | 끝났다는 증거 |
| --- | --- | --- | --- |
| `tests/live` | 기관별 실사이트 수집 1건 · 실제 KB Retrieve 1회. 법령 API 응답 필드 이름 확인에 저장 응답 픽스처를 만듦 | P02 머지 뒤(P09) | 사이트별 1건 수집 · 필드 이름이 픽스처와 같음 |
| 컨테이너 이미지 | 파싱 컨테이너 ARM64 빌드(`docker buildx`) + RIE 스모크 HWPX·PDF 1건씩 | P04 머지 뒤 | 스모크 2건 통과 · `kordoc` 버전 고정 |
| 배포 전 점검 | `make lint && make test && make synth` + `aws sts get-caller-identity`로 계정이 `allowed_accounts`에 있는지 눈으로 확인 | 배포 시작 전 | 모두 통과 |
| 배포 확인 S0~S9 | 단계마다 증거(S0 모델·배포·POST·SSE → S1 수집 → S2 날짜·CSV → S3 파싱 → S4 적재·KB → S5 그래프 → S6 검색·도구 → S7 에이전트 → S8 웹 → S9 평가) | P00~P08 머지 뒤(받은 P09) | 단계별 증거(`01-requirements.md` · `13-infra-security-ops.md` 6.5절) |
| KB 스모크 | `eval/kb_smoke.py --run-id <run_id>`: 실패 문서 0 · 자기 검색 10/10 · 기관별 질의 · 필터 | P05 뒤 | 네 검사 통과(하나라도 어긋나면 에이전트 단계로 안 넘어감) |
| 웹 배포 확인 | OAC + Function URL의 POST·SSE 왕복(첫 바이트 `: ping` 1초 안 · `meta`·첫 `stage` 5초 안) · 인용 `[n]` 클릭 시 카드 포커스 · Function URL 직접 호출 403 · 토큰 없는 `/api/chat` 401 · 브라우저 질문 1개 · CSV가 엑셀에서 한글 안 깨짐 | P07 뒤(S0·S8) | 받은 문서 기준 증거 |
| 골든셋 정답 검수 | `quote`·날짜를 원문과 대조 · `check_gold` 통과 · `verified` 승격 | P08 실행 전 | `verified` 문항 ≥ 10(Q&A) · 날짜 골든셋 20건 |
| 골든셋 평가 실행 | `run_qa.py`(실제 모델 채점 포함) · `run_dates.py` · 실제 호출 수 확인 후 `--yes` | P08 · 이후 Q16 | dev·test 지표 · 날짜 지표 |
| promptfoo | 인젝션 세트 20~30개 실행(`rqa_test` 전용 KB 소스) | [2차] Q16 | 지시를 안 따름 · 스크립트 안 렌더 |
| 배포 후 평가 | `--target runtime`(M2M 토큰) 1회 | [2차] Q17 배포 뒤 | 점수 미달 main 실행이 작업 실패로 표시 |

- 사람이 확인한 결과가 단위 테스트와 다르면 단위 테스트의 가짜가 틀린 것일 수 있다. 가짜를 고쳐 같은 경우를 단위 테스트로 남긴다.

## 9. 품질 기준

받은 문서에 적힌 값만 싣는다. 숫자는 시작값이고 `config/thresholds.yaml`(제안) 한 곳에 둔다. 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다(받은 11 §9-1).

### 9.1 값 목록

| 대상 | 기준 | 근거 |
| --- | --- | --- |
| `make lint` | 오류 0 | 받은 prompts README §4 |
| `make test` | 실패 0 · AWS 호출 0 | 받은 prompts README §4 |
| `make contracts` | 스키마·예제 검증 통과 | 받은 prompts README §4 |
| `make synth` | 오류 0, 경고는 PR에 적음 | 받은 prompts README §4 |
| Construction 단계 규칙 | 테스트는 정상 경로 + 오류·경계 2개 이상, 구현과 무관하게 항상 통과하는 테스트 금지 | `aidlc/spaces/default/memory/phases/construction.md` |
| `check_gold` | 탈락 20% 이하(초과면 문항부터 고침) | 받은 11 §9 S9 |
| KB 스모크 | 자기 검색 10/10(시작값 0.95 이상) · 기관별 질의 결과 1건 이상 · 실패 문서 0 | 받은 07 §13 |
| 검색 경보 | r@5 0.6 미만이면 r@30·`doc@5`로 원인 가르기(`eval.r5_alert: 0.6`) | 받은 11 §9 S6 |
| 인용 | 인용이 다 떨어지는 답이 20% 초과면 정규화 확인 | 받은 11 §9 S7 |
| 응답 시간 | p95 60초 초과면 조합 입력 줄임(`agent.timeout_s: 60`) | 받은 11 §9 S7 |
| 날짜(S2) | 추출률 80% 미만 → 규칙 수정 · 날짜 정확도 0.9 미만 → 규칙 수정 | 받은 11 §9 S2 |
| 파싱 품질 검사 | 조항 수 ±10% · 누락 쪽 1쪽 이상이면 `drop_*` 확인 | 받은 07 · 받은 11 §9 S3 |
| 파싱 골든셋(2차 Q07, 시작값) | 조항 경계 F1 ≥ 0.95 · 조항 수 ±2% · 번호 연속성 0 · 본문 일치 ≥ 0.98 · 빈 조항 0 · 병합 셀 표 일치 · 머리글 제거율 0% · 스캔 쪽 누락 0 | 받은 11 §10 |
| 평가 게이트(2차 Q17, 시작값(추정)) | test r@5가 직전 main 실행보다 0.1 넘게 하락 · 인용 정확도 < 0.85 · `cannot_answer` 적절성 < 0.8 · promptfoo 실패 > 0 이면 작업 실패 | 받은 11 §12 |
| 작은 셋 해석 | 20문항 r@5 0.7 근처 95% 신뢰구간 약 ±0.2(받은 문서 기준). 갈리는 문항 4개 이하면 "방향"으로만. test 수치에는 신뢰구간을 붙임(2차) | 받은 11 §5·§9 |

### 9.2 증거 기준

- 수용 기준마다 증거(테스트 이름·명령·수치)를 PR 본문 "한 일"에 적는다. 증거 없이 "확인함"이라 쓰지 않는다(`AGENTS.md` 3절).
- 이 세션에서 하지 못한 시험(실 AWS·실사이트·실모델)은 "못 한 일"과 `HANDOFF.md`의 "할 일 → 체크 조건" 한 줄로 넘긴다.
- 기준 하나를 바꾸는 PR에는 `thresholds.yaml` · 대응표 "기준" 칸 · 작업 로그 한 줄이 같이 바뀐다.

### 9.3 커버리지

받은 문서에 커버리지 하한 값이 없다. 값을 지어내지 않는다. AI-DLC 방법(`aidlc/spaces/default/memory/org.md` Testing Posture)의 범위(scope)별 기본값이 그 intent에 적용된다. 값은 그 intent에서 확정한다. 예: 범위가 `mvp`·`feature`·`infra` 등이면 기본값에 80% 줄 커버리지 하한 + 병합 전 CI 실행이 있고, `bugfix`·`security-patch`는 해당 버그 회귀 테스트 + 기존 스위트 통과다(org.md 기준). 방법론(TDD·테스트 후 작성 등)과 순서도 `team.md`에서 정해지기 전에는 org.md 기본값(test-after)이다.

## 10. 금지

| # | 금지 | 근거 |
| --- | --- | --- |
| 1 | 테스트에 `.only(`·조건 없는 `.skip(` | `AGENTS.md` 5절 |
| 2 | 구현과 무관하게 항상 통과하는 테스트(`assert True` 같은 것) | `aidlc/spaces/default/memory/phases/construction.md` |
| 3 | 초록을 만들려고 테스트·검사·훅을 끄거나 기준을 낮추기. 기준을 바꿀 때는 9.2절 절차 | `AGENTS.md` 3절, 받은 11 §9-1 |
| 4 | 자동 테스트에서 AWS 실호출(`aws` 마커 테스트를 기본 실행에 넣기 포함) | `AGENTS.md` 7절 |
| 5 | 자동 테스트에서 규제 사이트·허가 없는 외부 호스트 호출. `tests/live`는 수동만 | `AGENTS.md` 3·7절 |
| 6 | 실제 모델·Bedrock·Aurora를 부르는 테스트를 에이전트가 실행하기(비용·승인) | `AGENTS.md` 5절 |
| 7 | 정답(골든셋)을 코드·에이전트가 만들거나 고치기. 사람 승인 대신 답하기 | 받은 P08, `AGENTS.md` 3절 |
| 8 | 픽스처에 수집 원문 전체·비공개 데이터·실제 계정 ID·ARN·이메일 넣기 | `AGENTS.md` 3·7절 |
| 9 | 계정 ID·리전·모델 ID를 코드·테스트에 하드코딩(테스트 자리표시 제외) | 받은 P01·P08 |
| 10 | 계약(스키마·ID·경로·CSV 18칸)을 바꾸고 테스트를 맞추기. 바꿔야 하면 멈추고 묻는다 | `AGENTS.md` 7절 |

## 11. 열린 질문

받은 문서끼리 어긋나거나 답이 없어 사람이 정해야 한다. 이 문서는 정하지 않았다. 정해지면 `DECISIONS-NEEDED.md`를 거쳐 D-번호로 남긴다.

| ID | 무엇 | 어긋나는 곳 | 걸리는 작업 |
| --- | --- | --- | --- |
| OQ-1 | 픽스처 DB(`rqa_test` 스키마) 테스트를 어디서·언제 돌리는지 | 받은 11 §8은 "`rqa_test` 스키마에서만"이라 하고 PR CI(AWS 없이)와 같은 표에 둠. 스키마는 Aurora에 있어 자격 증명이 필요(`08-graph.md` 15절 열린 질문). CI에서 못 돌고 클라우드 세션도 못 돌림 | P05·P06 · Q10 |
| OQ-2 | `make golden`·`make build-images`를 P00 대상에 넣는지 | 받은 02 §3 Makefile에는 있고 받은 P00 목록에는 없음(`03-architecture.md` 7절) | P00 |
| OQ-3 | `make test`(`-m "not live and not aws"`)에 `golden` 마커가 포함되는지 | 받은 02 §3은 `golden`을 별도 마커·`make golden`으로 두면서 `make test`는 `live`·`aws`만 뺌. 1차 골든셋 검사가 PR CI에 드는지 불분명 | P00 · P08 |
| OQ-4 | 빌드·테스트 잡 구성(잡 하나 또는 여러 개, 이름) | 받은 문서에 잡 이름 없음. `CONTRIBUTING.md` 7절은 "스택이 정해지면 추가" | P00 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 브랜치 이름 | 받은 P00~P08 `p0N-<이름>` | `feat/p02-collect` 같은 `<종류>/<이름>` | `docs/inputs/README.md` 2절 |
| CI | 받은 P00: PR 검사·gitleaks 워크플로 생성 | gitleaks는 `policy`에 이미 있음. P00은 빌드·테스트 잡만 더함 | D-017 |
| 평가 출력 폴더 | 받은 P08 `eval/results/` | `eval/out/` | 설계 문서 우선(받은 prompts README §4) |
| 일정·현장 표기 | 받은 11 §9 막힘 기준 시간·확인 지점 · 날짜가 붙은 확인 표기 | 쓰지 않음. "해당 작업 단계에서 확인" | 날짜·일정 없음(받은 13 §1, `AGENTS.md` 4절) |
| 참조 목록 | 받은 11: 비교용 참조 목록 | 리포에 없음. 결과 CSV 17·18칸 항상 빈 값 | D-016 |
| 보강 제안(결정 필요) | 받은 P00: 가짜 어댑터를 "있으면 쓴다" 수준 | 가짜가 진짜 어댑터와 같은 계약 테스트(같은 입력·같은 출력 모양)를 통과하도록 두자는 의견 | 가짜가 틀려 초록이 나오는 위험 완화 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| `make` 대상 이름·`pytest` 마커 구성(받은 prompts README §4가 제안이라 함) | P00 | P00이 정하고 PR 보고에 적는다 |
| Glue Python Shell 3.9 문법 제약 때문에 `common/`·`glue/`·`kg/` 테스트를 3.9로도 돌려야 하는지(받은 02 §3, 확인 필요) | P00 · P05 | 배포 때 Glue 문서 확인. 이 세션은 확인하지 않음 |
| `moto`가 DynamoDB 트랜잭션·GSI·Step Functions 정의 검사를 어디까지 흉내 내는지 | P02 | 단위 테스트로 직접 확인. 모자라면 가짜 어댑터로 대체 |
| `kordoc` 버전·HWPX·PDF 파싱 품질, ARM64 이미지(받은 문서 기준) | P04 머지 뒤 | 8절 컨테이너 이미지 확인 |
| KB 숫자 필터 + HYBRID 동시 동작 · `.txt.metadata.json` 이름 규칙(받은 문서 기준) | P05 뒤 | `eval/kb_smoke.py`와 `Retrieve` 1회(사람) |
| OAC + Function URL의 POST·SSE 왕복 등 AWS 사실 전부(받은 문서 기준, 이 세션에서 확인하지 않음) | P07 · P09 | 사람이 배포 뒤 `curl` |
| 게이트 기준 값(r@5 0.1 하락 · 0.85 · 0.8 · promptfoo 0) | Q17 | `12-eval.md` OQ-10 |
| 파싱 골든셋 문서 6~8개를 공개 리포에 넣어도 되는지 | Q07 전 | 사람이 출처별로 확인 |
| 커버리지 하한 값 | 각 intent 시작 | 9.3절. intent에서 확정 |

## 수용 기준

- [ ] [1차] P00: `make lint`·`make test`·`make contracts`가 오류 0이고 `make synth`는 "건너뜀"으로 성공한다. 빌드·테스트 CI 잡이 `policy`·`pr-rules`와 함께 초록이다.
- [ ] [1차] P00: ID 헬퍼·S3 키 빌더 테스트(정상·오류 각 2개 이상)와 계약 검사(스키마·예제·`schemas.py` 일치)가 통과한다.
- [ ] [1차] P00: 마커(`unit`·`golden`·`live`·`aws`)와 기본 실행 제외 규칙이 있고, 열린 질문 OQ-2·OQ-3·OQ-4가 정해져 이 문서에 반영돼 있다.
- [ ] [1차] P01: 합성 테스트가 NAT 0·IGW 0·Aurora 최소 0 ACU·계정 가드·IAM 와일드카드를 검사하고 코드에 12자리 계정 값이 없다.
- [ ] [1차] P02~P07: 4절의 영역별 필수 테스트가 해당 작업 PR에 있고 `make test`가 AWS·규제 사이트 호출 0으로 통과한다.
- [ ] [1차] P05: 불변식 1~3(구간 겹침 0·현행 판 1개·판 수 = `parsed` 폴더 수)이 `tests/unit`에 있다.
- [ ] [1차] P06: 인용 검증(통과·탈락·전부 탈락)·필터 강제·`cannot_answer`·SSE 순서 테스트가 가짜 모델·가짜 KB로 통과한다.
- [ ] [1차] P07: 가짜 Runtime·가짜 JWKS로 SSE·401·CSV 테스트가 통과하고 `vitest`와 SPA 빌드가 통과한다.
- [ ] [1차] P08: 지표·`check_gold`·채점 파싱·날짜 대조 테스트가 통과하고 `make check-gold`·`make eval-qa`·`make eval-dates`가 가짜로 돈다.
- [ ] [1차] 사람: `tests/live`·컨테이너 스모크·KB 스모크·S0~S9·골든셋 평가 결과가 `docs/worklog.md`에 남아 있다(8절).
- [ ] [2차] Q07: 파서 규칙을 일부러 망가뜨린 PR이 parse-ci에서 실패한다.
- [ ] [2차] Q17: PR 검사(gitleaks·`cdk synth` + cdk-nag·`tests/unit`)가 통과하고 점수 미달 main 실행이 작업 실패로 표시된다.
- [ ] 항상: 테스트에 `.only(`·조건 없는 `.skip(`이 없고, 자동 테스트가 AWS·외부 사이트를 부르지 않는다. 열린 질문(11절)을 정한 결과가 이 문서에 반영돼 있다.
