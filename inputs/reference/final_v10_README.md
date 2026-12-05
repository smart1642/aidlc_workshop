# 최종 산출물 v10 (2026-12-03)

| 폴더·파일 | 누가 보나 | 내용 |
|---|---|---|
| `DECISIONS_FOR_DONGRYUL.md` | 동률 | **먼저 읽기.** 동률이 정할 것(A 12개), 추천대로 진행 중인 것(B), 확인할 사실(C) |
| `architecture/01-08_hackathon_architecture_v10.html` | 동률 | 해커톤 아키텍처 정본(2차까지 전체). "0 처음 읽기"·"데이터 모델"·"Production 확장" 탭 추가, 결정 113개 |
| `after/09_cost_after_hackathon_v10.html` | 동률 | 해커톤 이후 비용 절감 + 실험 메뉴(AWS·구독 쪽) |
| `after/10_local_pc_v10.html` | 동률 | 로컬 PC 구성 + 실험 메뉴(로컬 쪽) |
| `after/trend_sources.md` | 동률 | 실험 메뉴 조사 근거와 확인 못 한 것 |
| `share/share_phase1_v10.html` | 팀 공유 | **1차(쉬운 버전)** — 한 사이클을 끝까지 |
| `share/share_phase2_v10.html` | 팀 공유 | **2차(조금 더 복잡)** — 1차에 덧붙여 정교화 |
| `dev/00~12_*.md` | Claude Code · 동률 | 개발 설계 문서 13개(범위·저장소·데이터 모델·계약·IaC·수집·파싱/적재·그래프·도구/에이전트·웹·평가/운영·검토 판정) |
| `dev/prompts/` | 동률 → Claude Code | 세션별 지시 프롬프트 P00~P08, 사람용 리허설 체크리스트 P09, 2차 목록 P10 |
| `dev/aidlc/` | 현장(Kiro) | AI-DLC v1 입력 문서(비전·요구·제약·단위·수용 기준·골든셋 틀)와 쓰는 법 |

## 쓰는 순서
1. `DECISIONS_FOR_DONGRYUL.md`의 A를 정한다.
2. 팀에 `share/` 두 파일을 보낸다(1차부터).
3. 새 GitHub 저장소를 만들고 `dev/`를 `docs/inputs/design/`으로 넣는다(`aidlc/`는 `docs/inputs/aidlc-v1/`).
4. `dev/prompts/README.md`를 읽고 P00부터 세션 하나 = PR 하나로 돌린다. 배포와 실제 호출은 `P09_rehearsal_checklist.md`대로 WSL에서 한다.
5. 리허설이 끝나면 01-08 문서 "구현 시나리오·대응" 탭의 기준 값을 잰 값으로 고친다.
6. 현장에서는 `dev/aidlc/README.md`대로 한다.

## 알아 둘 것
- 개발 문서에서 `(제안)`은 원문 설계에 없어 새로 채운 것, `(확인 필요)`는 확인하지 못한 것이다.
- 문서끼리 다르면 `dev/12_rulings.md` → `03`·`04`·`05` → 나머지 순서로 따른다.
- 숫자 기준은 대부분 시작값(추정)이다.
