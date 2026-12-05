# 02 저장소와 규칙

> 목적: 코드가 어디에, 어떤 이름·버전·도구로 들어가는지 정한다. 공통 패키지 `rqa_common`의 모듈 책임과 함수 시그니처, 오류 코드, 로그 필드, 저장소 루트 `CLAUDE.md` 초안을 둔다.

| 이 문서로 정하는 것 | 정하지 않는 것 |
|---|---|
| 정본 폴더 트리와 폴더별 내용·1차/2차, 이름 규칙(리소스·태그·SSM·시크릿·환경 변수), 설정값 주입 방식, Python 버전·패키지 관리·lint·테스트 폴더, `rqa_common` 모듈별 책임·시그니처, 오류 코드 표, 로그 필드, `CLAUDE.md` 초안 | 기능 로직(→ 06~11), 데이터·계약(→ 03·04), CDK 리소스(→ 05), CI 워크플로 본문(→ 11) |

관련 결정: 운영-R4·R5·R6·R9·R12·R16·R17·R18 · 검색-R7 · 에이전트-R1·R2·R18 · 운영-R11

표기: `[1차]` · `[2차]` · 3차는 이름만 · `(제안)` · `(확인 필요)`.

---

## 1. 저장소 트리 (정본, 운영-R17)

원문 트리 그대로이고 폴더 이름을 바꾸지 않는다. 설계 문서는 `docs/inputs/design/`에 둔다(prompts README 규칙).

```
rqa/
├─ common/                 # 패키지 rqa_common (3절)                                  [1차]
│  ├─ pyproject.toml
│  └─ rqa_common/ envelope · errors · aurora · models · logging · codes
│                 + ports.py · adapters/ (bedrock · bedrock_kb · s3 · dynamodb …)
│                 + ids · s3keys · enums · schemas · config (제안) · dates · collect_result (06)
├─ kg/                     # kg_schema.yaml · reg_vocab.yaml · topics.yaml · cite_patterns.yaml
│                          # + tbox.py · graph_sql.py · presence.json(적재가 만듦) · tests/   [1차 최소 / 2차 채움]
├─ tools/
│  ├─ search/              # impl.py + handler.py(Lambda) + mcp.py(FastMCP)               [1차 impl.py / 2차 handler·mcp]
│  ├─ graph/               # 같은 구조                                                   [1차 revision_chain만 / 2차]
│  └─ gateway_tools.json   # 도구 스키마·설명문 정본                                     [1차 3종 / 2차 10종]
├─ agent/                  # Strands: graph.py · nodes/ · prompts/                        [1차 에이전트 1개 / 2차 Graph 6노드]
├─ ingest/
│  ├─ collect/             # 수집 Lambda 4개 + manual_put.py                              [1차]
│  ├─ manifest/            # 매니페스트 검사 Lambda                                      [1차]
│  ├─ parse/               # 파싱 컨테이너(Dockerfile: Python + Node 20 + kordoc)          [1차]
│  ├─ compare/             # Map B                                                       [2차]
│  └─ sfn/                 # 상태 머신 정의(ASL JSON 또는 CDK 코드가 읽는 파일) (제안)    [1차]
├─ glue/                   # load.py(1차 진입점) · abox_load.py · curated_build.py · kg_propose.py(2차)   [1차]
├─ web/
│  ├─ api/                 # FastAPI(prefix /api), Dockerfile(LWA)                         [1차]
│  └─ spa/                 # Vite + React + TypeScript                                    [1차 채팅·CSV / 2차 화면 6개]
├─ contracts/              # *.schema.json · tool_outputs/*.schema.json · examples/        [1차]
├─ config/                 # sources.yaml · clause_rules.yaml · models.yaml · s1_sample.csv
│                          # · runtime.{local,hybrid-kb,aws}.yaml                          [1차 aws / 이후 local·hybrid-kb]
├─ infra/cdk/              # 05 문서                                                      [1차]
├─ db/migrations/          # {YYYYMMDD}_{NNNN}_{이름}.sql + _rollback.sql                 [1차]
├─ tests/
│  ├─ unit/                # AWS 없이(가짜 어댑터·moto). PR CI                           [1차]
│  ├─ golden/              # parse/ · qa/ · dates/ (정답 + check_gold.py)                 [1차 qa·dates / 2차 parse CI]
│  └─ live/                # 실사이트·실AWS, 수동만                                        [1차]
├─ eval/                   # 골든셋 실행기 · sample_s1.py · promptfoo-injection.yaml(2차)  [1차]
├─ local/                  # llm-proxy · pipeline(로컬 SF 대체)                            3차(이후)
├─ docs/
│  ├─ design/              # 이 설계 문서 묶음(00~11, prompts/, aidlc/)
│  └─ worklog.md           # 배경·작업·결과(수치)·후속 4칸, 덧붙이기만                     [1차]
├─ aidlc-docs/             # AI-DLC 산출물(현장)                                          현장
├─ .github/workflows/      # pr.yml(lint·test·contracts)[1차] · parse-ci·deploy·eval [2차]
├─ Makefile · pyproject.toml(작업 공간 루트) · uv.lock
└─ compose.yaml · compose.gpu.yaml(이후) · CLAUDE.md · .claude/ · .mcp.json
```

