# 02 판정 통합

> 받은 설계 묶음 v10에서 무엇을 그대로 따르고 무엇이 달라지는지를 한 곳에 모은다: 우선순위 사슬, 개인 프로젝트 덮어쓰기, 검토 판정 21개, 동률 판단 A~E의 최종 답, 1차 임시 예외의 해소 작업, 리포 정책 차이.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 판정 순서(사슬)와 읽는 법 · 받은 13의 모든 항목이 기준선에서 갖는 최종 값 · 받은 12의 21개 판정과 반영 문서 · 받은 판단 목록 A~E의 최종 상태 · 1차 임시 예외 → 2차 해소 작업(Qnn) · 리포 정책과 다른 곳·공개용 치환 · 읽지 않는 전제 · 표기 규칙 · 사람이 정해야 남은 것 | 요구·범위 본문(→ `01-requirements.md`) · 구성·스택·폴더(→ `03-architecture.md`) · ID·S3·테이블·KB 메타데이터(→ `04-data-model.md`) · JSON 계약·CSV 18칸·SSE·도구·API(→ `05-contracts.md`) · 수집·날짜(→ `06-collect-dates.md`) · 파싱·적재(→ `07-parse-ingest-kb.md`) · 그래프(→ `08-graph.md`) · 검색·에이전트(→ `09-retrieval-agent.md`) · 웹(→ `11-web.md`) · 평가(→ `12-eval.md`) · 인프라·보안·운영(→ `13-infra-security-ops.md`) · 작업 단위 카드(→ `14-delivery-plan.md`) |

근거: 받은 00 §1·§4·§5·§7 · 받은 `_brief.md` §3~§6 · 받은 12 #1~#21 · 받은 13 §1~§8 · 받은 14 §0·§1·§3 · 받은 판단 목록(`DECISIONS_FOR_DONGRYUL.md`) 0절·A~E절 · 받은 P00·P09·P10 · 받은 prompts/README §2·§3·§6 · 받은 01 §S(끝) · 받은 05 §2.2·§3.1·§3.4·§5.3·§6.1·§7 · 받은 06 §8·§13·§15 · 받은 07 §8·§13·§17 · 받은 09 §12 · 받은 10 §4·§8·§9 · 받은 11 §1·§3·§12 · 받은 kickoff(`CLAUDE_draft.md`·`START_PROMPT.md`) · 받은 aidlc-v1 README · `docs/inputs/README.md` 2·3절 · `AGENTS.md` · `CONTRIBUTING.md` · D-013~D-018

이 문서에서 "받은 판단"은 `DECISIONS_FOR_DONGRYUL.md`, "받은 12"는 `12_rulings.md`, "받은 13"은 `13_personal_overrides.md`, "받은 14"는 `14_phase3_and_experiments.md`를 뜻한다. "동률"은 이 리포의 사람(1인)이다.

## 0. 한눈에

