# AI-DLC 입력 문서 (rqa)

> 다른 곳에서 만든 **rqa(외부 규제 문서 Q&A)** 설계 묶음 v10과 골든셋 v0.1. 설계 단계(`/aidlc`, VS Code)의 **참고 자료**다. 정본 설계는 설계 단계 산출물(`aidlc/`)이 된다.
> 공개용 판으로 넣었다(D-016). 그 뒤로는 고치지 않는다. 프로젝트 규칙은 [`aidlc/spaces/default/memory/project.md`](../../aidlc/spaces/default/memory/project.md).

## 1. 무엇이 어디에

| 경로 | 내용 | 받은 판 |
| --- | --- | --- |
| `design/` | 설계 00~12, **13(개인 프로젝트 덮어쓰기, 먼저 읽기)**, 14(3차·실험), `DECISIONS_FOR_DONGRYUL.md`(0절이 답), `_brief.md` | v10 · 14는 v1 |
| `design/prompts/` | 세션 요청 P00~P08, 배포 체크리스트 P09, 2차 목록 P10(Q01~Q19) | v10 |
| `reference/` | 아키텍처 HTML, 비용·로컬 구성(`after/`), 트렌드 출처 | v10 |
| `setup/aws_setup.md` | 개인 AWS 계정 설정 | v10 |
| `golden/v0.1/` | 골든셋: Q&A 19 · 날짜 19 · 변경 감지 6 · 표본 41 · 생성 스크립트 · 기준 목록 247행. 형식은 P08이 `tests/golden/`로 옮김 | v0.1 |
| `aidlc-v1/` | AI-DLC v1·Kiro용 입력 문서. **참고만**(이 리포는 v2) | v10 |
| `kickoff/` | 첫 세션 프롬프트, 루트용 `CLAUDE.md`·`README.md`·`.gitignore` 초안. **이 리포 정책으로 대체됨, 참고만** | v10 |
| [`../../config/`](../../config/) | 수집 대상 247행(`targets_public.csv`) · 표본 50행(`s1_sample.csv`) · 근거(`targets_notes.md`). 코드가 읽는 데이터라 설계 위치 그대로 루트에 | v10 |

- 문서 속 경로는 이 리포 위치로 바꿔 두었다(`docs/design/` → `docs/inputs/design/` 등).
- 바뀐 판을 받으면 파일명에 `_MMDD`를 붙여 새로 넣고, 옛 판은 `archive/docs/inputs/…`로 `git mv`.

## 2. 받은 문서와 이 리포 정책이 다른 곳 → 이 리포 정책을 따른다

| 받은 문서 | 이 리포 | 근거 |
| --- | --- | --- |
| 리포 이름 `rqa` | 이 리포(`aidlc_workshop`)에서 개발 | D-015 |
| 설계 문서 `docs/design/`, `docs/setup/` 등 | `docs/inputs/` 아래 | `AGENTS.md` 1 |
| AI-DLC `curl … install.sh \| sh` → `aidlc config` | 2.11.3이 이미 설치됨(copy-runtime). 버전 올리기는 [`aidlc-setup.md`](../guide/aidlc-setup.md) | D-013, D-014 |
| 규칙 파일 `memory/rqa-project-rules.md`, `aidlc.settings.json` | `memory/project.md`(AI-DLC가 매 단계 읽는 파일). `aidlc.settings.json`은 이 설치본에 없음 | `.claude/CLAUDE.md` |
| 브랜치 `p00-kickoff` 등 `p0n-이름` | `<종류>/<이름>`(예: `feat/p00-kickoff`), PR은 `develop` 대상 | `CONTRIBUTING.md` 2 |
| 클라우드 세션에서 `/aidlc` 진행 | `/aidlc`는 내 PC VS Code에서만. 클라우드 세션은 질문·게이트를 대신하지 않음 | `AGENTS.md` 6 |
| 루트 `CLAUDE.md`에 규칙 | 규칙은 `AGENTS.md` 한 곳(`CLAUDE.md`는 import만). rqa 규칙은 `AGENTS.md` 7절 | `AGENTS.md` |
| 산출물 `aidlc-docs/` | `aidlc/spaces/default/intents/` | 13 §5 |
| P00이 만드는 PR 검사 워크플로·gitleaks | CI `policy`에 gitleaks 이미 있음. P00은 빌드·테스트 잡만 더함 | D-017 |
| 문서 속 날짜·일정(12/4~12/11) | 날짜 없음. "그 단계에서 확인"으로 읽음 | 13 §1, `AGENTS.md` 4 |

## 3. 공개용 정리 (D-016)

| 항목 | 이 리포에서 쓰는 값 |
| --- | --- |
| 기준 목록 코드 | `PUB-{출처}-{nnn}` — `config/targets_public.csv`와 행 순서·URL로 1:1(247건). 골든셋도 같은 코드 |
| 결과 CSV 17·18칸, 평가 옵션 | `ref_enfc` · `diff_vs_ref`, `--ref-list` (참조 목록과 비교하는 참고 칸, 항상 빈 값) |
| 표현 | 조직 내부를 가리키는 말은 일반 용어(기존 시스템·이전 검증·비공개 데이터 등) |
| 골든셋 | 제목 `rqa — 골든셋`, 파일명 `golden_set_v0.1.html` |

## 4. 설계 세션 시작 (내 PC, VS Code)

전체 설계는 **설계 기준선**([`agent-docs/design/`](../../agent-docs/design/README.md), D-018 · D-019)으로 정리돼 있고 설계 결정은 확정됐다([`agent-docs/DECISIONS.md`](../../agent-docs/DECISIONS.md)). `/aidlc`는 작업 단위(P00 → P09 → Q01 → Q19 → R01 → R19, 실험 X는 그 뒤)마다 하나씩 연다.

| 할 일 | 볼 곳 |
| --- | --- |
| 작업 단위 고르기·의존 확인 | [`14-delivery-plan.md`](../../agent-docs/design/14-delivery-plan.md) 2~3절 |
| 시작 문구(틀 · P00 예시) | 같은 문서 9절 |
| 그 작업이 읽을 설계 | 같은 문서의 작업 카드(4절 · 6절) |

- 근거 순서: 리포 정책 → 설계 기준선 → 이 폴더의 13 → 14 → `DECISIONS_FOR_DONGRYUL.md` 0절 → `12_rulings.md` → 03·04·05 → 나머지.
- 받은 문서와 기준선이 이미 답한 것은 다시 묻지 않고, 없거나 서로 다른 것만 질문하게 한다. 계약(ID·S3 경로·스키마·도구 이름·API 경로·CSV 18칸)을 바꿔야 하면 멈춘다. AWS 호출·배포는 하지 않는다.
