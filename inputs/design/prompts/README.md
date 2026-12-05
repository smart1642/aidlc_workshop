# 리허설 개발 프롬프트 묶음 — 쓰는 법 (v10 · 2026-12-03)

결론: **프롬프트 1개 = Claude Code 클라우드 세션 1개 = PR 1개**가 기본이다. 순서는 P00 → P01 → (P02 → P03) ∥ P04 → P05 → P06 → P07 · P08이다. 클라우드 세션은 AWS 자격 증명이 없으므로 **코드·단위 테스트·`cdk synth`까지만** 하고, 배포·실제 호출은 동률이 WSL에서 `P09_rehearsal_checklist.md`로 한다. 범위는 브리프 3절의 **1차**만이다. 2차는 `P10_phase2_backlog.md`.

## 1. 파일

| 파일 | 대상 | 무엇 | 의존 |
|---|---|---|---|
| P00_kickoff.md | Claude Code | 저장소 골격·CLAUDE.md·공통 패키지·contracts·테스트·lint·문서 배치 | 없음 |
| P01_infra_base.md | Claude Code | CDK 앱 + Security·Network·Data(1차 최소), `cdk synth` 통과 | P00 |
| P02_collect.md | Claude Code | sources.yaml·표본·수집 Lambda·판정·레지스트리·수집 SF | P01 |
| P03_dates_csv.md | Claude Code | 날짜 식별·근거 계층·결과 CSV | P02 |
| P04_parse.md | Claude Code | 어댑터·조항 분할·품질 검사·파싱 컨테이너 | P00 (P02와 병렬 가능) |
| P05_ingest_kb_graph.md | Claude Code | 적재 SF·Glue `rqa-load`·curated·KB·그래프 최소 | P01·P04 |
| P06_agent.md | Claude Code | 도구 3개·에이전트·인용 검증·Runtime·AgentStack | P05 |
| P07_web.md | Claude Code | FastAPI·SSE·SPA 최소·WebStack | P03·P06 |
| P08_eval.md | Claude Code | 골든셋 형식·평가 스크립트·LLM 채점 | P06 (P07과 병렬 가능) |
| P09_rehearsal_checklist.md | **사람(동률, WSL)** | 배포·확인 순서, S0~S9 증거 | P00~P08 머지 |
| P10_phase2_backlog.md | 사람 → 나중에 Claude Code | 2차 PR 목록 | 1차 끝 |

```text
P00 ─ P01 ─┬─ P02 ─ P03 ──────────────┐
           │                           ├─ P07
P00 ───────┴─ P04 ─ P05 ─ P06 ─────────┤
                                 └─────┴─ P08
```
병렬은 "다른 폴더만 건드리는 세션"끼리만 한다(P02∥P04, P07∥P08). 같은 파일(특히 `infra/cdk/app.py`, `contracts/`)을 두 세션이 동시에 고치지 않는다. (추정: 충돌을 줄이는 가장 단순한 규칙)

## 2. 시작 전 사람이 할 일 (1회)

1. GitHub에 비공개 저장소를 만든다(공개 여부는 동률 확인 → `DECISIONS_FOR_DONGRYUL.md`).
2. `final_v10/dev/`의 설계 문서(`_brief.md`, `00_README.md`~`12_rulings.md`, `prompts/`)를 저장소 `docs/inputs/design/`에 같은 이름으로, `dev/aidlc/`는 `docs/inputs/aidlc-v1/`에, 아키텍처 v10 HTML은 `docs/inputs/reference/`에 넣고 main에 커밋한다. **프롬프트는 이 경로를 가리키므로 먼저 있어야 한다.**
3. 12/3~4에 만든 초안이 있으면 같이 넣는다: `config/sources.yaml`·`config/clause_rules.yaml`·`kg/` YAML·`contracts/*.schema.json` 초안. 없으면 세션이 골격만 만든다.
4. 비공개 데이터는 넣지 않는다: 참조 목록 CSV, 기존 시스템 코드. `1차 수집 대상.csv`·`config/s1_sample.csv` 커밋 여부는 동률 확인.
5. Claude Code 클라우드 세션에 이 저장소를 연결한다. 세션에는 AWS 자격 증명을 넣지 않는다.

## 3. 세션 하나를 돌리는 법

