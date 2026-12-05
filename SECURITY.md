# 보안 (SECURITY)

> 이 리포는 **Public**이다. 올라간 것은 이미 복사·색인됐다고 보고 움직인다.

## 1. 보안 문제 제보

- 공개 Issue에 쓰지 않는다. **Security → Report a vulnerability**(비공개 제보)로.
- 적을 것: 무엇이·어디서(파일·커밋)·어떻게 재현. 비밀값 자체는 적지 않는다.

## 2. 비밀이 커밋·push됐을 때

| 순서 | 할 일 |
| --- | --- |
| 1 | **키를 먼저 폐기·재발급**(AWS IAM 키 비활성화, 토큰 revoke). 기록 지우기보다 먼저 |
| 2 | 무슨 종류의 비밀인지, 어느 커밋인지 적어 둠(`HANDOFF.md`) |
| 3 | AWS면 CloudTrail, API 키면 그 서비스 사용 기록에서 그 키로 한 호출 확인 |
| 4 | 기록 정리(히스토리 다시 쓰기)는 키를 폐기했으면 보통 하지 않는다. Public이라 이미 복사됐다고 본다 |

## 3. 막는 장치

| 장치 | 어디 |
| --- | --- |
| `.gitignore`에 `.env`·`*.pem`·`*.key`·`.aws/` | 리포 |
| 커밋 전 검사 `scripts/check-policy.sh --staged` | `pre-commit` 훅(clone마다 켜기) |
| 같은 검사 + Action SHA 고정 + gitleaks(전체 git 기록) | CI `policy` |
| Secret scanning · Push protection · Dependabot alerts | GitHub 설정([가이드 4절](docs/guide/github-settings.md#4-보안actions)) |

- 클라우드·모델 인증은 PC의 CLI 프로파일·SSO·Claude Code 로그인으로만. 키를 파일·코드·문서에 두지 않는다.
- GitHub Actions에는 장기 키를 넣지 않는다. 배포·평가는 OIDC 역할 + 수동 승인 환경만(2차 Q17).
- 계정 값이 든 `cdk.context.json` · `cdk-outputs.json` · `*.local.json` · `.env`는 커밋하지 않는다(`cdk.context.json`·`cdk-outputs.json`·`.env`는 이미 `.gitignore`에, 나머지는 P00에서 더함). 실제 계정 ID·ARN·버킷 이름·이메일도 문서에 쓰지 않는다.
- 예시 데이터는 모두 가짜. 회사 내부 정보·실데이터 금지. AWS 계정 ID는 예시 `111111111111`·`123456789012`만(`check-policy.sh`가 검사).
