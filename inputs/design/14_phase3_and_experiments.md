# 14 3차 범위 + 재미 실험 (개인 프로젝트 · 2026-12-04 · v1)

> zip의 범위는 **1차 + 2차(P00~P08 → Q01~Q19)** 까지다. v10 문서에서 3차는 "이름만" 적혀 있었다.
> 이 문서는 ① 3차·추후 과제를 **만들 작업(R01~R18)** 으로 바꾸고, ② 공부·재미용 **실험 메뉴(X01~)** 를 2026-12-04 웹 조사로 새로 정리한다.
> 저장소 위치: `docs/inputs/design/14_phase3_and_experiments.md`. 우선순위는 `13_personal_overrides.md` 바로 다음.
> 표기: (확인)=공식 공지·문서·모델 카드에서 본 것 · (추정)=2차 글이거나 판단 · (확인 필요)=쓰기 전에 다시 볼 것 · 프리뷰는 바뀔 수 있음.

## 0. 결론

| 묶음 | 무엇 | 언제 |
|---|---|---|
| 1·2차 | P00~P08 → Q01~Q19 (zip) | 지금 |
| **3차 (R01~R18)** | v10이 "이름만" 남긴 것 전부 + 로컬·비용 레이어 | Q19 다음. 순서는 3절 |
| **실험 (X01~X40, 일부 a·b)** | 본 구성은 그대로 두고 어댑터·설정 하나만 바꿔 점수·비용 비교 | R 작업 사이사이, 아무 때나 |

원칙 (v10 그대로)
- 계약(ID·S3 경로·스키마·도구 이름·API·CSV 18칸)은 **덧붙이기만**. 바꿔야 하면 멈추고 묻는다.
- 실험은 **한 번에 하나만** 켜고, 같은 골든셋·같은 스크립트로 기준선과 비교한다. 결과는 `docs/worklog.md`에 한 줄(날짜·바꾼 것·버전·점수·비용(실측/추정)·메모).
- 프리뷰 기능은 리전(서울 여부)·요금을 실습 전에 다시 확인한다. 서울에 없으면 도쿄에서 실험만 하고 본 구성에는 넣지 않는다.

---

## 1. 3차 작업 목록 (R01~R18)

세션 하나 = AI-DLC 작업 하나 = PR 하나(13 §5 틀). "근거"는 v10 문서에서 그 항목이 나온 곳.

