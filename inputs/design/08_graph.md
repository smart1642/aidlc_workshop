# 08 그래프 (kg) — 요소별 설계

한 줄 목적: 규정·판·조항을 Aurora `kg.node`·`kg.edge`에 규칙으로 잇고, 1차에 만든 행이 2차 TBox·도구에서 그대로 쓰이게 ID를 처음부터 고정한다.

| 이 문서로 정하는 것 | 정하지 않는 것 (정본) |
|---|---|
| 노드·간선 ID 규칙, 1차 최소 그래프(테이블 2개·간선 3종)와 적재 절차, `revision_chain`이 쓰는 SQL 모양, 2차 YAML 4종 형식, `tbox.py`·`graph_sql.py` 함수, 노드 6·간선 9, 유효 구간·`window_state`, 간선 만드는 절차, abox-load 게이트, `presence.json` | `kg.*` DDL(03), 도구 입출력 스키마(04·09), Glue·SF 배치(07), CDK(05) |

- 관련 결정: 그래프-R1~R7, 검색-R6, 적재-R7·R11, 에이전트-R18.
- 먼저 읽을 문서: `_brief.md` 3·4절 → `07_parse_ingest.md` §9·§10 → `03_data_model.md`(kg 스키마) → 이 문서 → `09_tools_agent.md`.
- 표기: `(확인)` 원문, `(제안)` 이 문서가 정함, `(확인 필요)`, 숫자는 `시작값(추정)`.

---

## 0. 한눈에

```
[1차] Regulation ─HAS_VERSION→ RegulationVersion ─HAS_CLAUSE→ Clause
      Clause ─SUPERSEDES→ Clause(옛, 같은 clause_key)
      도구 1개: revision_chain (재귀 CTE) · kg/presence.json(행 수)
[2차] + Agency·Topic·ExternalRef 노드, ISSUED_BY·REPLACES·REFERENCES·ABOUT 간선, 판→판 SUPERSEDES
      + kg/*.yaml TBox · tbox.py 지도 · graph_sql.py · 그래프 도구 5종 · 게이트 전부
[3차] EQUIVALENT_TO · 실행별 되돌리기
```

원칙(그래프-R1, 확인): GraphRAG는 직접 구현한다(Neptune·KB GraphRAG·OWL 안 씀). 노드 ID는 idRule로만 만들고 모델이 ID를 만들지 않는다. 모델은 SQL을 쓰지 않는다.

---

# 1차 절

## 1. ID 규칙 — 1차부터 2차와 같게 [1차]

| 대상 | ID 규칙 (idRule) | 예 | 1차 |
|---|---|---|---|
| Agency | `Agency:{source}` | `Agency:MFDS` | 2차 |
| Regulation | `Regulation:{doc_id}` (`@`·공백 금지) | `Regulation:MFDS-GMP-REG` | O |
| RegulationVersion | `RegulationVersion:{doc_id}@{version_id}` | `RegulationVersion:21CFR211@2026-03-01` | O |
| Clause | `Clause:{clause_ver_id}` = `Clause:{clause_key}@{version_id}` | `Clause:FDA/21CFR211/211.100(a)@2026-03-01` | O |
| Topic | `Topic:{slug}` (`topics.yaml` id) | `Topic:contamination_control` | 2차 |
| ExternalRef | `ExternalRef:{sha256(정규화 인용)[:16]}` | — | 2차 |
| 간선 | `E:{sha256(label + "|" + src + "|" + dst + "|" + source)[:32]}` (바뀌지 않는 컬럼만, 그래프-R7) (제안: 접두·길이) | `E:3fa1…` | O |

- `doc_id`·`clause_key`·`version_id` 규칙은 06 §1-2·§8, 07 §4 그대로.
- 1차 코드: `kg/ids.py` (제안) — `regulation_id(doc_id)`, `version_id_node(doc_id, version_id)`, `clause_node_id(clause_ver_id)`, `edge_id(label, src, dst, source)` 순수 함수 + 라벨 상수. 2차에 `kg_schema.yaml`의 idRule과 같은지 단위 테스트로 묶는다(코드 다시 쓰지 않음).

