# make 명령 따라하기

> 빌드·검사 명령은 전부 `make`로 부른다. 대상 목록은 `make help`. 정본은 [`agent-docs/design/03-architecture.md`](../../agent-docs/design/03-architecture.md) 7.3절.

## 0. 처음 한 번

1. uv 설치(0.11.32 이상 0.12 미만, `pyproject.toml`이 확인): `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Node 24.22.2(`.nvmrc`, Markdown 검사·CDK synth용): `nvm install && nvm use`
3. 의존성 설치: `make sync`
   - 정상 신호: `.venv/`가 생기고 오류 없이 끝남. Python 3.12가 없으면 uv가 받아 온다.

## 1. 자주 쓰는 대상

| 명령 | 언제 | 하는 일 | 정상 신호 |
| --- | --- | --- | --- |
| `make sync` | 처음·`uv.lock`이 바뀐 뒤 | `uv sync --locked --all-groups` | 오류 없음 |
| `make check` | **push 전** | `lint` → `typecheck` → `test` → `contracts` → `synth` → 정책 검사 → Markdown 검사 | 마지막 줄 `check: OK` |
| `make test` | 코드를 고친 뒤 | 단위 테스트(실사이트·실AWS·골든·pg 제외) + 줄 커버리지 80% | `Required test coverage of 80.0% reached` |
| `make test-py39` | `common/`·`glue/`·`kg/`를 고친 뒤 | `rqa_common` 휠을 Python 3.9 venv(`build/py39/`)에 넣고 `py39` 마커 테스트 | `passed`, 실패 0 |
| `make fmt` | lint가 서식 오류를 낼 때 | `ruff format` + `ruff check --fix` | 다시 `make lint`가 통과 |
| `make contracts` | `contracts/`·`rqa_common.schemas`를 고친 뒤 | 스키마·예제·Pydantic 모델 대조 | `passed` |
| `make audit` | 의존성을 바꾼 뒤(네트워크 필요) | `pip-audit` 취약점 + 라이선스·금지 패키지 검사 | `No known vulnerabilities found` · `check_deps: OK` |
| `make build-lambdas` | `ingest/`·`common/`을 고친 뒤(`synth`가 먼저 부름) | Lambda zip 재료를 `build/lambda/collect/`에(소스·`config/`·`contracts/` + arm64 의존성, 네트워크 필요) | `build-lambdas: collect -> build/lambda/collect (… files)` |
| `make synth` | `infra/cdk/`를 고친 뒤 | `build-lambdas` → `infra/cdk`에서 `npm ci` → 가짜 계정 `111111111111`로 `cdk synth`(AWS 호출 없음, cdk-nag 경고만) | `synth: RqaData.template.json` 등 4줄 |
| `make engine-smoke` | `ingest/parse/package*.json`·kordoc 어댑터를 고친 뒤(네트워크 필요) | `ingest/parse`에서 `npm ci`(optional·설치 스크립트 없이) → 이 PC의 Node로 kordoc 엔진을 띄워 합성 PDF 1건 파싱 | `2 passed` |
| `make web` | `web/spa/`·`contracts/sse_events`를 고친 뒤(npm 네트워크 필요) | `web/spa`에서 `npm ci`(설치 스크립트 없이) → 계약 타입이 최신인지 → eslint·prettier → tsc → vitest(줄 80%) → 빌드 + 산출물 검사 | `check-dist ok` |
| `make web-local` | 화면을 손으로 볼 때 | 가짜 로그인·가짜 Runtime 웹 API를 8080에. 다른 창에서 `cd web/spa && cp .env.example .env.local && npm run dev` → `http://localhost:5173` | `Uvicorn running on http://127.0.0.1:8080` |
| `make test-pg` | `db/migrations/`·`pg_local`을 고친 뒤 | 로컬 PostgreSQL 16 + pgvector에서 마이그레이션 적용 → 롤백 → 재적용, 권한 확인, 커버리지 80% | `Required test coverage of 80.0% reached` |

- 테스트 하나만: `uv run pytest tests/unit/common/test_ids.py -q`
- `make test-pg` 준비(한 번): PostgreSQL 16과 pgvector를 설치하고 슈퍼유저·DB `rqa`를 만든 뒤 `export RQA_TEST_PG_DSN=postgresql://<사용자>:<비밀번호>@localhost:5432/rqa`. 테스트는 localhost만 받고, DB 사용자 5개(`rqa_kb` 등)와 스키마를 만들었다가 지운다(가짜 비밀번호). Docker가 있으면 CI와 같은 이미지(`ci.yml`의 `pg` 잡)를 써도 된다.

