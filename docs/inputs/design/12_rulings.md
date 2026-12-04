# 12 검토 판정 — 문서끼리 다를 때 이 표를 따른다

> 목적: 설계 문서 00~11, prompts/, aidlc/를 한 번 대조해 서로 달랐던 곳을 하나로 정한 표. **이 표 → 03·04·05(정본) → 나머지** 순서로 우선한다.
> 작성: 2026-12-03 (v10 최종 검토). `(동률 확인)`이 붙은 줄은 추천대로 진행하되 `DECISIONS_FOR_DONGRYUL.md`에서 바뀔 수 있다.

| # | 주제 | 판정 | 근거·영향 받는 문서 |
|---|---|---|---|
| 1 | `clause_key` 꼴 | `{source}/{doc_id}/{조항 경로}`. 조항 경로는 **원문 표기 꼴**(`211.100(a)`, `제12조의2`, `부칙/제1조`, `별표1`). 점 문법(`211.100.a`)은 ID가 아니라 검색·평가용 정규화 값(`codes`)에만 쓴다 | 원문 v9 안에서 두 꼴이 섞여 있었음. 03 §6 · 07 §4 · 04 예 |
| 2 | `agency`·`source` 값 | `LAW · MFDS · FDA · EMA · ICH · WHO · EC · OTH-{국가}`. 표본 층은 기타 8곳을 `OTHER` 하나로 | 247건이 8개 층. 03 §5 · 06 §1 |
| 3 | 과거 판의 `doc_status` | KB·`meta.clause`·그래프에서는 과거 판도 `final` 그대로 두고 유효 구간으로만 가른다. `superseded`는 레지스트리 표시용 | `doc_status = final` 필터가 과거 시점 질의를 막지 않게. 03 · 07 |
| 4 | 결과 행 키 | `RES#{run_id}#{site_code}`. `site_code`는 **행마다 다른 코드**(개인 프로젝트는 `PUB-{출처}-{nnn}` 꼴 — 13 §3) | 03 §2.1 · 06 |
| 5 | 표본 건수 | 기관당 6건이면 7×6+8 = **50건**, 3건이면 7×3+8 = **29건**(이전 문서의 "26건"은 계산 실수) | 06 §2 |
| 6 | 건수 게이트(10% 감소 시 KB 수집 보류) | **2차**. 1차는 KB 적재 후 스모크만(첫 적재는 견줄 직전 실행이 없음). 05 §3.5·01 F4-04의 "1차" 표시는 이 판정으로 대체 | 브리프 3절 |
| 7 | 적재 마무리 | 전용 Lambda 없음. Step Functions SDK 통합으로 레지스트리 갱신 | 05 §5.3 · 07 |
| 8 | 매니페스트 작성자 | 수집 finalize Lambda가 스키마 검사 후 `manifests/{run_id}.json`을 쓴다 | 06 · 05 §5.1 |
| 9 | Pydantic 계약 모델 위치 | `rqa_common.schemas`. `rqa_common.models`는 SSM 모델 설정 전용 | 02 §4 (P00 문구 고침) |
| 10 | SSE 첫 바이트 | FastAPI가 `: ping`을 바로 보내고, `meta`는 질의 처리 뒤 1번 | 04 · 09 §6 · 10 §3 |
| 11 | 1차 번역 질의 | 도구 입력은 그대로 두고 `search_clauses`를 한·영으로 두 번 불러 코드가 합친다 | 09 §2 |
| 12 | 1차 역할 판정 | FastAPI가 `cognito:groups`를 직접 확인. Pre-token Lambda(`rqa_role`)는 Cedar를 쓰는 2차부터 | 05 §3.4 |
| 13 | 1차 Runtime의 Aurora 시크릿 | 1차만 `logwriter` + `readonly` 2개 허용. 2차에 도구 Lambda로 옮기며 해소 | 05 §5.3 |
| 14 | KMS·CloudTrail 순서 | 1차는 Trail 버킷 SSE-S3. production에서 키를 Security 스택으로 | 05 §3.1 |
| 15 | 부트스트랩 | 1차 기본 부트스트랩, 권한 경계는 2차 | 05 §6.1 |
| 16 | MCP 서버 클래스 | MCP Python SDK 2.0(2026-07-28)에서 `FastMCP`가 `MCPServer`로 바뀜(공식 이전 안내 확인). 문서의 "FastMCP"는 그 클래스를 뜻한다. `mcp` 버전을 고정하고 2.x면 `from mcp.server.mcpserver import MCPServer` | 02 · 09 · 로컬 문서 |
| 17 | AI-DLC 버전 | 현장은 **v1**. 저장소 `main`과 최신 릴리스는 v2이므로 `v1` 브랜치 또는 v1.0.1 태그에서 받는다(저장소 확인) | aidlc/README |
| 18 | 리랭크 | 2차(브리프). 원문 v9 "현장 필수"의 리랭크 표기는 v10에서 고침 | 09 §15 |
| 19 | 수집일 기준 판의 `version_id` | 수집일(KST) `YYYY-MM-DD` + `version_basis = collection`. 시점 질의에서 제외 | 06 §8 |
| 20 | HTML 웹 문서 | 1차에 `html` 어댑터 포함(`blocks.src.adapter`에 값 추가) `(동률 확인)` | 07 §1 · 04 |
| 21 | 평가 실행 위치·척도 | 1차는 `--target local`, LLM 채점은 정확성·근거성 각 0~2 `(동률 확인)` | 11 §3·§4 |

## 사람이 채워야 하는 것 (코드로 못 만드는 것)
- `config/s1_sample.csv`: 입력 CSV가 있는 PC에서 `eval/sample_s1.py`로 뽑고 쏠림을 손으로 고친다.
- 날짜 골든셋 20건 · Q&A 골든셋 10~20문항 · 파싱 골든셋 기대값: 사람이 원문으로 확인한다.
- `sources.yaml`의 `date_rules` 승인(`approved: true`).
- 출처별 이용 조건·robots 예외·손으로 받는 파일의 범위: 동률 판단.
