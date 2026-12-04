# 보안 (SECURITY)

> 이 리포는 **Public**이다. 올라간 것은 이미 복사·색인됐다고 보고 움직인다.

## 1. 보안 문제 제보

- 공개 Issue에 쓰지 않는다. **Security → Report a vulnerability**(비공개 제보) 또는 리드(동률)에게 직접.
- 적을 것: 무엇이·어디서(파일·커밋)·어떻게 재현. 비밀값 자체는 적지 않는다.

## 2. 비밀이 커밋·push됐을 때

| 순서 | 할 일 |
| --- | --- |
| 1 | **키를 먼저 폐기·재발급**(AWS IAM 키 비활성화, 토큰 revoke). 기록 지우기보다 먼저 |
| 2 | 리드에게 알림: 무슨 종류의 비밀인지, 어느 커밋인지 |
| 3 | AWS면 CloudTrail에서 그 키로 한 호출 확인 |
| 4 | 기록 정리는 리드가 판단(공유 브랜치 기록 다시 쓰기는 팀 전체 재clone이 필요) |

## 3. 막는 장치

| 장치 | 어디 |
| --- | --- |
| `.gitignore`에 `.env`·`*.pem`·`*.key`·`.aws/` | 리포 |
| 커밋 전 검사 `scripts/check-policy.sh --staged` | `pre-commit` 훅(clone마다 켜기) |
| 같은 검사 + Action SHA 고정 | CI `policy` |
| Secret scanning · Push protection · Dependabot alerts | GitHub 설정([가이드 5절](docs/guide/github-settings.md#5-보안actions)) |

- AWS 인증은 각자 로컬 AWS CLI 프로파일·SSO로만. 키를 파일·코드·문서에 두지 않는다.
- 예시 데이터는 모두 가짜. 회사 내부 정보·실데이터 금지.
