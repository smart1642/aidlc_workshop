# 시점 픽스처 `kg_temporal` (KG-02 · PI-06)

직접 쓴 짧은 가짜 글이다(실제 규정 원문 아님). 파일 하나 = 경우 하나. `08-graph.md` 13.3절·`07-parse-ingest-kb.md` 10절의 경우를 모두 담는다. P05·P06·Q08·Q09·Q10이 같은 벌을 쓴다.

| 파일 | 경우 |
| --- | --- |
| `insert_middle.json` | v1·v3 뒤 v2 삽입(사슬이 판 순서로 다시 이어짐) |
| `late_clause.json` | 한 조만 늦게 시행(`effective_override`, 조항 단위 구간) |
| `delete_revive.json` | 삭제 뒤 부활(`skipped = 1`) |
| `same_day_r2.json` | 같은 날 `.r2` |
| `pre_collect.json` | 시행 전 선수집(시행일이 미래인 판) |
| `collection_basis.json` | 수집일 기준 판(`open_no_start`, 센티널 `10000101`) |
| `repealed.json` | 폐지·대체(판·조항 `final`, `valid_to` = 폐지일, `lifecycle = withdrawn`) |
| `renumbered.json` | 번호 밀림(`numbered`, `key_stability = positional`) |
| `shifted.json` | 번호 밀림 판 쌍(`numbered`): 끼워 넣기·번호만 바뀜·일부 수정·애매한 짝(모델)·삭제·새 번호로 옮김(Q08 Map B · GR-03) |
| `reparse.json` | 재파싱으로 키가 바뀜(사라진 조항이 닫힘) |
| `draft.json` | 초안 판(구간 계산에서 빠짐) |

꼴: `doc`(문서 사실) · `method` · `versions`(이름 → 판 사실 + `clauses[{loc, title?, text, effective_override?, is_deleted?, tables?}]`) · `runs`(실행마다 그때 실린 판 이름 전체). 테스트 도우미 `tests/unit/glue/temporal.py`가 `clauses.json` 꼴로 바꾼다.
