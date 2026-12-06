# 08 그래프

> 규정·판·조항을 Aurora `kg.node`·`kg.edge`에 규칙으로 잇는 지식 그래프의 모양·ID·적재·게이트·TBox·간선 만드는 절차를 정한다. 1차에 만든 행이 2차 TBox·도구에서 그대로 쓰이게 ID를 처음부터 고정한다.
> 위상: rqa 설계 기준선(D-018 · D-019) · 기준일 2026-12-04

| 정하는 것 | 정하지 않는 것(→ 문서) |
| --- | --- |
| 그래프 원칙 · 노드 6·간선 규칙 9행(만드는 법·확신·시점 방식·순서·`enabled` 기준) · 노드·간선 ID 규칙(`kg/ids.py`) · `kg.node`·`kg.edge`·`kg.judgement`에 채우는 칸과 `props` 키 · 간선의 `how`·`source`·`evidence` 값 · 1차 적재 8단계와 테이블별 upsert · `revision_chain` 확정 SQL · TBox YAML 4종의 닫힌 스키마와 `kg.lint` · `tbox.py`·`graph_sql.py` 함수와 공통 WHERE 모드 · 간선 만드는 절차와 승인 경계 · 유효 구간 6종·어긋남·구조 검사 · abox-load 게이트 · `kg/presence.json` 형식 · 구현 조각 KG-01~KG-12와 Q10 Unit | `kg` DDL 전문·GRANT·값 목록(→ `04-data-model.md`, 받은 03 §3.5·§4) · 도구 입출력 스키마·봉투(→ `05-contracts.md`) · 도구 핸들러·라우터·Gateway·Cedar(→ `09-retrieval-agent.md`) · 유효 구간 계산 절차·Glue·SF 배치·Map B·무효화(→ `07-parse-ingest-kb.md`) · 보강안의 근거와 상태(→ `10-graphrag-review.md`) · 그래프 사용 지표(→ `12-eval.md`) · CDK·IAM(→ `13-infra-security-ops.md`) · 작업 단위(→ `14-delivery-plan.md`) · 테스트 층(→ `15-test-strategy.md`) · 실험(→ `17-experiments.md`) |

근거: 받은 08 §0~§10·구현 순서·수용 기준·3차 · 받은 03 §1·§3.3·§3.5·§3.6·§4·§6·§7 · 받은 07 §5-1·§8·§9·§10·§16·§17·§18 · 받은 09 §2-3·§3-2·§9·§11·§12·§16 · 받은 04 §9 · 받은 12 #1·#3·#6·#13·#19 · 받은 13 §1·§4·§8 · 받은 14 §1(R09·R10)·§2(X21·X29)·§3 · 받은 01 §1.6·§2 · 받은 02 §1·§3·§4.7·§4.8 · 받은 05 §3.5·§5.1 · 받은 11 §8·§9·§10·§15 · 받은 P05 · 받은 P10(Q08·Q10·Q13) · `config/targets_public.csv` · D-015·D-018·D-019 · D-030·D-043~D-048·D-050·D-055·D-076~D-081·D-092·D-099·D-100·D-102·D-103

표기: "받은 문서 기준 확인"은 받은 문서가 `(확인)`이라 적었다는 뜻이고 이 세션에서 다시 확인하지 않았다. `받은 결정 그래프-R1` 같은 번호는 받은 묶음이 근거로 삼은 원문의 결정 번호다. 숫자 기준은 시작값이고 `config/thresholds.yaml` 키(`kg.*`)를 붙였다. 그래프 탐색 상한(`hopLimit`·`revisionMaxDepth` 등)만 `kg/kg_schema.yaml`의 `defaults`에 두고 1차는 `tools/graph/impl.py` 상수다(D-102). 작업 ID의 정본은 `14-delivery-plan.md`다.

## 0. 한눈에

```text
[1차] P05  Regulation ─HAS_VERSION→ RegulationVersion ─HAS_CLAUSE→ Clause
           Clause ─SUPERSEDES→ Clause(옛, 같은 clause_key)
           kg/ids.py · glue/abox_load.py 8단계(문서 단위 재계산 + 닫기) · kg/presence.json(행 수)
      P06  도구 1개 revision_chain(재귀 CTE, tools/graph/impl.py)
[2차] Q08  Map B 짝 SUPERSEDES(유사도 짝 · LLM 짝) · 위치형 키 유사도 검사 · Glue 분리(abox-load · curated-build)
      Q10  U1 kg/*.yaml TBox 4종 · kg.lint · tbox.py 지도 · graph_sql.py · Agency · ISSUED_BY · REPLACES · 판 → 판 SUPERSEDES
              · abox-load 게이트 전부 · window_state 6종
           U2 ExternalRef · REFERENCES        U3 Topic · ABOUT(kg-propose 잡, 표본 문서만)
      Q13  그래프 도구 5종(Lambda rqa-tools-graph, Q10의 U1에만 의존)
[3차] R09  EQUIVALENT_TO        R10  실행별 되돌리기 · 정정 알림
```

- 최종 상태는 2차 끝이다: 노드 6종 · 간선 규칙 8행(라벨 7개 — `SUPERSEDES`가 조항 쌍·판 쌍 둘). 9번째 행 `EQUIVALENT_TO`는 [3차] R09.
- GraphRAG는 직접 구현한다. 모델은 ID도 SQL도 만들지 않고, 규칙이 못 정한 것만 닫힌 목록에서 고른다(1절).
- 테이블·ID는 1차부터 2차 모양 그대로이고 2차는 행만 더한다(계약은 덧붙이기만). `REFERENCES`·`ABOUT`은 표본 평가를 넘어야 `enabled`다(13.2절).
- 1차부터 문서 단위로 다시 계산하고 목록에 없는 행을 닫는다(D-044). `revision_chain`은 1차부터 닫힌 간선·`draft` 간선·끝점 상태를 본다(D-081).
- 정해진 것은 15절 "결정 반영"이고 남은 사람 결정은 없다.

## 1. 원칙

받은 08 §0·§2·§5·§7·§8·§10 · 받은 03 §4. 받은 결정 그래프-R1은 받은 문서 기준 확인.

| 원칙 | 내용 | 근거 |
| --- | --- | --- |
| 직접 구현 | Aurora `kg.node`·`kg.edge` + SQL. Neptune·KB GraphRAG·OWL 안 씀 | 받은 결정 그래프-R1 |
| 모델은 ID·SQL을 만들지 않음 | 노드·간선 ID는 idRule(`kg/ids.py`, 2차 `tbox.id_for`)로만 만든다. SQL은 코드가 만든 매개변수 SQL만(1차 `tools/graph/impl.py` 안 고정 문자열, 2차 `kg/graph_sql.py`) | 받은 결정 그래프-R1·R7 |
| 규칙 우선 | 정규식·같은 키·레지스트리로 확정되는 것은 규칙. 모델은 규칙이 못 정한 것만, 닫힌 목록(`topics.yaml` 주제)에서 고르기만. 자유 생성 금지 | 받은 결정 그래프-R6 |
| 0건과 "없다" 구분 | 0건은 `NOT_CONFIRMED`("이번 그래프 조회로는 확인되지 않음"). 도구 반환은 `not_confirmed = true` | 받은 08 §7 |
| 공통 WHERE | 모든 그래프·메타 SQL의 노드 별칭에 `common_where(alias, as_of, mode)`를 붙인다. `in_source`는 모든 모드에 있고 LLM 인자로 끄지 못한다. 모드는 8.2절 | 받은 결정 검색-R6 · D-080 |
| 1차 = 2차 모양 | 1차도 2차 DDL 그대로 만들고(칸을 나중에 더하지 않게) ID 규칙도 같다 | 받은 08 §2 |
| 지우지 않음 | 원천에서 사라진 행과 검토에서 "틀림"인 간선은 `in_source = false`로 닫는다. `rqa_etl`에 DELETE가 없다 | 받은 결정 그래프-R7 · D-044 · D-078 |
| 본문은 노드 밖 | 조항 `text`는 `meta.clause`에 둔다. 노드에는 `text_sha`만 | 받은 08 §2-1 |
| 지도에는 있는 것만 | 그래프 지도·도구에는 `presence.json` 행 수 > 0 이고 `enabled`인 라벨·간선, 실제 속성 이름만. `draft` 간선은 세지 않는다 | 받은 결정 그래프-R7 · D-081 |
| 짧은 탐색은 SQL | 4단계 이하는 SQL. NetworkX는 넣지 않는다(`10-graphrag-review.md` 6.1절 조건이 걸릴 때 도구 Lambda에 더한다) | 받은 08 §7 |
| 쓰지 않는 간선 | `SAME_TOPIC`(`ABOUT`으로 같은 주제를 거쳐 연결한다) | 받은 08 §5 |

## 2. 그래프 모양

받은 08 §1·§5(받은 결정 그래프-R4) · 받은 03 §3.5·§6·§7 · 받은 14 §1. 2차 끝 상태를 기준으로 적고 순서를 칸으로 둔다.

### 2.1 노드 6종

| 노드 | 뜻 | ID 규칙(idRule) | 예 | 쓰임(`use`) | 구간·상태 | 순서 |
| --- | --- | --- | --- | --- | --- | --- |
| `Agency` | 발행 기관 | `Agency:{code}` — `{code}`는 `sources.yaml` 문서 행의 `issuer`(없으면 `source`) | `Agency:MFDS` | anchor만 | 시점 없음 | [2차] Q10 U1 |
| `Regulation` | 규정 문서 | `Regulation:{doc_id}` | `Regulation:MFDS-GMP-REG` | anchor · terminal | 첫 판 `valid_from` ~ `99991231`(폐지면 폐지일) | [1차] P05 |
| `RegulationVersion` | 규정의 한 판 | `RegulationVersion:{doc_id}@{version_id}` | `RegulationVersion:21CFR211@2026-03-01` | terminal | 판 구간(10절) | [1차] P05 |
| `Clause` | 조항 하나의 한 판 | `Clause:{clause_ver_id}` = `Clause:{clause_key}@{version_id}` | `Clause:FDA/21CFR211/211.100(a)@2026-03-01` | anchor · transit · terminal | 조항 구간(10절) | [1차] P05 |
| `Topic` | 주제(`topics.yaml` 항목) | `Topic:{slug}` — `topics.yaml`의 `id` | `Topic:contamination_control` | anchor · terminal(transit은 X41 뒤) | 시점 없음 | [2차] Q10 U3 |
| `ExternalRef` | 해석하지 못한 인용 | `ExternalRef:{sha256(정규화 인용)[:16]}` | — | terminal | 시점 없음 | [2차] Q10 U2 |

- 시점 없는 노드(`Agency`·`Topic`·`ExternalRef`)는 `valid_from = VALID_FROM_TIMELESS = 0` · `valid_to = 99991231` · `doc_status = 'final'`을 채운다(D-080, 상수 이름 D-102). NULL로 두면 공통 WHERE에서 걸러진다.
- `Agency`는 `issuer`로 만든다. `source`는 수집 경로라서(`config/targets_public.csv`의 `source = LAW` 40행 중 27행이 행정규칙) 그대로 쓰면 식약처 고시가 `Agency:LAW`에 붙는다. `Agency:LAW`는 만들지 않는다(D-030). `issuer` 코드가 `reg_vocab.yaml`의 `agency` 항목에 없으면 `ISSUED_BY`를 만들지 않고 대기열(`kg/staging/vocab_queue.jsonl`)로 보낸다.
- `Topic`에 `anchor`를 더했다. "주제 X의 조항"은 `Topic`에서 시작한다. `Topic`은 X41 전까지 탐색의 출발(`anchor`)·도착(`terminal`)으로만 쓰고, 지나가기(`transit`)는 X41 결과로 정한다(D-103, `17-experiments.md`).

### 2.2 간선 규칙 9행

| # | 간선 | 출발 → 도착 | 만드는 법 | 확신 | `asOf` | 순서 | `enabled` 기준 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `HAS_VERSION` | Regulation → RegulationVersion | 규칙(레지스트리 판 목록) | 0.95 | `dst` | [1차] P05 | 필수 |
| 2 | `HAS_CLAUSE` | RegulationVersion → Clause | 규칙(`clauses.json`) | 0.95 | `dst` | [1차] P05 | 필수 |
| 3 | `SUPERSEDES` | Clause(새) → Clause(옛) | 규칙(같은 `clause_key`) + Map B 짝(번호가 바뀐 조항) | 규칙 0.95(위치형 키는 4.4절) · 짝 0.75 | `none` | [1차] P05(규칙) · [2차] Q08(짝) | 필수 |
| 4 | `SUPERSEDES` | RegulationVersion → RegulationVersion | 규칙(판 순서), `props.conflict` | 0.95 | `none` | [2차] Q10 U1 | 필수 |
| 5 | `REPLACES` | Regulation(새) → Regulation(옛) | 규칙(`sources.yaml`의 `replaces`, 법령 API 폐지 필드) | 0.95 | `none` | [2차] Q10 U1 | 필수 |
| 6 | `ISSUED_BY` | Regulation → Agency | 규칙(`sources.yaml`의 `issuer`) | 0.95 | `src` | [2차] Q10 U1 | 필수 |
| 7 | `REFERENCES` | Clause → Clause 또는 ExternalRef | `cite_patterns.yaml` 정규식. 해석 실패는 ExternalRef | 패턴 값 0.7~0.95 | `src` | [2차] Q10 U2 | 표본 정밀도 0.9(13.2절) |
| 8 | `ABOUT` | Clause → Topic | LLM 제안 → 다른 모델 검증(9절). Q10은 표본 문서만(D-103) | CORRECT 0.8 · UNSURE 0.5(`draft`) | `src` | [2차] Q10 U3 | 표본 정밀도 0.8(13.2절) |
| 9 | `EQUIVALENT_TO` | Regulation → Regulation | 규칙·사람 | 0.75 | `both` | [3차] R09 | 표본 20쌍 정밀도 0.75 |

