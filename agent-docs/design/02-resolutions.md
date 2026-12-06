# 02 판정 통합

> 받은 설계 묶음 v10에서 무엇을 그대로 따르고 무엇이 달라지는지를 한 곳에 모은다: 우선순위 사슬, 개인 프로젝트 덮어쓰기, 검토 판정 21개, 받은 판단 A~E의 최종 답, 1차 임시 예외의 해소 작업, 리포 정책 차이, 받은 문서끼리 어긋난 곳을 푼 기록.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 판정 순서(사슬)와 읽는 법 · 받은 13의 모든 항목이 기준선에서 갖는 최종 값 · 받은 12의 21개 판정과 반영 문서 · 받은 판단 A~E의 최종 상태 · 1차 임시 예외 → 2차 해소 작업(Qnn) · 리포 정책과 다른 곳·공개용 치환 · 읽지 않는 전제 · 받은 문서 표기를 읽는 법 · 받은 문서끼리 어긋난 곳과 푼 값 | ID·이름 규칙(→ `00-conventions.md`) · 요구·범위 본문(→ `01-requirements.md`) · 구성·스택·폴더(→ `03-architecture.md`) · ID·S3·테이블·KB 메타데이터(→ `04-data-model.md`) · JSON 계약·CSV 18칸·SSE·도구·API(→ `05-contracts.md`) · 수집·날짜(→ `06-collect-dates.md`) · 파싱·적재(→ `07-parse-ingest-kb.md`) · 그래프(→ `08-graph.md`) · 검색·에이전트(→ `09-retrieval-agent.md`) · 웹(→ `11-web.md`) · 평가(→ `12-eval.md`) · 인프라·보안·운영(→ `13-infra-security-ops.md`) · 작업 단위 카드(→ `14-delivery-plan.md`) |

근거: 받은 00 §1·§4·§5·§7 · 받은 `_brief.md` §3~§6 · 받은 12 #1~#21 · 받은 13 §1~§8 · 받은 14 §0·§1·§3 · 받은 판단(`DECISIONS_FOR_DONGRYUL.md`) 0절·A~E절 · 받은 P00·P09·P10 · 받은 prompts/README §2·§3·§6 · 받은 01 §3 · 받은 05 §2.2·§3.1·§3.4·§5.3·§6.1·§7 · 받은 06 §8·§13·§15 · 받은 07 §8·§13·§17 · 받은 09 §12 · 받은 10 §4·§8·§9 · 받은 11 §1·§3·§12 · 받은 kickoff(`CLAUDE_draft.md`·`START_PROMPT.md`) · 받은 aidlc-v1 README · `inputs/README.md` 2·3절 · `AGENTS.md` · `CONTRIBUTING.md` · D-013~D-021

이 문서에서 "받은 판단"은 `DECISIONS_FOR_DONGRYUL.md`, "받은 12"는 `12_rulings.md`, "받은 13"은 `13_personal_overrides.md`, "받은 14"는 `14_phase3_and_experiments.md`를 뜻한다. "동률"은 이 리포의 사람(1인)이다. "0절 답"은 받은 판단 0절의 답이다.

## 0. 한눈에

| 항목 | 값 |
| --- | --- |
| 사슬 | 리포 정책 → 받은 13 → 받은 14 → 받은 판단 0절 → 받은 12 → 받은 03·04·05 → 나머지(06~11·prompts) |
| 기준선과 받은 문서 | 기준선이 먼저. DDL·JSON Schema 전문은 받은 03·04 글자 그대로. `contracts/`·`db/migrations/` 코드가 생기면 그 코드가 정본 |
| 범위 | 1차(P00~P09) + 2차(Q01~Q19) 전부, 그다음 3차(R01~R19). 1차·2차는 만드는 순서이고 최종 상태는 2차. 실험 X01~X44는 선택 |
| 사람·일정 | 전부 동률(1인). 날짜 없음(받은 문서의 날짜 붙은 확인 = 그 작업 단계에서 확인) |
| 판정 21개 | 모두 반영. 받은 12 #17(AI-DLC 버전)은 대체(a는 AI-DLC를 쓰지 않음, D-105). 받은 12 #20·#21은 받은 판단 B11·B12(추천대로)로 확정 |
| 받은 판단 A~E | 확정: 받은 판단 A1~A5·A9~A11, 받은 판단 B1~B13·B15~B18, D절 일부 · 해당 없음: 받은 판단 A6~A8·A12, 받은 판단 B14, 받은 판단 C7·C10, D절의 미팅 질문 · 배포해서 확인: 받은 판단 C1~C6·C8·C9(4절) |
| 1차 임시 예외 | 받은 12 #6·#12~#15와 받은 판단 B4~B7·B10·B12·B18의 해소 작업이 모두 정해졌다(5절). Trail 버킷 SSE-S3만 2차 최종에도 그대로 둔다(D-086) |
| 어긋난 곳 | 받은 문서끼리 어긋나 사슬만으로 안 풀리던 것 42건을 풀었다(9절). 반영한 결정은 10절 |
| 남은 사람 결정 | 없음. DN-14 · DN-71 · DN-72는 D-099 · D-100 · D-101로 닫혔다(10절) |

## 1. 우선순위 사슬과 읽는 법

### 1.1 사슬

위가 우선이다. 위 문서가 답한 것은 아래 문서와 달라도 위를 따른다.

| 순위 | 문서 | 정하는 것 | 비고 |
| --- | --- | --- | --- |
| 1 | 리포 정책: `AGENTS.md` · `CONTRIBUTING.md` · `inputs/README.md` 2·3절 · `agent-docs/DECISIONS.md` | 위치·브랜치·커밋·PR·머지·공개 리포·승인 장치·보고 4칸 · 확정한 결정(D-nnn) | 6절에 차이표 |
| 2 | 받은 13 개인 프로젝트 덮어쓰기 | 범위·사람·일정·도구·계정·저장소·입력 목록·AI-DLC v2·정책 답·비용 | 이 문서 2절. 단 §5의 설치·파일 이름·브랜치는 1순위로 다시 바뀜 |
| 3 | 받은 14 3차와 실험 | 3차 R01~R18, 실험 X01~X40, 3차 순서 | 받은 14는 스스로 "13 바로 다음"이라 적음. R19·X41~X44와 순서 조정은 1순위(D-091·D-092·D-098) |
| 4 | 받은 판단 0절 | A~E의 최종 답 | 0절 아래의 A~E 본문 표는 원래 질문·추천이라 0절에 진다 |
| 5 | 받은 12 검토 판정 | 문서끼리 다를 때 21개 판정 | 받은 `_brief.md`·받은 00 §1은 "문서끼리 다르면 12가 우선"이라 적음 |
| 6 | 받은 03·04·05 | 계약·ID·경로·키·테이블·스키마(03·04) · 리소스·역할 이름(05) | 받은 00 §1: 다른 문서와 다르면 03·04 |
| 7 | 나머지 | 받은 00·01·02·06~11 · `_brief.md` · prompts · reference · setup · golden · aidlc-v1 · kickoff | 이 안의 순서는 1.3절 |

### 1.2 기준선과 받은 문서

| 규칙 | 내용 |
| --- | --- |
| 먼저 읽는 것 | 작업 단위(P0N·Qnn·Rnn)를 시작할 때(계획, `AGENTS.md` 6절 ①) 기준선이 첫 입력이다. 받은 문서보다 먼저 읽는다(D-018) |
| 계약 본문 | DDL·JSON Schema 전문은 기준선에 옮기지 않는다. 기준선은 이름 + 핵심 필드 표 + 받은 문서 절 포인터만 쓴다. 전문은 받은 03·04 글자 그대로 |
| 코드가 생기면 | `contracts/*.schema.json`·`db/migrations/*.sql`이 생긴 뒤에는 그 코드가 정본(받은 문서는 참고) |
| 기준선끼리 어긋나면 | ID·S3 경로·레지스트리 속성·테이블·`clause_key` 문법은 `04-data-model.md`(받은 03·04를 옮긴 것), 오류 코드 표(HTTP·SSE)는 `05-contracts.md`가 정본이고 영역 문서는 그 이름을 쓴다(D-102) |
| 기준선 고침 | 기준선이 유일한 정본(D-105). 다르게 정해지면 새 D-번호와 함께 같은 PR에서 기준선을 고친다 |
| 받은 문서 | `inputs/`는 고치지 않는다. 바뀐 판을 받으면 `_MMDD`를 붙여 새로 넣고 옛 판은 `archive/inputs/…`로 `git mv` |
| 계약 변경 | ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸은 덧붙이기만. 바꿔야 하면 코드를 쓰지 않고 멈춘다 → `DECISIONS-NEEDED.md`에 `DN-nn` |
| 문서끼리 어긋남 | 사슬로 정해지면 사슬대로 쓰고 보고의 "설계와 다르게 한 곳"에 적는다. 사슬로 안 정해지면 근거와 추천으로 정해 `D-nnn`을 받고 9절에 한 줄 남긴다. 돈·법적 판단·개인 값·계약을 바꾸는 선택만 `DN-nn`으로 올린다(`00-conventions.md` 9절, D-019) |
| ID·이름 | 결정·요구·작업·조각·받은 번호를 부르는 법은 `00-conventions.md`(D-020) |

### 1.3 7순위 안의 순서

받은 00 §5·받은 prompts/README §6을 합친 것이다.

| 무엇이 다른가 | 따를 문서 |
| --- | --- |
| 범위(1차·2차·3차) | 받은 `_brief.md` §3과 받은 01. 3차는 받은 14 |
| 계약·이름(ID·경로·키·테이블·스키마·도구·API·CSV) | 받은 03·04 |
| 리소스·역할 이름 | 받은 05 |
| 폴더·모듈 이름 | 받은 02 |
| 그 밖 | 그 영역 문서(받은 06~11). 영역 문서와 세션 지시문(prompts)이 다르면 영역 문서 |

## 2. 개인 프로젝트 덮어쓰기 적용표 (받은 13)

받은 13에 없는 것은 v10 그대로다. 아래는 받은 13의 모든 항목이 기준선에서 갖는 최종 값이다.

### 2.1 §1 한눈에