폴더 규칙:
- 공통 코드는 `common/rqa_common` 하나. Lambda·Runtime·Glue마다 사본을 만들지 않는다(검색-R7). 이미지·zip은 빌드 때 휠로 넣는다.
- `kg/`도 빌드 때 복사(CDK 자산).
- 도구 함수 하나 = 진입점 둘(`handler.py` Lambda, `mcp.py` FastMCP). 1차는 Runtime이 `impl.py`를 직접 import한다.
- 비공개 데이터(참조 목록 CSV)·기존 시스템 코드는 저장소에 넣지 않는다. `.gitignore`에 패턴을 둔다.

---

## 2. 이름·설정 규칙

### 2.1 리소스 이름

| 대상 | 규칙 | 예 |
|---|---|---|
| AWS 리소스 | 접두사 `rqa-`, 소문자·하이픈 | `rqa-registry`, `rqa-parse-lambda` |
| 전역 유일 이름(S3) | `rqa-{용도}-{account}` | `rqa-data-{account}`, `rqa-web-{account}` |
| CDK 스택 | `Rqa{이름}` | `RqaData` |
| IAM 역할 | 05 문서 5절 이름 그대로 | `rqa-tool-lambda` |
| 시크릿 | `rqa/{이름}` | `rqa/aurora-etl` |
| SSM | `/rqa/{영역}/{키}` | `/rqa/models/compose`, `/rqa/infra/data_bucket`(제안) |
| 로그 그룹 | 서비스 기본 경로(`/aws/lambda/rqa-*`, `/aws-glue/*`) | |
| CloudWatch 지표 네임스페이스 | `RQA` (제안) | |
| DB 사용자 | `rqa_{역할}` (03 문서 4절) | `rqa_readonly` |
| 환경 변수 | `RQA_` + 대문자 | `RQA_DATA_BUCKET` |

### 2.2 태그 (모든 리소스, CDK `Tags.of(app)`)

| 키 | 값 |
|---|---|
| `project` | `rqa` (권한 경계·비용 할당·정리 확인의 기준) |
| `layer` | `web`·`agent`·`data`·`ingest`·`parse`·`collect`·`eval`·`common` (원문 값) |
| `env` | `dev` 등 (제안) |

### 2.3 설정값 주입 (하드코딩 금지, 운영-R18)

| 값 | 어디서 | 코드에서 읽는 법 |
|---|---|---|
| 계정·리전·환경·켤 기능 | CDK context(05 문서 2절) | CDK만 |
| 리소스 이름·ARN(버킷·테이블·클러스터·시크릿·KB·Runtime) | CDK가 Lambda·Runtime·Glue 환경 변수(Glue는 작업 인자)로 주입 | `rqa_common.config.settings()` |
| 모델 ID | SSM `/rqa/models/{node}` (기본값 `config/models.yaml`) | `rqa_common.models.get_model(node)` |
| 수집 대상·날짜 패턴·파싱 규칙 | `config/sources.yaml`·`clause_rules.yaml`(Git, 배포 번들) | 각 모듈 로더 |
| 비밀값(법령 API 키·DB 비밀번호·M2M 시크릿) | Secrets Manager | `boto3`로 실행 때 읽음. 환경 변수·로그에 값 금지 |
| 로컬·하이브리드 전환 | `config/runtime.{profile}.yaml` + `RQA_RUNTIME_PROFILE` | `rqa_common.ports.runtime()` |

