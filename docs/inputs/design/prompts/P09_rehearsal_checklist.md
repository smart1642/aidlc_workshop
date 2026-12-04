# P09 — 리허설 체크리스트 (사람용 · 동률 · WSL)

결론: P00~P08이 머지된 main을 WSL에서 받아 **S0 → S9 순서로 배포·확인**한다. 단계마다 "끝났다는 증거"를 확인하고 수치를 `docs/worklog.md`와 "단계별 수치 기록 틀"에 적는다. 리허설에서 2시간 넘게 막히면 `a9_09_play`의 "그래도 안 되면"으로 가고 다음 단계로 넘어간다. 1차 범위만 확인한다(라우터·Gateway·Guardrails·리랭크 등은 2차).

> Claude Code용이 아니다. 명령은 묶음으로 복사해 WSL에서 실행한다. 스택 이름(RqaSecurity · RqaNetwork · RqaData · RqaAgent · RqaIngest · RqaWeb)과 context 키는 `docs/inputs/design/05_iac_cdk.md`, 수집·적재 명령은 06·07 문서를 따랐다. 출력 이름·CLI 이름은 P00~P08 PR이 정한 것으로 바꿔 쓴다(아래 `<...>`는 자리표시).

## 0. 공통 변수 (매 터미널 첫 묶음)

```bash
cd ~/work/rqa && git switch main && git pull
export AWS_PROFILE=<SSO 프로필 이름>          # 장기 액세스 키 쓰지 않음
aws sso login --profile "$AWS_PROFILE"
aws sts get-caller-identity --query Account --output text   # allowed_accounts에 있는 계정인지 눈으로 확인
export ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_CTX="-c account=$ACCOUNT -c allowed_accounts=$ACCOUNT -c env=dev -c phase=1"   # 05 문서 6.1 (커밋 안 함)
uv sync          # 02 문서의 설치 명령(uv 제안)
make lint && make test && make synth
```

## 단계와 끝났다는 증거 (1차)

| 단계 | 하는 일 | 끝났다는 증거 | 기록할 수치 |
|---|---|---|---|
| S0 계정·기반 | 모델 호출 확인, 부트스트랩, Security → Network → Data, (Web 골격 뒤) POST·SSE 왕복 | Haiku 5.5 · Titan V2 각 1회 성공 · 스택별 배포 시간 · POST·SSE 왕복 1회 | 스택별 배포 분 |
| S1 수집 | 표본 수집(API·HTTP) + 손으로 받은 파일 등록 | 기관 8개 층 모두 raw/에 1건 이상 · 행마다 status | 기관별 걸린 시간, BLOCKED 수 |
| S2 날짜·결과 CSV | date_rules 초안 → 승인 PR → 날짜 식별 → CSV | 표본 행 모두 날짜 또는 check_needed · 엑셀에서 한글 정상 | 기관별 추출률, collection_only 비율 |
| S3 파싱 | 컨테이너 빌드·RIE 스모크 → 표본 규정 문서 파싱 | 문서마다 report.json(조항 수·누락) · 스키마 통과 | 기대 대비 조항 수, missing 문서 수 |
| S4 적재·KB | 적재 SF(Map A → rqa-load → KB 수집 1회) | 수집 작업 실패 0 · 숫자 필터 + HYBRID Retrieve 1회 · 자기 조각 1위 스모크 | 적재 시간, 조항 수 |
| S5 그래프(최소) | 간선 3종 확인 | 개정 사슬 1개를 revision_chain으로 조회 · 구간 겹침 0 · 현행 판 1개 | 간선 수 |
| S6 검색·도구 | 도구 3개 단독 호출 | 도구마다 정상 1회 · 0건 1회 | r@5·r@30 첫 측정 |
| S7 에이전트 | Runtime 배포, 질문 점검 | 유형 3종(조항 검색·개정 이력·기관 비교)에 각 1개 인용 붙은 답 · "답 없음" 문항에 cannot_answer · `app.query_log` 행 생김 | 지연 p50, 인용 탈락 수 |
| S8 웹 | Web 배포, 브라우저 확인 | 질문 1개 → 단계 표시 → 답 · CSV 파일 열림 | 첫 stage까지 초 |
| S9 평가·녹화 | 골든셋 검수 → 평가 → 녹화 | 수치 기록 틀의 그날 칸 채움 · 녹화본 1개 | r@5, 인용 정확도, LLM 채점, 날짜 정확도 |

## S0 계정·기반

