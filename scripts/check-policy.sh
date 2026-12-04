#!/usr/bin/env bash
# AGENTS.md "금지 사항" checked by a machine (bash + git only, no network, stack-independent).
#
#   1. No committed .env file (only .env.example).
#   2. No secret-looking value (cloud keys, API keys, private keys, tokens) in tracked files.
#   3. No tracked file under an internal-only folder (internal/, private/, 사내/).
#   4. No assignment of an AI-DLC human-approval bypass variable (AIDLC_SKIP_*, AIDLC_DISABLE_*, AIDLC_UNATTENDED).
#   5. GitHub Actions pinned to a full commit SHA; no workflow asks for write permissions.
#   6. No real AWS account id in an ARN or an account field; only the documented examples 111111111111 and
#      123456789012 are allowed (docs/inputs/design/13_personal_overrides.md 2).
#
# The AI-DLC runtime copied from the official release (.claude/ except settings files) is skipped for 4 only: its own
# code names the bypass variables to remove them. .claude/settings*.json and every other file are still checked.
#
# Usage: bash scripts/check-policy.sh [--staged]
#   (default) every tracked file      --staged  only files staged for commit (pre-commit hook)
set -u
cd "$(git rev-parse --show-toplevel)" || exit 2

mode=all
[ "${1:-}" = "--staged" ] && mode=staged

if [ "$mode" = staged ]; then
  files=$(git diff --cached --name-only --diff-filter=ACMR)
else
  files=$(git ls-files)
fi
[ -z "$files" ] && { echo "check-policy: no files to check"; exit 0; }

fail=0
report() { echo "FAIL [$1] $2"; fail=1; }

# 1. .env files
while IFS= read -r f; do
  case "$(basename "$f")" in
    .env.example) ;;
    .env|.env.*) report env "$f (commit only .env.example)" ;;
  esac
done <<< "$files"

# 3. internal-only folders
while IFS= read -r f; do
  case "$f" in
    internal/*|private/*|사내/*|*/internal/*|*/private/*|*/사내/*) report folder "$f (internal-only folder)" ;;
  esac
done <<< "$files"

# Read the staged content in --staged mode, the working copy otherwise.
content_of() { if [ "$mode" = staged ]; then git show ":$1" 2>/dev/null; else cat -- "$1" 2>/dev/null; fi; }

SECRETS=(
  'AKIA[0-9A-Z]{16}|AWS access key id'
  'ASIA[0-9A-Z]{16}|AWS temporary access key id'
  'aws_secret_access_key[[:space:]]*[=:][[:space:]]*["'"'"']?[A-Za-z0-9/+=]{40}|AWS secret access key'
  'aws_session_token[[:space:]]*[=:][[:space:]]*["'"'"']?[A-Za-z0-9/+=]{40,}|AWS session token'
  'sk-ant-[A-Za-z0-9_-]{20,}|Anthropic API key'
  'sk-proj-[A-Za-z0-9_-]{40,}|OpenAI API key'
  'gh[pousr]_[A-Za-z0-9]{36,}|GitHub token'
  'github_pat_[A-Za-z0-9_]{22,}|GitHub fine-grained token'
  'xox[abpr]-[0-9A-Za-z-]{10,}|Slack token'
  '-----BEGIN [A-Z ]*PRIVATE KEY-----|private key'
  'eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|JWT'
)

# 6. AWS account ids: inside an ARN, or after an account / account_id / accountId key (any case).
ACCOUNT_RE='arn:aws[a-z-]*:[a-z0-9-]*:[a-z0-9-]*:[0-9]{12}:|account(_?id)?["'"'"']?[[:space:]]*[=:][[:space:]]*["'"'"']?[0-9]{12}([^0-9]|$)'
ALLOWED_ACCOUNTS='111111111111|123456789012'

# 4. AI-DLC approval bypass: an assignment (VAR=..., VAR: ..., "VAR": ... in JSON, export VAR=...) — prose that only
#    names the variable is fine.
BYPASS_RE='(^|[^A-Za-z0-9_])(export[[:space:]]+)?AIDLC_(SKIP_[A-Z0-9_]+|DISABLE_[A-Z0-9_]+|UNATTENDED)["'"'"']?[[:space:]]*[=:]'

while IFS= read -r f; do
  [ -f "$f" ] || [ "$mode" = staged ] || continue
  [ "$f" = scripts/check-policy.sh ] && continue
  vendor=0
  case "$f" in
    .claude/settings*.json) ;;
    .claude/*) vendor=1 ;;
  esac
  text=$(content_of "$f" | grep -aI '') || true
  [ -z "$text" ] && continue

  for entry in "${SECRETS[@]}"; do
    re=${entry%%|*}; what=${entry##*|}
    if printf '%s\n' "$text" | grep -Eq -- "$re"; then report secret "$f ($what)"; fi
  done

  if [ "$vendor" = 0 ] && printf '%s\n' "$text" | grep -Eq -- "$BYPASS_RE"; then report bypass "$f (AI-DLC approval bypass variable)"; fi

  if printf '%s\n' "$text" | grep -Eio -- "$ACCOUNT_RE" | grep -Eo '[0-9]{12}' | grep -Evq "^($ALLOWED_ACCOUNTS)$"; then
    report account "$f (AWS account id; use 111111111111 or 123456789012)"
  fi
done <<< "$files"

# 5. workflows
while IFS= read -r f; do
  case "$f" in .github/workflows/*.yml|.github/workflows/*.yaml) ;; *) continue ;; esac
  [ -f "$f" ] || continue
  while IFS= read -r line; do
    ref=${line#*uses:}; ref=${ref# }; ref=${ref%% *}
    case "$ref" in ./*) continue ;; esac
    printf '%s' "$ref" | grep -Eq '@[0-9a-f]{40}$' || report action "$f ($ref is not pinned to a commit SHA)"
  done < <(grep -E '^\s*-?\s*uses:' "$f")
  if grep -Eq '^\s*[a-z-]+:\s*write\s*$|^\s*permissions:\s*write-all' "$f"; then report perms "$f (write permission)"; fi
done <<< "$files"

if [ "$fail" -ne 0 ]; then
  echo "check-policy: FAILED (see AGENTS.md 3. 금지 사항, SECURITY.md)"; exit 1
fi
echo "check-policy: OK ($(printf '%s\n' "$files" | wc -l | tr -d ' ') files)"
