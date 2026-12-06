# HANDOFF — 내가 확인·설정할 것

> 매번 보는 문서 2개 중 하나(**확인할 것**). 정할 것은 [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)(DN-73 1건).
> 모양: `- [ ] **H-nn 이름** — 할 일 → ✔ 끝났다는 신호`. `[x]` 끝 · `[ ]` 아직. 번호는 재사용하지 않는다.
> AWS·사이트 동작은 클라우드 세션이 확인하지 않았다. 리포 설정 상태는 마지막 확인 기준(GitHub API).

## 0. 지금 할 일 (개발 시작까지)

1. 리포 분리 마무리: H-52 · H-53, 리포 설정: H-03 · H-04 · H-05
2. 내 PC: H-06
3. 훑어보기: H-14 (그리고 H-10)
4. 첫 작업 시작: H-12

## 0.1 리포 분리 마무리 (D-105)

> a = 이 리포(AI-DLC 없음), b = 비공개 `smart1642/rqa-aidlc`(AI-DLC). b는 만들어졌고 `main`·`develop`이 올라가 있음(클라우드 세션 확인). 아래는 세션 프록시가 막아 내가 할 것.

- [ ] **H-52 고정 태그 push** — 로컬에서 `git fetch origin && git tag -a design-baseline-v1 ed4c28f -m "Design baseline frozen before repo split"` → `git push origin design-baseline-v1` → b clone에서도 같은 커밋에 태그 push → ✔ 두 리포 Tags에 `design-baseline-v1`(커밋 `ed4c28f`)
- [ ] **H-53 b 기본 브랜치** — b(`rqa-aidlc`) Settings → General → Default branch를 `develop`으로 → ✔ b 첫 화면이 `develop`. b 설정(ruleset 등)은 b의 HANDOFF대로
- [ ] **H-54 a용 AWS 계정** — a·b는 AWS 계정을 따로 쓴다(D-105). a용 계정을 만들고 H-19~H-21은 그 계정에서 → ✔ a 배포 프로필이 b와 다른 계정을 가리킴
- 참고: H-07·H-08(AI-DLC 설치·VS Code 첫 실행)은 a에서 없앰. b에서 한다.

## 1. 리포 시작

