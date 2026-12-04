# (보관) 4인 협업 운영안 — AI-DLC v1.0.1 · Kiro

> **기록 문서. 쓰지 않는 안이다.** 지금 방침은 1인 개인 프로젝트 · AI-DLC v2 · Claude Code(VS Code)([`CONTRIBUTING.md`](../CONTRIBUTING.md), D-013).
> 출처: 이전 세션 초안 브랜치 `claude/gallant-allen-profey`(커밋 `7fc3011`, 문서 13개)와 이 세션 첫 판(커밋 `b6f3ce9`)의 팀 관련 내용을 한 장으로 모음. 나중에 협업으로 바꿀 때 참고.

## 1. 전제

| 항목 | 값 |
| --- | --- |
| 인원 | 4명, 통합 리드 동률 |
| 방법론 | AI-DLC v1.0.1(`awslabs/aidlc-workflows` 태그 `v1.0.1`), Kiro steering 규칙 방식(CLI·엔진 없음) |
| 도구 | Kiro IDE, Vibe 모드(Spec 모드 제안은 No) |
| 확장 | Security Baseline·Property-Based Testing·Resiliency Baseline 전부 끔(`extensions/` 복사 안 함. 질문이 나오면 `B) No` — 비우면 기본값이 "적용") |
| 스택 | AWS 기반, 상세는 Inception에서 |
| 배포 | 워크샵용 AWS 계정, 사람이 직접(`main` 기준, 담당 1명, 동시 배포 금지, 배포 뒤 팀 채널에 커밋·시각·결과 공유) |

## 2. 폴더

| 폴더 | 만드는 주체 | 규칙 |
| --- | --- | --- |
| `.kiro/steering/aws-aidlc-rules/` | 리드(복사) | 핵심 규칙, Kiro 자동 로드. 수정 금지 |
| `.kiro/aws-aidlc-rule-details/` | 리드(복사) | 단계별 상세 규칙. 수정 금지 |
| `aidlc-docs/` | AI-DLC | 팀 공식 산출물(`aidlc-state.md`·`audit.md`·`inception/`·`construction/<unit>/`). 사람은 `[Answer]:`만 |
| `proposals/<이름>/` | 각자 | 개인 Inception 결과. 본인 폴더만, 통합 뒤 수정 금지 |
| `docs/inputs/` | 팀 | `vision.md`·`technical-environment.md` 공통 입력. 합의 후 수정 |
| Unit 소스 폴더 | 담당자 | 예 `services/<unit>/`. Unit끼리 겹치지 않게, 공통 코드는 별도 Unit |

## 3. 진행 절차

```text
[0 준비]  리드: GitHub 설정 + 규칙 적용 / 전원: 공통 입력 작성
[1 개인 Inception]    inception/<이름> ×4 → Units Generation까지 → git mv aidlc-docs proposals/<이름> → PR
[2 Inception 통합]    inception/merge, 전원 합의(proposals/merge-notes.md) → aidlc-docs/ 확정
[3 Unit 배정]         unit-of-work.md 기준 1인 1 Unit, 의존 Unit은 머지 뒤 시작(또는 인터페이스 먼저 합의)
[4 병렬 Construction]  feature/<unit> → 내 Unit만, Code Generation 승인까지 → develop(Squash)
[5 Build and Test]    리드, 모든 Unit 머지 뒤 feature/build-and-test
[6 릴리즈·배포]        develop → main(Merge commit) → AWS 수동 배포
```

- Kiro 요청 예: "Using AI-DLC, docs/inputs/ 를 읽고 새 프로젝트를 시작해줘. INCEPTION(Units Generation)까지만" / "CONSTRUCTION 은 <unit> Unit 만, Code Generation 승인까지. 다른 Unit 은 수정하지 마"
- 수정 가능: 내 Unit 산출물·`construction/plans/<내-unit>-*.md`·내 소스·(자동 갱신되는)`aidlc-state.md`·`audit.md`. 금지: 다른 Unit, `aidlc-docs/inception/`(리드와 협의 → 별도 PR), `.kiro/`.