| 항목 | 받은 v10 원문 | 기준선 최종 값 | 반영 문서 |
| --- | --- | --- | --- |
| 범위 | 1차(한 사이클) → 2차는 나중 | 1차 + 2차 전부(최종 상태 = 2차). 3차는 받은 14가 R01~R18로 정했고 R19를 더했다(D-091) | `01-requirements.md` · `14-delivery-plan.md` |
| 사람 | 동률 + DB·ETL 담당 + 기획자 | 전부 동률(1인). 역할·담당 배정은 쓰지 않음 | `01-requirements.md` · `14-delivery-plan.md` |
| 일정 | 날짜가 붙은 일정 | 날짜 없음. 날짜 붙은 확인은 "그 작업 단계에서 확인" | 모든 문서 |
| 개발 도구 | 리허설 Claude Code, 현장 AI-DLC v1 + Kiro | Claude Code만(클라우드 세션·로컬). AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포). 흐름은 `AGENTS.md` 6절(D-106). Kiro 안 씀 | `03-architecture.md` · `14-delivery-plan.md` |
| 계정 | 리허설 계정 → 해커톤 계정 | 개인 AWS 계정 1개(크레딧). 설정은 `inputs/setup/aws_setup.md`. 에이전트는 AWS 호출·배포 안 함 | `13-infra-security-ops.md` |
| 저장소 | 비공개 추천 | 공개(public) — 2.2절 | `03-architecture.md` · `13-infra-security-ops.md` |
| 입력 목록 | 원본 247행 CSV, `site_code = REF…` | `config/targets_public.csv` 247행, `site_code = PUB-{출처}-{nnn}` — 2.3절 | `06-collect-dates.md` |
| 결과 CSV `ref_enfc`·`diff_vs_ref` | 평가 때 참조 목록으로 채움 | 18칸 계약은 그대로, 항상 빈 값(17·18칸) | `05-contracts.md` · `06-collect-dates.md` · `12-eval.md` |

### 2.2 §2 공개 저장소 규칙 6개

| 받은 13 §2 번호 | 받은 13 규칙 | 기준선 최종 값 | 반영 문서 |
| --- | --- | --- | --- |
| 1번 | 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일 커밋 금지. 예시 계정은 `111111111111`만 | 같다. 단 예시 계정은 리포 정책대로 `111111111111`·`123456789012` 두 값(`AGENTS.md` 3, D-017). 조직 이름·비밀값·비공개 데이터도 금지(`AGENTS.md` 7) | `13-infra-security-ops.md` |
| 2번 | `cdk.context.json`·`cdk-outputs.json`·`.env*`·`*.pem`·`aidlc.settings.local.json`·`.claude/settings.local.json` 커밋 금지 | 같다. `*.local.json` 전부 커밋 금지(`AGENTS.md` 7). Claude Code 권한 초안은 개인 `.claude/settings.local.json`에만 둔다(D-023) | `13-infra-security-ops.md` |
| 3번 | gitleaks를 P00 PR 검사부터 | CI `policy`에 gitleaks v8.30.1이 이미 있다(D-017). P00은 빌드·테스트 잡만 더한다 | `13-infra-security-ops.md` · `15-test-strategy.md` |
| 4번 | 조직·고객 이름, 기존 시스템·테이블 이름, 비공개 데이터·코드 금지 | 같다 | `13-infra-security-ops.md` |
| 5번 | `raw/`·`parsed/`·`curated/`는 S3에만. 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만 | 같다 | `04-data-model.md` · `15-test-strategy.md` |
| 6번 | GitHub Actions에 장기 키 없음(OIDC만, Q17) | 같다. 배포 워크플로는 OIDC 역할 + 수동 실행 + 승인 환경(D-088) | `13-infra-security-ops.md` |

### 2.3 §3 입력 목록·fetch 값

| 항목 | 받은 13 값 | 기준선 최종 값 |
| --- | --- | --- |
| `config/targets_public.csv` | 247행 전체. 칸 11개: `site_code, url, source, stratum, category, title, kind, doc_type, fetch, dup_of, note` | 같다 |
| `config/s1_sample.csv` | 첫 실행 표본 50행(국내 12 · 해외 38). 위 칸 + `pick, pick_reason` | 같다(고치지 않는다). 첫 실행 입력은 여기에 `config/golden_docs.csv` 24행을 합친 64행(D-031). 29건 축소안(받은 12 #5)은 선택지로 남는다 |
| `config/targets_notes.md` | 사이트 유형 확인 결과와 주의점 | 같다 |
| `site_code` | 행마다 다름. 받은 12 #4의 `REF…` 꼴 대신 `PUB-…` | `PUB-{출처}-{nnn}` |
| `source` 값 | `LAW·MFDS·FDA·EMA·ICH·WHO·EC·OTH-{AU,CA,PH,SA,MX,MY,CN,ASEAN}`. `OTH-ASEAN`은 나라가 아니지만 같은 규칙 | 같다. 값은 수집 목록 그대로 쓰고 관할 묶음은 `config/agency_groups.yaml`(D-030) |
| `kind`·`fetch`·`dup_of` | 초안. 수집 코드는 시작값으로 쓰고, 실제 응답 판정이 다르면 실제 값을 쓰고 `docs/worklog.md`에 남김 | `kind`는 입력·`docs[]` 값을 그대로 쓰고 응답으로 재분류하지 않는다. 재분류는 사람이 PR로(D-034). 입력 `fetch` 값은 설명에서 `fetch_route`라 부른다(D-032). 기록은 `docs/worklog.md`(D-024) |
| `fetch` 값 7개 | `api_law` · `api_admrul` · `http` · `hub_match` · `hub_search` · `browser`(Playwright, Q03) · `manual`(손으로 받아 `manual_put.py`) | 같다. 1차에 자동으로 받는 것은 `api_law`·`api_admrul`·`http`뿐이고 나머지는 `BLOCKED` → 손으로 받는 파일(D-029) |
| `eval/sample_s1.py` | 그대로 만들되 입력은 `targets_public.csv`. `s1_sample.csv`와 같은 결과인지 대조하는 테스트. must 목록은 `pick=must` 행 | 같다. 인자는 `--input`·`--must config/s1_must.csv`·`--swap`·`--per-site`(D-033) |

### 2.4 §4 범위 전부 — 만드는 순서

| 항목 | 받은 13 값 | 기준선 최종 값 |
| --- | --- | --- |
| 순서 1 | P00 → P01 → (P02 → P03) ∥ P04 → P05 → P06 → P07 · P08 | P00 → P01 → P02 → (P03 ∥ P04) → P05 → P06 → P07 · P08 → P09. P04는 P02의 `raw/`·`.meta.json`·`sources.yaml`·레지스트리 판 항목을 읽는다(D-102). 병렬은 다른 폴더만 건드리는 작업끼리(P03∥P04, P07∥P08, 받은 prompts/README §1). 기본은 직렬 |
| 순서 2 | Q01 → Q19 (의존 순서) | 같다. 의존이 우선이고 의존을 어기지 않는 재배열은 결정 없이 가능(D-071) |
| 1차·2차 구분 | 만드는 순서로만 씀. 최종 목표는 2차까지 다 들어간 상태 | 같다 |
| CDK `phase` context | P01~P08 동안 `1`, Q 항목을 시작하면 `2`. 기능 스위치는 받은 05 §2.2 그대로 | 같다. 기본을 `2`로 올리는 것은 처음 시작하는 Q PR(D-102). 3차는 `2`를 유지 |
| 1차 임시 예외 | 받은 12 #6·#12·#13·#14·#15, 받은 판단 B4~B7은 해당 Q 항목에서 2차 형태로. 계약은 덧붙이기만 | 5절에 작업별로 풀었다 |
| Q05(Harness) | 날짜가 붙은 "배포 성공 시에만"은 "CDK 배포를 한 번 해 보고 되면"으로 읽음 | 같다. 안 되면 Harness 제외(받은 05 §8, 받은 결정 수집-R3) |
| Q17 CI/CD | 공개 저장소라 Actions 무료. 배포 워크플로는 OIDC 역할 + 수동 승인 환경 | 같다. `cd.yml`·`eval.yml`은 수동 실행만(D-088). OIDC 역할은 배포·평가 2개 + `sub` 고정까지이고 권한 경계 묶음은 만들지 않는다(D-103). `cd.yml` 배포는 `main`에서만, 사람의 로컬 확인 배포는 `develop`에서도(D-102) |

### 2.5 §5 AI-DLC v2 + Claude Code

| 항목 | 받은 13 값 | 기준선 최종 값(이유) |
| --- | --- | --- |
| 버전 | v2(`awslabs/aidlc-workflows` main, 최신 릴리스) | AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포). v1·Kiro 문서는 참고만 |
| 설치 3줄(설치 스크립트 → `aidlc config --harness claude --mcp none --yes` → `aidlc doctor`) | 첫 세션이 한다 | 하지 않는다. AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포). 옛 설치 안내는 `archive/docs/guide/aidlc-setup.md` |
| 만드는 것 | `.claude/` · `aidlc/` · `aidlc.settings.json` · `.gitignore` 블록. `*.local.json` 제외하고 커밋 | 만들지 않는다. AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포). `.claude/`·`aidlc/` 런타임은 a에서 뺐다 |
| `/aidlc` 시작 시점 | 설치 다음 세션부터 | 해당 없음. AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포) |
| 세션 = intent = 브랜치 = PR | 시작 문구 틀 + 브랜치 `{p0n-이름}` | AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포). 작업 카드 1개 = 브랜치 1개 = PR 1개, 브랜치는 `<종류>/<이름>`(예 `feat/p02-collect`), PR 대상 `develop`. 시작 요청은 `14-delivery-plan.md` 9절(D-106) |
| 계획 크기 | AI-DLC가 고르게 두되 짧은 계획(예 `express`) 권장 | AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포). scope 없이 `AGENTS.md` 6절 ① 칸으로 계획을 짧게 보인다(`14-delivery-plan.md` 9.2절, D-106) |
| 산출물 | `aidlc/`. 받은 문서의 `aidlc-docs/`는 안 씀 | AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포). 산출물 폴더 없음, 받은 `aidlc-docs/`도 안 씀. 기준선이 정본 |
| 프로젝트 규칙 파일 | `aidlc/spaces/default/memory/rqa-project-rules.md`를 첫 세션이 만듦 | AI-DLC 쓰지 않음(D-105, AI-DLC는 b 리포). 규칙은 `AGENTS.md` 한 곳(rqa 규칙 7절, 코드·테스트 8절, D-107) |

### 2.6 §6 정책 답