환경 변수 표(제안, 쓰는 곳만 주입):

| 변수 | 값 | 쓰는 곳 |
|---|---|---|
| `RQA_ENV` | `dev` | 전부 |
| `RQA_REGION` | `ap-northeast-2` | 전부 |
| `RQA_DATA_BUCKET` | `rqa-data-{account}` | 수집·파싱·Glue·웹 |
| `RQA_REGISTRY_TABLE` | `rqa-registry` | 수집·파싱·Glue·웹·도구 |
| `RQA_AURORA_CLUSTER_ARN` | 클러스터 ARN | Glue·웹·Runtime·도구 |
| `RQA_AURORA_SECRET_ARN` | 그 역할의 시크릿 1개 ARN | 위와 같음 |
| `RQA_AURORA_READONLY_SECRET_ARN` | 1차 Runtime만 (05 문서 5.3) | Runtime |
| `RQA_AURORA_DATABASE` | `rqa` (제안: 클러스터 기본 DB 이름) | Aurora 쓰는 곳 |
| `RQA_KB_ID` | KB 메인 ID | Runtime(1차)·도구(2차) |
| `RQA_RUNTIME_ARN` | Runtime ARN | 웹 |
| `RQA_COGNITO_USER_POOL_ID`·`RQA_COGNITO_CLIENT_ID` | | 웹 |
| `RQA_RUNTIME_PROFILE` | `aws` | 전부 |
| `RQA_LOG_LEVEL` | `INFO` | 전부 |

---

## 3. 언어·도구

| 항목 | 규칙 |
|---|---|
| Python | Lambda·Runtime·웹 API·CDK = **3.12** (06 문서와 같음, 제안). Glue Python Shell은 지원 버전이 3.9로 알려져 있다(확인 필요: 배포 때 Glue 문서). 그래서 `common/`·`glue/`·`kg/`는 **3.9 문법**으로 쓴다: 모든 파일 첫 줄 `from __future__ import annotations`, `match` 금지, 런타임 `X | Y` 타입 검사 금지 (제안) |
| 패키지 관리 | `uv` 작업 공간(루트 `pyproject.toml` + 멤버 `common`·`infra/cdk`·`web/api`…), `uv.lock` 커밋. Lambda·Glue 산출물은 `uv build`로 만든 `rqa_common` 휠 (제안) |
| 버전 고정 | `strands-agents==1.x.y`(12/7 고정), kordoc·pdfplumber·amazon-textract-textractor 고정 → `parser_version`에 들어감. AWS CDK CLI 버전도 고정 |
| Node | 파싱 컨테이너 Node 20 이상(kordoc), SPA Node 20 LTS (제안) |
| lint·형식 | `ruff check` + `ruff format`(줄 길이 100, 제안). `common/`·`glue/`·`kg/`는 `target-version = "py39"`, 나머지 `py312`. SPA는 `eslint` + `prettier`(제안) |
| 타입 | `mypy --strict`는 `common/`만(제안). 나머지는 권장 |
| 테스트 | `pytest`. 마커 `unit`(기본) · `golden` · `live`(수동, 기본 제외) · `aws`(실AWS, 기본 제외). AWS 흉내는 `moto` 또는 `rqa_common.adapters.fake` |
| 계약 검사 | `jsonschema`로 `contracts/*.schema.json` 자체 검사 + `contracts/examples/*.json` 검사 |
| Makefile 대상 | `lint` · `test`(unit) · `golden` · `contracts` · `synth`(`cdk synth`, context 예시 값) · `build-images`(arm64) |
| 브랜치 | `develop` → PR → `main`, PR 승인은 사람만(원문). 세션 1개 = 브랜치 1개 = PR 1개 |
| 커밋 | 작은 단위. 메시지 첫 줄 `[영역] 무엇` (예 `[collect] 차단 패턴 판정`) (제안) |
| 작업 로그 | `docs/worklog.md`: 배경·작업·결과(수치)·후속 4칸, 앞 기록은 고치지 않음(운영-R16). 문턱값을 바꾸면 값과 이유를 적음 |
| DB 변경 | `db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql` + `_rollback.sql` 짝. 삭제는 ID를 정확히 열거. 시험은 `rqa_test` 스키마에서만 |

