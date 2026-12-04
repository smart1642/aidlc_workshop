# PROGRESS — 지금 상태 (단일 진실)

> 에이전트용. PR마다 갱신. "최근 변경"은 10줄만 유지(오래된 것은 지움, 기록은 CHANGELOG·git).

## 상태

| 항목 | 값 |
| --- | --- |
| 단계 | 준비: 리포 방침·뼈대 완료(세션 브랜치 `claude/happy-heisenberg-q12eot`), `develop` 미생성 |
| AI-DLC | 규칙 미적용(`.kiro/` 없음). 버전 확정 대기(DECISIONS-NEEDED N-1) |
| 스택 | 미정(Inception에서). 빌드·테스트 CI 없음 |
| 릴리즈 | 없음 |
| 사람 할 일 | `HANDOFF.md` 1·2절 |

## 자동 검사 결과 (최신)

| 기준 | 명령 | 결과 |
| --- | --- | --- |
| 2026-12-04 세션 브랜치, 클라우드(Node 24.22.3 · npm 12.2.1) | `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` | OK(40 파일) · 22 파일 0 issue |
| 같음, 임시 clone | 스크립트 자체 시험(아래) | 모두 예상대로 |

- 스크립트 자체 시험: 가짜 AWS 키·`.env`·`internal/`·승인 우회 대입·SHA 없는 Action·write 권한 → `check-policy` 6건 모두 FAIL(산문 속 변수 이름은 통과). PR 제목 10개(정상 6 / 위반 4), 브랜치 15쌍(정상 9 / 위반 6) 예상대로. 훅 켠 상태에서 잘못된 메시지·가짜 키 커밋이 막히고 정상 커밋은 됨. YAML 6개 파싱 OK.
- CI는 GitHub에서 아직 한 번도 안 돎(`develop` 생성 뒤 첫 PR에서 확인 → HANDOFF ②).

## 최근 변경

- 리포 방침·뼈대 추가(D-001~D-012). 이전 초안 브랜치 `claude/gallant-allen-profey` 내용을 흡수.
