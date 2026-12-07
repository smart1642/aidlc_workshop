# INDEX — 에이전트용 문서·코드 지도

> 지침 [`AGENTS.md`](../AGENTS.md), 상태 [`PROGRESS.md`](PROGRESS.md), 사람용 지도 [`docs/STRUCTURE.md`](../docs/STRUCTURE.md). 형식: `경로 — 역할 (D-ID)`.

## 1. 문서

| 경로 | 역할 |
| --- | --- |
| `CONTRIBUTING.md` | 브랜치·커밋·push·PR·머지·릴리즈·CI 규칙 — **원천** (D-002, D-003, D-005, D-013) |
| `AGENTS.md` · `CLAUDE.md` | 에이전트 지침(작업 흐름 6절·코드 규칙 8절, D-106 · D-107) · import 한 줄 |
| `README.md` | 사람용 시작점: 지금 상태·한눈에·명령·문서 목록 |
| `HANDOFF.md` · `DECISIONS-NEEDED.md` | 사람 확인(`H-nn`, 작업 순) · 사람 결정(`DN-nn`, 지금 DN-73 · DN-74) |
| `docs/overview.md` | 사람용 rqa 요약(무엇을·구성·순서·내가 할 일·운영 비용·규칙). 기준선의 범위·순서·구성·운영 명령이 바뀌면 같은 PR에서 고침 (D-104) |
| `docs/STRUCTURE.md` | 사람용 폴더·문서 지도 |
| `SECURITY.md` · `CHANGELOG.md` | 비밀 노출 대응 (D-010) · Keep a Changelog "미배포" |
| `docs/guide/github-settings.md` · `git-commands.md` · `make.md` | 머지 옵션(2절)·ruleset(3절, 필수 체크)·보안(4절)·확인(5절) · git 명령 · `make` 대상 따라하기 |
| `docs/guide/deploy-check.md` | 사람용 배포 확인 순서표(처음부터 `v0.2.0`): 단계 0~7 · HANDOFF 열린 H 전부 배치(대조 검사 명령 포함) · phase 2 + 기능 7개 끈 채 시작 추천 · 건너뛸 수 있는 기능 표 · 릴리즈 절차. H 행이 바뀌면 같이 고침 (DN-74) |
| `docs/worklog.md` | 작업 로그(D-024): `## YYYY-MM-DD HH:MM · S{n}` + 배경·작업·결과·후속, 덧붙이기만. 형식 검사 `tests/unit/repo/test_worklog.py` |
| `inputs/README.md` | 받은 원본 폴더 안내: 정본 관계·경로 메모(0절)·파일별 상태(1절)·리포 정책과 다른 곳(2절)·바꾼 용어(3절)·읽는 순서(4절) (D-015 · D-016 · D-104) |
| `inputs/design/` | rqa 설계 v10 00~13, 14(3차·실험), `DECISIONS_FOR_DONGRYUL.md`, `_brief.md`, `prompts/` P00~P10 — 받은 원본(고치지 않음), 우선순위 13 → 14 → 판단 0절 → 12 → 03·04·05. 안쪽 `docs/inputs/…` 경로 = `inputs/…` |
| `inputs/{reference,setup,golden/v0.1,aidlc-v1,kickoff}/` | 아키텍처 HTML·비용 · AWS 설정 · 골든셋(`build_golden.py`로 재생성 가능) · v1 입력(참고) · 첫 세션 초안(대체됨) |
| `docs/research/source-expansion.md` · `source-expansion-list.csv` · `source-expansion-probe.csv` | 수집 대상 확대 조사(추가 후보 52건 중요도 A·B·C, 현재 목록 점검, 접속 시험). A 25건은 `config/`에 반영(D-174) |
| `config/` | `targets_public.csv` 291행(D-174) · `s1_sample.csv` 50행 · `targets_notes.md` (설계 13 §3) |
| `agent-docs/PROGRESS.md` · `DECISIONS.md` | 상태 · 결정 기록(D-001~D-018 · D-104 리포 운영, D-019~D-021 설계 방침·스택, D-022~D-103 설계 결정, D-105~D-108 현재 전제, D-109~ 구현 결정 — 주제별·작업별 색인) |
| `agent-docs/design/README.md` · `NN-*.md` | **rqa 설계 기준선**(D-018 · D-019): 받은 묶음을 이 리포 전제로 정리 + GraphRAG·에이전트 전문가 검토 + 재검토·결정 확정. 설계·구현 일의 첫 입력. 문서 목록·위상·읽는 순서는 README |
| `agent-docs/design/00-conventions.md` | 번호·이름·순서·문서 틀 규칙의 정본(D-020): 장부 `D`·`DN`·`H`·`RISK`, 작업 `P·Q·R·X`, 구현 조각 `CL·PI·KG·AG·WB·EV`, 받은 번호 접두, 폐지한 ID 대응 |
| `agent-docs/design/14-delivery-plan.md` · `17-experiments.md` | 작업 카드·의존·작업 시작 문구 · 실험 X01~X44 판단과 3차 순서(D-098) |
| `archive/README.md` · `archive/team-plan-aidlc-v1-kiro.md` | 보관 목록 · 4인·v1·Kiro 안 요약 |
| `archive/agent-docs/DECISIONS.md` | 리포 분리 전 결정 기록 전체(당시 그대로, D-105) |
| `archive/docs/guide/aidlc-setup.md` | AI-DLC 설치·사용 안내(a에서 뺌, D-105. b 리포 `rqa-aidlc`가 사용) |

## 2. 검사·자동화