- 9행이고 라벨은 8개다(`SUPERSEDES`가 두 행). 받은 03 §7의 "1차 3종 + 나머지 6종"과 같다. `SUPERSEDES`는 출발·도착 라벨이 같아야 한다(`sameLabel: true`).
- `asOf`는 `as_of` 구간을 어느 끝점에 거는지다(D-080). `both` 양 끝 · `src` 출발만 · `dst` 도착만 · `none` 어느 쪽에도 걸지 않음(시작 노드만 도구가 따로 확인). 걸지 않는 끝점에도 `doc_status`·`in_source`는 붙는다(8.2절).
  - `HAS_CLAUSE`가 `dst`인 이유: 조항 단위 구간(10.2절) 때문에 옛 판의 조항이 판보다 오래 유효할 수 있다. 양 끝에 걸면 그 조항이 판 경로에서 사라진다.
  - `SUPERSEDES`·`REPLACES`가 `none`인 이유: 구간이 겹치지 않는 두 끝점을 잇는다. 구간을 걸면 항상 0건이다.
- 기준 숫자는 시작값이다(`kg.gate.references_precision` · `kg.gate.about_precision` · `kg.gate.equivalent_precision`). 못 미치면 `enabled: false`로 두고 지도·도구에서 숨긴다.
- 받은 01 §2 단계 S5의 "필수 간선 5종"은 라벨 기준 `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`·`REPLACES`·`ISSUED_BY`다.

```mermaid
flowchart LR
  RG["Regulation"] -->|"HAS_VERSION 1차"| RV["RegulationVersion"]
  RV -->|"HAS_CLAUSE 1차"| CL["Clause"]
  CL -->|"SUPERSEDES 1차 규칙 · 2차 짝"| CL
  RV -->|"SUPERSEDES 2차"| RV
  RG -->|"REPLACES 2차"| RG
  RG -->|"ISSUED_BY 2차"| AG["Agency"]
  CL -->|"REFERENCES 2차"| CL
  CL -->|"REFERENCES 2차 (해석 실패)"| EX["ExternalRef"]
  CL -->|"ABOUT 2차"| TP["Topic"]
  RG -.->|"EQUIVALENT_TO 3차"| RG
```

```text
Regulation        ─HAS_VERSION [1차]→              RegulationVersion
RegulationVersion ─HAS_CLAUSE [1차]→               Clause
Clause            ─SUPERSEDES [1차 규칙 · 2차 짝]→ Clause(옛 판)
RegulationVersion ─SUPERSEDES [2차]→               RegulationVersion(옛 판)
Regulation        ─REPLACES [2차]→                 Regulation(옛 문서)
Regulation        ─ISSUED_BY [2차]→                Agency
Clause            ─REFERENCES [2차]→               Clause 또는 ExternalRef(해석 실패)
Clause            ─ABOUT [2차]→                    Topic
Regulation        ─EQUIVALENT_TO [3차]→            Regulation
```

## 3. ID 규칙

받은 08 §1 · 받은 03 §6 · 받은 02 §3·§4.8. 노드 idRule은 2.1절 표다. 정본 표는 `04-data-model.md` 7절이고 글자까지 같다. 1차부터 2차와 같다.

```text
간선 ID = E:{sha256(label + "|" + src + "|" + dst + "|" + source)[:32]}    바뀌지 않는 컬럼만(받은 결정 그래프-R7). 예 E:3fa1…
```

| 항목 | 규칙 |
| --- | --- |
| 해시 입력 | ID 재료는 NFC로 맞춘 뒤 UTF-8 바이트로 해시한다. 소문자 hex |
| `source`(간선 컬럼) | 해시에 들어가므로 4.3절 표의 값만 쓰고 1차·2차에 바꾸지 않는다. 승인·반려 때도 `source`와 ID는 그대로다(D-078) |
| `ExternalRef` 정규화 | NFKC → 소문자 → 연속 공백을 한 칸으로 → 양끝 공백·구두점 제거. 문서 안 상대 인용(예 "제5조", `scope: same_doc` 패턴)은 앞에 `{src_doc_id}` + `"\|"`를 붙인다(안 붙이면 서로 다른 문서의 "제5조"가 한 노드가 된다) |
| `Topic` slug | `^[a-z][a-z0-9_]{1,39}$` |
| `Agency` code | `source`와 같은 문법(대문자 코드, `04-data-model.md` 7절) |
| `doc_id`·`clause_key`·`version_id` | `04-data-model.md` 7절 그대로. 정규식 정본은 `rqa_common.ids`이고 `kg/ids.py`가 import한다 |

- 코드 [1차] P05: `kg/ids.py` — 순수 함수 `regulation_id(doc_id)` · `version_id_node(doc_id, version_id)` · `clause_node_id(clause_ver_id)` · `edge_id(label, src, dst, source)` + 라벨·`how`·`source` 상수. [2차] Q10에 `agency_id(code)` · `topic_id(slug)` · `external_ref_id(citation, src_doc_id=None)`를 더하고, `kg_schema.yaml`의 idRule과 결과가 같은지 단위 테스트로 묶는다(코드를 다시 쓰지 않는다).
- 그래프 ID 함수의 정본은 `kg/ids.py`다. 라벨·간선 이름도 여기서만 읽고 코드에 흩어 두지 않는다(받은 P05). `kg/`는 Glue에서도 돌므로 Python 3.9 문법으로 쓴다.

## 4. 테이블과 채우는 칸

받은 08 §2 · 받은 03 §3.5 · 받은 12 #3. DDL 전문은 받은 03 §3.5, DB 사용자는 `04-data-model.md` 5절(쓰기 `rqa_etl`, 읽기 `rqa_readonly`·`rqa_app`).

### 4.1 테이블 3개

| 테이블 | 컬럼 | [1차] P05에 채우는 값 |
| --- | --- | --- |
| `kg.node` | `id`(PK) · `label` · `props`(jsonb) · `valid_from` · `valid_to`(int, YYYYMMDD) · `doc_status` · `in_source` · `first_seen_at` · `last_seen_at` · `run_id` | 전부 |
| `kg.edge` | `id`(PK) · `label` · `src` · `dst` · `props`(jsonb) · `how` · `source` · `confidence` · `evidence` · `draft` · `l3_status` · `valid_from` · `valid_to` · `in_source` · `first_seen_at` · `last_seen_at` · `run_id` | 전부. `draft = false` · `l3_status = null` |
| `kg.judgement` | `subject` · `object` · `kind` · `verdict` · `model` · `prompt_version` · `run_id` · `ts`. PK (`subject`, `object`, `kind`) | 테이블만 만든다. 채움은 [2차] Q10(`ABOUT`). Q01 사유 요약은 레지스트리·CSV에만 쓴다(D-102) |

- 인덱스: `node_label_idx`(label) · `edge_src_label`(src, label) · `edge_dst_label`(dst, label) · `node_props_gin`(GIN `props`). `props` 조회는 포함 연산(`props @> :json`) 꼴로만 쓴다(`->>` 등호는 GIN을 타지 못한다(추정)).
- 닫힌 값: `how` = `rule`·`llm`·`human` / `source` = `registry`·`clauses`·`cite_patterns`·`llm`·`human` / `l3_status` = `auto_verified`·`human_verified`·`human_rejected`(뒤 둘은 D-078의 덧붙임) / `verdict` = `CORRECT`·`WRONG`·`UNSURE`.
- `kg.judgement` 표기(D-077): `subject = "{clause_key}#{text_sha}"`(본문 단위) · `object = "Topic:{slug}"` · `kind = "ABOUT"`.

### 4.2 노드 `props`

| `label` | `props` 키 | `doc_status` | 순서 |
| --- | --- | --- | --- |
| `Regulation` | `doc_id` · `source` · `issuer` · `title` · `kind` · `doc_type` · `lang` · `source_keys[]` + 폐지·대체 안내용 `lifecycle`(`active`·`withdrawn`) · `ended_at` · `replaced_by`(D-045) | `final`(폐지 문서도. 폐지는 `props.lifecycle = withdrawn`과 `valid_to` = 폐지일로 나타낸다, D-099) | [1차] P05 |
| `RegulationVersion` | `doc_id` · `version_id` · `version_label` · `version_basis` · `valid_from_basis` · `published_at` · `effective_at` · `file_sha` · `parsed_prefix` · `window_state` | 판 `doc_status`(폐지 문서의 판도 `final`, D-099) | [1차] P05 |
| `Clause` | `clause_key` · `clause_ver_id` · `doc_id` · `version_id` · `number` · `title` · `section_path[]` · `text_sha` · `file_sha` · `effective_override` · `is_deleted` · `window_state` | 판 `doc_status`(폐지 문서의 조항도 `final`, D-099) | [1차] P05 |
| `Agency` | `code` · `name` | `final` | [2차] Q10 U1 |
| `Topic` | `slug` · `pref_ko` · `pref_en` · `broader` | `final` | [2차] Q10 U3 |
| `ExternalRef` | `citation`(정규화 값) · `first_cited_text`(200자 안) · `dst_clause_key`(후보가 있으면) | `final` | [2차] Q10 U2 |