| 항목 | 받은 13 값 | 기준선 최종 값 |
| --- | --- | --- |
| 받은 판단 A10 손으로 받는 파일 | 대상 = `fetch=manual`(`OTH-CN`·`OTH-ASEAN`) + Q03 전까지의 `fetch=browser` 행. 출처 표기는 `sources.yaml`의 `attribution`·`license` → `.meta.json`. 이용 조건을 확인 못 한 사이트의 원문은 S3에만 두고 저장소·화면 캡처로 내보내지 않음. 로그인·CAPTCHA가 필요하면 받지 않음 | 같다. 1차에는 Q02 전까지의 `hub_match`·`hub_search` 행도 대상이다(D-029, H-27) |
| 받은 판단 A11 robots | Disallow는 예외 없이 `BLOCKED(robots_disallow)`. 예외는 Q02 이후 `robots_override: true` + `reason`을 PR로만 | 같다(`AGENTS.md` 7: 예외는 Q02 이후 사유를 적어 PR로만) |

### 2.7 §7 사람이 할 일

| 할 일 | 받은 13 시점 | 기준선 최종 값 |
| --- | --- | --- |
| AWS 계정·SSO·Bedrock·법령 API 키 | P09 배포 전 | P01 머지 뒤, 첫 배포(단계 S0) 전. Budgets도 이때(D-102). `inputs/setup/aws_setup.md`(H-19~H-22 · H-24) |
| `date_rules` 승인 | P03 PR 리뷰 때. Claude가 출처별 초안(`approved: false`)을 만들고 결과 CSV를 보고 동률이 PR로 `true`. API 필드는 승인 없이 사용 | 같다(H-30) |
| Q&A 골든셋 10~20문항 · 날짜 골든셋 20건 | P08 실행 전. P08은 형식·검사·스크립트만 만들고 수치는 골든셋이 생긴 뒤 | 같다(H-36). 답 없음 문항은 최소 3 · 목표 6~8개(D-070) |
| 손으로 받는 파일 | P02 배포 뒤. 없으면 그 행은 `BLOCKED`로 남음 | 같다. MFDS·ICH 층과 골든 정답 문서를 먼저 받는다(H-27) |

### 2.8 §8 비용

| 항목 | 받은 13 값 | 기준선 최종 값 |
| --- | --- | --- |
| 배포 | 쓰는 날만 배포, 끝나면 `cdk destroy`(받은 05 §6.3). Budgets 알람 먼저 | 쓰는 날만 `make deploy`. 일과 뒤 기본은 `make pause`(Scheduler 끔·웹 Lambda 동시성 0·실행 중 SF 중지, 스택은 전부 남김). 오래 안 쓸 때는 반출 뒤 `make down-all`, `make down`(`RqaWeb`·`RqaIngest`·`RqaAgent`·`RqaObservability` 삭제)은 고장·재설치용(D-093 · D-100). Cognito User Pool·그룹·앱 클라이언트는 `RqaData`에 둔다(D-100). Budgets는 월 20·50·100 USD 알람 3개(받은 aws_setup §1) |
| 모델 | Haiku 위주. Sonnet은 조합 확인 때만, Opus 채점은 골든셋 실행 때만 | 같다. 조합 노드도 Haiku 5.5로 시작해 P08에서 Sonnet 5.5와 한 번 견준다(D-057) |
| Q04·Scheduler | 247건 전체 수집과 Scheduler는 비용을 잰 뒤 켠다. Scheduler 기본은 꺼짐 | 같다(H-43) |
| 상시 비용 후보 | Aurora 저장소·KB, KMS 키, Secrets, CloudTrail 버킷. 배포 뒤 Cost Explorer로 확인 | 같다. 쉬는 동안(`make pause`) 월 4~8 USD 추정, 확인 필요 표에 올림(H-41, D-100) |

## 3. 검토 판정 21개 (받은 12)

받은 12는 "이 표 → 03·04·05 → 나머지"로 우선한다. 기준선에서는 받은 13·받은 판단 0절 아래, 03·04·05 위다. "바뀐 점"은 받은 13·받은 판단 0절이 판정을 바꾼 곳이다.

| 판정 | 주제 | 판정 내용 | 바뀐 점(13·0절) | 반영 문서 |
| --- | --- | --- | --- | --- |
| 받은 12 #1 | `clause_key` 꼴 | `{source}/{doc_id}/{조항 경로}`. 조항 경로는 원문 표기 꼴(`211.100(a)`, `제12조의2`, `부칙/제1조`, `별표1`). 점 문법(`211.100.a`)은 ID가 아니라 검색·평가용 정규화 값 `codes`에만 | 없음(받은 판단 B1 추천대로) | `04-data-model.md` · `05-contracts.md` · `07-parse-ingest-kb.md` |
| 받은 12 #2 | `agency`·`source` 값 | `LAW · MFDS · FDA · EMA · ICH · WHO · EC · OTH-{국가}`. 표본 층은 기타 8곳을 `OTHER` 하나로 | 13 §3이 국가 값을 `AU,CA,PH,SA,MX,MY,CN,ASEAN`으로 적음(받은 판단 B2 추천대로) | `04-data-model.md` · `06-collect-dates.md` |
| 받은 12 #3 | 과거 판의 `doc_status` | KB·`meta.clause`·그래프에서 과거 판도 `final`, 유효 구간으로만 가름. `superseded`는 레지스트리 표시용 | 받은 판단 B3. 폐지된 문서의 판도 `final` + `valid_to = 폐지일`(D-099). `superseded`는 값만 예약하고 레지스트리도 쓰지 않는다(D-102) | `04-data-model.md` · `07-parse-ingest-kb.md` · `08-graph.md` |
| 받은 12 #4 | 결과 행 키 | `RES#{run_id}#{site_code}`. `site_code`는 행마다 다른 코드 | 13 §3: `PUB-{출처}-{nnn}` 꼴 | `04-data-model.md` · `06-collect-dates.md` |
| 받은 12 #5 | 표본 건수 | 기관당 6건 7×6+8 = 50건, 3건 7×3+8 = 29건(이전 "26건"은 계산 실수) | 13 §3: `s1_sample.csv` 50행(국내 12·해외 38). 받은 판단 E절: 29건 그대로 | `06-collect-dates.md` |
| 받은 12 #6 | 건수 게이트(10% 감소 시 KB 수집 보류) | 2차. 1차는 KB 적재 후 스모크만. 받은 05 §3.5·받은 01 F4-04의 "1차" 표시는 이 판정으로 대체 | 받은 판단 B4: 먼저 스모크만 만들고 Q09에서 2차 형태로 | `07-parse-ingest-kb.md` · `13-infra-security-ops.md` |
| 받은 12 #7 | 적재 마무리 | 전용 Lambda 없음. Step Functions SDK 통합으로 레지스트리 갱신 | 없음 | `07-parse-ingest-kb.md` · `13-infra-security-ops.md` |
| 받은 12 #8 | 매니페스트 작성자 | 수집 finalize Lambda가 스키마 검사 후 `manifests/{run_id}.json`을 씀 | 없음 | `06-collect-dates.md` · `05-contracts.md` |
| 받은 12 #9 | Pydantic 계약 모델 위치 | `rqa_common.schemas`. `rqa_common.models`는 SSM 모델 설정 전용 | 없음. 받은 P00 본문에는 `rqa_common.models`가 그대로 남아 있다 → 12가 이긴다 | `03-architecture.md` · `05-contracts.md` |
| 받은 12 #10 | SSE 첫 바이트 | FastAPI가 `: ping`을 바로 보내고 `meta`는 질의 처리 뒤 1번 | 없음(받은 판단 B9) | `05-contracts.md` · `11-web.md` |
| 받은 12 #11 | 1차 번역 질의 | 도구 입력은 그대로 두고 `search_clauses`를 한·영으로 두 번 불러 코드가 합침 | 받은 판단 B8 추천대로. 2차 번역 질의 튜닝은 Q11 | `09-retrieval-agent.md` |
| 받은 12 #12 | 1차 역할 판정 | FastAPI가 `cognito:groups`를 직접 확인. Pre-token Lambda(`rqa_role`)는 Cedar를 쓰는 2차부터 | 받은 판단 B5: 먼저 직접 확인, Q13에서 2차 형태로 | `13-infra-security-ops.md` · `11-web.md` · `09-retrieval-agent.md` |
| 받은 12 #13 | 1차 Runtime의 Aurora 시크릿 | 1차만 `logwriter` + `readonly` 2개 허용. 2차에 도구 Lambda로 옮기며 해소 | 받은 판단 B6: 먼저 2개 허용, Q13에서 해소 | `13-infra-security-ops.md` · `09-retrieval-agent.md` |
| 받은 12 #14 | KMS·CloudTrail 순서 | 1차는 Trail 버킷 SSE-S3. production에서 키를 Security 스택으로 | 받은 판단 B7. 2차 최종에도 SSE-S3로 두고 키 이동은 `profile = prodlike`일 때만(D-086) | `13-infra-security-ops.md` |
| 받은 12 #15 | 부트스트랩 | 1차 기본 부트스트랩, 권한 경계는 2차 | 받은 판단 B7: Q17에서 2차 형태로 → 권한 경계 묶음은 만들지 않는다(D-103) | `13-infra-security-ops.md` |
| 받은 12 #16 | MCP 서버 클래스 | MCP Python SDK 2.0에서 `FastMCP`가 `MCPServer`로 바뀜(받은 문서 기준: 공식 이전 안내 확인). 문서의 "FastMCP"는 그 클래스. `mcp` 버전을 고정하고 2.x면 `from mcp.server.mcpserver import MCPServer` | 받은 판단 E절: 그대로. 버전 고정은 P06에서 확인(받은 판단 C6) | `03-architecture.md` · `09-retrieval-agent.md` |
| 받은 12 #17 | AI-DLC 버전 | 현장은 v1(`v1` 브랜치 또는 v1.0.1 태그에서 받음) | **대체됨**: 13 §5·받은 판단 B14 취소 → a는 AI-DLC 없이 Claude Code(D-105, AI-DLC v2는 b 리포). 이 판정은 읽지 않는다 | `03-architecture.md` · `14-delivery-plan.md` |
| 받은 12 #18 | 리랭크 | 2차(브리프). 원문 v9 "현장 필수"의 리랭크 표기는 v10에서 고침 | 없음. 도쿄 Cohere 리랭크는 Q11 | `09-retrieval-agent.md` |
| 받은 12 #19 | 수집일 기준 판의 `version_id` | 수집일(KST) `YYYY-MM-DD` + `version_basis = collection`. 시점 질의에서 제외 | 없음 | `06-collect-dates.md` · `04-data-model.md` |
| 받은 12 #20 | HTML 웹 문서 | 1차에 `html` 어댑터 포함(`blocks.src.adapter`에 값 추가) | **확정**: 받은 판단 B11 추천대로 | `07-parse-ingest-kb.md` · `05-contracts.md` |
| 받은 12 #21 | 평가 실행 위치·척도 | 1차는 `--target local`, LLM 채점은 정확성·근거성 각 0~2 | **확정**: 받은 판단 B12 추천대로. 2차 형태(`--target runtime`)는 Q17 | `12-eval.md` |

