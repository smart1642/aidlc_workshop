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
| `make test-pg` | `db/migrations/`·`pg_local`을 고친 뒤 | 로컬 PostgreSQL 16 + pgvector에서 마이그레이션 적용 → 롤백 → 재적용, 권한 확인, 커버리지 80% | `Required test coverage of 80.0% reached` |

- 테스트 하나만: `uv run pytest tests/unit/common/test_ids.py -q`
- `make test-pg` 준비(한 번): PostgreSQL 16과 pgvector를 설치하고 슈퍼유저·DB `rqa`를 만든 뒤 `export RQA_TEST_PG_DSN=postgresql://<사용자>:<비밀번호>@localhost:5432/rqa`. 테스트는 localhost만 받고, DB 사용자 5개(`rqa_kb` 등)와 스키마를 만들었다가 지운다(가짜 비밀번호). Docker가 있으면 CI와 같은 이미지(`ci.yml`의 `pg` 잡)를 써도 된다.

## 1.1 배포 수명 대상 (사람만, WSL)

에이전트는 실행하지 않는다. 먼저 `aws sso login`과 `export CDK_CTX="-c account=$ACCOUNT -c allowed_accounts=$ACCOUNT -c env=dev -c phase=1"`(커밋 금지). 대상마다 현재 계정이 `allowed_accounts`에 있는지 먼저 본다. 정본 [`13-infra-security-ops.md`](../../agent-docs/design/13-infra-security-ops.md) 6.2절, 스크립트 `scripts/ops.sh`.

| 명령 | 언제 | 하는 일 | 지우는 것 |
| --- | --- | --- | --- |
| `make deploy` | 쓰는 날 | `build-lambdas` → synth → 스택을 순서대로 배포(`STACKS="RqaData"`로 일부) → `make outputs` | 없음 |
| `make outputs` · `make env` | 배포 뒤 | SSM `/rqa/infra/*` → `cdk-outputs.json` · `.env`(커밋 금지) | 없음 |
| `make pause` | **일과 뒤 기본** | Scheduler 끔 · 웹 Lambda 동시성 0 · 실행 중 SF 중지 | 없음(스택 전부 남김) |
| `make resume` | 다시 쓸 때 | 웹 동시성 복구(`SCHEDULER=on`이면 Scheduler도) | 없음 |
| `make down` | 고장·재설치 | `RqaObservability`·`RqaWeb`·`RqaIngest`·`RqaAgent` 삭제(`FORCE=1`이면 실행 중 SF 중지) | 계산 스택. Security·Network·Data는 남음 |
| `make down-all` | 오래 안 쓸 때 | 반출 → `down` → `RqaData`·`RqaNetwork` 삭제 → `rqa/*` 시크릿 즉시 삭제. `profile=prodlike`면 거부, `SECURITY=1`이면 `RqaSecurity`도. P05 전에는 반출이 없어 `NO_EXPORT=1`이 있어야 돈다 | 데이터까지 전부 |
| `make leftovers` | 삭제 뒤 | `project=rqa` 리소스·`rqa/*` 시크릿·보존 기간 없는 로그 그룹 조회(`FIX=1`이면 정리) | `FIX=1`일 때만 |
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
