## 요약

<!-- 무엇을 왜 바꿨는지 한두 줄. PR 제목은 커밋 형식: <type>(<scope>): <요약> (Squash 때 그대로 커밋 메시지가 됨) -->

## 종류·연결

- 종류: <!-- feat / fix / design / refactor / test / cr / adopt / docs / chore / release / hotfix -->
- AI-DLC intent: <!-- 예: aidlc/spaces/default/intents/261204-order-dashboard (해당 없으면 지움) -->
- 결정: <!-- 예: D-003 (agent-docs/DECISIONS.md) -->
- 참고 출처(adopt): <!-- 외부 자료·저장소 이름 -->

## 확인

- [ ] 최신 `develop`을 머지했다, diff 전체를 한 번 읽었다(범위 밖 파일 없음)
- [ ] `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` 통과 (스택이 정해진 뒤에는 빌드·테스트, AI-DLC 설치 뒤에는 `--doctor`도)
- [ ] `CHANGELOG.md` "미배포"에 한 줄 (사람이 볼 변경일 때)
- [ ] 직접 확인하지 못한 것은 `HANDOFF.md`에 "할 일 → 체크 조건"으로 남겼다
- [ ] 비밀·회사 내부 정보·실데이터 없음, AI-DLC 승인 장치 우회 없음, 게이트 답·승인은 내가 함
