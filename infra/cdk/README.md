# infra/cdk — rqa CDK 앱 (P01: RqaSecurity · RqaNetwork · RqaData · P02·P05: RqaIngest · P07: RqaWeb)

> 배포·삭제는 사람이 WSL에서 `make` 대상으로만 한다(에이전트는 `make synth`까지). 정본 [`13-infra-security-ops.md`](../../agent-docs/design/13-infra-security-ops.md), 결정 D-110.

## 배포 순서

1. `RqaSecurity` — CloudTrail(버킷 SSE-S3)·Access Analyzer. 처음 한 번, 일상 삭제에서 뺀다.
2. `RqaNetwork` — Aurora 전용 VPC(격리 서브넷 2개·S3 게이트웨이, NAT·IGW 0).
3. `RqaData` — KMS·버킷·레지스트리·Aurora(0 ACU, Data API)·시크릿 6개·`AuroraDdl`·SSM. 명령: `make deploy STACKS="RqaSecurity RqaNetwork RqaData"`. P05부터 KB `rqa-kb-main`·데이터 소스(`curated/kb/`)도 여기(`AuroraDdl` 뒤, 모델 접근 H-70 · 확인 H-71).
4. `RqaIngest` — 수집 Lambda 4개·`rqa-collect`(P02) + Glue 자산(`glue-assets/load/`)·`rqa-glue-abox-load`·`rqa-glue-curated-build`(Q08, 1차 `rqa-load`를 나눔 — 배포 때 `rqa-load`는 지워짐)·`rqa-manifest-lambda`·`rqa-parse-lambda`(컨테이너, 배포 때 Docker arm64 빌드)·`rqa-compare-lambda`(Q08 Map B)·`rqa-ingest`(P05). 명령: `make deploy STACKS="RqaIngest"`(H-72 · H-73).
5. `RqaWeb`(P07, `RqaData`·`RqaAgent` 뒤) — SPA 버킷·`rqa-web-api`(컨테이너, 배포 때 Docker arm64 빌드)·Function URL·CloudFront·`/config.json`·콜백 주소 커스텀 리소스. **SPA를 먼저 빌드**한다(`cd web/spa && npm ci --ignore-scripts && npm run build`, `dist/`가 없으면 `/config.json`만 올라감). 명령: `make deploy STACKS="RqaWeb"`(H-84 · H-87)

## 단계 S0 확인(첫 배포, HANDOFF H-58)

```bash
aws ssm get-parameters-by-path --path /rqa/infra/ --query 'Parameters[].Name'   # 키 4개
aws logs tail /aws/lambda/rqa-aurora-ddl --since 1h | grep ddl_done             # 마이그레이션 적용
make outputs && make env && make leftovers
```

- Query Editor(Data API, 마스터 시크릿)에서 `SELECT version FROM meta.schema_migration ORDER BY 1` → 1·2·3·4·5·6·9.

## SSM `/rqa/infra/*`

| 키 | 값 |
| --- | --- |
| `data_bucket` | 데이터 버킷 이름 |
| `registry_table` | DynamoDB `rqa-registry` |
| `aurora_cluster_arn` · `aurora_database` | Aurora 클러스터 ARN · `rqa` |
| `kb_id` · `kb_data_source_id` | KB 메인 ID · 데이터 소스 ID (P05) |
| `collect_sfn_arn` · `ingest_sfn_arn` | 수집·적재 상태 기계 ARN (P02 · P05) |
| `web_url` | CloudFront 주소 `https://….cloudfront.net` (P07) |

키 = 환경 변수 이름에서 `RQA_`를 뗀 소문자(`rqa_common.config.infra_ssm_name`). 뒤 작업이 키를 더한다(13 4절 표).

## `AuroraDdl` 주의

- Data 배포 중 Aurora를 깨운다(0 ACU → 수십 초, 5회 재시도 2·4·8·16·32초). 실패하면 `make deploy STACKS=RqaData`로 Data만 다시.
- 다시 도는 조건은 `db/migrations` 폴더 해시. 적용한 파일을 고치면 장부 해시가 달라 실패한다 → 새 번호 파일을 더한다.
- Delete는 아무것도 하지 않는다. 롤백 SQL은 자동으로 돌지 않는다(손으로만).
- DB 사용자 5개의 비밀번호는 실행 때 시크릿에서 읽는다. 시크릿 비밀번호를 손으로 바꾸면 다음 배포에서 `ALTER ROLE`로 맞춘다(영문·숫자 16자 이상만).

## `pause` · `down` · `down-all`

| 명령 | 언제 | 남는 것 |
| --- | --- | --- |
| `make pause` | 일과 뒤 기본 | 스택 전부(멈추기만) |
| `make down` | 고장·재설치 | Security·Network·Data(데이터·Cognito 유지) |
| `make down-all` | 오래 안 쓸 때 | Security만. 먼저 `make export`가 자동으로 돈다(`NO_EXPORT=1`이면 건너뜀). 다시 쓸 때 `make deploy` 뒤 `make restore`(H-74) |

## 개발

```bash
make synth                        # 가짜 계정 111111111111, AWS 호출 없음
uv run pytest -q infra/cdk/tests  # 불변식·IAM·nag·핸들러
```
