# 배포 확인 순서표 — 처음부터 v0.2.0까지

> 1차(P00~P08)·2차(Q01~Q19) 코드는 모두 `develop`에 머지됐고, AWS에는 아직 아무것도 배포되지 않았다. 이 표를 **위에서 아래로** 따라 하면 계정 준비 → 배포 → 확인 → `v0.2.0` 릴리즈까지 간다.
> 배포·실제 실행은 **사람만**(WSL). 에이전트는 코드·단위 테스트·`cdk synth`까지([`AGENTS.md`](../../AGENTS.md) 7절, DN-73 미정).
> 각 줄의 ✔ 신호(끝났다는 기준)는 [`HANDOFF.md`](../../HANDOFF.md)의 그 H 행이 정본이다. 여기는 **순서·명령·주의**만 적는다. 끝나면 HANDOFF에서 `[x]`, 수치는 [`docs/worklog.md`](../worklog.md)에.

## 한눈에

| 단계 | 하는 일 | 비용 | 끝나는 조건 |
| --- | --- | --- | --- |
| [0단계](#0단계--배포-전-리포pc) | 배포 전 리포·PC 정리 | 없음 | 훅·ruleset·필수 체크 |
| [1단계](#1단계--aws-계정도구키값-배포-전) | AWS 계정·도구·키·값 준비, 정할 것 2개 | 거의 없음 | `aws sts get-caller-identity` 성공, Budgets 알람 3개, `CDK_CTX` |
| [2단계](#2단계--1차-배포-확인-s0s9) | 1차 배포 확인 S0~S9(phase 2, 일부 기능 끈 채) | 쓰는 날만 + 평가 호출 | S0~S9 증거가 worklog에 |
| [3단계](#3단계--2차-기능별-켜고-확인) | 2차 기능을 묶음별로 켜고 확인 | 기능마다 | 묶음별 H가 `[x]` |
| [4단계](#4단계--평가기준선) | 평가 보고서·기준 실행 커밋 | **모델 호출 많음** | `eval/baselines/qa_*.json` 머지 |
| [5단계](#5단계--운영-시험-h-50) | 운영 시험(알람·반출·복원) | 적음 | H-50 `[x]` |
| [6단계](#6단계--릴리즈-v020) | 릴리즈 `v0.2.0` | 없음 | 태그 `v0.2.0`·GitHub Release |
| [7단계](#7단계--릴리즈-뒤-main에서만-되는-것) | `main`에서만 도는 CI/CD 확인 | 배포·평가 1회 | H-49 `[x]` |

**매번 지키는 것**

1. 배포 전마다 H-39: `make check` 통과 + `aws sts get-caller-identity`의 계정이 `CDK_CTX`의 `allowed_accounts`에 있음.
2. 일과 뒤 `make pause`(Scheduler 끔·웹 동시성 0·실행 중 SF 중지, 스택은 남김). 다시 쓸 때 `make resume`. 오래 안 쓸 때만 반출 뒤 `make down-all`(D-100).
3. 스택 하나가 20분을 넘거나 같은 오류가 2번이면 멈추고, 실패한 스택만 `make deploy STACKS="<스택>"`으로 다시. 오류 줄은 에이전트에게.
4. Budgets **50 USD 알림이 오면** 평가·일괄 실행을 멈춘다.
5. `cdk.context.json`·`cdk-outputs.json`·`.env`·`~/rqa-export/`는 커밋·공유 금지. 계정 값은 `CDK_CTX` 변수로만.
6. 이 표의 "비용" 칸: **없음** · **적음**(월 몇 USD 이하 추정) · **호출당**(실행할 때만 과금) · **켜 두면 계속**(끄기 전까지 과금). 모두 추정이고 실측은 H-41.

## 먼저 정할 것 2가지

### 정할 것 1 — v0.1.0을 따로 낼지 (정함)

**정함(D-173)**: `v0.1.0`은 내지 않고 첫 릴리즈를 `v0.2.0`으로 한다. 1차 S0~S9 확인(2단계)은 그대로 하고, H-40은 확인만으로 닫는다.

### 정할 것 2 — phase 1부터 할지, phase 2로 바로 갈지

**추천: phase 2로 바로, 처음에는 기능 7개를 끈 채로 시작해 3단계에서 하나씩 켠다.**

| 근거 | 내용 |
| --- | --- |
| 기본값 | `phase` 기본은 이미 2다(D-123: `cdk.json`·`Makefile` `PHASE ?= 2`). `cd.yml`도 `PHASE: "2"`로 배포한다 |
| phase 1이어도 1차 모양이 아님 | 지금 스택 코드는 `map_b`·`glue_split`·`textract` 스위치를 읽지 않는다(`infra/cdk/rqa_cdk/stacks/` 검색 기준). 그래서 Glue는 phase와 무관하게 `rqa-glue-abox-load`·`rqa-glue-curated-build`이고 옛 `rqa-load`는 없다(→ H-72는 H-108로 대신). phase 1 → 2로 바꾸면 같은 스택을 두 번 고쳐 배포하고 H-101 비교가 한 번 더 생긴다 |
| 전부 켜면 막히는 것 | `oidc_ci`는 `-c github_repo=` 없이는 synth가 실패한다(`config.py`). H-42의 "배포해 봐야 아는 것"(Playwright·Gateway·Policy·Memory)과 Guardrails Standard tier(H-135)가 실패하면 CloudFormation이 그 스택 전체를 되돌려, 1차 확인(S6·S7 Runtime)까지 막힌다 |
| 끈 채로 시작해도 되는지 | `-c phase=2 -c features=-oidc_ci,-playwright,-gateway,-policy,-tool_lambdas,-memory,-guardrails` 조합의 `cdk synth`가 가짜 계정으로 7개 스택 모두 통과함(이 문서를 만든 세션에서 확인). Gateway가 꺼지면 Runtime은 1차처럼 자기 안의 도구로 검색한다(환경 변수 `RQA_GATEWAY_URL` 없음) |

다르게 하고 싶으면:

| 안 | 좋은 점 | 나쁜 점 |
| --- | --- | --- |
| phase 1 먼저 | 1차만 볼 때 켜지는 것이 가장 적다 | 위 이유로 1차 모양도 아니고, 2차 때 다시 배포·비교 |
| phase 2 전부 켜고 시작 | 배포 횟수가 가장 적다 | 미리보기 기능 하나가 막히면 원인 가리기 어렵고 1차 확인도 멈춤. `github_repo` 필요 |

끈 기능을 되돌리는 곳: `-playwright` → [3-1](#3-1-수집-q02q03q04q05) H-131 · `-gateway,-policy,-tool_lambdas` → [3-4](#3-4-에이전트-q11q14) H-177 · `-memory,-guardrails` → 3-4 H-135 · `-oidc_ci` → [3-6](#3-6-평가-준비-q16q17) H-183. 모두 켜지면 `-c features=…`를 지운다.

## 건너뛸 수 있는 기능

`features`는 `+이름`으로 더하고 `-이름`으로 뺀다(쉼표로 이음). 기댄 기능을 빼면 synth가 먼저 실패하므로 배포 전에 멈춘다(13 2.2절).

| 기능 | phase 2 기본 | 이 순서표에서 | 건너뛰면 | 비용 | 관련 H |
| --- | --- | --- | --- | --- | --- |
| `harness`(layer + feature) | 꺼짐 | 3-1 끝에 한 번 시험(**선택**) | 규칙 수집만(1차 동작). H-170~H-172를 "건너뜀"으로 worklog에 | 호출당(모델·Browser) | H-170~H-172 |
| `playwright` | 켜짐 | 2단계 동안 끔 → 3-1에서 켬 | browser 행(4건)은 손으로 넣음. H-129~H-132 건너뜀 | 호출당 | H-129~H-132 |
| `scheduler` | 켜짐(만들기만, 늘 `DISABLED`) | 켜기는 **선택**(`make resume SCHEDULER=on`) | 수집은 손으로 시작 | **켜 두면 계속**(매주 수집·적재) | H-43 · H-166 |
| `pretoken_lambda` | 꺼짐 | H-178 결과로만 켬 | — | 적음 | H-178 |
| `rerank` | 켜짐 | 켬(도쿄 Rerank 접근 H-21이 먼저) | `-rerank`면 리랭크 없이 검색 | 호출당 | H-114~H-116 |
| `textract` | 켜짐(스택이 스위치를 읽지 않음) | 켬 | 끌 수 없음. 스캔 쪽이 있을 때만 쪽당 과금 | 호출당 | H-102~H-104 |
| `guardrails` · `memory` | 켜짐 | 2단계 동안 끔 → 3-4에서 켬 | G1·G2 가드·대화 기억 없이 답 | 호출당 | H-135~H-140 |
| `ingest_guard`(+`map_b`) | 켜짐 | 켬 | 끄려면 `-ingest_guard,-map_b` 둘 다(`map_b`가 기댐). 끄지 않기를 추천(적재 G3 검사) | 호출당 | H-148 · H-149 |
| `gateway` · `policy` · `tool_lambdas` | 켜짐 | 2단계 동안 끔 → 3-4에서 켬 | Runtime 안 도구(1차 방식) | 호출당 | H-177~H-179 |
| `sns_revision` | 켜짐 | 켬. 이메일 구독은 사람이 | 구독 안 하면 메일 없음 | 적음 | H-147 |
| `oidc_ci` | 켜짐 | 2단계 동안 끔 → 3-6에서 켬(`github_repo` 함께) | CI/CD 없이 WSL 배포만 | 없음 | H-183~H-187 |
| layer `obs`(`RqaObservability`) | 켜짐 | 켬. 알림 메일은 3-7에서 `alarm_email` | 알람·대시보드 없음 → H-50을 못 함 | 적음(알람·대시보드) | H-159~H-164 |
| `s3_tables` · `kb_compare` | 꺼짐 | 3차 | — | — | — |

## 0단계 — 배포 전 리포·PC

비용 없음. 배포와 무관하지만 먼저 끝내 두면 이후 PR·CI가 막히지 않는다.

| # | H | 할 일 | 명령·위치 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-52 | 고정 태그 `design-baseline-v1` push(a·b 둘 다) | `git fetch origin && git tag -a design-baseline-v1 ed4c28f -m "Design baseline frozen before repo split"` → `git push origin design-baseline-v1` | [0.1절][h01] |
| 2 | H-53 | b 리포 기본 브랜치를 `develop`으로 | b Settings → General | [0.1절][h01] |
| 3 | H-03 | 머지 옵션·ruleset | [GitHub 설정 2·3절](github-settings.md#2-머지-옵션) | [1절][h1] |
| 4 | H-18 | ruleset 필수 체크에 `build-test`·`py39`·`pg`·`web`(3번과 같이) | [GitHub 설정 3절](github-settings.md#3-ruleset-브랜치-보호) | [4절][h4] |
| 5 | H-04 | 보안 설정(Dependabot·취약점 신고) | [GitHub 설정 4절](github-settings.md#4-보안actions) | [1절][h1] |
| 6 | H-05 | 다 쓴 세션 브랜치 삭제 | GitHub → Branches | [1절][h1] |
| 7 | H-06 | 훅 켜기(clone마다) | `git config core.hooksPath .githooks` | [2절][h2] |
| 8 | H-12 · H-16 | 지나간 단계(P00 계획·구현 지시). P00~Q19 PR이 머지됐으면 `[x]` | `git log --oneline --merges origin/develop` | [3절][h3] · [4절][h4] |
| 9 | H-62 · H-67 · H-75 · H-82 · H-88 | "CI 첫 실행" 5건. 이미 머지된 그 카드 PR의 체크 화면에서 초록이었는지 보고 `[x]` | GitHub → Pull requests → Closed | [4절][h4] |
| 10 | H-89 · H-195 | WSL Node 24.22.2·npm 판 확인 후 `make web` | `nvm use && node -v && npm -v && make web` | [4절][h4] · [5절][h5] |
| 11 | H-14 · H-10 | 설계·넣은 자료 훑어보기(**선택**, 배포를 막지 않음) | [`docs/overview.md`](../overview.md) | [3절][h3] |

## 1단계 — AWS 계정·도구·키·값 (배포 전)

비용 거의 없음. **Budgets(2번)를 가장 먼저.** 승인을 기다리는 것(법령 API 키)은 일찍 신청한다.

| # | H | 할 일 | 명령·위치 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-54 | a용 AWS 계정 만들기(b와 다른 계정) | — | [0.1절][h01] |
| 2 | H-19 | 루트 MFA · 플랜 확인 · Budgets 월 20·50·100 USD(실제 + 예측) | Billing → Budgets | [4절][h4] |
| 3 | H-23 | S3 계정 퍼블릭 액세스 차단 · Bedrock 호출 로깅 꺼짐 | 콘솔 | [4절][h4] |
| 4 | H-20 | SSO 로그인 | `aws configure sso --profile rqa` → `aws sts get-caller-identity` | [4절][h4] |
| 5 | H-22 | WSL 도구 + `cdk bootstrap` 1회 | `cd infra/cdk && npm ci` → `npx cdk bootstrap aws://$ACCOUNT/ap-northeast-2`(도쿄는 안 함) | [4절][h4] |
| 6 | H-21 | Bedrock 모델 접근(Haiku·Sonnet·Opus 5.5·Titan V2) · 도쿄 Rerank · 서비스 한도 | 콘솔, `aws bedrock list-inference-profiles` | [4절][h4] |
| 7 | H-76 | 에이전트 모델 ID가 `config/models.yaml`과 같은지 | `aws bedrock list-inference-profiles --region ap-northeast-2` | [4절][h4] |
| 8 | H-70 | Titan V2 임베딩 접근·ID. phase 2는 S0의 `RqaData`에 KB가 생기므로 **S0 전에** | 서울 Bedrock 콘솔 | [4절][h4] |
| 9 | H-91 | 채점 모델(Opus) 접근이 H-76과 같은지(✔ 신호는 2-8 때) | 7번과 같이 | [4절][h4] |
| 10 | H-102 | Textract 서울 제공·요금·권한·스로틀 이름 확인. `textract`는 끌 수 없어 첫 적재 전에(✔ 신호는 3-2 때) | 공식 문서·콘솔 | [5절][h5] |
| 11 | H-24 | 법령 Open API 키 **신청**(값 넣기는 2-1 뒤) | — | [4절][h4] |
| 12 | H-61 | 법령 API 기본 주소를 `config/sources.yaml`에 PR | — | [4절][h4] |
| 13 | H-25 | 수집기 연락처 정하기 → `CDK_CTX`의 `collector_contact` | 아래 `CDK_CTX` | [4절][h4] |
| 14 | H-26 | 표본 50건(`config/s1_sample.csv`) 손으로 확인 | — | [4절][h4] |
| 15 | H-28 | 출처별 이용 조건(1차 몫). Q02 몫은 3-1 | `sources.yaml` `attribution`·`license` PR | [4절][h4] |
| 16 | H-81 | Runtime 컨테이너 로컬 빌드·실행(Docker) | `docker build --platform linux/arm64 -f agent/Dockerfile .` | [4절][h4] |
| 17 | H-86 | 웹 로컬 실행 + 웹 API 컨테이너 | `make web-local` · `make build-images` | [4절][h4] |
| 18 | H-189 | 2차 화면 로컬 확인(역할별 메뉴 수) | `make web-local` + `cd web/spa && npm run dev` | [5절][h5] |
| 19 | — | 정할 것 2개(DN-74 · phase) | [위](#먼저-정할-것-2가지) | — |

`CDK_CTX` 만들기(커밋 금지, 13 6.1절):

```bash
aws sso login --profile rqa
export AWS_PROFILE=rqa AWS_REGION=ap-northeast-2
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_CTX="-c account=$ACCOUNT -c allowed_accounts=$ACCOUNT -c env=dev -c phase=2 \
  -c collector_contact=<연락 수단> \
  -c features=-oidc_ci,-playwright,-gateway,-policy,-tool_lambdas,-memory,-guardrails"
```

- 정상 신호: `make synth`처럼 `cd infra/cdk && npx cdk synth $CDK_CTX -q`가 오류 없이 끝남.
- 3단계에서 기능을 켤 때마다 `features` 목록에서 그 이름을 지우고 `export`를 다시 한다.

## 2단계 — 1차 배포 확인 S0~S9

단계 S의 증거 정본은 [`14-delivery-plan.md`](../../agent-docs/design/14-delivery-plan.md) 5.2절. 배포일 묶음 추천: S0~S2 · S3~S5 · S6~S9(배포 횟수를 줄임). 날마다 끝나면 `make pause`.

### 2-1 S0 기반 3스택

비용: 적음(Aurora 0 ACU 자동 일시정지·KMS·Secrets·KB). Aurora는 깨어 있는 동안만 ACU 과금.

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-39 | 배포 전 점검(이후 배포마다) | `make check` → `aws sts get-caller-identity` | [4절][h4] |
| 2 | H-58 | 첫 배포 | `make deploy STACKS="RqaSecurity RqaNetwork RqaData"` → `make outputs` → `make env` → `make leftovers` | [4절][h4] |
| 3 | H-57 | Aurora 엔진 16.6이 0 ACU·Data API·pgvector를 지원하는지 | Query Editor `SELECT extversion FROM pg_extension WHERE extname = 'vector'` | [4절][h4] |
| 4 | H-59 | `AuroraDdl` 커스텀 리소스 성공 | 로그 그룹 `/aws/lambda/rqa-aurora-ddl`의 `ddl_done` | [4절][h4] |
| 5 | H-71 | KB `rqa-kb-main`·데이터 소스 생성(phase 2는 이 배포에 들어 있음) | SSM `/rqa/infra/kb_id`·`kb_data_source_id` | [4절][h4] |
| 6 | H-87 | Cognito 앱 클라이언트 **배포 전 상태** 저장(2-7에서 비교). 출력에 계정 값이 있으니 리포 밖에 | `aws cognito-idp describe-user-pool-client …` | [4절][h4] |
| 7 | H-24 | 승인된 법령 API 키를 시크릿 `rqa/law-api`에 | Secrets Manager 콘솔 | [4절][h4] |
| 8 | H-60 | 수명 대상 첫 사용 | `make pause` → "none yet"·"skip"만 | [4절][h4] |
| 9 | H-33 | Aurora 깨어나는 시간 3회(아무 배포일, 여기서 해도 됨) | Query Editor로 0 ACU에서 첫 쿼리 | [4절][h4] |

- H-58의 마이그레이션 목록은 지금 `develop`이면 1·2·3·4·5·6·9 뒤에 2차 번호(`0040`·`0050`·`0060`·`0120`·`0170`)도 나오는 것이 정상이다(추정, `db/migrations/` 기준). 2차 번호의 확인은 3단계 H-117·H-120·H-162.

### 2-2 S1 수집 · Q01 사유 요약

비용: 호출당(수집 Lambda·사유 요약 모델). phase 2는 수집 SF가 `RqaAgent`의 SSM(`/rqa/models/reason`)·가드를 쓰므로 `RqaAgent`를 먼저 배포한다. Runtime 이미지(arm64) 빌드가 있어 첫 배포는 느리다.

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-97 | `RqaAgent`·`RqaIngest` 배포, 사유 요약 모델 SSM 확인 | `make deploy STACKS="RqaAgent RqaIngest"` | [5절][h5] |
| 2 | H-63 | 첫 수집(64행) | `uv run python -m ingest.collect.cli plan --input config/s1_sample.csv --input config/golden_docs.csv --run-id collect-YYYY-MM-DD --no-ingest` → `uv run python -m ingest.collect.cli start --plan build/collect/<run_id>` | [4절][h4] |
| 3 | H-27 | 자동 수집 안 되는 행(골든·MFDS·ICH부터) 손으로 | `manual_put.py` 또는 직접 주소 | [4절][h4] |
| 4 | H-29 | 실사이트 1건씩·법령 API 픽스처 | `tests/live`(수동) | [4절][h4] |
| 5 | H-68 | 법령 API 본문 XML 이름(4번 때 같이) | 실제 응답 → 짧은 픽스처 | [4절][h4] |
| 6 | H-96 | 사유 요약 통과율 | `staging/crawl/run_id=<run_id>/summary.md` "사유 요약 (Q01)" 줄 | [5절][h5] |

- 2번 실행은 Q04 Distributed Map으로 돈다. 3-1의 H-165 ①은 이 실행 결과로 봐도 된다.

### 2-3 S2 날짜·결과 CSV

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-30 | `date_rules` 미리 보고 승인 PR(1차는 CLI·PR로. 화면 승인은 3-5 H-193) | `uv run python -m rqa_common.dates explain --source <출처> --text <본문.txt> --preview-draft` | [4절][h4] |
| 2 | H-65 | 발행일만 찾은 행을 "날짜 있음"으로 둘지 판단 | — | [4절][h4] |
| 3 | H-64 | 재배포 → 수집 1회 → 결과 CSV | `make deploy STACKS="RqaIngest"` → 2-2와 같은 `plan`·`start` → `make env` → `uv run python -m rqa_common.collect_result --run latest --out build/collect/results.csv` | [4절][h4] |

### 2-4 S3 파싱

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-31 | 파싱 컨테이너 빌드 + RIE 스모크(HWPX·PDF 1건씩, 데이터 버킷이 있어야 함) | `make build-images` → [make 안내 1.0.1절](make.md#101-파싱-컨테이너-사람만-wsl-h-31) | [4절][h4] |
| 2 | H-69 | 수집된 원문 몇 건 로컬 파싱 | `uv run python -m ingest.parse.cli <파일> --source … --doc-id …` → `uv run python eval/parse_report.py eval/out/parse` | [4절][h4] |

### 2-5 S4·S5 적재·KB·그래프

비용: 호출당(Glue·KB 수집 임베딩·Map B 비교 모델·G3 가드). phase 2 적재에는 Map B(Q08)·G3 가드(Q09)·kg-propose(Q10, 기본 `--doc_ids` 빈 값이라 표본만)가 같이 돈다. 적재가 막히면 3-3의 H-109·H-148을 먼저 본다.

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-73 | 적재 SF 첫 실행 | 2-2 순서로 수집하되 `--no-ingest` 없이(또는 `aws stepfunctions start-execution … --input '{"manifest_key": "…"}'`) | [4절][h4] |
| 2 | H-108 | Glue 2개(`rqa-glue-abox-load`·`rqa-glue-curated-build`)가 제한 시간 안에 끝남 | Glue 콘솔 | [5절][h5] |
| 3 | H-72 | **해당 없음**: 지금 코드에 `rqa-load`가 없다(phase 무관). 확인 항목(Python 3.9·`--extra-py-files`·`--additional-python-modules`·로그 보존 14일)은 2번 때 두 작업에서 보고, HANDOFF에서 닫기 | — | [4절][h4] |
| 4 | H-126 | 0050 적용 뒤 첫 적재. 처음부터 0050이 있어 "기존 행 = 0"이 정상(추정) → 사이드카 `codes`·`dup_group`, `meta.clause.codes`만 확인 | `summary.json` | [5절][h5] |
| 5 | H-32 | KB 스모크 6검사 | `make env` → `uv run python eval/kb_smoke.py --run-id <ingest_run_id> --tokens` | [4절][h4] |
| 6 | H-95 | 적재 불변식(S5) | `uv run python -m eval.invariants --profile aws` | [4절][h4] |
| 7 | H-74 | 반출 **앞 절반만**(복원 연습은 5단계) | `make export` | [4절][h4] |

### 2-6 S6·S7 에이전트

비용: 호출당(Runtime·모델). Runtime은 2-2에서 이미 배포됐다.

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | — | 첫 사용자 | `RQA_USER_EMAIL=<메일> make user` | — |
| 2 | H-77 | Runtime 역할의 모델 권한(첫 질문에 `AccessDeniedException` 없음) | 4번 질문으로 | [4절][h4] |
| 3 | H-78 | Bedrock 어댑터(`effort` 필드·strict 도구) | 4번 질문 로그 | [4절][h4] |
| 4 | H-83 | 1차 점검 질문 3종 + `as_of` 1건 | `aws bedrock-agentcore invoke-agent-runtime …`(토큰 함께) | [4절][h4] |
| 5 | H-79 | KB HYBRID 검색·숫자 필터 | `python -m agent.cli tool search_clauses --query "<질문>" --as-of <과거>` | [4절][h4] |
| 6 | H-80 | JWT 인바운드·`sub` | 토큰 없이 401 · 다른 클라이언트 거부 | [4절][h4] |
| 7 | H-34 | 인증(남의 `/stop` 거부 포함) | 6번과 같이 | [4절][h4] |

### 2-7 S8 웹

비용: 적음(CloudFront·웹 Lambda, `make pause`가 동시성 0).

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-84 | SPA 빌드 → `RqaWeb` 첫 배포 | `cd web/spa && npm ci --ignore-scripts && npm run build` → `make deploy STACKS="RqaWeb"` → `make outputs` | [4절][h4] |
| 2 | H-87 | Cognito 앱 클라이언트 배포 뒤 비교(2-1 6번과) | 같은 명령 | [4절][h4] |
| 3 | H-35 | 웹 확인(POST·SSE 왕복·403·401·인용 카드·CSV) | 브라우저 + `curl` | [4절][h4] |
| 4 | H-85 | Runtime 중단 경로("중단" 버튼) | 화면 | [4절][h4] |

### 2-8 S9 평가

비용: **호출당, 큼**(채점 모델 Opus). 실행 전에 호출 수만 보이고 멈추는 단계를 꼭 거친다.

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-13 | 골든셋 기준일·`draft` 2건 다시 확인 | [골든셋 README 6절](../../inputs/golden/v0.1/README_golden_v0.1.md) | [3절][h3] |
| 2 | H-36 | 골든셋 검수(Q&A·답 없음·날짜) | `make check-gold` | [4절][h4] |
| 3 | H-94 | v0.1 변환 결과 검수 → `status: verified` | `tests/golden/qa/qa_gold.jsonl` · `tests/golden/dates/dates_gold.csv` | [4절][h4] |
| 4 | H-91 | 채점 1문항이 `judge_errors` 0 | 5번 첫 실행으로 | [4절][h4] |
| 5 | H-90 | 첫 실제 평가 | `make env` → `make check-gold SOURCE=aurora` → `make eval-qa SPLIT=dev` → `make eval-qa SPLIT=dev YES=1` → `uv run python -m eval.run_qa --split all --save all --yes` → `make eval-dates RUN=<collect run_id>` | [4절][h4] |
| 6 | H-37 | 평가 실행 지표를 worklog에(5번과 같은 실행) | — | [4절][h4] |
| 7 | H-38 | 조합 모델 Haiku 대 Sonnet 1회 | 같은 골든셋 | [4절][h4] |
| 8 | H-93 | GR-17·GR-14 측정(4회) | `--top30 --search-type SEMANTIC`·`HYBRID` × `--lang ko`·`en` → `uv run python -m eval.ablation <A> <B>` | [4절][h4] |

- H-92(기준선 `qa_all.json`)는 4단계 H-143과 같은 파일이라 거기서 함께 한다.

### 2-9 1차 마무리

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-40 | S0~S9 증거·수치 정리(worklog). 태그 없이 확인만으로 닫음(D-173) | `make leftovers` | [4절][h4] |
| 2 | — | 쉬기 | `make pause` | — |
| 3 | H-41 | `make pause` 다음 날 남는 비용(월 4~8 USD 추정과 비교) | Cost Explorer | [4절][h4] |

## 3단계 — 2차 기능별 켜고 확인

### 3-0 공통

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-101 | 기능을 켤 때마다 바뀌는 리소스를 먼저 본다(`make diff` 대상은 없음). `review/` 90일 삭제 방법은 3-5에서 정함 | `cd infra/cdk && npx cdk diff <스택> $CDK_CTX` | [5절][h5] |
| 2 | H-42 | "배포해 봐야 아는 것" 묶음. Playwright·Harness 몫은 3-1, Gateway·Policy·Memory 몫은 3-4에서 닫힘 | — | [5절][h5] |

### 3-1 수집 (Q02·Q03·Q04·Q05)

| # | H | 할 일 | 명령 | 비용 | 원문 |
| --- | --- | --- | --- | --- | --- |
| 1 | H-28 | 출처별 이용 조건 Q02 몫(robots 예외·손 파일 범위) | `sources.yaml` PR | 없음 | [4절][h4] |
| 2 | H-100 | robots 예외 검사 완화(**예외가 필요할 때만**, 아니면 건너뜀) | 에이전트에게 요청 | 없음 | [5절][h5] |
| 3 | H-98 | 허브 매칭 칸(`hub`·`match.attach_pattern`) PR | 화면 보고 PR | 없음 | [5절][h5] |
| 4 | H-99 | 같은 입력 2회 수집(같은 날·다음 날) → 가짜 새 판 0 | 2-2의 `plan`·`start` | 호출당 | [5절][h5] |
| 5 | H-197 | 확대 A 44행(D-174) 수집 전 확인: eCFR 형식 · EUR-Lex 202 · CDMO 하위법령 | `tests/live` 1건씩 · `sources.yaml` PR | 호출당 | [5절][h5] |
| 6 | H-165 | Q04 수집 SF 시험(Distributed Map·`AlreadyStarted`·알림 단계) | 콘솔에서 `{"trigger":"schedule"}` 2회 | 호출당 | [5절][h5] |
| 7 | H-129 | 브라우저 이미지 빌드 + RIE 렌더 1건 | `make build-images` → [make 안내 1.0.3절](make.md#103-브라우저-컨테이너-사람만-wsl-h-129--h-42) | 없음 | [5절][h5] |
| 8 | H-130 | browser 행 사이트 값 PR | `sources.yaml` | 없음 | [5절][h5] |
| 9 | H-131 | `features`에서 `-playwright`를 지우고 배포 → browser 행 표본 수집 | `make deploy STACKS="RqaIngest"` | 호출당 | [5절][h5] |
| 10 | H-132 | 짧은 HTML 재렌더링(`rendered_again`) | summary | 없음 | [5절][h5] |
| 11 | H-170 | (**선택**) Harness 1회 배포 시험. 실패하면 두 `-c`를 빼고 다시 배포 | `CDK_CTX`에 `-c layers=base,aurora,kb,agent,ingest,web,obs,harness`, `features`에 `+harness` → `make deploy STACKS="RqaAgent RqaIngest"`([make 안내 1.0.4절](make.md#104-harness-수집-보완-사람만-wsl-h-170--h-42)) | 호출당 | [5절][h5] |
| 12 | H-171 | (선택) Harness 모델 ID·관리형 Browser ARN | 11번 때 | — | [5절][h5] |
| 13 | H-172 | (선택) AI 보완 실사이트 결과 대조 | summary "AI 보완" 절 | 호출당 | [5절][h5] |
| 14 | H-166 | 주기·건수 시작값(weekly·FDA 15건·03:00) 판단 | — | 없음 | [5절][h5] |
| 15 | H-43 | (**선택**) Scheduler 켜기. 비용을 잰 뒤에만 | Cost Explorer → `make resume SCHEDULER=on` | **켜 두면 계속** | [5절][h5] |

- Scheduler는 `v0.2.0` 조건이 아니다. 켜지 않으면 "꺼짐 유지"로 H-43을 닫는다.

### 3-2 파싱·OCR (Q06·Q07)

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-102 | 스캔 쪽 섞인 PDF 1건 적재 → `_ocr/textract.json`, 재파싱 때 Textract 호출 0(✔ 신호) | 적재 1회 | [5절][h5] |
| 2 | H-103 | OCR 분기 실행 이력 이벤트 수(25,000 절반 아래) | SF 콘솔 | [5절][h5] |
| 3 | H-104 | OCR 신뢰도 시작값 80 | `ocr_low_conf` 비율 | [5절][h5] |
| 4 | H-44 | 파싱 골든셋 7건 검수 → `verified` | `tests/golden/parse/` | [5절][h5] |

### 3-3 적재·그래프 (Q08·Q09·Q10)

비용: 호출당(비교 모델·G3 가드·kg-propose Haiku/Sonnet).

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-109 | compare 모델(SSM `/rqa/models/compare`) | Map B Lambda 로그 | [5절][h5] |
| 2 | H-110 | Map B 동시성·스로틀 | 판 2개 이상 문서로 적재 | [5절][h5] |
| 3 | H-111 | Map B·GR-03 시작값 | `props.sim` 분포 | [5절][h5] |
| 4 | H-112 | Q08 배포 확인(`change_type`) | 판 2개 문서 1건 | [5절][h5] |
| 5 | H-113 | 다시 비교한 쌍의 옛 행을 R10까지 둘지 판단 | — | [5절][h5] |
| 6 | H-147 | 개정 알림 SNS `rqa-revision`에 이메일 구독 → 메일 1통 | SNS 콘솔 | [5절][h5] |
| 7 | H-148 | G3 가드 배포·호출 확인 | `rqa-guard-lambda` 로그 | [5절][h5] |
| 8 | H-149 | G3 시작값(배치 글자 수·호출 상한) | — | [5절][h5] |
| 9 | H-150 | `LOAD_HELD`와 `allow_shrink` 해제 1회 | 실행 입력 `{"manifest_key": "…", "allow_shrink": "<사유>"}` | [5절][h5] |
| 10 | H-151 | 사이드카만 바뀐 판 재임베딩 여부·스모크 자리 판단 | `Done.kb` | [5절][h5] |
| 11 | H-152 | 무효화 실제 1회 | `action: invalidate` 매니페스트 | [5절][h5] |
| 12 | H-156 | Q10 배포 확인(SSM `kg_propose`·`kg_verify`, Glue `rqa-glue-kg-propose`) | 2-2에서 배포됨, 확인만 | [5절][h5] |
| 13 | H-154 | `kg/reg_vocab.yaml` 검토 PR | — | [5절][h5] |
| 14 | H-155 | `kg/topics.yaml` 검토 PR | — | [5절][h5] |
| 15 | H-157 | kg-propose 표본 실행 | Glue `--doc_ids A,B` | [5절][h5] |
| 16 | H-158 | Q10 첫 적재 확인(`kg/presence.json`) | 적재 1회 | [5절][h5] |
| 17 | H-153 | `REFERENCES`·`ABOUT` 표본 판정 | `uv run python eval/kg_sample.py draw …` → `score …` | [5절][h5] |
| 18 | H-45 | 알림·표본 판정 묶음(6번 메일 + 17번 판정) | — | [5절][h5] |

### 3-4 에이전트 (Q11~Q14)

| # | H | 할 일 | 명령 | 비용 | 원문 |
| --- | --- | --- | --- | --- | --- |
| 1 | H-117 | 0050 적용 확인(S0에서 이미 적용) | Query Editor: `meta.clause.codes`·`clause_codes_gin` | 없음 | [5절][h5] |
| 2 | H-114 | 도쿄 Rerank 1회(`score_source: rerank`) | Runtime 질문 1개 | 호출당 | [5절][h5] |
| 3 | H-115 | 리랭크 앞뒤 r@5 실측 | `make eval-rerank SPLIT=dev YES=1` | 호출당 | [5절][h5] |
| 4 | H-116 | τ·리랭크 질의 언어 정하기 | 3번 결과로 | 없음 | [5절][h5] |
| 5 | H-120 | 0060 적용(`rqa_logwriter` INSERT만) | Query Editor | 없음 | [5절][h5] |
| 6 | H-122 | Q12 질문 점검 5문항 | `python -m agent.cli ask …` 또는 웹 | 호출당 | [5절][h5] |
| 7 | H-123 | Runtime 안 Strands Graph `stage` 순서 | Runtime 로그 | 없음 | [5절][h5] |
| 8 | H-177 | `features`에서 `-gateway,-policy,-tool_lambdas`를 지우고 배포 → Gateway·Policy 확인 | `npx cdk diff RqaAgent $CDK_CTX` → `make deploy STACKS="RqaAgent"` | 호출당 | [5절][h5] |
| 9 | H-178 | `rqa_role` claim 경로. 전부 FORBIDDEN이면 `features`에 `+pretoken_lambda` → `make deploy STACKS="RqaData"` | 질문 1건 | 적음 | [5절][h5] |
| 10 | H-179 | Q13 수용 확인(영향도 질문·Cedar 거부 3건·도구 10종) | 웹 + MCP 클라이언트 | 호출당 | [5절][h5] |
| 11 | H-135 | `features`에서 `-memory,-guardrails`를 지우고 배포 → G1·G2 3문항 | `make deploy STACKS="RqaAgent"` → `python -m agent.cli ask …` | 호출당 | [5절][h5] |
| 12 | H-136 | Memory 첫 배포(같은 대화 두 질문) | 웹 | 호출당 | [5절][h5] |
| 13 | H-137 | 가드·메모리 IAM, Memory 역할을 이름 붙은 역할로 바꿀지 판단 | Runtime 로그 | 없음 | [5절][h5] |
| 14 | H-139 | 장기 기억에 인용문·답 본문이 없음 | 웹 + Memory 콘솔 | 없음 | [5절][h5] |

- H-121(토큰 예산)·H-138(정상 질문 차단 0)은 골든셋 전체 실행이 필요해 4단계에서, H-140(M2M은 Memory 건너뜀)은 `eval.yml`이 필요해 7단계에서 한다.

### 3-5 웹 (Q15·Q19)

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | — | 최신 SPA로 웹 재배포 | `cd web/spa && npm ci --ignore-scripts && npm run build` → `make deploy STACKS="RqaWeb"` | — |
| 2 | H-191 | 2차 화면 8개 한 번씩 + `RqaWeb` 순환 의존 경고 3건이 배포를 막지 않는지 | 브라우저 | [5절][h5] |
| 3 | H-46 | 화면별 E2E·접근성 메모·패턴 승인 | 브라우저 | [5절][h5] |
| 4 | H-193 | 패턴 승인 → `.patch` → PR → 메모 결정 | `git apply <받은 파일>.patch` | [5절][h5] |
| 5 | H-194 | 경로 `site_code`를 출처 코드로 받는 것이 괜찮은지 판단 | — | [5절][h5] |
| 6 | H-196 | 관리 화면에 모든 사용자 목록이 필요한지 판단 | — | [5절][h5] |
| 7 | H-192 | 검토함 재처리 매니페스트 초안으로 적재 1회 | 적재 CLI | [5절][h5] |
| 8 | H-101 | (3-0 이어서) `review/same_label/…` 90일 삭제 방법 정함 | — | [5절][h5] |
| 9 | H-190 | 수집 검토 줄 7일 한계(2차 배포 뒤 **한 달 관찰**, 릴리즈를 막지 않음) | 수집 요약 `review` 대 `review.item` | [5절][h5] |

### 3-6 평가 준비 (Q16·Q17)

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-141 | promptfoo 버전 고정·`rqa_test` 전용 KB 소스에 가짜 조항 12개 | `RQA_INJECTION_MODE=aws PROMPTFOO_PYTHON="$(uv run which python)" npx promptfoo@<고정 버전> eval -c eval/promptfoo-injection.yaml` | [5절][h5] |
| 2 | H-47 | 인젝션 평가(스크립트 렌더 없음·지시 안 따름) | 1번 실행 결과 | [5절][h5] |
| 3 | H-188 | CI에서도 promptfoo를 돌릴지 판단 | — | [5절][h5] |
| 4 | H-144 | 개정 P/R 정답(식약처 신구조문 대비표)을 만들지 판단 | — | [5절][h5] |
| 5 | H-183 | `features`에서 `-oidc_ci`를 지우고 `-c github_repo=<owner/repo>`를 더해 배포 → OIDC 역할 2개·M2M 클라이언트 | `make deploy` | [5절][h5] |

### 3-7 관찰 (Q18)

비용: 적음(알람 4개·대시보드). 끄지 않는다(5단계 H-50에 필요).

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-159 | `CDK_CTX`에 `-c alarm_email=<메일>` → 배포 → 구독 확인 메일 승인 | `make deploy STACKS="RqaObservability"` | [5절][h5] |
| 2 | H-161 | SF 실행 로그·X-Ray | 수집·적재 SF 1회 | [5절][h5] |
| 3 | H-162 | 0120 적용·하루 한도(429)·깨어나는 중(503) | Query Editor + 웹 | [5절][h5] |
| 4 | H-164 | AG-17 로그 칸·`RQA` 지표·대시보드 값 | 질문 몇 개 | [5절][h5] |

## 4단계 — 평가·기준선

비용: **호출당, 이 순서표에서 가장 큼**(dev·test × ko·en + all). 각 실행은 먼저 호출 수만 보이고 멈춘다. Budgets 50 USD 알림이 오면 멈춘다.

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-142 | dev·test 지표 보고서(언어별 2회씩) | `make eval-qa SPLIT=dev YES=1`(`--lang ko`·`en`) · test도 같게 → `make eval-report RUNS="<ko run_id> <en run_id>" MD=eval/out/report.md` | [5절][h5] |
| 2 | H-121 | 1번 실행으로 요청당 토큰 평균 → `agent.max_tokens_total` | `app.query_log` | [5절][h5] |
| 3 | H-138 | 골든셋 전체에서 정상 문항 가드 차단 0 → `grounding_enforce` 켤지 | `make eval-qa SPLIT=all YES=1` | [5절][h5] |
| 4 | H-143 | 기준 실행 `eval/baselines/qa_{all,dev,test}.json` 커밋 PR | `eval.store.baseline_record` | [5절][h5] |
| 5 | H-92 | 4번의 `qa_all.json`으로 함께 닫기(같은 파일. 1차 `jq` 방식 대신 Q16 경로를 추천) | — | [4절][h4] |

- H-49(`eval.yml` 배포 후 평가)는 워크플로가 `main`에서만 돌아(`if: github.ref == 'refs/heads/main'`) 릴리즈 뒤 [7단계](#7단계--릴리즈-뒤-main에서만-되는-것)로 옮겼다.

## 5단계 — 운영 시험 H-50

비용: 적음. 단, 3번은 **데이터를 지우고 다시 만든다**(반출이 먼저 끝나야 함).

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-160 | 알람 1회 발생(잘못된 매니페스트 등) → 5분 안에 `ALARM`·메일 | — | [5절][h5] |
| 2 | H-163 | `make export-full` 1회(표별 건수 대조) | `make export-full` | [5절][h5] |
| 3 | H-74 | 반출·복원 연습 | `make export` → `make down-all` → `make deploy` → `RQA_EXPORT_DIR=~/rqa-export/<id> make restore` → KB 수집 1회 → `make user` | [4절][h4] |
| 4 | H-50 | 1·3번이 되면 `[x]` → `v0.2.0` 조건 충족 | — | [5절][h5] |

- 3번 뒤에는 Cognito 사용자·CloudFront 주소·SSM 값이 새로 생긴다(D-100). 웹 주소는 `make outputs`로 다시 본다.
- 끝나면 `make pause`.

## 6단계 — 릴리즈 v0.2.0

조건([`14-delivery-plan.md`](../../agent-docs/design/14-delivery-plan.md) 3.3절): Q01~Q19 전부 머지(됨) + H-50 `[x]`. 이 순서표 기준으로 DN-74도 정해져 있어야 한다.

절차([`CONTRIBUTING.md`](../../CONTRIBUTING.md) 5절 그대로):

1. 사람 → 에이전트: Claude Code 세션에서 **"v0.2.0 릴리즈 준비"**라고 지시한다.
2. 에이전트: `chore/release-v0.2.0` 브랜치(클라우드 세션이면 세션 브랜치, PR 제목 접두 `chore`)에서
   - `CHANGELOG.md` "미배포" → `## [0.2.0] - YYYY-MM-DD`("1차(P00~P08) 포함, v0.1.0은 내지 않음" 한 줄, D-173)
   - 매니페스트 버전(루트 `pyproject.toml` `version` 등)을 `0.2.0`으로
   - → `develop` 대상 PR. 정상 신호: CI `policy`·`pr-rules`·`build-test`·`py39`(+`pg`·`web`) 초록
3. 사람: PR을 읽고 머지 지시(Merge commit).
4. `develop` → `main` PR, 제목 **`release: v0.2.0`**, Merge commit(사람이 열거나 에이전트에게 지시, 머지는 사람 지시).
5. 사람(로컬, 세션 프록시는 태그 push를 막을 수 있음 — H-52와 같음):

   ```bash
   git fetch origin
   git tag -a v0.2.0 <main의 release 머지 커밋> -m "v0.2.0"
   git push origin v0.2.0
   ```

6. GitHub → Releases → `v0.2.0` 태그로 새 릴리즈 → "Generate release notes"(자동 노트) → 게시.

- 정상 신호: Tags·Releases에 `v0.2.0`, `main`이 `develop`의 release 머지를 가리킴.
- 태그는 옮기거나 지우지 않는다. 잘못됐으면 `v0.2.1`.

## 7단계 — 릴리즈 뒤 (`main`에서만 되는 것)

`cd.yml`·`eval.yml`은 `main`에서만 돈다. 그래서 이 묶음은 6단계 4번(`main` 머지) 뒤에야 할 수 있다. `v0.2.0` 조건은 아니다.

| # | H | 할 일 | 명령 | 원문 |
| --- | --- | --- | --- | --- |
| 1 | H-184 | 환경 `rqa-deploy`(필수 승인자·`main`만)·환경 secret 6개·저장소 secret `AWS_EVAL_ROLE_ARN` | GitHub Settings | [5절][h5] |
| 2 | H-48 | CI/CD 준비 묶음(OIDC 역할은 3-6 H-183, 설정은 1번) | — | [5절][h5] |
| 3 | H-185 | `cd.yml` 첫 실행 → 승인 → `cdk deploy --all` 성공. 끝나면 WSL에서 `make resume` | Actions → cd → Run workflow(`main`) | [5절][h5] |
| 4 | H-49 | `eval.yml` 수동 실행 `--target runtime` 1회(게이트 미달이면 실패) | Actions → eval → Run workflow | [5절][h5] |
| 5 | H-186 | M2M 토큰으로 Runtime·Gateway 호출(4번 실행) | 4번 로그 | [5절][h5] |
| 6 | H-187 | 평가 역할 권한 충분성(`AccessDenied` 없음) | 4번 로그 | [5절][h5] |
| 7 | H-140 | M2M 평가는 Memory를 건너뜀 | `query_log.answer_basis.memory.enabled = false` | [5절][h5] |

## 상시·범위 밖

| H | 언제 | 원문 |
| --- | --- | --- |
| H-17 | 작업 카드마다(3차에도): 계획 승인 → 구현 지시 → PR 확인 → 머지 지시 | [4절][h4] |
| H-133 | Playwright를 올릴 때마다: 이미지 digest와 `playwright==` 핀을 같은 PR에서 | [5절][h5] |
| H-51 | 3차·실험(R·X) 시작 전. `v0.2.0` 범위 밖 | [6절][h6] |

## H-번호 대조

[`HANDOFF.md`](../../HANDOFF.md) 0.1~6절의 열린 H 165개가 이 문서에 모두 있다(H-51은 범위 밖으로). 문서를 고친 뒤 확인:

```bash
for h in $(grep -oP '^- \[ \] \*\*\KH-\d+' HANDOFF.md); do
  grep -qP "\b$h\b" docs/guide/deploy-check.md || echo "빠짐: $h"
done
```

- 정상 신호: 아무것도 출력되지 않음.

| 단계 | H-번호 |
| --- | --- |
| 0단계 | H-52 · H-53 · H-03 · H-18 · H-04 · H-05 · H-06 · H-12 · H-16 · H-62 · H-67 · H-75 · H-82 · H-88 · H-89 · H-195 · H-14 · H-10 |
| 1단계 | H-54 · H-19 · H-23 · H-20 · H-22 · H-21 · H-76 · H-70 · H-91 · H-102 · H-24 · H-61 · H-25 · H-26 · H-28 · H-81 · H-86 · H-189 |
| 2단계 | H-39 · H-58 · H-57 · H-59 · H-71 · H-87 · H-60 · H-33 · H-97 · H-63 · H-27 · H-29 · H-68 · H-96 · H-30 · H-65 · H-64 · H-31 · H-69 · H-73 · H-108 · H-72 · H-126 · H-32 · H-95 · H-74 · H-77 · H-78 · H-83 · H-79 · H-80 · H-34 · H-84 · H-35 · H-85 · H-13 · H-36 · H-94 · H-90 · H-37 · H-38 · H-93 · H-40 · H-41 |
| 3단계 | H-101 · H-42 · H-100 · H-98 · H-99 · H-197 · H-165 · H-129 · H-130 · H-131 · H-132 · H-170 · H-171 · H-172 · H-166 · H-43 · H-103 · H-104 · H-44 · H-109 · H-110 · H-111 · H-112 · H-113 · H-147 · H-148 · H-149 · H-150 · H-151 · H-152 · H-156 · H-154 · H-155 · H-157 · H-158 · H-153 · H-45 · H-117 · H-114 · H-115 · H-116 · H-120 · H-122 · H-123 · H-177 · H-178 · H-179 · H-135 · H-136 · H-137 · H-139 · H-191 · H-46 · H-193 · H-194 · H-196 · H-192 · H-190 · H-141 · H-47 · H-188 · H-144 · H-183 · H-159 · H-161 · H-162 · H-164 |
| 4단계 | H-142 · H-121 · H-138 · H-143 · H-92 |
| 5단계 | H-160 · H-163 · H-50 |
| 7단계 | H-184 · H-48 · H-185 · H-49 · H-186 · H-187 · H-140 |
| 상시·범위 밖 | H-17 · H-133 · H-51 |

- 두 단계에 걸친 것(앞 단계에서 준비, 뒤 단계에서 ✔): H-24(1 → 2-1) · H-28(1 → 3-1) · H-87(2-1 → 2-7) · H-74(2-5 반출 → 5단계 복원) · H-91(1 → 2-8) · H-102(1 → 3-2) · H-101(3-0 → 3-5).

[h01]: ../../HANDOFF.md#01-리포-분리-마무리-d-105
[h1]: ../../HANDOFF.md#1-리포-시작
[h2]: ../../HANDOFF.md#2-내-pc-준비
[h3]: ../../HANDOFF.md#3-개발-시작-전
[h4]: ../../HANDOFF.md#4-1차-p00p09
[h5]: ../../HANDOFF.md#5-2차-q01q19
[h6]: ../../HANDOFF.md#6-3차실험-r01r19--x