```bash
# 모델 호출 확인 — 모델 ID는 config/models.yaml(또는 SSM)에서 읽는다. 하드코딩하지 않는다.
HAIKU=$(python -c "import yaml;print(yaml.safe_load(open('config/models.yaml'))['<haiku 키>'])")
aws bedrock-runtime converse --model-id "$HAIKU" \
  --messages '[{"role":"user","content":[{"text":"ping"}]}]' --query 'output.message.content[0].text'
EMB=$(python -c "import yaml;print(yaml.safe_load(open('config/models.yaml'))['<embedding 키>'])")
aws bedrock-runtime invoke-model --model-id "$EMB" --body '{"inputText":"ping"}' \
  --cli-binary-format raw-in-base64-out /tmp/emb.json && head -c 80 /tmp/emb.json; echo
# (선택, SA #1 확인용) 도쿄 Rerank 1회 — 1차 파이프라인은 리랭크를 쓰지 않음

cd infra/cdk
cdk bootstrap aws://$ACCOUNT/ap-northeast-2      # 1차는 기본 부트스트랩(05 문서)
cdk synth $CDK_CTX
for s in RqaSecurity RqaNetwork RqaData; do
  /usr/bin/time -f "$s %e s" cdk deploy "$s" $CDK_CTX --require-approval never --outputs-file ../../cdk-outputs.json
done
cd ../..
```
- 실패하면: AccessDenied → 모델 접근·유료 플랜 확인(a9_09 S0 표). 한 스택 20분 초과 또는 같은 오류 2회 → 실패한 스택만 다시.
- Aurora 첫 호출 실패(DatabaseResumingException)는 백오프 후 재시도.

## S1 수집

```bash
BUCKET=$(jq -r '.. | .<데이터 버킷 출력 이름>? // empty' cdk-outputs.json | head -1)
# 표본 목록(입력 CSV는 저장소 밖 경로)
python eval/sample_s1.py --in "<1차 수집 대상.csv 경로>" --per-site 6 --out config/s1_sample.csv
# 기관별 1건 실사이트 시험(수동)
pytest tests/live -k "<기관>" -q
cd infra/cdk && cdk deploy RqaIngest $CDK_CTX --require-approval never --outputs-file ../../cdk-outputs.json && cd ../..
# 06 문서: s1_sample.csv → S3 manifests/input/ → rqa-collect(manual). 정확한 입력 형식은 06 문서·P02 PR대로
aws s3 cp config/s1_sample.csv "s3://$BUCKET/manifests/input/s1_sample.csv"
aws stepfunctions start-execution --state-machine-arn <rqa-collect ARN> --input '<P02 PR의 입력 예>'
# 브라우저가 필요한 문서는 손으로 받아 등록(06 문서 11절)
python ingest/collect/manual_put.py --doc-id <id> --source <SRC> --url <원 주소> --file <받은 파일> --run-id <collect-manual-…>
# 증거: 기관별 raw 건수
aws s3 ls "s3://$BUCKET/raw/" --recursive | awk '{print $4}' | cut -d/ -f2 | sort | uniq -c
```

## S2 날짜·결과 CSV

```bash
# date_rules 초안은 화면을 보고 만든 뒤 PR로 approved: true (사람 승인) → 머지 후 S1 수집을 다시 실행(날짜는 수집 Lambda 안에서 식별)
<P03 PR의 CSV CLI> --run-id <run_id> --out /tmp/results.csv
python - <<'PY'
import csv; r=list(csv.DictReader(open('/tmp/results.csv',encoding='utf-8-sig')))
print(len(r),'행 /', len(r[0]),'칸'); print('날짜도 check_needed도 없는 행:', sum(1 for x in r if not (x['effective_date'] or x['revised_date'] or x['check_needed'])))
PY
```
- 기관별 추출률 80% 미만이면 date_rules 수정 → 재승인. 안 되면 pattern_missing으로 두고 다음 기관.

## S3 파싱

```bash
docker buildx build --platform linux/arm64 -t rqa-parse:local -f ingest/parse/Dockerfile .
# RIE 스모크: HWPX 1건, PDF 1건 (컨테이너 실행 방법은 P04 PR 설명대로)
<P04 PR의 로컬 파싱 CLI> "<HWPX 파일>" --out /tmp/p1 && jq '.' /tmp/p1/report.json | head -40   # 조항 수·누락 칸 확인
```
- 실패하면: 국내는 API XML만, PDF는 pdfplumber로(운영-R13).

## S4 적재·KB · S5 그래프(최소)