## 2. 테이블 2개 [1차] (DDL 정본 03)

1차도 2차 DDL 그대로 만든다(칸을 나중에 더하지 않게). 1차에서 채우는 칸만 표시.

```
kg.node (id text PK, label text, props jsonb, valid_from int, valid_to int, doc_status text,
         in_source bool, first_seen_at timestamptz, last_seen_at timestamptz, run_id text)
kg.edge (id text PK, label text, src text, dst text, props jsonb, how text, source text,
         confidence real, evidence text, draft bool, l3_status text,
         valid_from int, valid_to int, in_source bool, first_seen_at timestamptz, last_seen_at timestamptz, run_id text)
-- 인덱스: node(label) · edge(src,label) · edge(dst,label) · node USING GIN(props)
```

### 2-1. 노드 3종 (1차)

| label | `props` | `valid_from`·`valid_to` | `doc_status` |
|---|---|---|---|
| `Regulation` | `doc_id, source, title, kind, doc_type, lang, source_keys[]`(같은 규정이 다른 `site_code`로 두 번 들어오면 노드 하나 + 코드 모음, 그래프-R4) | 첫 판 `valid_from` ~ `99991231`(폐지면 폐지일) | 문서 상태(`final`·`withdrawn`) |
| `RegulationVersion` | `doc_id, version_id, version_label, version_basis, valid_from_basis, published_at, effective_at, file_sha, parsed_prefix, window_state` | 07 §10 판 구간 | 판 `doc_status` |
| `Clause` | `clause_key, clause_ver_id, doc_id, version_id, number, title, section_path[], text_sha, file_sha, effective_override, is_deleted, window_state` | 07 §10 조항 구간 | 판 `doc_status` |

- 본문(`text`)은 노드에 넣지 않는다 → `meta.clause`(07 §9). 1차 `in_source = true` 고정.

### 2-2. 간선 3종 (1차)

| label | src → dst | 만드는 규칙 | `how` | `source` | `confidence` | `evidence` | `props` |
|---|---|---|---|---|---|---|---|
| `HAS_VERSION` | Regulation → RegulationVersion | 레지스트리 판 목록 | `rule` | `registry` | 0.95 | `"registry:VER"` | `{}` |
| `HAS_CLAUSE` | RegulationVersion → Clause | `clauses.json` | `rule` | `clauses` | 0.95 | `"clauses.json"` | `{order}` |
| `SUPERSEDES` | Clause(새) → Clause(옛) | 같은 `clause_key`가 두 판에 모두 있을 때, 바로 앞 `final` 판의 조항에 | `rule` | `clauses` | 0.95 | `"rule:same_clause_key"` | `{from_ver, to_ver, same_text}` |

- `same_text = (새.text_sha == 옛.text_sha)` (제안) — 1차에는 `meta.clause_change`가 없으므로 `revision_chain`이 이 값으로 `modified`·`unchanged`를 계산한다.
- 번호가 바뀐 조항 짝짓기(유사도·LLM)는 2차 Map B 결과로(SUPERSEDES `how = llm`, `source = llm`, confidence 0.75).
- `how`·`source` 값은 03 §3.5 제안 값(`rule`·`llm` / `registry`·`clauses`·`cite_patterns`·`llm`)을 쓴다. `source`는 간선 ID 해시에 들어가므로 1차·2차에 같은 값을 유지한다(Map B 짝은 `source = llm`이라 규칙 간선과 ID가 갈림).
- 판→판 SUPERSEDES는 2차(03 §3.5 범위 따름).
- 간선 `valid_from`·`valid_to` = 새 쪽 끝점의 구간. `draft = false`, `l3_status = null`.
- 판 순서는 들어온 순서가 아니라 판 날짜 순(과거판을 나중에 넣어도 사슬이 맞게, 수집-R6).
- 전제: 표본에 같은 문서의 개정 전후 판 쌍이 있어야 SUPERSEDES가 생긴다(확인).