| ID | 작업 | 근거 | 끝났다는 증거 | 의존 |
|---|---|---|---|---|
| R01 | **후보 탐색(S3 단계)**: `sources.yaml` `discovery` 칸, `meta.source_candidate` 테이블, `topics.yaml` 관련도로 새 규제 문서 후보를 찾아 검토함에 올림. 웹 검색은 AgentCore Web Search(X05) 또는 출처별 목록 화면 | 06 §3차 · 03 §3.1 | 후보 10건 이상이 검토함에 뜨고, 승인한 후보가 `sources.yaml` PR로 나감(자동 반영 없음) | Q05·Q15 |
| R02 | **A2A**: 수집 에이전트(Harness) ↔ Q&A 에이전트를 A2A로 연결(“이 문서 다시 수집해 줘”, “최신 판 있나”) | 01 · 09 · after/10 | A2A 호출 1회 왕복, 권한은 Cedar로 제한 | Q05·Q13 |
| R03 | **실행 이력 레이크**: S3 Tables `crawl_history`·`parse_snapshot`(Iceberg, `run_id` 키, `MERGE INTO`) + Athena 워크그룹 + 적재 지문(`fingerprint`) | 03 · 05 · 07 §17 | 과거 시점 조회 1회(“12/7 실행 때 FDA 판 목록”) · 지문 대조로 적재 게이트 동작 | Q09 |
| R04 | **막힌 호스트 시간 간격 재시도**(6 → 12 → 24 → 48 → 72시간, 1건씩) | 06 §15 | 호스트 상태 표에 재시도 시각, 시험 입력으로 단계별 동작 | Q02·Q04 |
| R05 | **개정 중요도**: `clause_change`를 규칙 + LLM으로 중요도(높음·보통·낮음) 분류 → 알림·영향 화면에 사용 | 01 · 06 | 판정 근거(인용) 첨부 · 표본 20건 사람 대조 정밀도 기록 | Q08·Q09 |
| R06 | **파서 비교 실습**: KB 기본 파서 · FM 파서 · Docling · (로컬) PaddleOCR-VL/MinerU를 파싱 골든셋으로 비교 | 07 §3차 · after/10 | 파서별 경계 F1·누락·표 불일치 표 1장 | Q07 |
| R07 | **비교 KB**: S3 Vectors 기반 `rqa-kb-compare`(다른 임베딩, 예 Cohere Embed v4) + API `kb=compare` + 웹 토글 | 03 · 05 · 04 §6 | 같은 골든셋을 main·compare로 돌린 r@5·비용 비교 | Q11 |
| R08 | **임베딩·KB 비교**: Titan V2 vs 한국어 특화 모델(X06a·X06b·X25)을 R07 경로로 비교 | 01 · after/10 | 언어별 r@5·MRR 표 | R07 |
| R09 | **EQUIVALENT_TO 간선**(기관 간 같은 주제 규정 연결, 규칙 + 사람) | 08 §5 | 표본 20쌍 정밀도 ≥ 0.75 기록 후 `enabled` 결정 | Q10 |
| R10 | **그래프 되돌리기 + 무효화 정리**: 실행별 차이로 되돌리기, 무효화 때 간선 invalid·구간 닫기·SUPERSEDES 다시 잇기, Map B 재비교, 정정 알림 | 07 §18 · 08 §10 | 일부러 넣은 잘못된 판을 무효화 → 사슬이 원래대로, 정정 메일 1통 | Q09·Q10 |
| R11 | **모델 비교**: SSM `/rqa/models/{node}`만 바꿔 노드별(질의·라우터·조합·채점) 모델 조합 비교 | 01 · 09 | 조합별 점수·지연·비용 표 | Q16 |
| R12 | **온라인 평가**: AgentCore Evaluations를 실제 질문 표본(10%)에 상시 적용 | 11 · 05 §7 | 대시보드에 일별 점수, 기준 미달 알람 1회 시험 | Q16·Q18 |
| R13 | **업로드**: 웹에서 PDF·HWPX를 올리면 `upload/` → `trust=untrusted` → 같은 파이프라인 | 03 · 10 | 업로드 1건이 검색·인용까지 | Q14·Q15 |
| R14 | **모델 관리 고도화**: 관리 화면에서 모델 바꾸기(allowlist 검증, SSM 쓰기, 변경 이력) | 10 · DECISIONS B18 | 허용 목록 밖 모델 거부, 변경 기록 남음 | Q15 |
| R15 | **웹 날짜 선택·비교 보기**: 기준 시점(as_of) 직접 고르기, 두 시점 답 나란히 | 10 | 같은 질문을 두 시점으로 물어 다른 인용이 나옴 | Q15 |
| R16 | **비용 레이어 L0~L8**: after/09 문서의 레이어를 CDK context로 켜고 끄기(옵션 B: VPC 없는 서버리스) | after/09 | 레이어별 배포·삭제 시간과 하루 비용 기록 | Q18 |
| R17 | **로컬 구성**: after/10 문서의 docker compose(core·app·batch), `llm-proxy`, `config/runtime.{local,hybrid-kb}.yaml`, 어댑터(`anthropic_api`·`subscription`·`pgvector`·`minio`) | after/10 · 02 §4.9 | 같은 골든셋이 aws·hybrid-kb·local 3 프로필에서 돎 | R16 |
| R18 | **반출·재현**: Aurora·레지스트리·S3를 반출해 로컬에서 다시 띄우기(R17로 이어짐) | 05 · 11 | 반출본으로 로컬 결과 CSV·답이 AWS판과 같음 | R17 |

---

## 2. 실험 메뉴 (X01~X40)

이전 실험 메뉴(`docs/inputs/reference/after/09·10`의 "실험 메뉴" 탭, 2026-12-03 조사)를 그대로 살리고, **2026-12-04 조사분(re:Invent 2026 주간 발표 포함)을 ★로 더했다.**

