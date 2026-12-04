## 요약

<!-- 무엇을 왜 바꿨는지 한두 줄. PR 제목은 커밋 형식: <type>(<scope>): <요약> (Squash 때 그대로 커밋 메시지가 됨) -->

## 종류·연결

- 종류: <!-- inception / feat(unit) / fix / design / refactor / test / cr / adopt / docs / chore / release / hotfix -->
- Unit: <!-- 해당 시 Unit 이름 -->
- Issue: <!-- Closes #번호 -->
- 결정: <!-- 예: D-003 (agent-docs/DECISIONS.md) -->
- 참고 출처(adopt): <!-- 외부 자료·저장소 이름 -->

## AI-DLC 진행

<!-- 이번 PR에서 승인된 AI-DLC 단계. 해당 없으면 지움 -->

- [ ] (예) Functional Design 승인

## 확인

- [ ] 최신 `develop`을 로컬에서 머지했다
- [ ] 내 Unit·주제 밖 파일을 고치지 않았다 (`aidlc-state.md` 충돌 때 다른 Unit 상태를 지우지 않았다)
- [ ] `bash scripts/check-policy.sh` · `bash scripts/lint-md.sh` 통과 (스택이 정해진 뒤에는 빌드·테스트도)
- [ ] `CHANGELOG.md` "미배포"에 한 줄 (사람이 볼 변경일 때)
- [ ] 직접 확인하지 못한 것은 `HANDOFF.md`에 "할 일 → 체크 조건"으로 남겼다
- [ ] 비밀·회사 내부 정보·실데이터 없음, AI-DLC 승인 장치 우회 없음
- [ ] 머지 방식: 작업 브랜치 → develop **Squash** / develop → main **Merge commit**

## 리뷰 포인트

-