## 3. 적재 절차 (Glue `rqa-load` 안, `glue/abox_load.py`) [1차]

| # | 단계 | 규칙 |
|---|---|---|
| 1 | 대상 | 이번 실행에 판이 들어온 문서 전체(새 판 + 같은 문서의 기존 판) |
| 2 | 노드 만들기 | 레지스트리 판 목록 + 각 판 `clauses.json` → 노드 행 목록(메모리) |
| 3 | 간선 만들기 | §2-2 규칙 → 간선 행 목록 |
| 4 | 최소 검사 | 끊긴 간선(끝점 노드 없음) 0, 같은 ID 중복 0, 라벨이 상수 목록 안. 어긋나면 그 문서만 적재 보류 + 검토 `tbox_violation` |
| 5 | upsert | `INSERT … ON CONFLICT (id) DO UPDATE SET props, valid_from, valid_to, doc_status, last_seen_at = now(), run_id` (`first_seen_at`은 처음만). Data API `BatchExecuteStatement` 묶음 크기 시작값 200(추정) |
| 6 | 대조 | 문서별 노드·간선 수가 2·3단계 목록 수와 같은지 → 다르면 실패(로그) |
| 7 | 존재표 | 라벨·간선별 전체 행 수(`in_source` · `doc_status='final'`)를 `kg/presence.json`에(§10-1 형식, 1차는 `nodes`·`edges`만). 03 §1이 1차에 둠 |

- 시크릿 `rqa/aurora-etl`(kg·meta 쓰기). 노드·간선 수는 `staging/load/…/summary.json`에.

## 4. `revision_chain` SQL 모양 [1차]

도구 입출력은 09. 여기서는 SQL만. 파라미터는 Data API 이름 파라미터(`:clause_key`, `:as_of`).

```sql
-- 1) 시작점: as_of에 유효한 조항(없으면 가장 가까운 앞 판)
WITH RECURSIVE start AS (
  SELECT n.id
  FROM kg.node n
  WHERE n.label = 'Clause'
    AND n.props->>'clause_key' = :clause_key
    AND n.doc_status = 'final' AND n.in_source
    AND n.valid_from <= :as_of
  ORDER BY n.valid_from DESC
  LIMIT 1
),
-- 2) SUPERSEDES를 옛 쪽으로 따라감(hopLimit 시작값 20, 판 수 상한)
chain(id, depth) AS (
  SELECT id, 0 FROM start
  UNION ALL
  SELECT e.dst, c.depth + 1
  FROM chain c
  JOIN kg.edge e ON e.src = c.id AND e.label = 'SUPERSEDES' AND e.in_source
  WHERE c.depth < 20
)
SELECT n.id, n.props->>'version_id' AS version_id, n.valid_from, n.valid_to,
       n.props->>'text_sha' AS text_sha, n.props->>'window_state' AS window_state,
       e.props->>'same_text' AS same_text_as_prev, c.depth
FROM chain c
JOIN kg.node n ON n.id = c.id AND n.doc_status = 'final'
LEFT JOIN kg.edge e ON e.src = c.id AND e.label = 'SUPERSEDES'
ORDER BY n.valid_from;
```

- 변경 종류 계산(1차, 04 §9.1): 첫 판 `first`, `same_text = false` → `modified`, `true` → `unchanged`(저장 안 하고 계산). `added`·`deleted`·`renumbered`와 `change_class`·`summary`는 2차(`meta.clause_change`).
- 공통 조건(`doc_status = 'final'`, `in_source`, 구간)을 항상 붙인다(검색-R6). 1차는 도구 함수 안에 고정 문자열, 2차에 `graph_sql.py`로 옮긴다.

## 1차 구현 순서 (PR 단위)

