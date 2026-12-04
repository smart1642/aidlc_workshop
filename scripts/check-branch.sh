#!/usr/bin/env bash
# Branch name and PR target rule (CONTRIBUTING.md 1).
#
# Usage: bash scripts/check-branch.sh <head-branch> <base-branch>
#   CI passes github.head_ref and github.base_ref. Locally: bash scripts/check-branch.sh "$(git branch --show-current)" develop
set -u
head=${1:?usage: check-branch.sh <head> <base>}
base=${2:?usage: check-branch.sh <head> <base>}

echo "PR: ${head} -> ${base}"
err() { echo "::error::$1"; echo "check-branch: FAIL — $1"; exit 1; }

KINDS='inception|feat|fix|design|refactor|test|cr|adopt|docs|chore'
work_re="^(${KINDS})/[a-z0-9][a-z0-9.-]*$"
hotfix_re='^hotfix/[a-z0-9][a-z0-9.-]*$'
# Session or bot branches keep the names they are given (CONTRIBUTING.md 1.2).
external_re='^(claude|dependabot)/.+$'

case "$base" in
  main)
    if [ "$head" = develop ] || [[ "$head" =~ $hotfix_re ]]; then echo "check-branch: OK"; exit 0; fi
    err "main 으로는 develop(릴리즈) 또는 hotfix/* 만 PR 할 수 있습니다."
    ;;
  develop)
    [ "$head" = main ] && { echo "check-branch: OK (hotfix 반영)"; exit 0; }
    [[ "$head" =~ ^hotfix/ ]] && err "hotfix/* 는 main 으로 PR 한 뒤 main -> develop 으로 반영합니다."
    if [[ "$head" =~ $work_re ]] || [[ "$head" =~ $external_re ]]; then echo "check-branch: OK"; exit 0; fi
    err "브랜치 이름 규칙 위반: <${KINDS}>/<영문 소문자-kebab> (CONTRIBUTING.md 1.2)"
    ;;
  *)
    err "PR 대상은 develop 또는 main 만 됩니다 (받은 것: ${base})."
    ;;
esac
