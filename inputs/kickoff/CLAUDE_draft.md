# CLAUDE.md — rqa (외부 규제 문서 Q&A, 개인 프로젝트)

> 임시본. P00 작업이 `docs/inputs/design/02_repo_and_conventions.md` 6절 초안으로 다시 만들고, 이 파일의 내용을 합친다(지우지 않는다).

## 먼저 읽기
1. `docs/inputs/design/13_personal_overrides.md` — **v10 문서와 다르면 이것이 우선**
2. `docs/inputs/design/DECISIONS_FOR_DONGRYUL.md` 0절(답) → `12_rulings.md` → `00_README.md` → 01 → 02 → 03 → 04 → 맡은 영역 문서

## 지금 꼭 지킬 것
- 범위는 1차 + 2차 전부. 1차/2차는 만드는 순서다(13 §4).
- 공개 저장소다. 계정 ID·ARN·실제 리소스 이름·비밀값·조직 이름·비공개 데이터를 커밋하지 않는다(13 §2).
- 클라우드 세션에서는 AWS를 호출·배포하지 않는다. 코드·단위 테스트·`cdk synth`까지. 배포는 사람이 WSL에서.
- 계약(ID·S3 경로·스키마·도구 이름·API 경로·결과 CSV 18칸)을 바꿔야 하면 코드를 쓰지 말고 묻는다.
- 외부 규제 사이트는 테스트에서 부르지 않는다(`tests/live`는 수동).
- 작업 방식은 AI-DLC v2(`/aidlc`). 세션 하나 = 작업 하나 = PR 하나(13 §5).
- 답과 PR 본문은 한국어, 결론 먼저. 확인한 사실과 추정을 나눠 적는다.
