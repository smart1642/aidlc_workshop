# Unit 배정표

> ✍️ **직접 채울 항목**: 아래 표 전체. 통합 Inception의 `aidlc-docs/inception/application-design/unit-of-work.md`가 확정되면 리드가 채워 `docs:` PR로 반영.
> 절차는 [팀 진행 절차 3·4절](aidlc-team-workflow.md#3-unit-배정).

| Unit | 담당 | 의존 Unit | 소스 폴더 | 브랜치 | Issue | 상태 |
| --- | --- | --- | --- | --- | --- | --- |
| (예) common | 동률 | — | `services/common/` | `feat/common` | #0 | 대기 |

- 상태: `대기` → `진행` → `리뷰` → `완료`. PR이 머지되면 `완료`.
- 소스 폴더는 Unit끼리 겹치지 않게 나눈다. 공통 코드는 별도 Unit.
- 인터페이스(API·이벤트·테이블)를 먼저 합의한 경우 아래에 한 줄씩 적는다.

## 합의한 인터페이스

| 제공 Unit | 사용 Unit | 무엇 | 위치(산출물 경로) |
| --- | --- | --- | --- |
| | | | |
