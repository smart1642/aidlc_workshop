#!/usr/bin/env bash
# Deploy lifecycle for people (agent-docs/design/13-infra-security-ops.md 6.2, D-093 · D-100).
#
# AGENTS ARE NOT ALLOWED TO RUN THIS SCRIPT (AGENTS.md 7 "AWS"): it calls real AWS. A person runs
# it from WSL through `make <target>` after `aws sso login` and `export CDK_CTX=...` (13 6.1).
#
#   outputs    SSM /rqa/infra/* -> cdk-outputs.json (local, never committed)
#   env        SSM /rqa/infra/* -> .env (RQA_* names, local, never committed)
#   deploy     build-lambdas -> synth -> stacks one by one in order (STACKS="RqaData" for some) -> outputs
#   pause      stop what runs (Scheduler · web concurrency 0 · running SF); deletes nothing
#   resume     web concurrency back (SCHEDULER=on also turns the Scheduler on)
#   down       delete RqaObservability · RqaWeb · RqaIngest · RqaAgent (repair / reinstall)
#   export     S3 data prefixes, registry, Aurora -> RQA_EXPORT_DIR outside the repo (13 6.7)
#   restore    RQA_EXPORT_DIR -> the freshly deployed bucket, registry and Aurora; counts compared
#   export-full  Aurora (CSV + JSONL) and the registry -> s3://rqa-data-*/export/{export_id}/, kept
#              30 days by the bucket lifecycle (Q18, D-156). Not a down-all backup (same bucket)
#   down-all   export -> down -> RqaData · RqaNetwork -> force-delete rqa/* secrets (SECURITY=1: also
#              RqaSecurity). Refused for profile=prodlike.
#   leftovers  list what is left (project=rqa resources, rqa/* secrets, log groups without
#              retention); FIX=1 cleans what 13 6.2 allows
#   user       first Cognito user from RQA_USER_EMAIL / RQA_USER_GROUP (default admin)
#
# Every target first checks that the caller's account is in allowed_accounts of CDK_CTX (13 5.4,
# D-102: the same value CDK uses). Resources a later card adds (Scheduler Q04, SF P02 · P05, web
# Lambda P07, Cognito P06) are skipped while they do not exist. Account values stay in variables.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

REGION=${AWS_REGION:-ap-northeast-2}
COMPUTE_STACKS=(RqaObservability RqaWeb RqaIngest RqaAgent)   # deleted by down, in this order
DEPLOY_ORDER=(RqaSecurity RqaNetwork RqaData RqaAgent RqaIngest RqaWeb RqaObservability)
WEB_FUNCTION=rqa-web-api
SCHEDULE=rqa-collect-daily
STATE_MACHINES=(rqa-collect rqa-ingest)
PY=${OPS_PYTHON:-uv run --locked python}   # tests point this at their own interpreter

die() { echo "ops: $*" >&2; exit 1; }
say() { echo "ops: $*"; }
ctx_value() { # ctx_value KEY -> value of "-c KEY=value" in CDK_CTX (empty if absent)
  local word
  for word in ${CDK_CTX:-}; do
    case "$word" in "$1="*) echo "${word#*=}"; return ;; esac
  done
}

guard() {
  [ -n "${CDK_CTX:-}" ] || die "CDK_CTX is not set (13-infra-security-ops.md 6.1)"
  local allowed account
  allowed=$(ctx_value allowed_accounts)
  [ -n "$allowed" ] || die "CDK_CTX has no allowed_accounts"
  account=$(aws sts get-caller-identity --query Account --output text) || die "aws sts failed (aws sso login?)"
  case ",$allowed," in
    *",$account,"*) ;;
    *) die "the current AWS account is not in allowed_accounts; stopping" ;;
  esac
  [ "$(ctx_value account)" = "$account" ] || die "CDK_CTX account differs from the current AWS account"
}

ssm_infra() { # prints "name<TAB>value" lines of /rqa/infra/*
  aws ssm get-parameters-by-path --region "$REGION" --path /rqa/infra/ \
    --query 'Parameters[].[Name,Value]' --output text
}

cmd_outputs() {
  ssm_infra | $PY -c '
import json, sys
rows = [line.rstrip("\n").split("\t", 1) for line in sys.stdin if line.strip()]
json.dump({name.rsplit("/", 1)[1]: value for name, value in rows}, sys.stdout, indent=2, sort_keys=True)
print()' > cdk-outputs.json
  say "cdk-outputs.json written ($(grep -c '":' cdk-outputs.json || true) keys, local only)"
}

cmd_env() {
  ssm_infra | $PY -c '
import sys
from rqa_common.config import infra_env_var
print("# made by make env from SSM /rqa/infra/* (never commit)")
print("RQA_REGION=" + sys.argv[1])
for line in sys.stdin:
    if line.strip():
        name, value = line.rstrip("\n").split("\t", 1)
        try:
            print(infra_env_var(name) + "=" + value)
        except Exception:
            print("# skipped unknown key " + name.rsplit("/", 1)[1])' "$REGION" > .env
  say ".env written (load with: set -a; . ./.env; set +a)"
}

