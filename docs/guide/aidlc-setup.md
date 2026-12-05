# AI-DLC v2 설치·사용 (VS Code + Claude Code)

> 기준: AI-DLC **2.11.3**(`awslabs/aidlc-workflows` 릴리스 `v2.11.3`, aidlc-poc와 같은 버전), copy-runtime의 **Claude Code용 런타임**(`runtime/claude/`). Kiro는 쓰지 않는다.
> 한 번만 설치한다. 끝나면 [`HANDOFF.md`](../../HANDOFF.md) 2절에 체크.

## 1. 준비물

| 무엇 | 확인 명령 | 정상 |
| --- | --- | --- |
| VS Code + Claude Code 확장 | 확장 패널에서 "Claude Code" | 설치·로그인됨 |
| bun (AI-DLC 도구·훅이 bun으로 돎) | `bun --version` | 1.x |
| git, sha256sum(macOS는 shasum) | `git --version` | — |

- bun 설치: <https://bun.sh> 안내대로(Windows는 PowerShell 설치 명령). 설치 뒤 VS Code를 다시 연다.

## 2. 설치 후 폴더

```text
aidlc_workshop/
├── .claude/                 ← AI-DLC 런타임(agents·hooks·skills·tools·rules·settings.json)  [커밋, 고치지 않음]
│   └── settings.local.json  ← 개인 설정(모델·환경 변수)                                    [git 제외]
├── aidlc/
│   └── spaces/default/
│       ├── memory/          ← 프로젝트 규칙·메모(project.md 등). 여기만 사람이 고침            [커밋]
│       └── intents/<YYMMDD>-<label>/   ← intent별 산출물: aidlc-state.md, audit/, <phase>/<stage>/  [커밋]
├── .gitignore               ← AI-DLC가 `BEGIN AI-DLC:gitignore` 블록을 추가함. 블록 안은 고치지 않음
└── CLAUDE.md                ← 이 리포 지침(AGENTS.md import). .claude/CLAUDE.md는 AI-DLC 것
```

## 3. 설치 절차

작업 브랜치에서 한다(`chore/aidlc-2.11.3`).

```bash
git switch develop && git pull
git switch -c chore/aidlc-2.11.3

V=2.11.3
F=aidlc-copy-runtime-$V.tar.gz
TMP=$(mktemp -d)
curl -fsSL -o "$TMP/$F"        "https://github.com/awslabs/aidlc-workflows/releases/download/v$V/$F"
curl -fsSL -o "$TMP/$F.sha256" "https://github.com/awslabs/aidlc-workflows/releases/download/v$V/$F.sha256"
echo "948a54b0c699e3796a376965127a363dddfe8f3eb4fee32b00739453be9935d8  $TMP/$F" | sha256sum -c -
tar -xzf "$TMP/$F" -C "$TMP" runtime/claude
cp -R "$TMP/runtime/claude/." .
```

- 정상 신호: `sha256sum`이 `OK`. 아니면 멈춘다(받은 파일이 다름). macOS는 `sha256sum -c -` 대신 `shasum -a 256 -c -`.
- 체크섬 출처: aidlc-poc `vendor/aidlc-template/README.md`(고정값). `.sha256` 파일은 `config`가 다시 대조하려고 옆에 둔다. 다른 버전은 그 릴리스의 `.sha256` 값.

이어서 설정(외부 MCP 서버는 끔 — 필요해지면 나중에 켠다):

```bash
bun .claude/tools/aidlc.ts config --harness claude --mcp none --from "$TMP/$F"
```

- 질문이 나오면: 모델 공급자는 **Claude Code 기존 로그인 그대로**(구독), 상태 표시줄은 원하는 대로.
- 정상 신호: `configured … for Claude Code 2.11.3`. `.gitignore` 끝에 `# BEGIN AI-DLC:gitignore` 블록이 붙는다(로컬 작업 파일 제외). 이 리포 내용은 그대로인지 `git diff .gitignore`로 확인.

검사·커밋:

```bash
bun .claude/tools/aidlc.ts --doctor
bash scripts/check-policy.sh
git add -A && git commit -m "chore(aidlc): AI-DLC 2.11.3 설치"
git push -u origin HEAD          # → develop PR, Squash
```

- 정상 신호: `--doctor` `0 problems`. 처음엔 경고 2개("hooks have not run yet", "uncommitted change(s) under aidlc/")가 정상 — 4절 뒤·커밋 뒤 사라짐. `check-policy: OK`.

## 4. VS Code에서 처음 켜기

1. 리포 폴더를 VS Code로 열고 Claude Code 패널을 연다.
2. 훅 승인 요청이 뜨면 승인(또는 `/hooks`에서 승인) → **Claude Code를 완전히 다시 시작**(`/clear`로는 안 됨).
3. `/aidlc --doctor` → 오류 0.
4. `aidlc/spaces/default/memory/project.md`에 프로젝트 이름·메모·규칙을 적는다(모든 단계가 읽음).

## 5. 사용

| 하고 싶은 것 | 입력 |
| --- | --- |
| 새 일 시작 | `/aidlc --scope <이름> <만들 것 설명>` — rqa 작업 단위의 scope 추천과 시작 문구는 [`14-delivery-plan.md`](../../agent-docs/design/14-delivery-plan.md) 9절 |
| 스코프 지정 | `/aidlc --scope <express·classic 등> <설명>` |
| 특정 단계로 | `/aidlc --stage <slug>`, `/aidlc --phase <name>` |
| 깊이·리뷰 조절 | `/aidlc --depth <level>`, `/aidlc --review <adversarial·advisory·none>` |
| 계획 제안받기 | `/aidlc compose "<task>"` |
| 비용·기록 보기 | `/aidlc-session-cost`, `/aidlc-replay` |
| 버전 | `/aidlc --version` |

- 질문·게이트에는 **내가 직접** 답·승인한다. 에이전트가 대신 답하거나 승인하지 않는다([`AGENTS.md`](../../AGENTS.md) 3절).
- intent 하나를 시작할 때 브랜치를 딴다(`feat/<label>`), 게이트 승인마다 커밋 `aidlc(<label>): <단계> 승인`, intent가 끝나면 PR([`CONTRIBUTING.md`](../../CONTRIBUTING.md) 2.2).
- 세션이 끊겨도 `/aidlc`를 다시 부르면 `aidlc-state.md`를 읽고 이어 간다.

## 6. 버전 올리기

1. 새 릴리스의 CHANGELOG에서 "Breaking for scripts"·"Changed default"를 먼저 읽는다.
2. `chore/aidlc-<새 버전>` 브랜치에서 3절을 새 버전·새 체크섬으로 다시(같은 파일을 덮어씀).
3. `--doctor` 오류 0 → PR. 진행 중인 intent가 있으면 끝낸 뒤 올린다.
4. 이 문서 맨 위 버전, `agent-docs/DECISIONS.md`에 한 줄.
