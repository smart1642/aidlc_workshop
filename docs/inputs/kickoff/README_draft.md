# rqa — 외부 규제 문서 Q&A (개인 프로젝트)

규제 사이트 수집 → 날짜·개정 이력 → 조항 파싱 → Bedrock KB(Aurora pgvector) + 그래프 → Strands 에이전트(AgentCore) → 웹 채팅 → 평가.
AWS 서버리스, CDK(Python), 서울 리전. 개발은 Claude Code + AI-DLC v2.

## 문서
| 경로 | 내용 |
|---|---|
| `docs/inputs/design/13_personal_overrides.md` | **먼저 읽기.** v10과 다른 점(범위 전부·혼자·공개 저장소·AI-DLC v2) |
| `docs/inputs/design/DECISIONS_FOR_DONGRYUL.md` | 판단 목록. 0절이 답 |
| `docs/inputs/design/` | 개발 설계 v10 (00~12) |
| `docs/inputs/design/prompts/` | 세션 요청 P00~P08, 배포 체크리스트 P09, 2차 목록 P10(Q01~Q19) |
| `docs/inputs/setup/aws_setup.md` | 개인 AWS 계정 설정 |
| `config/targets_public.csv` · `s1_sample.csv` · `targets_notes.md` | 수집 대상 247행 · 표본 50행 · 근거 |
| `docs/inputs/reference/` | 아키텍처 v10 HTML, 비용·로컬 구성(after/) |
| `docs/inputs/aidlc-v1/` | AI-DLC v1용 입력 문서(참고만) |

## 진행
P00 → P01 → (P02 → P03) ∥ P04 → P05 → P06 → P07 · P08 → Q01~Q19. 세션 1개 = AI-DLC 작업 1개 = PR 1개.