## 1.0 로컬 파싱 (P04)

```bash
# 파일 하나 → eval/out/parse/parsed/{source}/{doc_id}/{file_sha}/{parser_version}/{blocks,clauses,report}.json
uv run python -m ingest.parse.cli <파일> --source MFDS --doc-id MFDS-GMP-REG --fetched-at 2026-12-01T09:00:00+09:00
# kordoc 없이(PDF는 pdfplumber로, HWP·HWPX는 실패): --no-kordoc
# kordoc을 쓰려면 먼저 make engine-smoke, 그리고
export KORDOC_CLI=$PWD/ingest/parse/node_modules/kordoc/dist/cli.js
# 문서별 표(조항 수·기대 대비·missing·길이 p95·positional 비율)
uv run python eval/parse_report.py --parsed eval/out/parse/parsed --out eval/out/parse_report.csv
```

- 정상 신호: 요약 JSON의 `status`가 `ok` 또는 `review`, 세 파일이 생김. `failed`면 종료 코드 1이고 `clauses.json`이 없다.
- 파일·`--out`은 작업 폴더 안만 받는다. 문서 행은 `config/sources.yaml`에 있으면 읽는다(없으면 출처 기본값).

## 1.0.2 평가 (P08)

| 대상 | 언제 | 하는 일 | 정상 신호 |
| --- | --- | --- | --- |
| `make check-gold GOLD=tests/unit/fixtures/qa_sample.jsonl` | 골든을 고친 뒤 | 정답 인용문이 원문(기본 픽스처, `SOURCE=aurora`면 Aurora)에 있는지 → `eval/out/check_gold_<run_id>.json` | `passed (…)`·`failed (…)` 목록, 탈락률 0.2 이하면 종료 코드 0 |
| `make eval-qa GOLD=… FAKE=1` | 평가 코드를 고친 뒤 | 가짜 에이전트·규칙 채점으로 Q&A 평가(AWS·모델 호출 0) → `eval/out/<run_id>.json` | `r5_strict`·`cite_precision_*`·`refusal_recall`·`false_refusal`·분모 줄 |
| `make eval-qa SPLIT=dev` → `YES=1` | 사람, WSL(H-90) | 실제 에이전트·채점. 먼저 호출 수만 보이고 멈춘다 | 위와 같음 + `judge_errors` 10% 이하 |
| `make eval-rerank GOLD=tests/unit/fixtures/qa_sample.jsonl FAKE=1` | 검색 코드를 고친 뒤(Q11) | 가짜 KB·가짜 리랭커로 리랭크 앞뒤 r@5 비교(`FAIL_EVERY=3`이면 폴백 경로도). 요약 한 줄 + JSON(`OUT=`면 파일, 작업 폴더 안만) | `r@5 before … -> after …` · `rerank_fallback n/m = 비율` |
| `make eval-rerank SPLIT=dev YES=1` | 사람, WSL(H-115) | 실제 KB·도쿄 Rerank(`YES=1` 없으면 호출 전에 멈춤). Runtime에 리랭크 어댑터가 있어야 함 | 위와 같음 + 실측 값을 `docs/worklog.md`에 |
| `make eval-dates CSV=tests/unit/fixtures/results.csv GOLD=tests/unit/fixtures/dates_gold.csv` | 날짜 코드를 고친 뒤 | 결과 CSV와 날짜 골든을 칸별 대조(`RUN=<collect run_id>`면 레지스트리) | `O`·`X`·`-` 행별 표와 `date_acc` |

- 저장까지(`app.eval_run`·S3): `uv run python -m eval.run_qa --split all --save all --yes`. 같은 `run_id`가 있으면 멈춘다.
- 지표만 다시 계산: `uv run python -m eval.run_qa --replay <run_id>`(모델·AWS 호출 0).

## 1.0.1 파싱 컨테이너 (사람만, WSL, H-31)

1. `make build-images` — `docker buildx`로 arm64 이미지 `rqa-parse-lambda:local`(x86 PC는 QEMU, 느림)
   - 정상 신호: 빌드 중 `node --version`이 `v24.22.2`, `kordoc` 엔진이 `4.25.45`를 출력
