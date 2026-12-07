# 폴더·문서 지도 (사람용)

> **매번 보는 문서는 2개**: [`HANDOFF.md`](../HANDOFF.md)(확인할 것) · [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md)(정할 것). 나머지는 필요할 때만.
> 문서를 더하거나 옮기면 이 파일 · README "문서" 절 · [`agent-docs/INDEX.md`](../agent-docs/INDEX.md)를 함께 고친다.

## 1. 하고 싶은 것 → 볼 문서

| 하고 싶은 것 | 볼 문서 |
| --- | --- |
| 지금 할 일 · 정할 것 | [`HANDOFF.md`](../HANDOFF.md) · [`DECISIONS-NEEDED.md`](../DECISIONS-NEEDED.md) |
| 배포·확인 순서(처음부터 `v0.2.0`까지) | [`guide/deploy-check.md`](guide/deploy-check.md) |
| rqa가 무엇이고 어떻게 만드는지 | [`overview.md`](overview.md) |
| 작업 순서 · 작업 카드 시작 문구 | [`14-delivery-plan.md`](../agent-docs/design/14-delivery-plan.md) 2절 · 9절 |
| 브랜치·커밋·PR·머지·릴리즈 규칙 | [`CONTRIBUTING.md`](../CONTRIBUTING.md) |
| 따라 치는 git 명령 | [`guide/git-commands.md`](guide/git-commands.md) |
| 빌드·검사 명령(`make check` 등) | [`guide/make.md`](guide/make.md) |
| CDK 배포 순서·첫 배포 확인·SSM 키 | [`../infra/cdk/README.md`](../infra/cdk/README.md) |
| 측정값·시작값 변경·실험 기록 | [`worklog.md`](worklog.md) |
| 쓰는 패키지의 라이선스(GPL·AGPL·PyMuPDF 금지) | [`licenses.md`](licenses.md) |
| GitHub 리포 설정 | [`guide/github-settings.md`](guide/github-settings.md) |
| 정해진 것 찾기 · 왜 그렇게 정했나 | [`agent-docs/DECISIONS.md`](../agent-docs/DECISIONS.md)(주제별·작업별 색인) |
| 번호(`D`·`DN`·`H`·`P`·`Q`·`R`·`X`) 뜻 | [`00-conventions.md`](../agent-docs/design/00-conventions.md) |
| 설계 자세히 | [`agent-docs/design/`](../agent-docs/design/README.md) |
| 처음 받은 설계 원본 | [`inputs/`](../inputs/README.md) |
| 수집 대상 목록 | [`config/`](../config/targets_notes.md) |
| 수집 대상 확대 조사(후보·접속 시험) | [`research/source-expansion.md`](research/source-expansion.md) |
| 비밀을 올렸다 | [`SECURITY.md`](../SECURITY.md) |
| 바뀐 것 | [`CHANGELOG.md`](../CHANGELOG.md) |
| 지난 안(4인 협업·AI-DLC v1·Kiro) · 분리 전 결정 기록 · AI-DLC 설치 안내 | [`archive/`](../archive/README.md) |

## 2. 폴더