1. 해당 `P0N_*.md`를 열어 **코드 블록 안의 텍스트만** 복사해 새 세션 첫 메시지로 붙여 넣는다. 앞뒤 "사람용 메모"는 붙이지 않는다.
2. 세션은 `docs/inputs/design/`과 `CLAUDE.md`를 먼저 읽고, 작업 계획을 짧게 낸 뒤 코드를 쓴다. 계획이 범위(할 것/하지 않을 것)를 벗어나면 그 자리에서 고친다.
3. 브랜치 `p0N-<짧은이름>`, PR 1개로 끝낸다. 커밋은 작게(작업 목록 1~2개당 1개).
4. 세션이 마지막에 내는 **보고 4칸**(한 일 · 못 한 일 · 설계와 다르게 한 곳 · 다음 세션에 넘길 것)을 PR 본문에 붙이고, "다음 세션에 넘길 것"은 `docs/worklog.md`에도 덧붙인다(배경·작업·결과·후속 4칸, 운영-R16).
5. 동률이 PR을 리뷰하고 머지한다. 머지는 사람만 한다.

## 4. 끝났는지 확인하는 법

| 확인 | 명령(저장소 루트) | 기대 |
|---|---|---|
| lint | `make lint` | 오류 0 |
| 단위 테스트 | `make test` | 실패 0, AWS 호출 0 |
| 계약 검사 | `make contracts` | 스키마·예제 검증 통과 |
| CDK 합성 | `make synth` | 오류 0, 경고는 PR에 적음 |
| 세션별 증거 | 각 프롬프트의 "끝났다는 증거" 절 | 명시된 결과 |
| 범위 | PR diff | "하지 않을 것"에 적힌 이름이 diff에 없음 |

`make` 대상과 프롬프트에 적은 CLI 이름(`agent.cli` 등)은 제안이다. 설계 문서(02·06~11)에 이름이 있으면 문서가 우선이고, 세션은 정한 이름을 보고에 적는다. `make` 대상 이름은 P00이 만든다. `02_repo_and_conventions.md`와 다르면 그 문서를 따르고 이 표를 고친다.

## 5. 어디서 무엇을 하나

| 일 | 클라우드 세션(자격 증명 없음) | 동률 PC(WSL, SSO) |
|---|---|---|
| 코드·설정·스키마 작성 | O | (리뷰만) |
| 단위 테스트(moto·가짜 어댑터·픽스처) | O | O(재확인) |
| `cdk synth`(환경 무관 합성) | O | O |
| `cdk bootstrap`·`cdk deploy`·`cdk destroy` | X | O |
| Bedrock 모델 호출·KB Retrieve·StartIngestionJob | X | O |
| Aurora Data API로 DDL 적용·조회 | X | O |
| Step Functions 실행·로그 확인 | X | O |
| 규제 사이트 실제 수집(표본) | X(대량 호출 금지, 픽스처만) | O(`tests/live`, 수동) |
| 컨테이너 이미지 빌드(ARM64 kordoc) | 가능하면 Dockerfile 정적 검사까지 | O(buildx·RIE 스모크) |
| 골든셋 정답 검수 | X(형식·검사 코드만) | O(사람) |
| 평가 실행(LLM 채점 포함) | X(가짜 모델로 테스트만) | O |

## 6. 막혔을 때 규칙

- **계약(스키마·ID·S3 경로·API 경로·CSV 칸)을 바꿔야 할 것 같으면 세션은 멈추고 묻는다.** 동률이 `docs/inputs/design/04_contracts.md`를 먼저 고친 뒤 이어 간다.
- 설계 문서끼리 어긋나면 우선순위(`12_rulings.md` → `03`·`04`·`05` → `_brief.md` → 각 설계 문서)를 따르고, 보고의 "설계와 다르게 한 곳"에 적는다.
- 클라우드 세션 안에서 30분 넘게 같은 오류면 그 작업을 "못 한 일"로 넘기고 나머지를 끝낸다.
- 리허설 단계가 2시간 넘게 막히면 `a9_09_play`의 "그래도 안 되면"으로 가고 다음 단계로 넘어간다(운영-R19). 현장은 30분.
- 세션이 AWS 호출·배포를 시도하려 하면 중단시키고 P09로 넘긴다.
- 문턱값(10% 감소 · 2,000자/20% · 연속 2회 등)은 시작값(추정)이다. 바꾸면 값과 이유를 `docs/worklog.md`에 남긴다.

## 7. 동률이 정할 것

`DECISIONS_FOR_DONGRYUL.md`에 모았다(저장소 공개 여부, 세션 실행 날짜, synth 때 계정 값, 입력 CSV 커밋 여부 등).


## 검토 판정 먼저
모든 세션(P00~P08)의 "먼저 읽을 파일" 맨 앞에 `docs/inputs/design/12_rulings.md`를 더한다. 설계 문서끼리 다르면 이 표가 우선이다.