| 항목 | 값 |
| --- | --- |
| 사슬 | 리포 정책 → 받은 13 → 받은 14 → 받은 판단 0절 → 받은 12 → 받은 03·04·05 → 나머지(06~11·prompts) |
| 기준선과 받은 문서 | 기준선이 먼저. DDL·JSON Schema 전문은 받은 03·04 글자 그대로. `contracts/`·`db/migrations/` 코드가 생기면 그 코드가 정본 |
| 범위 | 1차(P00~P08) + 2차(Q01~Q19) 전부, 그다음 3차(R01~R18). 1차·2차는 만드는 순서이고 최종 상태는 2차. 실험 X01~X40은 선택 |
| 사람·일정 | 전부 동률(1인). 날짜 없음("12/7 확인" = 그 작업 단계에서 확인) |
| 판정 21개 | 모두 반영. #17(AI-DLC 버전)은 v2로 대체. #20·#21은 0절 B11·B12(추천대로)로 확정 |
| 판단 A~E | 확정: A1~A5·A9~A11·B1~B13·B15~B18·D 일부 · 해당 없음: A6~A8·A12·B14·C7·C10·D의 미팅 질문 · 해당 작업에서 확인: C1~C6·C8·C9·골든셋·`date_rules` 승인(4절) |
| 1차 임시 예외 | 12개 항목(받은 12 #6·#12~#15, 받은 판단 B4·B5·B6·B7·B10·B12·B18) 중 11개는 Q 번호로 풀린다(Q02·Q09·Q13·Q15·Q16·Q17, B18은 Q15 → R14). 풀 작업이 없는 것 1개(#14 SSE-S3)는 OQ-2, 승인 경로에 순서 틈이 있는 것 1개(B10)는 OQ-3 → 5절 |
| 사람이 정할 것 | 6건(9절 OQ-1~OQ-6). 스스로 정하지 않았다 |

## 1. 우선순위 사슬과 읽는 법

### 1.1 사슬

위가 우선이다. 위 문서가 답한 것은 아래 문서와 달라도 위를 따른다.

| 순위 | 문서 | 정하는 것 | 비고 |
| --- | --- | --- | --- |
| 1 | 리포 정책: `AGENTS.md` · `CONTRIBUTING.md` · `docs/inputs/README.md` 2·3절 · `agent-docs/DECISIONS.md` | 위치·브랜치·커밋·PR·머지·공개 리포·승인 장치·보고 4칸 | 6절에 차이표 |
| 2 | 받은 13 개인 프로젝트 덮어쓰기 | 범위·사람·일정·도구·계정·저장소·입력 목록·AI-DLC v2·정책 답(A10·A11)·비용 | 이 문서 2절. 단 §5의 설치·파일 이름·브랜치는 1순위로 다시 바뀜 |
| 3 | 받은 14 3차와 실험 | 3차 R01~R18, 실험 X01~X40, 3차 순서 | 받은 14는 스스로 "13 바로 다음"이라 적음 |
| 4 | 받은 판단 0절 | A~E의 최종 답 | 0절 아래의 A~E 본문 표는 원래 질문·추천이라 0절에 진다 |
| 5 | 받은 12 검토 판정 | 문서끼리 다를 때 21개 판정 | 받은 `_brief.md`·받은 00 §1은 "문서끼리 다르면 12가 우선"이라 적음 |
| 6 | 받은 03·04·05 | 계약·ID·경로·키·테이블·스키마(03·04) · 리소스·역할 이름(05) | 받은 00 §1: 다른 문서와 다르면 03·04 |
| 7 | 나머지 | 받은 00·01·02·06~11 · `_brief.md` · prompts · reference · setup · golden · aidlc-v1 · kickoff | 이 안의 순서는 1.3절 |

### 1.2 기준선과 받은 문서

| 규칙 | 내용 |
| --- | --- |
| 먼저 읽는 것 | 작업 단위(P0N·Qnn·Rnn)의 intent를 시작할 때 기준선이 첫 입력이다. 받은 문서보다 먼저 읽는다(D-018) |
| 계약 본문 | DDL·JSON Schema 전문은 기준선에 옮기지 않는다. 기준선은 이름 + 핵심 필드 표 + 받은 문서 절 포인터만 쓴다. 전문은 받은 03·04 글자 그대로 |
| 코드가 생기면 | `contracts/*.schema.json`·`db/migrations/*.sql`이 생긴 뒤에는 그 코드가 정본(받은 문서는 참고) |
| intent 산출물 | `aidlc/`의 intent 설계 산출물이 그 intent의 정본. 기준선과 다르게 정해지면 같은 PR에서 기준선을 고친다 |
| 받은 문서 | `docs/inputs/`는 고치지 않는다. 바뀐 판을 받으면 `_MMDD`를 붙여 새로 넣고 옛 판은 `archive/docs/inputs/…`로 `git mv` |
| 계약 변경 | ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸은 덧붙이기만. 바꿔야 하면 코드를 쓰지 않고 멈춘다 → `DECISIONS-NEEDED.md` |
| 문서끼리 어긋남 | 사슬로 정해지면 사슬대로 쓰고 보고의 "설계와 다르게 한 곳"에 적는다. 사슬로도 안 정해지면 9절처럼 열린 질문으로 남기고 스스로 정하지 않는다 |

### 1.3 7순위 안의 순서

받은 00 §5·받은 prompts/README §6을 합친 것이다.

| 무엇이 다른가 | 따를 문서 |
| --- | --- |
| 범위(1차·2차·3차) | 받은 `_brief.md` §3과 받은 01. 3차는 받은 14 |
| 계약·이름(ID·경로·키·테이블·스키마·도구·API·CSV) | 받은 03·04 |
| 리소스·역할 이름 | 받은 05 |
| 폴더·모듈 이름 | 받은 02 |
| 그 밖 | 그 영역 문서(받은 06~11) |

## 2. 개인 프로젝트 덮어쓰기 적용표 (받은 13)

받은 13에 없는 것은 v10 그대로다. 아래는 받은 13의 모든 항목이 기준선에서 갖는 최종 값이다.

### 2.1 §1 한눈에

| 항목 | 받은 v10 원문 | 기준선 최종 값 | 반영 문서 |
| --- | --- | --- | --- |
| 범위 | 1차(한 사이클) → 2차는 나중 | 1차 + 2차 전부(최종 상태 = 2차). 3차는 받은 14가 R01~R18로 정함 | `01-requirements.md` · `14-delivery-plan.md` |
| 사람 | 동률 + DB·ETL 담당 + 기획자 | 전부 동률(1인). 역할·담당 배정은 쓰지 않음 | `01-requirements.md` · `14-delivery-plan.md` |
| 일정 | 12/4~12/11 날짜 | 날짜 없음. "12/7 확인"은 "그 작업 단계에서 확인" | 모든 문서 |
| 개발 도구 | 리허설 Claude Code, 현장 AI-DLC v1 + Kiro | Claude Code + AI-DLC v2(2.11.3). `/aidlc`는 사람이 VS Code에서(클라우드 세션은 대신하지 않음). Kiro 안 씀 | `03-architecture.md` · `14-delivery-plan.md` |
| 계정 | 리허설 계정 → 해커톤 계정 | 개인 AWS 계정 1개(크레딧). 설정은 `docs/inputs/setup/aws_setup.md`. 에이전트는 AWS 호출·배포 안 함 | `13-infra-security-ops.md` |
| 저장소 | 비공개 추천 | 공개(public) — 2.2절 | `03-architecture.md` · `13-infra-security-ops.md` |
| 입력 목록 | 원본 247행 CSV, `site_code = REF…` | `config/targets_public.csv` 247행, `site_code = PUB-{출처}-{nnn}` — 2.3절 | `06-collect-dates.md` |
| 결과 CSV `ref_enfc`·`diff_vs_ref` | 평가 때 참조 목록으로 채움 | 18칸 계약은 그대로, 항상 빈 값(17·18칸) | `05-contracts.md` · `06-collect-dates.md` · `12-eval.md` |

### 2.2 §2 공개 저장소 규칙 6개

| # | 받은 13 규칙 | 기준선 최종 값 | 반영 문서 |
| --- | --- | --- | --- |
| 1 | 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일 커밋 금지. 예시 계정은 `111111111111`만 | 같다. 단 예시 계정은 리포 정책대로 `111111111111`·`123456789012` 두 값(`AGENTS.md` 3, D-017). 조직 이름·비밀값·비공개 데이터도 금지(`AGENTS.md` 7) | `13-infra-security-ops.md` |
| 2 | `cdk.context.json`·`cdk-outputs.json`·`.env*`·`*.pem`·`aidlc.settings.local.json`·`.claude/settings.local.json` 커밋 금지 | 같다. `*.local.json` 전부 커밋 금지(`AGENTS.md` 7) | `13-infra-security-ops.md` |
| 3 | gitleaks를 P00 PR 검사부터 | CI `policy`에 gitleaks v8.30.1이 이미 있다(D-017). P00은 빌드·테스트 잡만 더한다 | `13-infra-security-ops.md` · `15-test-strategy.md` |
| 4 | 조직·고객 이름, 기존 시스템·테이블 이름, 비공개 데이터·코드 금지 | 같다 | `13-infra-security-ops.md` |
| 5 | `raw/`·`parsed/`·`curated/`는 S3에만. 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만 | 같다 | `04-data-model.md` · `15-test-strategy.md` |
| 6 | GitHub Actions에 장기 키 없음(OIDC만, Q17) | 같다. 배포 워크플로는 OIDC 역할 + 수동 승인 환경 | `13-infra-security-ops.md` |

### 2.3 §3 입력 목록·fetch 값

| 항목 | 받은 13 값 | 기준선 최종 값 |
| --- | --- | --- |
| `config/targets_public.csv` | 247행 전체. 칸 11개: `site_code, url, source, stratum, category, title, kind, doc_type, fetch, dup_of, note` | 같다 |
| `config/s1_sample.csv` | 첫 실행 표본 50행(국내 12 · 해외 38). 위 칸 + `pick, pick_reason` | 같다. 29건 축소안(받은 12 #5)은 시간이 부족할 때의 선택지로 남는다 |
| `config/targets_notes.md` | 사이트 유형 확인 결과와 주의점 | 같다 |
| `site_code` | 행마다 다름. 받은 12 #4의 `REF…` 꼴 대신 `PUB-…` | `PUB-{출처}-{nnn}` |
| `source` 값 | `LAW·MFDS·FDA·EMA·ICH·WHO·EC·OTH-{AU,CA,PH,SA,MX,MY,CN,ASEAN}`. `OTH-ASEAN`은 나라가 아니지만 같은 규칙 | 같다 |
| `kind`·`fetch`·`dup_of` | 초안. 수집 코드는 시작값으로 쓰고, 실제 응답 판정이 다르면 실제 값을 쓰고 `docs/worklog.md`에 남김 | 같다. `docs/worklog.md` 위치는 `03-architecture.md` 열린 질문 OQ-1 |
| `fetch` 값 7개 | `api_law` · `api_admrul` · `http` · `hub_match` · `hub_search` · `browser`(Playwright, Q03) · `manual`(손으로 받아 `manual_put.py`) | 같다 |
| `eval/sample_s1.py` | 그대로 만들되 입력은 `targets_public.csv`. `s1_sample.csv`와 같은 결과인지 대조하는 테스트. must 목록은 `pick=must` 행 | 같다 |

### 2.4 §4 범위 전부 — 만드는 순서

| 항목 | 받은 13 값 | 기준선 최종 값 |
| --- | --- | --- |
| 순서 1 | P00 → P01 → (P02 → P03) ∥ P04 → P05 → P06 → P07 · P08 | 같다. 병렬은 다른 폴더만 건드리는 세션끼리(P02∥P04, P07∥P08, 받은 prompts/README §1) |
| 순서 2 | Q01 → Q19 (의존 순서) | 같다. P10의 "의존이 우선". 받은 판단 B17의 순서 제안과의 차이는 9절 OQ-1 |
| 1차·2차 구분 | 만드는 순서로만 씀. 최종 목표는 2차까지 다 들어간 상태 | 같다 |
| CDK `phase` context | P01~P08 동안 `1`, Q 항목을 시작하면 `2`. 기능 스위치는 받은 05 §2.2 그대로 | 같다 |
| 1차 임시 예외 | 받은 12 #6·#12·#13·#14·#15, 받은 판단 B4~B7은 해당 Q 항목에서 2차 형태로. 계약은 덧붙이기만 | 5절에 작업별로 풀었다 |
| Q05(Harness) | "12/9 배포 성공 시에만"은 "CDK 배포를 한 번 해 보고 되면"으로 읽음 | 같다. 안 되면 Harness 제외(받은 05 §8, 수집-R3) |
| Q17 CI/CD | 공개 저장소라 Actions 무료. 배포 워크플로는 OIDC 역할 + 수동 승인 환경 | 같다 |

### 2.5 §5 AI-DLC v2 + Claude Code

| 항목 | 받은 13 값 | 기준선 최종 값(이유) |
| --- | --- | --- |
| 버전 | v2(`awslabs/aidlc-workflows` main, 최신 릴리스) | v2 **2.11.3**, copy-runtime(D-013). v1·Kiro 문서는 참고만 |
| 설치 3줄(설치 스크립트 → `aidlc config --harness claude --mcp none --yes` → `aidlc doctor`) | 첫 세션이 한다 | 하지 않는다. 이미 설치됨(D-013·D-014, `docs/inputs/README.md` 2절). 버전 올리기는 `docs/guide/aidlc-setup.md`, `chore/aidlc-<버전>` PR로만 |
| 만드는 것 | `.claude/` · `aidlc/` · `aidlc.settings.json` · `.gitignore` 블록. `*.local.json` 제외하고 커밋 | `aidlc.settings.json`은 이 설치본에 없다. 나머지는 이미 커밋됨. `.claude/` 런타임은 공식 릴리스 그대로 두고 고치지 않는다 |
| `/aidlc` 시작 시점 | 설치 다음 세션부터(추정) | 이미 쓸 수 있다. 해당 없음 |
| 세션 = intent = 브랜치 = PR | 시작 문구 틀 + 브랜치 `{p0n-이름}` | 같다. 브랜치는 `<종류>/<이름>`(예 `feat/p02-collect`), PR 대상 `develop`. 시작 문구 틀은 `14-delivery-plan.md`에 둔다 |
| 계획 크기 | AI-DLC가 고르게 두되 짧은 계획(예 `express`) 권장(추정, 계획 이름은 설치본에서 확인) | 같다. 계획 이름은 첫 intent에서 확인 필요 |
| 산출물 | `aidlc/`. 받은 문서의 `aidlc-docs/`는 안 씀 | 같다. `aidlc/spaces/default/intents/<YYMMDD>-<label>/` |
| 프로젝트 규칙 파일 | `aidlc/spaces/default/memory/rqa-project-rules.md`를 첫 세션이 만듦 | `aidlc/spaces/default/memory/project.md`(AI-DLC가 매 단계 읽음, 이미 있음). 리포 운영 규칙은 `AGENTS.md` |

### 2.6 §6 정책 답 A10·A11

| 항목 | 받은 13 값 | 기준선 최종 값 |
| --- | --- | --- |
| A10 손으로 받는 파일 | 대상 = `fetch=manual`(`OTH-CN`·`OTH-ASEAN`) + Q03 전까지의 `fetch=browser` 행. 출처 표기는 `sources.yaml`의 `attribution`·`license` → `.meta.json`. 이용 조건을 확인 못 한 사이트의 원문은 S3에만 두고 저장소·화면 캡처로 내보내지 않음. 로그인·CAPTCHA가 필요하면 받지 않음 | 같다 |
| A11 robots | Disallow는 예외 없이 `BLOCKED(robots_disallow)`. 예외는 Q02 이후 `robots_override: true` + `reason`을 PR로만 | 같다(`AGENTS.md` 7: 예외는 Q02 이후 사유를 적어 PR로만) |

### 2.7 §7 사람이 할 일

| 할 일 | 받은 13 시점 | 기준선 최종 값 |
| --- | --- | --- |
| AWS 계정·SSO·Bedrock·법령 API 키 | P09 배포 전 | 같다. `docs/inputs/setup/aws_setup.md` |
| `date_rules` 승인 | P03 PR 리뷰 때. Claude가 출처별 초안(`approved: false`)을 만들고 결과 CSV를 보고 동률이 PR로 `true`. API 필드는 승인 없이 사용 | 같다 |
| Q&A 골든셋 10~20문항 · 날짜 골든셋 20건 | P08 실행 전. P08은 형식·검사·스크립트만 만들고 수치는 골든셋이 생긴 뒤 | 같다 |
| 손으로 받는 파일 | P02 배포 뒤. 없으면 그 행은 `BLOCKED`로 남음 | 같다 |

### 2.8 §8 비용

| 항목 | 받은 13 값 | 기준선 최종 값 |
| --- | --- | --- |
| 배포 | 쓰는 날만 배포, 끝나면 `cdk destroy`(받은 05 §6.3). Budgets 알람 먼저 | 같다. Budgets는 월 20·50·100 USD 알람 3개(받은 aws_setup §1) |
| 모델 | Haiku 위주. Sonnet은 조합 확인 때만, Opus 채점은 골든셋 실행 때만 | 같다 |
| Q04·Scheduler | 247건 전체 수집과 Scheduler는 비용을 잰 뒤 켠다. Scheduler 기본은 꺼짐 | 같다 |
| 상시 비용 후보 | Aurora 저장소·KB, KMS 키, Secrets, CloudTrail 버킷. 배포 뒤 Cost Explorer로 확인 | 같다. 확인 필요 표에 올림 |

## 3. 검토 판정 21개 (받은 12)

받은 12는 "이 표 → 03·04·05 → 나머지"로 우선한다. 기준선에서는 받은 13·받은 판단 0절 아래, 03·04·05 위다. "바뀐 점"은 받은 13·받은 판단 0절이 판정을 바꾼 곳이다.

| # | 주제 | 판정 | 바뀐 점(13·0절) | 반영 문서 |
| --- | --- | --- | --- | --- |
| 1 | `clause_key` 꼴 | `{source}/{doc_id}/{조항 경로}`. 조항 경로는 원문 표기 꼴(`211.100(a)`, `제12조의2`, `부칙/제1조`, `별표1`). 점 문법(`211.100.a`)은 ID가 아니라 검색·평가용 정규화 값 `codes`에만 | 없음(0절 B1 추천대로) | `04-data-model.md` · `05-contracts.md` · `07-parse-ingest-kb.md` |
| 2 | `agency`·`source` 값 | `LAW · MFDS · FDA · EMA · ICH · WHO · EC · OTH-{국가}`. 표본 층은 기타 8곳을 `OTHER` 하나로 | 13 §3이 국가 값을 `AU,CA,PH,SA,MX,MY,CN,ASEAN`으로 적음(0절 B2 추천대로) | `04-data-model.md` · `06-collect-dates.md` |
| 3 | 과거 판의 `doc_status` | KB·`meta.clause`·그래프에서 과거 판도 `final`, 유효 구간으로만 가름. `superseded`는 레지스트리 표시용 | 없음(0절 B3) | `04-data-model.md` · `07-parse-ingest-kb.md` · `08-graph.md` |
| 4 | 결과 행 키 | `RES#{run_id}#{site_code}`. `site_code`는 행마다 다른 코드 | 13 §3: `PUB-{출처}-{nnn}` 꼴 | `04-data-model.md` · `06-collect-dates.md` |
| 5 | 표본 건수 | 기관당 6건 7×6+8 = 50건, 3건 7×3+8 = 29건(이전 "26건"은 계산 실수) | 13 §3: `s1_sample.csv` 50행(국내 12·해외 38). 0절 E: 29건 그대로 | `06-collect-dates.md` |
| 6 | 건수 게이트(10% 감소 시 KB 수집 보류) | 2차. 1차는 KB 적재 후 스모크만. 받은 05 §3.5·받은 01 F4-04의 "1차" 표시는 이 판정으로 대체 | 0절 B4: 먼저 스모크만 만들고 Q09에서 2차 형태로 | `07-parse-ingest-kb.md` · `13-infra-security-ops.md` |
| 7 | 적재 마무리 | 전용 Lambda 없음. Step Functions SDK 통합으로 레지스트리 갱신 | 없음 | `07-parse-ingest-kb.md` · `13-infra-security-ops.md` |
| 8 | 매니페스트 작성자 | 수집 finalize Lambda가 스키마 검사 후 `manifests/{run_id}.json`을 씀 | 없음 | `06-collect-dates.md` · `05-contracts.md` |
| 9 | Pydantic 계약 모델 위치 | `rqa_common.schemas`. `rqa_common.models`는 SSM 모델 설정 전용 | 없음. 받은 P00 본문에는 `rqa_common.models`가 그대로 남아 있다 → 12가 이긴다 | `03-architecture.md` · `05-contracts.md` |
| 10 | SSE 첫 바이트 | FastAPI가 `: ping`을 바로 보내고 `meta`는 질의 처리 뒤 1번 | 없음(0절 B9) | `05-contracts.md` · `11-web.md` |
| 11 | 1차 번역 질의 | 도구 입력은 그대로 두고 `search_clauses`를 한·영으로 두 번 불러 코드가 합침 | 0절 B8 추천대로. 2차 번역 질의 튜닝은 Q11 | `09-retrieval-agent.md` |
| 12 | 1차 역할 판정 | FastAPI가 `cognito:groups`를 직접 확인. Pre-token Lambda(`rqa_role`)는 Cedar를 쓰는 2차부터 | 0절 B5: 먼저 직접 확인, Q13에서 2차 형태로 | `13-infra-security-ops.md` · `11-web.md` · `09-retrieval-agent.md` |
| 13 | 1차 Runtime의 Aurora 시크릿 | 1차만 `logwriter` + `readonly` 2개 허용. 2차에 도구 Lambda로 옮기며 해소 | 0절 B6: 먼저 2개 허용, Q13에서 해소 | `13-infra-security-ops.md` · `09-retrieval-agent.md` |
| 14 | KMS·CloudTrail 순서 | 1차는 Trail 버킷 SSE-S3. production에서 키를 Security 스택으로 | 0절 B7. 풀 Q가 P10에 없음 → 9절 OQ-2 | `13-infra-security-ops.md` |
| 15 | 부트스트랩 | 1차 기본 부트스트랩, 권한 경계는 2차 | 0절 B7: Q17에서 2차 형태로 | `13-infra-security-ops.md` |
| 16 | MCP 서버 클래스 | MCP Python SDK 2.0(2026-07-28)에서 `FastMCP`가 `MCPServer`로 바뀜(받은 문서 기준: 공식 이전 안내 확인). 문서의 "FastMCP"는 그 클래스. `mcp` 버전을 고정하고 2.x면 `from mcp.server.mcpserver import MCPServer` | 0절 E: 그대로. 버전 고정은 P06에서 확인(C6) | `03-architecture.md` · `09-retrieval-agent.md` |
| 17 | AI-DLC 버전 | 현장은 v1(`v1` 브랜치 또는 v1.0.1 태그에서 받음) | **대체됨**: 13 §5·0절 B14 취소·E → AI-DLC v2(2.11.3) + Claude Code(D-013). 이 판정은 읽지 않는다 | `03-architecture.md` · `14-delivery-plan.md` |
| 18 | 리랭크 | 2차(브리프). 원문 v9 "현장 필수"의 리랭크 표기는 v10에서 고침 | 없음. 도쿄 Cohere 리랭크는 Q11 | `09-retrieval-agent.md` |
| 19 | 수집일 기준 판의 `version_id` | 수집일(KST) `YYYY-MM-DD` + `version_basis = collection`. 시점 질의에서 제외 | 없음 | `06-collect-dates.md` · `04-data-model.md` |
| 20 | HTML 웹 문서 | 1차에 `html` 어댑터 포함(`blocks.src.adapter`에 값 추가) `(동률 확인)` | **확정**: 0절 B11 추천대로 | `07-parse-ingest-kb.md` · `05-contracts.md` |
| 21 | 평가 실행 위치·척도 | 1차는 `--target local`, LLM 채점은 정확성·근거성 각 0~2 `(동률 확인)` | **확정**: 0절 B12 추천대로. 2차 형태(`--target runtime`)는 Q17 | `12-eval.md` |

받은 12 하단 "사람이 채워야 하는 것" 4건의 최종 상태.

| 받은 12 항목 | 최종 상태 |
| --- | --- |
| 날짜 골든셋 20건 · Q&A 골든셋 10~20문항 · 파싱 골든셋 기대값 | 사람이 원문으로 확인(0절 D: 구하거나 나중에 만듦). 없는 동안 P08은 형식·스크립트만. 커밋 범위는 9절 OQ-5 |
| `sources.yaml`의 `date_rules` 승인(`approved: true`) | 0절 D: Claude 초안(`approved: false`) → 결과 CSV를 보고 동률이 PR로 승인. API 필드는 승인 없이 |
| 출처별 이용 조건·robots 예외·손으로 받는 파일의 범위 | 0절 A10·A11 → 2.6절. 출처별 이용 조건을 확인 못 한 사이트는 원문을 S3에만 둔다 |

## 4. 동률 판단 목록의 최종 상태 (받은 판단 A~E)

상태 값: **확정**(0절 답이 있고 더 정할 것 없음) · **해당 없음**(전제가 무효) · **해당 작업에서 확인**(사실 확인이 남음). 받은 판단 0절이 A~E 본문 표보다 우선한다.

### 4.1 A 꼭 정할 것 (12개)

| # | 받은 질문 | 0절 답 | 상태 |
| --- | --- | --- | --- |
| A1 | 1차 범위 구분이 맞나 | 1차 + 2차 전부. 1차·2차는 만드는 순서로만(13 §4) | 확정 |
| A2 | 1차부터 Cognito + Runtime JWT | ① 1차부터 | 확정 |
| A3·A4 | 세션(P00~P08)을 언제 · 2차를 언제·어디서 | 날짜 없음. P00부터 차례로, P08 다음 바로 Q01~Q19 | 확정 |
| A5 | 현장 AI-DLC 운전자 | 전부 동률(1인). v2는 `/aidlc`를 사람이 VS Code에서 | 확정 |
| A6 | 팀원의 리허설 참여 범위 | 전부 동률이라 팀원이 없음 | 해당 없음 |
| A7·A8 | 기획자 역할(골든셋 확인·결과 CSV 검토) · 파싱 Lambda·`revision_chain` SQL 담당 | 골든셋 확인도, 파싱·SQL도 모두 동률 | 해당 없음(역할·담당 배정). 확인과 작업은 동률이 함 |
| A9 | 저장소 공개 여부, 247행·표본 CSV·날짜 골든셋 커밋 | 공개. 원본 247행·옛 코드(`REF…`)·참조 값은 넣지 않고 `config/targets_public.csv`(PUB 코드)만 | 확정 |
| A10 | 손으로 받는 파일의 범위·출처 표기 | 추천대로 — 13 §6 | 확정 |
| A11 | robots Disallow 예외를 1차에도 허용하나 | 추천대로 — 예외 없음, 예외는 Q02 이후 사유와 PR | 확정 |
| A12 | 사전 코드 반입 가능 여부(SA #6) | 해당 없음 | 해당 없음 |

### 4.2 B 추천대로 진행 중 (18개)

| # | 정한 것 | 0절 답 | 상태 |
| --- | --- | --- | --- |
| B1 | `clause_key` 원문 표기 꼴, 점 문법은 검색용에만 | 추천대로 | 확정 |
| B2 | 기관 값 `LAW·MFDS·FDA·EMA·ICH·WHO·EC·OTH-{국가}` | 추천대로 | 확정 |
| B3 | 과거 판도 `doc_status = final`, 유효 구간으로만 가름 | 추천대로 | 확정 |
| B4 | 건수 게이트는 2차, 1차는 KB 적재 후 스모크만 | 먼저 이렇게 → Q09에서 2차 형태(5절) | 확정 |
| B5 | 1차 역할 판정은 `cognito:groups`, Pre-token Lambda는 2차 | 먼저 이렇게 → Q13(5절) | 확정 |
| B6 | 1차 Runtime의 Aurora 시크릿 2개 예외 | 먼저 이렇게 → Q13(5절) | 확정 |
| B7 | 1차 기본 부트스트랩, 권한 경계는 2차. CloudTrail 버킷 1차 SSE-S3 | 먼저 이렇게 → Q17(5절). SSE-S3의 해소는 OQ-2 | 확정(Trail 부분은 OQ-2) |
| B8 | 1차 번역 질의 = `search_clauses` 한·영 두 번 호출 | 추천대로 | 확정 |
| B9 | SSE 첫 바이트 `: ping`, `meta`는 질의 처리 뒤 1번 | 추천대로 | 확정 |
| B10 | 같은 날짜·다른 해시는 1차에 `.r2` 자동 + `same_date_review` | 먼저 이렇게 → Q02(5절). 승인 경로 틈은 OQ-3 | 확정(승인 경로는 OQ-3) |
| B11 | HTML 웹 문서 어댑터를 1차에 포함 | 추천대로 | 확정 |
| B12 | 1차 평가는 `--target local`, LLM 채점 정확성·근거성 각 0~2 | 먼저 이렇게 → Q17(5절) | 확정 |
| B13 | `common/`·`glue/`·`kg/`는 Python 3.9 문법(Glue 버전 확인 필요) | 추천대로 | 확정. Glue 버전은 P05 배포에서 확인(C3) |
| B14 | AI-DLC v1.0.1 규칙, Kiro IDE Vibe 모드 | **취소** → AI-DLC v2 + Claude Code(13 §5) | 해당 없음 |
| B15 | 2차 사유 요약 모델은 새 SSM 키 `/rqa/models/reason` | 추천대로. Q01에서 쓰기 시작 | 확정 |
| B16 | Aurora 최대 ACU 4, production 환경은 계정 분리 | 추천대로(시작값) | 확정 |
| B17 | 2차 작업 순서 제안: 평가 → 검색 → 적재 → 그래프 → 에이전트 → 안전 → 수집 → 웹 → 운영 | 추천대로. 그러나 13 §4는 "Q01 → Q19 (의존 순서)" | 확정(순서 충돌은 OQ-1) |
| B18 | 관리 화면의 "모델 바꾸기"는 2차에 보기만 | 먼저 이렇게 → Q15 보기만, 바꾸기는 R14(5절) | 확정 |

### 4.3 C 확인할 사실 (10개)

0절: C7 해당 없음. C8의 "SA"·C10 주최 시간표 해당 없음. 나머지는 `docs/inputs/setup/aws_setup.md` 8절 표대로 해당 단계에서 확인.

| # | 확인할 것 | 어디서 | 상태 |
| --- | --- | --- | --- |
| C1·C9 | 프리 플랜에서 글로벌 추론 프로파일(Claude 5.5) 호출 가능 여부 → 유료 플랜 · Claude 5.5 서울 단가 | aws_setup 3절(설정할 때) | 해당 작업에서 확인 |
| C2~C5 | KB 숫자 필터 + HYBRID·사이드카 이름 `X.txt.metadata.json`(C2, P05) · Glue Python Shell 버전(C3, P05) · WSL arm64 빌드 시간(C4, P04) · 법령 API 제·개정 이유 필드·EMA 날짜 칸·FDA Docket(C5, P02·P03) | P05·P04·P02·P03 배포 | 해당 작업에서 확인 |
| C6 | Strands·`mcp` 버전 고정(MCP Python SDK 2.x는 `MCPServer`) | P06 | 해당 작업에서 확인 |
| C8 | AgentCore Gateway·Policy·Memory의 CDK 지원 범위 | Q13·Q14. 해커톤 계정의 부트스트랩·OIDC·모델 한도(SA)는 해당 없음 | 해당 작업에서 확인 |
| C7·C10 | Kiro steering 추가 파일·v1.0.1 zip 파일 이름 · 주최 시간표 | — | 해당 없음 |

### 4.4 D 사람만 할 수 있는 일 (4개)

| 항목 | 0절 답 | 상태 |
| --- | --- | --- |
| `config/s1_sample.csv` 뽑기 | Claude가 뽑음(50건, `config/targets_notes.md`) | 확정 |
| 골든셋(Q&A·날짜·파싱) | 동률이 구하거나 나중에 만든다. 없는 동안 P08은 형식·스크립트만 | 해당 작업에서 확인(P08 실행 전) |
| `date_rules` 승인 | 추천대로 — Claude 초안(`approved: false`) → 결과 CSV를 보고 동률이 PR로 승인. API 필드는 승인 없이 | 해당 작업에서 확인(P03 PR 리뷰) |
| 12/4 AWS 미팅 질문 목록 | 해당 없음 | 해당 없음 |

### 4.5 E 이번 검토에서 드러난 것 (받은 5개를 4행으로 묶음, 번호 E1~E5는 이 문서가 붙임)

| # | 받은 내용 | 0절 답 | 상태 |
| --- | --- | --- | --- |
| E1 | AI-DLC 저장소 `main`은 v2, v1은 `v1` 브랜치·v1.0.1 태그 | AI-DLC는 v2(main·최신 릴리스). v1 내용은 참고만 | 확정 |
| E2·E3 | E2 MCP Python SDK 2.0에서 `FastMCP` → `MCPServer` · E3 표본을 줄이면 26건이 아니라 29건 | 그대로 | 확정(MCP 버전 고정은 P06에서 확인, C6) |
| E4 | 트렌드 조사(09·10 "실험 메뉴")의 버전·날짜는 조사일 기준, 출처 URL 일부 누락, re:Invent 2026 발표분 미반영 | 설치 전에 다시 확인 — 그대로 | 해당 작업에서 확인(실험 X 시작 전) |
| E5 | 개발 문서의 `(제안)`은 원문에 없어 새로 채운 것. Aurora DDL 추가 컬럼·레지스트리 결과 행·GSI2·CDK context 키·Step Functions 상태 정의는 고쳐질 수 있음 | 0절에 별도 답 없음. 표기 규칙(8절)대로 읽고 배포에서 고쳐지면 해당 PR에서 기준선을 고친다 | 해당 작업에서 확인 |

## 5. 1차 임시 예외 → 2차 해소

받은 13 §4·받은 판단 0절 B: "먼저 이렇게 만들고 해당 Q 항목에서 2차 형태로 바꾼다. 최종 상태는 2차." 바꿀 때 계약은 덧붙이기만 한다. Q 번호는 받은 P10 표와 각 영역 문서의 "2차 구현 순서"로 찾았고, 문서에 직접 적히지 않은 것은 (추정)을 붙였다.

| 항목 | 먼저 만드는 형태 [1차] | 2차 형태 | 바꾸는 작업 | 근거 |
| --- | --- | --- | --- | --- |
| 받은 12 #6 · 판단 B4 건수 게이트 | KB 적재 후 스모크만(첫 적재는 견줄 직전 실행이 없음) | 출처별 조항 수가 직전 실행보다 10% 넘게 줄면 `StartIngestionJob`을 안 부르고 운영 알림, result_code `LOAD_HELD`. 지문·일일 한도와 함께 | Q09 | 받은 07 §13·§17, 07 2차 PR `P14`, P10 Q09 |
| 받은 12 #12 · 판단 B5 역할 판정 | FastAPI가 액세스 토큰의 `cognito:groups`를 직접 확인(없으면 `user`) | Pre-token Lambda가 `rqa_role` 문자열 claim을 넣고 Cedar가 비교. Cedar가 `cognito:groups`를 바로 비교할 수 있으면 Lambda 생략 | Q13. 웹의 `rqa_role` 전환·라우트 가드(받은 10 W9)는 Q15(추정) | 받은 05 §2.2 `pretoken_lambda`·§3.4, 받은 09 §12, 받은 10 §1·§4·§9 |
| 받은 12 #13 · 판단 B6 Runtime 시크릿 | `rqa-qa-runtime`이 Aurora 시크릿 2개(`logwriter` + `readonly`)와 `bedrock:Retrieve`를 가짐(도구 3개가 Runtime 안 함수) | 도구가 Lambda 2개로 옮겨가 Runtime에서 `Retrieve`·`readonly` 시크릿을 뺀다(역할당 시크릿 1개 복귀) | Q13(받은 09 2차 PR `A11`: Runtime이 MCP 클라이언트로 전환) | 받은 05 §5.1·§5.3, 받은 09 §2·§11 |
| 받은 12 #14 · 판단 B7 일부 KMS·CloudTrail | Trail 버킷 SSE-S3, 키는 Data 스택 | production(`profile=prodlike`)에서 키를 Security 스택으로. P10에 이 전환을 맡은 Q가 없다 | **정해진 작업 없음** → OQ-2 | 받은 05 §3.1 메모·§7 |
| 받은 12 #15 · 판단 B7 일부 부트스트랩 | 기본 부트스트랩. `rqa-boundary` 정책 생성 시점은 `03-architecture.md` 10절 OQ-3 참조 | 경계 부트스트랩(`rqa-deploy-policy`로 `--custom-permissions-boundary`), `oidc_ci`·`boundary_bootstrap` 켬 | Q17 | 받은 05 §2.2·§3.1·§6.1, P10 Q17 |
| 판단 B10 같은 날짜·다른 해시 | `.r2`를 자동으로 붙이고 결과 행 `check_needed=same_date_review`(1차엔 검토함이 없음) | 새 판을 만들지 않고 새 본문을 `review/`에 보관 → 검토함 `same_label_changed` → 승인되면 `.r2` | 규칙은 Q02, 승인 화면은 Q15(받은 10 W12). 순서 틈은 OQ-3 | 받은 06 §8·§15, 받은 10 §8 |
| 받은 12 #21 · 판단 B12 평가 | `--target local`(개발자 자격 증명으로 `agent/` 코드를 프로세스 안에서), LLM 채점 정확성·근거성 각 0~2 | `--target runtime`(Cognito M2M 토큰 `rqa/ci-cognito`), main 머지 때 `eval.yml`. 채점 척도 변경은 받은 11 §10에 없으므로 0~2 유지(2차 지표는 Q16에서 확인) | `--target runtime`·`eval.yml`은 Q17(받은 11 2차 PR `E11`), 지표 전부는 Q16 | 받은 11 §3·§10·§12, 받은 05 §3.4 `rqa-ci-m2m` |
| 판단 B18 관리 화면 모델 | 1차 화면은 채팅·결과 CSV 2개뿐이라 관리 화면 없음 | Q15는 보기만(노드별 모델·수집 대상·사용자 역할 보기. 패턴 승인 화면은 Q19). 바꾸기(`PUT /api/admin/models/{node}`, allowlist 검증, 변경 이력)는 R14. 받은 10 §9의 `GET·PUT` 행과 "30초 안에 `model_cfg`" 수용 기준은 R14로 읽는다 | Q15 → R14 | 받은 10 §8·§9, 받은 14 R14 |

같은 성격의 "1차 단순형"(요청된 12개 밖, 참고).

| 항목 | 1차 | 2차 | 작업 |
| --- | --- | --- | --- |
| 수집 다운로드 Map | inline Map, 수동 시작, 표본 50건 | Distributed Map + `ResultWriter`, Scheduler(기본 꺼짐), 247건 전체 | Q04 (받은 06 §13, 2차 PR `C11`·`C15`) |
| 파싱 Map A | inline Map | Distributed Map + Textract 분기 + `_ocr/` 재사용. `parser_version`에 `+textractor-{v}` 추가 | Q06 (받은 07 §7·§8·§14, 2차 PR `P10`) |
| Glue `rqa-load` | 1개(코드는 `abox_load`·`curated_build` 함수를 차례로 부름) | kg-propose·abox-load·curated-build 3종, 코드 그대로 | Q08 (받은 07 §9·§16, 2차 PR `P13`) |
| 그래프 SQL | 도구 함수 안 고정 문자열 | `graph_sql.py`로 이동 | Q10(추정, 받은 08 §4·§7, 2차 PR `G6`) |
| 번역 질의 | `search_clauses`를 한·영으로 두 번 부름(받은 12 #11) | 번역 질의 튜닝·도쿄 리랭크·중복 접기·`codes` 필터 | Q11 (받은 09 §15, 받은 12 #18) |

## 6. 리포 정책과 다른 곳

### 6.1 받은 문서와 리포 정책의 차이 (`docs/inputs/README.md` 2절 10행)

| 받은 문서 | 이 리포 | 근거 | 영향 받는 기준선 문서 |
| --- | --- | --- | --- |
| 리포 이름 `rqa` | 이 리포(`aidlc_workshop`)에서 개발 | D-015 | `03-architecture.md` |
| 설계 문서 `docs/design/`·`docs/setup/` 등 | `docs/inputs/` 아래 | `AGENTS.md` 1 | 모든 문서 |
| AI-DLC 설치 스크립트 → `aidlc config` | 2.11.3이 이미 설치됨(copy-runtime). 버전 올리기는 `docs/guide/aidlc-setup.md` | D-013·D-014 | `14-delivery-plan.md` |
| 규칙 파일 `memory/rqa-project-rules.md`·`aidlc.settings.json` | `memory/project.md`. `aidlc.settings.json`은 이 설치본에 없음 | `.claude/CLAUDE.md` | `14-delivery-plan.md` |
| 브랜치 `p00-kickoff` 등 `p0n-이름` | `<종류>/<이름>`(예 `feat/p00-kickoff`), PR은 `develop` 대상 | `CONTRIBUTING.md` 2 | `14-delivery-plan.md` |
| 클라우드 세션에서 `/aidlc` 진행 | `/aidlc`는 내 PC VS Code에서만. 클라우드 세션은 질문·게이트를 대신하지 않음 | `AGENTS.md` 6 | `14-delivery-plan.md` |
| 루트 `CLAUDE.md`에 규칙 | 규칙은 `AGENTS.md` 한 곳(`CLAUDE.md`는 import만). rqa 규칙은 `AGENTS.md` 7절 | `AGENTS.md` | `03-architecture.md` |
| 산출물 `aidlc-docs/` | `aidlc/spaces/default/intents/` | 받은 13 §5 | `03-architecture.md` |
| P00이 만드는 PR 검사 워크플로·gitleaks | CI `policy`에 gitleaks 이미 있음. P00은 빌드·테스트 잡만 더함 | D-017 | `13-infra-security-ops.md` · `15-test-strategy.md` |
| 문서 속 날짜·일정(12/4~12/11) | 날짜 없음. "그 단계에서 확인"으로 읽음 | 받은 13 §1, `AGENTS.md` 4 | 모든 문서 |

### 6.2 공개용 치환 (`docs/inputs/README.md` 3절, D-016)

| 항목 | 이 리포에서 쓰는 값 |
| --- | --- |
| 기준 목록 코드 | `PUB-{출처}-{nnn}` — `config/targets_public.csv`와 행 순서·URL로 1:1(247건). 골든셋도 같은 코드. 옛 코드 `REF…`는 쓰지 않는다 |
| 결과 CSV 17·18칸, 평가 옵션 | `ref_enfc` · `diff_vs_ref`, `--ref-list`(참조 목록과 비교하는 참고 칸, 항상 빈 값) |
| 표현 | 조직 내부를 가리키는 말은 일반 용어(기존 시스템·이전 검증·비공개 데이터 등) |
| 골든셋 | 제목 `rqa — 골든셋`, 파일명 `golden_set_v0.1.html` |

## 7. 받은 문서에서 읽지 않는 것 (무효가 된 전제)

| 받은 문서의 전제 | 이 리포에서 읽는 법 |
| --- | --- |
| 일정·날짜(12/4~12/11, 리허설 12/7~9, 현장 12/10~11, "12/7 확인"·"12/8 확인"·"12/9 마무리") | 그 작업(P·Q·R) 단계에서 확인. 문서 기준일 2026-12-04와 지난 조사 날짜는 써도 된다 |
| 팀·역할(동률 리드, DB·ETL 담당, 기획자, 받은 판단 A5~A8, "동률이 정할 것") | 전부 동률(1인). 역할·담당 배정 없음 |
| 해커톤·리허설·현장 구분, 발표·녹화·준비물·주최 시간표·SA 미팅·반입 허용 범위 | 구분 없음. 1차·2차는 만드는 순서. 받은 P09 S9의 "녹화본 1개"는 증거에서 뺀다 |
| Kiro·AI-DLC v1(`docs/inputs/aidlc-v1/`, `.kiro/steering`, "Using AI-DLC", 받은 12 #17, 받은 판단 B14·C7) | AI-DLC v2 + Claude Code. v1 문서는 참고만 |
| 계정 3단계(리허설 계정 → 해커톤 계정 → 이후, 운영-R18, SA #13) | 개인 AWS 계정 1개. context 키 이름(`allowed_accounts` 등)은 계약이라 바꾸지 않는다 |
| 비공개 저장소 가정(받은 prompts/README §2 1·4번, 받은 판단 A9 추천) | 공개. 원본 247행·참조 목록·기존 시스템 코드를 넣지 않는다 |
| 옛 코드 `REF…`, 참조 값 | `PUB-{출처}-{nnn}`. 결과 CSV 17·18칸은 항상 빈 값 |
| 정본 폴더 목록의 `aidlc-docs/`, 받은 aidlc-v1의 `aidlc-docs/` | `aidlc/`로 읽는다. 폴더 정본에서 `aidlc-docs/`는 뺀다 |
| "머지는 사람만"(받은 prompts/README §3 5번), "동률이 PR을 리뷰하고 머지" | 사람이 요청하면 에이전트가 Squash 머지(D-014). 리뷰어가 없으므로 PR 올리기 전에 스스로 diff를 읽는다(`CONTRIBUTING.md` 3) |
| "세션 1개 = Claude Code 클라우드 세션 1개", 코드 블록을 새 세션에 붙여 넣기 | intent 1개 = 브랜치 1개 = PR 1개. `/aidlc`는 사람이 VS Code에서 시작한다 |
| P09 체크리스트의 날짜·계정(`12/7·12/8 칸`, "12/9 마무리", 리허설 계정) | 단계 S0~S9와 증거는 유지, 날짜 칸은 "그 단계에서"로. 사람(WSL)이 P00~P08 머지 뒤 돌린다 |
| 시간 한도("리허설 2시간·현장 30분 넘게 막히면", 클라우드 세션 30분) | 시작값(추정)으로만 읽는다. 막히면 "못 한 일"로 보고하고(`AGENTS.md` 7 보고 4칸) 사람이 정한다 |
| 받은 `CLAUDE.md` 초안·`kickoff/` | 이 리포 정책으로 대체됨. 규칙은 `AGENTS.md` 7절 |

## 8. 표기 규칙

| 표기 | 뜻 |
| --- | --- |
| `[1차]` · `[2차]` · `[3차]` | 만드는 순서. 가능한 곳에 작업 ID(P0N·Qnn·Rnn)를 같이 쓴다. `[1차 생성/2차 채움]`은 테이블·필드·리소스를 1차에 만들고 값은 2차부터 |
| `(제안)` | 받은 문서 작성자가 원문에 없이 정한 것. 리뷰 때 우선 확인 |
| `(확인 필요)` | 배포·문서로 확인해야 하는 것. 코드는 설정값으로 빼고 `TODO(확인 필요)` 주석 |
| `(확인)` · `(추정)` | 받은 문서가 원문에서 확인했다고 적은 사실 / 추정. 이 세션에서 직접 확인한 것이 아니다 |
| 시작값 | 숫자 기준은 모두 시작값(추정). 바꾸면 값과 이유를 `docs/worklog.md`에 |
| `영역-R번호` | 결정 번호(원문 결정 기록 109개). 영역: 인프라·수집·적재·그래프·검색·에이전트·웹·권한·운영·이후. 정본은 아키텍처 v10 HTML(`docs/inputs/reference/`)의 "결정 기록" 탭 |
| `원문 a9_XX` | 아키텍처 v10 HTML의 탭(받은 `_brief.md` §6): a9_01 전체 구성도 · a9_02 인프라·네트워크 · a9_03 데이터 수집 · a9_04 파싱·적재 · a9_05 에이전트 흐름 · a9_06 웹 · a9_07 권한·정책 · a9_08 그 외 · a9_09 구현 시나리오·대응 · a9_10 결정 기록 · a9_11 변경 이력 · c8·p8 = 09·10 문서(v10) |
| 작업 ID | P00~P08(1차) · P09(사람이 WSL에서 도는 배포 체크리스트) · P10(2차 목록) · Q01~Q19(2차) · R01~R18(3차) · X01~X40(실험, 선택) |
| 인용 꼴 | `받은 06 §4-3` = `docs/inputs/design/06_collect.md` 4-3절 · `받은 P02` = `prompts/P02_collect.md` · `D-015` = `agent-docs/DECISIONS.md` |

## 9. 열린 질문

받은 문서끼리 어긋나거나 답이 없는데 사슬로도 정해지지 않은 것이다. 스스로 정하지 않았고, 아래 "임시 읽기"는 사람이 정하기 전까지의 작업 방식일 뿐이다. 사람이 정할 것은 `DECISIONS-NEEDED.md`에 올린다.

| # | 질문 | 받은 문서 | 임시 읽기 | 필요한 때 |
| --- | --- | --- | --- | --- |
| OQ-1 | Q 작업 순서: 받은 판단 B17(평가 → 검색 → 적재 → 그래프 → 에이전트 → 안전 → 수집 → 웹 → 운영)을 따르나, 받은 13 §4·P10의 Q01 → Q19를 따르나 | 0절 B17 "추천대로" · 받은 13 §4 "Q01 → Q19 (의존 순서)" · P10 "의존이 우선" | 사슬상 13이 위이므로 Q01 → Q19. 의존을 어기지 않는 한 B17 순서로 바꾸는 것은 사람이 정한다 | Q01 시작 전 |
| OQ-2 | 받은 12 #14(Trail 버킷 SSE-S3, production에서 키를 Security로)를 풀 작업과 시점 | 받은 05 §3.1 메모·§7 · P10에 해당 Q 없음 | 2차 최종에서도 SSE-S3 유지. 키 이동은 `profile=prodlike`를 쓸 때만 | Q17 전 |
| OQ-3 | `.r2` 자동 부여를 Q02에서 끄면 승인 화면(Q15)이 생기기 전까지 승인 경로가 없다 | 받은 06 §8(1차 자동)·§15(검토 뒤 `.r2`) · P10 Q02 의존 P02만, Q15 의존 P07·Q08 | Q02에서 `review/` 보관·`same_label_changed` 기록까지, `.r2` 승인은 Q15 이후(추정). 그 사이 자동 유지 여부는 사람 | Q02 전 |
| OQ-4 | Q19 "화면에서 승인 → PR 후보 생성"과 받은 10 §8 "웹은 Git에 쓰지 않음, 승인은 PR 링크 기록" | P10 Q19 · 받은 10 §8 · 받은 13 §7(동률이 PR로 `true`) | "PR 후보"는 사람이 올릴 패치·링크를 만드는 것까지로 읽고 웹이 Git에 쓰지 않는다 | Q19 전 |
| OQ-5 | 사람이 만든 날짜·Q&A 골든셋 값을 공개 리포에 커밋하나 | 받은 11 §1·§1-3: Q&A는 커밋, 날짜는 "참조 목록에서 출발 → 동률 확인". 0절 D는 만드는 주체만 답함. 골든셋 v0.1은 D-016으로 이미 공개용 | 새 날짜 골든셋은 참조 목록을 쓰지 않고 공개 문서 원문으로만 만든 값만 커밋(추정). 확신이 없으면 로컬 | P08 실행 전 |
| OQ-6 | CI 게이트 기준값(test r@5가 직전 main보다 0.1 넘게 하락, 인용 정확도 < 0.85, `cannot_answer` 적절성 < 0.8, promptfoo 실패 > 0) | 받은 11 §12 "값은 동률 확인". 0절에 답 없음 | 시작값(추정)으로 구현하고 바꾸면 `docs/worklog.md`에 | Q17 전 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 예시 계정 ID | 받은 13 §2: `111111111111`만 | `111111111111`·`123456789012` | 리포 정책(`AGENTS.md` 3, D-017) |
| AI-DLC 설치·규칙 파일·브랜치 이름 | 받은 13 §5: 설치 3줄, `rqa-project-rules.md`, `{p0n-이름}` | 설치 생략, `project.md`, `<종류>/<이름>` | `docs/inputs/README.md` 2절 |
| 머지 주체 | 받은 prompts/README §3: 머지는 사람만 | 사람이 요청하면 에이전트가 Squash 머지 | D-014 |
| P09 S9 증거 | "녹화본 1개" | 증거에서 뺌 | 녹화·발표 전제 무효(7절) |
| Pydantic 모델 위치 | 받은 P00 본문: `rqa_common.models` | `rqa_common.schemas` | 받은 12 #9. 12 #9는 "P00 문구 고침"이라 적었으나 받은 P00 파일에는 `models`가 남아 있음(이 세션에서 P00을 읽고 확인) |
| 받은 06 §8의 "§14" 참조 | "2차에는 검토 승인 뒤에만 붙임, §14" | §15(가짜 개정·차단 대응)의 `same_label_changed` 행으로 읽음 | 받은 06 §14는 브라우저 수집, §15 표에 해당 규칙이 있음(소제목 grep으로 확인) |
| 관리 화면 모델 바꾸기 | 받은 10 §8·§9·2차 수용 기준: Q15 시점에 `PUT`과 30초 반영 | Q15는 보기만, 바꾸기는 R14 | 받은 판단 B18·받은 14 R14가 위. `PUT /api/admin/models/{node}` 경로 이름은 계약으로 유지 |
| 3차 범위 | 받은 13 §1: 3차는 "다 끝난 뒤 새로 정한다" | R01~R18 + X01~X40 | 받은 14가 작업 목록으로 정함 |
| 보강 제안(결정 필요) | — | 이 문서는 계약을 바꾸지 않는다. 보강안은 `10-graphrag-review.md`에 두고 채택은 사람이 `DECISIONS-NEEDED.md`에서 정한다(D-018) | 이 문서에서 새로 낸 보강안 없음 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| AI-DLC 2.11.3의 계획(scope) 이름 중 짧은 계획(받은 13의 `express`)이 있는지 | 첫 intent(P00) | 사람이 VS Code에서 `/aidlc`를 시작할 때 `.claude/scopes/`와 `/aidlc --help`로 확인 |
| 받은 12 #16의 MCP SDK 2.0 이전 안내·`MCPServer` 클래스 이름, `mcp` 버전 | P06(C6) | 설치할 버전의 공식 문서로 확인. 이 세션에서는 확인하지 않았다 |
| 글로벌 추론 프로파일(Claude 5.5) 프리 플랜 호출·서울 단가 | 설정 때(C1·C9) | `docs/inputs/setup/aws_setup.md` 3절, 사람이 콘솔로 |
| KB 숫자 필터 + HYBRID·사이드카 이름(C2) · Glue Python 버전(C3, B13) · arm64 빌드 시간(C4) · 법령 API 제·개정 이유 필드·EMA 날짜 칸·FDA Docket(C5) | P05·P04·P02·P03 배포 | 사람이 WSL에서 확인(받은 P09 S3·S4). 20분 넘으면 Actions arm64 runner. Glue 3.9 문법 규칙은 그때까지 유지 |
| AgentCore Gateway·Policy·Memory·Harness의 CDK 지원 | Q13·Q14·Q05(C8) | `cdk synth`까지 에이전트, 배포는 사람이 한 번 해 보고 안 되면 제외 |
| 배포 뒤 상시 비용(Aurora·KB·KMS·Secrets·CloudTrail 버킷) | 첫 배포 뒤 | Cost Explorer(데이터는 하루 뒤부터) |
| 트렌드 조사(실험 X)의 버전·날짜·서울 리전 여부 | 각 실험 시작 전(E4) | 설치 전에 다시 확인. 서울에 없으면 도쿄에서 실험만 |
| 받은 문서의 `(제안)` 값(Aurora 추가 컬럼, GSI2, CDK context 키, SF 상태 정의) | 해당 영역 작업 | 배포에서 고쳐지면 같은 PR에서 기준선을 고친다 |

## 수용 기준

- [ ] 사슬 7순위와 읽는 법(1절)이 받은 `docs/inputs/README.md`·받은 13 머리의 우선순위와 같은 순서다.
- [ ] 받은 13 §1~§8의 모든 항목(§1 8행, §2 6개, §3 입력·fetch 값, §4 순서·예외·Q05·Q17, §5, §6 A10·A11, §7 4행, §8 4항목)이 2절에 최종 값과 반영 문서로 있다.
- [ ] 받은 12 #1~#21이 3절에 한 줄씩 있고, #17은 "대체됨", #20·#21은 "확정(0절 B11·B12)"으로 표시되어 있다.
- [ ] 받은 판단 A1~A12·B1~B18·C1~C10·D·E가 4절에 0절 답과 상태 값(확정·해당 없음·해당 작업에서 확인)으로 있다.
- [ ] 1차 임시 예외 12개(받은 12 #6·#12·#13·#14·#15, B4·B5·B6·B7·B10·B12·B18)가 5절에 "먼저 만드는 형태 → 2차 형태 → 작업"으로 있고, 근거가 불명확한 Q 번호에 (추정)이 붙어 있다.
- [ ] `docs/inputs/README.md` 2절 10행과 3절 4행이 6절에 모두 있다.
- [ ] 7절이 일정·팀·해커톤·Kiro·v1·계정 3단계·비공개 저장소·`REF…`·`aidlc-docs/`·"머지는 사람만"·P09 날짜를 어떻게 바꿔 읽는지 적는다.
- [ ] 본문의 계약 이름(`clause_key` 꼴, `RES#{run_id}#{site_code}`, `PUB-{출처}-{nnn}`, `ref_enfc`·`diff_vs_ref`, `rqa_common.schemas`, `/api/admin/models`)이 받은 문서와 글자까지 같다.
- [ ] 일정·날짜 약속, 실제 계정 ID·ARN·버킷 이름, `REF…` 코드가 문서에 없고(문서 기준일 2026-12-04 제외), 이 세션에서 직접 확인하지 않은 AWS·라이브러리 사실을 "확인함"으로 쓰지 않았다.
- [ ] `npx --yes markdownlint-cli2@0.24.2 "agent-docs/design/02-resolutions.md"` 오류 0.