### 3.1 테스트 폴더 불변식 (운영-R16)

`tests/unit`에 아래를 단위 테스트로 둔다: 같은 문서의 판 구간 겹침 0 · 현행 판 1개 · 레지스트리 판 수 = parsed 폴더 수(가짜 데이터로) · ID 헬퍼 왕복(`clause_ver_id` ↔ `clause_key`+`version_id`) · S3 키 빌더가 03 문서 1절 경로와 같음.

---

## 4. 공통 패키지 `rqa_common` (검색-R7)

원문 모듈: `envelope` · `errors` · `aurora` · `models` · `logging` · `codes` + `ports.py` · `adapters/`. (제안) 모듈: `ids` · `s3keys` · `enums` · `schemas` · `config`. 06 문서 모듈: `dates` · `collect_result`.

주의: 원문에서 `models`는 **SSM 모델 설정**(30초 캐시)이고 `codes`는 **조항번호·코드 추출 정규식**이다. 계약용 Pydantic 모델은 `schemas`, enum은 `enums`에 둔다.

### 4.1 `envelope` [1차]

```python
def ok(result: Any, *, request_id: str) -> dict: ...
def err(code: ErrorCode, message: str, *, request_id: str,
        retryable: bool | None = None, hint: str | None = None) -> dict: ...
    # retryable=None이면 errors.RETRYABLE[code]
def wrap(fn: Callable[..., Any]) -> Callable[..., dict]:
    """도구·핸들러 데코레이터: request_id 발급 → fn 실행 → ok(); RqaError → err(); 그 밖 예외 → err(UNAVAILABLE)
       원문 예외 메시지는 logging에만 남기고 봉투에는 넣지 않는다."""
```

### 4.2 `errors` [1차]

```python
class RqaError(Exception):
    code: ErrorCode; retryable: bool; hint: str | None
    def __init__(self, message: str, *, hint: str | None = None): ...
class InvalidError(RqaError): code = "INVALID"
class NotFoundError(RqaError): code = "NOT_FOUND"
class UnavailableError(RqaError): code = "UNAVAILABLE"
class ForbiddenError(RqaError): code = "FORBIDDEN"
class BudgetError(RqaError): code = "BUDGET"
class ThrottledError(RqaError): code = "THROTTLED"
class QuotaExceededDailyError(RqaError): code = "QUOTA_EXCEEDED_DAILY"
class ConfigError(RqaError): code = "CONFIG_ERROR"
RETRYABLE: dict[str, bool]          # 아래 표
def from_boto(e: botocore.exceptions.ClientError) -> RqaError: ...   # Throttling→THROTTLED, AccessDenied→FORBIDDEN …
```

### 4.3 오류 코드 표 (원문 8종)

| 코드 | 뜻 | retryable | HTTP(FastAPI) | 힌트 예 | SSE `error.code` |
|---|---|---|---|---|---|
| `INVALID` | 인자·입력 형식 틀림, 한도 초과(top_k > 10 등) | false | 400 | "top_k는 10 이하" | 같음 |
| `NOT_FOUND` | ID·문서 없음 | false | 404 | "find_anchor로 ID를 먼저"(원문 예) | 같음 |
| `UNAVAILABLE` | 의존 서비스 일시 실패, Aurora 깨어남 백오프 소진 | true | 503 | "잠시 후 다시" | 같음 |
| `FORBIDDEN` | 권한·정책 거부(Cedar·IAM·역할) | false | 403 | "비교 KB는 dev·admin만" | 같음 |
| `BUDGET` | 요청당 호출·토큰·시간 상한 도달 | false | 200 + `abort` 이벤트 | — | (abort로 보냄) |
| `THROTTLED` | 스로틀(재시도 가능) | true | 429 | "백오프 후 재시도" | 같음 |
| `QUOTA_EXCEEDED_DAILY` | 일일 한도 초과(재시도 안 함, 실행 실패) | false | 429 | "내일 다시 / 한도 상향" | 같음 |
| `CONFIG_ERROR` | 설정·SSM·환경 변수 누락 | false | 500 | "SSM /rqa/models/{node} 확인" | 같음 |

0건은 오류가 아니다: `ok(result)` + `result.not_confirmed = true`(NOT_CONFIRMED, "이번 조회로는 확인되지 않음").

