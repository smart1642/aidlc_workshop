# P01 — CDK 앱 골격 + Security·Network·Data 스택 (1차 최소)

**사람용 메모(앞)**
- 의존: P00 머지.
- 이 PR은 `cdk synth`까지만 한다. 실제 배포는 P09의 S0(동률, WSL).
- KB(Bedrock Knowledge Base)는 P05에서 DataStack에 덧붙인다. 이번엔 KB가 쓸 Aurora 스키마(`bedrock_integration`)까지만.

```text
너는 이 저장소(rqa)의 인프라 담당 개발자다. 이번 세션의 목표는 CDK(Python) 앱 골격과 1차 최소의 SecurityStack · NetworkStack · DataStack을 만들어 `make synth`가 통과하게 하는 것이다. AWS 자격 증명은 없으므로 배포는 하지 않는다.

## 먼저 읽을 파일 (다 읽기 전에는 코드를 쓰지 말 것)
- CLAUDE.md
- docs/inputs/design/12_rulings.md   ← 문서끼리 다르면 이 표가 우선
- docs/inputs/design/01_scope_and_phases.md
- docs/inputs/design/04_contracts.md
- docs/inputs/design/05_iac_cdk.md   ← 스택 구성·순서·context 값·이름 규칙의 정본
- docs/inputs/design/03_data_model.md   ← Aurora 스키마·DynamoDB 레지스트리
- docs/inputs/design/02_repo_and_conventions.md (DB 마이그레이션 규칙)

## 범위
할 것
- infra/cdk/ 앱: 05 문서 1·2절의 구조(app.py · cdk.json · config.py의 Ctx · stacks/ · tests/)와 스택 이름(RqaSecurity · RqaNetwork · RqaData …), context 키 표를 그대로 따른다. 계정·allowed_accounts는 context로만 받고 cdk.json에는 계정 값을 두지 않는다.
- SecurityStack(1차 최소): 05 문서의 1차 항목만(예: 공통 KMS 키를 어디에 둘지, CloudTrail 여부는 문서대로).
- NetworkStack: Aurora 전용 VPC, 격리 서브넷 2개, S3 게이트웨이 엔드포인트, Aurora용 보안 그룹. NAT·IGW·퍼블릭 서브넷·인터페이스 엔드포인트 0개.
- DataStack(1차 최소): S3 데이터 버킷(SSE-KMS·Bucket Key, 접두사는 04 문서대로), Aurora PostgreSQL Serverless v2(최소 0 ACU, Data API 사용), DynamoDB 문서 레지스트리, Secrets Manager의 DB 사용자 시크릿, DDL을 Data API로 적용하는 커스텀 리소스.
- db/migrations/: 1차 스키마(meta · kg · review · app · bedrock_integration) 생성 SQL과 짝이 되는 _rollback.sql. 파일 이름 {날짜}_{이름}.sql.
- 배포 출력값: cdk deploy --outputs-file cdk-outputs.json 를 쓰는 make outputs 대상(실행은 사람이 함). make synth는 자격 증명 없이 돌아야 한다: 05 문서는 account·allowed_accounts가 없으면 synth를 실패시키므로, make synth는 테스트 전용 자리표시 값(SYNTH_ACCOUNT 변수, 실제 계정 아님)을 account와 allowed_accounts에 같이 넘긴다 — 05 문서에 다른 방법이 적혀 있으면 그것을 따른다. lookup(fromLookup 등)을 쓰지 않는다.
- 단위 테스트: aws_cdk.assertions로 "NAT 0 · IGW 0 · Aurora 최소 용량 0 · 버킷 암호화 · 퍼블릭 접근 차단" 같은 불변식을 검사한다.
하지 않을 것
- AgentStack · IngestStack · WebStack(P02·P05·P06·P07이 덧붙임), ObservabilityStack(2차)
- Bedrock KB·데이터 소스(P05), S3 Vectors 비교 KB(3차), S3 Tables(2차), RqaAccess 접속용 EC2(선택, 이번엔 안 함)
- GitHub OIDC 역할·권한 경계·cdk-nag 게이트·CI 배포(2차)
- WAF, Neptune, OpenSearch, Aurora DSQL, NAT

## 작업 목록
1. 05 문서에서 1차 범위의 리소스 목록을 뽑아 10줄 이내로 제시
2. CDK 앱 골격 + context 값 처리 + allowed_accounts 검사(05 문서 규칙대로, synth 때 동작 방식도 문서대로)
3. NetworkStack + 테스트
4. SecurityStack(1차 최소) + 테스트
5. DataStack: S3 · KMS · DynamoDB · Aurora · Secrets + 테스트
6. db/migrations 1차 SQL + rollback + Data API 커스텀 리소스(핸들러 코드는 단위 테스트 가능하게 분리)
7. Makefile의 synth · outputs 대상 갱신, README(infra/cdk)에 배포 순서 3줄
8. make lint · make test · make synth 확인

## 지킬 규칙
- 계약(스키마 이름·테이블·S3 접두사·레지스트리 키)을 04·03 문서와 다르게 만들지 않는다. 바꿔야 하면 멈추고 묻는다.
- 계정 ID·리전·ARN·시크릿을 하드코딩하지 않는다. 비용 태그(project=rqa 등)는 05 문서대로.
- 실제 AWS 호출·배포를 하지 않는다.
- 외부 사이트를 호출하지 않는다.
- 테스트와 함께, 작은 커밋, 브랜치 p01-infra-base, PR 1개.

## 끝났다는 증거
- make synth → 3개 스택 합성 성공, cdk.out에 템플릿 3개
- make test → 인프라 불변식 테스트 통과(NAT 0, IGW 0, Aurora 최소 0 ACU, Data API 켜짐, 버킷 퍼블릭 차단·암호화)
- grep -rnE "[0-9]{12}" infra/cdk --include=*.py → 결과 없음(테스트 자리표시 제외), 리전 문자열은 Ctx 기본값 한 곳에만
- db/migrations의 모든 .sql에 짝 _rollback.sql 존재

## 마지막 보고 (PR 본문에도 붙일 것)
1. 한 일  2. 못 한 일  3. 설계 문서와 다르게 한 곳  4. 다음 세션에 넘길 것(스택 출력 이름, 커스텀 리소스 주의점)
```

**사람용 메모(뒤)**
- 리뷰 때 볼 곳: context 값 이름이 05 문서와 같은가, DDL이 `meta.clause` 칸(03 문서)과 같은가, KB용 테이블(`bedrock_integration`)의 벡터 차원·인덱스가 03/05 문서와 같은가.
- 머지 후 P09 S0을 바로 돌려 볼 수 있다(Security → Network → Data).
