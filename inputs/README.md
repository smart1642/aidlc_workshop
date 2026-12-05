# inputs — 받은 원본 (보존, 고치지 않음)

> 처음 받은 **rqa 설계 묶음 v10 · 14번 문서 · 골든셋 v0.1**을 공개용으로 정리해 넣은 그대로 둔 곳(D-015 · D-016).
> 이 폴더 파일은 **고치지 않는다**. 설계의 정본은 [`agent-docs/design/`](../agent-docs/design/README.md)(설계 기준선)이고, 여기는 근거·원문 확인용이다.

## 0. 먼저 알 것

| 항목 | 내용 |
| --- | --- |
| 정본 | 설계 기준선 → 결정 기록([`agent-docs/DECISIONS.md`](../agent-docs/DECISIONS.md)) → 이 폴더. 서로 다르면 위쪽을 따른다 |
| 아직 직접 쓰는 것 | 계약 원문(`design/03_data_model.md`의 DDL · `design/04_contracts.md`의 JSON Schema), 골든셋(`golden/v0.1/`) |
| 문서 속 경로 | 원본 안의 `docs/inputs/…`는 지금 `inputs/…`다(폴더만 옮김, D-104) |
| 새 판을 받으면 | 파일명에 `_MMDD`를 붙여 새로 넣고, 옛 판은 `archive/inputs/…`로 `git mv` |

## 1. 무엇이 어디에

| 경로 | 내용 | 받은 판 | 상태 |
| --- | --- | --- | --- |
| `design/` 00~12 | 범위·리포 규칙·데이터 모델·계약·IaC·수집·파싱·그래프·에이전트·웹·평가·판정 | v10 | 참고. 03·04 계약 원문은 아직 씀 |
| `design/13_personal_overrides.md` · `14_phase3_and_experiments.md` | 개인 프로젝트 덮어쓰기 · 3차·실험 | v10 · v1 | 참고(기준선에 반영됨) |
| `design/DECISIONS_FOR_DONGRYUL.md` · `_brief.md` | 받은 판단 목록(0절이 답) · 브리프 | v10 | 참고(결정은 D-번호로 확정) |
| `design/prompts/` | 세션 요청 P00~P08 · 배포 체크리스트 P09 · 2차 목록 P10 | v10 | 참고. 시작 문구는 [`14-delivery-plan.md`](../agent-docs/design/14-delivery-plan.md) 9절이 대신함 |
| `golden/v0.1/` | 골든셋: Q&A 19 · 날짜 19 · 변경 6 · 표본 41 · 생성 스크립트 · 기준 목록 247행 | v0.1 | **아직 씀**. P08에서 `tests/golden/`으로 옮김 |
| `reference/` | 아키텍처 HTML · 비용·로컬 구성(`after/`) · 트렌드 출처 | v10 | 참고 |
| `setup/aws_setup.md` | 개인 AWS 계정 설정 | v10 | 참고. 정본은 `13-infra-security-ops.md` 13절 · `HANDOFF.md` H-19~H-23 |
| `aidlc-v1/` | AI-DLC v1·Kiro용 입력 | v10 | 대체됨(이 리포는 v2 + Claude Code) |
| `kickoff/` | 첫 세션 프롬프트 · `CLAUDE.md`·`README.md`·`.gitignore` 초안 | v10 | 대체됨(이 리포 정책으로) |

- 수집 대상 CSV는 코드가 읽는 데이터라 [`config/`](../config/targets_notes.md)에 있다(247행 `targets_public.csv` · 표본 50행 `s1_sample.csv`).

## 2. 받은 문서와 이 리포 정책이 다른 곳 → 이 리포 정책을 따른다

| 받은 문서 | 이 리포 | 근거 |
| --- | --- | --- |
| 리포 이름 `rqa` | 이 리포(`aidlc_workshop`)에서 개발 | D-015 |
| 설계 문서 `docs/design/`, `docs/setup/` 등 | `inputs/` 아래(원본 보존) | `AGENTS.md` 1 |
| AI-DLC `curl … install.sh \| sh` → `aidlc config` | 2.11.3이 이미 설치됨(copy-runtime). 버전 올리기는 [`aidlc-setup.md`](../docs/guide/aidlc-setup.md) | D-013 · D-014 |
| 규칙 파일 `memory/rqa-project-rules.md`, `aidlc.settings.json` | `aidlc/spaces/default/memory/project.md`(AI-DLC가 매 단계 읽음). `aidlc.settings.json`은 이 설치본에 없음 | `.claude/CLAUDE.md` |
| 브랜치 `p00-kickoff` 등 | `<종류>/<작업 ID>-<이름>`(예 `feat/p00-kickoff`), PR은 `develop` 대상 | `CONTRIBUTING.md` 1.2 |
| 클라우드 세션에서 `/aidlc` 진행 | `/aidlc`는 내 PC VS Code에서만. 클라우드 세션은 질문·게이트를 대신하지 않음 | `AGENTS.md` 6 |
| 루트 `CLAUDE.md`에 규칙 | 규칙은 `AGENTS.md` 한 곳(`CLAUDE.md`는 import만). rqa 규칙은 `AGENTS.md` 7절 | `AGENTS.md` |
| 산출물 `aidlc-docs/` | `aidlc/spaces/default/intents/` | 받은 13 §5 |
| P00이 만드는 PR 검사 워크플로·gitleaks | CI `policy`에 gitleaks가 이미 있음. P00은 빌드·테스트 잡만 더함 | D-017 · D-025 |
| 문서 속 날짜·일정(12/4~12/11) | 날짜 없음. 작업 ID 순서로 읽음 | 받은 13 §1 · `AGENTS.md` 4 |

## 3. 공개용 정리 (D-016)

| 항목 | 이 리포에서 쓰는 값 |
| --- | --- |
| 기준 목록 코드 | `PUB-{출처}-{nnn}` — `config/targets_public.csv`와 행 순서·URL로 1:1(247건). 골든셋도 같은 코드 |
| 결과 CSV 17·18칸, 평가 옵션 | `ref_enfc` · `diff_vs_ref`, `--ref-list`(참조 목록과 비교하는 참고 칸, 항상 빈 값) |
| 표현 | 조직 내부를 가리키는 말은 일반 용어(기존 시스템·이전 검증·비공개 데이터 등) |
| 골든셋 | 제목 `rqa — 골든셋`, 파일명 `golden_set_v0.1.html` |

## 4. 받은 문서를 읽는 순서

설계·구현 일은 기준선부터 읽는다([`agent-docs/design/README.md`](../agent-docs/design/README.md) 4절). 받은 문서는 기준선이 가리킬 때 이 순서로 본다.

`design/13` → `14` → `DECISIONS_FOR_DONGRYUL.md` 0절 → `12_rulings.md` → `03`·`04`·`05` → 나머지.
