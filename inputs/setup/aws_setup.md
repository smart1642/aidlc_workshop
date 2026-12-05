# AWS 설정 1장 (개인 계정 · WSL · 2026-12-04)

> 콘솔은 직접 누른다. 명령은 WSL bash. 끝나면 `P09_rehearsal_checklist.md` 0절로 간다.
> (확인)=공식 문서·설계에서 확인 · (확인 필요)=설정할 때 화면으로 확인.

## 1. 계정·비용 안전장치 (콘솔, 루트로 1번)

1. 루트 MFA 켜기: 오른쪽 위 계정 이름 → **Security credentials** → **Assign MFA device**.
2. 플랜: **Billing and Cost Management → Free plan/Plan** 화면에서 유료 플랜 전환 여부 확인. 프리 플랜은 글로벌 추론 프로파일(Claude 5.5)을 못 쓸 수 있다(DECISIONS C1, 확인 필요). 크레딧은 유료 플랜에서도 먼저 쓰인다.
3. **Budgets → Create budget → Cost budget**: 월 20·50·100 USD 알람 3개(실제 + 예측), 이메일.
4. **Cost Explorer** 켜기(데이터는 하루 뒤부터).

## 2. 로그인 (IAM Identity Center, 장기 키 없음)

1. 리전 **서울(ap-northeast-2)** 선택 → **IAM Identity Center → Enable**.
2. **Users → Add user**(본인), **Permission sets → Create → Predefined: AdministratorAccess**, 세션 8시간.
3. **AWS accounts** → 본인 계정 체크 → **Assign users** → 사용자 + 권한 세트.
4. **Settings**에서 **AWS access portal URL** 복사.
5. WSL:
   ```bash
   aws configure sso --profile rqa      # 포털 URL, 리전 ap-northeast-2, 권한 세트 선택
   aws sso login --profile rqa
   export AWS_PROFILE=rqa AWS_REGION=ap-northeast-2
   aws sts get-caller-identity
   ```

## 3. Bedrock 모델 (서울 + 도쿄)

1. 서울 리전 **Amazon Bedrock → Model catalog**에서 확인: Claude Haiku 5.5 · Sonnet 5.5 · Opus 5.5(글로벌 추론 프로파일), Titan Text Embeddings V2.
2. Anthropic 모델은 첫 사용 때 사용 목적 양식(FTU)을 한 번 낸다(관리자 권한으로 콘솔·CLI, 확인 필요: 화면 문구).
3. 도쿄(ap-northeast-1): Cohere Rerank 3.5 사용 가능 확인(Q11).
4. 확인 호출:
   ```bash
   aws bedrock list-inference-profiles --region ap-northeast-2 \
     --query "inferenceProfileSummaries[?contains(inferenceProfileId,'claude')].inferenceProfileId"
   aws bedrock-runtime converse --model-id <위에서 고른 haiku 프로파일 ID> \
     --messages '[{"role":"user","content":[{"text":"ping"}]}]' --query 'output.message.content[0].text'
   ```
   나온 ID는 `config/models.yaml`에만 쓴다(코드 하드코딩 금지).

## 4. 한도 (Service Quotas, 서울)

| 항목 | 확인할 값 | 이유 |
|---|---|---|
| Lambda **Concurrent executions** | 새 계정은 낮게 잡혀 있을 수 있음(확인 필요) | 웹 예약 동시성 10을 쓰려면 여유가 필요. 낮으면 증가 요청(예 1000) |
| Bedrock 모델별 분당 토큰·요청 | 화면 값 기록 | 평가·Map 동시 5 |
| Textract 동시 작업(Q06) | 기록 | 스캔 쪽 |

## 5. 국가법령 Open API 키

1. **open.law.go.kr → Open API → 신청**(이메일 ID가 `OC` 값). 승인 메일 확인.
2. Data 스택 배포 뒤 값 넣기(코드·커밋 금지):
   ```bash
   aws secretsmanager put-secret-value --secret-id rqa/law-api --secret-string '{"oc":"<OC 값>"}'
   ```

## 6. WSL 도구

```bash
# AWS CLI v2 · Node 22 · CDK · uv · Docker buildx(arm64)
curl -s "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o /tmp/awscliv2.zip && unzip -q /tmp/awscliv2.zip -d /tmp && sudo /tmp/aws/install --update
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt-get install -y nodejs
sudo npm i -g aws-cdk@2
curl -LsSf https://astral.sh/uv/install.sh | sh
docker run --privileged --rm tonistiigi/binfmt --install arm64 && docker buildx create --use --name rqa
aws --version; node -v; cdk --version; uv --version; docker buildx ls | grep arm64
```
Docker Desktop(WSL 연동)이 없으면 먼저 설치한다.

## 7. CDK 부트스트랩 (처음 1번)

```bash
export ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
cdk bootstrap aws://$ACCOUNT/ap-northeast-2
cdk bootstrap aws://$ACCOUNT/ap-northeast-1     # 도쿄 리랭크 IAM만 쓰면 생략 가능(Q11 때 판단)
export CDK_CTX="-c account=$ACCOUNT -c allowed_accounts=$ACCOUNT -c env=dev -c phase=1"   # 커밋 금지
```
2차 권한 경계 부트스트랩·GitHub OIDC 역할은 Q17 때(05 §6.1).

## 8. 확인할 사실 (해당 단계에서)

| # | 확인 | 단계 |
|---|---|---|
| C1 | 플랜에서 글로벌 추론 호출 | 3절 |
| C2 | KB 숫자 필터 + HYBRID 동시 동작, 사이드카 이름 `X.txt.metadata.json` | P05 배포 |
| C3 | Glue Python Shell Python 버전 | P05 배포 |
| C4 | WSL arm64 빌드 시간(20분 넘으면 Actions arm64 runner) | P04 배포 |
| C5 | 법령 API 제·개정 이유 필드, EMA 날짜 칸, FDA Docket | P02·P03 |
| C6 | Strands·`mcp` 버전 고정(MCP SDK 2.x `MCPServer`) | P06 |
| C8 | AgentCore Gateway·Policy·Memory CDK 지원 | Q13·Q14 |
| C9 | Claude 5.5 서울 단가 | 3절 |

## 9. 끝낼 때 (매번)

```bash
cd infra/cdk && for s in RqaObservability RqaWeb RqaIngest RqaAgent RqaData RqaNetwork RqaSecurity; do cdk destroy $s $CDK_CTX --force; done
aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=rqa --query 'length(ResourceTagMappingList)'
```
남는 것(KB 데이터 소스 RETAIN, ECR 자산, Secrets·KMS 삭제 예약)은 05 §6.3 표대로 정리한다.