### 2-1. 먼저 해 볼 10개 (재미·학습 효과 순)

| # | 실험 | 바꾸는 곳 | 왜 재밌나 |
|---|---|---|---|
| X01 ★ | AgentCore Observability **비용 보기**(프리뷰) | 관찰 | 질문 1건이 모델·컴퓨트·메모리·게이트웨이·도구 중 어디서 돈을 쓰는지 span 단위로 봄 |
| X02 ★ | **Claude Managed Agents for Bedrock**(프리뷰) vs 우리 Strands 에이전트 | 에이전트 | 같은 도구(Gateway MCP)로 “하네스를 직접 만든 것 vs 관리형”을 비교 |
| X03 ★ | **Aurora 데이터베이스 브랜칭**(프리뷰) | DB 마이그레이션 | PR마다 DB 브랜치를 떠서 마이그레이션·적재를 시험 |
| X04 ★ | **Athena powered by DuckDB**(프리뷰) | R03 이력 조회 | 같은 Iceberg 이력을 Athena v3와 DuckDB 엔진으로 속도·비용 비교 |
| X05 | **AgentCore Web Search** | R01 후보 탐색 | 웹 근거가 붙은 후보 탐색 |
| X06 ★ | **KURE-v3 / Kanana-2-embedding** | 임베딩 | 한국어 특화 임베딩이 Titan V2 대비 조항 검색을 얼마나 바꾸나 |
| X07 | **Contextual Retrieval**(LLM이 쓴 맥락 문장) | curated 헤더 | 조항마다 “어느 문서 어디” 설명을 붙여 검색 실패를 줄이는지 |
| X08 ★ | **claim-first 답 생성**(TREC 2026 RAG 방식) | 조합·인용 검증 | 답을 원자 주장으로 쪼개고 주장마다 근거를 붙여 검증 → 우리 인용 검증과 잘 맞음 |
| X09 ★ | **Strands Decider v2**(오픈 가중치 결정 모델) | 라우터 노드 | 작은 공개 모델로 도구 선택을 맡겨 Haiku와 비교 |
| X10 | **AWS Emulator**로 로컬 통합 테스트 | 테스트 | 계정 없이 boto3·Step Functions 정의 점검 |

### 2-2. AWS — 에이전트·관찰·비용

| # | 실험 | 한 줄 | 꽂는 곳 | 상태 |
|---|---|---|---|---|
| X01 ★ | AgentCore Observability 비용 보기 | 세션·trace·span별 예상 비용을 모델·컴퓨트·메모리·게이트웨이·도구로 나눠 표시 | Q18 대시보드 옆 | 프리뷰 (확인: 2차 정리 글) · 서울 여부 확인 필요 |
| X02 ★ | Claude Managed Agents for Bedrock | Anthropic 에이전트 하네스를 Bedrock이 운영. 도구·코드는 내 계정에서 실행, IAM·CloudTrail·CloudWatch로 추적. 추가 요금 없이 모델·AWS 리소스 요금만 | 에이전트 비교 | 프리뷰, 도쿄 포함 14개 리전 (확인: 사용기·보도). 베타 헤더 필요 |
| X11 ★ | Bedrock Gateway + smart routing | 사용자·그룹·역할별 금액 상한, 요청마다 모델 자동 선택 | 모델 비용 상한 | gated preview (확인: 보도) — 신청 필요 |
| X12 ★ | AgentCore 외부 도구 연결 간소화 · 결제 | 외부 도구 연결 관리형 커넥션, 에이전트 결제 | Gateway | 프리뷰 (확인: AWS 뉴스 목록) · 우리 용도는 연결만 |
| X13 ★ | AgentCore Runtime privileged mode | 에이전트가 시스템 패키지 설치·중첩 컨테이너 실행 | 파싱 에이전트 실험(kordoc 설치) | 옵트인 (확인: pre:Invent 정리) |
| X14 | AgentCore Runtime V2 | `platformVersion=V2`로 메모리 자동 조절, 콜드 스타트 비교 | Runtime | (이전 조사) 서울 확인 필요 |
| X15 | Step Functions를 에이전트 도구로 | 수집·적재 SF를 Gateway MCP 도구로 | Q13 | (이전 조사) |
| X16 | AgentCore Evaluations + Batch Evaluations · Optimization | 관리형 평가기와 DeepEval·RAGAS 점수 비교, 프롬프트·도구 설명 개선 권고 | Q16·R12 | (이전 조사) |
| X17 ★ | Lambda 30분 제한 시간 · Managed Instances 0까지 축소 · GPU | 파싱 Lambda 900초 상한 완화, 무거운 OCR을 Lambda GPU로 | 파싱 | (확인: pre:Invent 정리) 서울·요금 확인 필요 |
| X18 ★ | Amazon Ergo (오픈 가중치) | 에이전트·코딩용 공개 모델을 Bedrock·Hugging Face로 → 질의 처리·채점 비교 | R11 | (확인: AWS 발표 정리) 한국어 품질 미확인 |
| X19 | Bedrock 요금 단계·캐시 | 배치·Flex·Priority, 캐시 읽기 인하로 평가·맥락 문장 비용 비교 | 평가 일괄 | (이전 조사) Anthropic 섹션 Flex 미확인 |

