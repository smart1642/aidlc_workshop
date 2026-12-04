# HANDOFF — 내가 직접 확인·설정할 것

> 매번 보는 문서 2개 중 하나: 이 문서(**확인할 것**) · [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md)(**정할 것**).
> 모양: `- [ ] **이름** — 할 일 → ✔ 이렇게 되면 체크`. 표기: `[x]` 확인됨 · `[~]` 일부만 · `[ ]` 아직. 끝나면 `[x]` 또는 지움.

## 1. 리포 시작 (순서대로)

- [x] **① 기본 브랜치 `develop`** — 설정됨(2026-12-04 GitHub API로 확인: 기본 브랜치 `develop`, 머지 뒤 브랜치 자동 삭제 켜짐)
- [x] **② 이 설정을 `develop`에 반영** — 에이전트가 PR → Squash 머지 (결과는 PR 링크·`agent-docs/PROGRESS.md`)
- [ ] **③ 머지 옵션·ruleset** (클라우드 세션은 설정 변경이 막혀 직접. 2026-12-04 API 기준: 자동 삭제는 켜짐, rebase 머지 허용·auto-merge 꺼짐은 아직 기본값) — [GitHub 설정 2·3절](docs/guide/github-settings.md#2-머지-옵션) → ✔ [5절 확인](docs/guide/github-settings.md#5-확인) 3줄 모두 예상대로
- [ ] **④ 보안 설정** — [GitHub 설정 4절](docs/guide/github-settings.md#4-보안actions) → ✔ Dependabot alerts·security updates·Private vulnerability reporting Enabled (Secret scanning·Push protection은 이미 Enabled 확인)
- [ ] **⑤ 옛 초안 브랜치 삭제** — `claude/gallant-allen-profey`는 [`archive/team-plan-aidlc-v1-kiro.md`](archive/team-plan-aidlc-v1-kiro.md)에 정리함(클라우드 세션은 삭제가 막힘) → GitHub → Branches → 휴지통 → ✔ 목록에서 사라짐

## 2. 내 PC 준비

- [ ] **⑥ 훅 켜기(clone마다)** — [git 명령 0절](docs/guide/git-commands.md#0-처음-한-번) → ✔ `git config core.hooksPath` = `.githooks`, `git commit -m "test"`가 형식 오류로 막힘
- [x] **⑦ AI-DLC 2.11.3 설치** — 에이전트가 클라우드에서 설치·커밋(체크섬 OK, `--doctor` 0 problems). 내 PC에는 bun만 있으면 됨(`bun --version`)
- [ ] **⑧ VS Code에서 처음 켜기** — [AI-DLC 설치 4절](docs/guide/aidlc-setup.md#4-vs-code에서-처음-켜기) → ✔ 훅 승인·재시작 뒤 `/aidlc --doctor` 오류 0
- [x] **⑨ 설계 문서 넣기** — 에이전트가 rqa 설계 묶음·골든셋을 공개용으로 `docs/inputs/`·`config/`에 넣음(D-015, D-016). `check-policy: OK`·gitleaks 기록 검사 이상 없음

## 3. rqa 설계 시작 전

- [ ] **⑩ 넣은 자료 훑어보기** — [`docs/inputs/README.md` 3절](docs/inputs/README.md#3-공개용-정리-d-016)의 코드·칸 이름 → ✔ 어색하거나 더 고칠 말이 없음(있으면 알려 주기)
- [x] **⑪ CI gitleaks 첫 실행** — PR [#2](https://github.com/smart1642/aidlc_workshop/pull/2)와 머지 뒤 `develop`에서 `policy` 초록(gitleaks 포함)
- [ ] **⑫ 첫 작업(P00) 시작(내 PC)** — ⑭·⑮ 뒤에 `git pull` → VS Code → [`14-delivery-plan.md` 9절](agent-docs/design/14-delivery-plan.md) P00 문구로 `/aidlc` → ✔ AI-DLC가 기준선이 답한 것은 다시 묻지 않고 P00 계획을 냄(스택 확정만 물음)
- [ ] **⑬ 골든셋 날짜 다시 확인** — 받은 골든셋 기준일 2026-12-04, `verified=draft` 2건은 브라우저로 채울 것([골든셋 README 6절](docs/inputs/golden/v0.1/README_golden_v0.1.md)) → ✔ 평가(P08) 전에 날짜·draft 2건 확인
- [ ] **⑭ 설계 기준선 훑어보기** — [`agent-docs/design/README.md`](agent-docs/design/README.md) → `01`(범위) · `03`(구성·스택 추천) · `10`(전문가 검토) · `14`(작업 순서) → ✔ 범위·순서·스택 추천에 이견 없음(있으면 알려 주기)
- [ ] **⑮ 설계에서 나온 결정** — [`DECISIONS-NEEDED.md`](DECISIONS-NEEDED.md) 1절(70건, "전부 추천대로" 가능) → ✔ P00을 시작하기 전에 "P00 전" 행이 정해짐

## 4. rqa 구현 단계 (그 시점에 확인)

> 설계 기준선의 "사람이 확인할 것"을 올린 것([`16-traceability.md`](agent-docs/design/16-traceability.md) 7절). 굵은 글씨는 시점(작업 ID), 괄호는 출처 문서. AWS·사이트 동작은 클라우드 세션이 확인하지 않았다.

- [ ] **P00 설계 단계** — 스택 확정 게이트 승인·계획(scope) 이름 확인 → ✔ VS Code `/aidlc`에서 직접 답·승인, `.claude/scopes/` 파일 이름 확인 (`14-delivery-plan.md` 7절)
- [ ] **작업마다** — `/aidlc` 질문·게이트·승인, PR 리뷰·머지 → ✔ CI `policy`·`pr-rules` 초록, 머지 전 diff 전체를 한 번 읽음 (`01-requirements.md` 8절 · `14-delivery-plan.md` 1.1절)
- [ ] **각 "언제까지" 전** — 그 작업의 DN 항목을 `DECISIONS-NEEDED.md`에서 정함 → ✔ `agent-docs/DECISIONS.md`에 D-번호 기록, 행 삭제 (`14-delivery-plan.md` 7절)
- [ ] **P09 전(P01 머지 뒤 아무 때나)** — 루트 MFA·플랜 확인·Budgets 월 20·50·100 USD 알람 3개(실제 + 예측) → ✔ 알람 3개 존재, 프리 플랜이면 유료 전환 여부 확인(C1) (`13-infra-security-ops.md` 13절 · `01-requirements.md` 9.1절)
- [ ] **P09 전** — IAM Identity Center·`aws configure sso --profile rqa` → ✔ `aws sts get-caller-identity`가 계정 반환(계정 값은 리포에 쓰지 않음) (`13-infra-security-ops.md` 13절)
- [ ] **P09 전** — Bedrock 모델(Haiku·Sonnet·Opus 5.5, Titan V2)·도쿄 Rerank 접근·서비스 한도(Lambda 동시 실행·Bedrock·Textract) → ✔ `list-inference-profiles`에 claude 프로파일·`converse` ping 성공, 한도 값을 `docs/worklog.md`에, 모델 ID는 `config/models.yaml`에만 (`13-infra-security-ops.md` 13절)
- [ ] **P09 전** — WSL 도구(AWS CLI v2·Node 24.22.2·`aws-cdk@2`·`uv`·Docker buildx arm64)·`cdk bootstrap` 1회 → ✔ 버전 명령이 모두 나오고 buildx에 arm64, 부트스트랩 스택 생성 (`13-infra-security-ops.md` 13절)
- [ ] **P06** — 인증 방식(Cognito + Runtime JWT 인바운드) 확인 → ✔ 확정 전이면 `09-retrieval-agent.md` 현재 안대로 만들고 보고에 표시 (`14-delivery-plan.md` 7절)
- [ ] **P09 S1 전** — 법령 Open API 키 신청 → ✔ 승인 메일, `RqaData` 배포 뒤 시크릿 `rqa/law-api`에 값 존재 (`13-infra-security-ops.md` 13절)
- [ ] **P02 전** — `config/s1_sample.csv` 50건의 쏠림을 손으로 확인 → ✔ 표본 대조 테스트가 이 파일을 기준으로 삼음(쏠림 발견 시 DN-06과 함께 정함) (`01-requirements.md` 8절)
- [ ] **P02 배포 뒤(S1)** — 손으로 받는 파일(`fetch=manual`: OTH-CN·OTH-ASEAN, Q03 전의 `fetch=browser`) 등록 → ✔ `manual_put.py`로 등록되고 그 행이 `BLOCKED`에서 벗어남(로그인·CAPTCHA 사이트는 받지 않음) (`01-requirements.md` 8절 · `14-delivery-plan.md` 7절)
- [ ] **출처마다 P02·Q02** — 출처별 이용 조건·robots 예외·손 파일 범위 판단 → ✔ `sources.yaml`의 `attribution`·`license`에 기록, 이용 조건 미확인 원문은 S3에만 (`01-requirements.md` 8절 · `06-collect-dates.md` 확인 필요)
- [ ] **P02 배포 뒤** — `tests/live`로 기관별 1건 수집·법령 API 응답 픽스처·식약처·기타 4곳 확인 → ✔ 사이트별 1건 수집, 필드 이름이 픽스처와 같고 결과를 `docs/worklog.md`에 (`15-test-strategy.md` 8절 · `06-collect-dates.md` 확인 필요)
- [ ] **P03 PR 리뷰 → S2** — `date_rules` 승인 → ✔ Claude 초안(`approved: false`)을 PR로 `true`, 결과 CSV를 보고 확인(API 필드는 승인 없이) (`01-requirements.md` 8절 · `14-delivery-plan.md` 7절)
- [ ] **P04 머지 뒤(S3)** — 파싱 컨테이너 ARM64 빌드(`docker buildx`) + RIE 스모크 HWPX·PDF 1건씩 → ✔ 스모크 2건 통과·`kordoc` 버전 고정(20분 넘으면 arm64 러너 검토) (`15-test-strategy.md` 8절)
- [ ] **P05 뒤(S4)** — KB 스모크(`eval/kb_smoke.py --run-id <run_id>`)·숫자 필터 + HYBRID `Retrieve` 1회 → ✔ 실패 문서 0·자기 검색 10/10·기관별 질의·필터 네 검사 통과 (`15-test-strategy.md` 8절 · `07-parse-ingest-kb.md` 12.2절)
- [ ] **P07 뒤(S0·S8)** — 웹 배포 확인 → ✔ POST·SSE 왕복(첫 바이트 1초·`meta`·첫 `stage` 5초 안)·Function URL 직접 호출 403·토큰 없는 `/api/chat` 401·인용 `[n]` 클릭 시 카드 포커스·CSV가 엑셀에서 한글 정상 (`15-test-strategy.md` 8절 · `11-web.md` 확인 필요)
- [ ] **P08 실행 전** — Q&A 골든셋 10~20문항(+답 없음 2~3)·날짜 골든셋 20건 정답 검수 → ✔ `check_gold` 통과 `verified` 문항 10 이상. 날짜 골든 `verified=draft` 2건(`PUB-LAW-015`·`PUB-MFDS-012`)을 브라우저로 채우고 기준일 2026-12-04 이후 날짜를 다시 확인(`HANDOFF.md` ⑬) (`01-requirements.md` 8절 · `12-eval.md` 3.7절)
- [ ] **P08 실행 전** — 골든셋 보완 → ✔ G14(FDA BIMO 최종본) 483 답변 기한 확인(초안 기준 15 영업일)·국내 질문 4~5개 추가(수집·파싱 뒤)·날짜 골든셋 19건에 모자란 1건 추가·`type`·`split`·`clause_key` 확정(P05 뒤) → G14 `note` 해소·날짜 골든셋 20건·`check_gold` 통과 (`12-eval.md` 3.7절)
- [ ] **P08 · Q16** — 골든셋 평가 실행 → ✔ 실제 호출 수 확인 뒤 `--yes`, dev·test 지표를 `docs/worklog.md`에(Budgets 50 USD 알림이 오면 채점·일괄 평가 중단) (`15-test-strategy.md` 8절 · `14-delivery-plan.md` 5절)
- [ ] **배포 시작 전** — 배포 전 점검 → ✔ `make lint && make test && make synth` 통과, `aws sts get-caller-identity`의 계정이 `allowed_accounts`에 있는지 눈으로 확인 (`15-test-strategy.md` 8절)
- [ ] **P09** — 배포 확인 S0~S9(P00~P08 머지 뒤) → ✔ 단계마다 증거, 수치를 `docs/worklog.md`에. 끝나면 역순 삭제하고 `project=rqa` 태그 리소스 0개 (`14-delivery-plan.md` 5절 · `13-infra-security-ops.md` 6.3·6.5절)
- [ ] **첫 `cdk destroy` 다음 날** — 상시 비용 후보(Aurora 저장소·KB·KMS 키·Secrets·CloudTrail 버킷) 확인 → ✔ Cost Explorer에 금액 기록 (`13-infra-security-ops.md` 확인 필요)
- [ ] **Q03·Q05·Q13·Q14** — Playwright 컨테이너 빌드·실사이트 확인, Harness·Gateway·Policy·Memory CDK 배포 시험 → ✔ 한 번 배포해 보고 되면 포함, 안 되면 제외(C8) (`14-delivery-plan.md` 7절)
- [ ] **Q04** — 비용을 잰 뒤 Scheduler·247건 전체 켜기 → ✔ Cost Explorer 확인(하루 뒤부터), 안 켜면 기본 꺼짐 유지 (`14-delivery-plan.md` 7절)
- [ ] **Q07 전** — 파싱 골든셋 6~8개 정답 검수와 공개 리포 커밋 가능 여부 출처별 확인 → ✔ 정답 검수 완료·커밋 범위 결정(DN) (`14-delivery-plan.md` 7절 · `15-test-strategy.md` 확인 필요)
- [ ] **Q09 · Q10 · R05 · R09** — 개정 알림 메일 1통 확인(실질 변경만) · 표본 20건·20쌍 정밀도 판정 → ✔ 원문과 대조해 포함 여부(`enabled`)를 `docs/worklog.md`에, 안 넘으면 해당 간선은 숨김 (`14-delivery-plan.md` 6·7절)
- [ ] **Q15 · Q19** — 화면 확인(화면별 E2E 1회·접근성 메모 항목)·패턴 승인 화면에서 승인 → ✔ PR 후보 (`14-delivery-plan.md` 2.2절)
- [ ] **Q16** — promptfoo 인젝션 세트 20~30개 실행(`rqa_test` 전용 KB 소스) → ✔ 지시를 안 따르고 스크립트가 안 렌더 (`15-test-strategy.md` 8절 · `12-eval.md` 9.4절)
- [ ] **Q17** — 경계 부트스트랩·게이트 기준값 결정 → ✔ 시작값(추정)을 확인하고 `docs/worklog.md`에, 기본 부트스트랩 유지 가능 (`14-delivery-plan.md` 7절 · `13-infra-security-ops.md` 6.1절)
- [ ] **Q17 배포 뒤** — 배포 후 평가 `--target runtime`(M2M 토큰) 1회 → ✔ 점수 미달 `main` 실행이 작업 실패로 표시 (`15-test-strategy.md` 8절 · `12-eval.md` 9.3절)
- [ ] **Q18** — 알람 1회 발생 시험·반출 1회 실행 → ✔ 알람 메일 수신, 반출본 생성 (`14-delivery-plan.md` 2.2절)
- [ ] **각 R·X 전** — 프리뷰 기능의 서울 제공·요금·한국어 품질·라이선스를 공식 페이지로 확인 → ✔ 서울에 없으면 도쿄에서 실험만, 모델 라이선스·사이트 이용 조건은 본인 판단 (`14-delivery-plan.md` 7·11.2절)
