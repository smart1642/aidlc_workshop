# PROGRESS — 지금 상태 (단일 진실)

> 에이전트용. PR마다 갱신. "최근 변경"은 10줄만 유지(오래된 것은 지움, 기록은 CHANGELOG·git).

## 상태

| 항목 | 값 |
| --- | --- |
| 전제 | 1인 개인 프로젝트, AI-DLC v2(2.11.3) + VS Code Claude Code, Kiro 안 씀 (D-013) |
| 단계 | 준비: 리포 방침·뼈대·AI-DLC 설치를 `develop`에 반영. 리포 설정(기본 브랜치·ruleset·보안)은 사람 몫 |
| AI-DLC | 2.11.3 설치됨(클라우드, `--doctor` 0 problems). VS Code 훅 승인·첫 `/aidlc`는 미확인(HANDOFF ⑧) |
| 스택 | 미정(AI-DLC 워크플로에서). 빌드·테스트 CI 없음 |
| 릴리즈 | 없음 |
| 사람 할 일 | `HANDOFF.md` ①③④⑤⑥⑧⑨ |

## 자동 검사 결과 (최신)

| 기준 | 명령 | 결과 |
| --- | --- | --- |
| 2026-12-04 세션 브랜치, 클라우드(Node 24.22.3 · npm 12.2.1 · bun 1.4.4) | `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` | OK(33 파일) · 19 파일 0 issue |
| 같음, 임시 clone | 스크립트 자체 시험 + AI-DLC 2.11.3 시험 설치 | 아래 |

- 스크립트 자체 시험: 가짜 AWS 키·`.env`·`internal/`·승인 우회 대입·SHA 없는 Action·write 권한 → 모두 FAIL, 산문 속 변수 이름은 통과. 잘못된 PR 제목·브랜치(`inception/`·`feature/` 포함) FAIL.
- AI-DLC 2.11.3 시험 설치(임시 clone, aidlc-poc vendor 타르볼, 가이드 3절 순서): 체크섬 OK → `config --harness claude --mcp none` "configured … 2.11.3" → `--doctor` 0 problems·경고 2(훅 미실행·aidlc/ 미커밋, 예상) → `.gitignore`에 `BEGIN AI-DLC:gitignore` 블록만 추가, AGENTS.md 그대로 → `check-policy` OK(388 파일, 처음엔 런타임 문장 `sk-proj-management-dashboard` 오탐 → 패턴 40자 이상으로 고침) → Markdown 19 파일 0 issue. `.claude/settings*.json`의 `env`에 승인 우회 변수를 JSON으로 넣은 경우도 FAIL로 잡힘. VS Code에서 훅 승인·`/aidlc` 실행은 미확인(HANDOFF ⑧).
- GitHub CI는 아직 한 번도 안 돎(HANDOFF ②).

## 최근 변경

- AI-DLC 2.11.3 설치, Public 확정(D-014), `develop` 생성. 옛 초안 브랜치 삭제는 사람(HANDOFF ⑤).
- 전제 변경(D-013): 4인·v1·Kiro → 1인·v2·Claude Code. 협업 장치 삭제, 4인 안은 `archive/team-plan-aidlc-v1-kiro.md`.
- 리포 방침·뼈대 추가(D-002~D-012).
