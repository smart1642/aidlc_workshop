# make 명령 따라하기

> 빌드·검사 명령은 전부 `make`로 부른다. 대상 목록은 `make help`. 정본은 [`agent-docs/design/03-architecture.md`](../../agent-docs/design/03-architecture.md) 7.3절.

## 0. 처음 한 번

1. uv 설치(0.11.32 이상 0.12 미만, `pyproject.toml`이 확인): `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Node 24.22.2(`.nvmrc`, Markdown 검사용): `nvm install && nvm use`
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
| `make synth` | P01 뒤 | 가짜 계정으로 `cdk synth`. 지금은 `infra/cdk/app.py`가 없어 건너뜀 | `synth: 건너뜀 …`(P00) |

- 테스트 하나만: `uv run pytest tests/unit/common/test_ids.py -q`
- 배포 수명 대상(`deploy`·`pause`·`down` …)은 P01부터 생긴다([`docs/overview.md`](../overview.md) "비용").

## 2. 막힐 때

| 증상 | 할 일 |
| --- | --- |
| `uv sync`가 `--locked` 때문에 실패 | `pyproject.toml`을 고친 뒤 `uv lock`을 돌려 `uv.lock`도 커밋 |
| `lint-md: Node/npx 가 없습니다` | 0절 2번(Node 설치) |
| `make test-py39`가 Python 3.9를 못 찾음 | `uv python install 3.9` 뒤 다시 |
| 커버리지 80% 미만 | 테스트를 더한다(기준을 낮추지 않는다, `AGENTS.md` 8절) |
