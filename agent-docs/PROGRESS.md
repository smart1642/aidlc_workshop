# PROGRESS — 지금 상태 (단일 진실)

> 에이전트용. PR마다 갱신. "최근 변경"은 10줄만 유지(오래된 것은 지움, 기록은 CHANGELOG·git).

## 상태

| 항목 | 값 |
| --- | --- |
| 전제 | 1인 개인 프로젝트, AI-DLC v2(2.11.3) + VS Code Claude Code, Kiro 안 씀 (D-013) |
| 제품 | rqa — 외부 규제 문서 Q&A (D-015). 받은 설계 묶음 v10·골든셋 v0.1 원본은 `inputs/`(보존, D-104), 대상 CSV는 `config/`. 사람용 요약 `docs/overview.md` |
| 순서 | 1차 P00~P09 → 2차 Q01~Q19 → 3차 R01~R19 → 실험 X01~X44(선택, `17-experiments.md`). 릴리즈 구분: 1차 끝 `v0.1.0` · 2차 끝 `v0.2.0` (D-098) |
| 단계 | 설계 기준선 끝 + 재검토·결정 확정(`agent-docs/design/` 00~17, D-018 · D-019 — 클라우드 세션이 문서로 작성, `/aidlc` 산출물 아님). 설계 결정 D-022~D-103 확정(2차 재검토 D-099~D-103), 남은 사람 결정 없음. 다음은 사람이 VS Code `/aidlc --scope classic`으로 P00(`HANDOFF.md` 0절 · H-12). 리포 설정(ruleset·보안)은 사람 몫 |
| AI-DLC | 2.11.3 설치됨(클라우드, `--doctor` 0 problems). VS Code 훅 승인·첫 `/aidlc`는 미확인(H-08). scope 추천·시작 문구는 `agent-docs/design/14-delivery-plan.md` 9절(D-097), `memory/project.md`에 Tech Stack·Decided·Scope Overrides 채움 |
| 스택 | 확정(D-021: Python·uv·CDK(Python)·서울 서버리스, 값은 `agent-docs/design/03-architecture.md` 2절). 스택 파일·빌드·테스트 CI는 P00 PR에서 만든다(아직 없음) |
| 릴리즈 | 없음 |
| 사람 할 일 | `HANDOFF.md` 0절 순서(H-03·04·05 → H-06·08 → H-14 → H-12), 그 뒤 H-16~H-51은 그 시점에 |

## 자동 검사 결과 (최신)

| 기준 | 명령 | 결과 |
| --- | --- | --- |
| 2026-12-04 세션 브랜치, 클라우드(Node 24.22.3 · npm 12.2.1 · bun 1.4.4) | `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` | OK(33 파일) · 19 파일 0 issue |
| 같음, 임시 clone | 스크립트 자체 시험 + AI-DLC 2.11.3 시험 설치 | 아래 |
| 2026-12-04 rqa 초기 세팅, 클라우드 | `check-policy` · `lint-md` · gitleaks v8.30.1 `dir`·`git` · `aidlc --doctor` | OK(447 파일) · 20 파일 0 issue · no leaks(작업 트리, 기록 9커밋) · 0 problems(경고 2: 훅 미실행·aidlc/ 미커밋, 예상) |
| 2026-12-04 설계 기준선, 클라우드(Node 22.23.5 · npm 10.9.9) | `check-policy` · `lint-md` · 기준선 검사 스크립트(받은 문서 절 포인터·기준선 문서 사이 참조) | OK(463 파일) · 37 파일 0 issue · 포인터 오류 0(문서 16개). 단계별 PR 1~5 CI `policy`·`pr-rules` 초록 |
| 2026-12-05 설계 기준선 재검토, 클라우드 | `check-policy` · `lint-md` · 기준선 일관성 검사 스크립트(정의 안 된 `D`·`H` 참조, 닫힌 `DN` 참조, 남은 `OQ-`·옛 PR 단위·줄인 스택 이름, 깨진 링크·없는 문서 참조, 문서 사이 절 참조) | OK(466 파일) · 39 파일 0 issue · 실제 오류 0(남은 62건은 `변경 골든 C0n`·정규식·받은 문서 표시 설명 등 오탐) |