### 4.4 `aurora` [1차]

```python
class DataApi:
    def __init__(self, cluster_arn: str, secret_arn: str, database: str = "rqa",
                 *, client=None, resume_retries: int = 3, resume_base_s: float = 2.0): ...
    def query(self, sql: str, params: Mapping[str, Any] | None = None) -> list[dict]: ...
        # formatRecordsAs=JSON, :name 파라미터만. 문자열 이어 붙인 SQL 금지
    def execute(self, sql: str, params: Mapping[str, Any] | None = None) -> int: ...      # 영향 행 수
    def batch(self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = 500) -> int: ...
    @contextmanager
    def transaction(self) -> Iterator["DataApi"]: ...
def to_sql_params(params: Mapping[str, Any]) -> list[dict]: ...   # int·str·bool·None·dict(jsonb)·list(text[]) 형 변환
```
- `DatabaseResumingException`이면 지수 백오프로 최대 3회(약 20초) 재시도 → 그래도 실패면 `UnavailableError`(원문 웹·에이전트 실패 처리).
- 결과 크기 1MB 제한(Data API)은 `query(..., page=…)`로 나눠 읽는다(확인 필요: 한도 값은 문서 확인).

### 4.5 `models` [1차] (에이전트-R1)

```python
@dataclass(frozen=True)
class ModelCfg: provider: str; model_id: str
def get_model(node: str) -> ModelCfg: ...
    # SSM /rqa/models/{node}, 30초 캐시. 실패 → 마지막 값 → config/models.yaml 기본값 → ConfigError
NODES = ("query", "router", "evaluate", "compose", "grader")
```

### 4.6 `logging` [1차] (운영-R11)

```python
def get_logger(component: str) -> "RqaLogger": ...
class RqaLogger:
    def bind(self, **ctx) -> "RqaLogger": ...           # run_id, request_id, user_sub 등 고정 필드
    def event(self, event: str, **fields) -> None: ...  # JSON 한 줄
    def metrics(self, metrics: Mapping[str, float], *, dimensions: Mapping[str, str],
                unit: str = "Count") -> None: ...       # EMF 한 줄(네임스페이스 RQA)
def mask_url(url: str) -> str: ...                     # OC=… 같은 키 쿼리 값을 *** 로
```

### 4.7 `codes` [1차] (검색-R8)

```python
def extract_codes(text: str, source: str | None = None) -> list[str]: ...
    # 조항번호·문서 코드(제12조의2, §211.68, Annex 15, TRS 1033 …) 추출. 질의 처리와 curated-build가 같은 함수
def normalize_code(code: str, source: str | None = None) -> str: ...
```
정규식 원천은 `kg/cite_patterns.yaml`·`config/clause_rules.yaml`이다. 코드에 정규식 목록을 따로 두지 않는다(제안).

### 4.8 `ids`·`s3keys`·`enums`·`schemas`·`config` (제안) [1차]

```python
# ids
def make_clause_key(source: str, doc_id: str, path: Sequence[str]) -> str: ...
def make_clause_ver_id(clause_key: str, version_id: str) -> str: ...
def split_clause_ver_id(cvid: str) -> tuple[str, str]: ...
def check_version_id(v: str) -> str: ...                 # ^\d{4}-\d{2}-\d{2}(\.r\d+)?$ 아니면 InvalidError
def text_sha(text: str) -> str: ...                      # "sha256:" + hex (정규화 규칙은 07 문서)
def file_sha(data: bytes) -> str: ...                    # hex
# 그래프 노드·간선 ID는 kg/ids.py(08 문서)가 정본. 여기 두지 않는다(사본 금지)
def safe_name(clause_ver_id: str) -> str: ...            # curated 파일 이름
def ymd_int(d: date | str | None) -> int | None: ...     # 2026-03-01 → 20260301
CURRENT = 99991231

# s3keys
def raw_key(source, doc_id, file_sha, ext) -> str
def raw_meta_key(source, doc_id, file_sha) -> str
def quarantine_prefix(run_id) -> str
def parsed_prefix(source, doc_id, file_sha, parser_version) -> str    # 끝에 "/"
def ocr_key(source, doc_id, file_sha) -> str                         # [2차]
def manifest_key(run_id) -> str
def staging_prefix(kind: Literal["parse","review","change","crawl","load"], run_id) -> str
def curated_key(doc_id, clause_ver_id, piece_no: int, n_pieces: int) -> str
def curated_meta_key(curated_key: str) -> str                         # 03 문서 1절 메모(확인 필요)
PRESENCE_KEY = "kg/presence.json"

# enums: Agency · DocStatus · VersionBasis · WindowState · DateBasis · CheckNeeded · RegistryStatus
#        · CollectStatus · Kind · Trust · CannotAnswerReason · ErrorCode · ReviewKind · ResultCode · ChangeType
#        (값은 03·04 문서 그대로, str Enum)
# schemas: 04 문서 계약마다 Pydantic 모델 1개 (Manifest, BlocksFile, ClausesFile, Report, CollectResultRow,
#          SseMeta/SseStage/SseFinal/SseAbort/SseError, ComposeOutput, Envelope, SearchClausesResult,
#          GetClauseResult, RevisionChainResult). contracts/*.schema.json과 같음을 테스트로 확인
# config
def settings() -> "Settings": ...    # 2.3절 환경 변수 → 타입 있는 값, 누락이면 ConfigError
```