받은 12 하단 "사람이 채워야 하는 것"의 최종 상태.

| 받은 12 항목 | 최종 상태 |
| --- | --- |
| 날짜 골든셋 20건 · Q&A 골든셋 10~20문항 · 파싱 골든셋 기대값 | 사람이 원문으로 확인한다(H-36 · H-44). 없는 동안 P08은 형식·스크립트만. 공개 문서 원문으로만 만든 값만 `tests/golden/{qa,dates,parse}/`에 커밋한다(D-067). 파싱 골든셋 원문은 H-28에서 이용 조건을 확인해 `license`에 적은 출처만 짧은 발췌, 그 밖(확인 전 포함)은 직접 쓴 합성 글(D-101, Q07부터) |
| `sources.yaml`의 `date_rules` 승인(`approved: true`) | Claude 초안(`approved: false`) → 결과 CSV를 보고 동률이 PR로 승인. API 필드는 승인 없이(H-30) |
| 출처별 이용 조건·robots 예외·손으로 받는 파일의 범위 | 받은 판단 A10·A11의 0절 답 → 2.6절. 출처별 이용 조건을 확인 못 한 사이트는 원문을 S3에만 둔다(H-28) |

## 4. 받은 판단의 최종 상태 (A~E절)

상태 값: **확정**(0절 답이 있거나 결정 번호로 닫힘) · **해당 없음**(전제가 무효) · **배포해서 확인**(사실 확인이 남음, 사람이 한다). 받은 판단 0절이 A~E 본문 표보다 우선한다.

### 4.1 A절 꼭 정할 것 (12개)

| 받은 판단 | 받은 질문 | 0절 답 | 상태 |
| --- | --- | --- | --- |
| 받은 판단 A1 | 1차 범위 구분이 맞나 | 1차 + 2차 전부. 1차·2차는 만드는 순서로만(13 §4) | 확정 |
| 받은 판단 A2 | 1차부터 Cognito + Runtime JWT | 1차부터 | 확정 |
| 받은 판단 A3·A4 | 세션(P00~P08)을 언제 · 2차를 언제·어디서 | 날짜 없음. P00부터 차례로, P08 다음 바로 Q01~Q19 | 확정 |
| 받은 판단 A5 | 현장 AI-DLC 운전자 | 전부 동률(1인). a는 AI-DLC를 쓰지 않는다(D-105) | 확정 |
| 받은 판단 A6 | 팀원의 리허설 참여 범위 | 전부 동률이라 팀원이 없음 | 해당 없음 |
| 받은 판단 A7·A8 | 기획자 역할(골든셋 확인·결과 CSV 검토) · 파싱 Lambda·`revision_chain` SQL 담당 | 골든셋 확인도, 파싱·SQL도 모두 동률 | 해당 없음(역할·담당 배정). 확인과 작업은 동률이 함 |
| 받은 판단 A9 | 저장소 공개 여부, 247행·표본 CSV·날짜 골든셋 커밋 | 공개. 원본 247행·옛 코드(`REF…`)·참조 값은 넣지 않고 `config/targets_public.csv`(PUB 코드)만 | 확정. 골든셋 값의 커밋 범위는 D-067 |
| 받은 판단 A10 | 손으로 받는 파일의 범위·출처 표기 | 추천대로 — 13 §6 | 확정 |
| 받은 판단 A11 | robots Disallow 예외를 1차에도 허용하나 | 추천대로 — 예외 없음, 예외는 Q02 이후 사유와 PR | 확정 |
| 받은 판단 A12 | 사전 코드 반입 가능 여부 | 해당 없음 | 해당 없음 |

### 4.2 B절 추천대로 진행 중 (18개)

| 받은 판단 | 정한 것 | 0절 답 | 상태 |
| --- | --- | --- | --- |
| 받은 판단 B1 | `clause_key` 원문 표기 꼴, 점 문법은 검색용에만 | 추천대로 | 확정 |
| 받은 판단 B2 | 기관 값 `LAW·MFDS·FDA·EMA·ICH·WHO·EC·OTH-{국가}` | 추천대로 | 확정 |
| 받은 판단 B3 | 과거 판도 `doc_status = final`, 유효 구간으로만 가름 | 추천대로 | 확정. 폐지된 문서의 판도 같은 규칙(D-099) |
| 받은 판단 B4 | 건수 게이트는 2차, 1차는 KB 적재 후 스모크만 | 먼저 이렇게 → Q09에서 2차 형태(5절) | 확정 |
| 받은 판단 B5 | 1차 역할 판정은 `cognito:groups`, Pre-token Lambda는 2차 | 먼저 이렇게 → Q13(5절) | 확정 |
| 받은 판단 B6 | 1차 Runtime의 Aurora 시크릿 2개 예외 | 먼저 이렇게 → Q13(5절) | 확정 |
| 받은 판단 B7 | 1차 기본 부트스트랩, 권한 경계는 2차. CloudTrail 버킷 1차 SSE-S3 | 먼저 이렇게 → Q17(5절) | 확정. Trail 버킷은 2차 최종에도 SSE-S3(D-086). 권한 경계는 구현하지 않고 `profile = prodlike` 문서 표로만(D-103) |
| 받은 판단 B8 | 1차 번역 질의 = `search_clauses` 한·영 두 번 호출 | 추천대로 | 확정 |
| 받은 판단 B9 | SSE 첫 바이트 `: ping`, `meta`는 질의 처리 뒤 1번 | 추천대로 | 확정 |
| 받은 판단 B10 | 같은 날짜·다른 해시는 1차에 `.r2` 자동 + `same_date_review` | 먼저 이렇게 → Q02(5절) | 확정. Q02가 두 동작을 다 만들고 Q15에서 기본을 바꾼다(D-072) |
| 받은 판단 B11 | HTML 웹 문서 어댑터를 1차에 포함 | 추천대로 | 확정 |
| 받은 판단 B12 | 1차 평가는 `--target local`, LLM 채점 정확성·근거성 각 0~2 | 먼저 이렇게 → Q17(5절) | 확정 |
| 받은 판단 B13 | `common/`·`glue/`·`kg/`는 Python 3.9 문법(Glue 버전 확인 필요) | 추천대로 | 확정. 3.9 런타임 테스트를 CI에 둔다(D-026). Glue 버전은 P05 배포에서 확인(받은 판단 C3) |
| 받은 판단 B14 | AI-DLC v1.0.1 규칙, Kiro IDE Vibe 모드 | **취소** → Claude Code만(a는 AI-DLC 없음, D-105) | 해당 없음 |
| 받은 판단 B15 | 2차 사유 요약 모델은 새 SSM 키 `/rqa/models/reason` | 추천대로. Q01에서 쓰기 시작 | 확정 |
| 받은 판단 B16 | Aurora 최대 ACU 4, production 환경은 계정 분리 | 추천대로(시작값) | 확정 |
| 받은 판단 B17 | 2차 작업 순서 제안: 평가 → 검색 → 적재 → 그래프 → 에이전트 → 안전 → 수집 → 웹 → 운영 | 추천대로. 그러나 13 §4는 "Q01 → Q19 (의존 순서)" | 확정: Q01 → Q19, 의존 우선(D-071). "평가 맨 앞"은 Q16이 Q12보다 앞서 의존을 어긴다 |
| 받은 판단 B18 | 관리 화면의 "모델 바꾸기"는 2차에 보기만 | 먼저 이렇게 → Q15 보기만, 바꾸기는 R14(5절) | 확정(D-066) |

### 4.3 C절 확인할 사실 (10개)

0절: 받은 판단 C7은 해당 없음. 받은 판단 C8의 "SA"와 받은 판단 C10(주최 시간표)도 해당 없음. 나머지는 `inputs/setup/aws_setup.md` 8절 표대로 해당 단계에서 사람이 확인한다. 작업 ID는 이 표가 정본이다.

| 받은 판단 | 확인할 것 | 어느 작업에서 | 상태 |
| --- | --- | --- | --- |
| 받은 판단 C1·C9 | 프리 플랜에서 글로벌 추론 프로파일(Claude 5.5) 호출 가능 여부(안 되면 유료 플랜) · Claude 5.5 서울 단가 | 계정 준비 때(H-19 · H-21) | 배포해서 확인 |
| 받은 판단 C2 | KB 숫자 필터 + HYBRID·사이드카 이름 `X.txt.metadata.json` | P05(H-32) | 배포해서 확인 |
| 받은 판단 C3 | Glue Python Shell 버전(그때까지 3.9 문법 유지) | P05 | 배포해서 확인 |
| 받은 판단 C4 | WSL arm64 빌드 시간(20분 넘으면 Q17에서 Actions arm64 runner) | P04 머지 뒤(H-31) | 배포해서 확인 |
| 받은 판단 C5 | 법령 API 제·개정 이유 필드·EMA 날짜 칸·FDA Docket | P02·P03(H-29) | 배포해서 확인 |
| 받은 판단 C6 | Strands·`mcp` 버전 고정(MCP Python SDK 2.x는 `MCPServer`) | P06 · Q13 | 배포해서 확인 |
| 받은 판단 C8 | AgentCore Gateway·Policy·Memory·Harness의 CDK 지원 범위. OIDC는 Q17(경계 부트스트랩은 만들지 않음, D-103) | Q05·Q13·Q14(H-42) · Q17(H-48) | 배포해서 확인 |
| 받은 판단 C7·C10 | Kiro steering 추가 파일·v1.0.1 zip 파일 이름 · 주최 시간표 | — | 해당 없음 |

### 4.4 D절 사람만 할 수 있는 일 (4개)

| 항목 | 0절 답 | 상태 |
| --- | --- | --- |
| `config/s1_sample.csv` 뽑기 | Claude가 뽑음(50건, `config/targets_notes.md`) | 확정. 쏠림 확인은 사람(H-26) |
| 골든셋(Q&A·날짜·파싱) | 동률이 구하거나 나중에 만든다. 없는 동안 P08은 형식·스크립트만 | 사람 작업(P08 실행 전, H-36 · H-44) |
| `date_rules` 승인 | 추천대로 — Claude 초안(`approved: false`) → 결과 CSV를 보고 동률이 PR로 승인. API 필드는 승인 없이 | 사람 작업(P03 PR 리뷰, H-30) |
| AWS 미팅 질문 목록 | 해당 없음 | 해당 없음 |

### 4.5 E절 이번 검토에서 드러난 것 (받은 5개를 4행으로 묶음)