| PR | 내용 | 의존 |
|---|---|---|
| G1 | `kg/ids.py` + `tests/unit/test_kg_ids.py`(브리프 예 ID 재현) | 07 §4 |
| G2 | `glue/abox_load.py`의 노드·간선 빌더(순수 함수) + 테스트(판 3개 픽스처: 추가·수정·삭제·같은 본문) | G1 |
| G3 | upsert·대조(Data API) | 03 DDL |
| G4 | `revision_chain` SQL을 `tools/graph/revision_chain.py`(09에서 씀) + 픽스처 DB 테스트(`rqa_test` 스키마) | G3 |

## 1차 끝났다는 증거 (수용 기준)

- [ ] 개정 전후 판이 있는 문서 1개 이상에서 `revision_chain`이 판 2개 이상을 날짜 순으로 돌려준다(S5).
- [ ] 같은 매니페스트로 두 번 적재해도 노드·간선 수와 ID가 그대로다.
- [ ] 과거판을 나중에 넣어도 SUPERSEDES가 판 날짜 순으로 다시 이어진다.
- [ ] `kg/presence.json`이 적재마다 다시 쓰이고 DB 행 수와 같다.
- [ ] 끊긴 간선·중복 ID가 0이다.
- [ ] 모든 노드 ID가 §1 규칙과 글자 하나까지 같다(2차 `kg_schema.yaml` idRule 테스트를 미리 통과할 수 있는 꼴).

---

# 2차 절

## 5. 노드 6 · 간선 9 [2차] (그래프-R4)

| 노드 | 쓰임(use) | 2차 |
|---|---|---|
| Agency | anchor만(경유 금지: 1홉 이웃 200 초과) | O |
| Regulation | anchor · terminal | (1차) |
| RegulationVersion | terminal | (1차) |
| Clause | anchor · transit · terminal | (1차) |
| Topic | transit · terminal | ABOUT과 함께 |
| ExternalRef | terminal | REFERENCES와 함께 |

| 간선 | 출발 → 도착 | 만드는 법 | 확신 | 단계 |
|---|---|---|---|---|
| HAS_VERSION | Regulation → RegulationVersion | 규칙(레지스트리) | 0.95 | 1차 |
| HAS_CLAUSE | RegulationVersion → Clause | 규칙(clauses.json) | 0.95 | 1차 |
| SUPERSEDES | Clause → Clause | 규칙 + Map B 짝짓기 | 규칙 0.95 · LLM 짝 0.75 | 1차(규칙) · 2차(짝) |
| SUPERSEDES | RegulationVersion → RegulationVersion | 규칙(판 순서), `conflict` 표시 | 0.95 | 2차 |
| REPLACES | Regulation → Regulation | 규칙(폐지·대체 표기) | 0.95 | 2차 |
| ISSUED_BY | Regulation → Agency | 규칙(`sources.yaml`) | 0.95 | 2차 |
| REFERENCES | Clause → Clause · ExternalRef | `cite_patterns.yaml` 정규식, 해석 실패는 ExternalRef | 0.7~0.95 | 2차(12/7 표본 결정) |
| ABOUT | Clause → Topic | LLM 제안 → 다른 모델(Opus 5.5) 검증 | CORRECT 0.8 · UNSURE 0.5(draft) | 2차(12/7 표본 결정) |
| EQUIVALENT_TO | Regulation → Regulation | 규칙·사람 | 0.75 | 3차 |

- 포함 기준 시작값(추정): REFERENCES 표본 20건 해석 성공률·정밀도 ≥ 0.9, ABOUT 표본 정밀도 ≥ 0.8. 못 미치면 `enabled: false`(지도·도구에서 숨김).
- 쓰지 않음: SAME_TOPIC(ABOUT으로 같은 주제를 거쳐 연결).

## 6. YAML 4종 형식 [2차] (Git 정본 `kg/`)

### 6-1. `kg/kg_schema.yaml` (TBox, 제안 형식)

