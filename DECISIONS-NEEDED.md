# DECISIONS-NEEDED — 내가 정할 것

> 사람(동률)이 정할 것만 모은 **한 곳**. 확인할 것은 [`HANDOFF.md`](HANDOFF.md).
> ✍️ **직접 채울 항목**: 표의 **"결정"** 칸. "추천대로"만 적어도 된다. 정하면 [`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md)에 D-번호로 기록하고 행을 지운다.

## 1. 지금 정할 것

| ID | 무엇을 정하나 | 선택지 | 추천 | 이유 | 결정 |
| --- | --- | --- | --- | --- | --- |
| N-1 | AI-DLC 버전 | A. v1.0.1(Kiro steering 규칙) 유지 · B. v2(2.11.x, `aidlc` CLI 방식, aidlc-poc와 같음) | **A** | 이전 초안에서 v1로 잡았고, 4명이 Kiro IDE만으로 바로 시작 가능. v2는 CLI·상태 구조가 달라 팀 절차를 다시 써야 함 | |
| N-2 | 리포 공개 범위 | A. Public 유지 · B. Private 전환 | **A** | Public이라 무료로 ruleset·Secret scanning·Actions 무제한. 회사 정보 금지 규칙은 이미 있음. Private이면 ruleset에 유료 플랜 필요 | |

## 2. 참고 (이미 정해진 것)

| 묶음 | 결과 |
| --- | --- |
| 리포 방침 전체 | 이전 초안 + 형제 리포(aidlc-poc, agent-dev) 기준으로 에이전트가 정함 → D-001~D-012. 반대 의견이 있으면 알려 주면 바꿈 |
