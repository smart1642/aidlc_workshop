#!/usr/bin/env bash
# Commit message / PR title format (CONTRIBUTING.md 2.1, Conventional Commits).
#
# Usage:
#   bash scripts/check-commit-msg.sh <commit-msg-file>   # commit-msg hook
#   bash scripts/check-commit-msg.sh --text "<title>"    # CI: PR title (squash merge uses it as the commit subject)
set -u

if [ "${1:-}" = "--text" ]; then
  subject=${2:-}
else
  file=${1:?usage: check-commit-msg.sh <file> | --text <title>}
  # First line that is not a comment.
  subject=$(grep -v '^#' "$file" | head -n 1)
fi
subject=${subject%$'\r'}

# Messages made by git or bots keep their own form.
case "$subject" in
  "Merge "*|"Revert \""*|"fixup! "*|"squash! "*|"amend! "*|"Initial commit"|"Bump "*) exit 0 ;;
esac

TYPES='feat|fix|aidlc|docs|design|refactor|perf|test|build|ci|chore|revert|release'
re="^(${TYPES})(\([a-z0-9._/-]+\))?!?: [^ ].*"

if ! printf '%s' "$subject" | grep -Eq -- "$re"; then
  echo "commit-msg: FAIL — '<type>(<scope>): <요약>' 형식이 아닙니다 (CONTRIBUTING.md 2.1)"
  echo "  받은 것: $subject"
  echo "  type: ${TYPES//|/, }"
  echo "  예: feat(order-service): 주문 생성 API 구현"
  exit 1
fi

case "$subject" in
  *.) echo "commit-msg: FAIL — 요약 끝에 마침표를 쓰지 않습니다"; exit 1 ;;
esac

# Length is a warning only (Korean text is short in characters but wide on screen).
len=$(printf '%s' "$subject" | LC_ALL=C.UTF-8 wc -m | tr -d ' ')
if [ "$len" -gt 72 ]; then
  echo "commit-msg: 경고 — 제목이 ${len}자입니다. 72자 안으로 줄이는 것을 권합니다"
fi
exit 0