```yaml
version: 1
defaults: {hopLimit: 4, transitMaxDegree: 200}
nodes:
  Clause:
    idRule: "Clause:{clause_key}@{version_id}"
    use: [anchor, transit, terminal]
    props: {clause_key: str, clause_ver_id: str, doc_id: str, version_id: str, number: str,
            title: str, section_path: list, text_sha: str, file_sha: str,
            effective_override: date?, window_state: enum(window_state)}
    time: {validFrom: valid_from, validTo: valid_to, windowState: window_state}
    enabled: true
    meaning: "조항 하나의 한 판"
edges:
  SUPERSEDES:
    from: [Clause, RegulationVersion]
    to:   [Clause, RegulationVersion]
    sameLabel: true            # 출발·도착 라벨이 같아야 함
    how: [rule, llm]
    confidence: {rule: 0.95, llm_pair: 0.75}
    evidence: required
    enabled: true
    meaning: "새 판이 옛 판을 대체"
enums:
  window_state: [closed, open, open_no_start, draft, conflict, same_date_review]
  doc_status: [draft, final, superseded, withdrawn, invalid]
```

### 6-2. `kg/reg_vocab.yaml` (이름표, 그래프-R7)

```yaml
- id: agency.mfds
  kind: agency            # agency | doc_type | regulation
  node: "Agency:MFDS"
  pref: {ko: 식품의약품안전처, en: MFDS}
  aliases: [식약처, MFDS, Ministry of Food and Drug Safety]
  reviewedAt: null        # 사람이 확인하면 날짜, 다시 돌려도 덮어쓰지 않음
- id: doctype.annex
  kind: doc_type
  aliases: [Annex, 별표, 부속서]
```
- 파이프라인은 표에 있는 행으로만 잇고, 없는 값은 대기열(`kg/staging/vocab_queue.jsonl`)로.

### 6-3. `kg/topics.yaml` (SKOS 형태, 20~30개)

```yaml
- id: contamination_control
  prefLabel: {ko: 오염 관리, en: Contamination control}
  altLabel: [교차 오염, cross-contamination]
  broader: production
  narrower: []
  scopeNote: "EU GMP Ch.5 · ICH Q7 §4 묶음"
```
- 샘플에 안 쓰이는 주제는 지운다(확인).

### 6-4. `kg/cite_patterns.yaml` (인용 규칙)

```yaml
- source: MFDS
  pattern: "제(?P<jo>\\d+)조(?:의(?P<ui>\\d+))?(?:제(?P<hang>\\d+)항)?"
  target: "MFDS/{doc_key}/제{jo}조{ui?의}"      # 같은 문서 안 인용
  confidence: 0.9
- source: FDA
  pattern: "§\\s*(?P<part>\\d+)\\.(?P<sec>\\d+)"
  target: "FDA/21CFR{part}/{part}.{sec}"
  confidence: 0.9
```
- 해석 실패 → `ExternalRef`(confidence·evidence 필수).

## 7. `tbox.py`·`graph_sql.py` [2차] (그래프-R1·R7)

| 함수 | 입력 → 출력 | 규칙 |
|---|---|---|
| `load(path="kg/") -> TBox` | YAML 4종 + `presence.json` | 스키마 검사, 실패 = 예외 |
| `summary() -> str` | 라우터 프롬프트용 그래프 지도 | 실제 행이 있고(`presence.json` > 0) `enabled`인 라벨·간선, 실제 속성 이름만 |
| `label_card(label) -> dict` | 속성·간선·뜻·시점 규칙 | `describe_graph` 도구가 씀 |
| `routes(from_label, to_label) -> list[Path]` | 가능한 경로 | 경유 금지(use, transitMaxDegree)·`hopLimit` 지킴 |
| `match_terms(text) -> list[(vocab_id, node_id)]` | 질문 속 기관·문서 종류 말 | `reg_vocab.yaml`로 먼저 풀고 LLM은 나머지만 |
| `id_for(label, **fields) -> str` | idRule로 ID | `kg/ids.py`와 같은 결과(테스트) |
| `NOT_CONFIRMED` | 상수 `"이번 그래프 조회로는 확인되지 않음"` | 0건과 "없다"를 구분 |

