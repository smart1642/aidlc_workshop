# 13 개인 프로젝트 덮어쓰기 (v10 기준 · 2026-12-04 · v2)

> v10 설계는 해커톤 팀용으로 쓰였다. 이 저장소는 **동률 개인 프로젝트**다. 이 문서는 v10과 다른 점만 적는다.
> **우선순위: 이 문서(13) → `DECISIONS_FOR_DONGRYUL.md` 0절(답) → `12_rulings.md` → `03`·`04`·`05` → 나머지.**
> 이 문서에 없는 것은 v10 그대로 따른다.

## 1. 한눈에

| 항목 | v10 원문 | 개인 프로젝트 |
|---|---|---|
| 범위 | 1차(한 사이클) → 2차는 나중 | **1차 + 2차 전부**. 3차는 설계가 없으므로 다 끝난 뒤 새로 정한다 |
| 사람 | 동률 + DB·ETL 담당 + 기획자 | **전부 동률** |
| 일정 | 12/4~12/11 날짜 | 날짜 없음. 문서 속 "12/7 확인" 같은 표기는 "그 단계에서 확인"으로 읽는다 |
| 개발 도구 | 리허설 Claude Code, 현장 AI-DLC v1 + Kiro | **Claude Code 하나 + AI-DLC v2**(클라우드 세션 / VS Code). Kiro 안 씀 |
| 계정 | 리허설 계정 → 해커톤 계정 | 개인 AWS 계정 1개(크레딧). 설정은 `docs/inputs/setup/aws_setup.md` |
| 저장소 | 비공개 추천 | **공개(public)** — 2절 |
| 입력 목록 | 원본 247행 CSV, `site_code = REF…` | `config/targets_public.csv` 247행, `site_code = PUB-{출처}-{nnn}` — 3절 |
| 결과 CSV `ref_enfc`·`diff_vs_ref` | 평가 때 참조 목록으로 채움 | 18칸 계약은 그대로, **항상 빈 값** |

## 2. 공개 저장소 규칙 (CLAUDE.md 절대 규칙에 더함)

1. 계정 ID·ARN·실제 버킷/테이블 이름·Cognito ID·도메인·이메일을 커밋하지 않는다. 예시 계정은 `111111111111`만.
2. `cdk.context.json`·`cdk-outputs.json`·`.env*`·`*.pem`·`aidlc.settings.local.json`·`.claude/settings.local.json`은 커밋하지 않는다.
3. gitleaks를 처음(P00 PR 검사)부터 돌린다.
4. 조직·고객 이름, 기존 시스템·테이블 이름, 비공개 데이터·코드를 넣지 않는다.
5. 수집한 원문(`raw/`·`parsed/`·`curated/`)은 S3에만. 테스트 픽스처는 직접 쓴 짧은 글이나 짧은 발췌만.
6. GitHub Actions에는 장기 키를 넣지 않는다(OIDC만, Q17).

## 3. 입력 목록

| 파일 | 내용 |
|---|---|
| `config/targets_public.csv` | 247행 전체. 칸: `site_code, url, source, stratum, category, title, kind, doc_type, fetch, dup_of, note` |
| `config/s1_sample.csv` | 첫 실행 표본 50행(국내 12 · 해외 38). 위 칸 + `pick, pick_reason` |
| `config/targets_notes.md` | 사이트 유형 확인 결과와 주의점 |