| 경로 | 역할 |
| --- | --- |
| `scripts/check-policy.sh` | `.env`·비밀 패턴·사내 폴더·Action SHA 고정·워크플로 쓰기 권한(`cd.yml`·`eval.yml` 잡의 `id-token: write`만, `pull_request_target`·`workflow_run` 금지, Q17)·AWS 계정 ID(예시 2개만)·6번 픽스처(`tests/`·`*/tests/`·`contracts/examples/` 50KB, `.pdf`·`.hwp`·`.hwpx`는 `tests/golden/parse/`만, 예외 `FIXTURE_ALLOW`)·7번 CDK 로컬 파일(`cdk.context.json`·`cdk-outputs*.json`·`*.local.json`). `--staged`는 훅용 (D-009, D-017, D-110) |
| `scripts/check_deps.py` | `make audit`의 라이선스·금지 패키지 검사(GPL·AGPL·PyMuPDF 실패, LGPL 허용, 예외 `ALLOW`) (D-109) |
| `scripts/build_lambdas.py` | `make build-lambdas`: `BUNDLES`(`collect` P02 · `manifest` P05 · `compare` Q08) → `build/lambda/{이름}/`에 소스·`config/`·`contracts/` 복사 + 의존성(`aarch64-manylinux_2_28`) · `build/glue/`(`load.py`·`rqa_glue.zip`·`rqa_common` 휠·`glue.json`, P05). `--sources-only`는 테스트·CDK 테스트용 (D-112 · D-115) |
| `scripts/contract_compat.py` | 계약 MINOR 호환 검사(`contracts/history/` 옛 판 대 현재 판, 덧붙이기만) [P02] |
| `scripts/ops.sh` · `scripts/ops/backup.py` | 배포 수명 대상 12개(P05 `export`·`restore`, Q18 `export-full`(CSV·JSONL → S3 `export/`, D-156) 추가, 사람만, 에이전트 실행 금지). 계정 가드(`CDK_CTX`의 `allowed_accounts` 대 `sts`) · 반출·복원(S3 6접두·레지스트리·Aurora `to_jsonb`, 건수 대조) (D-093 · D-110 · D-115) |
| `Makefile` | `help`·`sync`·`lint`·`fmt`·`typecheck`·`test`·`test-py39`·`test-pg`·`contracts`·`build-lambdas`(Lambda zip, synth가 먼저 부름)·`synth`(스택 4개)·`policy`·`lint-md`·`check`·`audit` + 수명 대상 `outputs`·`env`·`deploy`·`pause`·`resume`·`down`·`down-all`·`leftovers`·`user` (D-025, D-109, D-110) |
| `pyproject.toml` · `uv.lock` · `.python-version` | uv 작업 공간 루트(멤버 `common`, `dev` 그룹 핀) · ruff·mypy(`python_version = "3.10"`)·pytest(마커 5개)·coverage(80%)·import-linter 설정 (D-021, D-109) |
| `scripts/check-commit-msg.sh` | Conventional Commits 형식(type 12종), 끝 마침표, 72자 경고. `--text`는 PR 제목 (D-003) |
| `scripts/check-branch.sh` | 브랜치 이름·PR 대상(`main` ← develop·hotfix, `develop` ← 작업·`claude/`·`dependabot/`·main) (D-002) |
| `scripts/lint-md.sh` | `markdownlint-cli2@0.24.2` via npx, 설정 `.markdownlint-cli2.yaml`(`inputs/*/**` 제외) |
| `.githooks/pre-commit` · `commit-msg` | 위 두 스크립트 호출 |
| `.github/workflows/ci.yml` | `policy`(+gitleaks v8.30.1 `go install`, `fetch-depth: 0`)·`pr-rules`·`build-test`(`make sync`·`check`·`audit`, setup-uv v9.0.0·uv 0.11.32)·`py39`(`make test-py39`). PR(develop·main 대상)·develop push·수동 (D-007, D-017, D-025) |
| `.github/workflows/cd.yml` · `eval.yml` | Q17 수동 실행(`workflow_dispatch`·`main`만, 잡 수준 `id-token: write`): 배포(승인 환경 `rqa-deploy`, `ubuntu-24.04-arm`, 계정 검사 → `cdk deploy --all`, OIDC `rqa-cd-github`) · 평가(`eval.ci_env` → `run_qa --target runtime --split all --save all` → `eval.injection --fake` → `eval.gate`, OIDC `rqa-ci-github`). 정적 검사 `tests/unit/repo/test_workflows.py` (D-166~D-168) |
| `.github/workflows/parse-ci.yml` | 잡 `golden`(`make sync`·`make golden`, ci.yml과 같은 Action SHA, `contents: read`). 파서·규칙·계약·골든셋을 바꾸는 PR에서만, 필수 체크 아님 [Q07, D-007 · D-126] |
| `.github/dependabot.yml` · `pull_request_template.md` | github-actions · uv(`/`, `chore(deps)`) (D-008) · PR 칸 |
| `.vscode/extensions.json` | 추천 확장: Claude Code, EditorConfig, markdownlint |
| `.nvmrc` | 24.22.2 (Markdown 검사용, D-011) |
| `.env.example` · `.editorconfig` | 로컬 설정 예(값은 가짜, `.env`는 커밋 금지) · Python 4칸·Makefile 탭 |

## 3. 코드

정본 트리는 `agent-docs/design/03-architecture.md` 3.1절. P00이 바닥을 만들었고 나머지 폴더는 `.gitkeep`만 있다(`[작업]` = 내용을 처음 채우는 작업).