### 공용 파일 충돌

| 파일 | 처리 |
| --- | --- |
| `aidlc-docs/audit.md` | `.gitattributes` `merge=union`(로컬 merge 때 양쪽 유지) → PR 전에 반드시 로컬에서 `git merge origin/develop` |
| `aidlc-docs/aidlc-state.md` | 수동: develop 쪽 유지 + 내 Unit 줄만 반영 |
| 공용 인프라 문서 | 리드 소유 |

## 4. 브랜치·커밋·머지

| 항목 | 규칙 |
| --- | --- |
| 상시 | `main`(배포)·`develop`(통합, 기본 브랜치), 둘 다 직접 push 금지 |
| 작업 | `inception/<이름>`·`inception/merge`·`feature/<unit>`·`fix/`·`docs/`·`chore/`(develop에서), `hotfix/`(main에서 → main → develop 반영). 영문 소문자 kebab |
| 커밋 | Conventional Commits, type에 `aidlc`(산출물·단계 승인) 추가. **AI-DLC 단계 승인마다 1커밋**, 여러 Unit 섞지 않음 |
| push | 단계 승인마다·하루 끝. 내 브랜치만 `--force-with-lease` |
| PR | 제목 = 커밋 형식, 1 PR = 1 Unit 또는 1 주제, **리드 승인 필수(CODEOWNERS `* @smart1642`)**, 리드 본인 PR은 팀원 1명 리뷰 뒤 관리자 권한 머지 |
| 머지 | 작업 → develop Squash, develop → main·hotfix Merge commit, 머지 뒤 브랜치 자동 삭제 |
| 릴리즈 | PR 제목 `release: vX.Y.Z`, 태그 선택 |

## 5. GitHub 설정 (리드)

- 팀원 3명 Write 초대, 기본 브랜치 `develop`.
- 머지 옵션: merge commit·squash 켬(기본 메시지 PR 제목), rebase 끔, 브랜치 자동 삭제.
- `main`·`develop` 보호: PR 필수, 승인 1 + Code Owner, 새 커밋 시 승인 해제, 필수 체크(`branch-rule`·`markdown-lint`, 최신 상태 요구), 대화 해결, force push·삭제 금지, 관리자 우회 허용(리드 본인 PR용).
- 확인: 팀원 직접 push 거절, 리드 승인 없이 머지 불가, 잘못된 브랜치 이름 PR → `branch-rule` 실패.
- 이 세션 첫 판에서 더했던 것: ruleset으로 전환(`develop` Squash+Merge / `main` Merge만, 관리자 "PR만" 우회), Issue 양식(작업·버그)·라벨(`type:`·`phase:`·`status:`·`unit:`), Unit 배정표(담당·의존·소스 폴더·브랜치·Issue·상태 + 합의 인터페이스 표), 리뷰 응답 1영업일·코멘트 접두사 `[필수]`/`[제안]`/`[질문]`.

## 6. CI (초안)

| Job | 내용 |
| --- | --- |
| `branch-rule` | 브랜치 이름·PR 대상(`main` ← develop·hotfix, `develop` ← 작업 브랜치·main) |
| `markdown-lint` | 팀 문서만(`aidlc-docs/`·`proposals/`·`.kiro/` 제외, 줄 길이·HTML·첫 줄 제목·강조·표 정렬 규칙 끔) |
| `build-test` | 스택 확정 뒤 추가할 자리 |

## 7. 지금 방침과 다른 점

| 항목 | 이 안 | 지금 |
| --- | --- | --- |
| 인원·승인 | 4명, 리드 승인 필수 | 1명, 승인 없음 |
| AI-DLC | v1.0.1 steering, `aidlc-docs/` | v2(2.11.3) copy-runtime, `aidlc/spaces/…/intents/…` |
| 도구 | Kiro IDE | VS Code + Claude Code |
| `develop` 직접 push | 금지 | 문서·작은 수정은 허용 |
| 브랜치 | `inception/`·`feature/` | `feat/` 등(형제 리포와 같음) |