- `site_code`는 행마다 다르다(`12_rulings.md` #4의 `REF…` 꼴 대신 `PUB-…`).
- `source` 값: `LAW·MFDS·FDA·EMA·ICH·WHO·EC·OTH-{AU,CA,PH,SA,MX,MY,CN,ASEAN}`(`OTH-ASEAN`은 나라가 아니지만 같은 규칙으로 둠).
- `kind`·`fetch`·`dup_of`는 **초안**이다. 수집 코드는 이 값을 시작값으로 쓰고, 실제 응답으로 판정한 값이 다르면 실제 값을 쓰고 `docs/worklog.md`에 남긴다.
- `fetch` 값: `api_law`·`api_admrul`(국가법령 Open API) · `http` · `hub_match`(목록 화면에서 코드·이름으로 문서 찾기) · `hub_search`(식약처 게시판 검색 결과 → 글 1건) · `browser`(Playwright, Q03) · `manual`(손으로 받아 `manual_put.py`).
- `eval/sample_s1.py`는 그대로 만들되 입력은 `targets_public.csv`. 같은 결과가 나오는지 `s1_sample.csv`와 대조하는 테스트를 둔다(must 목록은 `pick=must` 행).

## 4. 범위 전부 — 만드는 순서

| 순서 | 세션 | 근거 |
|---|---|---|
| 1 | P00 → P01 → (P02 → P03) ∥ P04 → P05 → P06 → P07 · P08 | `prompts/README.md` |
| 2 | Q01 → Q19 (의존 순서) | `prompts/P10_phase2_backlog.md` |

- 1차·2차 구분은 **만드는 순서**로만 쓴다. 최종 목표는 2차까지 다 들어간 상태다.
- CDK `phase` context: P01~P08 동안은 `1`, Q 항목을 시작하면 `2`. 기능 스위치는 05 §2.2 그대로.
- 1차 쪽 임시 예외(`12_rulings.md` #6·#12·#13·#14·#15, DECISIONS B4~B7)는 해당 Q 항목에서 2차 형태로 바꾼다. 바꿀 때 계약은 덧붙이기만.
- Q05(Harness)의 "12/9 배포 성공 시에만"은 "CDK 배포를 한 번 해 보고 되면"으로 읽는다.
- Q17 CI/CD는 공개 저장소라 GitHub Actions 무료 사용 가능. 배포 워크플로는 OIDC 역할 + 수동 승인 환경.

## 5. AI-DLC v2 + Claude Code

- 버전: **v2**(`awslabs/aidlc-workflows` main, 최신 릴리스). v1·Kiro 문서(`docs/inputs/aidlc-v1/README.md`)는 참고만.
- 설치(한 번, 첫 세션이 한다):
  ```bash
  curl -fsSL https://github.com/awslabs/aidlc-workflows/releases/latest/download/install.sh | sh
  aidlc config --harness claude --mcp none --yes
  aidlc doctor
  ```
  만드는 것: `.claude/`(`/aidlc` 스킬 등), `aidlc/`(기록, 규칙은 `aidlc/spaces/default/memory/`), `aidlc.settings.json`, `.gitignore` 블록. 모두 커밋한다(`*.local.json` 제외).
- `/aidlc`는 설치 **다음 세션부터** 쓴다(스킬이 세션 시작 때 읽힘 — 추정).
- 세션 하나 = AI-DLC 작업(intent) 하나 = 브랜치 하나 = PR 하나. 시작 문구 틀:
  ```text
  /aidlc 저장소 rqa의 {P0N 또는 Qnn}를 구현한다.
  입력: docs/inputs/design/prompts/{파일}의 코드 블록(Q 항목은 P10 표의 그 행)이 요청 본문이다.
  설계는 이미 끝났다: docs/inputs/design/13_personal_overrides.md → DECISIONS_FOR_DONGRYUL.md 0절 → 12_rulings.md → 03·04·05 → 해당 영역 문서가 정본이다.
  설계 단계는 이 문서들을 근거로 짧게 하고, 문서에 없는 결정만 나에게 묻는다. 계약을 바꿔야 하면 멈춘다.
  AWS 호출·배포는 하지 않는다(코드·단위 테스트·cdk synth까지).
  끝나면 브랜치 {p0n-이름}으로 PR을 열고 보고 4칸(한 일·못 한 일·설계와 다르게 한 곳·다음 세션에 넘길 것)을 붙인다.
  ```
- 계획 크기는 AI-DLC가 고르게 두되, 설계 문서가 있으니 짧은 계획(예: `express`)을 권한다(추정 — 계획 이름은 설치본에서 확인).
- AI-DLC 산출물은 `aidlc/`에 쌓인다. v10 문서의 `aidlc-docs/` 폴더는 쓰지 않는다(정본 트리에서 `aidlc-docs/` → `aidlc/`로 읽는다).
- 프로젝트 규칙: `aidlc/spaces/default/memory/rqa-project-rules.md`에 "13 문서와 CLAUDE.md 절대 규칙을 따른다"를 둔다(첫 세션이 만든다).

## 6. 정책 답 (A10·A11)

- **A10 손으로 받는 파일**: 대상 = `fetch=manual`(OTH-CN·OTH-ASEAN) + Q03 전까지의 `fetch=browser` 행. 출처 표기는 `sources.yaml`의 `attribution`·`license` → `.meta.json`. 이용 조건을 확인 못 한 사이트의 원문은 S3에만 두고 저장소·화면 캡처로 내보내지 않는다. 로그인·CAPTCHA가 필요하면 받지 않는다.
- **A11 robots**: Disallow는 예외 없이 `BLOCKED(robots_disallow)`. 예외는 Q02 이후 `robots_override: true` + `reason`을 PR로만.

## 7. 사람이 할 일 (코드로 못 만드는 것)

| 할 일 | 언제 | 없으면 |
|---|---|---|
| AWS 계정·SSO·Bedrock·법령 API 키 | P09 배포 전 | `docs/inputs/setup/aws_setup.md` |
| `date_rules` 승인 | P03 PR 리뷰 때 | Claude가 출처별 초안(`approved: false`)을 만들고, 결과 CSV를 보고 동률이 PR로 `true`. API 필드는 승인 없이 사용 |
| Q&A 골든셋 10~20문항 · 날짜 골든셋 20건 | P08 실행 전 | P08은 형식·검사·스크립트만 만들고, 수치는 골든셋이 생긴 뒤 |
| 손으로 받는 파일 | P02 배포 뒤 | 그 행은 `BLOCKED`로 남는다 |

## 8. 비용

- 쓰는 날만 배포, 끝나면 `cdk destroy`(05 §6.3). Budgets 알람 먼저.
- 모델은 Haiku 위주. Sonnet은 조합 확인 때만, Opus 채점은 골든셋 실행 때만.
- 247건 전체 수집(Q04)과 Scheduler는 비용을 잰 뒤 켠다. Scheduler 기본은 꺼짐.
- 상시 비용 후보(배포 뒤 Cost Explorer로 확인): Aurora 저장소·KB, KMS 키, Secrets, CloudTrail 버킷.
