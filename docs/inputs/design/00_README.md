# 00 개발 설계 문서 묶음 — 안내 (v10 · 2026-12-03)

> 목적: 이 묶음을 어떤 순서로 읽고, 어느 문서가 어떤 질문에 답하는지, 1차/2차를 어떻게 표시했는지 알려 준다. 이 묶음은 **Claude Code(클라우드 세션)에 그대로 넘겨 코드를 만들게 하는 설계서**다.

| 이 문서로 정하는 것 | 정하지 않는 것 |
|---|---|
| 읽는 순서, 문서별 역할, 표기 규칙, 전체 파일 목록, 문서끼리 어긋날 때의 우선순위 | 설계 내용 자체(각 문서) |

관련 결정: 운영-R17(저장소·범위 표기 정본) · 운영-R19(단계별 증거) · 운영-R18(계정·환경 3단계)

---

## 1. 결론

- 범위는 브리프의 **3단(1차·2차·3차)** 이다. 지금 만드는 것은 **1차**(한 사이클을 끝까지)이고, 2차는 1차 계약을 그대로 두고 덧붙인다. 3차는 이름만 적는다.
- 계약(ID·S3 경로·레지스트리 키·DB 테이블·JSON 스키마·도구·API·CSV 칸)은 **03·04 문서가 정본**이다. 다른 문서와 다르면 03·04를 따른다.
- 리허설(12/7~9)은 Claude Code 클라우드 세션 + GitHub로 만든다. 세션 지시문은 `prompts/`, 현장(12/10~11) AI-DLC v1 + Kiro 입력은 `aidlc/`.
- 저장소에 넣을 때는 이 폴더 전체를 `docs/inputs/design/`에 같은 이름으로 둔다(prompts README 규칙).

## 2. 읽는 순서

| 순서 | 누가 | 문서 |
|---|---|---|
| 1 | 모두 | `00_README.md` → `01_scope_and_phases.md` |
| 2 | 모두(특히 Claude Code 첫 세션) | `02_repo_and_conventions.md` → `03_data_model.md` → `04_contracts.md` |
| 3 | 인프라 작업 | `05_iac_cdk.md` |
| 4 | 영역 작업 | 맡은 영역의 `06`~`11` |
| 5 | 세션 실행 | `prompts/README.md` → 해당 `P0N_*.md` |
| 6 | 현장 | `aidlc/README.md` |

## 3. 문서별로 답하는 질문

| 문서 | 답하는 질문 | 작성 |
|---|---|---|
| `00_README.md` | 무엇부터 읽나? 표기는? 문서끼리 다르면 무엇을 따르나? | 이 묶음 |
| `01_scope_and_phases.md` | 1차·2차에 각각 무엇을 만드나? 단계 S0~S9가 끝났다는 증거는? 1차→2차에서 바꾸면 안 되는 계약은? | 이 묶음 |
| `02_repo_and_conventions.md` | 코드는 어느 폴더에? 이름·태그·설정값은 어떻게? Python·lint·테스트 규칙은? `rqa_common` 함수 시그니처·오류 코드·로그 필드는? `CLAUDE.md`는? | 이 묶음 |
| `03_data_model.md` | S3 접두사·레지스트리 키·Aurora DDL·DB 사용자 GRANT·KB 사이드카 필드·ID 규칙은? 무엇을 1차에 채우나? | 이 묶음 |
| `04_contracts.md` | manifest·blocks·clauses·report·결과 CSV·SSE·조합 출력·도구 반환·봉투의 JSON Schema는? 버전 규칙은? | 이 묶음 |
| `05_iac_cdk.md` | CDK 앱 구조, 스택별 리소스, context 키, IAM 역할, 배포·삭제 명령, 1차 최소 구성, production으로 넓힐 때 바꾸는 값은? | 이 묶음 |
| `06_collect.md` | `sources.yaml` 칸, 표본 뽑기, 수집 SF·Lambda, 판정·레지스트리 쓰기, 날짜 식별, 결과 CSV 만들기, 손으로 받은 파일 넣기는? | 다른 작성자 |
| `07_parse_ingest.md` | 어댑터·조항 분할·품질 검사, 적재 SF, Glue `rqa-load`, 유효 구간, curated·KB 수집, 무효화는? | 다른 작성자 |
| `08_graph.md` | 노드·간선 ID, 1차 3간선 적재, `revision_chain` SQL, 2차 YAML·`tbox.py`·게이트는? | 다른 작성자 |
| `09_tools_agent.md` | 도구 3개(2차 10종) 구현, 에이전트 흐름·프롬프트·인용 검증·상한, Runtime 배포는? | 다른 작성자 |
| `10_web.md` | FastAPI·SSE·인증 헤더, SPA 화면(1차 채팅·CSV), WebStack 설정은? | 다른 작성자 |
| `11_eval_ops.md` | 골든셋 형식·평가 스크립트·LLM 채점·날짜 골든셋, 관찰·CI·운영 장치·반출은? | 다른 작성자 |
| `prompts/` | Claude Code 세션 지시문(1 프롬프트 = 1 세션 = 1 PR), 리허설 체크리스트, 2차 백로그 | 다른 작성자 |
| `aidlc/` | 현장 AI-DLC v1 + Kiro 쓰는 법과 입력 문서(비전·요구·제약 등) | 다른 작성자 |

