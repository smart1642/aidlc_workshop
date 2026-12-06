#!/usr/bin/env bash
# AGENTS.md "금지 사항" checked by a machine (bash + git only, no network, stack-independent).
#
#   1. No committed .env file (only .env.example).
#   2. No secret-looking value (cloud keys, API keys, private keys, tokens) in tracked files.
#   3. No tracked file under an internal-only folder (internal/, private/, 사내/).
#   4. GitHub Actions pinned to a full commit SHA. Write permission only as `id-token: write` at job level
#      (indented, not the top `permissions:`) in cd.yml and eval.yml (OIDC, Q17, 13-infra-security-ops.md 7.1
#      #7); no `write-all`; no `pull_request_target` or `workflow_run` trigger.
#   5. No real AWS account id in an ARN or an account field; only the documented examples 111111111111 and
#      123456789012 are allowed (inputs/design/13_personal_overrides.md 2).
#   6. Fixture size and format (agent-docs/design/15-test-strategy.md 8 #11): files under tests/, */tests/ and
#      contracts/examples/ are at most 50KB; .pdf/.hwp/.hwpx only under tests/golden/parse/. Exceptions go in
#      FIXTURE_ALLOW with a reason.
#   7. No CDK account values or personal settings: cdk.context.json, cdk-outputs*.json, *.local.json
#      (AGENTS.md 7 "공개 리포", P01).
#   8. config/sources*.yaml (06-collect-dates.md 3.1, P02): robots.respect stays true, no robots_override
#      (allowed only from Q02 with a reason, by PR), no e-mail address in user_agent (D-028), no wildcard
#      in allowed_domains.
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

# 7. CDK local files (account values, SSM copies, personal settings)
while IFS= read -r f; do
  case "$(basename "$f")" in
    cdk.context.json|cdk-outputs*.json|*.local.json) report cdkfile "$f (local CDK/personal file; never commit)" ;;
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

# 5. AWS account ids: inside an ARN, or after an account / account_id / accountId key (any case).
ACCOUNT_RE='arn:aws[a-z-]*:[a-z0-9-]*:[a-z0-9-]*:[0-9]{12}:|account(_?id)?["'"'"']?[[:space:]]*[=:][[:space:]]*["'"'"']?[0-9]{12}([^0-9]|$)'
ALLOWED_ACCOUNTS='111111111111|123456789012'

while IFS= read -r f; do
  [ -f "$f" ] || [ "$mode" = staged ] || continue
  [ "$f" = scripts/check-policy.sh ] && continue
  text=$(content_of "$f" | grep -aI '') || true
  [ -z "$text" ] && continue

  for entry in "${SECRETS[@]}"; do
    re=${entry%%|*}; what=${entry##*|}
    if printf '%s\n' "$text" | grep -Eq -- "$re"; then report secret "$f ($what)"; fi
  done

  if printf '%s\n' "$text" | grep -Eio -- "$ACCOUNT_RE" | grep -Eo '[0-9]{12}' | grep -Evq "^($ALLOWED_ACCOUNTS)$"; then
    report account "$f (AWS account id; use 111111111111 or 123456789012)"
  fi
done <<< "$files"

# 4. workflows
while IFS= read -r f; do
  case "$f" in .github/workflows/*.yml|.github/workflows/*.yaml) ;; *) continue ;; esac
  [ -f "$f" ] || continue
  while IFS= read -r line; do
    ref=${line#*uses:}; ref=${ref# }; ref=${ref%% *}
    case "$ref" in ./*) continue ;; esac
    printf '%s' "$ref" | grep -Eq '@[0-9a-f]{40}$' || report action "$f ($ref is not pinned to a commit SHA)"
  done < <(grep -E '^\s*-?\s*uses:' "$f")
  base=${f##*/}
  while IFS= read -r line; do
    key=${line%%:*}; indent=${key%%[! ]*}; key=${key#"$indent"}
    if [ "$key" = id-token ] && [ "${#indent}" -ge 6 ] && { [ "$base" = cd.yml ] || [ "$base" = eval.yml ]; }; then
      continue
    fi
    report perms "$f ($key: write; only job-level id-token: write in cd.yml / eval.yml)"
  done < <(grep -E '^ *[a-z-]+: *write *(#.*)?$' "$f")
  if grep -Eq 'write-all' "$f"; then report perms "$f (write-all)"; fi
  if grep -Eq '^\s*-?\s*(pull_request_target|workflow_run)\b' "$f"; then
    report perms "$f (pull_request_target / workflow_run trigger)"
  fi
done <<< "$files"

# 6. fixtures: size and format
FIXTURE_MAX_BYTES=51200
# "path|reason" lines for files that must break the rules (none yet).
FIXTURE_ALLOW=()
allowed_fixture() {
  local entry
  [ "${#FIXTURE_ALLOW[@]}" -eq 0 ] && return 1
  for entry in "${FIXTURE_ALLOW[@]}"; do [ "${entry%%|*}" = "$1" ] && return 0; done
  return 1
}
size_of() { if [ "$mode" = staged ]; then git cat-file -s ":$1" 2>/dev/null; else wc -c < "$1" 2>/dev/null; fi; }
while IFS= read -r f; do
  [ -f "$f" ] || [ "$mode" = staged ] || continue
  allowed_fixture "$f" && continue
  case "$f" in
    tests/golden/parse/*) ;;
    *.pdf|*.PDF|*.hwp|*.HWP|*.hwpx|*.HWPX) report fixture "$f (.pdf/.hwp/.hwpx only under tests/golden/parse/)" ;;
  esac
  case "$f" in
    tests/*|*/tests/*|contracts/examples/*)
      size=$(size_of "$f" | tr -d ' ')
      if [ -n "$size" ] && [ "$size" -gt "$FIXTURE_MAX_BYTES" ]; then
        report fixture "$f ($size bytes > 50KB; write a shorter excerpt)"
      fi
      ;;
  esac
done <<< "$files"

# 8. sources.yaml policy (respect robots, no override, no contact in the template, exact hosts)
EMAIL_RE='[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
while IFS= read -r f; do
  case "$f" in config/sources*.yaml|config/sources*.yml) ;; *) continue ;; esac
  [ -f "$f" ] || [ "$mode" = staged ] || continue
  text=$(content_of "$f" | sed 's/[[:space:]]#.*$//; /^[[:space:]]*#/d') || true
  if printf '%s\n' "$text" | grep -Eiq 'respect[[:space:]]*:[[:space:]]*(false|no|off)\b'; then
    report sources "$f (robots.respect must stay true)"
  fi
  if printf '%s\n' "$text" | grep -q 'robots_override'; then
    report sources "$f (robots_override: only from Q02, with a reason, by PR)"
  fi
  if printf '%s\n' "$text" | grep -E 'user_agent' | grep -Eq -- "$EMAIL_RE"; then
    report sources "$f (e-mail in user_agent; the contact comes from CDK context collector_contact)"
  fi
  if printf '%s\n' "$text" | awk '
      /allowed_domains[[:space:]]*:/ { on = 1; if ($0 ~ /\*/) bad = 1; next }
      on && /^[[:space:]]*-/ { if ($0 ~ /\*/) bad = 1; next }
      { on = 0 }
      END { exit bad ? 0 : 1 }'; then
    report sources "$f (wildcard in allowed_domains; list exact hosts)"
  fi
done <<< "$files"

if [ "$fail" -ne 0 ]; then
  echo "check-policy: FAILED (see AGENTS.md 3. 금지 사항, SECURITY.md)"; exit 1
fi
echo "check-policy: OK ($(printf '%s\n' "$files" | wc -l | tr -d ' ') files)"