### 4.9 `ports`·`adapters` [1차 일부]

```python
class LLM(Protocol):
    def converse(self, node: str, messages: list[dict], *, system: str | None = None,
                 tools: list[dict] | None = None, response_schema: dict | None = None,
                 max_tokens: int = 2048) -> dict: ...
class VectorSearch(Protocol):
    def retrieve(self, query: str, *, filters: dict, k: int = 30) -> list[dict]: ...
class Rerank(Protocol):                                             # [2차]
    def top(self, query: str, candidates: list[dict], k: int) -> list[dict]: ...
class ObjectStore(Protocol):
    def get(self, key: str) -> bytes: ...
    def put(self, key: str, data: bytes, *, content_type: str | None = None) -> None: ...
    def list(self, prefix: str) -> Iterator[str]: ...
class Registry(Protocol):
    def get(self, pk: str, sk: str) -> dict | None: ...
    def query(self, pk: str, sk_prefix: str | None = None) -> list[dict]: ...
    def transact(self, ops: list[dict]) -> None: ...
class Sql(Protocol):
    def query(self, sql: str, params: Mapping[str, Any] | None = None) -> list[dict]: ...
def runtime(profile: str | None = None) -> "Runtime": ...   # config/runtime.{profile}.yaml → 포트별 어댑터 묶음
```

| 어댑터 | 포트 | 단계 |
|---|---|---|
| `adapters/bedrock.py` | LLM(Converse, LiteLLM 경유 가능 — 에이전트-R2) | [1차] |
| `adapters/bedrock_kb.py` | VectorSearch(Retrieve, HYBRID, 필터) | [1차] |
| `adapters/s3.py` | ObjectStore | [1차] |
| `adapters/dynamodb.py` (제안) | Registry | [1차] |
| `adapters/aurora_sql.py` (제안: `aurora.DataApi` 감싸기) | Sql | [1차] |
| `adapters/fake.py` (제안) | 전부(메모리 안) | [1차] 테스트용 |
| `adapters/rerank_bedrock.py` (제안 이름) | Rerank(도쿄) | [2차] |
| `adapters/anthropic_api.py`·`subscription.py`·`pgvector.py`·`minio.py` | 로컬·이후 | 3차(이후) |

---

## 5. 로그 필드 규칙 (운영-R11, 수집-R9, 에이전트-R18)

요청·문서 1건 = JSON 로그 한 줄. 지표는 같은 줄 또는 별도 EMF 줄.