## 4. 표기 규칙 (모든 문서 공통)

| 표기 | 뜻 |
|---|---|
| `[1차]` | 꼭 만든다(한 사이클). 리허설·현장 필수 |
| `[2차]` | 정교화·간단한 프로덕션. 1차 계약에 덧붙이기만 |
| `[1차 생성/2차 채움]` | 테이블·필드·리소스는 1차에 만들고 값은 2차부터 |
| 3차 | 동률 혼자·이후. 이름만 적고 설계하지 않음 |
| `(제안)` | 원문(설계 v9)에 없어 문서 작성자가 정한 것. 리뷰 때 우선 확인 |
| `(확인 필요)` | 리허설·배포·문서로 확인해야 하는 것. 코드는 설정값으로 빼고 `TODO(확인 필요)` 주석 |
| `(배포 때 문서 확인)` | AWS 리소스 속성 이름이 원문에서 확인되지 않음. 추측해 쓰지 않음 |
| `(확인)`·`(추정)` | 원문에서 확인한 사실 / 추정 |
| `영역-R번호` | 결정 번호(원문 결정 기록 109개). 예 `적재-R11` |
| 숫자 기준 | 모두 시작값(추정). 바꾸면 `docs/worklog.md`에 값과 이유 |

문서 맨 위 형식: 한 줄 목적 → "이 문서로 정하는 것 / 정하지 않는 것" → 관련 결정 번호.

## 5. 문서끼리 다를 때

1. 범위(1차/2차/3차) → 브리프 3절과 `01`.
2. 계약·이름(ID·경로·키·테이블·스키마·도구·API·CSV) → `03`·`04`. 리소스·역할 이름 → `05`. 폴더·모듈 이름 → `02`.
3. 그 밖 → 그 영역 문서(`06`~`11`).
4. 고칠 곳을 찾으면 코드를 맞추지 말고 `DECISIONS_FOR_DONGRYUL.md`에 한 줄 남기고 동률에게 묻는다.

## 6. 전체 파일 목록

```
dev/
├─ _brief.md               # 공통 브리프 — 모든 문서가 "먼저 읽을 것"으로 가리킴
├─ 00_README.md
├─ 01_scope_and_phases.md
├─ 02_repo_and_conventions.md
├─ 03_data_model.md
├─ 04_contracts.md
├─ 05_iac_cdk.md
├─ 06_collect.md
├─ 07_parse_ingest.md
├─ 08_graph.md
├─ 09_tools_agent.md
├─ 10_web.md
├─ 11_eval_ops.md
├─ 12_rulings.md            # 검토 판정 — 문서끼리 다르면 이 표가 우선
├─ prompts/
│  ├─ README.md
│  ├─ P00_kickoff.md            P01_infra_base.md        P02_collect.md
│  ├─ P03_dates_csv.md          P04_parse.md             P05_ingest_kb_graph.md
│  ├─ P06_agent.md              P07_web.md               P08_eval.md
│  ├─ P09_rehearsal_checklist.md                         P10_phase2_backlog.md
└─ aidlc/
   ├─ README.md
   ├─ 01_vision.md  02_requirements.md  03_constraints.md
   └─ (그 밖 현장 입력 문서 — aidlc/README.md 목록이 정본)
```

"원문 a9_XX" 표기는 아키텍처 v10 HTML(`docs/inputs/reference/`)의 탭을 가리킨다. 대응표는 `_brief.md` 6절. 결정 기록 정본은 그 HTML의 "결정 기록" 탭.


## 7. 문서끼리 다를 때
`12_rulings.md`(검토 판정) → `03`·`04`·`05`(정본) → 나머지 순서로 따른다. 세션을 시작할 때 `12_rulings.md`를 먼저 읽힌다.
