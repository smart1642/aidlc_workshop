# archive

**끝난·대체된 문서**를 지우지 않고 옮겨 둔 곳. 옛 경로 앞에 `archive/`를 붙인 자리로 `git mv`하고 아래 표에 한 줄. 보관 문서는 고치지 않는다([`AGENTS.md`](../AGENTS.md) 4절).

| 문서 (옛 자리) | 이유 | 대신 볼 문서 |
| --- | --- | --- |
| [`team-plan-aidlc-v1-kiro.md`](team-plan-aidlc-v1-kiro.md) (초안 브랜치 `claude/gallant-allen-profey`의 `CONTRIBUTING.md`·`docs/aidlc-*.md`·`docs/github-settings.md`·`docs/inputs/*`, 이 세션 첫 판 `b6f3ce9`의 팀 문서) | 4인 협업·AI-DLC v1·Kiro 안을 1인·v2·Claude Code로 바꿈(D-013). 여러 문서를 한 장으로 요약 | [`CONTRIBUTING.md`](../CONTRIBUTING.md), [`aidlc-setup.md`](docs/guide/aidlc-setup.md)(보관, b 리포 용) |
| [`agent-docs/DECISIONS.md`](agent-docs/DECISIONS.md) | 리포 분리로 새로 씀(D-105). 분리 전 전체 기록 | [`agent-docs/DECISIONS.md`](../agent-docs/DECISIONS.md) |
| [`docs/guide/aidlc-setup.md`](docs/guide/aidlc-setup.md) | AI-DLC를 a에서 뺌(D-105) | b 리포 `rqa-aidlc` |

AI-DLC 런타임 `.claude/`·`aidlc/`는 보관하지 않고 지웠다. b 리포(`rqa-aidlc`)와 git 기록(태그 `design-baseline-v1`)에 있다.