### 2-3. AWS — 데이터·검색

| # | 실험 | 한 줄 | 꽂는 곳 | 상태 |
|---|---|---|---|---|
| X03 ★ | Aurora PostgreSQL 데이터베이스 브랜칭 | PR·에이전트마다 운영 DB의 격리된 브랜치 | `db/migrations` 시험 | 프리뷰 (확인: 발표 정리) |
| X20 ★ | Aurora PostgreSQL → S3 Tables 연동 | 고른 테이블을 몇 분 안에 Iceberg로 계속 복제 | R03 (`meta.clause`·`query_log` 이력) — Glue로 직접 쓰는 방식과 비교 | 프리뷰 (확인) |
| X04 ★ | Athena powered by DuckDB | 기존 Glue 카탈로그 테이블 그대로, DuckDB SQL 방언 | R03 | 프리뷰, 도쿄 지원, GA는 2027 예정 (확인: 사용기·DuckDB 블로그) · 서울 확인 필요 |
| X21 ★ | AWS Context (무료 컨텍스트 그래프) | 데이터·업무 용어·규칙 연결 그래프를 만들고 사람이 검토 후 에이전트에 공유 | 우리 YAML TBox·`topics.yaml`과 비교 | GA (확인: 보도) · 비정형 규제 문서에 맞는지 미확인 |
| X22 | S3 Vectors 하이브리드 검색 | KB 없이 벡터 + BM25(RRF) | R07 | (이전 조사) 한국어 미확인 |
| X23 | Bedrock Managed Knowledge Base | 관리형 KB(도쿄)와 우리 KB 비교 | R07 | (이전 조사) 서울 없음 |
| X24 | Aurora serverless 재개 지연 측정 | 0 ACU에서 첫 질의까지 시간 | 운영 | (이전 조사) |

### 2-4. 검색·임베딩·파싱 (로컬 또는 AWS)