| `graph_sql.py` 함수 | 만드는 SQL |
|---|---|
| `common_where(alias, as_of)` | `{a}.doc_status = 'final' AND {a}.in_source AND {a}.valid_from <= :as_of AND {a}.valid_to > :as_of` — 모든 그래프·메타 SQL에 항상(검색-R6) |
| `neighbors_sql(node_id, rel_types, direction, depth≤2, as_of)` | `WITH RECURSIVE` |
| `path_sql(route, anchor_id, as_of)` | JOIN 사슬 |
| `revision_chain_sql(clause_key, as_of)` | §4 SQL(1차에서 옮겨 옴) |
| `find_anchor_sql(terms, label?)` | `props` GIN 조회 |

- 단위 테스트 필수(`kg/tests/`): 지도에 행 0 라벨이 안 나옴, 경유 금지 경로가 안 나옴, 모든 SQL에 공통 WHERE가 있음(문자열 검사), 매개변수만 씀.
- 짧은 탐색(≤4단계)은 SQL로, 그래프 알고리즘이 필요하면 도구 Lambda 안 NetworkX.

## 8. 간선 만드는 절차 [2차] (그래프-R6)

| 단계 | 규칙 |
|---|---|
| 규칙 | 정규식·같은 키·레지스트리로 확정되는 것(HAS_*, SUPERSEDES, REPLACES, ISSUED_BY, REFERENCES) |
| 모델 | 규칙이 못 정한 것만. 닫힌 목록(`topics.yaml` 주제, 규정 ID 목록)에서 고르기, 자유 생성 금지. Glue `rqa-glue-kg-propose`(Haiku 5.5, 배치, 조항 본문은 구분 태그 안 데이터) → `kg/staging/`, `kg/proposals/` |
| 검증 | 다른 호출(Opus 5.5)에 원문 + 연결 결과만 → `CORRECT`·`WRONG`·`UNSURE`. 확인 항목: "연결한 판 날짜가 원문보다 늦지 않은가", "넓은 이름을 좁힐 근거가 있는가" |
| 적재 | WRONG 버리고 판정만 남김 · UNSURE → `draft = true`, confidence 0.5, 검토 · CORRECT → 0.8, `source = llm`, `l3_status = auto_verified` |
| 사람 | 검토함 답 → 맞음은 draft 해제, 틀림은 삭제 |
| 기록 | 모든 판정 `kg.judgement(subject, object, kind, verdict, model, prompt_version, run_id, ts)` → 같은 쌍을 다시 묻지 않음 |
| 답에서 | confidence 0.8 미만 간선·판은 "가능성"으로만 |
| 프롬프트 | ABOUT 제안·검증은 `prompts/`에 명세(역할·입력·규칙·출력 JSON·금지) |

자동 vs 사람 승인(확인): 새 노드·규칙 간선 = 자동(TBox 통과 시), 주제 연결 = 이중 검증 통과분만 자동, 새 노드·관계 종류·주제 병합·TBox 위반·검증 탈락 = 사람. 승인 흐름: 검토함 YAML diff → 승인 → Git PR(`kg_schema.yaml`·`topics.yaml`) → 병합 = 승인 기록 → abox-load 재검증 모드.

## 9. 유효 구간·`window_state` 전부 [2차] (그래프-R5)

| 항목 | 규칙 |
|---|---|
| 시작·끝 | 07 §10 그대로(반열림, 현행 99991231) |
| `window_state` 6종 | `closed` · `open` · `open_no_start` · `draft` · `conflict`(날짜 순서와 현행 표시가 엇갈림) · `same_date_review`(같은 날 파일 둘) |
| 시점 질의 | `as_of` 지정 질의는 `window_state ∈ (closed, open)` + `version_basis ≠ collection`만. `open_no_start`는 오늘 기준 질의에서만 "시작일 모름 — 지금 유효". `conflict`는 구간을 쓰지 않고 검토 |
| 그날 판 없음 | 가장 가까운 앞 판 + "그날 판은 갖고 있지 않다"(`version_not_found` + 후보) |
| 어긋남 검사 | 같은 규정에서 구간이 겹치는 두 판 0 · `valid_to < valid_from` 0 · `closed` 판은 모두 SUPERSEDES 끝점이거나 REPLACES 대상 |

