# DECISIONS-NEEDED — 내가 정할 것

> 사람(동률)이 정할 것만 모은 **한 곳**. 확인할 것은 [`HANDOFF.md`](HANDOFF.md).
> ✍️ **직접 채울 항목**: 표의 **"결정"** 칸. "추천대로"만 적어도 된다. 정하면 [`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md)에 D-번호로 기록하고 행을 지운다.

## 1. 지금 정할 것

설계 기준선([`agent-docs/design/`](agent-docs/design/README.md), D-018)에서 나온 결정 **70건**(꼭 37 · 추천대로 33). 전부 추천이 달려 있다.

- **한 번에 답하기**: "전부 추천대로"라고 알려 주면 된다. 다르게 할 것만 ID로 짚는다.
- **나눠 답하기**: 작업을 시작하기 전에 그 작업의 "언제까지" 행만 본다(1.1 표).
- **꼭** = 추천만으로 진행하면 안 되는 것(계약에 덧붙임이 생김, 받은 문서끼리 어긋나 범위가 달라짐, 정책·비용·공개 범위·권한 판단). **추천대로** = 답이 없으면 추천대로 진행한다.
- 추천의 (판단)·(추정)은 받은 문서에 추천이 없어 기준선이 단 것이다. 구분(꼭·추천대로)도 기준선의 판단이다.
- 상세 맥락은 "출처" 문서의 열린 질문·보강안 절. GR 번호는 [`10-graphrag-review.md`](agent-docs/design/10-graphrag-review.md)(GraphRAG·에이전트 전문가 검토)의 보강안이다.
- 계약 이름·타입을 바꾸는 선택지에는 추천을 달지 않았다(DN-14의 A안).

### 1.1 언제까지 정하나

| 언제까지 | 꼭 | 추천대로 |
| --- | --- | --- |
| P00 전 | DN-01 · DN-02 | DN-38 · DN-39 · DN-40 · DN-41 |
| P02 전 | DN-03 · DN-04 · DN-05 · DN-06 · DN-07 | DN-42 · DN-43 · DN-44 · DN-45 |
| P03 전 | DN-08 | — |
| P04 전 | DN-09 · DN-10 | DN-47 |
| P05 전 | DN-11 · DN-12 · DN-13 · DN-14 · DN-15 | DN-48 · DN-49 · DN-50 · DN-51 |
| P06 전 | DN-16 · DN-17 · DN-18 · DN-19 · DN-20 · DN-21 · DN-22 | DN-52 · DN-53 · DN-54 · DN-55 · DN-56 |
| P07 전 | DN-23 · DN-24 | DN-57 · DN-58 |
| P08 전 | DN-25 | DN-59 · DN-60 · DN-61 |
| Q02 전 | DN-26 | DN-63 |
| Q06 전 | DN-27 · DN-28 | — |
| Q09 전 | DN-29 | — |
| Q10 전 | DN-30 · DN-31 · DN-32 | DN-64 · DN-65 |
| Q14 전 | DN-33 | — |
| Q17 전 | DN-34 · DN-35 · DN-36 | — |
| Q19 전 | DN-37 | — |
| P02 머지 뒤 | — | DN-46 |
| Q01 전 | — | DN-62 |
| Q11 전 | — | DN-66 |
| Q12 전 | — | DN-67 |
| Q15 전 | — | DN-68 |
| Q18 전 | — | DN-69 |
| R 작업을 정할 때 | — | DN-70 |

### 1.2 꼭 정할 것

| ID | 언제까지 | 무엇을 정하나 | 선택지 | 추천 | 이유 | 출처 | 결정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DN-01 | P00 전 | 받은 04 목록 밖 스키마(`sources`·`query_plan`·`.meta.json`)를 `contracts/`의 계약으로 두나 | (가) 둔다(MINOR 덧붙이기) (나) 계약이 아닌 로더 내부 검증(pydantic)으로 둔다 | (가) (판단) | 새 JSON Schema 계약이라 "덧붙이기만" 규칙의 승인이 필요하고 P00·P02·P06 스키마 목록이 걸린다 | 05-contracts.md OQ-8 · 06-collect-dates.md #5 |  |
| DN-02 | P00 전 | Claude Code 권한 초안(allow·ask·deny)을 어디에 두나 | (가) 개인 `.claude/settings.local.json`에만 (나) `.claude/settings.json`(AI-DLC 런타임이라 고치지 않음) | (가) | AWS를 부르는 `cdk diff`·`deploy`·`destroy`·`aws`는 허용하지 않는다(`AGENTS.md` 1·3·7절) | 03-architecture.md OQ-2 |  |
| DN-03 | P02 전 | User-Agent 연락처 칸의 값 | (가) 저장소 주소 (나) context·환경 변수로만 주입하고 커밋 안 함 (다) 연락처 없이 이름·버전만 | (나) (판단) | 공개 리포는 이메일을 넣지 않는다(`AGENTS.md` 3절) | 01-requirements.md OQ-4 |  |
| DN-04 | P02 전 | `fetch=hub_match`(표본 10)·`hub_search`(표본 6) 행을 P02에서 어떻게 처리하나 | (가) P02에 최소 허브 처리 (나) 1차는 `BLOCKED`로 두고 `manual_put.py`로 사람이 넣음 (다) Q02로 미룸 | (나) (판단) | 받은 P02가 06의 2차 칸을 이번 몫이 아니라 하고, 표본 결과와 `date_rules` 초안 범위가 바뀐다 | 06-collect-dates.md #1 · 14-delivery-plan.md OQ-2 · 06 보강 제안(허브 칸) |  |
| DN-05 | P02 전 | GR-14: 관할 묶음 키 `expands_to`와 행정규칙 `source` 값 | (가) `source`는 수집 목록대로, 도구가 묶음으로 넓힘 (나) 행정규칙 `source`를 `MFDS`로 옮김(ID에 들어가 P02 전만 가능) (다) 받은 대로 | (가) | `source`는 수집 경로를 뜻하고 ID에 들어간다. 묶음은 설정이라 뒤에 고치기 쉽다 | 10-graphrag-review.md 5절 #10 · GR-14 |  |
| DN-06 | P02 전 | 골든셋 정답 문서 24건 중 14건이 `s1_sample` 50건 밖인 것을 어떻게 하나 | (가) `s1_sample`을 고침 (나) 골든셋을 표본 안 문서로 다시 고름 (다) 규칙을 완화 | (다) (판단) | `s1_sample.csv`는 "같은 입력 → 같은 표본" 테스트의 기준이라 바꾸면 P02 테스트도 바뀐다 | 12-eval.md OQ-7 |  |
| DN-07 | P02 전 | 입력 `fetch`(7값)와 `docs[]`의 `fetch.*` 칸의 겹친 이름을 구분해 부르나 | (가) 계약 이름은 그대로, 코드·문서에서 구분해 부름 (나) 이름을 바꿈 | (가) | 계약 이름 변경이라 이 기준선이 바꾸지 않는다 | 06-collect-dates.md 보강 제안 |  |
| DN-08 | P03 전 | 결과 CSV `check_needed`에 코드가 여러 개일 때의 표현 | (가) 한 값만 쓰고 우선순위를 정함 (나) 계약에 `;` 구분자 허용을 덧붙임(MINOR) | (가) | 계약 칸 정의를 안 건드린다. 받은 04는 enum 한 값 | 05-contracts.md OQ-1 · 04-data-model.md OQ-4 · 06-collect-dates.md #2 |  |
| DN-09 | P04 전 | `parser_version` 꼴(`+pdfplumber-{v}` 포함 여부, S3 불변 경로에 들어감) | (가) 받은 03 꼴 `parse-{코드}+kordoc-{버전}+rules-{h8}` (나) 받은 07 꼴(pdfplumber 포함, 2차 `+textractor-{v}`) | (가) (판단) | 우선순위 사슬로 03이 위인데 07·02가 pdfplumber를 전제해 계약 경로가 갈린다 | 04-data-model.md OQ-1 · 07-parse-ingest-kb.md #1 |  |
| DN-10 | P04 전 | 조항 수 급감 때 `method: baseline` 재분할을 1차에 넣나 | (가) 1차에 재분할 + 검토 (나) 1차는 재분할 없이 싣지 않음, 대체 경로는 2차 Q07 | (나) | 받은 07 §6·§15가 1차는 싣지 않는다 하고 받은 P04도 고도화는 2차 | 07-parse-ingest-kb.md #4 · 14-delivery-plan.md OQ-4 |  |
| DN-11 | P05 전 | 무효화(`action: invalidate`·레지스트리 `invalid`·curated 삭제)를 어느 작업에서 만드나 | (가) [2차] Q09 (나) [1차] P05 | (가) | 받은 브리프·07·P05·P10이 2차이고 `01-requirements.md`는 2차로 읽었다 | 01-requirements.md OQ-1 · 04-data-model.md OQ-2 · 05-contracts.md OQ-7 · 07-parse-ingest-kb.md #2 |  |
| DN-12 | P05 전 | `open_no_start` 판의 `valid_from` 값(`NOT NULL`·수집일 안 씀·오늘 기준 유효가 서로 어긋남) | (가) `NOT NULL` 유지 + 센티널 값 (나) NULL 허용 + 필터 규칙 | (가) (판단) | 컬럼 이름·타입을 안 바꾸고 덧붙이기만 하는 쪽이 계약 규칙에 맞다 | 04-data-model.md OQ-7 · 07-parse-ingest-kb.md #3 |  |
| DN-13 | P05 전 | GR-01: P05에 문서 단위 재계산·차집합 닫기를 넣고 `meta.clause`를 `doc_status = invalid`로 표시하나 | (가) P05에 넣고 `invalid` 표시 (나) P05는 `kg` 닫기만, 나머지는 Q09 (다) 받은 대로 Q10 | (가) | 1차 수용 기준(과거판 삽입 뒤 사슬)이 닫기 없이는 성립하지 않는다. P05 범위가 늘고 `invalid` 쓰임이 넓어진다 | 10-graphrag-review.md 5절 #1 |  |
| DN-14 | P05 전 | GR-05: 폐지·대체 문서 처리(A안은 breaking) | (가) B안만(`notices[]`·`replaces`·Regulation `props`) (나) B안 + A안(폐지 문서도 `final`) (다) 받은 대로 | (가). A안은 추천 없음 | 먼저 "폐지된 규정을 과거 시점으로 답하는가"를 정해야 한다. 코드 전이 바꾸는 비용이 가장 낮다 | 10-graphrag-review.md 5절 #4 |  |
| DN-15 | P05 전 | 1차 TBox 범위: `kg_schema.yaml` 최소본을 1차에 두나, 최소 검사에 `evidence` 없음 = 0을 넣나 | (가) 받은 P05·08대로 `kg/ids.py` 라벨 상수 + 최소 검사 3항목, YAML은 Q10 (나) 받은 01대로 YAML 최소본을 1차에 | (가) | 받은 01 F5-21이 제안으로 표시했고 08·P05는 일관되게 YAML을 2차로 둔다 | 08-graph.md OQ-1 · 14-delivery-plan.md OQ-11 |  |
| DN-16 | P06 전 | 1차 S7 질문 유형 수 | (가) 3종(조항 검색·개정 이력·기관 비교) (나) 2종(조항 검색·개정 이력) | (가) | 받은 01·aidlc-v1·P06이 3종이고 받은 09 수용 기준만 2종이다 | 01-requirements.md OQ-2 · 09-retrieval-agent.md OQ-2 · 14-delivery-plan.md OQ-5 |  |
| DN-17 | P06 전 | 기관 필터 완화 재검색 1회를 1차에 넣나 | (가) 1차(받은 P06) (나) 2차 Q11(받은 01 F6-21·09 §15) | (나) | GR-14 관할 묶음이 같은 문제를 도구 코드로 풀고 1차 범위가 늘지 않는다 | 09-retrieval-agent.md OQ-1 · 14-delivery-plan.md OQ-5 |  |
| DN-18 | P06 전 | `review` 노드의 `review.item` 쓰기 경로와 `stage` 값(5값 유지 여부) | (가) `rqa_logwriter`에 `review.item` INSERT GRANT, `stage`는 5값 유지 (나) 등록을 Runtime 밖(웹 API·배치)으로 (다) enum에 `review` 추가 | (가) | 권한 1건으로 끝나고 답을 막지 않는 표시로 둘 수 있다. 권한 변경이다 | 10-graphrag-review.md 5절 #15 · 04-data-model.md OQ-8 · 09-retrieval-agent.md OQ-3 |  |
| DN-19 | P06 전 | SSE `error.code`에 웹 계층 코드 6종(받은 10 §3-3, 제안)을 쓰나 | (가) 오류 코드 8종 유지 (나) 6종을 더 씀(스키마 타입은 string이라 통과) | (가) (판단) | 오류 코드 8종은 "고정"으로 분류된 계약이다(`05-contracts.md` 10.1절) | 05-contracts.md OQ-2 · 11-web.md OQ-2 |  |
| DN-20 | P06 전 | 현행 판 `valid_to`의 표시값(`99991231` 대 null + "현행") | (가) 계약은 string `99991231` 그대로, 카드가 "현행"으로 표시 (나) 인용에서 null | (가) (판단) | 계약 칸 타입을 안 바꾼다 | 05-contracts.md OQ-3 · 11-web.md OQ-3 |  |
| DN-21 | P06 전 | GR-28: `meta` 선택 칸 `as_of_source`·연도만 있는 표현의 날짜·`today` 시간대 값 | (가) 칸 추가 + Asia/Seoul + 그 해 12-31 (나) 칸만 (다) 받은 대로 | (가). 날짜 규칙 값은 사람이 고른다 | 시점만 틀린 답을 화면에서 알아볼 길이 생긴다 | 10-graphrag-review.md 5절 #14 |  |
| DN-22 | P06 전 | GR-37: 조합 노드 기본 모델과 일일 요청 상한 | (가) 기본 Haiku로 시작해 골든셋으로 Sonnet과 견준 뒤 확정 (나) 받은 09 §7대로 Sonnet | (가). 일일 상한은 채택 | 받은 13 §8이 09보다 우선이고 요청 비용이 조합 모델에 크게 걸린다(추정) | 10-graphrag-review.md 5절 #18 |  |
| DN-23 | P07 전 | `GET /api/clauses` 쿼리 형태 | (가) 1차 `?ver=`, `?key=&as_of=`는 2차 (나) 받은 P07의 `?key=…&as_of=…` | (가) | 받은 10 §9가 `key`·`as_of`를 2차로 둔다 | 01-requirements.md OQ-3 |  |
| DN-24 | P07 전 | SPA 토큰 보관(받은 문서의 Amplify 기본 localStorage 대 메모리 보관 + 갱신) | (가) 받은 문서대로 (나) 메모리 보관 + 갱신 방식을 비교한 뒤 정함 | (나) | XSS가 곧 토큰 탈취다. 정하기 전에는 받은 문서대로 | 11-web.md 보강 제안 |  |
| DN-25 | P08 전 | 사람이 만든 날짜·Q&A 골든셋 값을 공개 리포에 커밋하나, 날짜 골든셋의 위치 | (가) 공개 문서 원문으로만 만든 값만 커밋 (나) 전부 로컬 보관 | (가) (추정) | 공개 리포 규칙(`AGENTS.md` 3절). 날짜 골든셋의 위치도 함께 정한다 | 02-resolutions.md OQ-5 · 12-eval.md OQ-2 · 14-delivery-plan.md OQ-13 |  |
| DN-26 | Q02 전 | `.r2` 자동 부여를 Q02에서 끄면 Q15 전까지 승인 경로가 없다 | (가) Q02는 `review/` 보관·`same_label_changed` 기록까지 (나) 그 사이 자동 부여 유지 | (가) (추정) | 받은 06 §15·P10 순서로 승인 화면은 Q15 이후 | 02-resolutions.md OQ-3 · 14-delivery-plan.md OQ-3 |  |
| DN-27 | Q06 전 | enum 값 추가의 버전 등급과 enum에 없는 값(`outline`·`parts_only`·`retrieve_more`·`review`) | (가) 선택 필드 추가와 같은 MINOR 덧붙임으로 장부에 올림 (나) MAJOR로 취급 | (가) (판단) | 받은 04 §0은 삭제만 MAJOR로 적고 추가는 답이 없다 | 05-contracts.md OQ-5 |  |
| DN-28 | Q06 전 | KB 사이드카 2차 추가 필드에 `rules_reviewed`를 넣나 | (가) `codes`·`dup_group`만(받은 03·01) (나) `rules_reviewed`도(받은 07 §11-4) | (가) | 받은 03이 우선이고 덧붙임은 작업 PR 장부에 올린다 | 04-data-model.md OQ-6 · 07-parse-ingest-kb.md #5 |  |
| DN-29 | Q09 전 | GR-09: R10의 "다시 잇기·구간 닫기"를 Q09로 당기나, 줄어듦 가드의 바닥·해제 절차 | (가) 당김 (나) 받은 대로 R10 | (가), #1을 채택했을 때 | 추가 코드가 거의 없고 Q09와 R10 사이의 틀린 개정 이력을 없앤다 | 10-graphrag-review.md 5절 #7 |  |
| DN-30 | Q10 전 | GR-08: `ABOUT` 검증 모델과 S3 `kg/` 아래 판정 파일 | (가) Opus 전수 (나) 값싼 모델 전수 + Opus 표본 감사 (다) 일치도를 잰 뒤 선택 | (다). 승계·판정 파일은 모델과 무관하게 채택 | 받은 08 §8과 받은 13 §8의 비용 원칙이 어긋나고 destroy 뒤 판정을 다시 사지 않게 한다 | 10-graphrag-review.md 5절 #6 · 08-graph.md OQ-4 |  |
| DN-31 | Q10 전 | 검토에서 "틀림"인 간선을 지우나 닫나(`l3_status` 값) | (가) 닫기 + `human_verified`·`human_rejected` (나) ID 열거 마이그레이션으로 삭제 | (가) | "지우지 않고 닫는다" 원칙과 DELETE 없는 권한에 맞는다 | 10-graphrag-review.md 5절 #8 · 08-graph.md OQ-6 |  |
| DN-32 | Q10 전 | GR-12: 존재표(`presence.json`) 읽는 방식과 읽기 권한 | (가) S3 읽기 + TTL 캐시, 두 역할에 읽기 권한 (나) 도구 Lambda만 읽고 Runtime은 `describe_graph` 결과 캐시 (다) 빌드 때 복사 | (가). Q13 뒤 (나)로 줄일 수 있음 | (다)는 적재 뒤 재배포 전까지 지도가 낡는다. 권한 추가라 사람이 정한다 | 10-graphrag-review.md 5절 #9 · 08-graph.md OQ-3 |  |
| DN-33 | Q14 전 | GR-32: Memory의 SUMMARIZATION 전략과 답 본문 저장 | (가) 꺼 두고 답 본문은 넣지 않음 (나) 받은 대로 전략 2개 | (가) | "장기 기억에 규제 사실 금지"와 맞고 추출 비용이 준다. 받은 09 §14 선택을 바꾼다 | 10-graphrag-review.md 5절 #16 |  |
| DN-34 | Q17 전 | Trail 버킷 SSE-S3·production에서 키를 Security로 옮기는 것을 풀 작업과 시점 | (가) 2차 최종도 SSE-S3 유지, 이동은 `profile=prodlike`를 쓸 때만 (나) Q17에서 이동 | (가) (추정) | 받은 P10에 해당 Q가 없다 | 02-resolutions.md OQ-2 · 14-delivery-plan.md OQ-9 |  |
| DN-35 | Q17 전 | CI 게이트 기준값(r@5 하락 0.1·인용 정확도 0.85·적절성 0.8·promptfoo 0) | (가) 시작값(추정)으로 구현 (나) 사람이 값을 새로 정함 | (가) | 받은 11 §12가 "값은 확인"이고 0절에 답이 없다. 바꾸면 `docs/worklog.md`에 | 02-resolutions.md OQ-6 · 12-eval.md OQ-10 · 14-delivery-plan.md OQ-8 |  |
| DN-36 | Q17 전 | CD 트리거: `cd.yml`·`eval.yml`을 어느 머지에 거나 | (가) 릴리즈 머지(`develop` → `main`)·수동만, 승인 환경은 둠 (나) 받은 11 §12대로 main 머지마다 | (가) | `develop` 머지마다 배포하지 않아 비용을 통제한다(`CONTRIBUTING.md` 4·5절) | 13-infra-security-ops.md 보강 제안 |  |
| DN-37 | Q19 전 | "화면에서 승인 → PR 후보 생성"의 범위(웹은 Git에 쓰지 않음) | (가) 사람이 올릴 패치·링크까지 (나) 웹이 PR을 만듦 | (가) | 받은 10 §8·06 §17이 웹은 Git에 쓰지 않는다 한다 | 02-resolutions.md OQ-4 · 11-web.md OQ-8 · 14-delivery-plan.md OQ-10 |  |

### 1.3 추천대로 진행 (다르면 알려 주기)

| ID | 언제까지 | 무엇을 정하나 | 선택지 | 추천 | 이유 | 출처 | 결정 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DN-38 | P00 전 | `docs/worklog.md`·`docs/metrics.md`·`docs/playbook.md`를 어디에 두나 | (가) `docs/worklog.md` 하나를 운영 기록으로, 나머지는 필요할 때 (나) 셋 다 둠 | (가) | `AGENTS.md` 4절 문서 규칙과 겹치지 않게 한다 | 03-architecture.md OQ-1 · 14-delivery-plan.md OQ-12 |  |
| DN-39 | P00 전 | `make golden`·`make build-images`를 P00 대상에 넣나, `make test`에 `golden` 마커가 드나, 빌드·테스트 잡 구성 | (가) P00 PR이 정해 보고 (나) 받은 02대로 별도 마커 | (가) | 받은 문서에 잡 이름이 없고 P00이 확정하게 되어 있다 | 15-test-strategy.md OQ-2·OQ-3·OQ-4 |  |
| DN-40 | P00 전 | 3.9 문법을 3.9 런타임 테스트로도 돌리나 · 계약 원천 방향 · import 방향 검사 · `query_id`·`trace_id` 전파 | (가) 네 가지 모두 도입 (나) 도입 안 함 | (가) | 계약 변경 없이 조용한 어긋남을 줄이고 Q13에서 다시 쓰지 않게 한다 | 03-architecture.md 보강 제안 ①~④ |  |
| DN-41 | P00 전 | `make contracts`가 하위 호환(이전 예·필수·enum 삭제)과 도구 입력 스키마도 검사하나 · 가짜 어댑터도 같은 계약 테스트를 통과하게 하나 | (가) 둘 다 도입 (나) 도입 안 함 | (가) | MAJOR 변경을 PR에서 기계로 잡고 가짜가 틀려 초록인 위험을 줄인다 | 05-contracts.md 보강 제안 · 15-test-strategy.md 보강 제안 |  |
| DN-42 | P02 전 | `sample_s1.py` 입력 인자 이름(`--input` 대 `--in`)과 `must`·`swap` 목록 형식 | (가) P02에서 하나로 정해 보고(둘 다 받아도 됨) | (가) | `s1_sample.csv`의 `pick` 칸이 이미 있다 | 06-collect-dates.md #3 |  |
| DN-43 | P02 전 | `kind` 판정 기준(응답이 입력 `kind`와 다를 때) | (가) 기준을 정함 (나) `check_needed=list_page`로만 표시 | (나) | 받은 06에 입력값 우선 말고 규칙이 없다 | 06-collect-dates.md #4 |  |
| DN-44 | P02 전 | `LATEST` 속성 표·`version_id` 비교용 속성·`date_snippet` 상한(200 대 300) | (가) 표·속성을 덧붙이고 상한은 받은 03 300자 (나) 바꾸지 않음 | (가) | `.r10`이 `.r2`보다 앞서 정렬된다. 덧붙임만이라 계약은 안 바뀐다 | 04-data-model.md 보강 제안 3건 |  |
| DN-45 | P02 전 | `changes_gold_v0.1.csv`를 쓰는 곳과 `expected_status` 값 대응 · 해시 정규화 점검 픽스처(C06) | (가) P02·Q02 단위 테스트 픽스처로 재현 (나) 쓰지 않음 | (가) | 받은 설계에 변경 감지 평가가 없다 | 12-eval.md OQ-3 · 06-collect-dates.md 보강 제안 |  |
| DN-46 | P02 머지 뒤 | 작업을 머지한 직후 해당 S 단계를 바로 확인하나(예 P02 → S1) | (가) 직후 확인 (나) 받은 P09대로 P00~P08 머지 뒤 한 번에 | (가) | 어긋남이 늦게 드러나는 것을 줄인다. 계약 변경 없음 | 14-delivery-plan.md 보강 제안 |  |
| DN-47 | P04 전 | 파싱 컨테이너·SPA Node 버전(kordoc 동작) | (가) 24.22.2로 시작, 안 돌면 사람에게 묻는다 (나) 컨테이너만 다른 Node 허용 | (가) | 리포 정책 `AGENTS.md` 2.1이 우선 | 03-architecture.md OQ-4 · 13-infra-security-ops.md OQ-2 |  |
| DN-48 | P05 전 | `presence.json`의 `run_id`에 넣을 실행 ID | (가) 적재 실행 ID (나) 받은 08 예의 `collect-…` | (가) | 쓰는 주체가 적재이고 받은 07 §8-1이 적재 `run_id`를 둔다 | 08-graph.md OQ-2 |  |
| DN-49 | P05 전 | GR-03: 위치 번호형 키의 규칙 짝에 유사도 검사(`key_stability`) | (가) P05 최소형 + Q08 본형 (나) Q08만 (다) 안 함 | (가). 표본에 `numbered` 쌍이 없으면 (나) | 0.95 간선에 "가능성" 표시가 안 붙어 틀린 개정 이력이 나간다 | 10-graphrag-review.md 5절 #2 |  |
| DN-50 | P05 전 | `force_reprocess` 사용 규칙 · 토큰 추정 대신 실제 토크나이저 상한 테스트 | (가) 둘 다 규칙·테스트를 둠 (나) 바꾸지 않음 | (가) | `rules_reviewed` 갱신이 필요할 수 있고 1,500토큰 상한이 추정이다 | 07-parse-ingest-kb.md 보강 제안 2건 |  |
| DN-51 | P05 전 | 픽스처 DB(`rqa_test`) 테스트를 어디서 돌리나 | (가) 사람 PC에서만(Aurora 자격 증명) (나) CI | (가) | CI에도 클라우드 세션에도 자격 증명이 없다 | 15-test-strategy.md OQ-1 |  |
| DN-52 | P06 전 | `abort` 이벤트가 나오는 조건(LLM 호출 상한·`token_budget`) | (가) 받은 09 §1-1대로 조합으로 건너뛰고 근거 없으면 `budget_exceeded` (나) `abort` | (가) | 1차는 `time_limit`만 `abort`로 적혀 있다 | 09-retrieval-agent.md OQ-5 |  |
| DN-53 | P06 전 | 2차에 `kb = compare` 요청을 받나 | (가) 3차 R07 전까지 main만 (나) 받은 09·10대로 2차 허용 | (가) | 받은 04·14가 비교 KB를 3차로 둔다 | 05-contracts.md OQ-4 · 11-web.md OQ-4 |  |
| DN-54 | P06 전 | GR-15·38: 코드 조회 채널(`match`) · LiteLLM 계층·바꾸기 순서·프롬프트 정본·기준선 커밋 | (가) 각 보강안 추천대로 (나) 받은 09·08 그대로 | (가) | 계약 이름이 안 늘고 destroy 주기에서 버전·기준선이 끊기지 않는다 | 10-graphrag-review.md 5절 #11·#19 · 09-retrieval-agent.md OQ-6 |  |
| DN-55 | P06 전 | GR-24·26: `QueryPlan.sub_questions[]`의 선택 칸 `as_of`(와 `queries`) | (가) `as_of`만 (나) 둘 다 (다) 안 더함 | (가) | 두 판 비교를 표현할 길이 없고 스키마가 아직 제안 단계다 | 10-graphrag-review.md 5절 #13 |  |
| DN-56 | P06 전 | 에이전트 안쪽 코드 보강(GR-23·25·26·30·31, RRF 합치기·`score_source`별 문턱·중복 호출 막기)을 채택하나 | (가) 해당 작업 설계 단계 질문으로 채택 (나) 받은 09 그대로 | (가) | 계약 이름이 안 늘고 받은 09와 동작만 달라진다 | 10-graphrag-review.md 5절 머리말 · 09-retrieval-agent.md 보강 제안 3건 |  |
| DN-57 | P07 전 | `/stop`의 세션↔`sub` 대조를 1차부터 · `final.citations[].n`에 없는 `[n]`은 버튼 대신 글자 | (가) 둘 다 1차부터 (나) 받은 문서대로 | (가) | 안전 규칙은 코드 한 곳에 두고 계약은 안 바뀐다 | 11-web.md 보강 제안 2건 |  |
| DN-58 | P07 전 | 관리 화면 모델 바꾸기(`PUT /api/admin/models/{node}`)를 2차에 넣나 | (가) 2차는 보기만, 바꾸기는 R14 (나) 2차에 `PUT` | (가) | 받은 판단 B18·14 R14가 위라 사슬이 이미 정했다(확인만) | 11-web.md OQ-6 · 05-contracts.md OQ-6 |  |
| DN-59 | P08 전 | Q&A 골든셋 파일 형식(YAML 또는 JSONL) | (가) 칸 이름은 받은 11, 형식은 `qa_gold.yaml` (나) JSONL | (가) | 받은 11이 정본이라 적혀 있다 | 12-eval.md OQ-1 · 14-delivery-plan.md OQ-6 |  |
| DN-60 | P08 전 | v0.1 `type` 6종의 대응 · G19 함정 문항 처리 · README와 파일 실제 건수 · 채점 프롬프트 위치 · 채점 척도 0~2 | (가) 대응표 제안·파일 건수 기준·`eval/prompts/`·0~2 유지, 첫 실행 전 사람이 확인 (나) 받은 11 그대로 | (가) | 받은 12 #21이 동률 확인으로 표시했다 | 12-eval.md OQ-4·5·6·8·9 |  |
| DN-61 | P08 전 | GR-27·34·35: 골든 선택 칸·게이트 분리·답 없음 문항 6~8개 · 날짜 `YYYY-MM` 행 제외·채점 JSON 실패 처리·직전 실행 대비 저장 | (가) 모두 채택 (나) 받은 대로 | (가) | 지금 게이트는 한 번도 거절하지 않아도 통과한다. 문항 추가에는 사람 시간이 든다 | 10-graphrag-review.md 5절 #17 · 12-eval.md 보강 제안 3건 |  |
| DN-62 | Q01 전 | Q 작업 순서 | (가) Q01 → Q19(의존 순서) (나) 받은 판단 B17 순서(의존을 어기지 않는 범위) | (가) | 사슬상 13이 위이고 B17의 "평가 맨 앞"은 Q16이 Q12 앞이 되어 의존을 어긴다 | 02-resolutions.md OQ-1 · 14-delivery-plan.md OQ-1 |  |
| DN-63 | Q02 전 | `review/` 접두사를 S3 접두사 목록에 더하나 | (가) 덧붙임으로 더함 (나) 다른 접두사 | (가) | 받은 06 §15는 보관, 받은 03 §1 목록에는 없다 | 04-data-model.md OQ-3 |  |
| DN-64 | Q10 전 | GR-04·06: 간선별 시점 규칙·시점 없는 노드 값 · `REFERENCES` 도착 판 규칙 | (가) 노드 값 채움 + 간선 키·도착 판 규칙 + `dst_clause_key` (나) SQL 분기만·전체 재계산 (다) 받은 대로 | (가) | 받은 대로면 2차 그래프 도구가 구조적으로 0건이다 | 10-graphrag-review.md 5절 #3·#5 · 08-graph.md OQ-5 |  |
| DN-65 | Q10 전 | `draft` 간선(`UNSURE`)을 탐색·지도·존재표 수에 넣나 · `revision_chain`의 `in_source` 조건 · `kg.judgement` 재판정 조건 · 줄어듦 가드의 첫 적재 예외 | (가) 제외·조건·예외를 더함 (나) 바꾸지 않음 | (가) (판단) | 검증 프롬프트를 고친 뒤 다시 판정할 길이 없고 2차에 `source = llm` 간선이 생긴다 | 08-graph.md OQ-7 · 08 보강 제안 3건 |  |
| DN-66 | Q11 전 | GR-21: 중복 접기 기준과 `dup_members[]` 칸 | (가) 기준을 적고 칸 추가 (나) 기준만 | (가) | 접힌 조항을 인용·채점할 길이 없다 | 10-graphrag-review.md 5절 #12 |  |
| DN-67 | Q12 전 | Q12(Graph)와 Q13(도구 10종·Gateway)의 선후, Graph 노드 구성 | (가) 받은 P10 순서(Q12 → Q13) (나) 받은 09 순서(Gateway 먼저) | (가) | 받은 P10이 Q13을 Q12에 의존시키고 사슬이 위다 | 09-retrieval-agent.md OQ-3·OQ-4 · 14-delivery-plan.md OQ-7 |  |
| DN-68 | Q15 전 | 2차 화면 8개를 세는 기준 | (가) 받은 10 §8 표 기준 (나) 받은 P10 6묶음 | (가) | 7행(개정 비교가 뷰어에 포함)과 6묶음이 어긋난다 | 11-web.md OQ-9 |  |
| DN-69 | Q18 전 | `export/` 수명 주기(받은 03은 행사 날짜 뒤 삭제) | (가) 반출 때 정하는 삭제 규칙 (나) 영구 보관 | (가) | 이 리포에는 날짜가 없어 기준이 없다 | 04-data-model.md OQ-5 |  |
| DN-70 | R 작업을 정할 때 | "검토함 버튼 실행"(`states:StartExecution` 한정)이 어느 R 작업인가 | (가) 새 R 작업으로 둠 (나) R01에 포함 | (가) | 받은 10 3차에는 있고 받은 14 R01~R18에는 없다 | 11-web.md OQ-7 |  |

## 2. 참고 (이미 정해진 것)

| 묶음 | 결과 |
| --- | --- |
| 1인 프로젝트·AI-DLC v2·VS Code + Claude Code·Kiro 안 씀 (N-1 대신) | 사람 지시 → D-013 |
| 리포 공개 범위 (N-2) | Public 유지 → D-014 |
| 리포 방침 전체 | 형제 리포(aidlc-poc, agent-dev) 기준으로 에이전트가 정함 → D-002~D-012(D-013으로 보정). 반대 의견이 있으면 알려 주면 바꿈 |
| 설계 기준선 | 사람 지시로 클라우드 세션이 `agent-docs/design/`에 문서로 작성(`/aidlc` 산출물 아님) → D-018 |