| 필드 | 필수 | 뜻 |
|---|---|---|
| `ts` | 필수 | ISO 8601 UTC |
| `level` | 필수 | INFO·WARN·ERROR |
| `app` | 필수 | `rqa` |
| `component` | 필수 | `collect.download`·`parse`·`glue.load`·`agent`·`web.api`·`tool.search` 등 |
| `env` | 필수 | `dev` |
| `event` | 필수 | 짧은 이벤트 이름(`doc_done`·`request_done`·`tool_call`) |
| `run_id` | 파이프라인 | 수집·적재 실행 |
| `request_id`·`query_id` | 웹·에이전트 | 요청 |
| `trace_id` | 있으면 | OTEL |
| `user_sub` | 웹·에이전트 | Cognito sub(토큰·이메일은 금지) |
| `source`·`doc_id`·`file_sha`·`stage`·`status`·`reason`·`ms` | 수집·파싱 | 원문 수집 로그 칸 |
| `parser_version` | 파싱·적재 | |
| `node`·`model_id`·`prompt_version` | 에이전트 | 노드별 |
| `tool`·`tool_why`·`tool_result{rows, top}` | 에이전트 | 도구 호출마다 |
| `n_tool_calls`·`n_llm_calls`·`tokens{in,out,explore,write}`·`latency_ms` | 에이전트 | 요청 끝 |
| `cannot_answer_reason`·`rerank_fallback`·`abort_reason` | 에이전트 | |
| `error_code` | 오류 때 | 4.3절 코드 |

금지: 비밀값·토큰·`Authorization` 헤더·법령 API `OC` 값(URL은 `mask_url`)·DB 비밀번호. 질문 원문은 CloudWatch(14일)에 남겨도 된다(제안 — 팀원만 쓰는 dev).

EMF 지표 이름(제안, 네임스페이스 `RQA`): 수집 `discovered`·`new`·`changed`·`unchanged`·`failed`·`quarantined`·`ai_assisted`·`download_ms`·`bytes`·`freshness_hours`(차원 `source`) · 적재 `parse_failed`·`review_items`(차원 `kind`)·`kb_files_written` · 에이전트 `requests`·`latency_ms`·`tool_calls`·`llm_calls`·`tokens_in`·`tokens_out`·`cannot_answer`(차원 `reason`)·`rerank_fallback`·`zero_result_calls` · 웹 `api_errors`.

---

## 6. `CLAUDE.md` 초안 (저장소 루트에 그대로)

