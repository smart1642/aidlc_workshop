# HANDOFF — 내가 직접 확인·설정할 것

> 매번 보는 문서 2개 중 하나: 이 문서(**확인할 것**) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)(**정할 것**, 지금 없음).
> 모양: `- [ ] **H-nn 이름** — 할 일 → ✔ 이렇게 되면 체크`. 표기: `[x]` 확인됨 · `[~]` 일부만 · `[ ]` 아직.
> 번호(`H-nn`)는 재사용하지 않고 작업 순으로 붙인다(D-020). 끝나면 `[x]`로 두거나 지운다. AWS·사이트 동작은 클라우드 세션이 확인하지 않았다.

## 0. 지금 할 일 (개발 시작까지)

1. H-03 · H-04 · H-05(리포 설정) → 2. H-06 · H-08(내 PC) → 3. H-14(기준선 훑어보기) → 4. H-12(P00 시작).

## 1. 리포 시작

- [x] **H-01 기본 브랜치 `develop`** — 설정됨(2026-12-04 GitHub API로 확인: 기본 브랜치 `develop`, 머지 뒤 브랜치 자동 삭제 켜짐)
- [x] **H-02 이 설정을 `develop`에 반영** — 에이전트가 PR → Squash 머지 (결과는 PR 링크·`agent-docs/PROGRESS.md`)
- [ ] **H-03 머지 옵션·ruleset** (클라우드 세션은 설정 변경이 막혀 직접. 2026-12-04 API 기준: 자동 삭제는 켜짐, rebase 머지 허용·auto-merge 꺼짐은 아직 기본값) — [GitHub 설정 2·3절](docs/guide/github-settings.md#2-머지-옵션) → ✔ [5절 확인](docs/guide/github-settings.md#5-확인) 3줄 모두 예상대로
- [ ] **H-04 보안 설정** — [GitHub 설정 4절](docs/guide/github-settings.md#4-보안actions) → ✔ Dependabot alerts·security updates·Private vulnerability reporting Enabled (Secret scanning·Push protection은 이미 Enabled 확인)
- [ ] **H-05 옛 초안 브랜치 삭제** — `claude/gallant-allen-profey`는 [`archive/team-plan-aidlc-v1-kiro.md`](archive/team-plan-aidlc-v1-kiro.md)에 정리함(클라우드 세션은 삭제가 막힘) → GitHub → Branches → 휴지통 → ✔ 목록에서 사라짐

## 2. 내 PC 준비

- [ ] **H-06 훅 켜기(clone마다)** — [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번) → ✔ `git config core.hooksPath` = `.githooks`, `git commit -m "test"`가 형식 오류로 막힘
- [x] **H-07 AI-DLC 2.11.3 설치** — 에이전트가 클라우드에서 설치·커밋(체크섬 OK, `--doctor` 0 problems). 내 PC에는 bun만 있으면 됨(`bun --version`)
- [ ] **H-08 VS Code에서 처음 켜기** — [AI-DLC 설치 4절](docs/guide/aidlc-setup.md#4-vs-code에서-처음-켜기) → ✔ 훅 승인·재시작 뒤 `/aidlc --doctor` 오류 0
- [x] **H-09 설계 문서 넣기** — 에이전트가 rqa 설계 묶음·골든셋을 공개용으로 `docs/inputs/`·`config/`에 넣음(D-015, D-016). `check-policy: OK`·gitleaks 기록 검사 이상 없음

## 3. 개발 시작 전

- [ ] **H-10 넣은 자료 훑어보기** — [`docs/inputs/README.md` 3절](docs/inputs/README.md#3-공개용-정리-d-016)의 코드·칸 이름 → ✔ 어색하거나 더 고칠 말이 없음(있으면 알려 주기)
- [x] **H-11 CI gitleaks 첫 실행** — PR [#2](https://github.com/smart1642/aidlc_workshop/pull/2)와 머지 뒤 `develop`에서 `policy` 초록(gitleaks 포함)
- [ ] **H-12 첫 작업(P00) 시작(내 PC)** — H-14 뒤에 `git pull` → `git switch -c feat/p00-kickoff` → VS Code → [`14-delivery-plan.md` 9절](agent-docs/design/14-delivery-plan.md)의 P00 시작 문구로 `/aidlc --scope classic …` → ✔ AI-DLC가 기준선이 답한 것은 다시 묻지 않고 P00 계획을 냄(스택은 D-021 값 확인만)
- [ ] **H-13 골든셋 날짜 다시 확인** — 받은 골든셋 기준일 2026-12-04, `verified=draft` 2건은 브라우저로 채울 것([골든셋 README 6절](docs/inputs/golden/v0.1/README_golden_v0.1.md)) → ✔ 평가(P08) 전에 날짜·draft 2건 확인(H-36과 함께)
- [ ] **H-14 설계 기준선 훑어보기** — [`agent-docs/design/README.md`](agent-docs/design/README.md) → `01`(범위) · `03`(구성·스택) · `14`(작업 순서·AI-DLC 진행) · `17`(실험) · [`DECISIONS-NEEDED.md` 2.1절](DECISIONS-NEEDED.md)(한 번 볼 만한 결정 9건, 2차 재검토 D-099~D-103 포함) → ✔ 범위·순서·스택에 이견 없음(있으면 D-번호로 알려 주기)
- [x] **H-15 남은 결정 3건** — 2차 재검토에서 닫음: DN-14 → D-099(사람이 (나) 선택) · DN-71 → D-100 · DN-72 → D-101(추천대로)

## 4. 1차 (P00~P09)

- [ ] **H-16 P00 게이트** — P00의 질문·게이트에 직접 답·승인(스택은 D-021 확인, 버전 핀·`team.md` 실천 규칙 확정). 첫 실행에서 `/aidlc --status`로 Guard Policy를 보고 기본(off) 유지 또는 `--guard-policy strict`를 직접 고름(`14-delivery-plan.md` 9.1) → ✔ `aidlc/spaces/default/memory/team.md`가 생기고 `make check`가 통과하는 뼈대 PR이 열림 (`14-delivery-plan.md` 9절)
- [ ] **H-17 작업마다** — `/aidlc --scope <추천 scope>` 질문·게이트·승인, PR 리뷰·머지 → ✔ CI 초록, 머지 전 diff 전체를 한 번 읽음, 보고 4칸(한 일 / 못 한 일 / 설계와 다르게 한 곳 / 다음에 넘길 것) 확인 (`14-delivery-plan.md` 1·9절)
- [ ] **H-18 새 CI 잡을 필수 체크에(P00 머지 뒤, 그 뒤 잡이 늘 때마다)** — ruleset의 필수 체크에 `build-test`·`py39`(P00) · `pg`(P01) · `web`(P07)를 더함 → ✔ [GitHub 설정 3절](docs/guide/github-settings.md)의 필수 체크 목록과 `.github/workflows/ci.yml` 잡 이름이 같음
- [ ] **H-19 계정 준비(P01 머지 뒤, 첫 배포 전)** — 루트 MFA · 플랜 확인 · Budgets 월 20·50·100 USD 알람 3개(실제 + 예측, 크레딧·환불 제외) → ✔ 알람 3개 존재, 프리 플랜이면 유료 전환 여부 확인(받은 판단 C1) (`13-infra-security-ops.md`)
- [ ] **H-20 로그인(첫 배포 전)** — IAM Identity Center · `aws configure sso --profile rqa` → ✔ `aws sts get-caller-identity`가 계정 반환(계정 값은 리포에 쓰지 않음)
- [ ] **H-21 모델·한도(첫 배포 전)** — Bedrock 모델(Haiku·Sonnet·Opus 5.5, Titan V2) · 도쿄 Rerank 접근 · 서비스 한도(Lambda 동시 실행·Bedrock·Textract) → ✔ `list-inference-profiles`에 claude 프로파일 · `converse` ping 성공, 한도 값을 `docs/worklog.md`에, 모델 ID는 `config/models.yaml`에만
- [ ] **H-22 WSL 도구(첫 배포 전)** — AWS CLI v2 · Node 24.22.2 · `aws-cdk@2` · `uv` · Docker buildx arm64 · `cdk bootstrap` 1회 → ✔ 버전 명령이 모두 나오고 buildx에 arm64, 부트스트랩 스택 생성
- [ ] **H-23 계정 수준 가드(첫 배포 전)** — S3 계정 퍼블릭 액세스 차단 켜기 · Bedrock 모델 호출 로깅이 꺼져 있는지 확인(질문 원문이 따로 쌓이지 않게) → ✔ 설정 화면에서 둘 다 확인 (`13-infra-security-ops.md` 사람이 할 일 표)
- [ ] **H-24 법령 Open API 키(P02 배포 전)** — 키 신청 → ✔ 승인 메일, `RqaData` 배포 뒤 시크릿 `rqa/law-api`에 값 존재
- [ ] **H-25 수집기 연락처 값(P02 배포 전)** — CDK context `collector_contact`에 연락 수단을 넣음(커밋하지 않음, D-028) → ✔ 수집 실행 요약에 "연락처 없음" 경고가 없음(비워 두면 이름·버전만 보냄)
- [ ] **H-26 표본 쏠림 확인(P02 전)** — `config/s1_sample.csv` 50건의 쏠림을 손으로 확인 → ✔ 그대로 써도 됨(표본 대조 테스트의 기준. 골든 정답 문서는 `config/golden_docs.csv`로 따로 더해 64행을 수집한다, D-031)
- [ ] **H-27 손으로 넣을 문서(P02 배포 뒤, S1)** — 자동 수집이 안 되는 행(표본 50행 기준 22 = 허브 16 · 브라우저 4 · 수동 2, 첫 실행 64행 기준 30 — 자동화율 분모는 34) 중 **골든 정답 문서와 MFDS·ICH 층부터** 직접 주소를 `sources.yaml`에 적거나 `manual_put.py`로 넣음(D-029) → ✔ 8개 층이 모두 1건 이상 수집됨, 실행 요약의 "손으로 받을 행" 목록이 줄어듦(로그인·CAPTCHA 사이트는 받지 않음) (`06-collect-dates.md`)
- [ ] **H-28 출처별 이용 조건(출처마다, P02·Q02)** — 이용 조건 · robots 예외 · 손 파일 범위 판단 → ✔ `sources.yaml`의 `attribution`·`license`에 기록, 조건 미확인 원문은 S3에만(`license`가 적힌 출처만 파싱 골든셋에 짧게 발췌, D-101)
- [ ] **H-29 실사이트 1건씩(P02 배포 뒤)** — `tests/live`로 기관별 1건 수집 · 법령 API 응답 픽스처 · 식약처·기타 4곳 확인 → ✔ 사이트별 1건 수집, 필드 이름이 픽스처와 같고 결과를 `docs/worklog.md`에
- [ ] **H-30 `date_rules` 승인(P03 PR → S2)** — Claude 초안(`approved: false`)을 PR에서 `true`로 → ✔ 결과 CSV를 보고 확인(API 필드는 승인 없이)
- [ ] **H-31 파싱 컨테이너(P04 머지 뒤, S3)** — ARM64 빌드(`make build-images`) + RIE 스모크 HWPX·PDF 1건씩 → ✔ 스모크 2건 통과 · `kordoc` 버전 고정(20분 넘으면 arm64 러너 검토)
- [ ] **H-32 KB 스모크(P05 뒤, S4)** — `eval/kb_smoke.py --run-id <run_id>` · 숫자 필터 + HYBRID `Retrieve` 1회 → ✔ 검사 6개 통과(실패 문서 0 · 자기 검색 20개 중 19개 이상 · 기관별 질의 · 필터 · 과거 시점 누수 0 · 옛 판이 현행으로 0) (`07-parse-ingest-kb.md`)
- [ ] **H-33 Aurora 재개 지연(P05 뒤 아무 배포일)** — 0 ACU에서 깨어나는 시간 3회 측정(실험 X24를 이 확인으로 흡수) → ✔ 값을 `docs/worklog.md`에, 재시도 설정(`aurora.resume_retries`, `03-architecture.md`)과 맞는지 확인
- [ ] **H-34 인증 방식(P06)** — Cognito + Runtime JWT 인바운드가 배포에서 동작 → ✔ 토큰 없는 호출 거부 · 다른 사용자의 `/stop` 거부(D-065)
- [ ] **H-35 웹 배포 확인(P07 뒤, S0·S8)** — POST·SSE 왕복(웜 기준 = 직전 질문 뒤 5분 안: 첫 바이트 1초 · `meta` · 첫 `stage` 5초 안, 콜드 값은 기록만) · Function URL 직접 호출 403 · 토큰 없는 `/api/chat` 401 · 인용 `[n]` 클릭 시 카드 포커스 · CSV가 엑셀에서 한글 정상 → ✔ 전부 예상대로 (`11-web.md`)
- [ ] **H-36 골든셋 검수·보완(P08 실행 전)** — Q&A 10~20문항(+답 없음 6~8 목표) · 날짜 20건 정답 검수. 골든 G14(FDA BIMO 최종본 483 답변 기한) 확인 · 국내 질문 4~5개 추가 · 날짜 골든 1건 추가 · `verified=draft` 2건(`PUB-LAW-015`·`PUB-MFDS-012`) 채움 · 골든 G05·G19 정답 문서 확인 → ✔ `make check-gold` 통과, `verified` 문항 10 이상 (`12-eval.md`)
- [ ] **H-37 평가 실행(P08 · Q16)** — 실제 호출 수 확인 뒤 `--yes` → ✔ dev·test 지표를 `docs/worklog.md`에(Budgets 50 USD 알림이 오면 채점·일괄 평가 중단)
- [ ] **H-38 조합 모델 비교(P08)** — 같은 골든셋으로 Haiku 대 Sonnet 1회(D-057) → ✔ 세 기준(인용 탈락률 · 정확성 · 거짓 거절률)과 선택을 `docs/worklog.md`에, 바꾸면 `config/models.yaml`의 `compose` 값을 PR로 고침(SSM은 배포 때 그 값으로 만들어짐, D-100)
- [ ] **H-39 배포 전 점검(배포할 때마다)** — `make check` 통과, `aws sts get-caller-identity`의 계정이 `allowed_accounts`에 있는지 눈으로 확인 → ✔ 둘 다 확인 뒤 `make deploy`
- [ ] **H-40 P09 전체 확인·1차 릴리즈** — 배포 확인 S0~S9(작업을 머지할 때마다 해당 단계를 먼저 확인했으면 재확인만, D-037) → ✔ 단계마다 증거와 수치를 `docs/worklog.md`에, 끝나면 `make pause`(오래 안 쓰면 반출 뒤 `make down-all`, D-100) · `make leftovers` 결과 확인 · `develop → main` PR과 태그 `v0.1.0` (`14-delivery-plan.md` 5절)
- [ ] **H-41 쉬는 동안 상시 비용(첫 `make pause` 다음 날)** — Cost Explorer에서 남은 비용 후보(Aurora 저장소 · KB · KMS 키 · Secrets · CloudTrail 버킷 · 알람) 확인 → ✔ 금액을 `docs/worklog.md`에(월 4~8 USD 추정과 크게 다르면 D-100을 다시 봄)

## 5. 2차 (Q01~Q19)

- [ ] **H-42 배포해 봐야 아는 것(Q03 · Q05 · Q13 · Q14)** — Playwright 컨테이너 빌드·실사이트 확인, Harness·Gateway·Policy·Memory CDK 배포 시험 → ✔ 한 번 배포해 보고 되면 포함, 안 되면 제외하고 대안(받은 판단 C8)
- [ ] **H-43 주기 수집 켜기(Q04)** — 비용을 잰 뒤 Scheduler · 247건 전체 켜기 → ✔ Cost Explorer 확인(하루 뒤부터), 안 켜면 기본 꺼짐 유지
- [ ] **H-44 파싱 골든셋(Q07 전)** — 6~8개 정답 검수 → ✔ 검수 완료, 원문은 `license`가 확인된 출처만 짧은 발췌 · 나머지 합성 글(D-101)
- [ ] **H-45 알림·표본 판정(Q09 · Q10 · R05 · R09)** — 개정 알림 메일 1통 확인(실질 변경만) · 간선 표본 정밀도 판정(순차 표본 규칙, `10-graphrag-review.md` GR-36. Q10 `ABOUT`은 샘플 범위만, D-103) → ✔ 원문과 대조해 켤지(`enabled`)를 `docs/worklog.md`에, 안 넘으면 그 간선은 숨김
- [ ] **H-46 2차 화면(Q15 · Q19)** — 화면별 E2E 1회 · 접근성 메모 · 패턴 승인 화면에서 승인 → ✔ 사람이 올릴 패치 글·링크가 나옴(D-090)
- [ ] **H-47 인젝션 평가(Q16)** — promptfoo 세트 20~30개 실행(`rqa_test` 전용 KB 소스) → ✔ 지시를 안 따르고 스크립트가 안 렌더
- [ ] **H-48 CI/CD 준비(Q17)** — GitHub OIDC 역할 2개(배포 · 평가, `sub` 고정) · 승인 환경 · 배포 역할 ARN은 환경 secret, 평가 역할 ARN은 저장소 secret · 저장소 보안 설정(권한 경계는 만들지 않음, D-103) → ✔ `cd.yml` 수동 실행이 승인 뒤 배포, 게이트 시작값(D-087)을 확인해 `docs/worklog.md`에 (`13-infra-security-ops.md`)
- [ ] **H-49 배포 후 평가(Q17 배포 뒤)** — `eval.yml` 수동 실행 `--target runtime`(M2M 토큰) 1회 → ✔ 점수 미달 실행이 작업 실패로 표시
- [ ] **H-50 운영 시험(Q18)** — 알람 1회 발생 시험 · 반출·복원 1회 → ✔ 알람 메일 수신, 반출본 생성·복원 확인, 2차 릴리즈 `v0.2.0`(Q19 뒤)

## 6. 3차·실험 (R01~R19 · X)

- [ ] **H-51 R·X 시작 전(각각)** — 프리뷰 기능의 서울 제공 · 요금 · 한국어 품질 · 모델·사이트 라이선스를 공식 페이지로 확인, 2차 실측으로 순서 재확인([`17-experiments.md`](agent-docs/design/17-experiments.md)) → ✔ 서울에 없으면 도쿄에서 실험만, 라이선스·이용 조건은 본인 판단
