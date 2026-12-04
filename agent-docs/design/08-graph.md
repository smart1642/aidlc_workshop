# 08 그래프

> 규정·판·조항을 Aurora `kg.node`·`kg.edge`에 규칙으로 잇는 지식 그래프의 모양·ID·적재·게이트·TBox·간선 만드는 절차를 정한다. 1차에 만든 행이 2차 TBox·도구에서 그대로 쓰이게 ID를 처음부터 고정한다.
> 위상: rqa 설계 기준선(D-018) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 그래프 원칙 · 노드 6·간선 9(만드는 법·확신·순서·`enabled` 기준) · 노드·간선 ID 규칙(`kg/ids.py`) · `kg.node`·`kg.edge`·`kg.judgement`에 채우는 칸과 `props` 키 · 1차 적재 7단계 · `revision_chain` SQL 조건 · TBox YAML 4종 형식 · `tbox.py`·`graph_sql.py` 함수 · 간선 만드는 절차와 승인 경계 · 유효 구간 6종·어긋남 검사 · abox-load 게이트 · `kg/presence.json` 형식 · 구현 순서 G1~G12 | `kg` DDL 전문·GRANT·값 목록(→ `04-data-model.md`, 받은 03 §3.5·§4) · 도구 입출력 스키마·봉투(→ `05-contracts.md`) · 도구 핸들러·라우터·Gateway·Cedar(→ `09-retrieval-agent.md`) · 유효 구간 계산 절차·Glue·SF 배치·Map B·무효화(→ `07-parse-ingest-kb.md`) · GraphRAG 보강안(→ `10-graphrag-review.md`) · 그래프 사용 지표(→ `12-eval.md`) · CDK·IAM(→ `13-infra-security-ops.md`) · 작업 단위 확정(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) |

근거: 받은 08 §0~§10·구현 순서·수용 기준·3차 · 받은 03 §1·§3.5·§3.6·§4·§6·§7 · 받은 07 §9·§10·§16·§18 · 받은 09 §2-3·§3-2·§9·§11·§16 · 받은 04 §9 · 받은 12 #1·#3·#13·#19 · 받은 13 §1·§4·§8 · 받은 14 §1(R09·R10)·§2(X21·X29)·§3 · 받은 01 §1.6·§2 · 받은 02 §1·§3·§4.7·§4.8 · 받은 05 §3.5·§5.1 · 받은 11 §8·§9·§10·§15 · 받은 P05 · 받은 P10(Q08·Q10·Q13) · D-015·D-018

표기: `(제안)`·`(확인 필요)`·`(추정)`·시작값은 받은 문서 표시 그대로다. "받은 문서 기준 확인"은 받은 문서가 `(확인)`이라 적었다는 뜻이고 이 세션에서 다시 확인하지 않았다. `그래프-R1` 같은 번호는 받은 묶음이 근거로 삼은 원문의 결정 번호다. 작업 ID(P0N·Qnn·Rnn)는 받은 P05·P06·P10·14의 범위 설명으로 붙였고(추정) 확정은 `14-delivery-plan.md`다.

## 0. 한눈에

```text
[1차] P05  Regulation ─HAS_VERSION→ RegulationVersion ─HAS_CLAUSE→ Clause
           Clause ─SUPERSEDES→ Clause(옛, 같은 clause_key)
           kg/ids.py · glue/abox_load.py 7단계 · kg/presence.json(행 수)
      P06  도구 1개 revision_chain(재귀 CTE)
[2차] Q08  Map B 짝 SUPERSEDES(how = llm) · Glue 3종 분리(kg-propose · abox-load · curated-build)
      Q10  + Agency · Topic · ExternalRef 노드, ISSUED_BY · REPLACES · REFERENCES · ABOUT 간선, 판 → 판 SUPERSEDES
           + kg/*.yaml TBox 4종 · tbox.py 지도 · graph_sql.py · abox-load 게이트 전부 · window_state 6종
      Q13  그래프 도구 5종(Lambda rqa-tools-graph)
[3차] R09  EQUIVALENT_TO        R10  실행별 되돌리기 · 무효화 정리
```

- 최종 상태는 2차 끝이다: 노드 6종 · 간선 8종(라벨 7개 — `SUPERSEDES`가 조항 쌍·판 쌍 둘). 9번째 `EQUIVALENT_TO`는 [3차] R09.
- GraphRAG는 직접 구현한다. Neptune·KB GraphRAG·OWL은 쓰지 않는다(그래프-R1, 받은 문서 기준 확인).
- 노드·간선 ID는 idRule로만 만든다. 모델은 ID도 SQL도 만들지 않는다.
- 규칙으로 확정되는 간선이 먼저다. 모델은 규칙이 못 정한 것만 닫힌 목록에서 고르고, 다른 모델 호출이 검증한다.
- 0건은 "없다"가 아니다. `NOT_CONFIRMED`로 구분한다.
- `REFERENCES`·`ABOUT`은 표본 20건 평가를 넘어야 `enabled`다(시작값 0.9 · 0.8).
- 테이블·ID는 1차부터 2차 모양 그대로다. 2차는 행만 더한다(계약은 덧붙이기만).
- 사람이 정해야 하는 것은 15절(열린 질문 7개).

## 1. 원칙

받은 08 §0·§2·§7·§8·§10 · 받은 03 §4 · 받은 09 §11-2.

| 원칙 | 내용 | 근거 |
| --- | --- | --- |
| 직접 구현 | Aurora `kg.node`·`kg.edge` + SQL. Neptune·KB GraphRAG·OWL 안 씀 | 그래프-R1 |
| ID는 idRule로만 | 노드·간선 ID는 `kg/ids.py`(2차 `tbox.id_for`)가 만든다. 모델이 ID를 만들지 않는다 | 그래프-R1·R7 |
| 모델은 SQL을 쓰지 않음 | SQL은 코드가 만든 매개변수 SQL만. 1차는 도구 함수 안 고정 문자열, 2차는 `graph_sql.py` | 그래프-R1 |
| 규칙 우선 | 정규식·같은 키·레지스트리로 확정되는 것은 규칙. 모델은 규칙이 못 정한 것만, 닫힌 목록(`topics.yaml` 주제, 규정 ID 목록)에서 고르기만. 자유 생성 금지 | 그래프-R6 |
| 0건과 "없다" 구분 | 0건은 `NOT_CONFIRMED`("이번 그래프 조회로는 확인되지 않음"). 도구 반환은 `not_confirmed = true` | 받은 08 §7 |
| 공통 WHERE | 모든 그래프·메타 SQL에 `doc_status = 'final'`·`in_source`·구간 조건을 항상 붙인다. LLM 인자로 끄지 못한다 | 검색-R6 |
| 1차 = 2차 모양 | 1차도 2차 DDL 그대로 만들고(칸을 나중에 더하지 않게) ID 규칙도 같다 | 받은 08 §2 |
| 지우지 않음 | 원천에서 사라진 행은 `in_source = false` + `valid_to`로 닫는다. `rqa_etl`에 DELETE가 없다 | 그래프-R7 |
| 본문은 노드 밖 | 조항 `text`는 `meta.clause`에 둔다. 노드에는 `text_sha`만 | 받은 08 §2-1 |
| 지도에는 있는 것만 | 그래프 지도·도구에는 `presence.json` 행 수 > 0 이고 `enabled`인 라벨·간선, 실제 속성 이름만 | 그래프-R7 |
| 낮은 확신은 "가능성" | `confidence` 0.8 미만 간선·판은 답에서 "가능성"으로만 쓴다 | 받은 08 §8 |
| 짧은 탐색은 SQL | 4단계 이하는 SQL. 그래프 알고리즘이 필요하면 도구 Lambda 안 NetworkX | 받은 08 §7 |
| 쓰지 않는 간선 | `SAME_TOPIC`(`ABOUT`으로 같은 주제를 거쳐 연결한다) | 받은 08 §5 |