2. RIE 스모크: `docker run --rm -p 9000:8080 -e RQA_RUNTIME_PROFILE=aws -e RQA_DATA_BUCKET=... -e RQA_REGISTRY_TABLE=... -e AWS_REGION=ap-northeast-2 -v ~/.aws:/root/.aws:ro rqa-parse-lambda:local`(Lambda 기본 이미지에 RIE가 들어 있음) 뒤 다른 창에서 `curl -s localhost:9000/2015-03-31/functions/function/invocations -d @event.json`. `event.json` = `{"item": <매니페스트 항목 1개>, "ingest_run_id": "ingest-YYYY-MM-DD", "group": [<같은 doc_id 항목들>]}`
   - 정상 신호: 요약 JSON(`status`·`clause_count`·`parsed_prefix`), S3 `parsed/…/report.json` 생김. HWPX·PDF 1건씩
3. 결과·빌드 시간·메모리 사용을 `docs/worklog.md`에

## 1.0.3 브라우저 컨테이너 (사람만, WSL, H-129 · H-42)

1. `make build-images` — 셋째 이미지 `rqa-collect-browser:local`(Playwright Chromium arm64 + 한글 폰트)
   - 정상 신호: `fc-cache`가 끝나고 `uv pip install`이 해시 검사를 통과