```text
aidlc_workshop/
├── README.md · HANDOFF.md · DECISIONS-NEEDED.md      ← 사람: 시작점 · 확인할 것 · 정할 것
├── CONTRIBUTING.md · CHANGELOG.md · SECURITY.md      ← 사람: 작업 규칙 · 바뀐 것 · 보안
├── AGENTS.md · CLAUDE.md          ← AI 에이전트 지침 (CLAUDE.md는 AGENTS.md를 import만)
├── docs/                          ← 사람용 문서만
│   ├── overview.md                ← rqa 한눈에
│   ├── STRUCTURE.md               ← 이 지도
│   ├── worklog.md                 ← 작업 로그 (덧붙이기만)
│   ├── licenses.md                ← 의존성 라이선스 표
│   ├── guide/                     ← 따라하기: GitHub 설정 · git 명령 · make 명령 · 배포 확인 순서표
│   └── research/                  ← 조사: 수집 대상 확대 후보·접속 시험 결과
├── agent-docs/                    ← 에이전트용(자세함): PROGRESS · DECISIONS · INDEX
│   └── design/                    ← rqa 설계 기준선 (README + 00~17)
├── inputs/                        ← 처음 받은 설계 묶음·골든셋 원본 (보존, 고치지 않음)
├── config/                        ← 수집 대상 291행 · 표본 50행 · 골든 문서 · 출처 설정 sources.yaml · 조항 규칙 clause_rules.yaml · 모델 ID models.yaml (코드가 읽는 데이터)
├── archive/                       ← 끝난·대체된 문서 (고치지 않음)
├── scripts/ · .githooks/          ← 검사 스크립트 · 커밋 훅 (clone마다 켜기) · scripts/ops/ 반출·복원 (P05)
├── .github/                       ← CI · parse-ci(Q07) · 수동 배포 cd.yml·평가 eval.yml (Q17) · Dependabot · PR 양식
├── Makefile · pyproject.toml · uv.lock · .python-version · .env.example   ← 빌드·검사 (P00)
├── common/                        ← 공통 패키지 rqa_common (P00 골격 · P03 날짜 식별·결과 CSV)
├── contracts/                     ← JSON Schema 계약 + 예제 (P00) · api/ 2차 웹 API 응답 (Q15 · Q19)
├── tests/                         ← unit/(P00부터) · fixtures/ · golden/(골든셋·스키마, P08 · 파싱 골든 사례, Q07) · live/(수동)
├── infra/cdk/                     ← CDK 앱: RqaSecurity · RqaNetwork · RqaData (P01) · RqaIngest 수집 (P02) · KB · 적재 SF · Glue (P05) · RqaAgent Runtime · Cognito (P06) · RqaWeb (P07), 배포 순서는 infra/cdk/README.md
├── db/migrations/                 ← Aurora DDL + 짝 _rollback.sql (P01)
├── ingest/collect/ · ingest/sfn/  ← 수집 Lambda 4개 · CLI · 손 넣기 · rqa-collect ASL (P02) · rqa-ingest ASL (P05) · 사유 요약 Lambda·프롬프트 (Q01) · 가짜 개정 규칙 guards (Q02) · 브라우저 수집 browser/·Dockerfile (Q03)
├── ingest/manifest/               ← 매니페스트 검사 Lambda (P05)
├── ingest/compare/                ← Map B 조항 비교 Lambda · 프롬프트 (Q08)
├── ingest/guard/                  ← 적재 Guardrails G3 Lambda (Q09)
├── ingest/parse/                  ← 파싱: 어댑터 · 조항 분할 · 품질 보고 · 로컬 CLI · 컨테이너 정의 (P04) · 스캔 OCR·표 규칙 (Q06) · 대체 경로 (Q07)
├── glue/ · kg/                    ← Glue 적재(구간 · meta.clause · 그래프 · curated · 레지스트리 확정, P05) — Q08부터 abox-load · curated-build 두 작업 + clause_change · 그래프 ID · presence 스키마 · 적재 게이트 · 무효화 · 개정 알림 (Q09) · Q10 YAML TBox 4종 · 그래프 SQL · TBox 게이트 · 간선 4종 · kg-propose 작업
├── tools/ · agent/                ← 도구 3개 · 에이전트 흐름 · 인용 검증 · Runtime 진입점 · 로컬 CLI · 컨테이너 정의 (P06)
├── web/api/ · web/spa/             ← 웹 API(FastAPI · 인증 · SSE 중계 · 컨테이너 정의) · 웹 화면(채팅 · 인용 카드 · 결과 CSV (P07) · 2차 화면 8개 (Q15 · Q19))
├── eval/                          ← 표본·골든 재현 (P02) · 파싱 보고 표 (P04) · KB 스모크 (P05) · 평가 run_qa·run_dates·check_gold·judge·invariants (P08) · 파싱 골든 실행 parse_ci (Q07) · 지표 전부 보고서·비교·인젝션 세트 (Q16) · 알림 메일 형식 검사 (Q09) · 그래프 표본 판정 kg_sample (Q10) · 평가 게이트·Runtime 대상·CI 환경 (Q17)
└── (빈 코드 폴더)                 ← P00이 골격만: local/ (정본: 03-architecture.md 3절)
```

## 3. 문서 종류

| 종류 | 어디 | 쓰는 법 |
| --- | --- | --- |
| 사람용 | 루트 `*.md`, `docs/` | 핵심 먼저, 표·짧은 문장, 번호 절차·명령 |
| 에이전트용 | `AGENTS.md`, `agent-docs/` | 자세함. 표·목록, 근거(D-번호·파일) |
| 받은 원본 | `inputs/` | 고치지 않음. 근거 확인용 |
| 기록 | `archive/` | 당시 그대로. AI-DLC 런타임(`.claude/`·`aidlc/`)은 보관 없이 지움(b 리포·git 태그 `design-baseline-v1`에 있음) |