## 2. 그래프 모양

받은 08 §5(그래프-R4) · 받은 03 §3.5·§7 · 받은 14 §1. 2차 끝 상태를 기준으로 적고 순서를 칸으로 둔다.

### 2.1 노드 6종

| 노드 | 뜻 | 쓰임(`use`) | 순서 |
| --- | --- | --- | --- |
| `Agency` | 기관(출처) | anchor만. 경유 금지(1홉 이웃 200 초과) | [2차] Q10 |
| `Regulation` | 규정 문서 | anchor · terminal | [1차] P05 |
| `RegulationVersion` | 규정의 한 판 | terminal | [1차] P05 |
| `Clause` | 조항 하나의 한 판 | anchor · transit · terminal | [1차] P05 |
| `Topic` | 주제(`topics.yaml` 항목) | transit · terminal | [2차] Q10, `ABOUT`과 함께 |
| `ExternalRef` | 해석하지 못한 인용 | terminal | [2차] Q10, `REFERENCES`와 함께 |

### 2.2 간선 9종

| # | 간선 | 출발 → 도착 | 만드는 법 | 확신 | 순서 | `enabled` 기준 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `HAS_VERSION` | Regulation → RegulationVersion | 규칙(레지스트리 판 목록) | 0.95 | [1차] P05 | 필수 |
| 2 | `HAS_CLAUSE` | RegulationVersion → Clause | 규칙(`clauses.json`) | 0.95 | [1차] P05 | 필수 |
| 3 | `SUPERSEDES` | Clause(새) → Clause(옛) | 규칙(같은 `clause_key`) + Map B 짝짓기(번호가 바뀐 조항) | 규칙 0.95 · LLM 짝 0.75 | [1차] P05(규칙) · [2차] Q08(짝) | 필수 |
| 4 | `SUPERSEDES` | RegulationVersion → RegulationVersion | 규칙(판 순서), `conflict` 표시 | 0.95 | [2차] Q10 | 필수 |
| 5 | `REPLACES` | Regulation → Regulation | 규칙(폐지·대체 표기) | 0.95 | [2차] Q10 | 필수 |
| 6 | `ISSUED_BY` | Regulation → Agency | 규칙(`sources.yaml`) | 0.95 | [2차] Q10 | 필수 |
| 7 | `REFERENCES` | Clause → Clause 또는 ExternalRef | `cite_patterns.yaml` 정규식. 해석 실패는 ExternalRef | 0.7~0.95 | [2차] Q10 | 표본 20건 해석 성공률·정밀도 ≥ 0.9 |
| 8 | `ABOUT` | Clause → Topic | LLM 제안 → 다른 모델 검증(9절) | CORRECT 0.8 · UNSURE 0.5(`draft`) | [2차] Q10 | 표본 20건 정밀도 ≥ 0.8 |
| 9 | `EQUIVALENT_TO` | Regulation → Regulation | 규칙·사람 | 0.75 | [3차] R09 | 표본 20쌍 정밀도 ≥ 0.75 기록 뒤 결정 |

- "간선 9종"은 이 표의 9줄이다. 라벨은 8개(`SUPERSEDES`가 두 줄)이고 받은 03 §7의 "1차 3종 + 나머지 6종"과 같다.
- 기준 숫자는 시작값(추정)이다. 못 미치면 `enabled: false`로 두고 지도·도구에서 숨긴다(13.2절).
- 받은 01 §2 S5의 "필수 간선 5종"은 라벨 기준 `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`·`REPLACES`·`ISSUED_BY`로 읽는다(추정).
- `SUPERSEDES`는 출발·도착 라벨이 같아야 한다(`sameLabel: true`, 7절).

### 2.3 그림

```mermaid
flowchart LR
  AG["Agency"]
  RG["Regulation"]
  RV["RegulationVersion"]
  CL["Clause"]
  TP["Topic"]
  EX["ExternalRef"]
  RG -->|"HAS_VERSION 1차"| RV
  RV -->|"HAS_CLAUSE 1차"| CL
  CL -->|"SUPERSEDES 1차 규칙 · 2차 짝"| CL
  RV -->|"SUPERSEDES 2차"| RV
  RG -->|"REPLACES 2차"| RG
  RG -->|"ISSUED_BY 2차"| AG
  CL -->|"REFERENCES 2차"| CL
  CL -->|"REFERENCES 2차 (해석 실패)"| EX
  CL -->|"ABOUT 2차"| TP
  RG -.->|"EQUIVALENT_TO 3차"| RG
```

```text
Regulation        ─HAS_VERSION [1차]→            RegulationVersion
RegulationVersion ─HAS_CLAUSE [1차]→             Clause
Clause            ─SUPERSEDES [1차 규칙 · 2차 짝]→ Clause(옛 판)
RegulationVersion ─SUPERSEDES [2차]→             RegulationVersion(옛 판)
Regulation        ─REPLACES [2차]→               Regulation
Regulation        ─ISSUED_BY [2차]→              Agency
Clause            ─REFERENCES [2차]→             Clause 또는 ExternalRef(해석 실패)
Clause            ─ABOUT [2차]→                  Topic
Regulation        ─EQUIVALENT_TO [3차]→          Regulation
```

## 3. ID 규칙

받은 08 §1 · 받은 03 §6. 정본 표는 `04-data-model.md` 7절이고 아래는 그 가운데 그래프 줄이다. 1차부터 2차와 같다.

| 대상 | ID 규칙(idRule) | 예 | 순서 |
| --- | --- | --- | --- |
| `Agency` | `Agency:{code}` — `{code}`는 `source` 값 | `Agency:MFDS` | [2차] Q10 |
| `Regulation` | `Regulation:{doc_id}` — `@`·공백 금지 | `Regulation:MFDS-GMP-REG` | [1차] P05 |
| `RegulationVersion` | `RegulationVersion:{doc_id}@{version_id}` | `RegulationVersion:21CFR211@2026-03-01` | [1차] P05 |
| `Clause` | `Clause:{clause_ver_id}` = `Clause:{clause_key}@{version_id}` | `Clause:FDA/21CFR211/211.100(a)@2026-03-01` | [1차] P05 |
| `Topic` | `Topic:{slug}` — `topics.yaml`의 `id` | `Topic:contamination_control` | [2차] Q10 |
| `ExternalRef` | `ExternalRef:{sha256(정규화 인용)[:16]}` | — | [2차] Q10 |
| 간선 | 아래 코드 블록 | `E:3fa1…` | [1차] P05 |

```text
간선 ID = E:{sha256(label + "|" + src + "|" + dst + "|" + source)[:32]}    바뀌지 않는 컬럼만(그래프-R7). 접두·길이는 제안
```