| # | 실험 | 한 줄 | 꽂는 곳 | 상태 |
|---|---|---|---|---|
| X06a ★ | KURE-v3 | 1.1B 한·영 밀집 모델, MTEB(kor, v2) 검색 평균 nDCG@10 0.8027, Matryoshka(2048→256), 8192토큰 | 임베딩 교체(R08) | (확인: 모델 카드) · PC B GPU 권장(추정) · 라이선스 확인 필요 |
| X06b ★ | Kanana-2-embedding 1.3B / 3B | 카카오 한·영 검색 임베딩(1280 / 2560차원) | 임베딩 교체 | (확인: 모델 카드 2026-10-29) · 라이선스 확인 필요 |
| X25 | KURE-v1 · KURE-v2(후기 상호작용) · Qwen3-Embedding/Reranker | 이전 조사 항목 그대로 | 임베딩·리랭크 | (이전 조사) |
| X26 ★ | 한국어 시각 문서 검색 (KoVRE 2B · pplx-embed-v2-late-ko-vdr 0.6B) | PDF 페이지 이미지를 바로 검색 — 표·별표 많은 고시 | 이미지 색인(실험용) | (확인: 논문·모델 카드) · 자원 추정 |
| X08 ★ | claim-first 생성 + 다중 질의 BM25 + RRF + listwise 리랭크 + 적응형 검색 깊이 | TREC 2026 RAG 참가 시스템 구성 | 조합·인용 검증·검색 | (확인: 논문) · 우리 규모 효과는 추정 |
| X07 | Contextual Retrieval | 맥락 문장 + 프롬프트 캐싱 | curated | (이전 조사) |
| X27 | pg_textsearch BM25 · pgvectorscale · Qdrant | 키워드·벡터 색인 대안 | 로컬 db | (이전 조사) Aurora 지원 미확인 |
| X28 | Docling · PaddleOCR-VL · MinerU · HWP/HWPX 대체 파서 | R06과 연결 | 파싱 | (이전 조사) |
| X29 | LightRAG · HippoRAG식 그래프 퍼뜨리기 · Apache AGE · GraphRAG | 그래프 검색 비교 | kg | (이전 조사) |

### 2-5. 에이전트·평가·개발 도구

| # | 실험 | 한 줄 | 꽂는 곳 | 상태 |
|---|---|---|---|---|
| X09 ★ | Strands Decider v2 | Gemma 4 기반 공개 결정 모델 5종, Apache 2.0 | 라우터·검증 노드 | (확인: 보도 2026-11-23) · Bedrock 미제공 → 로컬 |
| X30 ★ | Box CLI (Claude Code 샌드박스) | Claude Code를 샌드박스에서 돌리는 도구 | 개발 환경 | (확인: 보도) 사용법 확인 필요 |
| X31 | Strands Evals · DeepEval · promptfoo 레드팀 | 평가기 비교·인젝션 세트 | Q16 | (이전 조사) |
| X32 | DSPy + GEPA 프롬프트 자동 최적화 | 골든셋 점수로 프롬프트 개선(과적합 주의) | 질의·조합 프롬프트 | (이전 조사) 골든셋 30문항 이상일 때 |
| X33 | LLM 심판 보정 | 같은 답을 여러 심판으로 채점해 일치도 | 평가 | (이전 조사) |
| X34 | MCP 2026-07-28 · SDK 2.x · FastMCP 4 | stateless MCP로 도구 서버 올리기 | tools | (이전 조사) |
| X35 | A2A v1.0 (로컬 HTTP 먼저) | R02 전에 로컬로 | 수집↔Q&A | (이전 조사) |
| X36 | Claude Code 예약 작업 · 서브에이전트·훅 · Agent Skills · `claude plugin eval` | 주 1회 골든셋 회귀, `parsed/` 변경 시 파싱 골든셋 | 개발 흐름 | (이전 조사) 구독 사용량 주의 |
| X37 | OpenTelemetry GenAI 규약 · Langfuse vs Phoenix | 관찰 도구 비교 | 관찰 | (이전 조사) |

### 2-6. 로컬 LLM·워크플로

| # | 실험 | 한 줄 | 상태 |
|---|---|---|---|
| X38 | Gemma 4 · Qwen3.5 Small · Kanana-2 SLM을 `llm-proxy` 백엔드로 | 질의 처리 노드만 로컬 모델 | (이전 조사) |
| X39 | DuckLake + DuckDB (로컬 이력 레이크) | R03의 로컬판. X04와 같은 SQL 방언이라 비교가 쉬움(추정) | (이전 조사) |
| X40 | Dagster · Prefect · Kestra | 로컬 pipeline 대체 | (이전 조사) |

---

## 3. 순서 제안

