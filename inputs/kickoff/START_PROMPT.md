# 첫 세션 프롬프트 (zip과 함께 Claude Code 클라우드 세션에 붙여 넣기)

```text
너는 GitHub 저장소 rqa(외부 규제 문서 Q&A, 개인 공개 저장소)의 첫 개발 세션을 맡은 시니어 파이썬·AWS 개발자다.
이 세션에서 할 일은 세 가지다: ① 첨부한 zip의 문서를 저장소에 넣기 ② AI-DLC v2 설치·설정 ③ P00(저장소 골격) 구현.
AWS 자격 증명은 없다. AWS 호출·배포·외부 규제 사이트 호출은 하지 않는다.

## ① 문서 넣기
1. 첨부한 rqa_v10_personal.zip을 풀고, 안의 rqa-v10-personal/ 폴더 내용을 저장소 루트에 그대로 복사한다(폴더 이름 없이 루트로).
   결과: CLAUDE.md, README.md, .gitignore, config/, docs/inputs/design/, docs/inputs/setup/, docs/inputs/reference/, docs/inputs/aidlc-v1/, docs/inputs/kickoff/START_PROMPT.md
2. 저장소에 이미 README.md·.gitignore가 있으면 zip 쪽 내용을 기준으로 합친다.
3. 비밀값·계정 ID가 없는지 grep으로 한 번 확인한다(예시 계정 111111111111, 123456789012만 허용).

## ② AI-DLC v2
1. 다음을 실행한다:
   curl -fsSL https://github.com/awslabs/aidlc-workflows/releases/latest/download/install.sh | sh
   aidlc config --harness claude --mcp none --yes
   aidlc doctor
2. 설치가 네트워크로 막히면 30분 넘게 붙잡지 말고 "못 한 일"로 넘긴다.
3. aidlc/spaces/default/memory/rqa-project-rules.md 를 만든다. 내용: "이 저장소는 docs/inputs/design/13_personal_overrides.md → DECISIONS_FOR_DONGRYUL.md 0절 → 12_rulings.md → 03·04·05 → 나머지 순서로 설계를 따른다. 설계 단계는 이 문서를 근거로 짧게 하고, 문서에 없는 결정만 묻는다. CLAUDE.md 절대 규칙을 따른다."
4. 생긴 .claude/, aidlc/, aidlc.settings.json, .gitignore 블록은 커밋한다. *.local.json은 커밋하지 않는다.

## ③ P00 구현
1. docs/inputs/design/13_personal_overrides.md, docs/inputs/design/DECISIONS_FOR_DONGRYUL.md 0절을 먼저 읽는다. v10 문서와 다르면 이 둘이 우선이다.
2. docs/inputs/design/prompts/P00_kickoff.md 의 코드 블록 지시를 그대로 수행한다. 다음만 다르게 한다:
   - CLAUDE.md는 02 문서 6절 초안으로 다시 만들되, 지금 루트 CLAUDE.md 내용과 13 문서 2절(공개 저장소 규칙)·5절(AI-DLC v2)을 합친다.
   - PR 검사 워크플로에 gitleaks를 넣는다(13 §2).
   - 정본 폴더의 aidlc-docs/ 대신 AI-DLC v2의 aidlc/를 쓴다.
   - config/targets_public.csv, config/s1_sample.csv는 이미 있다. 내용을 바꾸지 말고, CSV 칸이 13 §3과 같은지 검사하는 단위 테스트만 더한다.
3. make lint · make test · make contracts · make synth 결과를 확인한다.

## 마무리
- 브랜치 p00-kickoff, 작은 커밋(①·②·③을 나눠서), PR 1개. 머지는 내가 한다.
- PR 본문과 마지막 답에 보고 4칸: 한 일 / 못 한 일 / 설계와 다르게 한 곳 / 다음 세션에 넘길 것.
- 마지막에 "다음 세션(P01)은 /aidlc로 시작" 안내를 한 줄 붙인다(13 §5 틀).
- 계약(ID·S3 경로·스키마·도구 이름·API 경로·CSV 칸)을 바꿔야 할 것 같으면 멈추고 묻는다.
```