stack_exists() {
  aws cloudformation describe-stacks --region "$REGION" --stack-name "$1" >/dev/null 2>&1
}

cmd_deploy() {
  local wanted=(${STACKS:-${DEPLOY_ORDER[*]}}) stack start
  make build-lambdas   # zip Lambda folders the synth puts in assets (P02, 03 3.3)
  (cd infra/cdk && npm ci --silent && npx cdk synth $CDK_CTX -q)
  for stack in "${DEPLOY_ORDER[@]}"; do
    [[ " ${wanted[*]} " == *" $stack "* ]] || continue
    if ! grep -q "\"$stack\"" infra/cdk/cdk.out/manifest.json; then
      say "skip $stack (not in this app yet)"; continue
    fi
    start=$(date +%s)
    (cd infra/cdk && npx cdk deploy "$stack" $CDK_CTX --require-approval never --exclusively)
    say "$stack deployed in $(( $(date +%s) - start ))s"
  done
  cmd_resume_web
  cmd_outputs
}

running_executions() { # prints execution ARNs of the rqa state machines that run now
  local sm arn
  for sm in "${STATE_MACHINES[@]}"; do
    arn=$(aws stepfunctions list-state-machines --region "$REGION" \
      --query "stateMachines[?name=='$sm'].stateMachineArn" --output text)
    [ -n "$arn" ] && [ "$arn" != None ] || continue
    aws stepfunctions list-executions --region "$REGION" --state-machine-arn "$arn" \
      --status-filter RUNNING --query 'executions[].executionArn' --output text | tr '\t' '\n'
  done | grep -v '^$' || true
}

scheduler_off() {
  if aws scheduler get-schedule --region "$REGION" --name "$SCHEDULE" >/dev/null 2>&1; then
    say "Scheduler: turn off $SCHEDULE (update-schedule --state DISABLED)"
    local json
    json=$(aws scheduler get-schedule --region "$REGION" --name "$SCHEDULE" --output json)
    aws scheduler update-schedule --region "$REGION" --name "$SCHEDULE" --state DISABLED \
      --schedule-expression "$(jq -r .ScheduleExpression <<<"$json")" \
      --schedule-expression-timezone "$(jq -r '.ScheduleExpressionTimezone // "UTC"' <<<"$json")" \
      --flexible-time-window "$(jq -c .FlexibleTimeWindow <<<"$json")" \
      --target "$(jq -c .Target <<<"$json")" >/dev/null
  else
    say "Scheduler: none yet (Q04)"
  fi
}

cmd_pause() {
  scheduler_off
  if aws lambda get-function --region "$REGION" --function-name "$WEB_FUNCTION" >/dev/null 2>&1; then
    aws lambda put-function-concurrency --region "$REGION" --function-name "$WEB_FUNCTION" \
      --reserved-concurrent-executions 0 >/dev/null
    say "web: $WEB_FUNCTION reserved concurrency 0"
  else
    say "web: none yet (P07)"
  fi
  local arn
  for arn in $(running_executions); do
    aws stepfunctions stop-execution --region "$REGION" --execution-arn "$arn" --cause "make pause" >/dev/null
    say "stopped a running execution"
  done
  say "pause done; every stack stays"
}

cmd_resume_web() {
  if aws lambda get-function --region "$REGION" --function-name "$WEB_FUNCTION" >/dev/null 2>&1; then
    local limit
    limit=$(ctx_value web_reserved_concurrency)
    limit=${limit:-10}   # context default (13-infra-security-ops.md 2)
    aws lambda put-function-concurrency --region "$REGION" --function-name "$WEB_FUNCTION" \
      --reserved-concurrent-executions "$limit" >/dev/null
    say "web: reserved concurrency $limit"
  fi
}

cmd_resume() {
  cmd_resume_web
  if [ "${SCHEDULER:-off}" = on ]; then
    aws scheduler get-schedule --region "$REGION" --name "$SCHEDULE" >/dev/null 2>&1 \
      || die "SCHEDULER=on but there is no $SCHEDULE yet (Q04)"
    local json
    json=$(aws scheduler get-schedule --region "$REGION" --name "$SCHEDULE" --output json)
    aws scheduler update-schedule --region "$REGION" --name "$SCHEDULE" --state ENABLED \
      --schedule-expression "$(jq -r .ScheduleExpression <<<"$json")" \
      --schedule-expression-timezone "$(jq -r '.ScheduleExpressionTimezone // "UTC"' <<<"$json")" \
      --flexible-time-window "$(jq -c .FlexibleTimeWindow <<<"$json")" \
      --target "$(jq -c .Target <<<"$json")" >/dev/null
    say "Scheduler: on"
  fi
  say "resume done"
}