```markdown
# CLAUDE.md — rqa (외부 규제 문서 Q&A)

## 이 저장소
규제 사이트 수집 → 날짜·개정 이력(결과 CSV) → 조항 파싱 → Bedrock KB(Aurora pgvector HYBRID) + 작은 그래프
→ Strands 에이전트(AgentCore Runtime)가 근거 조항과 함께 답 → 웹 채팅 → 평가.
리전 서울(ap-northeast-2). 리랭크만 도쿄(2차). IaC는 CDK(Python).

## 먼저 읽기
- docs/inputs/design/00_README.md → 01(범위) → 02(이 규칙) → 03(데이터) → 04(계약) → 맡은 영역 문서(05~11)
- 지금 범위는 **1차**다. 2차·3차 요소는 만들지 않는다(01 문서 표). 애매하면 멈추고 묻는다.

## 절대 규칙
1. 계약을 바꾸지 않는다: ID 형식(clause_key·clause_ver_id·version_id·text_sha), S3 경로, 레지스트리 키,
   Aurora 테이블·컬럼, KB 메타데이터 필드, contracts/*.schema.json, 도구 이름·인자, API 경로, 결과 CSV 18칸.
   필드 추가만 허용(선택 필드, schema_version MINOR). 바꿔야 하면 코드를 쓰지 말고 질문한다.
2. 하드코딩 금지: 계정 ID·리전·ARN·버킷·테이블·시크릿 이름·모델 ID. → CDK context / 환경 변수(RQA_*) /
   SSM /rqa/models/{node} / config/*.yaml.
3. 비밀값을 코드·로그·테스트·커밋에 넣지 않는다. .env* 는 읽지 않는다.
4. 기존 시스템 코드·비공개 데이터(참조 목록 CSV)를 넣지 않는다.
5. 클라우드 세션에서는 AWS를 호출·배포하지 않는다. 코드·단위 테스트·cdk synth 까지. 배포는 사람이 WSL에서.
6. 외부 규제 사이트를 테스트에서 호출하지 않는다(tests/live 는 수동 전용).
7. LLM은 날짜·ID·SQL을 만들지 않는다. 날짜는 규칙 코드, ID는 rqa_common.ids, SQL은 매개변수 SQL만.
8. 시간·상태 필터(valid_from ≤ as_of < valid_to AND doc_status = final)는 도구 코드가 강제한다. LLM 인자로 끄지 못한다.

## 쓰지 않는 것
NAT Gateway·IGW·인터페이스 엔드포인트, OpenSearch, Neptune, Aurora DSQL, ECS/Fargate, ALB, WAF(1차),
BDA, LibreOffice, PyMuPDF(AGPL), HWPX XML 직접 파싱, 장기 액세스 키(IAM 사용자).

## 코드 규칙
- 공통 코드는 common/rqa_common 하나. 사본 금지. 모듈: envelope·errors·aurora·models(SSM 모델 설정)·logging·
  codes(조항번호 정규식)·ports·adapters + ids·s3keys·enums·schemas(Pydantic 계약)·config·dates·collect_result.
- Python 3.12. 단 common/·glue/·kg/ 는 Glue 때문에 3.9 문법(from __future__ import annotations, match 금지).
- 도구·핸들러 반환은 envelope {status, request_id, result, error{code,message,retryable,hint}}.
  오류 코드: INVALID·NOT_FOUND·UNAVAILABLE·FORBIDDEN·BUDGET·THROTTLED·QUOTA_EXCEEDED_DAILY·CONFIG_ERROR.
  0건은 오류가 아니라 result.not_confirmed=true.
- 도구 핸들러 순서: 모르는 인자 버림 → 한도 검사 → 시간·상태 필터 강제 → 실행 → 크기 상한(truncated·next_offset).
- 로그: 요청·문서 1건 = JSON 한 줄(rqa_common.logging). 필드는 02 문서 5절. 토큰·비밀값·OC 키 금지.
- Aurora는 Data API(rqa_common.aurora.DataApi)만. 역할마다 시크릿 1개. DatabaseResumingException은 백오프.
- DB 변경은 db/migrations/{YYYYMMDD}_{NNNN}_{이름}.sql + _rollback.sql 짝. 시험은 rqa_test 스키마.
- 리소스 이름 접두사 rqa-, 태그 project=rqa·layer=…·env=….

## 자주 쓰는 명령
uv sync                       # 의존성
make lint                     # ruff check + ruff format --check (+ eslint: web/spa)
make test                     # pytest -m "not live and not aws"
make golden                   # 골든셋(파싱·날짜·QA 형식 검사)
make contracts                # 스키마 자체 검사 + examples 검사 + schemas.py와 일치
make synth                    # cd infra/cdk && cdk synth -c account=111111111111 -c allowed_accounts=111111111111 -c phase=1
                              # (가짜 계정 값. 실제 계정 값은 커밋하지 않는다)

## 테스트
- tests/unit: AWS 없이(moto·adapters/fake). 새 코드에는 단위 테스트를 같이 쓴다.
- tests/golden: parse/·qa/·dates/ 정답. 정답 인용문은 check_gold.py 통과분만 점수에.
- tests/live: 실사이트·실AWS. 사람이 수동으로만.

## 작업 방식
- 세션 1개 = 브랜치 1개 = PR 1개. 작은 커밋. PR 본문: 한 일 / 못 한 일 / 설계와 다르게 한 곳 / 다음 세션에 넘길 것.
- 문턱값(10% 감소·2,000자/20%·연속 2회 등)을 바꾸면 docs/worklog.md 에 값과 이유를 남긴다(4칸: 배경·작업·결과·후속).
- 설계 문서와 코드가 다르면 코드를 맞추지 말고 먼저 묻는다. 문서에 "(확인 필요)"인 AWS 속성 이름은 추측하지 말고
  TODO(확인 필요) 주석 + 설정값으로 뺀다.
- 답과 PR 본문은 한국어로, 결론 먼저.
```

`.claude/settings.json` 초안(원문 p8 예 + 이 저장소 명령):

```json
{
  "permissions": {
    "allow": ["Bash(uv *)", "Bash(make lint)", "Bash(make test)", "Bash(make golden)", "Bash(make contracts)",
              "Bash(make synth)", "Bash(pytest *)", "Bash(cdk synth *)", "Bash(cdk diff *)"],
    "ask":   ["Bash(cdk deploy *)", "Bash(cdk destroy *)", "Bash(aws * delete*)", "Bash(git push *)"],
    "deny":  ["Read(./.env)", "Read(./.env.*)", "Bash(rm -rf *)"]
  }
}
```
문법은 설치 시점 Claude Code 문서로 확인한다(원문).