- `source_keys[]`: 같은 규정이 다른 `site_code`로 두 번 들어오면 노드 하나 + 코드 모음(받은 결정 그래프-R4). 과거 판도 `doc_status = final`로 두고 구간으로만 가른다(받은 12 #3). 폐지 문서의 판·조항도 같다(D-099).
- `Clause.title` = `section_path` 마지막 마디의 제목 부분(없으면 null).
- `doc_status` 값을 정하는 곳은 `rqa_common`의 함수 하나이고 그래프 빌더는 그 함수가 준 값을 옮기기만 한다(D-045). 폐지 문서의 판·조항은 `final`로 두고 `valid_to` = 폐지일로 구간만 닫는다. `withdrawn`은 레지스트리 DOC·LATEST와 Regulation `props.lifecycle`에만 쓴다(D-099, 10.1절).

### 4.3 간선의 `how`·`source`·`evidence`·`props`

`source`는 ID 해시에 들어간다. 이 표가 닫힌 목록이다.

| 간선 | `how` | `source` | `confidence` | `evidence` | `props` | 순서 |
| --- | --- | --- | --- | --- | --- | --- |
| `HAS_VERSION` | `rule` | `registry` | 0.95 | `"registry:VER"` | `{doc_id}` | P05 |
| `HAS_CLAUSE` | `rule` | `clauses` | 0.95 | `"clauses.json"` | `{doc_id, order}` | P05 |
| `SUPERSEDES` 조항, 같은 키 | `rule` | `clauses` | 0.95, Q08부터 위치형 키는 0.6일 수 있음(4.4절) | `"rule:same_clause_key"` | `{doc_id, from_ver, to_ver, same_text, skipped, key_stability}` + Q08 `sim` | P05 · Q08(`sim`) |
| `SUPERSEDES` 조항, 유사도 짝 | `rule` | `clauses` | 0.75(시작값 `kg.pair_conf`) | `"rule:similarity"` | 위 + `sim` | Q08 |
| `SUPERSEDES` 조항, LLM 짝 | `llm` | `llm` | 0.75 | `"clause_change:llm"` | 위와 같음 | Q08 |
| `SUPERSEDES` 판 | `rule` | `registry` | 0.95 | `"rule:version_order"` | `{doc_id, from_ver, to_ver, conflict}` | Q10 U1 |
| `REPLACES` | `rule` | `registry` | 0.95 | `"sources.yaml:replaces"` 또는 `"law_api:abolished"` | `{doc_id}` | Q10 U1 |
| `ISSUED_BY` | `rule` | `registry` | 0.95 | `"sources.yaml:issuer"` | `{doc_id}` | Q10 U1 |
| `REFERENCES` | `rule` | `cite_patterns` | 패턴의 `confidence` | `"cite_patterns:{pattern_id}"` | `{doc_id, dst_clause_key, dst_doc_id, cited_text}` | Q10 U2 |
| `ABOUT` | `llm` | `llm` | 0.8 · 0.5 | `"judgement:{run_id}"` 또는 `"carry:{앞 clause_ver_id}"` | `{doc_id}` | Q10 U3 |
| `EQUIVALENT_TO` | `rule` 또는 `human` | `registry` 또는 `human` | 0.75 | 규칙 이름 또는 검토 항목 ID | `{doc_id}` | R09 |

- `props.doc_id`는 출발 쪽 문서다. 문서 단위 대조·닫기(5절)의 범위로 쓴다. 노드 ID 접두로 범위를 잡지 않는다(`21CFR21`과 `21CFR211`이 섞인다).
- `from_ver`는 옛 판, `to_ver`는 새 판의 `version_id`다. `cited_text`는 200자 안.
- 간선 `valid_from`·`valid_to`: `SUPERSEDES`는 새 쪽 끝점의 구간, 나머지는 도착 노드의 구간(시점 없는 도착이면 출발 노드의 구간).

### 4.4 조항 `SUPERSEDES` 규칙 [1차] P05

| 항목 | 규칙 |
| --- | --- |
| 판 순서 | 들어온 순서가 아니라 판 순서 `(order_from, version_id)` 오름차순(10.1절). 과거판을 나중에 넣어도 사슬이 맞는다(받은 결정 수집-R6) |
| 짝 | 새 판 조항 → 같은 `clause_key`가 있는 **가장 가까운 앞 `final` 판**의 조항. 바로 앞 판에 그 키가 없으면(삭제 뒤 부활, 파싱 누락) 더 앞 판으로 가고 건너뛴 판 수를 `props.skipped`에 적는다(바로 앞이면 0) |
| `same_text` | `새.text_sha == 옛.text_sha`. 1차에는 `meta.clause_change`가 없어 `revision_chain`이 이 값으로 `modified`·`unchanged`를 계산한다 |
| 위치형 키(D-048 · D-103) | `config/clause_rules.yaml`의 method마다 `key_stability`를 둔다: `law_kr`·`law_cfr` = `stable`, `numbered`·`h.`·`whole` = `positional`. [1차] P05는 `props.key_stability`에 적기만 하고 확신은 0.95 그대로다. [2차] Q08에서 `positional` 키의 짝은 본문 유사도(NFKC · 공백 제거 뒤 글자 3-gram Jaccard, 코드 계산)를 `props.sim`에 적고, 0.3 미만(시작값 `kg.pair_sim_min`)이면 `confidence = 0.6`으로 낮춘다. `evidence`는 그대로다 |
| 노드당 1개 | 한 조항 노드에서 나가는 `in_source`·`draft` 아님 `SUPERSEDES`는 1개 이하다. 규칙 짝과 Map B 짝이 겹치면 규칙 짝을 남기고 다른 쪽을 닫는다(적재가 보장, `eval/invariants.py`가 확인) |
| 전제 | 표본에 같은 문서의 개정 전후 판 쌍이 있어야 `SUPERSEDES`가 생긴다(받은 문서 기준 확인) |

- 답에서 `confidence` 0.8 미만(시작값 `kg.possible_below`) 간선은 "가능성"으로만 쓴다. 낮춘 0.6(Q08부터)과 짝 0.75가 여기에 걸린다.
- [2차] Q08 구현(D-127 · D-128): Map B 짝 간선은 규칙 짝이 없는 새 조항에만 만들고, 이번 실행이 비교하지 않은 판 쌍의 짝은 저장된 `meta.clause_change` 행(`from_key`)에서 다시 만든다. 빌더는 `glue/abox_load.py` `build_graph(…, links, sim_min, pair_conf)`.
- [2차] Q08 Map B는 번호 짝을 유사도가 문턱을 넘을 때만 받고 나머지는 유사도 정렬로 보낸다. 판 → 판 `SUPERSEDES`는 Q10 U1이고, 한쪽 판의 `window_state`가 `conflict`면 `props.conflict = true`로 만든다.

## 5. 적재 절차 1차

받은 08 §3 · 받은 07 §9 · 받은 P05 · D-044 · D-046. [1차] P05. Glue Python Shell `rqa-load`(진입점 `glue/load.py`)의 5번째 단계가 `glue/abox_load.py`의 함수를 부른다.

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 대상 | 이번 실행에 판이 들어온 문서. `kind = regulation`만. 문서마다 **그 문서의 적재 대상 판 전체**(새 판 + 기존 판, `final`·`draft`. 폐지 문서의 판도 `final`, D-099)로 다시 계산한다. `SUPERSEDES` 짝과 구간은 `final` 판끼리만 본다(4.4절·10.1절) |
| 2 | 노드 만들기 | 레지스트리 판 목록 + 각 판 `clauses.json` → 노드 행 목록(메모리) |
| 3 | 간선 만들기 | 4.3절·4.4절 규칙 → 간선 행 목록 |
| 4 | 최소 검사 4항목 | 끊긴 간선(끝점 노드 없음) 0 · 같은 ID 중복 0 · enum 밖 값 0(라벨·`how`·`source`·`doc_status`·`window_state`가 `kg/ids.py` 상수 목록 안) · `evidence` 빈 값 0. 어긋나면 그 문서만 적재 보류 + 검토 `tbox_violation`(D-046) |
| 5 | upsert | 아래 테이블별 SET. Data API `BatchExecuteStatement` 묶음 크기 시작값 200(`kg.batch_size`) |
| 6 | 대조 | 문서·라벨별로 `run_id = 이번 실행`인 행 수가 2·3단계 목록 수와 같은지. 다르면 실패(로그)하고 7단계로 가지 않는다 |
| 7 | 닫기 | 그 문서(`props @> {"doc_id": …}`)의 이 빌더가 만드는 라벨 행 중 `in_source`이고 `run_id`가 이번 실행이 아닌 행 = 목록에 없는 행 → `in_source = false` + `props.closed_run_id`(UPDATE만). `valid_to`는 건드리지 않는다 |
| 8 | 존재표 | 라벨·간선별 전체 행 수를 S3 `kg/presence.json`에. 1차는 `nodes`·`edges`만(11.2절) |

테이블별 upsert(`ON CONFLICT (id) DO UPDATE SET …`):

| 테이블 | 충돌 때 고치는 칸 | 고치지 않는 칸 |
| --- | --- | --- |
| `kg.node` | `props` · `valid_from` · `valid_to` · `doc_status` · `in_source = true` · `last_seen_at = now()` · `run_id` | `id` · `label` · `first_seen_at` |
| `kg.edge` | `props` · `how` · `confidence` · `evidence` · `valid_from` · `valid_to` · `last_seen_at = now()` · `run_id` · `in_source`(= `l3_status`가 `human_rejected`면 `false` 그대로, 아니면 `true`) · Q10부터 `draft`·`l3_status`(저장된 `l3_status`가 `human_`으로 시작하면 둘 다 그대로, 9절 5단계 · D-153 ①) | `id` · `label` · `src` · `dst` · `source` · `first_seen_at` |

- 닫기 가드(D-044): 한 문서에서 닫히는 행이 그 문서의 현행 `in_source` 행의 50%를 넘으면(시작값 `kg.close_ratio_max`) 닫지 않고 검토 `rules_mismatch`를 만든다. 같은 차집합을 `meta.clause`(`doc_status = 'invalid'`)와 curated 파일(삭제)에 적용하는 절차는 `07-parse-ingest-kb.md`다.
- 닫힌 행이 다시 목록에 나타나면 upsert가 `in_source = true`로 되돌린다(사람이 반려한 간선만 예외).
- DB는 Data API만, 시크릿 `rqa/aurora-etl`(`kg`·`meta` 쓰기), 역할 `rqa-glue`. 노드·간선·닫은 수는 `staging/load/run_id={ingest_run_id}/summary.json`의 `n_nodes`·`n_edges`·`n_closed`에 남긴다.
- 모든 쓰기는 규칙 ID + upsert라 같은 매니페스트로 두 번 돌려도 수와 ID가 같다. 2·3단계 빌더는 순수 함수로 두고 단위 테스트한다. Data API는 가짜 어댑터(받은 P05), SQL 실행은 `pg` 마커 테스트(13.3절).

## 6. revision_chain SQL

받은 08 §4 · 받은 09 §2-3·§3-2 · 받은 04 §9.1 · 받은 03 §3.3·§4 · 받은 12 #13 · D-081 · D-092(GR-11). [1차] P06. 진입 함수와 1차 SQL은 `tools/graph/impl.py`에 두고, [2차] Q10(KG-06)에 SQL 문자열만 `kg/graph_sql.py`의 `revision_chain_sql`로 옮긴다. 도구 입출력은 `05-contracts.md` 8.2절.

```sql
-- :clause_key text · :as_of int(YYYYMMDD) · :strict bool(as_of를 요청이 지정했으면 true) · :max_depth int
WITH RECURSIVE start AS (
  SELECT 'Clause:' || mc.clause_ver_id AS id
  FROM meta.clause mc
  WHERE mc.clause_key = :clause_key
    AND mc.doc_status = 'final'
    AND mc.valid_from <= :as_of
    AND (mc.window_state IN ('closed', 'open')
         OR (NOT :strict AND mc.window_state = 'open_no_start'))
  ORDER BY (mc.valid_to > :as_of) DESC,
           CASE WHEN mc.valid_from = 10000101
                THEN replace(left(mc.version_id, 10), '-', '')::int
                ELSE mc.valid_from END DESC,
           mc.version_id DESC
  LIMIT 1
),
chain(id, depth, path) AS (
  SELECT s.id, 0, ARRAY[s.id] FROM start s
  UNION ALL
  SELECT e.dst, c.depth + 1, c.path || e.dst
  FROM chain c
  JOIN kg.edge e ON e.src = c.id AND e.label = 'SUPERSEDES' AND e.in_source AND NOT e.draft
  JOIN kg.node d ON d.id = e.dst AND d.label = 'Clause' AND d.doc_status = 'final' AND d.in_source
  WHERE c.depth < :max_depth AND e.dst <> ALL (c.path)
)
SELECT n.props->>'clause_ver_id' AS clause_ver_id,
       n.props->>'version_id'    AS version_id,
       n.valid_from, n.valid_to, n.doc_status,
       n.props->>'text_sha'      AS text_sha,
       n.props->>'window_state'  AS window_state,
       mc.version_label, mc.published_at,
       e.props->>'same_text'     AS same_text,
       e.confidence              AS edge_confidence,
       e.how AS pair_how, e.evidence AS pair_evidence,
       e.props->>'skipped'       AS skipped,
       c.depth
FROM chain c
JOIN kg.node n ON n.id = c.id AND n.doc_status = 'final' AND n.in_source
JOIN meta.clause mc ON mc.clause_ver_id = n.props->>'clause_ver_id'
LEFT JOIN kg.edge e ON e.src = c.id AND e.label = 'SUPERSEDES' AND e.in_source AND NOT e.draft
ORDER BY c.depth DESC;
```

| 부분 | 규칙 |
| --- | --- |
| 파라미터 | Data API 이름 파라미터만. 문자열 이어 붙이기 없음. `as_of`(`YYYY-MM-DD`, 없으면 오늘 KST)는 코드가 정수로 바꾼다. `:max_depth`는 `revisionMaxDepth` 20(1차는 `tools/graph/impl.py` 상수, Q10부터 `kg_schema.yaml`의 `defaults`에서 읽고 `thresholds.yaml` `tools.revision_max_depth`는 지웠다, D-153 ③) |
| 시작점 | `meta.clause`의 `clause_key_idx`(`clause_key`, `valid_from`)로 찾는다(`kg.node`의 `props->>` 등호는 인덱스를 못 탄다). `as_of`에 유효한 조항이 먼저, 없으면 가장 가까운 앞 판. `as_of`를 요청이 지정했으면 `window_state`가 `closed`·`open`인 것만, 기본값(오늘)이면 `open_no_start`도 받는다. 센티널 `valid_from`(`10000101`, D-043)은 정렬에서 `version_id` 날짜로 바꾼다 |
| 따라가기 | `SUPERSEDES`를 옛 쪽(`dst`)으로 한 칸씩. 간선은 `in_source`이고 `draft`가 아닌 것, 끝점 노드는 `final`이고 `in_source`인 것만 지난다(무효·닫힌 판에서 사슬이 멈춘다). 지난 노드 배열로 순환을 막는다 |
| 사슬의 구간 | 걸지 않는다(공통 WHERE 모드 `status`). 구간은 시작점에만(`upto`) |
| 정렬 | `depth` 내림차순 = 옛 판 → 새 판. `valid_from`으로 정렬하지 않는다(조항별 시행일이 있으면 판 순서와 어긋난다) |
| 읽는 계정 | `rqa_readonly`(시크릿 `rqa/aurora-readonly`). 1차는 Runtime이 직접 읽고(받은 12 #13, 받은 판단 B6) [2차] Q13에서 도구 Lambda로 옮긴다 |
| 0건 | `steps = []` + `not_confirmed = true` |

코드가 채우는 `steps[]` 칸:

| 칸 | 값 |
| --- | --- |
| `change_type` | 저장하지 않고 계산한다. [1차] 나가는 간선이 없는 첫 판 `first` · `same_text = 'false'` → `modified` · `'true'` → `unchanged`. [2차] Q08 뒤 `added`·`deleted`·`renumbered`와 `change_class`·`summary`를 `meta.clause_change`에서 읽되, 지금 `in_source`인 `SUPERSEDES` 짝의 행만 읽는다 |
| `edge_confidence` | 그 노드에서 나가는 `SUPERSEDES`의 `confidence`. 0.8 미만이면 "가능성"으로만 쓴다 |
| `pair_method`(선택 칸, 덧붙임) | `pair_how = 'llm'` → `llm` · `pair_evidence = 'rule:similarity'` → `similarity` · 그 밖 → `rule`. 첫 판은 null |
| `skipped`(선택 칸, 덧붙임) | 건너뛴 판 수(정수). 0이 아니면 답에 "사이 판에는 이 조항이 없음"을 쓸 수 있다 |
| `is_current` | `valid_from ≤ 오늘(KST) < valid_to`. `valid_to = 99991231`로 판정하지 않는다(시행 전 개정판을 먼저 수집한 경우) |
| `valid_from`·`valid_to` | 문자열 `YYYY-MM-DD`. 현행 끝은 `"9999-12-31"`(D-055), 센티널 시작은 `"1000-01-01"`(D-043) |
| `doc_status` | 항상 `final`(사슬 조건) |

- 1차 라우터 프롬프트의 그래프 지도는 고정 문장이다: "Clause는 판마다 하나, SUPERSEDES로 옛 판과 이어짐, revision_chain으로만 조회".
- 테스트(`pg` 마커, 13.3절): 판 3개 사슬의 순서 · v1·v3 뒤 v2 삽입 · 닫힌 간선과 `draft` 간선을 지나지 않음 · 무효 판에서 멈춤 · 순환 간선을 넣어도 끝남 · 센티널 판이 현행으로 잡힘 · 0건.

## 7. TBox YAML 4종

받은 08 §6 · 받은 02 §1·§4.7. [2차] Q10 U1(`kg_schema.yaml`·`reg_vocab.yaml`) · U2(`cite_patterns.yaml`) · U3(`topics.yaml`). Git 정본은 `kg/` 폴더이고 빌드 때 CDK 자산으로 복사한다. 형식은 받은 08 §6의 예를 닫은 것이다(받은 예에 없던 키는 덧붙임).

- 스키마 파일: `kg/schema/{kg_schema,reg_vocab,topics,cite_patterns}.schema.json`. 모두 `additionalProperties: false`.
- 검사 명령: `python -m kg.lint`(7.5절). PR CI에서 AWS 없이 돈다.

### 7.1 `kg/kg_schema.yaml`

| 위치 | 키 | 값 |
| --- | --- | --- |
| 최상위 | `version` | 정수. 형식이 바뀌면 올린다 |
| 최상위 | `defaults` | `hopLimit: 4` · `transitMaxDegree: 200` · `revisionMaxDepth: 20` · `neighborsMaxNodes: 50` · `neighborsMaxEdges: 200`(모두 시작값) |
| `nodes.{라벨}` | `idRule` | 문자열. `{변수}`는 `props` 키 또는 `clause_ver_id`·`code`·`slug`·`hash` |
| `nodes.{라벨}` | `use` | `anchor`·`transit`·`terminal` 중 1개 이상 |
| `nodes.{라벨}` | `props` | `{이름: 타입}`. 타입 = `str`·`int`·`num`·`bool`·`date`·`list`·`enum(<enums 키>)` + 선택 접미 `?`(없어도 됨). 값은 항상 따옴표로 감싼다 |
| `nodes.{라벨}` | `time` | `{validFrom, validTo, windowState?}` 또는 `null`(시점 없음 → 2.1절 값으로 채움) |
| `nodes.{라벨}` | `enabled` · `meaning` | bool · 한 줄 설명(지도에 나온다) |
| `edges.{간선}` | `from` · `to` · `sameLabel` | 라벨 목록 · 라벨 목록 · bool(기본 `false`) |
| `edges.{간선}` | `how` · `source` | `enums.how`·`enums.source`의 부분집합(4.3절) |
| `edges.{간선}` | `confidence` | `{min, max}`. 게이트가 범위를 본다 |
| `edges.{간선}` | `evidence` | `required` 또는 `optional` |
| `edges.{간선}` | `asOf` | `both`·`src`·`dst`·`none`(2.2절) |
| `edges.{간선}` | `props` | 노드와 같은 타입 문법 |
| `edges.{간선}` | `gate` | `{metric, threshold, n}` 또는 `null`(필수 간선) |
| `edges.{간선}` | `enabled` · `meaning` | bool · 한 줄 설명. `enabled: false`면 지도·도구에서 숨김 |
| `enums` | `window_state` · `doc_status` · `how` · `source` · `l3_status` · `verdict` · `use` · `as_of` | 값 목록. `04-data-model.md` 8절과 같아야 한다 |

### 7.2 `kg/reg_vocab.yaml` (이름표, 받은 결정 그래프-R7)

| 키 | 값 |
| --- | --- |
| `id` | `^(agency\|doctype\|regulation)\.[a-z0-9_]+$`, 파일 안에서 유일 |
| `kind` | `agency`·`doc_type`·`regulation` |
| `node` | `agency`·`regulation`은 필수(`Agency:{code}`·`Regulation:{doc_id}`), `doc_type`은 쓰지 않는다 |
| `value` | `doc_type`은 필수(`doc_type` 허용 값 하나), 나머지는 쓰지 않는다. 받은 예에는 문서 종류 말이 무엇으로 풀리는지 없었다 |
| `pref` | `{ko?, en?}` 중 하나 이상 |
| `aliases` | 문자열 목록. 정규화한 값이 파일 전체에서 유일(겹치면 lint 실패) |
| `reviewedAt` | 사람이 확인한 날짜 또는 `null`. 다시 돌려도 덮어쓰지 않는다 |

- 파이프라인은 표에 있는 행으로만 잇는다. 없는 값은 대기열 `kg/staging/vocab_queue.jsonl`로 보낸다.
- 관할 묶음(예 국내 = `LAW`·`MFDS`)은 이 파일이 아니라 `config/agency_groups.yaml`에 둔다(D-030, `09-retrieval-agent.md`).
- 첫 내용은 Q10에서 에이전트가 `sources.yaml`·`config/targets_public.csv` 제목으로 초안을 쓰고 사람이 PR에서 검수한다(`reviewedAt`).

### 7.3 `kg/topics.yaml` (SKOS 형태, 20~30개)

| 키 | 값 |
| --- | --- |
| `id` | `Topic:{slug}`의 slug(3절 문법), 파일 안에서 유일 |
| `prefLabel` | `{ko, en}` 둘 다 |
| `altLabel` | 문자열 목록 |
| `broader` | 다른 항목의 `id` 또는 `null`. 깊이 2 이하, 순환 금지 |
| `scopeNote` | 선택. 고를 때의 기준 한 줄(제안 프롬프트에 그대로 들어간다) |

- `narrower`는 받지 않는다(`broader`에서 파생한다). 샘플에 안 쓰이는 주제는 지운다(받은 문서 기준 확인).
- 첫 목록은 Q10 U3에서 에이전트가 EU GMP 장·ICH Q7 절 제목을 기준으로 초안을 쓰고 사람이 PR에서 검수한다.

### 7.4 `kg/cite_patterns.yaml` (인용 규칙)

| 키 | 값 |
| --- | --- |
| `id` | `^[a-z0-9_]+$`, 유일. 간선 `evidence`(`cite_patterns:{id}`)와 표본의 층으로 쓴다 |
| `source` | 이 패턴을 적용할 문서의 `source` |
| `lang` | 선택. `ko`·`en` |
| `pattern` | 이름 그룹 정규식(Python `re`) |
| `scope` | `same_doc`(같은 문서 안 인용) 또는 `cross_doc` |
| `target` | `clause_key` 틀. `{name}` = 이름 그룹 값 · `{name?접두}` = 그룹이 잡혔을 때만 `접두 + 값` · 예약 변수 `{self_source}`·`{self_doc_id}`(`same_doc`에서만) · `{law_source}`·`{law_doc_id}`(이름 그룹 `law`가 있는 패턴: 법 이름 → `reg_vocab.yaml` `kind: regulation` 행의 `doc_id` → `config/sources.yaml` 문서 행의 `source`, 못 찾으면 대상 없음 = `ExternalRef`, D-152) |
| `confidence` | 0.7~0.95 |
| `priority` | 선택(기본 0). 겹치는 매치는 `priority` 큰 것 → 긴 매치 순으로 하나만 쓴다 |

- 정규식 원천은 이 파일과 `config/clause_rules.yaml`뿐이고 코드에 정규식 목록을 따로 두지 않는다.
- 법 이름·약칭이 앞에 붙은 인용은 `reg_vocab.yaml`로 대상 문서를 정하고, 못 정하면 `ExternalRef`다. "같은 조"·"전조" 같은 상대 인용은 만들지 않는다.

```yaml
# kg/kg_schema.yaml (일부)
version: 1
defaults: {hopLimit: 4, transitMaxDegree: 200, revisionMaxDepth: 20, neighborsMaxNodes: 50, neighborsMaxEdges: 200}
nodes:
  Clause:
    idRule: "Clause:{clause_key}@{version_id}"
    use: [anchor, transit, terminal]
    props: {clause_key: "str", effective_override: "date?", window_state: "enum(window_state)"}
    time: {validFrom: valid_from, validTo: valid_to, windowState: window_state}
    enabled: true
    meaning: "조항 하나의 한 판"
  Topic:
    idRule: "Topic:{slug}"
    use: [anchor, terminal]
    props: {slug: "str", pref_ko: "str", pref_en: "str", broader: "str?"}
    time: null
    enabled: true
    meaning: "주제"
edges:
  SUPERSEDES:
    from: [Clause, RegulationVersion]
    to: [Clause, RegulationVersion]
    sameLabel: true
    how: [rule, llm]
    source: [clauses, registry, llm]
    confidence: {min: 0.6, max: 0.95}
    evidence: required
    asOf: none
    props: {from_ver: "str", to_ver: "str", same_text: "bool?", skipped: "int?", sim: "num?"}
    gate: null
    enabled: true
    meaning: "새 판이 옛 판을 대체"
enums:
  window_state: [closed, open, open_no_start, draft, conflict, same_date_review]
  doc_status: [draft, final, superseded, withdrawn, invalid]
  how: [rule, llm, human]
  source: [registry, clauses, cite_patterns, llm, human]
  l3_status: [auto_verified, human_verified, human_rejected]
  verdict: [CORRECT, WRONG, UNSURE]
  use: [anchor, transit, terminal]
  as_of: [both, src, dst, none]
---
# kg/reg_vocab.yaml
- id: agency.mfds
  kind: agency
  node: "Agency:MFDS"
  pref: {ko: 식품의약품안전처, en: MFDS}
  aliases: [식약처, MFDS]
  reviewedAt: null
- id: doctype.annex
  kind: doc_type
  value: annex
  pref: {en: Annex}
  aliases: [Annex, 별표, 부속서]
  reviewedAt: null
---
# kg/topics.yaml
- id: contamination_control
  prefLabel: {ko: 오염 관리, en: Contamination control}
  altLabel: [교차 오염]
  broader: production
- id: production
  prefLabel: {ko: 제조, en: Production}
  altLabel: []
  broader: null
---
# kg/cite_patterns.yaml
- id: fda_cfr_section
  source: FDA
  pattern: "§\\s*(?P<part>\\d+)\\.(?P<sec>\\d+)"
  scope: cross_doc
  target: "FDA/21CFR{part}/{part}.{sec}"
  confidence: 0.9
- id: kr_jo_same_doc
  source: MFDS
  pattern: "제(?P<jo>\\d+)조(?:의(?P<ui>\\d+))?"
  scope: same_doc
  target: "{self_source}/{self_doc_id}/제{jo}조{ui?의}"
  confidence: 0.9
```

- 예의 `doc_type` 값(`annex`)은 꼴만 보인 것이다. 실제 값은 `04-data-model.md`의 `doc_type` 목록에서 고른다.

### 7.5 `python -m kg.lint`

| 검사 | 실패 조건 |
| --- | --- |
| 스키마 | YAML 4종이 7.1~7.4절 JSON Schema를 통과하지 못함 |
| 이름표 | `node`가 idRule 꼴이 아님 · 정규화한 `aliases`가 겹침 · `agency`의 code가 `source` 문법이 아님 |
| 주제 | `broader`가 없는 `id`를 가리킴 · 순환 · 깊이 3 이상 · 개수가 20~30 밖(경고) |
| 인용 규칙 | 정규식이 컴파일되지 않음 · `target` 변수가 이름 그룹·예약 변수에 없음 · `same_doc`이 아닌데 예약 변수를 씀 |
| TBox | `idRule` 변수가 `props`에 없음 · `from`·`to`가 없는 라벨 · `how`·`source`가 enum 밖 · `kg/ids.py` 상수와 라벨·간선 이름이 다름 |

## 8. tbox.py와 graph_sql.py

받은 08 §7(받은 결정 그래프-R1·R7) · 받은 11 §8. [2차] Q10 U1. 둘 다 `kg/` 아래.

### 8.1 `tbox.py`

| 함수 | 입력 → 출력 | 규칙 |
| --- | --- | --- |
| `load(path="kg/", presence=None) -> TBox` | YAML 4종 + 존재표 | 스키마 검사. 실패 = 예외. 존재표는 11.2절 방식으로 읽은 것을 받는다 |
| `summary() -> str` | 라우터 프롬프트용 그래프 지도 | 존재표 수 > 0 이고 `enabled`인 라벨·간선, 실제 속성 이름만. `edges_by_source`에 일부 출처만 있으면 "일부 기관 조항에만"을 붙인다 |
| `label_card(label) -> dict` | 속성·간선·뜻·시점 규칙 | `describe_graph` 도구가 쓴다 |
| `routes(from_label, to_label) -> list[Path]` | 가능한 경로 | 라벨 그래프에서 너비 우선으로 `hopLimit` 이하 경로를 찾는다. 중간 라벨은 `use`에 `transit`이 있고 존재표 `degree_max`가 `transitMaxDegree` 이하일 때만 지난다(`Agency`·`Topic`은 `transit`이 없어 지나가지 않는다, D-103). `Path` = `[(간선, 방향 out 또는 in, 도착 라벨)]` |
| `match_terms(text) -> list[(vocab_id, node_id 또는 value)]` | 질문 속 기관·문서 종류·규정 이름 | `reg_vocab.yaml`로 먼저 풀고 LLM은 나머지만. 정규화는 NFKC·소문자, 긴 별칭 우선, 라틴 문자는 단어 경계, 한글은 부분 문자열 |
| `id_for(label, **fields) -> str` | idRule로 만든 ID | `kg/ids.py`와 같은 결과(테스트) |
| `NOT_CONFIRMED` | 상수 `"이번 그래프 조회로는 확인되지 않음"` | 0건과 "없다"를 구분 |

### 8.2 `graph_sql.py`

| 함수 | 만드는 SQL |
| --- | --- |
| `common_where(alias, as_of, mode)` | 노드 별칭 조건. 아래 모드 표 |
| `edge_where(alias)` | `{a}.in_source AND NOT {a}.draft`. 간선에는 `doc_status`가 없고 구간은 `asOf`에 따라 끝점 노드에 건다 |
| `neighbors_sql(node_id, rel_types, direction, depth, as_of)` | `WITH RECURSIVE`. `depth`는 2 이하. 간선마다 `asOf`에 맞는 끝점 모드를 붙인다. 결과는 노드 `neighborsMaxNodes`·간선 `neighborsMaxEdges`까지, `ORDER BY confidence DESC, id`. 같은 (label, src, dst)가 둘이면 확신 높은 것 하나로 접는다 |
| `path_sql(route, anchor_id, as_of)` | JOIN 사슬. 간선마다 `edge_where` + `asOf` 끝점 모드 |
| `revision_chain_sql(clause_key, as_of, strict)` | 6절 SQL(KG-06에서 옮겨 옴) |
| `find_anchor_sql(terms, label?)` | `props @>` GIN 조회. 모드 `anchor`, `doc_status`·`valid_to`를 함께 돌려준다 |

| `mode` | 조건 | 쓰는 곳 |
| --- | --- | --- |
| `at` | `{a}.doc_status = 'final' AND {a}.in_source AND {a}.valid_from <= :as_of AND {a}.valid_to > :as_of` | `asOf`가 구간을 거는 끝점 · `meta.clause` 조회 |
| `upto` | `{a}.doc_status = 'final' AND {a}.in_source AND {a}.valid_from <= :as_of` | `revision_chain` 시작점 |
| `status` | `{a}.doc_status = 'final' AND {a}.in_source` | `asOf`가 구간을 걸지 않는 끝점 · 사슬의 노드 |
| `anchor` | `{a}.in_source` | `find_anchor` · 폐지·대체 안내(`notices[]`) 조회. 폐지 문서 노드는 `valid_to`가 폐지일로 닫혀 있어(D-099) 구간을 걸면 `REPLACES`를 따라갈 출발점이 빠진다 |

- `REFERENCES`는 저장된 `dst` 대신 `props.dst_clause_key`로 `as_of`에 유효한 판(`at`)을 다시 고른다. 유효한 판이 없으면 저장된 `dst`를 `status` 모드로 돌려준다(D-080).
- `as_of`를 요청이 지정했으면 `at`은 `window_state`가 `closed`·`open`인 노드만 통과시킨다(수집일 기준 판 제외, 10.1절). 이 조건도 `common_where`가 붙인다(인자 `strict`).
- 단위 테스트 필수(`kg/tests/`, PR CI에서 AWS 없이): 지도에 행 0 라벨·간선이 안 나옴 · 경유 금지 경로가 안 나옴 · 모든 SQL의 노드 별칭마다 `common_where` 모드가 선언돼 있고 `in_source`가 있음(문자열 검사) · SQL은 매개변수만 씀 · `tbox.id_for` 결과가 `kg/ids.py`와 같음. 실행 테스트(`pg` 마커): 오늘 기준 `SUPERSEDES` 이웃 1건 이상 · `Topic` 이웃이 나옴 · `draft` 간선이 안 나옴.

## 9. 간선 만드는 절차

받은 08 §8(받은 결정 그래프-R6) · 받은 07 §16 · 받은 03 §3.6·§4 · D-077 · D-078 · D-081 · D-103. [2차] Q10 U3(kg-propose 잡과 내용). Q10의 `ABOUT`은 **표본 문서 범위만** 만들고 전체 적용은 실험 X41 결과 뒤에 정한다(D-103, `17-experiments.md` 정본).

| # | 단계 | 규칙 |
| --- | --- | --- |
| 1 | 규칙 | 정규식·같은 키·레지스트리로 확정되는 것: `HAS_VERSION`·`HAS_CLAUSE`·`SUPERSEDES`·`REPLACES`·`ISSUED_BY`·`REFERENCES` |
| 2 | 승계 | 새 판 조항의 `text_sha`가 앞 판과 같으면 LLM 없이 `ABOUT`을 복사한다. `evidence = "carry:{앞 clause_ver_id}"` |
| 3 | 모델 제안 | 규칙이 못 정한 것만. Glue `rqa-glue-kg-propose`(배치, Q10 U3에서 만든다, D-102)가 조항 1건당 1회 호출로 닫힌 주제 목록 전체를 주고 최대 3개(시작값 `kg.about_max_topics`)를 고르게 한다. 자유 생성 금지. 출력 `{clause_ver_id, topics: [{id, quote}]}`. 이미 `kg.judgement`에 있는 (본문, 주제) 쌍은 묻지 않는다 |
| 4 | 검증 | 다른 모델의 다른 호출에 원문 + 연결 결과만 준다 → `CORRECT`·`WRONG`·`UNSURE`. 확인 항목: "넓은 이름을 좁힐 근거가 있는가" · "인용한 구절이 원문에 있는가" |
| 5 | 적재 | `WRONG`은 간선을 만들지 않고 판정만 남긴다 · `UNSURE` → `draft = true` · `confidence` 0.5 · 검토(`about_rejected`) · `CORRECT` → `confidence` 0.8 · `l3_status = auto_verified`. `l3_status`가 `human_`으로 시작하는 간선은 고치지 않는다 |
| 6 | 사람 | 표본 확인(H-45)과 검토함 답 → 맞음은 `draft = false` + `l3_status = human_verified`. 틀림은 지우지 않고 닫는다: `in_source = false` + `l3_status = human_rejected` + `kg.judgement`에 `WRONG`(D-078) |
| 7 | 기록 | 모든 판정을 `kg.judgement`(4.1절 표기)와 S3 `kg/judgement/run_id={run_id}.jsonl`에 남긴다. 같은 쌍은 다시 묻지 않는다. `prompt_version`이 바뀌면 `UNSURE`·`WRONG`만 다시 묻고 행을 덮어쓴다(D-081) |
| 8 | 답에서 | `confidence` 0.8 미만 간선·판은 "가능성"으로만. `draft` 간선은 탐색에 나오지 않는다 |

| 항목 | 값 |
| --- | --- |
| 모델(D-077) | 제안 Haiku, 검증 Sonnet. 모델 ID는 코드에 적지 않고 SSM `/rqa/models/kg_propose`·`/rqa/models/kg_verify`에서 읽는다(덧붙임 키). 값의 정본은 `config/models.yaml`이고 SSM은 배포 때 그 값으로 만든다(D-100) |
| Opus 감사 | Q10에서 하지 않는다. 층별 Opus 감사·`UNSURE` Opus 재판정은 실험 X41로 옮겼다(D-077 보정, D-103) |
| S3 | 제안 `kg/proposals/run_id={run_id}/about.jsonl` · 판정 사본 `kg/judgement/run_id={run_id}.jsonl` · 이름표 대기열 `kg/staging/vocab_queue.jsonl` |
| 프롬프트 | `kg/prompts/about_propose.md` · `kg/prompts/about_verify.md`(역할 · 입력 · 규칙 · 출력 JSON · 금지). 조항 본문은 구분 태그 안 데이터로만 넣고, 정해진 JSON만 받고, 도구 권한이 없다 |
| 실행 | 에이전트(Claude)는 kg-propose를 실행하지 않는다. 코드·단위 테스트(모델 호출은 mock)까지이고 실행은 사람이 배포 뒤에 한다(H-157) |
| 구현 값(D-153 ⑤ ⑥) | 적재 SF Map B → `GuardMap`(Q09 G3, 결합 뒤) → `KgPropose`(30분, 재시도 1회, 실패해도 적재는 이어감) → abox-load. 대상은 Glue 인자 `--doc_ids`(쉼표, 기본 빈 값 = 호출 없음)의 문서 중 이번 실행에 판이 있는 것. 판정 키 `subject = {clause_key}#{text_sha}` · `prompt_version = about_propose@1+about_verify@1` · 실행 예산 `kg.about_max_calls` 400 · 본문 `kg.about_text_max_chars` 4,000자. 판정을 간선으로 바꾸는 것은 abox-load(승계 `carry:`도 거기서). 실행 요약 `staging/load/run_id={run_id}/propose.json` |

- `REFERENCES` 도착점(D-080): 1순위 인용하는 조항의 `valid_from`에 유효한 대상 판 → 2순위 없으면 그 `clause_key`의 가장 이른 판 → 3순위 그 키의 조항이 없으면 `ExternalRef`(`props.dst_clause_key`에 후보 키를 남겨 나중에 다시 잇는다). 1·2순위는 간선 `props`에 `dst_clause_key`·`dst_doc_id`·`cited_text`를 남기고, 조회 때 다시 고른다(8.2절). 끊긴 간선 0을 유지한다.
- 판정 파일 다시 싣기(재검증 모드, LLM 없이 `kg/judgement/`를 다시 싣기)는 X41로 옮겼다(D-103). Q10은 판정 파일을 남기기만 한다.
- 자동과 사람 승인의 경계(받은 문서 기준 확인): 새 노드·규칙 간선 = 자동(TBox 통과 시) · 주제 연결 = 이중 검증 통과분만 자동 · 새 노드 종류·관계 종류·주제 병합·TBox 위반·검증 탈락 = 사람.
- 승인 흐름: 검토함 YAML diff(S3 `kg/staging/`·`kg/proposals/`의 TBox diff) → 사람 승인(`review.decision`, `pr_url`) → Git PR(`kg_schema.yaml`·`topics.yaml`, `develop` 대상이고 사람이 머지) → 병합 = 승인 기록 → 다음 abox-load가 반영한다(`rqa_etl`이 `review.decision`을 읽는다).

## 10. 유효 구간과 window_state

받은 08 §9(받은 결정 그래프-R5) · 받은 07 §10 · 받은 12 #19 · 받은 11 §8·§9 · D-043 · D-092(GR-02·GR-36). 반열림 `valid_from ≤ as_of < valid_to`, 현행 끝 `VALID_TO_OPEN = 99991231`. 계산 절차의 정본은 `07-parse-ingest-kb.md`, 요약은 `04-data-model.md` 9절이고 여기는 그래프가 기대는 규칙만 적는다.

### 10.1 판 구간과 `window_state`

| `window_state` | 뜻 | 순서 | `as_of`를 지정한 질의 |
| --- | --- | --- | --- |
| `closed` | 시작·끝을 안다 | [1차] P05 | 쓴다 |
| `open` | 시작만 안다(현행) | [1차] P05 | 쓴다 |
| `open_no_start` | 현행인데 시작일을 모른다 → `version_basis = collection`, 검토 `collection_basis` | [1차] P05 | 안 쓴다. 오늘 기준 질의에서만 "시작일 모름 — 지금 유효" |
| `draft` | `doc_status = draft`. 구간 계산에서 뺀다 | [1차] P05 | 안 쓴다 |
| `conflict` | 날짜 순서와 현행 표시가 엇갈린다. 정의(D-151): 확정 순서가 뒤인데 `version_id` 정렬로는 앞인 `final` 판 쌍 → 두 판 모두 | [2차] Q10 U1 | 구간을 쓰지 않고 검토(`window_conflict`) |
| `same_date_review` | 같은 날 파일이 둘. 정의(D-151): 구간 시작(`order_from`)이 같은 `final` 판이 둘 이상 → 그 판 모두(`conflict`가 우선) | [2차] Q10 U1 | 안 쓴다 |

| 항목 | 규칙 |
| --- | --- |
| 시작일 모름(D-043) | `open_no_start` 판과 그 조항의 `valid_from` = 센티널 `VALID_FROM_UNKNOWN = 10000101`(문자열 `"1000-01-01"`). 화면 표시는 "시작일 모름". 센티널은 셋이다: `VALID_FROM_UNKNOWN` · `VALID_TO_OPEN` · `VALID_FROM_TIMELESS = 0`(2.1절) |
| `order_from` | 정렬·계산용 시작값. `valid_from`이 센티널이면 그 판 `version_id`의 날짜(수집일), 아니면 `valid_from`. 판 순서 = `(order_from, version_id)` 오름차순 |
| 앞 판의 끝 | 다음 `final` 판의 `order_from`. 다음 판이 센티널 판이면 그 판 `version_id`의 날짜 |
| 시점 질의 | `as_of` 지정 질의는 `window_state`가 `closed`·`open`이고 `version_basis ≠ collection`인 것만 |
| 그날 판 없음 | 가장 가까운 앞 판 + "그날 판은 갖고 있지 않다"(`version_not_found` + 후보). `get_clause`의 `nearest_prior` |
| `is_current` | `valid_from ≤ 오늘(KST) < valid_to` |
| 상태만 바꿈(D-151) | `conflict`·`same_date_review`는 상태만 바꾸고 구간·확정 순서는 그대로 둔다. abox-load가 문서마다 `window_conflict` 한 줄(사유 = 상태, `payload.version_ids`)을 남긴다. 오늘 기준 질의(시점 없음)에는 이 판도 나온다 |
| 검토 kind | `window_conflict`는 이름이 1차 목록에 있지만 만드는 곳은 Q10 U1뿐이다. 1차에는 `conflict` 판정이 없고, 같은 날짜 `.rN`은 Map A가 같은 `doc_id`를 직렬로 처리해 번호를 매기므로 1차에 생기지 않는다(D-102, `07-parse-ingest-kb.md`) |
| 폐지(D-099) | 폐지 문서에서 현행이던 판·조항의 `valid_to` = 폐지일(`DateResult.repealed_date`, API 폐지일자 → `07-parse-ingest-kb.md`). `doc_status`는 `final` 그대로라 폐지 전 `as_of` 질의는 그 판으로 답하고 현행 질의에는 안 나온다. 문서 상태 `withdrawn`은 레지스트리 DOC·LATEST와 Regulation `props.lifecycle`에만 |

### 10.2 조항 단위 구간(D-092, GR-02)

| 항목 | 규칙 |
| --- | --- |
| 조항 `valid_from` | `effective_override`가 있으면 그 날짜, 없으면 판의 `valid_from` |
| 조항 `valid_to` | 판 순서로 뒤에 있는 같은 `clause_key` 조항들의 `order_from` 중 가장 이른 값. 뒤 판에 그 키가 없으면 다음 `final` 판의 `order_from`, 다음 판도 없으면 `99991231` |
| 빈 구간 | `valid_to ≤ valid_from`이면(조항별 시행일이 뒤 판보다 늦음, 소급 표기 등) 검토 `effective_parse_fail`로 보내고 `as_of` 질의에서 뺀다 |
| 같은 값 | KB 사이드카·`meta.clause`·`kg.node`·간선이 같은 정수를 쓴다 |

- 예: 새 판이 2026-03-01 시행이고 한 조만 2026-09-01 시행이면 옛 조항은 09-01에 닫히고 새 조항은 09-01에 열린다. 그 사이 `as_of`에는 옛 조항이 유효하다.

### 10.3 불변식·어긋남·구조 검사

| 검사 | 내용 | 어디서 | 순서 |
| --- | --- | --- | --- |
| 판 불변식 | 같은 문서 판 구간 겹침 0 · 현행 판(`is_current`) 1개 이하. 센티널은 `order_from`으로 바꿔 계산 | 빌더 단위 테스트 + `eval/invariants.py`(적재 뒤) | [1차] P05 |
| 조항 불변식 | `clause_key`별 구간 겹침 0 · 첫 판과 마지막 판 사이 구멍 0(조항이 없는 판 구간은 제외) | 같음 | [1차] P05 · P08 |
| 사슬 불변식 | 조항 노드당 나가는 `in_source` `SUPERSEDES` 1개 이하 · 순환 0 · 자기 참조 0 · 새 쪽 `order_from`이 옛 쪽보다 이르지 않음 | 같음 | [1차] P05 |
| 집합 불변식 | 판마다 `clauses.json` 키 집합 = `meta.clause`(`final`) = `kg` Clause(`in_source`) | `eval/invariants.py` | [1차] P08 |
| 어긋남 검사 | 같은 규정에서 구간이 겹치는 두 판 0 · `valid_to < valid_from` 0 · `closed` 판은 모두 `SUPERSEDES` 끝점이거나 `REPLACES` 대상. 겹치면 날짜 근거를 확인하고, 그래도 안 풀리면 그 문서를 `conflict`로 둔다 | abox-load 게이트 | [2차] Q10 U1 |
| 구조 검사(경고) | 같은 (label, src, dst)에 `in_source` 간선 2개 이상 · `ExternalRef` 비율 · 주제 없는 조항 비율 · 주제당 조항 수가 `transitMaxDegree`를 넘음 | abox-load 게이트 → `summary.json` | [2차] Q10 |

## 11. abox-load 게이트와 존재표

받은 08 §10·§10-1(받은 결정 그래프-R7) · 받은 07 §16·§17·§18 · 받은 05 §3.5 · 받은 11 §15 · D-046 · D-047 · D-076 · D-079 · D-081. Glue 작업은 [2차] Q08에서 `rqa-load`를 `rqa-glue-abox-load` · `rqa-glue-curated-build`로 나누고(같은 모듈을 다시 쓴다), `rqa-glue-kg-propose`는 Q10 U3에서 만든다(D-102).

### 11.1 게이트

| 단계 | [2차] Q10 U1에 하는 일 | [1차] P05에 있는 것 |
| --- | --- | --- |
| TBox 파일 | `tbox.load` 실패(YAML·스키마 오류)는 실행 전체 실패 | 없음(YAML이 없다) |
| TBox 검증 게이트 | 모르는 라벨·타입 · 중복 ID · 끊긴 간선 · enum 밖 값 · `evidence` 없음 · `confidence` 범위 밖 = 0. 막히면 그 문서만 적재하지 않고 검토(`tbox_violation`) | 최소 검사 4항목(5절 4번). 그 문서만 보류 |
| 줄어듦 가드 | [2차] Q09에서 만들고(D-076) Q10 U1(KG-09)은 이 가드를 TBox 게이트 뒤 그래프 쓰기 전체로 넓힌다. 라벨·간선별로 직전 존재표보다 max(10%, 5행) 넘게 줄면(시작값 `kg.shrink_ratio_max` · `kg.shrink_floor_rows`) 쓰지 않고 실행을 보류로 끝낸다. 직전 존재표가 없거나 그 수가 0이면 건너뛴다. 정당한 감소(무효화 등)는 Glue 인자 `--allow_shrink "<사유>"`로 풀고 사유를 `docs/worklog.md`에 남긴다 | 문서별 닫기 가드 50%(5절) |
| 업서트·대조 | 같은 ID 덮어쓰기(멱등), 개수가 준비 파일과 맞는지 대조 | upsert + 문서·라벨별 수 대조 |
| 닫기 | 원천에서 사라진 행은 지우지 않고 `in_source = false`. 대조가 맞은 뒤에 따로 한다 | 같음(D-044) |
| 구조 검사 | 10.3절 어긋남 검사(막음)와 구조 검사(경고) | 불변식 스크립트 |
| 존재표 | `kg/presence.json`에 `props`·`edges_draft`·`edges_by_source`·`degree_max`까지 | 행 수만 |

- 실행 결과 코드의 이름(`LOAD_FAILED`·`LOAD_HELD` 등)은 `07-parse-ingest-kb.md`의 값을 쓴다. 문서 보류는 실행 결과를 바꾸지 않고 `summary.json`의 `n_docs_held`·`held[]`에 남는다.
- 2차 적재 SF 순서: Map A → Map B → GuardMap(Q09 G3) → kg-propose(Q10 U3부터) → abox-load → curated-build → 건수 게이트 → KB 수집 → 마무리. 2차 abox-load = 1차 `glue/abox_load.py` + `clause_change` 적재 + 판 판정(`REVISED`·`EDITORIAL`·`UNCHANGED`) → 레지스트리 + TBox 게이트.
- 그래프 줄어듦 가드는 KB 건수 게이트(받은 07 §17, Q09)와 다른 장치다. 둘 다 운영 멈춤 장치다.
- 무효화(D-042, [2차] Q09): 무효 판을 판 목록에서 빼고 5절의 문서 단위 재계산을 다시 돌리면 `SUPERSEDES`가 남은 판끼리 다시 이어지고 구간이 닫힌다(D-076). Map B는 그 문서의 인접 짝만 다시 계산한다. 실행별 되돌리기와 정정 알림은 [3차] R10.

### 11.2 `kg/presence.json`

스키마 파일은 `kg/schema/presence.schema.json`이고 `contracts/`에는 두지 않는다(정본 `05-contracts.md` 1절). `tbox.load`가 검사한다. `schema_version`은 문자열 `"1.0"`이다(D-027). 선택 키는 [2차] Q10의 덧붙임이다.

```json
{"schema_version": "1.0", "generated_at": "2026-12-04T09:00:00Z", "run_id": "ingest-2026-12-04",
 "nodes": {"Regulation": 21, "RegulationVersion": 34, "Clause": 1873, "Agency": 7, "Topic": 0, "ExternalRef": 0},
 "edges": {"HAS_VERSION": 34, "HAS_CLAUSE": 1873, "SUPERSEDES": 912, "ISSUED_BY": 21, "REPLACES": 0, "REFERENCES": 0, "ABOUT": 0},
 "edges_draft": {"ABOUT": 0},
 "edges_by_source": {"REFERENCES": {"FDA": 0}},
 "degree_max": {"ISSUED_BY": {"out": 1, "in": 9}, "ABOUT": {"out": 0, "in": 0}},
 "props": {"Clause": ["clause_key", "number", "title"]}}
```

| 항목 | 규칙 |
| --- | --- |
| `run_id` | 적재 실행 ID(`ingest-…`, D-047) |
| `nodes` | 라벨별 `in_source AND doc_status = 'final'` 행 수 |
| `edges` | 간선별 `in_source AND NOT draft` 행을 (label, src, dst)로 접은 수(D-081) |
| `edges_draft` | 간선별 `in_source AND draft` 수. 지도에는 안 쓰고 검토함만 본다 |
| `edges_by_source` | 간선별 출발 쪽 문서의 `source`별 수. 지도의 "일부 기관 조항에만" 표시에 쓴다 |
| `degree_max` | 간선별 한 노드의 최대 나가는 수(`out`)·들어오는 수(`in`). `tbox.routes`의 경유 판정에 쓴다 |
| `props` | 라벨별 실제로 값이 있는 속성 이름 |
| 쓰는 주체 | abox-load(1차는 `rqa-load` 안)가 S3 `kg/presence.json`에 덮어쓴다. 키 상수 `PRESENCE_KEY`(받은 02 §4.8) |
| 읽는 방식(D-079) | 도구 Lambda·Runtime이 S3에서 읽어 TTL 300초(시작값 `kg.presence_ttl_s`) 동안 캐시한다. 읽기 실패 때는 빌드 때 넣은 번들 사본. 권한은 키 `kg/presence.json` 하나의 `s3:GetObject`. Q13 뒤에는 Runtime 권한을 빼고 `describe_graph` 결과를 캐시해 지도로 쓴다 |
| 기록 | `describe_graph` 결과와 `query_log`에 존재표의 `run_id`·`generated_at`을 남긴다(Q13, `05-contracts.md` 8.3절 덧붙임) |

- TBox를 고칠 때 문턱(받은 문서 기준 확인): 새 노드·간선은 질문·샘플 20% 이상에서 쓰일 때 넣는다. 5~20%는 보류. 95% 이상 빈 속성은 뺀다.

### 11.3 그래프 스냅샷 반출

| 항목 | 규칙 |
| --- | --- |
| 무엇 | `kg/export/run_id={run_id}/nodes.jsonl` · `edges.jsonl` · `judgement.jsonl`(S3 접두사 덧붙임) |
| 언제 | abox-load 인자 `--export`를 줬을 때. 스택을 지우기 전 반출 스크립트(Q18)가 `kg/` 접두사를 함께 내려받는다 |
| 쓰임 | R10 실행별 되돌리기의 재료 · 판정 다시 싣기(X41, D-103) |
| 순서 | [2차] Q10 U1(KG-09) |

## 12. 그래프 도구 5종과의 접점

받은 09 §2-3·§9·§11·§12·§16 · 받은 04 §9.2 · 받은 01 §2 · 받은 11 §10. 상세(핸들러·설명문·Gateway·Cedar)는 `09-retrieval-agent.md`, 입출력 칸은 `05-contracts.md` 8절. Lambda `rqa-tools-graph`.

| 도구 | 입력 | 이 문서에서 가져오는 것 | 순서 |
| --- | --- | --- | --- |
| `describe_graph` | `label?` | `tbox.summary`(지도) · `tbox.label_card` | [2차] Q13 |
| `find_anchor` | `text` · `label?` | `reg_vocab.yaml` + `kg.node`(`find_anchor_sql`, 모드 `anchor`) | [2차] Q13 |
| `graph_neighbors` | `node_id` · `rel_types?` · `direction?` · `depth`(2 이하) · `as_of?` | `neighbors_sql`(재귀 CTE) | [2차] Q13 |
| `revision_chain` | `clause_key` · `as_of?` | 6절 SQL → `revision_chain_sql` | [1차] P06 → [2차] Q13 |
| `traverse` | `from_label` · `to_label` · `anchor_id` · `as_of?` | `tbox.routes` → `path_sql` | [2차] Q13 |

- 라우터 노드는 `tbox.summary()` 지도를 받고, 질의 처리 노드는 `tbox.match_terms`로 기관·문서 종류를 먼저 푼다.
- 0건은 `not_confirmed = true`. 도구 설명문에 "NOT_CONFIRMED는 '없다'가 아님"을 적는다. `graph_neighbors`가 돌려주는 간선의 `confidence`·`evidence`가 답의 "가능성" 표기 근거다. `draft` 간선은 돌려주지 않고 LLM 인자로 켜지 못한다(D-081).
- `depth > 2`는 Cedar와 도구 Lambda가 둘 다 막는다. 영향도 유형 질문은 `compare_versions`·`graph_neighbors`가 있어야 해서 2차다.
- 폐지·대체 안내(`search_clauses`의 `notices[]`, D-045)는 코드가 채운다. [1차]는 Runtime에 DynamoDB 권한이 없어 `kg` Regulation 노드 `props`(`lifecycle`·`ended_at`·`replaced_by`)와 `meta.clause`로 채우고(D-102), [2차] Q10 U1부터 `REPLACES`를 더한다(`09-retrieval-agent.md`).
- 지표: 그래프 인용률 · 관계 사용률 · 탐색 토큰 비율 · 도구·라벨별 0건 호출 비율, 용어 3층 시험의 `find_anchor` 첫 후보 → `12-eval.md`.

## 13. 구현 순서와 포함 기준

받은 08 "1차·2차 구현 순서"·§5 · 받은 P05 · 받은 P10 · 받은 01 §2 단계 S5 · 받은 13 §1. 구현 조각 KG-01~KG-12는 받은 08의 PR 단위 번호를 그대로 이었다.

### 13.1 구현 조각

| 조각 | 내용 | 의존 | 작업 · Unit |
| --- | --- | --- | --- |
| KG-01 | `kg/ids.py` + `tests/unit/test_kg_ids.py`(2.1절·3절 예 ID 재현) | `rqa_common.ids` | P05 |
| KG-02 | `glue/abox_load.py` 노드·간선 빌더(순수 함수) + 테스트(픽스처 `tests/fixtures/kg_temporal/`). `07-parse-ingest-kb.md`의 PI-06은 이 조각을 가리키기만 한다(D-102) | KG-01 | P05 |
| KG-03 | upsert·대조·닫기·존재표(Data API) + `pg` 테스트. 닫기도 이 조각이 맡는다(PI-06은 가리키기만, D-102) | KG-02 · DDL(P01) | P05 |
| KG-04 | `revision_chain` 진입 함수와 SQL(`tools/graph/impl.py`) + `pg` 테스트 | KG-03 | P06 |
| KG-05 | `kg/kg_schema.yaml` + `kg/schema/` + `kg.lint` + `tbox.load`·`id_for` + `kg/ids.py` 대조 테스트 | KG-01 | Q10 U1 |
| KG-06 | `graph_sql.py`(공통 WHERE 모드·이웃·경로·`revision_chain` 이전) + 테스트 | KG-04 · KG-05 | Q10 U1 |
| KG-07 | `tbox.summary`·`label_card`·`routes`·`match_terms` + `reg_vocab.yaml` | KG-05 | Q10 U1 |
| KG-08 | `Agency` 노드 · `ISSUED_BY` · `REPLACES` · 판 → 판 `SUPERSEDES` 규칙 | KG-05 | Q10 U1 |
| KG-09 | abox-load 게이트(TBox · 줄어듦(Q09 가드를 그래프로 넓힘) · 대조 · 닫기 · 구조 검사) · 존재표 선택 키 · 스냅샷 반출 | KG-05 · Q08 · Q09 | Q10 U1 |
| KG-10 | `cite_patterns.yaml` + `ExternalRef` + `REFERENCES` + 표본 평가 | KG-09 | Q10 U2 |
| KG-11 | `topics.yaml` + Glue `rqa-glue-kg-propose`(`ABOUT` 승계·제안·검증, 표본 문서만) + `kg.judgement` + 표본 평가 | KG-09 · Q08 | Q10 U3 |
| KG-12 | 유효 구간 6종·어긋남 검사 | KG-08 | Q10 U1 |

- 조각 밖: Map B 짝 `SUPERSEDES` · 위치형 키 유사도 검사 · Glue 분리(abox-load · curated-build)는 Q08, 무효화 뒤 다시 잇기와 줄어듦 가드는 Q09, 그래프 도구 4종 추가와 `revision_chain`의 Lambda 이전은 Q13.
- Q10은 Unit 3개다: U1 = KG-05~KG-09·KG-12 / U2 = KG-10 / U3 = KG-11. Q13이 기다리는 것은 U1뿐이다. U2·U3은 사람의 표본 판정이 끝날 때까지 `enabled: false`로 둘 수 있다(작업 카드의 정본은 `14-delivery-plan.md`).
- KG-11은 표본 문서에만 `ABOUT`을 만들어 주제별 간선 수 분포를 본다. 파이프라인은 Haiku 제안 + Sonnet 검증 + 사람 표본 확인(H-45)이다. 전체 적용과 경유·필터·기관별 검색의 비교, Opus 감사는 실험 X41이다(D-103, `17-experiments.md`).
- 작업 카드 하나 = 브랜치 `<종류>/<이름>`(예 `feat/q10-graph-tbox`) 하나 = PR 하나(`develop` 대상). 진행은 `AGENTS.md` 6절(D-106).

### 13.2 포함 기준과 표본 판정(D-092, GR-36)

| 간선 | 기준(시작값) | 표본 층 | 순차 규칙 |
| --- | --- | --- | --- |
| `REFERENCES` | 정밀도 0.9 | 패턴(`cite_patterns` `id`)·출처별 | 20건 중 19건 이상 맞으면 켠다 · 15건 이하면 끈다 · 16~18건이면 10건을 더 뽑아 30건 중 27건 이상이면 켠다 |
| `ABOUT` | 정밀도 0.8 | 주제별 | 20건 중 18건 이상이면 켠다 · 13건 이하면 끈다 · 14~17건이면 10건을 더 뽑아 30건 중 24건 이상이면 켠다 |
| `EQUIVALENT_TO` | 정밀도 0.75 | 기관 쌍별 | 20쌍 중 15쌍 이상이면 켠다(R09) |

- 표본은 층별로 고정 seed(`run_id`)로 뽑아 S3 `kg/staging/samples/{간선}_{run_id}.csv`에 둔다(커밋하지 않는다). 사람이 원문과 대조한다. 도구는 `eval/kg_sample.py`(`draw` 층 = 패턴×출처 / 주제, seed `{간선}:{run_id}` 순환 추출, `--more` 10건 · `score` 순차 규칙, D-153 ⑨, 절차 H-153).
- `REFERENCES`의 "맞음"은 도착 조항이 맞거나, 대상이 수집 범위 밖이라 `ExternalRef`인 것이 맞는 경우다. 해석 성공률(대상이 수집 범위 안인 표본 중 `Clause`로 풀린 비율)은 함께 기록하고 0.9 미만이면 패턴을 고친 뒤 다시 뽑는다.
- 수치와 포함 여부(`enabled`)를 `docs/worklog.md`에 남기고, 기준을 바꾸면 값과 이유도 남긴다. 못 미치면 `enabled: false`(지도·도구에서 숨김).

### 13.3 테스트 자리

| 층 | 내용 | 어디서 |
| --- | --- | --- |
| 단위 | ID · 빌더 · 구간 · 불변식 · `tbox`·`graph_sql` 문자열 검사 · `kg.lint` | PR CI(`make test`) |
| SQL 실행(D-050) | upsert·닫기 · `revision_chain` · 이웃·경로 SQL을 PostgreSQL 서비스 컨테이너에서(마커 `pg`, 어댑터 `rqa_common/adapters/pg_local.py`, AWS 호출 0) | PR CI 잡 `pg` |
| 배포 뒤 스모크 | Aurora `rqa_test` 스키마에서 같은 SQL 1회 | 사람 PC |

- 시점 픽스처 한 벌 `tests/fixtures/kg_temporal/`(직접 쓴 짧은 글): v1·v3 뒤 v2 삽입 · 한 조만 늦게 시행 · 삭제 뒤 부활 · 같은 날 `.r2` · 시행 전 선수집 · 폐지·대체 · 번호 밀림 · 재파싱으로 키가 바뀜. P05·P06·Q08·Q09·Q10이 같은 벌을 쓴다.

## 14. 3차와 실험

받은 14 §1·§2·§3 · 받은 08 "3차". 3차는 Q19 다음이고 실험의 정본은 `17-experiments.md`다.

| ID | 무엇 | 끝났다는 증거 | 의존 |
| --- | --- | --- | --- |
| R09 | `EQUIVALENT_TO` 간선: 기관 간 같은 주제 규정 연결(규칙 + 사람). Regulation → Regulation, 확신 0.75 | 표본 20쌍 정밀도 기록 뒤 `enabled` 결정(13.2절) | Q10 |
| R10 | 그래프 실행별 되돌리기(11.3절 스냅샷의 차이로) · 정정 알림. 다시 잇기·구간 닫기는 Q09로 옮겼다(D-076) | 일부러 넣은 잘못된 판을 되돌림 → 사슬이 원래대로, 정정 메일 1통 | Q09 · Q10 |
| X21 | AWS Context(컨텍스트 그래프)를 YAML TBox·`topics.yaml`과 비교 | 작업 로그 한 줄 | 조건부 |
| X29 | LightRAG · HippoRAG식 그래프 퍼뜨리기 · Apache AGE · GraphRAG와 그래프 검색 비교 | 작업 로그 한 줄 | 조건부 |
| X41 | Topic 경유 대 `ABOUT` 필터 대 기관별 검색(표본) | 작업 로그 한 줄 | Q10(KG-11 표본) · Q13 · Q16. 시점은 Q19 뒤 |
| X43 | 벡터 결과에서 1홉 그래프 확장 | 작업 로그 한 줄 | Q10 U2(`REFERENCES` `enabled`) · Q11 · Q16. 시점은 Q19 뒤 |

- 실험은 본 구성을 바꾸지 않고 설정·어댑터 하나만 바꿔 같은 골든셋으로 비교한다.
- R01(후보 탐색)은 `topics.yaml` 관련도를 쓴다. 그래서 R01은 Q10 U3에 의존한다(D-102).

## 15. 결정 반영

| D | 무엇 | 확정값 | 반영한 절 |
| --- | --- | --- | --- |
| D-030 | 발행 기관과 관할 묶음 | `Agency`·`ISSUED_BY`는 `issuer`로 만든다. `Agency:LAW` 없음. 관할 묶음은 `config/agency_groups.yaml` | 2.1 · 4.3 · 7.2 |
| D-043 | `open_no_start`의 `valid_from` | 센티널 `10000101`. 정렬·끝 계산·불변식은 `version_id` 날짜로 | 6 · 10.1 |
| D-044 | 문서 단위 재계산과 닫기 | P05부터. 닫히는 행이 50%를 넘으면 검토 `rules_mismatch` | 5 · 11.1 |
| D-045 | 폐지·대체 문서 | B안: Regulation `props`·`REPLACES`·`notices[]`. `doc_status` 값은 `rqa_common` 함수 하나. A안도 채택(D-099) | 4.2 · 8.2 · 12 |
| D-046 | 1차 TBox 범위 | `kg/ids.py` 상수 + 최소 검사 4항목. YAML 4종은 Q10 | 5 · 11.1 |
| D-047 | 존재표 `run_id` | 적재 실행 ID | 11.2 |
| D-048 | 위치형 키의 규칙 짝 | `key_stability`(P05 표시만) · 글자 3-gram Jaccard 0.3 미만이면 `confidence = 0.6` + `props.sim`은 Q08(D-103 보정) | 4.3 · 4.4 |
| D-050 | SQL 테스트 자리 | PR CI의 PostgreSQL 서비스 컨테이너(마커 `pg`) | 13.3 |
| D-055 | 현행 `valid_to` 표기 | 도구 출력은 `"9999-12-31"`, DB는 `99991231` | 6 |
| D-076 | 무효화 뒤 다시 잇기 · 줄어듦 가드 | 다시 잇기와 가드는 Q09(KG-09가 그래프로 넓힘). 가드는 max(10%, 5행), 해제는 `--allow_shrink` | 11.1 · 13.1 · 14 |
| D-077 | `ABOUT` 승계와 모델 | 같은 본문은 승계 · 판정 파일 `kg/judgement/` · 제안 Haiku · 검증 Sonnet. Q10은 표본 범위만, Opus 감사·재판정·다시 싣기는 X41(D-103 보정) | 4.1 · 9 · 13.1 |
| D-078 | 검토 "틀림" 간선 | 지우지 않고 닫는다(`in_source = false` + `human_rejected`) | 4.1 · 5 · 9 |
| D-079 | 존재표 읽는 방식 | S3 + TTL 300초 + 번들 사본, 키 하나의 읽기 권한 | 11.2 |
| D-080 | 시점 규칙 | 시점 없는 노드 값 · `asOf` 4값 · `REFERENCES` 도착점 순서 | 2.1 · 2.2 · 8.2 · 9 |
| D-081 | `draft` 간선 · `revision_chain` 조건 · 재판정 · 가드 예외 | `draft`는 탐색·지도·수에서 제외 · 사슬은 `in_source AND NOT draft`와 끝점 상태 · `prompt_version`이 바뀌면 `UNSURE`·`WRONG`만 · 직전 존재표가 없으면 가드 건너뜀 | 1 · 6 · 9 · 11 |
| D-092 | 보강안 GR-02·10·11·36 | 조항 단위 구간 · 중복 접기 · 시작점 조회 경로 · 구조 검사와 순차 표본 | 6 · 8.2 · 10.2 · 10.3 · 13.2 |
| D-019 | 재검토에서 더한 것 | `kg.lint` · 스냅샷 반출 · `steps[].pair_method`·`skipped` · 존재표 `degree_max` · Q10 Unit 3개 · 시점 픽스처 | 6 · 7.5 · 11.2 · 11.3 · 13 |
| D-099 | 폐지 문서의 판·조항 | KB 사이드카·`meta.clause`·`kg.node`에서 `final` + `valid_to` = 폐지일. `withdrawn`은 레지스트리 DOC·LATEST와 Regulation `props.lifecycle`에만. `notices[]`·`replaces`는 함께 쓴다 | 4.2 · 5 · 8.2 · 10.1 |
| D-100 | 모델 ID의 정본 | `config/models.yaml`. SSM `/rqa/models/*`는 배포 때 그 값으로 만든다 | 9 |
| D-102 | 정합성 보정 | `window_conflict`는 Q10만 · `kg.judgement`는 Q10만 씀(Q01은 쓰지 않음) · PI-06은 KG-02·KG-03을 가리킴 · 1차 `notices[]` 원천은 `kg` Regulation `props` + `meta.clause` · `presence.json` `schema_version` `"1.0"`과 스키마 파일 · `rqa-glue-kg-propose`는 Q10 U3 · `VALID_FROM_TIMELESS = 0` · 탐색 상한은 `kg_schema.yaml` · R01은 Q10 U3에 의존 | 머리 · 2.1 · 4.1 · 9 · 10.1 · 11 · 12 · 13.1 · 14 |
| D-151 | 판 구간 상태 정의 | `conflict`·`same_date_review` 조건, 상태만 바꾸고 `window_conflict` 한 줄 | 10.1 |
| D-152 | 인용 예약 변수 | `{law_source}`·`{law_doc_id}`는 `reg_vocab` 법 이름 행 + `sources.yaml` 문서 행 | 7.4 |
| D-153 | Q10 구현 값 | 간선 upsert의 `draft`·`l3_status` · 깊이 상한은 TBox `defaults`만 · kg-propose SF 자리·인자·예산 · 표본 스크립트 `eval/kg_sample.py` | 5 · 9 · 13.2 |
| D-103 | 과도 정리 | 위치형 키 유사도 검사는 Q08 · `ABOUT`은 표본 범위만(전체 적용·Opus 감사·재판정·다시 싣기는 X41) · `Topic` 지나가기는 X41 전까지 없음 | 2.1 · 4.4 · 8.1 · 9 · 11.3 · 13.1 |

- 남은 사람 결정: 없음.

## 받은 설계와 다른 곳

| 항목 | 받은 문서 | 기준선 | 이유 |
| --- | --- | --- | --- |
| 문서 구성 | "1차 절"·"2차 절"로 나눔 | 주제별 절 + `[1차]`·`[2차]`·`[3차]`와 작업 ID | 1차·2차는 만드는 순서이고 최종 상태는 2차(받은 13 §4) |
| 구현 단위 | G1~G12가 PR 하나씩 | 구현 조각 KG-01~KG-12로 부르고 작업 ID(P05·P06·Q10)에 묶음. Q10은 Unit 3개 | `00-conventions.md`(D-020), `CONTRIBUTING.md` |
| 닫기 시점 | 닫기는 2차 게이트. 1차 `in_source = true` 고정 | P05부터 문서 단위 재계산 + 닫기 | 1차 수용 기준(과거판 삽입 뒤 사슬)이 닫기 없이는 성립하지 않는다(D-044) |
| 최소 검사 | 3항목 | 4항목(`evidence` 빈 값 추가) | 규칙 간선의 `evidence`가 고정 문자열이라 비용이 없다(D-046) |
| upsert SET | 노드·간선 공용 목록(`doc_status` 포함) | 테이블별 목록. `in_source`·`confidence`·`evidence` 포함 | 간선에는 `doc_status`가 없고, 닫힌 행이 다시 열려야 한다 |
| `SUPERSEDES` 짝 | 바로 앞 `final` 판의 조항 | 같은 키가 있는 가장 가까운 앞 `final` 판 + `props.skipped` | 삭제 뒤 부활·파싱 누락에서 사슬이 끊긴다 |
| 규칙 간선 확신 | 같은 `clause_key`면 0.95 | Q08부터 위치형 키는 유사도 0.3 미만이면 0.6(P05는 `key_stability` 표시만) | 번호가 밀린 개정에서 무관한 문단이 이어진다(D-048 · D-103) |
| `revision_chain` SQL | 시작점은 `kg.node`의 `props->>` 등호 · 마지막 조인에 `in_source` 없음 · `valid_from` 정렬 · 순환 방지 없음 | 시작점은 `meta.clause` · 간선과 끝점 상태 조건 · `depth` 정렬 · 경로 배열 · 출력에 `edge_confidence`·`version_label`·`published_at` | 닫힌·`draft` 간선과 무효 판이 섞이고 계약 출력 칸이 비었다(D-081 · D-092) |
| 깊이 상한 이름 | 사슬 상한도 `hopLimit`(20) | `revisionMaxDepth`(20)와 `hopLimit`(4)을 나눔 | 같은 이름에 값이 둘이었다 |
| `revision_chain` 코드 자리 | `tools/graph/revision_chain.py` | `tools/graph/impl.py` | 받은 09·04 계약 쪽 이름으로 통일 |
| 픽스처 DB | Aurora `rqa_test` 스키마 | PR CI의 PostgreSQL 컨테이너. Aurora는 배포 뒤 스모크 | 에이전트와 CI는 AWS를 부르지 않는다(D-050) |
| `Agency` idRule | `Agency:{source}` | `Agency:{code}`, code = `issuer` | `source`는 수집 경로다(D-030) |
| `Topic` 쓰임 | transit · terminal | anchor · terminal. 지나가기(transit)는 X41 결과 뒤 | 주제에서 시작하는 조회가 필요하고, 경유의 이득은 실험 전에는 모른다(D-103) |
| 공통 WHERE | `final`·`in_source`·구간을 모든 SQL에 항상 | 모드 4개(`at`·`upto`·`status`·`anchor`) + 간선 `asOf` 4값 + 시점 없는 노드 값 | 받은 대로면 `Topic`·`Agency`와 `SUPERSEDES`·`REPLACES` 조회가 구조적으로 0건이다(D-080) |
| `REFERENCES` 도착 판 | 규칙 없음 | 도착점 순서 + `dst_clause_key`로 조회 때 다시 고름 | 대상이 개정되면 0건이 된다(D-080) |
| 검토 "틀림" | 삭제 | 닫기 + `human_rejected` | `rqa_etl`에 DELETE가 없다(D-078) |
| `kg.judgement` 재판정 | 같은 쌍은 다시 묻지 않음 | `prompt_version`이 바뀌면 `UNSURE`·`WRONG`만 다시 묻고 덮어씀. `subject`는 본문 단위 | 프롬프트를 고친 뒤 다시 판정할 길이 없었다(D-077 · D-081) |
| 검증 모델 | 제안 Haiku 5.5 · 검증 Opus 5.5 | 제안 Haiku · 검증 Sonnet · 사람 표본 확인. Opus 감사는 X41 | 받은 13 §8(Haiku 위주, Opus는 골든셋 실행 때만)(D-077 · D-103) |
| `draft` 간선 | 거르는 조건 없음 | 탐색·지도·존재표 수에서 제외 | 검증을 통과하지 못한 간선이 답에 섞인다(D-081) |
| 줄어듦 가드 | 10% | max(10%, 5행) · 첫 적재 건너뜀 · `--allow_shrink` | 표본이 작으면 몇 행에 걸리고 풀 절차가 없었다(D-076 · D-081) |
| 존재표 | `run_id` 예 `collect-…` · 시작 때 읽음 · 키 4개 | 적재 실행 ID · TTL 캐시 · 선택 키 4개 · `schema_version` 문자열 `"1.0"` | 쓰는 주체가 적재이고 떠 있는 동안 지도가 낡는다(D-047 · D-079) |
| TBox YAML 형식 | 예만 있음(`effective_override: date?`는 따옴표 없음, `confidence: {rule, llm_pair}`, `{doc_key}`) | 닫힌 스키마(타입은 따옴표, `confidence: {min, max}`, `source`·`asOf`·`gate`·`props` 키, `{self_doc_id}`) + `kg.lint` | 받은 예는 PyYAML 6.0.3에서 파싱 오류이고 구현자가 지어낼 칸이 많았다 |
| 폐지 문서 상태 | 받은 07 §10: 폐지 판은 `doc_status = withdrawn` | 판·조항은 `final` + `valid_to` = 폐지일, `withdrawn`은 레지스트리·Regulation `props.lifecycle`에만 | 폐지 전 시점 질의를 그 판 본문으로 답한다. 값 규칙 변경이라 사람이 승인했다(D-099, `05-contracts.md` 장부) |
| 날짜 표기 | "2차(12/7 표본 결정)", `presence.json` 예의 날짜 | "Q10에서 표본으로 결정", 예 날짜는 기준일 | 받은 13 §1, `AGENTS.md` 4절 |
| 3차 | "3차 (이름만)" | R09·R10 + 실험 | 받은 14 §1·§2 |
| 실행 주체 | 나누지 않음 | 에이전트는 코드·단위 테스트·`cdk synth`까지. 적재·kg-propose 실행·표본 대조는 사람 | `AGENTS.md` 7절 |

## 확인 필요

| 무엇 | 언제(작업 ID) | 어떻게 |
| --- | --- | --- |
| 표본에 같은 문서의 개정 전후 판 쌍이 있는지 | P05 배포 뒤 | 레지스트리에서 판 2개 이상인 문서를 센다. 없으면 `SUPERSEDES`가 0이라 픽스처로만 검증하고 `HANDOFF.md`에 올린다 |
| `BatchExecuteStatement` 묶음 크기 200과 요청 크기 한도 · Glue Python Shell의 Python 버전(3.9 문법 전제) | P05 첫 적재 | 사람이 첫 적재와 Glue 문서로 확인(받은 판단 C3) |
| CI의 PostgreSQL과 Aurora PostgreSQL의 차이(재귀 항의 배열 순환 방지, `props @>`의 GIN 사용) | P06 배포 뒤 | Aurora `rqa_test`에서 같은 SQL 1회 + 실행 계획 1회 |
| 실제 수: 판 수가 20을 넘는 문서 · `Agency`·`Topic`의 `degree_max` · 줄어듦 10%가 맞는지 | Q10 적재 뒤 | 존재표와 SQL 집계. 시작값을 바꾸면 작업 로그에 남긴다 |
| 법령 API의 폐지·대체 필드 이름 | Q10 U1 | 응답 1건으로 확인. 없으면 `sources.yaml`의 `replaces`만 쓴다 |
| 표본의 인용 단위 분포(조·§·장)와 문서를 넘는 인용 수 | Q10 U2 | 표본 20건 집계. 상위 단위 인용이 20% 이상이면 미룬 "하위 조항으로 펴기"를 다시 본다 |
| kg-propose: 서울의 배치 추론 지원 · 단가 · 표본 실행 비용(전수 비용은 X41 전) | Q10 U3 실행 전 | 콘솔·요금 페이지(H-21) |
| `REFERENCES`·`ABOUT` 표본 대조 | Q10 U2·U3 | 사람이 원문과 대조(H-45). Opus 감사는 X41 |
| 도구 Lambda·Runtime의 존재표 읽기 지연과 TTL 300초가 맞는지 | Q13 | 배포 뒤 로그 |

## 수용 기준

[1차]

- [ ] (P05) `tests/unit/test_kg_ids.py`가 2.1절·3절의 예 ID를 글자 그대로 재현하고, 모든 노드 ID가 규칙과 글자 하나까지 같다(2차 idRule 테스트를 미리 통과할 꼴).
- [ ] (P05) 빌더 테스트가 `tests/fixtures/kg_temporal/` 전부에서 통과하고 끊긴 간선·중복 ID·enum 밖 값·빈 `evidence`가 0이다.
- [ ] (P05) 같은 매니페스트로 두 번 적재해도 노드·간선 수와 ID가 그대로다(가짜 Data API 어댑터 + `pg` 테스트).
- [ ] (P05) v1·v3 뒤 v2를 넣으면 옛 v3 → v1 간선이 닫히고 `SUPERSEDES`가 판 순서로 다시 이어진다. 재파싱으로 사라진 조항 노드가 닫힌다.
- [ ] (P05) 판·조항·사슬 불변식(10.3절) 테스트가 있고, 위치형 키 간선에 `props.key_stability`가 있다.
- [ ] (P05) 폐지 문서 픽스처에서 판·조항이 `final`이고 `valid_to` = 폐지일이며, Regulation `props.lifecycle = withdrawn`이다(D-099).
- [ ] (P05) `kg/presence.json`이 적재마다 다시 쓰이고 DB 행 수와 같다(단위 테스트는 빌더 수와 대조, DB 대조는 사람이 배포 뒤).
- [ ] (P06) `pg` 테스트에서 `revision_chain`이 판 2개 이상을 옛 판 → 새 판 순으로 돌려주고(단계 S5), 닫힌·`draft` 간선과 무효 판을 지나지 않으며, 0건이면 `not_confirmed = true`다.
- [ ] (P06) `steps[]`가 `05-contracts.md` 8.2절 스키마를 통과한다(`doc_status`·`edge_confidence`·`is_current` 포함).

[2차]

- [ ] (Q08) Glue 2종(abox-load · curated-build)으로 나눈 결과가 `rqa-load`와 같다(지문 대조). Map B 짝 `SUPERSEDES`가 4.3절 값으로 들어가고 노드당 나가는 간선이 1개 이하다. 번호가 밀린 판 쌍 픽스처에서 무관한 짝에 0.95가 없다(D-103).
- [ ] (Q09) 무효화 뒤 사슬이 남은 판끼리 다시 이어지고, 줄어듦 가드가 `--allow_shrink` 없이 큰 감소를 막는다.
- [ ] (Q10 U1) `python -m kg.lint`가 통과하고, abox-load가 TBox 게이트(위반 0건)와 줄어듦 가드를 통과해야 쓰며, 사라진 행은 지우지 않고 닫는다.
- [ ] (Q10 U1) 그래프 지도에는 실제 행이 있는 라벨·간선과 실제 속성 이름만 나온다(`presence.json`). `draft` 간선은 세지 않는다.
- [ ] (Q10 U1) 1차에 만든 노드·간선 ID가 `kg_schema.yaml` idRule로 다시 만든 ID와 모두 같다.
- [ ] (Q10 U1) 어긋남 검사가 통과하고, 모든 그래프 SQL의 노드 별칭에 공통 WHERE 모드가 있으며 매개변수만 쓴다. `pg` 테스트에서 오늘 기준 `SUPERSEDES` 이웃과 `Topic` 이웃이 0건이 아니다.
- [ ] (Q10 U2·U3) `REFERENCES`·`ABOUT` 표본 판정(13.2절) 수치와 포함 여부(`enabled`)가 작업 로그에 있고, 모델 판정이 `kg.judgement`와 `kg/judgement/`에 남아 같은 쌍을 다시 묻지 않는다. 본문이 같은 새 판은 LLM 호출 없이 승계된다. `ABOUT`은 표본 문서에만 있다(D-103).
- [ ] (Q13) 그래프 도구 5종이 정상 1회·0건 1회 응답을 내고 `depth = 3`은 거부된다.
- [ ] (Q16) 평가 보고서에 그래프 인용률·관계 사용률·탐색 토큰 비율이 나온다.

[3차]

- [ ] (R09) `EQUIVALENT_TO` 표본 20쌍 정밀도가 기록되고 `enabled`가 정해졌다.
- [ ] (R10) 일부러 넣은 잘못된 실행을 되돌리면 사슬이 원래대로 돌아오고 정정 메일이 1통 간다.