## 10. abox-load 게이트 [2차] (그래프-R7)

| 단계 | 하는 일 |
|---|---|
| TBox 검증 게이트 | 모르는 라벨·타입, 중복 ID, 끊긴 간선, enum 밖 값, evidence 없음 = 0. 막히면 적재 안 하고 검토(`tbox_violation`) |
| 줄어듦 가드 | 라벨·간선별로 직전보다 10% 넘게 줄면 적재 보류(시작값) |
| 업서트·대조 | 같은 ID 덮어쓰기(멱등), 개수가 준비 파일과 맞는지 대조 |
| 닫기 | 원천에서 사라진 행은 지우지 않고 `in_source = false` + `valid_to`. 대조가 맞은 뒤에 따로 |
| 존재표 | `kg/presence.json`에 `props`(실제 속성 이름)까지 채움(1차는 행 수만) |
| 되돌리기 | 3차 |

### 10-1. `kg/presence.json` (제안 형식)

```json
{"generated_at":"2026-12-07T09:00:00Z","run_id":"collect-…",
 "nodes":{"Regulation":21,"RegulationVersion":34,"Clause":1873,"Agency":7,"Topic":0,"ExternalRef":0},
 "edges":{"HAS_VERSION":34,"HAS_CLAUSE":1873,"SUPERSEDES":912,"ISSUED_BY":21,"REPLACES":0,"REFERENCES":0,"ABOUT":0},
 "props":{"Clause":["clause_key","number","title","…"]}}
```
- abox-load가 S3 `kg/presence.json`에 쓰고, 도구 Lambda·Runtime이 시작 때 읽어 `tbox.summary()`에 반영. 행 0 라벨·간선은 지도에서 빠진다.
- TBox 고칠 때 문턱(확인): 새 노드·간선은 질문·샘플 20% 이상에서 쓰일 때, 5~20% 보류, 95% 이상 빈 속성은 뺌.

## 2차 구현 순서 (PR 단위)

| PR | 내용 |
|---|---|
| G5 | `kg/kg_schema.yaml` + `tbox.load`·`id_for` + `kg/ids.py` 대조 테스트 |
| G6 | `graph_sql.py`(공통 WHERE·이웃·경로·`revision_chain` 이전) + 테스트 |
| G7 | `tbox.summary`·`label_card`·`routes`·`match_terms` + `reg_vocab.yaml` |
| G8 | Agency 노드·ISSUED_BY·REPLACES·판→판 SUPERSEDES 규칙 |
| G9 | abox-load 게이트(TBox·줄어듦·대조·닫기·presence) |
| G10 | `cite_patterns.yaml` + REFERENCES + 표본 20건 평가 |
| G11 | `topics.yaml` + kg-propose(ABOUT 제안·검증) + `kg.judgement` + 표본 20건 평가 |
| G12 | 유효 구간 6종·어긋남 검사 |

## 2차 끝났다는 증거 (수용 기준)

- [ ] abox-load가 TBox 게이트와 10% 줄어듦 가드를 통과해야 쓰고, 사라진 행은 지우지 않고 닫는다.
- [ ] 그래프 지도에는 실제 행이 있는 라벨·간선과 실제 속성 이름만 나온다(`presence.json`).
- [ ] 1차에 만든 노드·간선 ID가 `kg_schema.yaml` idRule로 다시 만든 ID와 모두 같다.
- [ ] REFERENCES·ABOUT 표본 평가 수치와 포함 여부(`enabled`)가 작업 로그에 있다.
- [ ] 어긋남 검사(구간 겹침 0, `valid_to < valid_from` 0)가 통과한다.
- [ ] 모든 그래프 SQL에 공통 WHERE가 붙어 있다(테스트).

## 3차 (이름만)

EQUIVALENT_TO · 실행별 차이로 되돌리기 · 무효화 때 SUPERSEDES 다시 잇기.