- 스크립트 자체 시험: 가짜 AWS 키·`.env`·`internal/`·승인 우회 대입·SHA 없는 Action·write 권한 → 모두 FAIL, 산문 속 변수 이름은 통과. 잘못된 PR 제목·브랜치(`inception/`·`feature/` 포함) FAIL.
- AI-DLC 2.11.3 시험 설치(임시 clone, aidlc-poc vendor 타르볼, 가이드 3절 순서): 체크섬 OK → `config --harness claude --mcp none` "configured … 2.11.3" → `--doctor` 0 problems·경고 2(훅 미실행·aidlc/ 미커밋, 예상) → `.gitignore`에 `BEGIN AI-DLC:gitignore` 블록만 추가, AGENTS.md 그대로 → `check-policy` OK(388 파일, 처음엔 런타임 문장 `sk-proj-management-dashboard` 오탐 → 패턴 40자 이상으로 고침) → Markdown 19 파일 0 issue. `.claude/settings*.json`의 `env`에 승인 우회 변수를 JSON으로 넣은 경우도 FAIL로 잡힘. VS Code에서 훅 승인·`/aidlc` 실행은 미확인(HANDOFF ⑧).
- 계정 ID 검사 자체 시험(임시 clone): ARN 안 실제 번호·JSON `accountId`·`AWS_ACCOUNT_ID=` → FAIL, 예시 2개·일반 12자리 숫자 → 통과.
- 골든셋 변환 검증: 바꾼 `build_golden.py`를 다시 돌리면 Q&A·날짜·변경 파일이 바이트까지 같고, 표본은 같은 행(코드 정렬 순서만 달라 재생성 순서로 저장). 내부 표현 점검 0건.
- CI: PR #2·`develop` 머지 뒤 `policy`(gitleaks 포함) 초록.

## 최근 변경

- 문서 정리(D-104): 받은 원본을 `docs/inputs/` → 루트 `inputs/`로 옮김(내용 그대로) · 사람용 문서를 설계 기준선에 맞춰 다시 씀(README·HANDOFF·DECISIONS-NEEDED·CONTRIBUTING·SECURITY·`docs/guide/` 3개·`docs/STRUCTURE.md`, 새 `docs/overview.md`) · 인덱스(INDEX·STRUCTURE·README·`inputs/README.md`)와 `AGENTS.md` 4절(문서 종류에 받은 원본) 정리. 리포 설정 상태를 GitHub API로 다시 봄: ruleset 없음·rebase 허용·auto-merge 꺼짐(H-03 그대로), 옛 초안 브랜치는 지워졌고 세션 브랜치 2개가 남음(H-05).
- 설계 기준선 2차 재검토(D-099~D-103): 6개 영역을 다시 읽어 문서 사이 모순·오류·빈칸 약 200건을 판정해 고침(정본 쪽으로 맞춤, D-102). 남은 사람 결정 3건 닫음 — DN-14 → D-099(폐지 규정도 과거 시점 질의에 답함, 사람 선택) · DN-71 → D-100(일과 뒤 `make pause`, Cognito User Pool은 `RqaData`) · DN-72 → D-101(이용 조건 확인된 출처만 발췌). 과도한 장치 정리(D-103: 권한 경계·prodlike·2차 알람·Q16 통계·`app.feedback`·`RqaAccess`·ABOUT 전체 실행 등).
- 설계 기준선 재검토(D-019~D-098): 영역 10개를 다시 읽어 오류·빈칸 수정, DN-01~70을 D-022~D-091로 확정(+ 재검토 신규 D-092~D-098), 번호·이름 규칙 통일(`00-conventions.md`, `OQ`·`#n`·①~⑮ 폐지 → `D`·`DN`·`H`·`RISK`, 구현 조각 `CL`·`PI`·`KG`·`AG`·`WB`·`EV`), 스택 확정(D-021), 새 문서 `17-experiments.md`(X01~X44 판단), 새 작업 R19, 배포 수명 명령(D-093), AI-DLC scope 추천(D-097). 남은 사람 결정 3건.
- 설계 기준선(D-018) 6단계 모두 머지: 1 요구사항·범위·판정 통합 · 2 아키텍처·데이터 모델·계약 · 3 수집·날짜·파싱·적재·KB · 4 그래프·검색·에이전트·전문가 검토 · 5 웹·평가·인프라·보안·운영 · 6 구현 계획·테스트 전략·추적표. 문서 16개 + 안내, 독립 검증·기계 검사(절 포인터·식별자) 거침. 사람이 정할 것·확인할 것은 루트 두 문서로 올림.
- rqa 초기 세팅(D-015~D-017): 받은 묶음을 공개용으로 `docs/inputs/`(지금 `inputs/`, D-104)·`config/`에, `AGENTS.md` 7절·`memory/project.md`, gitleaks CI·계정 ID 검사.
- AI-DLC 2.11.3 설치, Public 확정(D-014), `develop` 생성. 옛 초안 브랜치 삭제는 사람(H-05).
- 전제 변경(D-013): 4인·v1·Kiro → 1인·v2·Claude Code. 협업 장치 삭제, 4인 안은 `archive/team-plan-aidlc-v1-kiro.md`.
- 리포 방침·뼈대 추가(D-002~D-012).