| 받은 판단 E절 항목 | 받은 내용 | 0절 답 | 상태 |
| --- | --- | --- | --- |
| 첫째 | AI-DLC 저장소 `main`은 v2, v1은 `v1` 브랜치·v1.0.1 태그 | a는 AI-DLC를 쓰지 않음(D-105, b가 v2). v1 내용은 참고만 | 확정 |
| 둘째·셋째 | MCP Python SDK 2.0에서 `FastMCP` → `MCPServer` · 표본을 줄이면 26건이 아니라 29건 | 그대로 | 확정(MCP 버전 고정은 P06에서 확인, 받은 판단 C6) |
| 넷째 | 트렌드 조사(09·10 "실험 메뉴")의 버전·날짜는 조사일 기준, 출처 URL 일부 누락, re:Invent 2026 발표분 미반영 | 설치 전에 다시 확인 — 그대로 | 배포해서 확인(실험 X 시작 전, H-51) |
| 다섯째 | 받은 문서의 `(제안)` 표시는 원문에 없어 새로 채운 것. Aurora DDL 추가 컬럼·레지스트리 결과 행·GSI2·CDK context 키·Step Functions 상태 정의는 고쳐질 수 있음 | 0절에 별도 답 없음 | 확정: 기준선 값으로 만들고(D-095), 배포에서 고쳐지면 해당 PR에서 기준선을 고친다 |

## 5. 1차 임시 예외 → 2차 해소

받은 13 §4·받은 판단 0절 B: "먼저 이렇게 만들고 해당 Q 항목에서 2차 형태로 바꾼다. 최종 상태는 2차." 바꿀 때 계약은 덧붙이기만 한다. 이 표가 임시 예외의 정본이고 다른 문서는 가리키기만 한다. 조각 ID는 영역 문서의 "구현 순서" 절이다.

| 항목 | 먼저 만드는 형태 [1차] | 2차 형태 | 바꾸는 작업 | 근거 |
| --- | --- | --- | --- | --- |
| 받은 12 #6 · 받은 판단 B4 건수 게이트 | KB 적재 후 스모크만(첫 적재는 견줄 직전 실행이 없음) | 출처별 조항 수가 직전 실행보다 10% 넘게 줄면 `StartIngestionJob`을 안 부르고 운영 알림, result_code `LOAD_HELD`. 지문·일일 한도와 함께 | Q09(PI-14) | 받은 07 §13·§17, 받은 P10 Q09 |
| 받은 12 #12 · 받은 판단 B5 역할 판정 | FastAPI가 액세스 토큰의 `cognito:groups`를 직접 확인(없으면 `user`) | Pre-token Lambda가 `rqa_role` 문자열 claim을 넣고 Cedar가 비교. Cedar가 `cognito:groups`를 바로 비교할 수 있으면 Lambda 생략 | claim 발급은 Q13, 웹 라우트 가드(WB-09)는 Q15. `require_role()`이 `rqa_role`이 있으면 그것, 없으면 `cognito:groups`를 읽으므로 두 작업 사이에 코드 전환이 없다 | 받은 05 §2.2 `pretoken_lambda`·§3.4, 받은 09 §12, 받은 10 §1·§4·§9 |
| 받은 12 #13 · 받은 판단 B6 Runtime 시크릿 | `rqa-qa-runtime`이 Aurora 시크릿 2개(`logwriter` + `readonly`)와 `bedrock:Retrieve`를 가짐(도구 3개가 Runtime 안 함수) | 도구가 Lambda 2개로 옮겨가 Runtime에서 `Retrieve`·`readonly` 시크릿을 뺀다(역할당 시크릿 1개 복귀) | Q13(AG-11: Runtime이 MCP 클라이언트로 전환) | 받은 05 §5.1·§5.3, 받은 09 §2·§11 |
| 받은 12 #14 · 받은 판단 B7 일부 KMS·CloudTrail | Trail 버킷 SSE-S3, 키는 Data 스택 | 2차 최종에도 SSE-S3. 키를 `RqaSecurity`로 옮기는 것은 `profile = prodlike`일 때만. Q17 cdk-nag 예외에 사유 주석(D-086) | 없음(2차 범위 밖) | 받은 05 §3.1 메모·§7. 받은 P10에 이 전환을 맡은 Q가 없다 |
| 받은 12 #15 · 받은 판단 B7 일부 부트스트랩 | 기본 부트스트랩. 권한 경계 정책 `rqa-boundary`도 1차에는 만들지 않는다 | 기본 부트스트랩 그대로. 권한 경계 묶음(`rqa-boundary`·`rqa-deploy-policy`·경계 부트스트랩·`CliCredentialsStackSynthesizer`·자기 보호)은 만들지 않고 `profile = prodlike` 문서 표로만 둔다. Q17은 OIDC 역할 2개(배포·평가) + `sub` 고정까지(D-103) | Q17(OIDC만) | 받은 05 §2.2·§3.1·§6.1, 받은 P10 Q17 |
| 받은 판단 B10 같은 날짜·다른 해시 | `.r2`를 자동으로 붙이고 결과 행 `check_needed=same_date_review`(1차엔 검토함이 없음) | 새 판을 만들지 않고 새 본문을 `review/`에 보관 → 검토함 `same_label_changed` → 승인되면 `.r2` | Q02가 `same_label_policy`(`auto_r2`·`review`)를 둘 다 만들고 기본은 `auto_r2`. 검토함(WB-12)이 생기는 Q15 PR에서 기본을 `review`로 바꾼다(D-072). `review/` 접두사는 D-073 | 받은 06 §8·§15, 받은 10 §8 |
| 받은 12 #21 · 받은 판단 B12 평가 | `--target local`(개발자 자격 증명으로 `agent/` 코드를 프로세스 안에서), LLM 채점 정확성·근거성 각 0~2 | `--target runtime`(Cognito M2M 토큰 `rqa/ci-cognito`), `eval.yml` 수동 실행(D-088). 채점 척도는 0~2 유지(D-069) | `--target runtime`·`eval.yml`은 Q17(EV-11), 지표 전부는 Q16 | 받은 11 §3·§10·§12, 받은 05 §3.4 `rqa-ci-m2m` |
| 받은 판단 B18 관리 화면 모델 | 1차 화면은 채팅·결과 CSV 2개뿐이라 관리 화면 없음 | Q15는 보기만(노드별 모델·수집 대상·사용자 역할 보기. 패턴 승인 화면은 Q19). 바꾸기(`PUT /api/admin/models/{node}`, allowlist 검증, 변경 이력)는 R14. 받은 10 §9의 `GET·PUT` 행과 "30초 안에 `model_cfg`" 수용 기준은 R14로 읽는다(D-066) | Q15 → R14 | 받은 10 §8·§9, 받은 14 R14 |

같은 성격의 "1차 단순형"(위 표 밖).