2. RIE 스모크(이 이미지에는 RIE가 없어 받아서 붙인다): [aws-lambda-rie](https://github.com/aws/aws-lambda-runtime-interface-emulator) arm64 파일을 `~/.aws-lambda-rie/aws-lambda-rie`에 두고 `docker run --rm -p 9000:8080 -v ~/.aws-lambda-rie:/rie --entrypoint /rie/aws-lambda-rie -e RQA_COLLECTOR_CONTACT=<연락처> rqa-collect-browser:local /usr/bin/python3 -m awslambdaric ingest.collect.handlers.browser.handler` 뒤 다른 창에서 `curl -s localhost:9000/2015-03-31/functions/function/invocations -d @item.json`. `item.json` = browser 행 하나의 `{"url", "source", "site_code", "kind": "regulation"}`(+ 문서 행의 `fetch_wait_for`·`fetch_main_link`·`link_pattern`이 있으면 그 값). 값은 `config/targets_public.csv`·`sources.yaml` 그대로
   - 정상 신호: `error`가 `null`, `status` 200, `html_bytes` > 0, 본체 링크 규칙이 있으면 `link`가 채워짐. 화면 글자에 한글이 깨지지 않음(`html_gz`를 풀어 확인)
3. 배포 뒤 browser 행이 든 표본을 한 번 돌려 기관마다 1건씩 `NEW`인지, 빌드 시간·메모리(2GB에서 모자라면 `-c browser_memory_mb=4096`)를 `docs/worklog.md`에(H-131)

## 1.0.4 Harness 수집 보완 (사람만, WSL, H-170 · H-42)

기본은 꺼짐이다. 켜려면 layer와 feature를 둘 다 준다(D-160).

1. `CDK_CTX`에 `-c layers=base,aurora,kb,agent,ingest,web,obs,harness -c features=+harness`를 더해 `make synth` → `make deploy STACKS="RqaAgent RqaIngest"`
   - 정상 신호: `RqaAgent`에 `rqa_collect_harness`·역할 `rqa-collect-runtime`, `rqa-collect` 정의에 `AskHarness` 상태, 수집 Lambda 환경 변수 `RQA_COLLECT_HARNESS=on`
   - 실패하면 오류 메시지를 `docs/worklog.md`에 적고 두 `-c`를 빼고 다시 배포(Harness 없이 1차 동작)
2. 규칙으로 못 받는 행이 든 표본을 한 번 돌려 summary "AI 보완" 절 수치와 받은 문서를 대조(H-172). 한도는 `-c harness_timeout_seconds=`(60~900) · `-c harness_max_iterations=`(1~100)

## 1.1 배포 수명 대상 (사람만, WSL)

에이전트는 실행하지 않는다. 먼저 `aws sso login`과 `export CDK_CTX="-c account=$ACCOUNT -c allowed_accounts=$ACCOUNT -c env=dev -c phase=2"`(커밋 금지. `phase` 기본은 2 — Q01부터, 1차 모양만 배포하려면 `phase=1`). 대상마다 현재 계정이 `allowed_accounts`에 있는지 먼저 본다. 정본 [`13-infra-security-ops.md`](../../agent-docs/design/13-infra-security-ops.md) 6.2절, 스크립트 `scripts/ops.sh`.

| 명령 | 언제 | 하는 일 | 지우는 것 |
| --- | --- | --- | --- |
| `make deploy` | 쓰는 날 | `build-lambdas` → synth → 스택을 순서대로 배포(`STACKS="RqaData"`로 일부) → `make outputs` | 없음 |
| `make outputs` · `make env` | 배포 뒤 | SSM `/rqa/infra/*` → `cdk-outputs.json` · `.env`(커밋 금지) | 없음 |
| `make pause` | **일과 뒤 기본** | Scheduler 끔 · 웹 Lambda 동시성 0 · 실행 중 SF 중지 | 없음(스택 전부 남김) |
| `make resume` | 다시 쓸 때 | 웹 동시성 복구(`SCHEDULER=on`이면 Scheduler도) | 없음 |
| `make down` | 고장·재설치 | `RqaObservability`·`RqaWeb`·`RqaIngest`·`RqaAgent` 삭제(`FORCE=1`이면 실행 중 SF 중지) | 계산 스택. Security·Network·Data는 남음 |
| `make down-all` | 오래 안 쓸 때 | 반출 → `down` → `RqaData`·`RqaNetwork` 삭제 → `rqa/*` 시크릿 즉시 삭제. `profile=prodlike`면 거부, `SECURITY=1`이면 `RqaSecurity`도. 반출을 건너뛰려면 `NO_EXPORT=1`(데이터를 잃는다) | 데이터까지 전부 |
| `make leftovers` | 삭제 뒤 | `project=rqa` 리소스·`rqa/*` 시크릿·보존 기간 없는 로그 그룹 조회(`FIX=1`이면 정리) | `FIX=1`일 때만 |
| `make export` | `down-all` 전(자동으로 돈다)·백업이 필요할 때 | S3 `raw/`·`manifests/`·`parsed/`·`curated/`·`kg/`·`eval/` + 레지스트리 Scan + Aurora `meta`·`kg`·`review`·`app` 행 → `RQA_EXPORT_DIR`(기본 `~/rqa-export/export-YYYYMMDD-HHMMSS/`, 리포 밖만). 건수는 `manifest.json`. 원문이 들어 있으니 커밋·공유 금지 | 없음 |
| `make export-full` | 데이터를 표로 받아 볼 때(Q18) | Aurora 테이블마다 `aurora/<표>.csv`·`.jsonl` + `registry.jsonl` + `manifest.json`을 데이터 버킷 `export/<id>/`에 쓴다(30일 뒤 자동 삭제, D-156). `down-all` 백업이 아니다 | 없음 |
| `make restore` | `down-all` 뒤 다시 배포한 다음 | `RQA_EXPORT_DIR=~/rqa-export/<id> make restore` → 새 버킷·레지스트리·Aurora에 넣고 건수 대조(다르면 실패). 끝나면 KB 수집 1회(`StartIngestionJob`)와 `make user` | 없음 |
| `make user` | 첫 배포·`down-all` 뒤(P06부터) | `RQA_USER_EMAIL`·`RQA_USER_GROUP`(기본 `admin`)로 Cognito 첫 사용자 | 없음 |

## 2. 막힐 때

| 증상 | 할 일 |
| --- | --- |
| `uv sync`가 `--locked` 때문에 실패 | `pyproject.toml`을 고친 뒤 `uv lock`을 돌려 `uv.lock`도 커밋 |
| `lint-md: Node/npx 가 없습니다` | 0절 2번(Node 설치) |
| `make test-py39`가 Python 3.9를 못 찾음 | `uv python install 3.9` 뒤 다시 |
| 커버리지 80% 미만 | 테스트를 더한다(기준을 낮추지 않는다, `AGENTS.md` 8절) |
| `make test-pg`: `RQA_TEST_PG_DSN 필요` | 1절 `make test-pg` 준비 |
| `make synth`: `npm warn EBADENGINE` | Node가 24.22.2가 아님(경고만). `nvm use` |
| 파싱 CLI·핸들러: `kordoc: engine error KordocStartError` | `KORDOC_CLI`가 비었거나 엔진이 없음 → `make engine-smoke` 뒤 1.0절 `export` |
| `test_lock_fingerprint_matches_the_current_semver` 실패 | 파싱 의존 그룹 잠금이나 `rqa_common.dates`가 바뀜 → `ingest/parse/__init__.py`의 `VERSION`을 올리고 실패 메시지의 지문을 `LOCK_FINGERPRINTS`에 더함(D-039) |