destroy() {
  if stack_exists "$1"; then
    say "delete $1"
    (cd infra/cdk && npx cdk destroy "$1" $CDK_CTX --force --exclusively)
  else
    say "skip $1 (not deployed)"
  fi
}

cmd_down() {
  scheduler_off
  local running
  running=$(running_executions)
  if [ -n "$running" ]; then
    [ "${FORCE:-0}" = 1 ] || die "state machine executions are running; wait or use FORCE=1"
    local arn
    for arn in $running; do
      aws stepfunctions stop-execution --region "$REGION" --execution-arn "$arn" --cause "make down" >/dev/null
    done
  fi
  local stack
  for stack in "${COMPUTE_STACKS[@]}"; do destroy "$stack"; done
  say "down done; RqaSecurity · RqaNetwork · RqaData stay"
}

cmd_export() {
  $PY scripts/ops/backup.py export
}

cmd_export_full() {
  $PY scripts/ops/backup.py export-full
}

cmd_restore() {
  [ -n "${RQA_EXPORT_DIR:-}" ] || die "set RQA_EXPORT_DIR to the export folder to restore"
  $PY scripts/ops/backup.py restore
}

cmd_down_all() {
  [ "$(ctx_value profile)" = prodlike ] && die "down-all is refused for profile=prodlike"
  if [ "${NO_EXPORT:-0}" = 1 ]; then
    say "no export (NO_EXPORT=1): registry, Aurora and S3 data will be gone"
  else
    cmd_export
  fi
  cmd_down
  destroy RqaData
  destroy RqaNetwork
  local secret
  for secret in $(aws secretsmanager list-secrets --region "$REGION" --include-planned-deletion \
      --filters Key=name,Values=rqa/ --query 'SecretList[].Name' --output text); do
    aws secretsmanager delete-secret --region "$REGION" --secret-id "$secret" \
      --force-delete-without-recovery >/dev/null
    say "secret $secret deleted without recovery"
  done
  if [ "${SECURITY:-0}" = 1 ]; then destroy RqaSecurity; fi
  say "down-all done"
}

cmd_leftovers() {
  say "project=rqa resources:"
  aws resourcegroupstaggingapi get-resources --region "$REGION" --tag-filters Key=project,Values=rqa \
    --query 'ResourceTagMappingList[].ResourceARN' --output text | tr '\t' '\n' \
    | awk -F: '{print $3}' | sort | uniq -c || true
  say "rqa/* secrets (also those scheduled for deletion):"
  local secrets
  secrets=$(aws secretsmanager list-secrets --region "$REGION" --include-planned-deletion \
    --filters Key=name,Values=rqa/ --query 'SecretList[].Name' --output text)
  echo "${secrets:-  none}"
  say "log groups without retention:"
  local groups group
  groups=$(aws logs describe-log-groups --region "$REGION" \
    --query 'logGroups[?retentionInDays==`null`].logGroupName' --output text)
  echo "${groups:-  none}"
  if [ "${FIX:-0}" = 1 ]; then
    for group in $groups; do
      aws logs put-retention-policy --region "$REGION" --log-group-name "$group" --retention-in-days 14
      say "retention 14 days: $group"
    done
    for group in $secrets; do
      aws secretsmanager delete-secret --region "$REGION" --secret-id "$group" \
        --force-delete-without-recovery >/dev/null
      say "secret $group deleted without recovery"
    done
  fi
}

cmd_user() {
  [ -n "${RQA_USER_EMAIL:-}" ] || die "set RQA_USER_EMAIL (it is not written to any file or log)"
  local pool group=${RQA_USER_GROUP:-admin}
  pool=$(aws ssm get-parameter --region "$REGION" --name /rqa/infra/cognito_user_pool_id \
    --query Parameter.Value --output text 2>/dev/null) || die "no Cognito user pool yet (P06)"
  aws cognito-idp admin-create-user --region "$REGION" --user-pool-id "$pool" \
    --username "$RQA_USER_EMAIL" --user-attributes Name=email,Value="$RQA_USER_EMAIL" \
    Name=email_verified,Value=true --desired-delivery-mediums EMAIL >/dev/null
  aws cognito-idp admin-add-user-to-group --region "$REGION" --user-pool-id "$pool" \
    --username "$RQA_USER_EMAIL" --group-name "$group"
  say "user created in group $group; Cognito mails the temporary password"
}

target=${1:-}
case "$target" in
  outputs|env|deploy|pause|resume|down|down-all|leftovers|user|export|export-full|restore) ;;
  *) die "usage: scripts/ops.sh outputs|env|deploy|pause|resume|down|down-all|leftovers|user|export|export-full|restore" ;;
esac
guard
"cmd_${target//-/_}"