| 항목 | 1차 | 2차 | 작업 |
| --- | --- | --- | --- |
| 수집 다운로드 Map | inline Map, 수동 시작, 입력 64행 | Distributed Map + `ResultWriter`, Scheduler(기본 꺼짐), 247건 전체, 조건부 요청(ETag·`If-Modified-Since`)·`hash_norm_version` 변경 때 옛 raw 재정규화(D-103) | Q04(CL-11·CL-15, 받은 06 §13) |
| 같은 호스트 연속 실패 | 문서 단위 `BLOCKED`·`ERROR` 기록만 | 호스트 상태 표 + 연속 2회 실패면 남은 요청 생략 | Q02(D-102) |
| 허브·검색 행 | `hub_match`·`hub_search`는 `BLOCKED` → 손으로 받는 파일(D-029) | 허브 매칭 자동화 | Q02(CL-12) |
| 브라우저 행 | `BLOCKED` → 손으로 받는 파일 | Playwright Lambda | Q03(CL-13) |
| 파싱 Map A | inline Map | Distributed Map + Textract 분기 + `_ocr/` 재사용. `parser_version`에 마디를 더하지 않고 `parse-{semver}`를 올린다(D-039) | Q06(PI-10, 받은 07 §7·§8·§14) |
| 조항 수 급감 | 재분할 없이 싣지 않고 `summary.json`의 `held[]`에 적는다(D-040) | 일반 규칙 대체 경로(`method: baseline`) | Q07(PI-18, D-102) |
| Glue `rqa-load` | 1개(코드는 `abox_load`·`curated_build` 함수를 차례로 부름) | kg-propose·abox-load·curated-build 3종, 코드 그대로 | Q08(PI-13, 받은 07 §9·§16) |
| 무효화 | 없음. 매니페스트에 `invalidate`가 오면 `LOAD_FAILED`. 복구는 재적재 또는 Data 재배포(D-042) | `action: invalidate` + 무효화 뒤 다시 잇기·구간 닫기(D-076) | Q09(PI-16) |
| TBox | `kg/ids.py` 라벨 상수 + 최소 검사 4항목(D-046) | YAML TBox 4종 + `tbox.py` | Q10(KG-05~) |
| 그래프 SQL | `tools/graph/impl.py` 안 고정 문자열 | `kg/graph_sql.py`로 이동 | Q10(KG-06, 받은 08 §4·§7) |
| 번역 질의·기관 필터 | `search_clauses`를 한·영으로 두 번 부름(받은 12 #11). 기관 필터는 관할 묶음으로 넓힘(D-030) | 번역 질의 튜닝·기관 필터 완화 재검색·도쿄 리랭크·중복 접기·`codes` 필터(D-052) | Q11(AG-13, 받은 09 §15, 받은 12 #18) |
| 에이전트 흐름 | 에이전트 1개, `abort`는 `time_limit`만(D-058) | Graph 6노드. 영향도 답의 증거는 Q13(D-083) | Q12(AG-12) → Q13(AG-09~AG-11) |
| 반출 | 최소 반출·복원 스크립트(P05 뒤) | 전체형 | Q18 |
| 위치 번호형 키의 짝 확정(GR-03) | `key_stability` 표시만 | Jaccard 유사도 검사 | Q08(D-048 보정, D-103) |

## 6. 리포 정책과 다른 곳

### 6.1 받은 문서와 리포 정책의 차이 (`inputs/README.md` 2절 10행)

| 받은 문서 | 이 리포 | 근거 | 영향 받는 기준선 문서 |
| --- | --- | --- | --- |
| 리포 이름 `rqa` | 이 리포(`aidlc_workshop`)에서 개발 | D-015 | `03-architecture.md` |
| 설계 문서 `docs/design/`·`docs/setup/` 등 | `inputs/` 아래 | `AGENTS.md` 1 | 모든 문서 |
| AI-DLC 설치 스크립트 → `aidlc config` | 설치하지 않음(a는 AI-DLC 없음). 옛 안내는 `archive/docs/guide/aidlc-setup.md` | D-105 | `14-delivery-plan.md` |
| 규칙 파일 `memory/rqa-project-rules.md`·`aidlc.settings.json` | `AGENTS.md`(7·8절). AI-DLC 규칙 파일은 없음 | D-105 · D-107 | `14-delivery-plan.md` |
| 브랜치 `p00-kickoff` 등 `p0n-이름` | `<종류>/<이름>`(예 `feat/p00-kickoff`), PR은 `develop` 대상 | `CONTRIBUTING.md` 2 | `14-delivery-plan.md` |
| 클라우드 세션에서 `/aidlc` 진행 | AI-DLC 없음. 클라우드 세션·로컬 모두 계획 승인 → 구현 지시 흐름 | `AGENTS.md` 6 · D-106 | `14-delivery-plan.md` |
| 루트 `CLAUDE.md`에 규칙 | 규칙은 `AGENTS.md` 한 곳(`CLAUDE.md`는 import만). rqa 규칙은 `AGENTS.md` 7절 | `AGENTS.md` | `03-architecture.md` |
| 산출물 `aidlc-docs/` | 산출물 폴더 없음(기준선이 정본) | 받은 13 §5 · D-105 | `03-architecture.md` |
| P00이 만드는 PR 검사 워크플로·gitleaks | CI `policy`에 gitleaks 이미 있음. P00은 기존 `ci.yml`에 빌드·테스트 잡만 더함(D-025) | D-017 | `13-infra-security-ops.md` · `15-test-strategy.md` |
| 문서 속 날짜·일정 | 날짜 없음. "그 단계에서 확인"으로 읽음 | 받은 13 §1, `AGENTS.md` 4 | 모든 문서 |

### 6.2 공개용 치환 (`inputs/README.md` 3절, D-016)

| 항목 | 이 리포에서 쓰는 값 |
| --- | --- |
| 기준 목록 코드 | `PUB-{출처}-{nnn}` — `config/targets_public.csv`와 행 순서·URL로 1:1(247건). 골든셋도 같은 코드. 옛 코드 `REF…`는 쓰지 않는다 |
| 결과 CSV 17·18칸, 평가 옵션 | `ref_enfc` · `diff_vs_ref`, `--ref-list`(참조 목록과 비교하는 참고 칸, 항상 빈 값) |
| 표현 | 조직 내부를 가리키는 말은 일반 용어(기존 시스템·이전 검증·비공개 데이터 등) |
| 골든셋 | 제목 `rqa — 골든셋`, 파일명 `golden_set_v0.1.html` |

## 7. 받은 문서에서 읽지 않는 것 (무효가 된 전제)

| 받은 문서의 전제 | 이 리포에서 읽는 법 |
| --- | --- |
| 일정·날짜(리허설·현장 날짜, 날짜가 붙은 "확인"·"마무리") | 그 작업(P·Q·R) 단계에서 확인. 문서 기준일 2026-12-04와 지난 조사 날짜는 써도 된다 |
| 팀·역할(동률 리드, DB·ETL 담당, 기획자, 받은 판단 A5~A8, "동률이 정할 것") | 전부 동률(1인). 역할·담당 배정 없음 |
| 해커톤·리허설·현장 구분, 발표·녹화·준비물·주최 시간표·SA 미팅·반입 허용 범위 | 구분 없음. 1차·2차는 만드는 순서. 받은 P09 S9의 "녹화본 1개"는 증거에서 뺀다 |
| Kiro·AI-DLC v1(`inputs/aidlc-v1/`, `.kiro/steering`, "Using AI-DLC", 받은 12 #17, 받은 판단 B14, 받은 판단 C7) | Claude Code만(AI-DLC는 쓰지 않음, D-105). v1 문서는 참고만 |
| 계정 3단계(리허설 계정 → 해커톤 계정 → 이후, 받은 결정 운영-R18) | 개인 AWS 계정 1개. context 키 이름(`allowed_accounts` 등)은 계약이라 바꾸지 않는다 |
| 비공개 저장소 가정(받은 prompts/README §2 1·4번, 받은 판단 A9 추천) | 공개. 원본 247행·참조 목록·기존 시스템 코드를 넣지 않는다 |
| 옛 코드 `REF…`, 참조 값 | `PUB-{출처}-{nnn}`. 결과 CSV 17·18칸은 항상 빈 값 |
| 정본 폴더 목록의 `aidlc-docs/`, 받은 aidlc-v1의 `aidlc-docs/` | 만들지 않는다(산출물 폴더 없음, D-105). 폴더 정본에서 `aidlc-docs/`는 뺀다 |
| "머지는 사람만"(받은 prompts/README §3 5번), "동률이 PR을 리뷰하고 머지" | 머지는 사람이 지시하고 에이전트가 한다(작업 브랜치 → `develop`은 Merge commit, `AGENTS.md` 6절 ⑤, D-106 · D-111). 머지 조건은 CI 초록이고 리뷰 승인은 요구하지 않는다(`CONTRIBUTING.md` 3·4절). 리뷰어가 없으므로 PR 올리기 전에 스스로 diff를 읽는다 |
| "세션 1개 = Claude Code 클라우드 세션 1개", 코드 블록을 새 세션에 붙여 넣기 | 작업 카드 1개 = 브랜치 1개 = PR 1개. 흐름은 `AGENTS.md` 6절(D-106) |
| P09 체크리스트의 날짜·계정(날짜 칸, 마무리 날짜, 리허설 계정) | 단계 S0~S9와 증거는 유지, 날짜 칸은 "그 단계에서"로. 머지한 작업의 단계 S는 다음 배포일에 확인하고(배포일 묶음 추천 P03·P05·P08 뒤) P09에서 전체를 다시 확인한다(D-037 · D-102) |
| 시간 한도("리허설 2시간·현장 30분 넘게 막히면", 클라우드 세션 30분) | 쓰지 않는다. 막히면 "못 한 일"로 보고하고(`AGENTS.md` 7 보고 4칸), 같은 원인의 수정이 3회 실패하면 멈춘다(`14-delivery-plan.md` 10.2절) |
| 받은 `CLAUDE.md` 초안·`kickoff/` | 이 리포 정책으로 대체됨. 규칙은 `AGENTS.md` 7절 |

## 8. 받은 문서 표기를 읽는 법

기준선의 ID·이름·표시 낱말 규칙은 `00-conventions.md`가 정본이다(D-020). 아래는 받은 문서에만 나오는 표기다.

| 받은 표기 | 뜻 | 기준선에서 |
| --- | --- | --- |
| `[1차]` · `[2차]` · 3차 | 만드는 순서. `[1차 생성/2차 채움]`은 테이블·필드·리소스를 1차에 만들고 값은 2차부터 | 같은 뜻으로 쓰고 작업 ID(P0N·Qnn·Rnn)를 같이 적는다 |
| 받은 문서의 `(제안)` 표시 | 받은 문서 작성자가 원문에 없이 정한 것 | 기준선은 값을 확정해 쓰고 결정에서 온 값에는 `(D-nnn)`을 붙인다 |
| `(확인 필요)` · `(배포 때 문서 확인)` | 배포·문서로 확인해야 하는 것 | 코드는 설정값으로 빼고 `TODO(확인 필요)` 주석. 문서는 "확인 필요" 표에 |
| `(확인)` · `(추정)` | 받은 문서가 원문에서 확인했다고 적은 사실 / 추정 | 이 세션에서 직접 확인한 것이 아니다 |
| 숫자 기준 | 모두 시작값 | `config/thresholds.yaml`에 두고, 바꾸면 값과 이유를 `docs/worklog.md`에 |
| `영역-R번호` | 원문 결정 기록 109개의 번호. 영역: 인프라·수집·적재·그래프·검색·에이전트·웹·권한·운영·이후 | `받은 결정 수집-R6` 꼴로만 쓴다. 정본은 아키텍처 v10 HTML(`inputs/reference/`)의 "결정 기록" 탭 |
| `원문 a9_XX` | 아키텍처 v10 HTML의 탭(받은 `_brief.md` §6): a9_01 전체 구성도 · a9_02 인프라·네트워크 · a9_03 데이터 수집 · a9_04 파싱·적재 · a9_05 에이전트 흐름 · a9_06 웹 · a9_07 권한·정책 · a9_08 그 외 · a9_09 구현 시나리오·대응 · a9_10 결정 기록 · a9_11 변경 이력 · c8·p8 = 09·10 문서(v10) | 그대로 읽는다 |
| 받은 영역 문서의 PR 번호(문자 + 숫자) | 영역 문서의 PR 단위 | 구현 조각 ID `CL`·`PI`·`KG`·`AG`·`WB`·`EV` + 2자리 번호(번호는 같다) |
| 작업 ID | P00~P08(1차) · P09(사람이 WSL에서 도는 배포 체크리스트) · P10(2차 목록 문서 이름) · Q01~Q19(2차) · R01~R18(3차) · X01~X40(실험) | 같다. R19·X41~X44를 더했다 |
| 인용 꼴 | — | `받은 06 §4-3` = `inputs/design/06_collect.md` 4-3절 · `받은 P02` = `prompts/P02_collect.md` · `D-015` = `agent-docs/DECISIONS.md` |

## 9. 받은 문서끼리 어긋난 곳과 푼 방법

받은 문서끼리 어긋나거나 답이 없던 곳이다. "사슬"은 1절의 순서만으로 풀린 것이고, 결정 번호가 붙은 것은 근거와 추천으로 정한 것이다(D-019). 값의 본문은 "정본" 열 문서에 있다.

| 무엇 | 어긋난 곳 | 푼 값 | 근거 | 정본 |
| --- | --- | --- | --- | --- |
| 건수 게이트 시점 | 받은 01 F4-04·받은 05 §3.5는 1차 / 받은 12 #6은 2차 | [2차] Q09 | 사슬 | `07-parse-ingest-kb.md` |
| 무효화 시점 | 받은 01 §1.4는 1차 / 받은 브리프 §3·받은 07 §18·받은 P05·받은 P10 Q09는 2차 | [2차] Q09. 1차는 `LOAD_FAILED` | D-042 | `07-parse-ingest-kb.md` |
| Pydantic 모델 위치 | 받은 P00 본문 `rqa_common.models` / 받은 12 #9 `rqa_common.schemas` | `rqa_common.schemas` | 사슬 | `03-architecture.md` |
| 출처별 건수 | 받은 브리프 §1 EMA 41·EC 7 / `config/targets_public.csv` EMA 42·EC 6 | `config/` 값 | 코드가 읽는 데이터 | `01-requirements.md` |
| 허브·검색 행의 1차 처리 | 받은 06 §4-2에 정의 없음·§15는 2차 / 표본 50행 중 16행이 허브·검색 | 1차는 `BLOCKED` + 손으로 받는 파일, 허브 매칭은 Q02 | D-029 | `06-collect-dates.md` |
| 골든 정답 문서와 표본 | 받은 11 §1·받은 06 §2-1 "정답 문서는 표본 안" / v0.1 정답 문서 24행 중 14행이 표본 밖 | 표본은 그대로, 첫 실행 입력 = 표본 ∪ 골든 정답 문서 64행 | D-031 | `06-collect-dates.md` |
| `check_needed`에 코드가 여럿 | 받은 04는 enum 한 값 / 받은 06은 여러 코드가 생김 | 한 값 + 우선순위, 전체는 레지스트리 `check_codes` | D-038 | `05-contracts.md` |
| `date_snippet` 상한 | 받은 03은 300자 / 다른 받은 문서는 200자 | 300자 | D-035 | `04-data-model.md` |
| `.r2` 승인 경로 | 받은 06 §8(1차 자동)·§15(검토 뒤) / 받은 P10은 Q02가 검토함(Q15)보다 앞 | Q02가 두 정책을 다 만들고 Q15에서 기본을 바꿈 | D-072 | `06-collect-dates.md` |
| 받은 06 §8의 "§14" 참조 | "검토 승인 뒤에만 붙임, §14" / §14는 브라우저 수집 | §15의 `same_label_changed` 행으로 읽음 | 소제목 대조 | `06-collect-dates.md` |
| `parser_version` 꼴 | 받은 03 `parse-{코드}+kordoc-{버전}+rules-{h8}` / 받은 07·받은 02는 pdfplumber 마디 포함 | 받은 03 꼴. Python 의존성은 `parse-{semver}`에 귀속 | D-039 | `04-data-model.md` |
| 조항 수 급감 때 재분할 | 받은 P04는 1차 / 받은 07 §6·§15는 1차에 싣지 않음 | 1차는 재분할 없이 싣지 않음, 대체 경로는 Q07 | D-040 | `07-parse-ingest-kb.md` |
| 시작일 모르는 판의 `valid_from` | `NOT NULL` · 수집일은 안 씀 · 오늘 기준 유효가 서로 어긋남 | 센티널 `10000101` | D-043 | `04-data-model.md` |
| 폐지 문서 판의 `doc_status` | 받은 03은 폐지 문서를 `withdrawn` / 받은 12 #3·받은 판단 B3은 과거 판도 `final`이고 시점 질의는 유효 구간으로 가름 | 판·조항은 `final` + `valid_to = 폐지일`, `withdrawn`은 문서 상태(레지스트리 DOC·LATEST, Regulation `props.lifecycle`)에만 | D-099(사람 결정) | `04-data-model.md` |
| KB 사이드카 2차 칸 | 받은 03·받은 01은 `codes`·`dup_group` / 받은 07 §11-4는 `rules_reviewed`도 | `codes`·`dup_group`만 | D-075 | `04-data-model.md` |
| enum 값 추가의 등급 | 받은 04 §0은 삭제만 MAJOR로 적고 추가는 답 없음 | MINOR 덧붙임 | D-074 | `05-contracts.md` |
| P04의 의존 | 받은 13 §4는 `(P02 → P03) ∥ P04` / 받은 P04·받은 07은 P02가 만든 `raw/`·`.meta.json`·`sources.yaml`·레지스트리 판 항목을 읽음 | P02 → (P03 ∥ P04) | D-102 | `14-delivery-plan.md` |
| 1차 TBox 범위 | 받은 01 F5-02·F5-21(게이트 4항목·YAML 최소본) / 받은 08 §1·§3·받은 P05(라벨 상수·최소 검사, YAML은 2차) | 라벨 상수 + 최소 검사 4항목, YAML은 Q10 | D-046 | `08-graph.md` |
| `presence.json`의 `run_id` | 받은 08 예는 `collect-…` / 받은 07 §8-1은 적재 실행 ID | 적재 실행 ID | D-047 | `08-graph.md` |
| `ABOUT` 검증 모델 | 받은 08 §8은 Opus / 받은 13 §8은 Opus를 채점 때만 | Haiku 제안·Sonnet 검증·사람 표본 확인(H-45), 샘플 범위만. Opus 감사·재판정은 X41로 | D-077(D-103 보정) | `08-graph.md` |
| 1차 S7 질문 유형 수 | 받은 01 §2·받은 aidlc-v1 05·받은 P06은 3종 / 받은 09 1차 수용 기준은 2종 | 3종 + `as_of` 질의 1건 | D-051(범위는 받은 01, 1.3절) | `01-requirements.md` |
| 기관 필터 완화 재검색 | 받은 P06은 1차 / 받은 01 F6-21·받은 09 §15는 2차 | Q11 | D-052 | `09-retrieval-agent.md` |
| 조합 노드 모델 | 받은 09 §7은 Sonnet / 받은 13 §8은 Haiku 위주 | Haiku 5.5로 시작해 P08에서 비교 | D-057 | `09-retrieval-agent.md` |
| 현행 판 `valid_to` 표시 | 받은 04는 문자열 / 받은 09 §4는 null + "현행" | 문자열 `"9999-12-31"`(DB·KB는 정수 `99991231`), 카드가 "현행" 표시 | D-055 | `05-contracts.md` |
| SSE `error.code` | 받은 04는 8종 고정 / 받은 10 §3-3은 웹 코드 6종 더 | 8종 유지 + 선택 칸 `detail` | D-054 | `05-contracts.md` |
| `review` 노드와 `stage` 값 | 받은 09 §9는 `retrieve_more`·`review` 노드 / 받은 04 §6 `stage.node`에는 없음 | 5값 유지, `review`는 이벤트 없음, GRANT 1건 | D-053 | `09-retrieval-agent.md` |
| Q12와 Q13의 선후 | 받은 P10은 Q12 → Q13이고 Q12 증거가 유형 4종 / 받은 09 2차 순서는 도구·Gateway 먼저 | Q12 → Q13. 영향도 증거는 Q13으로 | D-083 | `14-delivery-plan.md` |
| 2차의 `kb = compare` | 받은 09·받은 10은 2차 허용 / 받은 04·받은 14는 비교 KB가 3차 | R07 전까지 `400 INVALID` | D-059 | `05-contracts.md` |
| `GET /api/clauses` 쿼리 | 받은 10 §2·받은 01 F8-04는 `?ver=` / 받은 P07은 `?key=…&as_of=…` | 1차 `?ver=`만 | D-063(영역 문서가 지시문보다 위, 1.3절) | `11-web.md` |
| 관리 화면 모델 바꾸기 | 받은 10 §8·§9는 2차에 `PUT` / 받은 판단 B18·받은 14 R14는 보기만 | 2차는 보기만, 바꾸기는 R14 | 사슬(D-066) | `11-web.md` |
| 2차 화면 수 | 받은 10 §8 표는 7행 / 받은 P10은 6묶음 | 8개(Q15 7 + Q19 1) | D-085 | `11-web.md` |
| Q19 "PR 후보 생성" | 받은 P10 Q19 / 받은 10 §8 "웹은 Git에 쓰지 않음" | 사람이 올릴 패치 글·링크·결정 기록까지 | D-090 | `11-web.md` |
| "검토함 버튼 실행" | 받은 10 3차에는 있음 / 받은 14 R01~R18에는 없음 | 새 작업 R19 | D-091 | `14-delivery-plan.md` |
| Q&A 골든셋 형식 | 받은 11은 YAML 경로 / v0.1·받은 P08 증거 명령은 JSONL | JSONL | D-068 | `12-eval.md` |
| 골든셋 값의 커밋 범위 | 받은 11 §1·§1-3(Q&A는 커밋, 날짜는 참조 목록에서 출발) / 0절은 만드는 주체만 답함 | 공개 문서 원문으로만 만든 값만 커밋 | D-067 | `12-eval.md` |
| CI 게이트 기준값 | 받은 11 §12 "값은 동률 확인" / 0절에 답 없음 | 시작값 `eval.gate.*`, 커밋한 기준선 `eval/baselines/qa_all.json` 대비 | D-087(D-102 보정) | `12-eval.md` |
| 배포·평가 트리거 | 받은 11 §12·받은 P10 Q17은 main 머지 때 / 받은 13 §8은 쓰는 날만 배포 | 수동 실행만 + 승인 환경 | D-088 | `13-infra-security-ops.md` |
| Trail 버킷 키 이동 | 받은 12 #14·받은 05 §3.1은 production에서 이동 / 받은 P10에 맡은 Q 없음 | 2차 최종도 SSE-S3 | D-086 | `13-infra-security-ops.md` |
| 일과 뒤 삭제 범위 | 받은 13 §8 "끝나면 `cdk destroy`" / 같은 절의 상시 비용 후보(Aurora 저장소 등)와 판 이력 요구 | 기본은 `make pause`(스택 전부 남김). 오래 안 쓰면 반출 뒤 `make down-all`, `make down`은 고장·재설치용 | D-093 · D-100 | `13-infra-security-ops.md` |
| `export/` 수명 | 받은 03은 행사 날짜 뒤 삭제 / 이 리포에는 날짜 없음 | 30일 만료 | D-089 | `04-data-model.md` |
| 운영 기록 파일 | 받은 문서는 `docs/worklog.md`·`metrics.md`·`playbook.md` / `AGENTS.md` 4절 문서 규칙 | `docs/worklog.md` 하나 | D-024 | `03-architecture.md` |
| Q 작업 순서 | 받은 판단 B17(평가 먼저) / 받은 13 §4·받은 P10(Q01 → Q19) | Q01 → Q19, 의존 우선 | D-071 | `14-delivery-plan.md` |

## 10. 결정 반영

9절 표의 결정은 그 표가 반영 기록이다. 아래는 이 문서의 다른 절을 바꾼 결정이다.

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-019 | 재검토·일괄 확정 방침 | 근거·추천으로 정할 수 있는 것은 `D-nnn`으로 확정, 사람만 정할 수 있는 것만 `DN-nn` | 1.2 · 9 |
| D-020 | ID·이름·순서 규칙 | `00-conventions.md`가 정본 | 1.2 · 8 |
| D-023 | Claude Code 권한 초안 위치 | 개인 `.claude/settings.local.json`에만 | 2.2 |
| D-025 · D-026 | CI 잡·3.9 런타임 테스트 | 기존 `ci.yml`에 잡 추가 · `py39` 잡 | 4.2 · 6.1 |
| D-029 · D-031 | 1차 수동 대상·첫 실행 입력 | 허브·브라우저·수동 행은 `BLOCKED` · 입력 64행 | 2.3 · 2.6 · 5 |
| D-030 · D-032 · D-033 · D-034 | 입력 칸 읽는 법 | 관할 묶음 설정 · `fetch_route` · `sample_s1.py` 인자 · `kind`는 입력값 그대로 | 2.3 |
| D-037 | 단계 S 확인 시점 | 머지한 작업의 단계 S를 다음 배포일에(D-102 보정), P09는 전체 재확인 | 7 |
| D-057 | 조합 모델 | Haiku 5.5로 시작 | 2.8 |
| D-066 · D-072 · D-086 | 임시 예외의 남은 틈 | 모델 바꾸기는 R14 · `.r2`는 정책 스위치 · Trail은 SSE-S3 유지 | 3 · 4.2 · 5 |
| D-067 · D-070 | 골든셋 | 공개 원문으로 만든 값만 커밋 · 답 없음 목표 6~8 | 2.7 · 3 · 4.1 |
| D-071 | 2차 순서 | Q01 → Q19, 의존 우선 | 2.4 · 4.2 |
| D-088 | 배포·평가 트리거 | 수동 실행만 | 2.2 · 2.4 · 5 |
| D-091 · D-092 · D-098 | 3차·실험 추가 | R19 · X41~X44 · 순서 조정 | 0 · 1.1 · 2.1 · 8 |
| D-093 | 배포 수명 | `make deploy`·`pause`·`resume`·`down`·`down-all` | 2.8 |
| D-095 | 받은 문서의 제안값 | 기준선 값으로 확정해 만든다 | 4.5 |
| D-097 → D-105 · D-106 | 작업 진행 방식 | AI-DLC 없음 · `AGENTS.md` 6절 흐름 · 3회 실패하면 멈춤(`14-delivery-plan.md` 10.2절) | 1.2 · 2.1 · 2.5 · 4 · 6.1 · 7 |
| D-099 | 폐지 문서의 판(DN-14, 사람 결정) | 판·조항은 `final` + `valid_to = 폐지일`, `withdrawn`은 문서 상태에만. 받은 03 값 규칙의 뜻 변경이라 `05-contracts.md` 장부에 "값 규칙 변경(사람 승인)" 행 | 3 · 4.2 · 9 |
| D-100 | 일과 뒤 기본(DN-71) | `make pause`(스택 전부 남김) · 오래 안 쓰면 반출 뒤 `down-all` · `down`은 고장·재설치용 · Cognito User Pool은 `RqaData` · 쉬는 동안 월 4~8 USD 추정 | 2.8 · 9 |
| D-101 | 파싱 골든셋 원문(DN-72) | `license`를 확인한 출처만 짧은 발췌, 그 밖은 합성 글 | 3 |
| D-102 | 정합성 보정(재검토 2) | 계약은 `04-data-model.md`, 오류 코드 표는 `05-contracts.md`가 정본 · P04 의존 P02 · 단계 S는 다음 배포일에 · 로컬 확인 배포는 `develop`, `cd.yml`은 `main`만 · 첫 Q PR에서 `phase` 기본 2 · 계정 준비는 P01 머지 뒤 첫 배포 전 · CI 게이트는 커밋한 기준선 대비 · 연속 실패 생략은 Q02 · 대체 경로 조각은 PI-18 | 0 · 1.2 · 2.4 · 2.7 · 3 · 5 · 7 · 9 |
| D-103 | 과도 정리(재검토 2) | 권한 경계 묶음 안 만듦(Q17은 OIDC 역할 2개 + `sub` 고정) · `ABOUT`은 샘플 범위만(Opus 감사는 X41) · 조건부 요청은 Q04 · GR-03 Jaccard는 Q08 | 2.4 · 3 · 4.2 · 4.3 · 5 · 9 |

- 남은 사람 결정: 없음(DN-14 → D-099 · DN-71 → D-100 · DN-72 → D-101)

## 받은 설계와 다른 곳

9절이 받은 문서끼리 어긋난 곳이고, 아래는 받은 문서와 이 리포가 다른 곳이다.

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 예시 계정 ID | 받은 13 §2: `111111111111`만 | `111111111111`·`123456789012` | 리포 정책(`AGENTS.md` 3, D-017) |
| AI-DLC 설치·규칙 파일·브랜치 이름 | 받은 13 §5: 설치 3줄, `rqa-project-rules.md`, `{p0n-이름}` | AI-DLC 쓰지 않음, 규칙은 `AGENTS.md`, `<종류>/<이름>` | `inputs/README.md` 2절 · D-105 |
| 계획 크기 | 받은 13 §5: AI-DLC가 고르게 두되 `express` 권장 | AI-DLC scope 없음. 계획은 `AGENTS.md` 6절 ① 칸으로 짧게 | D-105 · D-106 |
| 머지 주체 | 받은 prompts/README §3: 머지는 사람만 | 사람이 지시하면 에이전트가 머지(D-106). 리뷰 승인은 요구하지 않고 CI 초록이 머지 조건 | `CONTRIBUTING.md` 3·4절 |
| P09 S9 증거 | "녹화본 1개" | 증거에서 뺌 | 녹화·발표 전제 무효(7절) |
| P09의 확인 시점 | P00~P08 머지 뒤 S0~S9를 한 번에 | 머지한 작업의 단계 S를 다음 배포일에 확인(묶음 추천 P03·P05·P08 뒤), P09는 전체 재확인 | 어긋남이 늦게 드러나는 것을 줄인다(D-037 · D-102) |
| 일과 뒤 삭제 | 받은 13 §8: 끝나면 `cdk destroy` | 기본은 `make pause`(스택 전부 남김). 오래 안 쓰면 반출 뒤 `make down-all` | 서버리스라 쉬는 동안 과금이 거의 없고, 지우면 Cognito 사용자·`sub`·CloudFront 도메인·판 이력이 바뀌거나 사라진다(D-093 · D-100) |
| 권한 경계 | 받은 12 #15 · 받은 P10 Q17: 2차에 경계 부트스트랩 | 만들지 않음. Q17은 OIDC 역할 2개 + `sub` 고정, 경계는 `profile = prodlike` 문서 표로만 | 1인 개인 계정에 장치가 과함(D-103) |
| 3차 범위 | 받은 13 §1: 3차는 "다 끝난 뒤 새로 정한다" / 받은 14: R01~R18 + X01~X40 | R01~R19 + X01~X44, 순서는 `14-delivery-plan.md` | 받은 14 + D-091·D-092·D-098 |
| 기술 스택 | 받은 문서의 제안값, 설계 단계에서 확정 | 확정. P00은 다시 묻지 않는다 | D-021 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 받은 12 #16의 MCP SDK 2.0 이전 안내·`MCPServer` 클래스 이름, `mcp` 버전 | P06 | 설치할 버전의 공식 문서로 확인. 이 세션에서는 확인하지 않았다 |
| 글로벌 추론 프로파일(Claude 5.5) 프리 플랜 호출·서울 단가 | 계정 준비 때 | `inputs/setup/aws_setup.md` 3절, 사람이 콘솔로(H-19 · H-21) |
| KB 숫자 필터 + HYBRID·사이드카 이름 · Glue Python 버전 · arm64 빌드 시간 · 법령 API 제·개정 이유 필드·EMA 날짜 칸·FDA Docket | P05 · P05 · P04 · P02·P03 | 사람이 WSL에서 확인(4.3절). 20분 넘으면 Actions arm64 runner. Glue 3.9 문법 규칙은 그때까지 유지(H-29 · H-31 · H-32) |
| AgentCore Gateway·Policy·Memory·Harness의 CDK 지원 | Q05·Q13·Q14 | `cdk synth`까지 에이전트, 배포는 사람이 한 번 해 보고 안 되면 제외(H-42) |
| 쉬는 동안 상시 비용(Aurora·KB·KMS·Secrets·CloudTrail 버킷, 월 4~8 USD 추정) | 첫 `make pause` 다음 날 | Cost Explorer(데이터는 하루 뒤부터)(H-41) |
| 트렌드 조사(실험 X)의 버전·날짜·서울 리전 여부 | 각 실험 시작 전 | 설치 전에 다시 확인. 서울에 없으면 도쿄에서 실험만(H-51) |
| 받은 문서의 제안값(Aurora 추가 컬럼, GSI2, CDK context 키, SF 상태 정의)이 배포에서 그대로 되는지 | 해당 영역 작업 | 배포에서 고쳐지면 같은 PR에서 기준선을 고친다 |

## 수용 기준

- [ ] 사슬 7순위와 읽는 법(1절)이 받은 `inputs/README.md`·받은 13 머리의 우선순위와 같은 순서다.
- [ ] 받은 13 §1~§8의 모든 항목(§1 8행, §2 6개, §3 입력·fetch 값, §4 순서·예외·Q05·Q17, §5, §6 정책 답 2개, §7 4행, §8 4항목)이 2절에 최종 값과 반영 문서로 있다.
- [ ] 받은 12 #1~#21이 3절에 한 줄씩 있고, #17은 "대체됨", #20·#21은 "확정"으로 표시되어 있다.
- [ ] 받은 판단 A·B·C·D·E절의 모든 항목이 4절에 0절 답과 상태 값(확정·해당 없음·배포해서 확인·사람 작업)으로 있다.
- [ ] 1차 임시 예외(받은 12 #6·#12·#13·#14·#15, 받은 판단 B4~B7·B10·B12·B18)가 5절에 "먼저 만드는 형태 → 2차 형태 → 작업"으로 있고 작업 칸이 비어 있지 않다.
- [ ] `inputs/README.md` 2절 10행과 3절 4행이 6절에 모두 있다.
- [ ] 9절의 모든 행에 푼 값과 근거(사슬 또는 `D-nnn`)가 있고, 남은 사람 결정(DN)이 없다.
- [ ] 본문의 계약 이름(`clause_key` 꼴, `RES#{run_id}#{site_code}`, `PUB-{출처}-{nnn}`, `ref_enfc`·`diff_vs_ref`, `rqa_common.schemas`, `/api/admin/models`)이 받은 문서와 글자까지 같다.
- [ ] 일정·날짜 약속, 실제 계정 ID·ARN·버킷 이름, `REF…` 코드가 문서에 없고(문서 기준일 2026-12-04 제외), 이 세션에서 직접 확인하지 않은 AWS·라이브러리 사실을 "확인함"으로 쓰지 않았다.
- [ ] `bash scripts/lint-md.sh` 통과(오류 0).