| 경로 | 역할 |
| --- | --- |
| `common/pyproject.toml` · `constraints-glue.txt` | 패키지 `rqa-common`(3.9 이상, 추가 묶음 `yaml`·`aws`·`pg`) · 3.9 핀(`make test-py39`·Glue 공용) |
| `common/rqa_common/envelope.py` | 응답 봉투 `ok`·`err`·`wrap`(요청 ID, 원문 예외는 로그만) (D-026) |
| `common/rqa_common/errors.py` | 오류 코드 8종 예외 · `RETRYABLE` · `from_boto` |
| `common/rqa_common/enums.py` | 계약 값 목록(str Enum) · `values()` |
| `common/rqa_common/ids.py` | ID 정규식·검사·`clause_key`·`clause_ver_id`·`safe_name`·`text_sha`·`file_sha`·날짜 정수 (D-095, 기준 벡터 `contracts/examples/ids.json`) |
| `common/rqa_common/s3keys.py` | S3 키 빌더(받은 03 §1 글자 그대로) |
| `common/rqa_common/schemas.py` | 계약 Pydantic 모델(읽기 관대, D-074) · `CONTRACT_MODELS` · `parse`·`parse_sse_event` |
| `common/rqa_common/config.py` | `settings()`(환경 변수 `RQA_*`, 없으면 `ConfigError`. SSM `/rqa/infra/{키}` = 변수 이름에서 `RQA_`를 뗀 소문자) · `thresholds()` · `bundle_path()` · `bundle_root()` |
| `common/rqa_common/logging.py` | JSON 한 줄 로그·EMF 지표·`log_context`(`query_id`·`trace_id` 전파 자리, D-026)·`mask_url` |
| `common/rqa_common/ports.py` · `adapters/fake.py` | 포트 Protocol 8개(Q14 `Guardrail`·`Memory`, `GuardResult`)·`runtime(profile)`·`register_adapter` · 가짜 어댑터(Q14 `FakeGuardrail`·`FakeMemory`) (D-027) |
| `common/rqa_common/aurora.py` | Data API 래퍼(재개 재시도·`query_paged`·`batch`·`transaction`·`to_sql_params`) |
| `common/rqa_common/dates.py` | 날짜 식별 `identify_dates`(근거 계층 6단계·일반 추출기 `GENERIC_RULES`·API 이름 `API_FIELD_MAP`·승인된 `date_rules`만·안전장치·`check_needed`) · `DateLimits`(`dates.*`)·`split_text`·`check_rules`(로더)·`select`(CSS 부분집합)·`dates_sig` · CLI `explain`(`--preview-draft`) [P03, D-113] |
| `common/rqa_common/collect_result.py` | 결과 CSV 18칸: `rows_for_run`(GSI2 + 판 읽어 `is_current`)·`result_row`·`to_csv`(BOM·CRLF·수식 주입 방어)·`check_rows`(D-094) · CLI `--rows`(픽스처)·`--run`(사람, S2) [P03, D-113] |
| `common/rqa_common/lifecycle.py` | `doc_status` 규칙 함수 하나(판 상태·문서 상태 `withdrawn`, D-099) [P05] |
| `common/rqa_common/models.py` · `codes.py` | 노드별 모델 설정(SSM `/rqa/models/{node}`·허용 목록·`StaticModels`·`default_store`) · 질문 속 조항 번호 `extract_codes` [P06, D-116] |
| `common/rqa_common/adapters/bedrock.py` · `bedrock_kb.py` | `LLM` 포트 = Bedrock Converse(샘플링 값 없음, effort는 `output_config`, 구조 출력은 strict `emit` 도구) · `VectorSearch` 포트 = KB Retrieve(HYBRID, 중립 필터 → KB 필터, `RQA_KB_ID`). 등록 `llm:bedrock`·`vector_search:bedrock_kb` [P06, D-116 · D-117] |
| `common/rqa_common/adapters/pg_local.py` | `pg` 테스트용 `Sql`(psycopg, `:name` → `%(name)s`, `RQA_TEST_PG_DSN`) [P01, D-050] |
| `common/rqa_common/adapters/rerank_bedrock.py` · `codes.py`(Q11 칸) | `Rerank` 포트 = 도쿄 `bedrock-agent-runtime` `rerank`(리전·ARN은 설정, 재시도 0, 읽기 타임아웃 `search.rerank_timeout_s`) · `clause_codes`·`query_codes`·`dotted`·`dup_group` [Q11, D-130 · D-131] |
| `common/rqa_common/adapters/guardrail_bedrock.py` · `memory_agentcore.py` | `Guardrail` 포트 = `bedrock-runtime` `ApplyGuardrail`(G1 INPUT·G2 OUTPUT, 근거·질의·`guard_content` 블록, 응답 → `GuardResult`, ID·버전은 `RQA_GUARDRAIL_*`) · `Memory` 포트 = AgentCore `CreateEvent`·`ListEvents`(질문 + `json` 구조화 값, `RQA_MEMORY_ID`). 등록 `guardrail:bedrock_guardrail`·`memory:agentcore_memory` [Q14, D-142 · D-143] |
| `contracts/*.schema.json` · `tool_outputs/` · `examples/` | 1차 JSON Schema 11개(받은 04, `schema_version` 패턴 `^1\.[0-9]+$`) + P06 `query_plan` · 예제(`{이름}[.{변형}].json`) · `examples/sse/*.txt` SSE 프레임 예제 5종(`ok`·`out_of_scope`·`no_evidence`·`abort`·`error`, `RQA_REGEN_SSE=1`로 재생성) · `examples/history/` 옛 판 · `api/*.schema.json` 2차 웹 API 응답 14개 + `examples/api/`(검사는 `web/api/tests/test_web_contracts.py`) [Q15 · Q19, D-171] (D-026 · D-027 · D-116) |
| `config/thresholds.yaml` | 숫자 기준 시작값(P00: `aurora.resume_retries`, P02: `collect.*`, P03: `dates.*`, P04: `parse.*`·`curated.piece_max_tokens`, P05: `load.*`·`kg.close_ratio_max`·`curated.*`·`ingest.lock_ttl_s`·`kb.smoke_*`, P06: `agent.*`·`search.*`·`tools.*`) |
| `config/models.yaml` · `runtime.aws.yaml` | 모델 ID 정본(P05 `kb_embedding` Titan V2 1024, P06 노드 `query`·`router`·`compose`와 허용 목록 → 배포 때 SSM, D-100 · D-115 · D-116, Q10 `kg_propose`·`kg_verify` D-153) · 프로필 `aws` 어댑터(`llm: bedrock`·`vector_search: bedrock_kb`) |
| `config/clause_rules.yaml` · `contracts/clause_rules.schema.json` | 조항 분할 규칙(방식별 번호 양식·범위 표시·멈춤 제목·`key_stability`) · 스키마 [P04, D-114] |
| `config/sources.yaml` · `contracts/sources.schema.json` | 출처 15개·문서 행(링크 규칙·직접 URL·API 매개변수·`browser`)·`date_rules` 초안(`approved: false`, P03) · 스키마(`additionalProperties: false`) [P02, D-112 · D-113] |
| `config/s1_sample.csv` · `golden_docs.csv` | 표본 50행·골든 문서 행(`eval/` 스크립트가 바이트 그대로 재현) [P02, D-036] |
| `tests/unit/common/` · `contracts/` · `repo/` | `rqa_common` 테스트(py39 마커) · 스키마·예제·모델 대조 · 폴더 골격·입력 CSV 칸·worklog·정책·의존성 검사 |
| `tests/unit/helpers.py` · `conftest.py` | 경로·예제 목록 도우미 · 공용 fixture(설정 캐시 비움) |
| `tests/unit/test_dates.py` · `tests/unit/ingest/test_dates_flow.py` | 날짜 10.7절 묶음(py39 마커) · moto 흐름에서 날짜·`dates_sig` 재계산·결과 CSV [P03] |
| `tests/fixtures/` · `golden/` · `live/` | 직접 쓴 짧은 글(`collect_result/rows.json` 결과 행 5개 [P03], `kg_temporal/` 시점 픽스처 10종 [P05] + 번호 밀림 판 쌍 `shifted.json` [Q08]) · 골든셋 [P08] · 실사이트·실AWS 수동 [P02] |
| `kg/ids.py` · `kg/schema/presence.schema.json` · `kg/tests/` | 그래프 ID·라벨 상수(KG-01, Q10 시점 없는 노드·2차 간선 라벨 덧붙임) · `kg/presence.json` 스키마 · kg 테스트(py39 포함) [P05] (3.9 문법) |
| `kg/kg_schema.yaml` · `reg_vocab.yaml` · `topics.yaml` · `cite_patterns.yaml` · `kg/schema/*.schema.json` · `schema_check.py` | YAML TBox 4종(`enabled`·게이트·`defaults` 탐색 상한, 어휘·주제는 사람 검토 H-154·H-155) · 스키마와 Glue용 검사기 [Q10, D-152] |
| `kg/tbox.py` · `presence.py` · `lint.py` · `cite.py` | 그래프 지도(`load()`·`bundled()`·경로·`check_presence`) · 존재표 TTL 캐시 · `python -m kg.lint` · 인용 패턴 컴파일·찾기·대상 채우기(`{law_source}`·`{law_doc_id}`, D-152) [Q10] |
| `kg/graph_sql.py` | 그래프 SQL 한 곳(`common_where`·`edge_where`·`neighbors_sql`·`path_sql`·`revision_chain_sql`·`find_anchor_sql`·`cap_nodes`), Q13 도구가 씀 [Q10 U1] |
| `kg/gate.py` · `about.py` · `prompts/` | TBox 게이트(`check`: 위반 목록, `warnings`) · `ABOUT` 제안·검증(`AboutJudge`, `plan_work`, 프롬프트 `about_propose@1`·`about_verify@1` + `versions.lock`) [Q10, D-153] |
| `tools/spec.py` · `gateway_tools.json` · `common.py` · `run.py` | 도구 명세(입력 스키마·`drop_unknown`·크기 자르기) · 공용 조각(`ToolDeps`·공통 WHERE·출력 칸) · 한 번 호출 `call_tool`(09 3.5 순서: 모르는 키 버림 → 입력 스키마 → 구현(한도·강제 필터) → 크기 자르기 → 봉투) [P06] |
| `tools/search/impl.py` · `filters.py` · `tools/graph/impl.py` | `search_clauses`·`get_clause` · 강제 필터(D-030) · `revision_chain`(Q10부터 `kg.graph_sql`·깊이는 TBox `defaults`) [P06] |
| `tools/search/versions.py` · `tools/graph/explore.py` · `tools/run.py` `check_limits` | 2차 도구 7종(`get_revision_history`·`compare_versions`·`list_sources` · `describe_graph`·`find_anchor`·`graph_neighbors`·`traverse`) · 한도 검사(Cedar P3·P4와 같은 값) [Q13, D-163] |
| `tools/gateway.py` · `tools/search/handler.py` · `tools/graph/handler.py` · `tools/mcp_server.py` | 도구 Lambda 2개 진입(Gateway 이벤트 → 봉투, 도구 이름·claims 키 TODO H-177) · 로컬 MCP 서버(`--dsn`, 이름·스키마는 Gateway와 같음) [Q13, D-163] |
| `agent/flow.py` · `state.py` · `nodes.py` · `router.py` · `port_model.py` | 흐름 query → 시점 → 라우터 → 근거 → 작성 → 검증 → 최종·`cannot_answer` 사다리 · 요청 상태·예산 · LLM 노드 `query`·`compose` · Strands 라우터(요청마다 새 Agent, 캐시·한도) · `LLM` 포트 위 Strands 모델(D-117) [P06] |
| `agent/graph.py` · `evaluate.py` · `review.py` | Strands Graph 6노드(코드 노드 `CodeNode`, 재조합 고리, 실행 상한) · 평가 노드(유형별 코드 검사·`evaluate@1` 판정·코드 재검색) · `review.item` 등록(`rqa_logwriter`, final 뒤) [Q12, D-133~D-135] |
| `agent/guard.py` · `memory.py` | Guardrails G1(`query` 첫머리)·G2(`verify` 안) 판정·기록 · Memory 판정(`client_id`)·지시어 읽기·`previous_turn`·이어받기·끝 뒤 쓰기 [Q14, D-142 · D-143] |
| `agent/retrieve.py` · `evidence.py` · `verify.py` · `sanitize.py` | 공용 검색 · 근거 고르기·줄이기 · 인용 검증 7단계·`code_checks` · 정규화·근거 블록(임의 접미사)·주입 무력화 [P06] |
| `agent/service.py` · `app.py` · `auth.py` · `events.py` · `query_log.py` | 한 요청(깨우기·흐름·`app.query_log`·로그) · Runtime 진입점(`rqa_qa_runtime`, D-118) · JWT `sub` 한 곳 · SSE 프레임 · 질의 기록(`rqa_logwriter`) [P06] |
| `agent/log_fields.py` | AG-17 `app.query_log` 칸(`tools`·`intent`·`answer_basis`·`tokens`)과 에이전트 EMF(`emit_metrics`, 실패해도 답은 그대로) [Q18, D-155] |
| `agent/cli.py` · `wiring.py` · `fake.py` · `fake_corpus.json` · `tools_local.py` | 로컬 CLI(`ask --fake`·`tool`·`--record`/`--replay`) · 모드별 포트 조립 · 가짜 말뭉치·규칙 LLM · 프로세스 안 도구 [P06] |
| `agent/tools_gateway.py` | Gateway MCP 클라이언트 `GatewayTools`(요청마다 사용자 토큰, `LocalTools`와 같은 얼굴, 전송 실패 UNAVAILABLE·거부 FORBIDDEN). `Wiring.for_token`이 요청마다 만듦 [Q13, D-163 ⑩] |
| `agent/prompts/` · `agent/Dockerfile` | 프롬프트 `query`·`router`·`compose` + `versions.lock`(해시 잠금), Q12 `evaluate` · Runtime 이미지 정의(`uv export --group agent`, Q10부터 `kg/` 포함 D-153, 빌드는 사람 H-81) [P06] |
| `tests/unit/agent/` · `tests/unit/common/test_bedrock_adapters.py` | 흐름·SSE 예제·인용 검증·라우터·노드·부품·진입점·이미지 정의·`pg` 질의 기록(strands 없으면 모으지 않음) · Bedrock 어댑터(가짜 클라이언트, py39) [P06] · Q14 `test_q14_guard_memory.py`(가드 차단·골든 정상 질문 차단 0·대화 이어가기·평가 경로 건너뜀) · `tests/unit/common/test_guard_memory_adapters.py` |
| `ingest/collect/config.py` · `core.py` · `targets.py` | `sources.yaml` 로더·입력 검사 · 판정·해시·reason 상수(순수 함수, CL-04~CL-08) · 입력 행 → 문서 항목(site_code로만 조인, 직접 URL 우선 D-029) [P02] |
| `ingest/collect/robots.py` · `http.py` · `lawapi.py` | robots 판정·캐시 · HTTP 포트(재시도·크기 제한·오류 분류) · 법령 API(`base_url` 없으면 `api_not_configured`, 같은 ID 여러 판은 최신 공포) [P02] |
| `ingest/collect/store.py` · `pipeline.py` | 레지스트리·S3 기록(`raw/`는 판 있는 행만, 격리 `raw/_quarantine/`, `raw_meta`·매니페스트 항목) · 출처별 발견·다운로드 흐름(날짜 단계는 `rqa_common.dates`, P03) [P02] |
| `ingest/collect/handlers/` | Lambda 4개 `targets`·`discover`·`download`·`finalize`(요약 `summary.json`·`.md`, 빠진 행 `missing_result`·`lambda_error`, Q02 `review.jsonl`) + Q01 `reason`(`rqa-collect-reason`) · `deps.py`(환경 변수 → 어댑터) [P02] |
| `ingest/collect/metrics.py` | 수집 출처별 EMF(`finalize`가 부름, 실패는 WARN 로그만) [Q18, D-155] |
| `ingest/collect/reason.py` · `prompts/` | 사유 요약(재료 자르기·인용 대조·숫자 검사·검증 분기·통과율, LLM 포트) · 프롬프트 `reason@1`·`reason_verify@1` + `versions.lock`(sha256) [Q01, D-121] |
| `ingest/collect/guards.py` | Q02 규칙 순수 함수: 급감 · `same_label_policy` · 호스트 연속 실패(`HOST#{host}/STATE`) · 허브 후보 링크·기관 파일 ID · 크기 급감 · 검토 줄. 연결은 `pipeline.py`(`fetch_hub`·`hold_same_label`)·`store.py`(되돌림·`ATT#`) [Q02, D-122] |
| `ingest/collect/browser/` | Q03 브라우저 수집: `render.py`(순수: `render_item`·`pick_link`(main_link → link_pattern → attach_pattern)·`read_version`·`pack_html` gzip+b64·`BrowserPort`) · `chromium.py`(Playwright 어댑터, 허용 도메인 밖 이동 차단·이미지 막음) · `Dockerfile`(Playwright 공식 이미지 digest 고정 + awslambdaric·한글 폰트, 빌드는 사람 H-129). 핸들러 `handlers/browser.py`(`rqa-collect-browser`, 렌더만·기록 없음), 기록은 `pipeline.fetch_browser` [Q03, D-139] |
| `ingest/collect/harness.py` · `prompts/harness.md` | Q05 AI 보완: 보완 대상 판정(`wants_assist`, 규칙 실패 6종)·Harness 요청 글·답 JSON 검사(`parse_answer`, http(s)·길이 상한)·지시문 `harness@1`. 연결은 `pipeline.py`(`assist_request` → 두 번째 다운로드)·SF `NeedsAssist`·`AskHarness` [Q05, D-160] |
| `ingest/collect/conditional.py` · `renorm.py` · `due.py` · `mapresult.py` | Q04: 조건부 요청 검증자(304 → `not_modified`) · `hash_norm_version` 재정규화(`renorm_hash` 캐시) · `cycle`·`per_run_max` 거름(`not_due`·`deferred`) · `Download` Distributed Map `ResultWriter` 읽기(finalize `map_result`). Scheduler 넘김은 `handlers/targets.py`, Scheduler·역할은 `infra/cdk/rqa_cdk/constructs/sfn_collect.py` `CollectSchedule` [Q04, D-157 · D-158] |
| `ingest/collect/cli.py` · `manual_put.py` | 사람용: `plan`(`--no-ingest`)·`start`(계정 가드·작업 폴더 검사) · 손으로 받은 파일 넣기(`staging/crawl/run_id=…/manual/`) [P02] |
| `ingest/sfn/collect.asl.json` | `rqa-collect` ASL(Targets → 출처 Map → Download Map(`map_concurrency`) → Finalize → `rqa-ingest` 시작(`--no-ingest`면 건너뜀)) [P02] |
| `ingest/parse/adapters/` · `blocks.py` | 어댑터 4개 `kordoc`(SDK + CLI 엔진, `KORDOC_*`)·`pdfplumber`·`html`·`api_xml`(요소 이름 TODO(H-29) · H-68) → 공통 블록(`BlockList`, blocks 스키마) [P04, D-114] |
| `ingest/parse/rules.py` · `headers.py` | `config/clause_rules.yaml` 로더(방식·번호 양식·순서 글자) · 반복 머리말·꼬리말 표시와 번호 표시 채우기 [P04] |
| `ingest/parse/split/` | 분할 4방식 `law_kr`·`law_cfr`·`numbered`·`whole` + `common.py`(Draft·`finish`·제목 떼기) · `keys.py`(`clause_key` 정규화·부칙 짝) [P04] · `outline`(`numbered.py`)·`parts_only`·`table_rows`·`webpage`, `pick_method` [Q06, D-124] |
| `ingest/parse/adapters/textract.py` · `tables.py` · `textfix.py` | Textract 출력 → 블록(`scan_pdf`·`merge_output`·`rqa-ocr-1`) · 표 → 행(머리행·쪽 넘김·기호) · 작은 규칙·하이픈·외국어 블록·신구조문 대비표 [Q06, D-124] |
| `ingest/parse/quality.py` · `version.py` | 검사·`report.json`(조항 수·번호·누락·표·길이, `parse.*`) · `parser_version`(규칙 해시 h8 + 잠금 지문 `LOCK_FINGERPRINTS`) [P04] |
| `ingest/parse/pipeline.py` · `cli.py` · `handler.py` | 한 문서 흐름(판 확정 → clauses.json) · 로컬 CLI(작업 폴더 안 경로만, 기본 출력 `eval/out/parse`) · `rqa-parse-lambda`(건너뛰기·불변 기록·`.rN`·검토 줄) [P04] |
| `ingest/parse/Dockerfile` · `package.json` · `package-lock.json` · `/.dockerignore` | 파싱 이미지 정의(베이스 3개 digest, `uv export --group parse`, Node 24.22.2 + kordoc 4.25.45) · 빌드 문맥 허용 목록. 빌드·RIE는 사람(H-31) [P04] |
| `tests/unit/parse/` | 어댑터·규칙·분할(`snapshots/clause_keys/`, `RQA_UPDATE_SNAPSHOTS=1`)·품질·버전 재현성·파이프라인·핸들러(moto)·이미지 정의·엔진 스모크(`KORDOC_CLI` 있을 때) [P04] |
| `eval/parse_report.py` · `docs/licenses.md` | 로컬 파싱 결과 → 문서별 표 · 의존성 라이선스 표 [P04] |
| `ingest/manifest/handler.py` | `rqa-manifest-lambda`(`ValidateManifest`: 스키마·`kind`·`action` 거름·`doc_id` 묶음·잠금 시각) [P05] |
| `ingest/compare/handler.py` · `pairing.py` · `classify.py` · `prompts/` | Map B `rqa-compare-lambda`(문서 하나 → `staging/change/` + `change_low_conf` 검토 줄) · 짝 찾기(번호 → Jaccard → 애매한 것) · 모델 짝 고르기·분류(`pair@1`·`classify@1`, `versions.lock`) [Q08, D-127] · 테스트 `tests/unit/ingest/test_compare.py` |
| `ingest/guard/handler.py` | Guardrails G3 `rqa-guard-lambda`(문서 하나: 신뢰 등급별 묶음 → `ApplyGuardrail` → `staging/review/…/{doc_id}.guard.jsonl` `guardrails` 줄) [Q09, D-150] |
| `ingest/sfn/ingest.asl.json` | `rqa-ingest` ASL(계정 검사 → 잠금 → MapA(문서 직렬) → MapB(문서마다 비교) → `GuardMap`(Q09) → Glue `KgPropose`(Q10, 실패해도 계속) → `AboxLoad` → `CuratedBuild`(`.sync`) → KB 수집 1회·대기 → 표시·잠금 해제·`RUN` 기록, 실패 경로) [P05, D-115 · Q08, D-129] · `DocQueue` OCR 분기(`StartOcr`~`OcrDone`, 스로틀 재시도) [Q06, D-125] · `MarkInvalid`·`GuardMap`·`IsHeld`(`LOAD_HELD`, `rqa-ops`)·`HasNotice`→`MarkNotified`→`PublishRevision` [Q09, D-148~D-150] |
| `glue/windows.py` · `model.py` · `invariants.py` | 판·조항 유효 구간 · 문서 적재 계획(`Plan`) · 구간·사슬·집합 불변식 [P05] (3.9 문법) |
| `glue/clause_rows.py` · `abox_load.py` · `curated_build.py` · `doc_load.py` · `load.py` | `meta.clause` 행·지문 · 노드·간선 빌더·최소 검사·닫기 SQL · curated 조각·머리말·사이드카 · 문서 하나 쓰기(가드·검토 줄) · Glue 진입점(1~8단계·`--dry_run`·레지스트리 확정) [P05, D-115] · `baseline` 판 싣기·`rules_reviewed`·`codes`·사이드카 `codes`·`dup_group` [D-136] |
| `glue/gates.py` · `invalidate.py` · `notice.py` | 건수 게이트·그래프 줄어듦 가드(`ShrinkRule`·`kb_gate`·`graph_gate`, `summary.json` `gate`) · 무효화(`from_items`·`bridge_pairs`·`mark`) · 개정 알림 본문(`build`·`cut`) [Q09, D-148~D-150] (3.9 문법) |
| `glue/graph_rules.py` · `references.py` · `about_load.py` · `kg_load.py` · `kg_propose.py` | 규칙 간선 `ISSUED_BY`·판 → 판 `SUPERSEDES`·`REPLACES`·어긋남 검사 · `REFERENCES`(인용 → 조항 또는 `ExternalRef`) · 판정 → `ABOUT`(승계 `carry:`) · abox-load의 Q10 몫(행·게이트·검토·`presence.json`·어휘 대기열·반출) · `--stage propose`(`kg.judgement` upsert, S3 사본) [Q10, D-151~D-153] (3.9 문법) |
| `eval/notice_format.py` | EV-14 알림 메일 형식 검사(`python -m eval.notice_format <notice.json>`) [Q09, D-150] |
| `glue/textsim.py` · `change_load.py` | NFKC·공백 제거 글자 3-gram Jaccard · Map B 파일 검사·`meta.clause_change` upsert·판 판정·짝 링크(저장된 행 포함) [Q08, D-127 · D-128] (3.9 문법) |
| `tests/unit/glue/` | 구간·빌더·curated·불변식·진입점(가짜 저장소, `memsql.py`) + `pg` 마커 문서 쓰기·적재 끝까지 [P05] · GR-03·Map B 행·분리 = `rqa-load` 지문 대조 [Q08] · Q10 규칙 간선·인용·`ABOUT`·게이트(시점 픽스처 전부 0건)·`pg` 적재 SQL [Q10] |
| `web/api/rqa_web/main.py` · `deps.py` · `errors.py` · `schemas.py` | FastAPI 앱(`/api` 접두, 가짜 모드에서만 `/api/dev/token`, uvicorn `rqa_web.main:app`) · 환경 변수 → 어댑터(가짜·AWS)·`web.*` 시작값 · 웹 오류 → 8종(05 7.3) · 요청 모델 [P07, D-119] |
| `web/api/rqa_web/auth.py` | `X-Auth-Token` JWT 검증(JWKS 캐시·`token_use`·`client_id`) · `require_role()`(`rqa_role` → `cognito:groups`) · 로컬 가짜 JWKS — 사용자 식별·권한 한 곳 [P07] |
| `web/api/rqa_web/routers/` · `services/` | `auth`(`/auth/me`)·`chat`(`/chat`·`/stop`)·`clauses`·`collect`(결과 CSV) · `runtime`(세션 헤더 해시·httpx 스트림·가짜 재생, 중단 경로 TODO(H-85))·`sse`(ping·제한 시간·오류)·`registry`(수집 기준일 캐시·CSV)·`aurora`(`?ver=` 조회·가짜 행) [P07] |
| `web/api/rqa_web/paging.py` · `routers/` 2차 · `services/` 2차 | 목록 `limit`·`cursor` · `documents`(`/documents`·`/clauses?key=&as_of=`·`/clauses/diff`, 단어 DIFF)·`reviews`(`/reviews`·결정 INSERT)·`revisions`·`eval_repo`(`/eval/*`)·`admin`(`/admin/models`·`/admin/sources`, 보기만)·`registry.result_rows`(`/collect/results`)·`values`(jsonb) [Q15, D-169] · `date_rules`(`/admin/sources/date-rules`·결정·패치 글) [Q19, D-172] |
| `web/api/rqa_web/services/quota.py` | 하루 요청 한도(`sub`·서울 자정, `app.query_log` 건수, 넘으면 429 · 셀 수 없으면 503, 색인 마이그레이션 0120) [Q18, D-154] |
| `web/api/tests/` · `web/api/Dockerfile` · `pyproject.toml` | 웹 API 테스트(`web_helpers.py`, 가짜 Runtime·JWKS·DynamoDB) · LWA 이미지(번들 `/opt/rqa`, 빌드는 사람 H-86) · 멤버 `rqa-web-api`(그룹 `web`) [P07] |
| `web/spa/src/api/` · `auth/` · `chat/` | fetch 래퍼(토큰·본문 해시·401 재시도·`X-Query-Id`)·SSE 파서(`stream_closed`)·경로 · Amplify(sessionStorage)·개발 서버 전용 가짜 토큰·`AuthProvider`(RequireAuth·RequireRole) · 채팅 상태(`useChat`) [P07] |
| `web/spa/src/components/` · `pages/` · `constants.ts` · `messages.ts` | 단계·답(`[n]` 버튼, HTML·링크·이미지 끔)·인용 카드·원문 패널(표만 DOMPurify → React)·찾을 수 없음·칩·확신도·고정 문구 · 채팅·결과 CSV 화면 · 문턱 0.8/0.5 · 화면 문구 [P07] |
| `web/spa/src/pages/` 2차 · `components/ListParts.tsx` | 화면 `CollectResults`·`Documents`·`Diff`·`Reviews`(키보드·매니페스트 초안)·`Revisions`·`Eval`·`Admin` [Q15] · `DateRules`(패치 복사·`.patch`) [Q19] · 목록 부품(상태·쪽 넘김·내려받기). 경로·역할은 `messages.ts` `SCREENS` (D-169) |
| `web/spa/src/types/` · `scripts/` · `tests/` · `config.example.json` | 계약 → TS 타입(`npm run types`) · `gen-types.mjs`·`check-dist.mjs`(산출물 검사) · vitest(SSE 픽스처·401·카드·주입·axe) · `/config.json` 가짜 예시 [P07] |
| `infra/cdk/README.md` | 사람용: 배포 순서 3줄·S0 확인 명령·SSM 키·`AuroraDdl` 주의·`pause`/`down`/`down-all` 차이 |
| `infra/cdk/app.py` · `cdk.json` · `package.json` | 앱 진입(Ctx → 계정 검사 → 스택 3개(+`ingest` 켜면 `RqaIngest`, `agent` 켜면 `RqaAgent`, `web` 켜면 `RqaWeb`) → 태그 → cdk-nag) · 기본 context(계정 값 없음) · CDK CLI 핀 [P01, D-110] |
| `infra/cdk/rqa_cdk/config.py` · `naming.py` · `tags.py` · `nag.py` | `Ctx`(context 검증·phase 프리셋·layers/features·계정 가드, 리전 문자열은 여기만) · 이름 규칙 · 태그 `project`·`env`·`layer` · cdk-nag 경고만 래퍼·`acknowledge` |
| `infra/cdk/rqa_cdk/stacks/` · `constructs/` | `security`·`network`·`data`(P05: KB + SSM `kb_id`·`kb_data_source_id`)·`ingest`(P02: Lambda 4개·`rqa-collect`·SSM `collect_sfn_arn` / P05: Glue 자산·`rqa-load`·manifest·파싱 이미지 Lambda·`rqa-ingest`·SSM `ingest_sfn_arn`, 번들 없으면 synth 실패) · `roles.py`(IAM 역할 한 곳, P05 5개 추가)·`aurora_ddl.py`·`kb.py`·`sfn_collect.py`·`sfn_ingest.py`(ASL 치환) · `rqa_cdk/models.py`(`config/models.yaml` 읽기, P06 `runtime_model_ids`·`invoke_arns`). P06: `data` Cognito(`rqa-users`·그룹·`rqa-spa`·도메인·SSM cognito 키) · `agent`(`RqaAgent`: Runtime `rqa_qa_runtime`·JWT 인바운드·SSM `/rqa/models/*`·`runtime_arn`) · `roles.py` `rqa-qa-runtime`. P07: `web`(`RqaWeb`: SPA 버킷·`rqa-web-api` Function URL·CloudFront·`BucketDeployment` 2개·SSM `web_url`) · `cognito_callback.py`(+ 핸들러 `rqa_cdk/webcfg/`) · `roles.py` `rqa-web-api`·`rqa-webcfg-lambda`. Q14: `guard_memory.py`(`rqa-input-guard`·`rqa-output-guard` + 버전·Memory `rqa_qa_memory`·권한, D-144). Q09: `ingest_guard.py`(`RqaAgent` `rqa-ingest-guard`) · `ingest` `rqa-guard-lambda`·`rqa-revision` · `roles.add_guard_permissions` · `sfn_ingest.definition(notice=)` [D-150]. Q10: Glue `rqa-glue-kg-propose`(`--doc_ids` 기본 빈 값)·`rqa-glue` 모델 권한(`add_glue_model_permissions`)·SF 치환 `KgProposeJobName`. Q05: `constructs/harness.py`(Harness `rqa_collect_harness`, 지시문 잠금 검사) · `agent`에 `harness_arn` → `ingest` props · `roles.py` `rqa-collect-runtime`·SF 역할 InvokeHarness · `models.py` `harness_model` / Q17: `security` 기능 `oidc_ci`(GitHub OIDC 공급자·`roles.ci_github_role`·`cd_github_role`), `data` `rqa-ci-m2m`·`rqa/ci-cognito`, `agent` 허용 클라이언트(M2M, Memory는 SPA만)·`/rqa/infra/rerank_*`, `models.eval_model_ids` (D-168) |
| `infra/cdk/rqa_cdk/stacks/observability.py` | `RqaObservability`(7번째, `obs` 층): SNS `rqa-ops`(TLS, `alarm_email`이 있을 때만 구독) · `alarm_specs` 알람 4개(값은 `thresholds.yaml` `ops.alarm`) · 대시보드 `rqa-ops`(수집 `source`·에이전트 `service=agent` 지표) [Q18, D-154] |
| `infra/cdk/rqa_cdk/ddl/` | `AuroraDdl` 핸들러(깨우기 5회·사용자 5개·적용) · `migrate.py`(파일 검사·장부 `meta.schema_migration`·적용·롤백) |
| `infra/cdk/rqa_cdk/cedar.py` · `pretoken/handler.py` · `constructs/pretoken.py` | Cedar P1~P5 문장(도구 10종 action, `tests/test_cedar.py`가 cedarpy로 허용·거부·스키마 검증) · Pre-token Lambda(`rqa_role` claim, feature `pretoken_lambda`) [Q13, D-163 ⑧ ⑨] |
| `infra/cdk/tests/` | 불변식(네트워크·암호화·removal·SSM 키)·IAM 와일드카드·계정 가드·태그·nag·12자리 계정 값 검사·핸들러/실행기(가짜 Data API, `cdk_fakes.py`) |
| `db/migrations/` | `20261206_{0001~0006,0009}_*.sql` + 짝 `_rollback.sql`(받은 03 §3·§4 그대로) [P01] · `0050_clause_codes`(`meta.clause.codes` + GIN) [Q11, D-130] · `0060_logwriter_review`(`rqa_logwriter` `review.item` INSERT) [Q12, D-135] · `0170_pattern_decision`(`app.pattern_decision` + `rqa_app` INSERT) [Q19, D-172] |
| `tests/unit/db/` · `tests/pg.coveragerc` | 파일 짝·번호·받은 DDL 칼럼 대조·GRANT 규칙 · `pg` 마커 적용→롤백→재적용 · pg 잡 커버리지 설정 |
| `eval/sample_s1.py` · `golden_docs.py` | 표본 50행·골든 문서 행 재현(시드 고정, `config/`와 바이트 일치) [P02, D-036] |
| `tests/unit/ingest/` · `eval/` | 수집 테스트(가짜 전송 `fakes.py`·가짜 출처 `fake_cfg.py`·흐름 `flow.py`, 소켓 차단, 3.12 미만 건너뜀) · 재현 테스트 [P02] |
| `tests/unit/ingest/test_browser.py` · `test_q03_flow.py` · `test_browser_image.py` · `fake_browser.py` | Q03: 가짜 포트·가짜 playwright api로 렌더·어댑터 · moto 흐름(SF 분기 흉내) · Dockerfile 정적 검사(digest·핀·폰트) [Q03] |
| `tests/live/test_collect_live.py` | 실사이트 수동 확인(`RQA_LIVE=1`, `live` 마커, 자동 실행 안 함) [P02] |
| `tests/live/probe_candidates.py` · `candidates.csv` · `kr_check.py` | 수집 후보 출처 접속 시험(수동, `RQA_LIVE=1`, robots는 수집기 모듈) · 국내 사이트 점검 단일 파일(표준 라이브러리, 사람 PC에서) |
| `eval/kb_smoke.py` · `smoke_queries.yaml` | KB 스모크 6검사(사람이 실행, H-32) · 기관별 표본 질의 [P05, D-115] |
| `tests/golden/` | 골든셋: `schema/{qa,dates,parse}.schema.json` · `qa/qa_gold.jsonl`·`dates/dates_gold.csv`(v0.1 변환, 전부 `draft`, H-36·H-94) · `*/template.*` 빈 틀 · `parse/{dev,holdout}/`(합성 사례 7건 `source.*`·`case.yaml`·`expected.yaml` draft, `test_parse_golden.py` = `make golden`, Q07 · D-126) · `check_gold.py`(→ `eval.check_gold`) [P08, D-068~D-070] |
| `eval/golden.py` · `convert_v01.py` · `sources.py` · `check_gold.py` | 골든 로더·형식 검사·`golden_sha`·경로 검사 · v0.1 → 리포 형식 · 원문 읽기(픽스처·Aurora·`parsed/`) · 정답 인용 검사(EV-01) [P08] |
| `eval/run_qa.py` · `metrics.py` · `judge.py` · `prompts/` · `store.py` · `runinfo.py` | Q&A 실행기(포트 `QaAgent`, 계획 캐시, `--replay`, 호출 수 확인) · 지표 순수 함수 · LLM 채점(`grader@1`, `versions.lock`) · 결과 저장(파일·Aurora·S3·기준선) · `run_id`·출력 폴더(EV-02~EV-05) [P08, D-120] · 라우터 재현율 `router_recall`·`router_ok` [Q12, D-135] · r@10·MRR@10·후보 재현율·조항 키 정확도·`counts`, 실행이 상위 10·후보·도구 기록 저장 [Q16, D-145] |
| `eval/run_dates.py` · `parse_gold.py` · `invariants.py` · `ablation.py` | 날짜 대조 행별 표(EV-06) · 파싱 대조 함수 · 적재 불변식(EV-08) · SEMANTIC 대 HYBRID(GR-17) [P08] |
| `eval/rerank_compare.py` | 리랭크 앞뒤 r@5·후보 재현율·`rerank_fallback` 비율(`make eval-rerank`, 가짜 `OverlapRerank`·`--aws --yes`) [Q11, D-132] |
| `eval/gate.py` · `runtime_target.py` · `ci_env.py` | Q17 평가 게이트(`eval.gate.*`, 기준선 `qa_all.json`, 종료 0·1·2) · `--target runtime`(M2M 토큰 캐시·Runtime SSE, 검색 패스·채점은 이 프로세스) · 평가 잡 환경(SSM `/rqa/infra/*`·시크릿 ARN, Actions 마스킹) (D-166 · D-167) |
| `eval/kg_sample.py` | `REFERENCES`·`ABOUT` 표본(층별·seed `run_id`, `--more`)과 08 13.2 순차 판정(사람 실행 H-153) [Q10, D-153] |
| `eval/parse_ci.py` | 파싱 골든 실행기(사례 실행 → `parse_gold` 대조 + 빈 조항·표 모양·스캔 쪽, `python -m eval.parse_ci`) [Q07, D-126] |
| `eval/report.py` · `stats.py` | 지표 전부 보고서(전체·언어별·유형별·언어 4칸·Wilson·에이전트 로그·그래프·`gate_keys`, `make eval-report`) · Wilson 구간·정확 McNemar 두 실행 비교(`python -m eval.stats`) [Q16, D-145 · D-146] |
| `eval/promptfoo-injection.yaml` · `injection.py` · `promptfoo_provider.py` · `promptfoo_assert.py` | promptfoo 인젝션 세트 25개 · 세트 검증·가짜 조항 공급자·검사 9종·러너(`make eval-injection`) · promptfoo가 부르는 래퍼 [Q16, D-147] |
| `tests/unit/eval/` · `tests/unit/fixtures/{eval_source/,qa_sample.jsonl,results.csv,dates_gold.csv}` | 평가 테스트(손 계산 지표·메타 테스트 가짜 에이전트 4종·저장 값 일치) · 가짜 원문·골든·결과 픽스처 [P08] |
| `local/` | 로컬 구성 [R17] |

AI-DLC 런타임(`.claude/`·`aidlc/`)은 이 리포(a)에 없다(D-105). 비공개 리포 `rqa-aidlc`(b)와 git 태그 `design-baseline-v1`에 있다.