```bash
cd infra/cdk && cdk deploy RqaData RqaIngest $CDK_CTX --require-approval never --outputs-file ../../cdk-outputs.json && cd ../..
aws stepfunctions start-execution --state-machine-arn <rqa-ingest ARN> --input '{"manifest_key":"manifests/<run_id>.json"}'
python eval/kb_smoke.py --run-id <run_id>          # 07 문서 13절 스모크
KB=$(jq -r '.. | .<KB ID 출력 이름>? // empty' cdk-outputs.json | head -1)
aws bedrock-agent list-ingestion-jobs --knowledge-base-id "$KB" --data-source-id <ds_id> \
  --query 'ingestionJobSummaries[0].[status,statistics]'
# 숫자 필터 + HYBRID Retrieve 1회 (필터 꼴은 04 문서대로)
aws bedrock-agent-runtime retrieve --knowledge-base-id "$KB" --retrieval-query '{"text":"<표본 조항의 한 문장>"}' \
  --retrieval-configuration '{"vectorSearchConfiguration":{"numberOfResults":5,"overrideSearchType":"HYBRID","filter":{"andAll":[{"lessThanOrEquals":{"key":"valid_from","value":<YYYYMMDD>}},{"greaterThan":{"key":"valid_to","value":<YYYYMMDD>}}]}}}' \
  --query 'retrievalResults[].metadata.clause_key'
python -m agent.cli tool revision_chain --clause-key "<개정 전후가 있는 clause_key>"
```
- 필터 + HYBRID가 오류·0건이면 필터를 도구 후처리로(SA·콘솔 확인 표).

## S6 검색·도구 · S7 에이전트

```bash
cd infra/cdk && cdk deploy RqaAgent $CDK_CTX --require-approval never --outputs-file ../../cdk-outputs.json && cd ../..
python -m agent.cli tool search_clauses --query "<질문>"         # 정상 1회
python -m agent.cli tool search_clauses --query "zzzz 없는 말"     # 0건 1회
python -m agent.cli ask "<조항 검색 질문>" --runtime
python -m agent.cli ask "<개정 이력 질문>" --runtime
python -m agent.cli ask "<기관 비교 질문>" --runtime
python -m agent.cli ask "<답 없음 질문>" --runtime                 # cannot_answer 확인
```

## S8 웹

```bash
cd infra/cdk && cdk deploy RqaWeb $CDK_CTX --require-approval never --outputs-file ../../cdk-outputs.json && cd ../..
CF=$(jq -r '.. | .<CloudFront 도메인 출력 이름>? // empty' cdk-outputs.json | head -1)
TOKEN=<Cognito 액세스 토큰>   # 화면 로그인 후 얻은 값. 채팅·파일에 남기지 않는다.
curl -sN -X POST "https://$CF/api/chat" -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"question":"<질문>","session_id":"t1"}' | head -20     # meta → stage → final
curl -s -o /tmp/r.csv -w '%{http_code}\n' "https://$CF/api/collect/results.csv" -H "Authorization: Bearer $TOKEN"
```
- POST 403 → x-amz-content-sha256 헤더·리소스 정책 두 권한 확인(웹-R6). 첫 stage 5초 초과 → 스트리밍·압축 설정.

## S9 평가·녹화

```bash
make check-gold GOLD=tests/golden/qa/qa.jsonl
make eval-qa GOLD=tests/golden/qa/qa.jsonl SPLIT=dev
make eval-dates CSV=/tmp/results.csv GOLD="<날짜 손 답 CSV, 저장소 밖>"
```
- 수치는 "단계별 수치 기록 틀"(12/7·12/8 칸)과 `docs/worklog.md`에. Budgets 50달러 알림이 오면 채점·일괄 평가를 멈춘다.

## 12/9 마무리

```bash
# 삭제 후 재배포 시간 측정(역순 삭제 → 순서대로 배포). 스택별 시간 기록.
cd infra/cdk && for s in RqaWeb RqaIngest RqaAgent RqaData RqaNetwork RqaSecurity; do   # 05 문서 6.3 순서 /usr/bin/time -f "destroy $s %e s" cdk destroy "$s" $CDK_CTX --force; done
```
- 남는 것(KB 데이터 소스 RETAIN·ECR 자산·CloudTrail 버킷·Secrets 삭제 예약·KMS)은 05 문서 6.3대로 정리하고 `project=rqa` 태그 리소스 0개 확인.
- 반출 스크립트 1회 실행, 데모 녹화, 준비물 점검(a9_08 일정).