- [x] **H-01 기본 브랜치 `develop`** — 확인됨(기본 `develop`, 머지 뒤 브랜치 자동 삭제 켜짐)
- [x] **H-02 리포 방침을 `develop`에 반영** — PR로 머지됨
- [ ] **H-03 머지 옵션·ruleset** — [GitHub 설정 2·3절](docs/guide/github-settings.md#2-머지-옵션). 아직: rebase 머지 허용됨 · auto-merge 꺼짐 · ruleset 없음 → ✔ [5절 확인](docs/guide/github-settings.md#5-확인) 3줄이 예상대로
- [ ] **H-04 보안 설정** — [GitHub 설정 4절](docs/guide/github-settings.md#4-보안actions) → ✔ Dependabot alerts·security updates·Private vulnerability reporting이 Enabled (Secret scanning·Push protection은 Enabled 확인됨)
- [ ] **H-05 다 쓴 브랜치 삭제** — 옛 초안 `claude/gallant-allen-profey`는 지워짐. 남은 세션 브랜치 `claude/happy-heisenberg-q12eot`·`claude/nifty-lamport-e2vof6`는 `develop`에 전부 들어가 있음(앞선 커밋 0). GitHub → Branches → 휴지통 → ✔ 목록에 `main`·`develop`(+ 진행 중 브랜치)만

## 2. 내 PC 준비

- [ ] **H-06 훅 켜기(clone마다)** — [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번) → ✔ `git commit -m "test"`가 `commit-msg: FAIL`로 막힘
- [x] **H-09 받은 설계 문서 넣기** — 공개용으로 [`inputs/`](inputs/README.md)·`config/`에 넣음(D-015 · D-016)

## 3. 개발 시작 전

- [ ] **H-10 넣은 자료 훑어보기** — [`inputs/README.md` 3절](inputs/README.md#3-공개용-정리-d-016)의 바꾼 코드·칸 이름 → ✔ 어색한 말이 없음(있으면 알려 주기)
- [x] **H-11 CI gitleaks 첫 실행** — PR #2와 `develop`에서 `policy` 초록
- [ ] **H-12 첫 작업(P00) 시작** — H-14 뒤에 Claude Code 세션(클라우드 또는 로컬)에서 "P00 계획 보여줘" → ✔ 기준선이 답한 것은 다시 묻지 않는 P00 계획이 나옴([`AGENTS.md`](AGENTS.md) 6절 ①의 항목이 다 있음)
- [ ] **H-13 골든셋 날짜 다시 확인** — 받은 골든셋 기준일 2026-12-04, `verified=draft` 2건은 브라우저로 채움([골든셋 README 6절](inputs/golden/v0.1/README_golden_v0.1.md)) → ✔ 평가(P08) 전에 확인(H-36과 함께)
- [ ] **H-14 설계 훑어보기** — [`docs/overview.md`](docs/overview.md) → 필요하면 기준선 `01`(범위) · `03`(구성) · `14`(순서) · `17`(실험) → [`DECISIONS-NEEDED.md` 2.1절](DECISIONS-NEEDED.md#21-추천대로-정했지만-한-번-볼-만한-것)(한 번 볼 만한 결정) → ✔ 범위·순서·스택에 이견 없음(있으면 D-번호로 알려 주기)
- [x] **H-15 남은 결정 3건** — 닫힘: DN-14 → D-099(내가 선택) · DN-71 → D-100 · DN-72 → D-101

## 4. 1차 (P00~P09)

- [ ] **H-16 P00 계획 승인·구현 지시** — 계획을 읽고 승인 → 구현 지시(스택은 확인만, 버전 핀 확정) → ✔ `make check`가 통과하는 P00 PR이 열림
- [ ] **H-17 작업마다** — 계획 승인 → 구현 지시 → PR 확인 → 머지 지시([`AGENTS.md`](AGENTS.md) 6절) → ✔ CI 초록, diff 전체를 한 번 읽음, 보고 4칸(한 일 / 못 한 일 / 설계와 다르게 한 곳 / 다음에 넘길 것) 확인. 실행·배포는 내가
- [x] **H-55 P00 CI 첫 실행** — P00 PR에서 새 잡 `build-test`·`py39`가 처음 돈다 → ✔ PR #13에서 `policy`·`pr-rules`·`build-test`·`py39` 모두 초록
- [x] **H-56 P01 CI 첫 실행** — P01 PR에서 새 잡 `pg`(pgvector 서비스 이미지 digest 고정)와 `build-test`의 `make synth`(Node 24.22.2에서 `npm ci` + 스택 3개)가 처음 돈다 → ✔ PR #14에서 `pg`·`build-test` 초록. `pg`를 필수 체크에 넣는 것은 H-18(내 몫)
- [ ] **H-18 새 CI 잡을 필수 체크에** — P00 뒤 `build-test`·`py39`, P01 뒤 `pg`, P07 뒤 `web` → ✔ ruleset 필수 체크와 `ci.yml` 잡 이름이 같음
- [ ] **H-19 AWS 계정 준비(P01 뒤, 첫 배포 전)** — 루트 MFA · 플랜 확인 · Budgets 월 20·50·100 USD 알람(실제 + 예측, 크레딧·환불 제외) → ✔ 알람 3개 있음, 프리 플랜이면 유료 전환 여부 확인
- [ ] **H-20 로그인(첫 배포 전)** — IAM Identity Center · `aws configure sso --profile rqa` → ✔ `aws sts get-caller-identity`가 계정을 반환(계정 값은 리포에 쓰지 않음)
- [ ] **H-21 모델·한도(첫 배포 전)** — Bedrock 모델(Haiku·Sonnet·Opus 5.5, Titan V2) · 도쿄 Rerank 접근 · 서비스 한도(Lambda·Bedrock·Textract) → ✔ `list-inference-profiles`에 claude 프로파일 · `converse` ping 성공, 한도 값은 `docs/worklog.md`에, 모델 ID는 `config/models.yaml`에만
- [ ] **H-22 WSL 도구(첫 배포 전)** — AWS CLI v2 · Node 24.22.2 · `uv` · `jq` · Docker buildx arm64 · `infra/cdk`에서 `npm ci`(CDK CLI는 전역 설치 안 함, `npx cdk`) · `cdk bootstrap` 1회 → ✔ 버전 명령이 모두 나오고 부트스트랩 스택 생성
- [ ] **H-23 계정 수준 가드(첫 배포 전)** — S3 계정 퍼블릭 액세스 차단 켜기 · Bedrock 모델 호출 로깅 꺼짐 확인 → ✔ 설정 화면에서 둘 다 확인
- [ ] **H-57 Aurora 엔진 버전(첫 `RqaData` 배포)** — context `aurora_engine_version` 기본 `16.6`이 서울에서 Serverless v2 최소 0 ACU(자동 일시정지)·Data API·pgvector HNSW를 모두 지원하는지(이 세션은 공식 문서로 확인 못 함) → ✔ `RqaData` 배포 성공, Query Editor에서 `SELECT extversion FROM pg_extension WHERE extname = 'vector'`가 0.5 이상. 안 되면 지원 버전을 `-c aurora_engine_version=`으로 주고 에이전트에게 알려 기본값을 고침
- [ ] **H-58 단계 S0 첫 배포(P01 머지 뒤)** — `make deploy STACKS="RqaSecurity RqaNetwork RqaData"`(순서 Security → Network → Data, `infra/cdk/README.md`) → `make outputs` · `make env` · `make leftovers` → ✔ 스택 3개 `CREATE_COMPLETE`, 스택별 시간을 `docs/worklog.md`에, `aws ssm get-parameters-by-path --path /rqa/infra/`가 키 4개(`data_bucket`·`registry_table`·`aurora_cluster_arn`·`aurora_database`), Query Editor에서 `SELECT version FROM meta.schema_migration ORDER BY 1`이 1·2·3·4·5·6·9
- [ ] **H-59 `AuroraDdl` 권한(H-58 때)** — 핸들러가 Aurora 관리형 마스터 시크릿(KMS `alias/rqa-data`로 암호화)을 Data API로 쓰고, 실행 역할 신뢰 정책에 `aws:SourceAccount` 조건이 있다. 이 조합은 synth로만 확인함 → ✔ 커스텀 리소스 성공, 로그 그룹 `/aws/lambda/rqa-aurora-ddl`에 `ddl_done`. 실패하면(역할을 Lambda가 못 맡음·`AccessDenied`·`DatabaseResumingException` 5회 초과) 로그를 에이전트에게 주고 `make deploy STACKS=RqaData`로 다시
- [ ] **H-60 수명 대상 첫 사용(H-58 뒤)** — `make pause`·`make down`은 P01에서 지울 것·멈출 것이 없어 "none yet"·"skip"만 나와야 정상. `make down-all`은 P05부터 먼저 `make export`를 돈다(건너뛰려면 `NO_EXPORT=1`, 데이터가 모두 지워짐 — H-74) → ✔ `make pause`가 아무것도 지우지 않고 끝남. `down-all`은 필요할 때만
- [ ] **H-24 법령 Open API 키(P02 배포 전)** — 키 신청 → ✔ 승인 메일, `RqaData` 배포 뒤 시크릿 `rqa/law-api`에 값
- [ ] **H-25 수집기 연락처(P02 배포 전)** — CDK context `collector_contact`에 연락 수단(커밋 안 함, D-028) → ✔ 수집 실행 요약에 "연락처 없음" 경고가 없음
- [ ] **H-26 표본 쏠림(P02 전)** — `config/s1_sample.csv` 50건을 손으로 확인 → ✔ 그대로 써도 됨(표본 대조 테스트의 기준. 골든 정답 문서는 `config/golden_docs.csv`로 더해 64행 수집, D-031)
- [ ] **H-27 손으로 넣을 문서(P02 배포 뒤, S1)** — 자동 수집이 안 되는 행(표본 50행 중 22 = 허브 16 · 브라우저 4 · 수동 2, 첫 실행 64행 중 30, 자동화율 분모 34)을 **골든 정답 문서·MFDS·ICH부터** 직접 주소로 적거나 `manual_put.py`로 넣음(D-029) → ✔ 8개 층이 모두 1건 이상 수집됨(로그인·CAPTCHA 사이트는 받지 않음)
- [ ] **H-28 출처별 이용 조건(출처마다, P02·Q02)** — 이용 조건 · robots 예외 · 손 파일 범위 판단 → ✔ `sources.yaml`의 `attribution`·`license`에 기록(`license`가 적힌 출처만 파싱 골든셋에 짧게 발췌, D-101)
- [ ] **H-29 실사이트 1건씩(P02 배포 뒤)** — `tests/live`로 기관별 1건 · 법령 API 응답 픽스처 · 식약처·기타 4곳 → ✔ 사이트별 1건 수집, 필드 이름이 픽스처와 같고 결과를 `docs/worklog.md`에
- [ ] **H-61 법령 Open API 주소(P02 배포 전)** — 공식 안내에서 API 기본 주소를 확인해 `config/sources.yaml`의 LAW `api.base_url`에 PR로 적음(이 세션은 주소를 지어내지 않고 비워 둠). 비어 있으면 `api_law`·`api_admrul` 8행은 `BLOCKED(api_not_configured)`(D-112) → ✔ 실행 요약 reason에 `api_not_configured`가 없음. 요청 파라미터·응답 요소 이름은 H-29에서 `tests/live -k law_api`로 맞춤(`ingest/collect/lawapi.py` TODO(H-29))
- [ ] **H-62 P02 CI 첫 실행** — `build-test`의 `make synth`가 이제 `make build-lambdas`(PyPI에서 arm64 휠 받기 · `aarch64-manylinux_2_28`)를 먼저 부르고 스택 4개(`RqaIngest` 추가)를 합성한다. 이 세션에서는 로컬 `make check` 통과까지만 → ✔ P02 PR에서 `build-test`·`py39`·`pg` 초록. 빨가면 로그를 에이전트에게
- [ ] **H-63 단계 S1 첫 수집(P02 머지 뒤)** — `export CDK_CTX="... -c collector_contact=<연락 수단>"`(H-25) → `make deploy STACKS="RqaIngest"` → `uv run python -m ingest.collect.cli plan --input config/s1_sample.csv --input config/golden_docs.csv --run-id collect-YYYY-MM-DD --no-ingest`(`rqa-ingest`는 P05) → `uv run python -m ingest.collect.cli start --plan build/collect/<run_id>` → ✔ SF `rqa-collect` 성공, `staging/crawl/run_id=<run_id>/summary.md`에 64행 status·자동화율(분모 34)·손으로 받을 행 30, Lambda 로그에 `AccessDenied`·import 오류 없음(arm64 번들의 `pdfplumber`·`pypdfium2`는 synth로만 확인). 결과·시간을 `docs/worklog.md`에, 이어서 H-27·H-29
- [ ] **H-30 `date_rules` 승인(P03 PR → S2)** — 초안은 `config/sources.yaml`의 MFDS·FDA·EMA·ICH·WHO·EC `date_rules`(본문 정규식만, `approved: false`. 법령 API 필드·일반 추출기는 승인 없이 이미 돈다, D-113). 화면을 보고 화면 칸 규칙(`where: page`, 선택자는 태그·`.class`·`#id`·`[attr]`·자손만)을 더하고, 수집해 둔 본문으로 `uv run python -m rqa_common.dates explain --source EMA --text <본문.txt> [--page <화면.html>] --preview-draft`로 미리 본 뒤 PR에서 `approved: true`·`approved_by: <PR 번호>` → ✔ 다음 수집에서 그 출처 행의 날짜가 다시 계산되고(판은 새로 안 생김) 결과 CSV(H-64)의 날짜·근거가 화면과 같음
- [ ] **H-64 단계 S2 날짜·결과 CSV(P03 머지 뒤 배포일)** — `make deploy STACKS="RqaIngest"`(날짜 코드가 든 번들) → H-63과 같은 `plan`·`start`로 수집 1회 → `make env` 뒤 `uv run python -m rqa_common.collect_result --run latest --out build/collect/results.csv` → ✔ 종료 코드 0(`NEW`·`CHANGED`·`UNCHANGED` 행은 날짜 또는 `check_needed`, D-094), 첫 바이트 BOM·머리 18칸, 엑셀에서 한글·날짜가 깨지지 않고 앞 `'`는 `=`·`+`·`-`·`@`로 시작하는 칸에만. `pattern_missing`·`collection_only` 행 수와 기관별 날짜 추출률을 `docs/worklog.md`에(시작값 기준 80% 이상·`collection_only` 20% 이하, NFR-TIME-03). 낮으면 H-30 규칙부터
- [ ] **H-65 발행일만 찾은 행 읽기(P03 PR)** — 결과 CSV에는 발행일(`published_at`) 칸이 없어, 발행일만 찾은 행(예: 표지에 `Document issued on`만 있는 가이드)은 날짜 칸 5~7이 비고 `date_basis`(`text`·`file_name`)·`date_snippet`만 보인다. 이 행을 "날짜가 있는 행"으로 보고 `check_needed`를 비웠다(D-113 ⑧) → ✔ 이대로 괜찮음. 아니면 "발행일만이면 코드를 내라"고 알려 주기(새 코드는 계약 enum 덧붙임이라 DN으로 정함)
- [ ] **H-31 파싱 컨테이너(P04 뒤, S3)** — `make build-images`(arm64, `ingest/parse/Dockerfile` 베이스 3개 digest 고정) + RIE 스모크 HWPX·PDF 1건씩(절차 [`docs/guide/make.md`](docs/guide/make.md) 1.0.1) → ✔ 스모크 2건 통과(`report.json` verdict·`clauses.json` 스키마 통과), `kordoc` 4.25.45 그대로(빌드가 20분 넘으면 arm64 러너 검토)
- [ ] **H-67 P04 CI 첫 실행** — `build-test`에 새 단계 "Parse engine smoke"(`ingest/parse`에서 Node 24.22.2 `npm ci` + `make engine-smoke`, kordoc 실제 엔진)가 처음 돈다. 이 세션은 로컬 Node 22.23.5로만 엔진 결과를 봄 → ✔ P04 PR에서 `build-test` 초록, 엔진 스모크 테스트가 건너뜀 없이 통과
- [ ] **H-68 법령 API 본문 XML 이름(H-29 때)** — `api_xml` 어댑터는 법령·행정규칙 본문 요소 이름(조문·항·호·목·부칙, 부칙 공포번호·공포일)을 받은 설계 기준으로 가정했다(`ingest/parse/adapters/api_xml.py` `TODO(H-29)`). 실제 응답 1건씩을 짧은 픽스처로 → ✔ 실제 응답 픽스처로 `tests/unit/parse/test_adapters.py` 통과, 다르면 이름 표를 PR로 고침
- [ ] **H-69 실제 원문 로컬 파싱(S1 뒤, S3 전)** — 수집된 원문 몇 건(HWPX·PDF·HTML·법령 XML)을 받아 `uv run python -m ingest.parse.cli 파일 --source … --doc-id …` → `uv run python eval/parse_report.py eval/out/parse` → ✔ 문서별 조항 수·`review_kinds`·coverage `missing`을 `docs/worklog.md`에, 기대 조항 수와 많이 다르면 `clause_rules.yaml` 보정 PR
- [ ] **H-32 KB 스모크(P05 뒤, S4, H-73 뒤)** — `make env` 뒤 `uv run python eval/kb_smoke.py --run-id <ingest_run_id> --tokens`(기관별 질의는 `eval/smoke_queries.yaml`, 필요하면 고쳐 PR) · 숫자 필터 + HYBRID `Retrieve`가 같이 도는지 → ✔ 검사 6개 통과(실패 문서 0 · 자기 검색 20개 중 19개 이상 · 기관별 질의 · 필터 · 과거 시점 누수 0 · 옛 판이 현행으로 0), 토큰 비율(actual / estimate)을 `docs/worklog.md`에
- [ ] **H-33 Aurora 깨어나는 시간(P05 뒤 아무 배포일)** — 0 ACU에서 재개 시간 3회 측정 → ✔ 값을 `docs/worklog.md`에, 재시도 설정(`aurora.resume_retries`)과 맞는지 확인
- [ ] **H-70 임베딩 모델 ID·접근(P05 배포 전)** — Bedrock 콘솔(서울)에서 Titan Text Embeddings V2 모델 접근을 켜고 모델 ID가 `config/models.yaml` `kb_embedding.model_id`(`amazon.titan-embed-text-v2:0`, 1024차원)와 같은지 본다(이 세션은 콘솔을 보지 못함) → ✔ 같음(다르면 `models.yaml`을 PR로)
- [ ] **H-71 KB 배포(P05 배포일)** — `make deploy STACKS="RqaData"` → ✔ CloudFormation 성공, KB `rqa-kb-main`·데이터 소스 `rqa-kb-main-curated`가 생기고 SSM `/rqa/infra/kb_id`·`kb_data_source_id`가 채워짐. 실패하면(L1 칸 이름, `bedrock_integration.bedrock_kb` 칸 매핑 `id`·`embedding`·`chunks`·`metadata`·`custom_metadata`, 시크릿 `rqa/aurora-kb`) 오류 줄을 에이전트에게(D-115 ⑧)
- [ ] **H-72 Glue `rqa-load` 첫 실행(P05 배포일, H-71 뒤)** — `make deploy STACKS="RqaIngest"`(파싱 이미지는 cdk-assets가 Docker arm64로 빌드) → Glue 콘솔에서 `rqa-load`를 `--run_id ingest-YYYY-MM-DD --manifest_key manifests/collect-YYYY-MM-DD.json --dry_run true`로 1회 → ✔ 성공하고 `staging/load/run_id=…/plan.json`이 생김. 확인할 것: Python 3.9 · `--extra-py-files`의 `rqa_glue.zip`이 `sys.path`에 올라 `config/`를 찾음 · `--additional-python-modules`(PyPI)가 설치됨(안 되면 휠을 자산에 넣는 PR) · `/aws-glue/python-jobs/*` 로그 그룹 보존 14일(`make leftovers FIX=1`). 결과를 `docs/worklog.md`에(D-115 ⑧)
- [ ] **H-73 적재 SF 첫 실행(S4, H-72 뒤)** — H-63 순서로 수집하되 `--no-ingest` 없이(또는 `aws stepfunctions start-execution --state-machine-arn <ingest_sfn_arn> --name ingest-YYYY-MM-DD --input '{"manifest_key": "manifests/collect-YYYY-MM-DD.json"}'`) → ✔ SF `rqa-ingest` 성공, `staging/load/run_id=…/summary.json`의 `failed_docs` 0, `kb_changed > 0`이면 KB 수집 작업 `COMPLETE`, 잠금 항목 `LOCK#INGEST`가 지워짐. 이어서 H-32
- [ ] **H-74 반출·복원 첫 사용(H-73 뒤)** — `make export` → ✔ `~/rqa-export/export-…/manifest.json`의 건수가 콘솔 값과 맞음. 복원 연습은 `down-all` → `make deploy` → `RQA_EXPORT_DIR=~/rqa-export/<id> make restore` → ✔ `restore: OK`(건수 대조 통과) 뒤 KB 수집 1회·`make user`. 반출 폴더는 원문이 있으니 리포·공유 금지
- [ ] **H-75 P05 CI 첫 실행** — `build-test`의 `make synth`가 이제 manifest 번들·`build/glue`(`rqa_common` 휠)를 만들고 KB·Glue·`rqa-ingest`·파싱 이미지 자산(빌드는 안 함)을 합성한다. 이 세션은 로컬 `make check`·`make test-py39`·`make test-pg`·`make synth`까지 → ✔ P05 PR에서 `build-test`·`py39`·`pg` 초록
- [ ] **H-76 에이전트 모델 ID(P06 배포 전, H-21과 함께)** — 서울 콘솔에서 Haiku·Sonnet·Opus 5.5의 글로벌 추론 프로파일 ID를 확인하고 `config/models.yaml` `nodes`·`allowed[]`(지금은 받은 문서 값 `bedrock/global.anthropic.claude-…-5-5`)와 대조, 다르면 PR로 고친다(D-100) → ✔ `aws bedrock list-inference-profiles --region ap-northeast-2`에 세 ID가 그대로 있음
- [ ] **H-77 Runtime 역할의 모델 권한(P06 첫 배포)** — `rqa-qa-runtime`은 추론 프로파일 ARN + 그 뒤의 기반 모델 ARN(리전 `*`와 빈 리전)에 `InvokeModel*`를 받는다(`infra/cdk/rqa_cdk/models.py` `invoke_arns`). 글로벌 프로파일이 이 꼴로 통과하는지 → ✔ 배포한 Runtime의 첫 질문에서 `AccessDeniedException` 없음(로그 `error_code` 없음)
- [ ] **H-78 Bedrock 어댑터 동작(P06 첫 배포)** — `rqa_common/adapters/bedrock.py`: sampling 값 안 보냄 · `effort`를 `additionalModelRequestFields.output_config.effort`로 보냄(필드 이름 미확인) · 구조화 출력은 strict 도구 `emit` + `tool_choice: auto`(네이티브 구조화 출력 미사용) → ✔ 질문 1건에서 `ValidationException` 없음, 로그에 `schema_violation`이 없거나 드묾. 필드 이름이 다르면 `EFFORT_FIELD`만 고치는 PR
- [ ] **H-79 KB HYBRID 검색과 필터(P06 첫 배포)** — `bedrock_kb.py`가 `overrideSearchType: HYBRID` + `andAll`/`equals`/`in`/`lessThanOrEquals`/`greaterThan` 필터(값은 kb_metadata 칸, 날짜는 정수 YYYYMMDD)를 보낸다. Aurora 벡터 저장소 KB에서 HYBRID·숫자 비교가 되는지 → ✔ `python -m agent.cli tool search_clauses --query "<질문>"`(AWS 프로필, 사람이)이 결과를 돌려주고 2015년 같은 과거 `--as-of`에는 그 시점 판만 나옴. 안 되면 HYBRID를 빼는 PR
- [ ] **H-80 Runtime JWT 인바운드와 `sub`(P06 첫 배포, H-34와 함께)** — `agent/auth.py`는 Runtime의 JWT 인바운드(Cognito discovery URL, 허용 클라이언트 `rqa-spa`)가 서명을 검사했다고 보고 `sub`만 읽는다. Authorization 헤더가 코드까지 오는지(헤더 허용 목록) → ✔ 토큰 없이 호출하면 Runtime이 401, 다른 클라이언트 토큰도 거부, 정상 토큰이면 `app.query_log.user_sub`가 그 사용자의 `sub`
- [ ] **H-81 Runtime 컨테이너 빌드·로컬 실행(P06 배포 전)** — 내 PC에서 `docker build --platform linux/arm64 -f agent/Dockerfile .` → `docker run -p 8080:8080 -e RQA_RUNTIME_PROFILE=fake <이미지>` → `curl localhost:8080/ping` · `/invocations`에 `{"question","session_id","query_id"}` + 아무 JWT 꼴 `Authorization: Bearer` → ✔ 빌드 성공(`--only-binary` 휠이 다 있음) · SSE 프레임이 `event: stage`로 시작해 `event: final`로 끝남
- [ ] **H-82 P06 CI 첫 실행** — `build-test`의 `make synth`가 이제 `RqaAgent`(Runtime 이미지 자산, 빌드는 안 함)와 `RqaData`의 Cognito를 합성한다. 이 세션은 로컬 `make check`·`make test-py39`·`make test-pg`·`make synth`까지 → ✔ P06 PR에서 `build-test`·`py39`·`pg` 초록
- [ ] **H-83 P06 배포 뒤 점검(S6·S7)** — `make deploy` → `make user` → 웹 전이라 Runtime을 토큰과 함께 직접 부름(AWS CLI `bedrock-agentcore invoke-agent-runtime`). 1차 점검 질문 3종(조항 검색·개정 이력·답 없음) + `as_of` 1건(D-051) → ✔ 넷 다 `final`로 끝나고 인용 `clause_ver_id`가 Aurora에 있음, `app.query_log`에 4행
- [ ] **H-34 인증(P06, S6)** — Cognito + Runtime JWT가 배포에서 동작 → ✔ 토큰 없는 호출 거부 · 남의 `/stop` 거부
- [ ] **H-35 웹 확인(P07 뒤, S0·S8)** — POST·SSE 왕복(웜 = 직전 질문 뒤 5분 안: 첫 바이트 1초 · `meta` · 첫 `stage` 5초 안, 콜드 값은 기록만) · Function URL 직접 호출 403 · 토큰 없는 `/api/chat` 401 · 인용 `[n]` 클릭 시 카드로 이동 · CSV가 엑셀에서 한글 정상 → ✔ 전부 예상대로
- [ ] **H-84 `RqaWeb` 첫 배포(P07 머지 뒤 배포일, H-35 전)** — SPA를 먼저 빌드해야 산출물이 올라간다(`web/spa/dist`가 없으면 `/config.json`만 배포, D-119): `cd web/spa && npm ci --ignore-scripts && npm run build` → `make deploy STACKS="RqaWeb"` → `make outputs` → ✔ CloudFormation 성공 · SSM `/rqa/infra/web_url`의 주소에서 로그인 화면 · `curl -sI <web_url>/config.json`에 `cache-control: no-cache` · Function URL 직접 호출이 403
- [ ] **H-85 Runtime 중단 경로(H-84 뒤)** — `web/api/rqa_web/services/runtime.py`의 `StopRuntimeSession` 주소(`…/runtimes/{ARN}/stopruntimesession`, Bearer 토큰, 세션 헤더)는 문서에서 확인하지 못한 값이라 `TODO(확인 필요, H-85)`. AgentCore 데이터 플레인 API 문서와 대조하고, 긴 질문 중 화면 "중단" → ✔ `POST /api/chat/{id}/stop`이 200 `{"stopped": true}`이고 Runtime 로그에 그 세션 중단(다르면 경로를 고치는 PR)
- [ ] **H-86 웹 로컬 실행·컨테이너(P07 PR 뒤, 배포 전)** — ① `make web-local` + 다른 창 `cd web/spa && cp .env.example .env.local && npm run dev` → 브라우저 `http://localhost:5173` ② `make build-images`의 `rqa-web-api:local`을 `docker run -p 8080:8080 -e RQA_ENV=local -e RQA_AUTH_MODE=fake -e RQA_RUNTIME_PROFILE=fake rqa-web-api:local` → ✔ ① 질문 → 단계 표시 → 답·인용 카드 → `[1]` 누르면 카드로 이동 → "원문" 패널 · 질문에 `abort`·`out_of_scope`를 넣으면 그 화면 · 결과 CSV 화면 "실행 없음" ② `curl -N -X POST localhost:8080/api/chat …`(토큰은 `/api/dev/token`)이 `: ping`부터 흐름
- [ ] **H-87 `CognitoCallback` 속성 보존(H-84 때)** — 배포 전후 `aws cognito-idp describe-user-pool-client --user-pool-id … --client-id …`를 저장해 비교 → ✔ 콜백·로그아웃 URL에 CloudFront 루트가 더해진 것 말고 OAuth 흐름·범위·토큰 수명·읽기/쓰기 속성이 같음. 커스텀 리소스가 실패하면 폴백 `-c web_origin=<web_url>`로 `RqaData` 재배포(13 3.6절)
- [ ] **H-88 P07 CI 첫 실행** — 새 잡 `web`(Node 24.22.2에서 `make web`: `npm ci --ignore-scripts` · 계약 타입 비교 · eslint · vitest · 빌드 · 산출물 검사)과 `build-test`의 `make synth`(이제 `RqaWeb` 합성, 웹 이미지는 자산만 · 빌드 안 함). 이 세션은 Node 22.23.5·npm 10.9.9에서만 돌려 봤다 → ✔ 두 잡 초록. `web`을 필수 체크에 넣는 것은 H-18
- [ ] **H-89 SPA Node·npm 판(H-88 때)** — `web` 잡 로그와 WSL에서 `node -v`(24.22.2) · `npm -v` 확인. `engines`는 경고만이고 `.npmrc` `engine-strict`를 두지 않았다(npm이 12.2.1보다 낮으면 엄격 모드가 CI를 깨므로, D-119) → ✔ npm 판을 기록. 12.2.1 이상이면 엄격 모드를 켤지 정해 알려 주기(켜면 `web/spa/.npmrc` 한 줄 PR)
- [ ] **H-36 골든셋 검수(P08 실행 전)** — Q&A 10~20문항(+답 없음 6~8) · 날짜 20건 정답 검수, G14(FDA BIMO 최종본 483 답변 기한)·G05·G19 정답 문서 확인, 국내 질문 4~5개·날짜 1건 추가, `draft` 2건(`PUB-LAW-015`·`PUB-MFDS-012`) 채움 → ✔ `make check-gold` 통과, `verified` 10문항 이상
- [ ] **H-37 평가 실행(P08 · Q16)** — 호출 수 확인 뒤 `--yes` → ✔ 지표를 `docs/worklog.md`에(Budgets 50 USD 알림이 오면 멈춤)
- [ ] **H-38 조합 모델 비교(P08)** — 같은 골든셋으로 Haiku 대 Sonnet 1회(D-057) → ✔ 세 기준(인용 탈락률 · 정확성 · 거짓 거절률)과 선택을 `docs/worklog.md`에, 바꾸면 `config/models.yaml`을 PR로 고침(SSM은 배포 때 그 값으로, D-100)
- [ ] **H-90 P08 첫 실제 평가(S9, H-36 뒤)** — `make env` 뒤 `make check-gold SOURCE=aurora` → `make eval-qa SPLIT=dev`(호출 수만 보이고 멈춤) → `make eval-qa SPLIT=dev YES=1` → 저장까지: `uv run python -m eval.run_qa --split all --save all --yes` · 날짜: `make eval-dates RUN=<collect run_id>` → ✔ `eval/out/<run_id>.json`과 `app.eval_run`·`app.eval_item` 행, 지표·분모 수를 `docs/worklog.md`에. 이 세션은 가짜 어댑터·픽스처로만 돌림(AWS·모델 호출 0)
- [ ] **H-91 채점 모델 접근(H-90 전)** — 로컬 평가는 내 개발자 자격 증명으로 `config/models.yaml` `grader`(Opus) 노드를 부른다. 모델 접근·ID가 H-76과 같은지 → ✔ 채점 1문항이 `judge_errors` 0으로 끝남(10% 넘으면 실행 실패가 정상 동작)
- [ ] **H-92 평가 기준선 커밋(H-90 뒤)** — 첫 기준 실행(`--split all`)에서 `jq '{run_id: .run.run_id, golden_sha: .run.summary.golden_sha, metrics: .metrics}' eval/out/<run_id>.json > eval/baselines/qa_all.json` → PR → ✔ 다음 실행의 `summary.delta`가 null이 아님(골든을 고치면 `golden_sha`가 달라 null이 정상)
- [ ] **H-93 GR-17·GR-14 측정(H-90 뒤)** — 같은 골든으로 `--top30 --search-type SEMANTIC`·`HYBRID`를 `--lang ko`·`en` 각각(4회) → `uv run python -m eval.ablation <A> <B>` → ✔ 칸별 r@5 차이·상위 30 겹침률과 `filter_loss`를 `docs/worklog.md`에. `overrideSearchType: SEMANTIC` 동작은 배포에서 확인 못 함(H-79와 함께)
- [ ] **H-94 v0.1 변환 결과 검수(H-36 때)** — `tests/golden/qa/qa_gold.jsonl`(19문항, 전부 `draft`)·`tests/golden/dates/dates_gold.csv`(19행): 문항별 `doc`·`agency`·`split`, `gold[].clause_key`(비어 있음), G05·G19 `note: gold_doc_not_in_targets`, `YYYY-MM`·`draft` 행의 `skip_fields`를 보고 고친 뒤 `status: verified` → ✔ `make check-gold SOURCE=aurora`에서 `verified` 문항이 통과(평가는 `verified`만 점수)
- [ ] **H-95 적재 불변식(S5, P05 배포 뒤)** — `make env` 뒤 `uv run python -m eval.invariants --profile aws` → ✔ `"ok": true`(판 구간 겹침 0 · 현행 판 문서당 1개, 폐지 문서 0개 · `final` 판 수 = `parsed/` 폴더 수). 초안 판의 `parsed/` 폴더가 있으면 수가 달라질 수 있다(이 세션은 픽스처로만 확인)
- [ ] **H-39 배포 전 점검(배포마다)** — `make check` 통과 + `aws sts get-caller-identity` 계정이 `allowed_accounts`에 있음 → ✔ 둘 다 확인 뒤 `make deploy`
- [ ] **H-40 P09 전체 확인·1차 릴리즈** — 배포 확인 S0~S9(이미 확인한 단계는 재확인만) → ✔ 증거·수치를 `docs/worklog.md`에, `make pause`(오래 안 쓰면 반출 뒤 `make down-all`) · `make leftovers` 확인 · `develop → main` PR · 태그 `v0.1.0`
- [ ] **H-41 쉬는 동안 비용(첫 `make pause` 다음 날)** — Cost Explorer로 남는 비용(Aurora 저장소·KB·KMS·Secrets·CloudTrail 버킷·알람) 확인 → ✔ 금액을 `docs/worklog.md`에(월 4~8 USD 추정과 크게 다르면 D-100 다시 봄)

## 5. 2차 (Q01~Q19)

- [ ] **H-42 배포해 봐야 아는 것(Q03 · Q05 · Q13 · Q14)** — Playwright 컨테이너·Harness·Gateway·Policy·Memory 배포 시험 → ✔ 되면 포함, 안 되면 빼고 대안
- [ ] **H-43 주기 수집 켜기(Q04)** — 비용을 잰 뒤 Scheduler·247건 전체 → ✔ Cost Explorer 확인, 안 켜면 꺼짐 유지
- [ ] **H-44 파싱 골든셋(Q07 전)** — 6~8개 정답 검수 → ✔ 검수 끝, 원문 발췌는 `license` 확인된 출처만 · 나머지 합성 글(D-101). Q07 초안 7건(`tests/golden/parse/{dev,holdout}/`, 전부 합성, `status: draft`)을 `source.*`와 한 조항씩 맞춰 보고 `verified`로. 자기 부칙이 있는 고시 HWPX 사례를 더할지도 정함(D-126 ⑥)
- [ ] **H-102 Textract 확인(Q06 배포 전)** — 서울 리전 `StartDocumentAnalysis`(LAYOUT+TABLES) 제공·쪽당 요금, 호출자(`rqa-sfn-ingest`) 권한으로 S3 읽기·`OutputConfig` 쓰기가 되는지(버킷 KMS 키 포함), 스로틀 오류 이름 3개(`ingest/sfn/ingest.asl.json` `StartOcr` Retry)·계정 TPS 한도 → ✔ 스캔 쪽 섞인 PDF 1건 적재가 끝나고 `_ocr/textract.json`이 생기며, 같은 파일 재파싱 때 Textract 호출 0(D-124 · D-125)
- [ ] **H-103 OCR 분기 실행 이력(Q06 배포 뒤)** — 스캔 문서가 많은 실행의 이벤트 수 → ✔ 25,000 한도의 절반 아래면 인라인 Map 유지, 넘으면 Distributed Map으로 바꾸는 작업을 요청(D-125 ③)
- [ ] **H-104 OCR 신뢰도 시작값(Q06 배포 뒤)** — `parse.ocr_conf_min` 80(추정)이 실제 스캔 문서에서 `ocr_low_conf`를 알맞게 내는지 → ✔ 비율·바꾼 값을 `docs/worklog.md`에
- [ ] **H-45 알림·표본 판정(Q09 · Q10 · R05 · R09)** — 개정 알림 메일 1통 확인 · 간선 표본 정밀도 판정(순차 표본 규칙 GR-36, Q10 `ABOUT`은 표본 범위만, D-103. Q10 절차는 H-153) → ✔ 켤지(`enabled`)를 `docs/worklog.md`에, 기준 미달 간선은 숨김
- [ ] **H-46 2차 화면(Q15 · Q19)** — 화면별 E2E 1회 · 접근성 메모 · 패턴 승인 화면에서 승인 → ✔ 패치 글·링크가 나옴
- [ ] **H-47 인젝션 평가(Q16)** — promptfoo 세트 20~30개(`rqa_test` 전용 KB 소스) → ✔ 지시를 따르지 않고 스크립트가 렌더되지 않음
- [ ] **H-48 CI/CD 준비(Q17)** — GitHub OIDC 역할 2개(배포·평가, `sub` 고정) · 승인 환경 · 배포 역할 ARN은 환경 secret, 평가 역할 ARN은 저장소 secret · 저장소 보안 설정(권한 경계는 만들지 않음, D-103) → ✔ `cd.yml` 수동 실행이 승인 뒤 배포, 게이트 시작값(D-087)을 `docs/worklog.md`에
- [ ] **H-49 배포 후 평가(Q17 뒤)** — `eval.yml` 수동 실행 `--target runtime` 1회 → ✔ 점수 미달이면 작업 실패로 표시
- [ ] **H-50 운영 시험(Q18)** — 알람 1회 발생 · 반출·복원 1회 → ✔ 알람 메일 수신, 복원 확인 → Q19 뒤 `v0.2.0`
- [ ] **H-114 리랭크 첫 배포(Q11, D-130)** — 기능 `rerank`가 켜진 `RqaAgent` 배포 뒤 도쿄 `bedrock-agent-runtime` `Rerank` 1회(요청 꼴·IAM 조건 `bedrock:Rerank` + 도쿄 모델 ARN). H-21의 도쿄 Rerank 접근이 먼저 → ✔ Runtime 로그에 `rerank_fallback` 경고 없이 `score_source: rerank`, 실패하면 오류 코드와 막힌 권한을 `docs/worklog.md`에
- [ ] **H-115 리랭크 앞뒤 r@5 실측(Q11, D-132)** — `make eval-rerank SPLIT=dev YES=1`(WSL, 실제 KB·Rerank 호출) → ✔ `r5_before`·`r5_after`·후보 재현율·`rerank_fallback` 비율을 `docs/worklog.md`에. 리랭크가 r@5를 낮추면 `search.rerank.enabled: false`를 정할 거리로
- [ ] **H-116 τ·리랭크 질의 언어 정하기(Q11, D-062 · D-132)** — H-115 결과로 `search.tau.rerank`(시작 0.3)와 `search.rerank.query`(`original`·`en`·`max`) 3안 비교 → ✔ 고른 값과 이유를 `docs/worklog.md`에(바꾸면 `thresholds.yaml`도)
- [ ] **H-117 마이그레이션 0050 적용(Q11, D-130)** — 배포의 DDL 커스텀 리소스가 `0050_clause_codes`를 적용 → ✔ `meta.clause.codes` 칸과 `clause_codes_gin` 인덱스가 있음. 값은 0050 적용 뒤 첫 적재(Glue `clause_rows`가 `clause_codes(number)`로 채움)부터 들어가고, 그 전 행은 비어 있어 도구가 `number`로 찾는다
- [ ] **H-96 사유 요약 실제 통과율(Q01, H-97 뒤)** — 표본 수집 1회(재료가 있는 판이 나오게) 뒤 `staging/crawl/run_id=<run_id>/summary.md`의 "사유 요약 (Q01)" 줄 → ✔ 인용 대조 통과율·검증 CORRECT/WRONG/UNSURE 수·모델 호출 수를 `docs/worklog.md`에. 통과율이 `reason.quote_pass_min`(0.7) 미만이면 요약 경고가 정상이고, 프롬프트(`ingest/collect/prompts/`, 판 올림)나 시작값을 고칠지 알려 주기. 이 세션은 가짜 모델로만 돌림(D-121)
- [ ] **H-97 `rqa-collect-reason` 배포·모델 접근(Q01 머지 뒤 배포일)** — `make deploy STACKS="RqaAgent RqaIngest"`(SSM `/rqa/models/reason`은 `RqaAgent`가 만든다, phase 기본 2 — H-101) → ✔ SSM 값이 `config/models.yaml` `reason` 모델 ID, SF `rqa-collect`의 `ReasonSummary` 단계가 NEW·CHANGED 판에서 성공하고 Lambda 로그에 `AccessDenied`·`ValidationException` 없음(Bedrock 모델 접근은 H-76과 같은 계정 설정)
- [ ] **H-98 허브 매칭 칸 채우기(Q02, H-29 때)** — ICH·EC 허브 화면, 식약처 게시판 검색 결과·글 화면을 보고 출처 행 `hub`(`code_pattern` · `file_id_pattern`)와 `match.attach_pattern`을 `config/sources.yaml`에 PR로(이 세션은 화면을 보지 않아 비워 둠, 비어 있으면 그 출처의 `hub_match`·`hub_search` 행은 1차처럼 `manual_required`). 화면이 서버 렌더링이 아니면 Q03 → ✔ PR 머지, `cli.py plan`의 자동 대상 수가 늘어남
- [ ] **H-99 표본 재실행 가짜 새 판 0(Q02, H-98 뒤)** — 같은 입력으로 수집 2회(같은 날 · 다음 날) → ✔ 두 번째 실행 summary의 NEW·CHANGED가 0(실제 개정 제외), reason별 `shrink`·`reverted`·`host_skipped`·`hub_mapping_missing` 건수와 "허브 매칭" 줄(자동이 된 행 수)을 `docs/worklog.md`에(14-delivery-plan 6.2절 "다음에 넘길 것")
- [ ] **H-100 robots 예외 검사 완화(Q02, H-28 판단 뒤)** — 기준선(06 14.2절)은 `scripts/check-policy.sh`의 `robots_override` 검사를 "Q02 전 금지"에서 "`reason` 없는 예외 금지"로 바꾸라고 한다. 안전 검사를 바꾸는 일이라 이 세션은 고치지 않았다(지금은 `config/sources*.yaml`의 `robots_override`를 전부 막음 — 더 엄격). 코드·스키마는 준비됨(`robots_override: true`면 `reason` 필수, 결과·요약에 건수). 예외가 필요한 출처가 생기면 → 검사 수정 + 일부러 어긴 예(사유 없는 예외)로 실패 확인 + 그 문서 행 PR → ✔ 사유 있는 예외만 통과
- [ ] **H-101 phase 2 배포 값·`review/` 정리(Q02 뒤 첫 배포)** — CDK `phase` 기본이 2가 됐다(`cdk.json`·`Makefile`·`Ctx`). 1차 모양으로 배포하려면 `-c phase=1`. `review/same_label/…`(D-073 "결정 뒤 90일 삭제")는 결정 시각이 검토함(Q15)에 생기므로 수명 주기 규칙을 아직 두지 않았다 → ✔ 첫 phase 2 `make diff`에서 바뀌는 스택·리소스를 확인하고 배포, Q15에서 90일 삭제 방법(태그 기반 수명 주기 등)을 정함
- [ ] **H-108 Glue 2개 첫 실행(Q08 배포 뒤)** — `make deploy STACKS="RqaIngest"` 뒤 적재 1회: `rqa-glue-abox-load`·`rqa-glue-curated-build`가 제한 시간(45분·15분, SF 2,700초·900초) 안에 끝나고 옛 `rqa-load` 작업이 없어졌는지 → ✔ 두 작업 걸린 시간을 `docs/worklog.md`에. curated-build만 실패하면 판은 이미 확정이므로 같은 매니페스트로 다시 돌려 맞춰지는지 확인(D-129)
- [ ] **H-109 compare 모델(Q08)** — SSM `/rqa/models/compare` 값(`config/models.yaml` 노드 `compare`, Haiku 전역 프로필 — H-76과 같은 ID 확인)과 `effort: low` 구조화 호출이 Bedrock에서 받아지는지 → ✔ Map B Lambda 로그에 `CONFIG_ERROR`·`INVALID` 없음
- [ ] **H-110 Map B 동시성·스로틀(Q08)** — 판 2개 이상 문서 여러 개로 적재: Map B `MaxConcurrency` = `map_concurrency`, 문서당 모델 호출 상한 200(`compare.max_llm_calls`) → ✔ `THROTTLED` 재시도로 끝나고 `change_low_conf`의 `llm_budget`·`llm_error`가 드묾. 많으면 `map_concurrency`를 낮춤
- [ ] **H-111 Map B·GR-03 시작값(Q08)** — 실제 판 쌍에서 `props.sim` 분포와 `compare.*`·`kg.pair_sim_min` 0.3·`kg.pair_conf` 0.75가 맞는지(표본 몇 쌍 눈으로) → ✔ 바꾸면 `docs/worklog.md`에 값과 이유(`AGENTS.md` 7절), 그대로면 "확인"
- [ ] **H-112 Q08 배포 확인(change_type)** — 판 2개 실제 문서 1건: `meta.clause_change` 행(`change_type`·`change_class`·`from_key`) · 레지스트리 판 `status` `REVISED`/`EDITORIAL`/`UNCHANGED`·`revision_counts` · `summary.json` `fingerprints`·`compare_missing` 빈 목록 · 검토함 `change_low_conf` → ✔ 증거를 `docs/worklog.md`에(14 Q08 "배포 확인")
- [ ] **H-113 다시 비교한 쌍의 옛 행(Q08 한계)** — 같은 판 쌍을 다시 비교해 짝이 바뀌면 사라진 짝의 `meta.clause_change` 행이 남는다(`rqa_etl`에 DELETE 없음, D-128). 3차 R10(무효화 정리)까지 이대로 둘지 → ✔ 이대로면 "확인", 아니면 `DECISIONS-NEEDED.md`에 올림
- [ ] **H-126 결합 뒤 첫 적재의 전체 다시 쓰기(D-136, H-117 · H-108 뒤)** — 0050 적용 뒤 첫 적재 1회 → ✔ `summary.json`의 upsert 수가 기존 `meta.clause` 행 수와 같고(지문에 `rules_reviewed`·`codes`가 더해져 한 번 모두 다시 씀), 그다음 적재는 0. curated 사이드카도 한 번 모두 바뀌어 KB 수집이 전체 1회(시간·비용 확인). `meta.clause.codes`가 번호 있는 조항에 채워지고 사이드카에 `codes`·`dup_group`이 있음. 대체 경로(`method: baseline`) 판은 `held[]`가 아니라 실리고 검토 줄이 남음
- [ ] **H-120 마이그레이션 0060 적용(Q12, D-053 · D-135)** — 배포의 DDL 커스텀 리소스가 `0060_logwriter_review`를 적용 → ✔ `rqa_logwriter`가 `review.item`에 INSERT만 되고 SELECT는 거절됨(로컬 PostgreSQL에서는 확인함, Aurora에서 다시)
- [ ] **H-121 토큰 예산 시작값 정하기(Q12, D-058 · D-133)** — 배포 뒤 골든셋을 한 번 돌려(`make eval-qa SPLIT=dev YES=1`, 실제 모델 호출) 요청당 토큰(입력 + 출력) 평균을 잼 → ✔ 평균 × 3을 `agent.max_tokens_total`(지금 시작값 120000)에 넣고 값과 이유를 `docs/worklog.md`에. `n_llm_calls` 분포로 `agent.max_llm_calls: 12`를 올릴지도 같이 본다
- [ ] **H-122 Q12 질문 점검(카드 사람 할 일, D-083)** — Q12가 든 `RqaAgent` 배포 뒤 웹이나 `python -m agent.cli ask`로 조항 검색·개정 이력·기관 비교 각 1문항 + 시점 질의 1문항 + 답 없음 1문항 → ✔ 앞 4개는 인용 `[n]`이 붙은 답, 마지막은 모른다는 답. `app.query_log`의 `n_llm_calls`가 12 이하이고 `model_cfg.evaluate`가 SSM `/rqa/models/evaluate` 값. 라우터 재현율은 `make eval-qa`의 `router_recall`(문항에 `expected_tools`가 있어야 함, 지금 `qa_gold.jsonl`엔 없음 → 골든 검수 때 채움)을 `docs/worklog.md`에
- [ ] **H-123 Runtime 안 Strands Graph(Q12, D-133)** — 첫 Q12 배포의 Runtime 로그 → ✔ 요청마다 `stage` 순서가 `query → router → evaluate → compose → verify`이고 `graph_stopped` 경고·`internal` 오류가 없음. 로컬(`strands-agents` 1.69)에서만 확인했다
- [ ] **H-153 `REFERENCES`·`ABOUT` 표본 판정(Q10, H-45의 Q10 몫, D-153 ⑨)** — H-157·H-158 뒤 적재 1회를 `--export true`로(`kg/export/run_id=…/edges.jsonl`을 작업 폴더 `eval/out/`로 받음) → `uv run python eval/kg_sample.py draw --edges eval/out/edges.jsonl --label REFERENCES --run-id <run_id> --out eval/out/REFERENCES_<run_id>.csv`(ABOUT도 같게) → 원문과 대조해 `correct`에 y/n → `score --csv …`가 `more`면 `draw … --more`로 10건 더 받아 `score --csv 첫파일 둘째파일` → CSV는 S3 `kg/staging/samples/`에(커밋 안 함) → ✔ 정밀도·`decision`·REFERENCES 해석 성공률을 `docs/worklog.md`에, `enable`이면 `kg/kg_schema.yaml`의 그 간선 `enabled: true`를 PR로. 해석 성공률 0.9 미만이면 `kg/cite_patterns.yaml`을 고친 뒤 다시 뽑음(08 13.2절)
- [ ] **H-154 `kg/reg_vocab.yaml` 검토(Q10, D-152)** — 기관(`agency`) 행이 `config/sources.yaml` 문서의 `issuer` 값을 다 덮는지, 법 이름(`regulation`) 행의 별칭·`node`(`Regulation:{doc_id}`)가 맞는지 → ✔ 행마다 `reviewedAt`을 채운 PR. 첫 적재 뒤 `kg/staging/vocab_queue.jsonl`에 올라온 값(어휘에 없는 `issuer`)도 여기서 처리
- [ ] **H-155 `kg/topics.yaml` 검토(Q10, D-103)** — 주제 20~30개·`broader` 깊이 2 이하·이름(ko·en)이 표본 문서 주제에 맞는지 → ✔ 검토한 PR(주제를 바꾸면 그 주제 판정은 다음 kg-propose에서 다시 물음, 목록에서 빠진 주제의 간선은 만들지 않고 `kg_skipped`에 남음)
- [ ] **H-156 Q10 배포와 모델 접근(Q10 머지 뒤 배포일, D-153 ⑤ ⑦)** — `make deploy STACKS="RqaAgent RqaIngest"` → ✔ SSM `/rqa/models/kg_propose`(Haiku)·`/rqa/models/kg_verify`(Sonnet) 값이 `config/models.yaml`과 같고 Sonnet 전역 프로필 ID가 서울에서 받아짐(H-76과 같은 확인) · Glue `rqa-glue-kg-propose`(`--doc_ids` 기본 빈 값)가 있고 `rqa-ingest` 순서가 Map B → KgPropose → AboxLoad · Runtime 이미지에 `kg/`가 들어가 `revision_chain`이 돎(D-153 ④)
- [ ] **H-157 kg-propose 표본 실행(Q10, H-155·H-156 뒤, D-103)** — 표본 문서 몇 건을 골라 Glue 콘솔에서 `rqa-glue-kg-propose`를 `--run_id <적재 run_id> --manifest_key <그 매니페스트> --doc_ids A,B`로 1회(또는 작업 기본 인자 `--doc_ids`를 바꾼 뒤 적재 1회) → ✔ `staging/load/run_id=…/propose.json`의 `verdicts`·`llm_calls`(상한 400)·`budget_exhausted=false`·`not_in_run=[]`, `kg.judgement` 행, `kg/proposals/`·`kg/judgement/` 파일. 다음 적재에서 `ABOUT` 간선과 `UNSURE` 검토(`about_rejected`)가 생김
- [ ] **H-158 Q10 첫 적재 확인(Q10, H-156 뒤, D-151 · D-153)** — 적재 1회 → ✔ `kg/presence.json`에 Q10 키(`edges_draft`·`edges_by_source`·`degree_max`·`props`)와 `ISSUED_BY` 수 · TBox 위반으로 보류된 문서 0(`tbox_violation` 검토 줄이 있으면 사유 확인) · `window_conflict` 검토 줄(`conflict`·`same_date_review`)이 있으면 판 순서를 확인 · 첫 Q10 적재는 간선 upsert에 `l3_status`가 더해져 기존 간선을 한 번 다시 씀(정상). 대체 관계가 있는 문서는 문서 행 `replaces`(sources 1.2)를 PR로 넣은 뒤 다음 적재에서 `REPLACES` 간선(옛 문서가 적재돼 있어야 함, 없으면 `kg_skipped`)
- [ ] **H-177 Q13 Gateway·Policy 배포 확인(Q13, H-42의 Q13 몫, D-163 ① ⑥ ⑨)** — `cdk.json` feature `tool_lambdas`·`gateway`·`policy` 켜고 `make deploy STACKS=RqaAgent` → ✔ 정책 엔진 `rqa_gw_policies`가 이름 규칙에 맞고 P1·P3~P5가 검증(`FAIL_ON_ANY_FINDINGS`)을 통과(실패하면 오류 메시지로 `infra/cdk/rqa_cdk/cedar.py`의 principal 형식·태그·`context.input`을 고침) · 도구 Lambda 로그에 `bedrockAgentCoreToolName`이 `rqa-tools-search___search_clauses` 꼴로 들어오고 claims 키가 맞음(아니면 `tools/gateway.py` `TOOL_NAME_KEY`·`CLAIMS_KEY`) · Gateway 서비스 역할 정책이 도구 2개 `InvokeFunction`만인지(이름 역할 `rqa-gateway`로 바꿀지 결정) · semantic tool search 꺼짐
- [ ] **H-178 `rqa_role` claim 경로(Q13, D-163 ⑧, 13 2.2절 `pretoken_lambda`)** — H-177 뒤 `user` 그룹 사용자 토큰으로 질문 1건 → ✔ `cognito:groups`만으로 P1이 허용하면 `pretoken_lambda` 끈 채로 둠. 모든 도구 호출이 FORBIDDEN이면 `pretoken_lambda` 켜고 `make deploy STACKS=RqaData` 뒤 다시 → ✔ 액세스 토큰에 `rqa_role`이 있고 허용. 거부일 때 Runtime 로그의 오류 모양(JSON-RPC 오류 또는 `is_error` 결과)도 적음(`agent/tools_gateway.py` TODO)
- [ ] **H-179 Q13 수용 확인(Q13, D-083 · D-163 ⑫)** — 배포 뒤 웹에서 영향도 질문 1건(예: 표본 문서 하나의 "개정이 미치는 영향") → ✔ 답이 나오고 `review.item`에 `kind = impact` 행 1개 · Cedar 거부 3건(`graph_neighbors` `depth=3`·`search_clauses` `top_k=11`·`user`의 `kb=compare`)을 MCP 클라이언트로 불러 거부됨 · 도구 10종 단독 호출 정상 1회씩(결과를 `docs/worklog.md`에)

## 6. 3차·실험 (R01~R19 · X)

- [ ] **H-51 R·X 시작 전(각각)** — 프리뷰 기능의 서울 제공 · 요금 · 한국어 품질 · 모델·사이트 라이선스를 공식 페이지로 확인([`17-experiments.md`](agent-docs/design/17-experiments.md)) → ✔ 서울에 없으면 도쿄에서 실험만, 라이선스는 내 판단