- `doc_id`·`clause_key`·`version_id` 규칙은 `04-data-model.md` 7절 그대로다(받은 06 §1-2·§8, 받은 07 §4, 받은 12 #1).
- `source`(간선 컬럼)는 해시에 들어가므로 1차·2차에 같은 값을 쓴다. Map B 짝은 `source = llm`이라 규칙 간선과 ID가 갈린다.
- 코드 [1차] P05: `kg/ids.py`(제안) — 순수 함수 `regulation_id(doc_id)` · `version_id_node(doc_id, version_id)` · `clause_node_id(clause_ver_id)` · `edge_id(label, src, dst, source)` + 라벨 상수.
- [2차] Q10: `kg_schema.yaml`의 idRule과 `kg/ids.py` 결과가 같은지 단위 테스트로 묶는다. 코드를 다시 쓰지 않는다.
- 그래프 ID 함수는 `kg/ids.py`가 정본이다. `rqa_common.ids`에 사본을 두지 않는다(받은 02 §4.8).
- 그래프 라벨·간선 이름은 한 곳에서 읽고 코드에 흩어 두지 않는다(받은 P05).
- `kg/`는 Glue에서도 돌므로 Python 3.9 문법으로 쓴다(받은 02 §3, Glue 버전은 확인 필요).

## 4. 테이블과 채우는 칸

받은 08 §2 · 받은 03 §3.5. DDL 전문은 받은 03 §3.5, 쓰는·읽는 DB 사용자는 `04-data-model.md` 4.2절(쓰기 `rqa_etl`, 읽기 `rqa_readonly`·`rqa_app`).

### 4.1 컬럼

| 테이블 | 컬럼 | [1차] P05에 채우는 값 |
| --- | --- | --- |
| `kg.node` | `id`(PK) · `label` · `props`(jsonb) · `valid_from` · `valid_to`(int, YYYYMMDD) · `doc_status` · `in_source` · `first_seen_at` · `last_seen_at` · `run_id` | 전부. `in_source = true` 고정 |
| `kg.edge` | `id`(PK) · `label` · `src` · `dst` · `props`(jsonb) · `how` · `source` · `confidence` · `evidence` · `draft` · `l3_status` · `valid_from` · `valid_to` · `in_source` · `first_seen_at` · `last_seen_at` · `run_id` | 전부. `draft = false` · `l3_status = null` · `in_source = true` |
| `kg.judgement` | `subject` · `object` · `kind` · `verdict` · `model` · `prompt_version` · `run_id` · `ts`. PK (`subject`, `object`, `kind`)(제안) | 테이블만 만든다. 채움은 [2차] Q01(`reason_summary`) · Q10(`ABOUT`·`REFERENCES`) |

- 인덱스: `node_label_idx`(label) · `edge_src_label`(src, label) · `edge_dst_label`(dst, label) · `node_props_gin`(GIN `props`).
- `how` 값 `rule`·`llm`, `source` 값 `registry`·`clauses`·`cite_patterns`·`llm`(제안 값). `l3_status` 값 `auto_verified` 등. `verdict` 값 `CORRECT`·`WRONG`·`UNSURE`.

### 4.2 노드 3종 props

| `label` | `props` 키 | `valid_from`·`valid_to` | `doc_status` |
| --- | --- | --- | --- |
| `Regulation` | `doc_id` · `source` · `title` · `kind` · `doc_type` · `lang` · `source_keys[]` | 첫 판 `valid_from` ~ `99991231`(폐지면 폐지일) | 문서 상태(`final`·`withdrawn`) |
| `RegulationVersion` | `doc_id` · `version_id` · `version_label` · `version_basis` · `valid_from_basis` · `published_at` · `effective_at` · `file_sha` · `parsed_prefix` · `window_state` | 판 구간(10절) | 판 `doc_status` |
| `Clause` | `clause_key` · `clause_ver_id` · `doc_id` · `version_id` · `number` · `title` · `section_path[]` · `text_sha` · `file_sha` · `effective_override` · `is_deleted` · `window_state` | 조항 구간(10절) | 판 `doc_status` |

- `source_keys[]`: 같은 규정이 다른 `site_code`로 두 번 들어오면 노드 하나 + 코드 모음(그래프-R4).
- 과거 판도 `doc_status = final`로 두고 구간으로만 가른다(받은 12 #3).

### 4.3 간선 3종 규칙

| `label` | `src` → `dst` | 만드는 규칙 | `how` | `source` | `confidence` | `evidence` | `props` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `HAS_VERSION` | Regulation → RegulationVersion | 레지스트리 판 목록 | `rule` | `registry` | 0.95 | `"registry:VER"` | `{}` |
| `HAS_CLAUSE` | RegulationVersion → Clause | `clauses.json` | `rule` | `clauses` | 0.95 | `"clauses.json"` | `{order}` |
| `SUPERSEDES` | Clause(새) → Clause(옛) | 같은 `clause_key`가 두 판에 모두 있을 때, 바로 앞 `final` 판의 조항에 | `rule` | `clauses` | 0.95 | `"rule:same_clause_key"` | `{from_ver, to_ver, same_text}` |

- `same_text = (새.text_sha == 옛.text_sha)`(제안). 1차에는 `meta.clause_change`가 없어 `revision_chain`이 이 값으로 `modified`·`unchanged`를 계산한다.
- 판 순서는 들어온 순서가 아니라 판 날짜 순이다. 과거판을 나중에 넣어도 사슬이 맞아야 한다(수집-R6).
- 간선 `valid_from`·`valid_to` = 새 쪽 끝점의 구간.
- 번호가 바뀐 조항 짝짓기(유사도·LLM)는 [2차] Q08 Map B 결과로 만든다: `how = llm` · `source = llm` · `confidence` 0.75.
- 판 → 판 `SUPERSEDES`는 [2차] Q10.
- 전제: 표본에 같은 문서의 개정 전후 판 쌍이 있어야 `SUPERSEDES`가 생긴다(받은 문서 기준 확인).

## 5. 적재 절차 1차

받은 08 §3 · 받은 07 §9 · 받은 P05. [1차] P05. Glue Python Shell `rqa-load`(진입점 `glue/load.py`)의 5번째 단계가 `glue/abox_load.py`의 함수를 부른다.

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 대상 | 이번 실행에 판이 들어온 문서 전체(새 판 + 같은 문서의 기존 판). `kind = regulation`만 |
| 2 | 노드 만들기 | 레지스트리 판 목록 + 각 판 `clauses.json` → 노드 행 목록(메모리) |
| 3 | 간선 만들기 | 4.3절 규칙 → 간선 행 목록 |
| 4 | 최소 검사 | 끊긴 간선(끝점 노드 없음) 0 · 같은 ID 중복 0 · 라벨이 상수 목록 안. 어긋나면 그 문서만 적재 보류 + 검토 `tbox_violation` |
| 5 | upsert | `INSERT … ON CONFLICT (id) DO UPDATE SET props, valid_from, valid_to, doc_status, last_seen_at = now(), run_id`. `first_seen_at`은 처음만. Data API `BatchExecuteStatement` 묶음 크기 시작값 200(추정) |
| 6 | 대조 | 문서별 노드·간선 수가 2·3단계 목록 수와 같은지. 다르면 실패(로그) |
| 7 | 존재표 | 라벨·간선별 전체 행 수(`in_source` · `doc_status = 'final'`)를 S3 `kg/presence.json`에. 1차는 `nodes`·`edges`만(11.2절) |

- DB는 Data API만, 시크릿 `rqa/aurora-etl`(`kg`·`meta` 쓰기), 역할 `rqa-glue`.
- 노드·간선 수는 `staging/load/run_id={ingest_run_id}/summary.json`의 `n_nodes`·`n_edges`에 남긴다.
- 모든 쓰기는 규칙 ID + upsert라 같은 매니페스트로 두 번 돌려도 수와 ID가 같다.
- 2·3단계 빌더는 순수 함수로 두고 단위 테스트한다. Data API는 가짜 어댑터(받은 P05).
- 1차 최소 검사와 2차 TBox 게이트의 차이는 11.1절, 1차 범위의 열린 질문은 15절 OQ-1.

## 6. revision_chain SQL 모양

받은 08 §4 · 받은 09 §2-3 · 받은 04 §9.1. [1차] P06, [2차] Q10에 `graph_sql.revision_chain_sql`로 옮긴다. SQL 전문은 받은 08 §4, 도구 입출력은 `05-contracts.md` 8.2절.

| 부분 | 조건 |
| --- | --- |
| 파라미터 | Data API 이름 파라미터 `:clause_key` · `:as_of`. 문자열 이어 붙이기 없음 |
| 시작점 | `kg.node`에서 `label = 'Clause'` · `props->>'clause_key' = :clause_key` · `doc_status = 'final'` · `in_source` · `valid_from <= :as_of` → `valid_from` 내림차순 1건. `as_of`에 유효한 조항이고, 없으면 가장 가까운 앞 판 |
| 따라가기 | `WITH RECURSIVE`. `kg.edge`에서 `src` = 지금 노드 · `label = 'SUPERSEDES'` · `in_source` → `dst`(옛 쪽)로 한 칸 |
| 깊이 상한 | `depth < 20`. hopLimit 시작값 20(판 수 상한) |
| 돌려주는 칸 | 노드 `id` · `version_id` · `valid_from` · `valid_to` · `text_sha` · `window_state` · 그 노드에서 나가는 `SUPERSEDES`의 `same_text` · `depth` |
| 노드 조건 | 사슬의 노드는 `doc_status = 'final'`만 |
| 정렬 | `valid_from` 오름차순(옛 판 → 새 판) |
| 공통 조건 | `doc_status = 'final'` · `in_source` · 구간을 항상 붙인다(검색-R6). 1차는 도구 함수 안 고정 문자열 |
| 읽는 계정 | `rqa_readonly`(시크릿 `rqa/aurora-readonly`). 1차는 Runtime이 직접 읽고(받은 12 #13) 2차에 도구 Lambda로 옮긴다 |
| 0건 | `steps = []` + `not_confirmed = true` |

`change_type` 계산(저장하지 않고 계산한다):

| 순서 | 값 | 규칙 |
| --- | --- | --- |
| [1차] P06 | `first` | 사슬의 첫 판 |
| [1차] P06 | `modified` | `same_text = false` |
| [1차] P06 | `unchanged` | `same_text = true` |
| [2차] Q08 뒤 | `added` · `deleted` · `renumbered` + `change_class` · `summary` | `meta.clause_change`의 값 |

- `edge_confidence`는 `SUPERSEDES` 간선의 `confidence`다. 0.8 미만이면 "가능성"으로만 쓴다.
- 1차 라우터 프롬프트의 그래프 지도는 고정 문장이다: "Clause는 판마다 하나, SUPERSEDES로 옛 판과 이어짐, revision_chain으로만 조회"(받은 09 §3-2).

## 7. TBox YAML 4종

받은 08 §6. [2차] Q10. Git 정본은 `kg/` 폴더이고 빌드 때 CDK 자산으로 복사한다(받은 02 §1). 형식은 (제안)이다.

| 파일 | 역할 | 모양 | 규칙 |
| --- | --- | --- | --- |
| `kg/kg_schema.yaml` | TBox: 라벨·간선·enum | `version` · `defaults{hopLimit, transitMaxDegree}` · `nodes.{라벨}{idRule, use[], props{}, time{validFrom, validTo, windowState}, enabled, meaning}` · `edges.{간선}{from[], to[], sameLabel, how[], confidence{}, evidence, enabled, meaning}` · `enums{window_state[], doc_status[]}` | `defaults` 시작값 `hopLimit: 4` · `transitMaxDegree: 200`. `use` 값 `anchor`·`transit`·`terminal`. `enabled: false`면 지도·도구에서 숨김 |
| `kg/reg_vocab.yaml` | 이름표(그래프-R7): 기관·문서 종류·규정의 이름과 별칭 | 목록 `{id, kind, node, pref{ko, en}, aliases[], reviewedAt}`. `kind` 값 `agency`·`doc_type`·`regulation` | 파이프라인은 표에 있는 행으로만 잇는다. 없는 값은 대기열 `kg/staging/vocab_queue.jsonl`로. `reviewedAt`은 사람이 확인한 날짜이고 다시 돌려도 덮어쓰지 않는다 |
| `kg/topics.yaml` | 주제(SKOS 형태, 20~30개) | 목록 `{id, prefLabel{ko, en}, altLabel[], broader, narrower[], scopeNote}` | `id`가 `Topic:{slug}`의 slug. 샘플에 안 쓰이는 주제는 지운다(받은 문서 기준 확인) |
| `kg/cite_patterns.yaml` | 인용 규칙 | 목록 `{source, pattern, target, confidence}`. `pattern`은 이름 그룹 정규식, `target`은 `clause_key` 틀 | 해석 실패 → `ExternalRef`(`confidence`·`evidence` 필수). 정규식 원천은 이 파일과 `config/clause_rules.yaml`뿐이고 코드에 정규식 목록을 따로 두지 않는다(받은 02 §4.7) |

예(받은 08 §6에서 줄임):

```yaml
# kg/kg_schema.yaml
version: 1
defaults: {hopLimit: 4, transitMaxDegree: 200}
nodes:
  Clause:
    idRule: "Clause:{clause_key}@{version_id}"
    use: [anchor, transit, terminal]
    time: {validFrom: valid_from, validTo: valid_to, windowState: window_state}
    enabled: true
    meaning: "조항 하나의 한 판"
edges:
  SUPERSEDES:
    from: [Clause, RegulationVersion]
    to: [Clause, RegulationVersion]
    sameLabel: true
    how: [rule, llm]
    confidence: {rule: 0.95, llm_pair: 0.75}
    evidence: required
    enabled: true
enums:
  window_state: [closed, open, open_no_start, draft, conflict, same_date_review]
  doc_status: [draft, final, superseded, withdrawn, invalid]
---
# kg/reg_vocab.yaml
- id: agency.mfds
  kind: agency
  node: "Agency:MFDS"
  pref: {ko: 식품의약품안전처, en: MFDS}
  aliases: [식약처, MFDS, Ministry of Food and Drug Safety]
  reviewedAt: null
---
# kg/topics.yaml
- id: contamination_control
  prefLabel: {ko: 오염 관리, en: Contamination control}
  altLabel: [교차 오염, cross-contamination]
  broader: production
  narrower: []
---
# kg/cite_patterns.yaml
- source: FDA
  pattern: "§\\s*(?P<part>\\d+)\\.(?P<sec>\\d+)"
  target: "FDA/21CFR{part}/{part}.{sec}"
  confidence: 0.9
```

- `nodes.{라벨}.props`는 속성 이름과 타입의 표다(예 `clause_key: str`, `effective_override: date?`, `window_state: enum(window_state)`). 전체 예는 받은 08 §6-1.

## 8. tbox.py와 graph_sql.py

받은 08 §7(그래프-R1·R7). [2차] Q10. 둘 다 `kg/` 아래.

### 8.1 tbox.py

| 함수 | 입력 → 출력 | 규칙 |
| --- | --- | --- |
| `load(path="kg/") -> TBox` | YAML 4종 + `presence.json` | 스키마 검사. 실패 = 예외 |
| `summary() -> str` | 라우터 프롬프트용 그래프 지도 | 실제 행이 있고(`presence.json` > 0) `enabled`인 라벨·간선, 실제 속성 이름만 |
| `label_card(label) -> dict` | 속성·간선·뜻·시점 규칙 | `describe_graph` 도구가 쓴다 |
| `routes(from_label, to_label) -> list[Path]` | 가능한 경로 | 경유 금지(`use`, `transitMaxDegree`)와 `hopLimit`을 지킨다 |
| `match_terms(text) -> list[(vocab_id, node_id)]` | 질문 속 기관·문서 종류 말 | `reg_vocab.yaml`로 먼저 풀고 LLM은 나머지만 |
| `id_for(label, **fields) -> str` | idRule로 만든 ID | `kg/ids.py`와 같은 결과(테스트) |
| `NOT_CONFIRMED` | 상수 `"이번 그래프 조회로는 확인되지 않음"` | 0건과 "없다"를 구분 |

### 8.2 graph_sql.py

| 함수 | 만드는 SQL |
| --- | --- |
| `common_where(alias, as_of)` | `{a}.doc_status = 'final' AND {a}.in_source AND {a}.valid_from <= :as_of AND {a}.valid_to > :as_of` — 모든 그래프·메타 SQL에 항상(검색-R6) |
| `neighbors_sql(node_id, rel_types, direction, depth, as_of)` | `WITH RECURSIVE`. `depth`는 2 이하 |
| `path_sql(route, anchor_id, as_of)` | JOIN 사슬 |
| `revision_chain_sql(clause_key, as_of)` | 6절 SQL(1차에서 옮겨 옴) |
| `find_anchor_sql(terms, label?)` | `props` GIN 조회 |

### 8.3 단위 테스트 필수 항목

`kg/tests/`에 두고 PR CI에서 AWS 없이 돈다(받은 11 §8).

- 지도에 행 0 라벨·간선이 안 나온다.
- 경유 금지 경로가 안 나온다.
- 모든 SQL에 공통 WHERE가 있다(문자열 검사).
- SQL은 매개변수만 쓴다.
- `tbox.id_for` 결과가 `kg/ids.py`와 같다.

## 9. 간선 만드는 절차

받은 08 §8(그래프-R6) · 받은 07 §16. [2차] Q08(Glue 작업 분리) · Q10(내용).

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 규칙 | 정규식·같은 키·레지스트리로 확정되는 것: `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`·`REPLACES`·`ISSUED_BY`·`REFERENCES` |
| 2 | 모델 제안 | 규칙이 못 정한 것만. 닫힌 목록(`topics.yaml` 주제, 규정 ID 목록)에서 고르기, 자유 생성 금지. Glue `rqa-glue-kg-propose`(받은 08: Haiku 5.5, 배치) → S3 `kg/staging/` · `kg/proposals/` |
| 3 | 검증 | 다른 호출(받은 08: Opus 5.5)에 원문 + 연결 결과만 준다 → `CORRECT`·`WRONG`·`UNSURE`. 확인 항목: "연결한 판 날짜가 원문보다 늦지 않은가" · "넓은 이름을 좁힐 근거가 있는가" |
| 4 | 적재 | `WRONG`은 버리고 판정만 남긴다 · `UNSURE` → `draft = true` · `confidence` 0.5 · 검토(`about_rejected`) · `CORRECT` → `confidence` 0.8 · `source = llm` · `l3_status = auto_verified` |
| 5 | 사람 | 검토함 답 → 맞음은 `draft` 해제, 틀림은 삭제(15절 OQ-6) |
| 6 | 기록 | 모든 판정을 `kg.judgement(subject, object, kind, verdict, model, prompt_version, run_id, ts)`에 → 같은 쌍을 다시 묻지 않는다 |
| 7 | 답에서 | `confidence` 0.8 미만 간선·판은 "가능성"으로만 |

- 모델 입력: 조항 본문은 구분 태그 안 데이터로만 넣고, 정해진 JSON만 받고, 도구 권한이 없다(받은 07 §16).
- `ABOUT` 제안·검증 프롬프트는 `prompts/`에 명세로 둔다(역할 · 입력 · 규칙 · 출력 JSON · 금지).
- 모델 ID는 코드에 적지 않고 설정에서 읽는다. 어느 키에서 읽는지와 검증 모델은 15절 OQ-4.
- 에이전트(Claude)는 kg-propose를 실행하지 않는다. 코드·단위 테스트(모델 호출은 mock)까지이고 실행은 사람이 배포 뒤에 한다.

자동과 사람 승인의 경계(받은 문서 기준 확인):

| 대상 | 처리 |
| --- | --- |
| 새 노드 · 규칙 간선 | 자동(TBox 게이트 통과 시) |
| 주제 연결(`ABOUT`) | 이중 검증 통과분만 자동 |
| 새 노드 종류·관계 종류 · 주제 병합 · TBox 위반 · 검증 탈락 | 사람 |

승인 흐름:

1. 검토함에 YAML diff가 올라온다(`kg/proposals/`의 TBox diff).
2. 사람이 승인한다(`review.decision`, `pr_url`에 PR 링크).
3. Git PR로 `kg_schema.yaml`·`topics.yaml`을 고친다. 이 리포에서는 `develop` 대상 PR이고 사람이 머지한다.
4. 병합 = 승인 기록.
5. abox-load를 재검증 모드로 다시 돌린다(`rqa_etl`이 `review.decision`을 읽는다 — 받은 03 §4 제안).

## 10. 유효 구간과 window_state

받은 08 §9(그래프-R5) · 받은 07 §10 · 받은 12 #3·#19. 계산 절차는 `07-parse-ingest-kb.md`, 요약은 `04-data-model.md` 9절.

| `window_state` | 뜻 | 순서 | `as_of`를 지정한 질의 |
| --- | --- | --- | --- |
| `closed` | 시작·끝을 안다 | [1차] P05 | 쓴다 |
| `open` | 시작만 안다(현행) | [1차] P05 | 쓴다 |
| `open_no_start` | 현행인데 시작일을 모른다 → `version_basis = collection`, 검토 `collection_basis` | [1차] P05 | 안 쓴다. 오늘 기준 질의에서만 "시작일 모름 — 지금 유효" |
| `draft` | `doc_status = draft`. 구간 계산에서 뺀다 | [1차] P05 | 안 쓴다 |
| `conflict` | 날짜 순서와 현행 표시가 엇갈린다 | [2차] Q10 | 구간을 쓰지 않고 검토(`window_conflict`) |
| `same_date_review` | 같은 날 파일이 둘 | [2차] Q10 | 안 쓴다 |

| 항목 | 규칙 |
| --- | --- |
| 시작·끝 | 받은 07 §10 그대로: 반열림 `valid_from ≤ as_of < valid_to`, 현행 `99991231` |
| 시점 질의 | `as_of` 지정 질의는 `window_state`가 `closed`·`open`이고 `version_basis ≠ collection`인 것만 |
| 그날 판 없음 | 가장 가까운 앞 판 + "그날 판은 갖고 있지 않다"(`version_not_found` + 후보). `get_clause`의 `nearest_prior` |
| 1차 불변식 | 같은 문서 판 구간 겹침 0 · 현행 판 1개(받은 P05, 받은 11 §8) |
| 어긋남 검사 [2차] Q10 | 같은 규정에서 구간이 겹치는 두 판 0 · `valid_to < valid_from` 0 · `closed` 판은 모두 `SUPERSEDES` 끝점이거나 `REPLACES` 대상 |
| 구간이 겹치면 | 날짜 근거를 확인하고, 그래도 안 풀리면 그 문서의 구간을 쓰지 않는다(받은 11 §9 S5) |

- `open_no_start` 판의 `valid_from`에 넣을 값은 받은 문서에 없다(`04-data-model.md` OQ-7).

## 11. abox-load 게이트와 존재표

### 11.1 게이트

받은 08 §10(그래프-R7) · 받은 07 §16·§18. [2차] Q10. Glue 작업은 [2차] Q08에서 `rqa-load`를 `rqa-glue-kg-propose` · `rqa-glue-abox-load` · `rqa-glue-curated-build`로 나눈다(코드는 그대로 다시 쓴다).

| 단계 | [2차] 하는 일 | [1차] P05에 있는 것 |
| --- | --- | --- |
| TBox 검증 게이트 | 모르는 라벨·타입 · 중복 ID · 끊긴 간선 · enum 밖 값 · `evidence` 없음 = 0. 막히면 적재하지 않고 검토(`tbox_violation`) | 최소 검사 3가지(5절 4번). 그 문서만 보류 |
| 줄어듦 가드 | 라벨·간선별로 직전보다 10% 넘게 줄면 적재 보류(시작값) | 없음 |
| 업서트·대조 | 같은 ID 덮어쓰기(멱등), 개수가 준비 파일과 맞는지 대조 | upsert + 문서별 수 대조 |
| 닫기 | 원천에서 사라진 행은 지우지 않고 `in_source = false` + `valid_to`. 대조가 맞은 뒤에 따로 한다 | 없음(`in_source = true` 고정) |
| 존재표 | `kg/presence.json`에 `props`(실제 속성 이름)까지 | 행 수만 |
| 되돌리기 | [3차] R10 | — |

- 2차 적재 SF 순서: Map A → Map B → kg-propose → abox-load → curated-build → 건수 게이트 → KB 수집 → 마무리(받은 07 §16).
- 2차 abox-load = 1차 `glue/abox_load.py` + `clause_change` 적재 + 판 판정(`REVISED`·`EDITORIAL`·`UNCHANGED`) → 레지스트리 + TBox 게이트.
- 그래프 줄어듦 가드는 KB 건수 게이트(받은 07 §17, Q09, `LOAD_HELD`)와 다른 장치다. 둘 다 운영 멈춤 장치다(받은 11 §15).
- 무효화(받은 07 §18은 [2차], 만드는 작업은 `04-data-model.md` OQ-2): abox-load는 그 판 `kg.node`·`meta.clause`에 `doc_status = invalid` 표시만 한다. 간선 정리는 [3차] R10.

### 11.2 kg/presence.json

받은 08 §10-1(제안 형식) · 받은 03 §1. 계약 스키마 파일은 없다(`05-contracts.md` 2절).

```json
{"generated_at": "2026-12-04T09:00:00Z", "run_id": "(실행 ID — 15절 OQ-2)",
 "nodes": {"Regulation": 21, "RegulationVersion": 34, "Clause": 1873, "Agency": 7, "Topic": 0, "ExternalRef": 0},
 "edges": {"HAS_VERSION": 34, "HAS_CLAUSE": 1873, "SUPERSEDES": 912, "ISSUED_BY": 21, "REPLACES": 0, "REFERENCES": 0, "ABOUT": 0},
 "props": {"Clause": ["clause_key", "number", "title", "…"]}}
```

| 항목 | 규칙 |
| --- | --- |
| 쓰는 주체 | abox-load(1차는 `rqa-load` 안)가 S3 `kg/presence.json`에 덮어쓴다. 키 상수 `PRESENCE_KEY`(받은 02 §4.8) |
| 내용 | 1차 `nodes`·`edges`(행 수) → 2차 `props`(라벨별 실제 속성 이름) 추가 |
| 읽는 주체 | 도구 Lambda·Runtime이 시작 때 읽어 `tbox.summary()`에 반영한다(15절 OQ-3) |
| 효과 | 행 0 라벨·간선은 지도에서 빠진다 |

TBox를 고칠 때 문턱(받은 문서 기준 확인): 새 노드·간선은 질문·샘플 20% 이상에서 쓰일 때 넣는다. 5~20%는 보류. 95% 이상 빈 속성은 뺀다.

## 12. 그래프 도구 5종과의 접점

받은 09 §2-3·§9·§11·§16 · 받은 04 §9.2. 상세(핸들러·설명문·Gateway·Cedar)는 `09-retrieval-agent.md`, 입출력 칸은 `05-contracts.md` 8절. Lambda `rqa-tools-graph`.

| 도구 | 입력 | 이 문서에서 가져오는 것 | 순서 |
| --- | --- | --- | --- |
| `describe_graph` | `label?` | `tbox.summary`(지도) · `tbox.label_card` | [2차] Q13 |
| `find_anchor` | `text` · `label?` | `reg_vocab.yaml` + `kg.node`(`find_anchor_sql`) | [2차] Q13 |
| `graph_neighbors` | `node_id` · `rel_types?` · `direction?` · `depth`(2 이하) · `as_of?` | `neighbors_sql`(재귀 CTE) | [2차] Q13 |
| `revision_chain` | `clause_key` · `as_of?` | 6절 SQL → `revision_chain_sql` | [1차] P06 → [2차] Q13 |
| `traverse` | `from_label` · `to_label` · `anchor_id` · `as_of?` | `tbox.routes` → `path_sql` | [2차] Q13 |

- 라우터 노드는 `tbox.summary()` 지도를 받고, 질의 처리 노드는 `tbox.match_terms`로 기관·문서 종류를 먼저 푼다(받은 09 §9).
- 0건은 `not_confirmed = true`. 도구 설명문에 "NOT_CONFIRMED는 '없다'가 아님"을 적는다(받은 09 §11-2).
- `graph_neighbors`가 돌려주는 간선의 `confidence`·`evidence`·`draft`가 답의 "가능성" 표기 근거다.
- `depth > 2`는 Cedar와 도구 Lambda가 둘 다 막는다(받은 09 §12).
- 영향도 유형 질문은 `compare_versions`·`graph_neighbors`가 있어야 해서 2차다(받은 01 §2).
- 지표: 그래프 인용률 · 관계 사용률 · 탐색 토큰 비율 · 0건 도구 호출 비율, 용어 3층 시험의 `find_anchor` 첫 후보(받은 09 §16, 받은 11 §10) → `12-eval.md`.

## 13. 구현 순서와 포함 기준

### 13.1 G1~G12와 작업 ID

받은 08 "1차·2차 구현 순서" · 받은 P05 · 받은 P10. 작업 ID 매핑은 (추정)이고 확정은 `14-delivery-plan.md`.

| G | 내용 | 의존 | 작업 ID |
| --- | --- | --- | --- |
| G1 | `kg/ids.py` + `tests/unit/test_kg_ids.py`(브리프 예 ID 재현) | 받은 07 §4 | P05 |
| G2 | `glue/abox_load.py` 노드·간선 빌더(순수 함수) + 테스트(판 3개 픽스처: 추가·수정·삭제·같은 본문) | G1 | P05 |
| G3 | upsert·대조(Data API) | DDL(P01) | P05 |
| G4 | `revision_chain` SQL을 `tools/graph/revision_chain.py`에 + 픽스처 DB 테스트(`rqa_test` 스키마) | G3 | P06 |
| G5 | `kg/kg_schema.yaml` + `tbox.load`·`id_for` + `kg/ids.py` 대조 테스트 | G1 | Q10 |
| G6 | `graph_sql.py`(공통 WHERE·이웃·경로·`revision_chain` 이전) + 테스트 | G4·G5 | Q10 |
| G7 | `tbox.summary`·`label_card`·`routes`·`match_terms` + `reg_vocab.yaml` | G5 | Q10 |
| G8 | `Agency` 노드 · `ISSUED_BY` · `REPLACES` · 판 → 판 `SUPERSEDES` 규칙 | G5 | Q10 |
| G9 | abox-load 게이트(TBox·줄어듦·대조·닫기·presence) | G5, Q08 | Q10 |
| G10 | `cite_patterns.yaml` + `REFERENCES` + 표본 20건 평가 | G9 | Q10 |
| G11 | `topics.yaml` + kg-propose(`ABOUT` 제안·검증) + `kg.judgement` + 표본 20건 평가 | G9, Q08 | Q10 |
| G12 | 유효 구간 6종·어긋남 검사 | G8 | Q10 |
| — | Map B 짝 `SUPERSEDES`(`how = llm`) · Glue 3종 분리 | P05 | Q08 |
| — | 그래프 도구 4종 추가 + `revision_chain` Lambda 이전 | Q10·Q12 | Q13 |

- G5~G12의 의존 칸은 받은 08에 없어 내용으로 읽은 것이다(추정).
- 2차 작업 순서 제안은 평가 → 검색 → 적재 → 그래프 → 에이전트 순이다(판단 목록 B17). Q10은 Q08 뒤, Q13은 Q10·Q12 뒤(받은 P10).
- 작업 하나 = intent 하나 = 브랜치 `<종류>/<이름>`(예 `feat/q10-graph-tbox`) = PR 하나(`develop` 대상). `/aidlc`는 사람이 VS Code에서 연다.

### 13.2 포함 기준과 표본 평가

받은 08 §5 · 받은 01 §2 S5 · 받은 14 §1 R09. 숫자는 시작값(추정)이다.

| 간선 | 표본 | 기준 | 못 미치면 | 작업 ID |
| --- | --- | --- | --- | --- |
| `REFERENCES` | 20건 | 해석 성공률·정밀도 ≥ 0.9 | `enabled: false`(지도·도구에서 숨김) | Q10 |
| `ABOUT` | 20건 | 정밀도 ≥ 0.8 | `enabled: false` | Q10 |
| `EQUIVALENT_TO` | 20쌍 | 정밀도 ≥ 0.75 기록 뒤 `enabled` 결정 | 켜지 않음 | R09 |

- 표본은 사람이 원문과 대조한다. 수치와 포함 여부(`enabled`)를 작업 로그 `docs/worklog.md`에 남긴다.
- 받은 08의 "2차(12/7 표본 결정)"는 "Q10에서 표본으로 결정"으로 읽는다(받은 13 §1).
- 기준을 바꾸면 값과 이유를 작업 로그에 남긴다.

## 14. 3차와 실험

받은 14 §1·§2·§3 · 받은 08 "3차". 3차는 Q19 다음이고 실험 X는 선택이다.

| ID | 무엇 | 끝났다는 증거 | 의존 |
| --- | --- | --- | --- |
| R09 | `EQUIVALENT_TO` 간선: 기관 간 같은 주제 규정 연결(규칙 + 사람). Regulation → Regulation, 확신 0.75 | 표본 20쌍 정밀도 ≥ 0.75 기록 뒤 `enabled` 결정 | Q10 |
| R10 | 그래프 되돌리기 + 무효화 정리: 실행별 차이로 되돌리기 · 무효화 때 간선 invalid · 구간 닫기 · `SUPERSEDES` 다시 잇기 · Map B 재비교 · 정정 알림 | 일부러 넣은 잘못된 판을 무효화 → 사슬이 원래대로, 정정 메일 1통 | Q09·Q10 |
| X21 | AWS Context(컨텍스트 그래프)를 YAML TBox·`topics.yaml`과 비교. 받은 14 기준 GA(보도 확인), 비정형 규제 문서에 맞는지 미확인 | 작업 로그 한 줄 | 선택 |
| X29 | LightRAG · HippoRAG식 그래프 퍼뜨리기 · Apache AGE · GraphRAG와 그래프 검색 비교(받은 14: 이전 조사) | 작업 로그 한 줄 | 선택 |

- 순서 제안: R05 → R09 → R10(받은 14 §3).
- 실험은 본 구성을 바꾸지 않고 설정·어댑터 하나만 바꿔 같은 골든셋으로 비교한다.
- R10의 저장 이름(실행별 차이를 둘 곳)은 받은 14에 없다. 그 작업을 시작할 때 덧붙이는 이름으로 정한다.
- R01(후보 탐색)은 `topics.yaml` 관련도를 쓴다(받은 14 §1).

## 15. 열린 질문

받은 문서끼리 어긋나는데 우선순위로도 정해지지 않거나 답이 없는 것. 이 문서는 정하지 않았다. 정해지면 D-번호로 기록하고 본문을 고친다.

| # | 질문 | 어긋난 곳 | 필요한 때 |
| --- | --- | --- | --- |
| OQ-1 | 1차 TBox 범위: `kg/kg_schema.yaml` 최소본을 1차에 두나, 최소 검사에 `evidence` 없음 = 0을 넣나 | 받은 01 §1.6 F5-02(게이트 4항목 [1차])·F5-21("1차는 YAML 최소본만", 제안) · 받은 02 §1(`kg/` 1차 최소) / 받은 08 §1·§3·G5(1차는 `kg/ids.py` 라벨 상수 + 최소 검사 3항목, `kg_schema.yaml`은 2차) · 받은 P05(YAML TBox는 2차) | P05 전 |
| OQ-2 | `kg/presence.json`의 `run_id`에 넣을 실행 ID | 받은 08 §10-1 예는 `collect-…` / 쓰는 주체는 적재이고 받은 07 §8-1은 적재가 쓰는 `run_id`를 적재 실행 ID로 둔다 | P05 전 |
| OQ-3 | `presence.json`을 읽는 방식 | 받은 03 §1 "`tbox.py`(빌드 때 복사)" · 받은 02 §1 / 받은 08 §10-1 "도구 Lambda·Runtime이 시작 때 읽어". 우선순위로는 03이지만 빌드 때 복사만 하면 적재 뒤 다시 배포할 때까지 지도가 옛 값이다 | Q10 전 |
| OQ-4 | kg-propose 모델: 검증에 Opus 5.5를 쓰나, 제안·검증 모델을 어느 설정 키에서 읽나 | 받은 08 §8(제안 Haiku 5.5 · 검증 Opus 5.5) / 받은 13 §8(Haiku 위주, Opus 채점은 골든셋 실행 때만). 받은 문서의 SSM 모델 키는 `query`·`router`·`evaluate`·`compose`·`grader`와 `reason`뿐이다 | Q10 전 |
| OQ-5 | 시간·상태 칸이 없는 행에 공통 WHERE를 어떻게 붙이나: `Agency`·`Topic`·`ExternalRef` 노드의 `valid_from`·`valid_to`·`doc_status` 값, `doc_status` 컬럼이 없는 간선 별칭의 조건 | 받은 08 §7 "모든 그래프·메타 SQL에 항상" / 받은 08 §2-1·§5는 세 노드의 구간·상태를 적지 않고 받은 03 §3.5 `kg.edge`에는 `doc_status`가 없다 | Q10 전 |
| OQ-6 | 검토에서 "틀림"인 간선을 지우나 닫나 | 받은 08 §8 "틀림은 삭제" / 받은 03 §4 `rqa_etl`에 DELETE 없음 · 받은 08 §10 "지우지 않고 닫는다" | Q10 전 |
| OQ-7 | `draft` 간선(`UNSURE`)을 탐색·지도·존재표 수에 넣나 | 받은 08 §8은 `draft = true`로 적재한다 / 받은 08 §7·§10-1과 받은 04 §9.2에 `draft`를 거르는 조건이 없다(`graph_neighbors`는 `draft` 칸을 돌려준다) | Q10 전 |

## 받은 설계와 다른 곳·보강

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 문서 구성 | "1차 절"·"2차 절"로 나눔 | 주제별 절 + `[1차]`·`[2차]`·`[3차]`와 작업 ID | 1차·2차는 만드는 순서이고 최종 상태는 2차(받은 13 §4) |
| `Agency` idRule 표기 | 받은 08 §1 `Agency:{source}` | `Agency:{code}` | 받은 03 §6이 정본이고 `04-data-model.md` 7절과 맞춤. 값은 같다 |
| 날짜 표기 | "2차(12/7 표본 결정)", `presence.json` 예의 날짜 | "Q10에서 표본으로 결정", 예 날짜는 기준일 | 받은 13 §1, `AGENTS.md` 4절 |
| 3차 표기 | "3차 (이름만)" | R09·R10 + 실험 X21·X29 | 받은 14 §1·§2 |
| PR 단위 | G1~G12가 PR 하나씩 | 작업 ID(P05·P06·Q08·Q10·Q13)에 묶음. 브랜치 `<종류>/<이름>`, PR은 `develop` 대상 | `docs/inputs/README.md` 2절, 받은 13 §5 |
| 승인 PR | "Git PR → 병합 = 승인 기록" | `develop` 대상 PR을 사람이 머지 | `CONTRIBUTING.md` |
| 실행 주체 | 나누지 않음 | 에이전트는 코드·단위 테스트·`cdk synth`까지. 적재·kg-propose 실행·표본 대조는 사람 | `AGENTS.md` 7절 |
| 모델 이름 | Haiku 5.5 · Opus 5.5 | 받은 값으로만 적고 정하지 않음(OQ-4). 모델 ID는 설정에서 읽음 | 받은 13 §8, 받은 P05 |
| 보강 제안(결정 필요) | `revision_chain` 결과 SELECT의 간선 조인에 `in_source` 조건이 없고, 한 노드에 `SUPERSEDES`가 둘(규칙 + Map B 짝)이면 행이 겹친다 | 바꾸지 않음. `graph_sql`로 옮길 때 조건과 테스트를 더하자는 의견 | 2차에 `source = llm` 간선이 생긴다 |
| 보강 제안(결정 필요) | `kg.judgement` PK가 (`subject`, `object`, `kind`)라 프롬프트·모델이 바뀌어도 같은 쌍을 다시 묻지 않는다 | 바꾸지 않음. 다시 묻는 조건을 두자는 의견 | 검증 프롬프트를 고친 뒤 다시 판정할 길이 없다 |
| 보강 제안(결정 필요) | 줄어듦 가드에 첫 적재·무효화 실행의 예외가 없다 | 바꾸지 않음. 예외 규칙을 두자는 의견 | KB 건수 게이트는 같은 이유로 2차가 됐다(받은 12 #6) |

보강 제안의 근거와 다른 보강안은 `10-graphrag-review.md`에 둔다.

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 표본에 같은 문서의 개정 전후 판 쌍이 있는지 | P05 | `config/s1_sample.csv`에서 찾는다. 없으면 `SUPERSEDES`가 0이라 직접 쓴 픽스처로만 검증하고 `HANDOFF.md`에 올린다 |
| `Clause` 노드 `props.title`의 원천 | P05 | 받은 07 §5-1은 조항 제목을 `section_path` 마지막 마디에 둔다. 빌더 테스트로 고정 |
| `HAS_VERSION`·`HAS_CLAUSE` 간선의 구간("새 쪽 끝점"은 `SUPERSEDES`에서만 분명하다) | P05 | 빌더 테스트로 고정 |
| `BatchExecuteStatement` 묶음 크기 200(추정) | P05 뒤 | 사람이 첫 적재에서 확인 |
| Glue Python Shell의 Python 버전(3.9 문법 전제) | P05 | Glue 문서 대조(판단 목록 C3) |
| `tools/graph/revision_chain.py`(받은 08 G4)와 `tools/graph/impl.py`(받은 09 §2)의 관계 | P06 | 폴더 정본 트리(`03-architecture.md` 3절)에 맞춰 정한다 |
| G4 픽스처 DB 테스트를 돌릴 곳(`rqa_test` 스키마는 Aurora에 있다) | P06 | `15-test-strategy.md`에서 정한다. 에이전트는 AWS를 부르지 않는다 |
| 시작값: `revision_chain` 깊이 20 · `hopLimit` 4 · `transitMaxDegree` 200 · 줄어듦 10% | Q10 | 적재된 판 수·이웃 수로 확인하고 바꾸면 작업 로그에 남긴다 |
| `Agency` 1홉 이웃이 200을 넘는지(경유 금지의 근거) | Q10 | 적재 뒤 차수 조회 |
| TBox 게이트가 막는 범위(문서 단위 또는 실행 전체)와 막힌 실행의 `result_code` | Q10 | 받은 08 §3은 "그 문서만", §10은 "적재 안 하고". `13-infra-security-ops.md`의 멈춤 장치와 맞춘다 |
| 줄어듦 가드의 비교 기준(직전 `presence.json`인지)과 첫 적재 처리 | Q10 | G9 테스트로 고정 |
| `cite_patterns.yaml` `target` 틀의 `{doc_key}`가 `doc_id`로 풀리는지 | Q10 | `clause_key` 둘째 마디 = `doc_id`(받은 12 #1)와 대조 |
| `REFERENCES`·`ABOUT` 포함 기준 수치 | Q10 | 표본 20건을 사람이 대조 |
| kg-propose 프롬프트 명세를 둘 폴더(받은 08은 `prompts/`) | Q10 | 폴더 정본 트리에 맞춰 정한다 |
| 도구 Lambda·Runtime의 `kg/presence.json` 읽기 권한 | Q13 | `13-infra-security-ops.md` IAM 표 |
| NetworkX가 필요한 알고리즘이 있는지 | Q13 | 생기면 도구 Lambda 의존성에 더한다 |

## 수용 기준

[1차]

- [ ] (P05) `tests/unit/test_kg_ids.py`가 3절의 예 ID를 글자 그대로 재현한다.
- [ ] (P05) 빌더 테스트(판 3개 픽스처: 추가·수정·삭제·같은 본문)가 통과하고 끊긴 간선·중복 ID가 0이다.
- [ ] (P05) 같은 매니페스트로 두 번 적재해도 노드·간선 수와 ID가 그대로다(가짜 Data API 어댑터).
- [ ] (P05) 과거판을 나중에 넣어도 `SUPERSEDES`가 판 날짜 순으로 다시 이어진다.
- [ ] (P05) 구간 겹침 0 · 현행 판 1개 불변식 테스트가 있다.
- [ ] (P05) 모든 노드 ID가 3절 규칙과 글자 하나까지 같다(2차 `kg_schema.yaml` idRule 테스트를 미리 통과할 꼴).
- [ ] (P05) `kg/presence.json`이 적재마다 다시 쓰이고 DB 행 수와 같다(단위 테스트는 빌더 수와 대조, DB 대조는 사람이 배포 뒤).
- [ ] (P06) 개정 전후 판이 있는 문서 1개 이상에서 `revision_chain`이 판 2개 이상을 날짜 순으로 돌려준다(S5). 0건이면 `not_confirmed = true`다.

[2차]

- [ ] (Q08) Glue 3종으로 나눈 결과가 `rqa-load`와 같다(지문 대조). Map B 짝 `SUPERSEDES`가 `how = llm` · `source = llm` · 0.75로 들어간다.
- [ ] (Q10) abox-load가 TBox 게이트(위반 0건)와 10% 줄어듦 가드를 통과해야 쓰고, 사라진 행은 지우지 않고 닫는다.
- [ ] (Q10) 그래프 지도에는 실제 행이 있는 라벨·간선과 실제 속성 이름만 나온다(`presence.json`).
- [ ] (Q10) 1차에 만든 노드·간선 ID가 `kg_schema.yaml` idRule로 다시 만든 ID와 모두 같다.
- [ ] (Q10) `REFERENCES`·`ABOUT` 표본 평가 수치와 포함 여부(`enabled`)가 작업 로그에 있다.
- [ ] (Q10) 어긋남 검사(구간 겹침 0, `valid_to < valid_from` 0)가 통과한다.
- [ ] (Q10) 모든 그래프 SQL에 공통 WHERE가 붙어 있고 매개변수만 쓴다(`kg/tests/`).
- [ ] (Q10) 모델 판정이 `kg.judgement`에 남고 같은 쌍을 다시 묻지 않는다.
- [ ] (Q13) 그래프 도구 5종이 정상 1회·0건 1회 응답을 내고 `depth = 3`은 거부된다.
- [ ] (Q16) 평가 보고서에 그래프 인용률·관계 사용률·탐색 토큰 비율이 나온다.

[3차]

- [ ] (R09) `EQUIVALENT_TO` 표본 20쌍 정밀도가 기록되고 `enabled`가 정해졌다.
- [ ] (R10) 일부러 넣은 잘못된 판을 무효화하면 사슬이 원래대로 돌아오고 정정 메일이 1통 간다.