```
Q19 끝
 └ R16 비용 레이어 → R17 로컬 → R18 반출·재현      (비용부터 잡고 나머지는 싸게)
 └ R03 이력 레이크(+X20·X04) → R04 재시도 → R01 후보 탐색(+X05) → R02 A2A
 └ R07 비교 KB → R08 임베딩 비교(+X06) → R06 파서 비교
 └ R05 개정 중요도 → R09 EQUIVALENT_TO → R10 되돌리기·무효화 정리
 └ R11 모델 비교(+X18·X09) → R12 온라인 평가 → R13 업로드 → R14 모델 관리 → R15 날짜 선택
실험 X는 위 단계 사이에 하나씩(먼저 해 볼 10개부터)
```

## 4. 세션 시작 문구 (13 §5 틀에 더할 한 줄)

```text
범위에 docs/inputs/design/14_phase3_and_experiments.md를 더한다. 3차 작업은 R번호, 실험은 X번호로 부른다.
이번 세션은 {R/X 번호}만 한다. 실험은 본 구성을 바꾸지 않고 설정·어댑터 하나만 바꾸며, 결과는 docs/worklog.md에 한 줄로 남긴다.
```

## 5. 주의

- ★ 항목 대부분은 re:Invent 2026(11/30~12/4) 발표이고 **프리뷰**다. 서울 리전 제공·요금·한국어 품질은 쓰기 전에 공식 페이지로 다시 본다.
- AgentCore Web Search 요금은 이전 조사(“월 5,000 쿼리 무료”)와 이번 조사(“GA, 1,000 쿼리당 7달러, 6개 리전”)가 다르다 → 요금 페이지로 확인.
- 모델 라이선스(KURE-v3·Kanana·Ergo 등)와 사이트 이용 조건은 본인 판단.
- 모든 비용 칸은 실측과 추정을 나눠 적는다.

## 출처 (2026-12-04 조사분)

- re:Invent 2026 AI 발표 요약(Bedrock Gateway·smart routing, AgentCore 비용 보기·외부 도구·결제, Claude Managed Agents): https://www.aboutamazon.com/news/aws/aws-re-invent-2026-ai-news-updates
- AgentCore 발표 정리(비용 보기 프리뷰 등): https://www.ryzlabs.com/b/aws-reinvent-2026-ai-agents
- 발표 추적표(Ergo, Bedrock Gateway): https://jamesm.blog/news/aws-reinvent-2026-announcements/
- 즐겨 찾는 발표(Aurora 브랜칭, Aurora↔S3 Tables, Ergo): https://builder.aws.com/content/3MoX4km30yIhiTVcOq8uGzH5Qbf/my-favorite-launches-of-aws-reinvent-2026
- pre:Invent 정리(Runtime privileged mode, Web Search API): https://builder.aws.com/content/3MdmayUMzJm8cyBcQFL1omUBHGB/aws-preinvent-top-announcements-and-takeaways
- pre:Invent 정리(Lambda 30분·Managed Instances·S3): https://awsfundamentals.com/blog/aws-pre-invent-2026
- Web Search API 요금 보도: https://fireup.pro/news/aws-reinvent-2026-preview-agents-trainium-kiro-and-nova-predictions
- Claude Managed Agents for Bedrock 사용기: https://dev.classmethod.jp/articles/claude-managed-agents-amazon-bedrock-preview/
- Athena powered by DuckDB: https://dev.classmethod.jp/articles/20261201-amazon-athena-now-powered-by-duckdb/ · https://duckdb.org/2026/12/01/duckdb-scales
- AWS Context: https://www.eweek.com/news/aws-reinvent-2026-keynote-ai/
- Strands Decider v2 · Box CLI: https://letsdatascience.com/news/aws-releases-strands-decider-v2-models-and-box-cli-e6272c55
- KURE-v3: https://huggingface.co/nlpai-lab/KURE-v3 · Kanana-2-embedding: https://huggingface.co/kakaocorp/kanana-2-1.3b-embedding
- KoVRE: https://arxiv.org/html/2608.01389 · pplx-embed ko-vdr: https://huggingface.co/whybe-choi/pplx-embed-v2-late-0.6b-ko-vdr-preview
- TREC 2026 RAG(DM-Lab): https://arxiv.org/html/2611.28233v1
- 이전 조사(2026-12-03): `docs/inputs/reference/after/trend_sources.md`, 09·10 문서 "실험 메뉴" 탭
