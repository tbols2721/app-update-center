#!/usr/bin/env bash
set -euo pipefail
: "${REPO:?}" "${SOURCE:?}"
[[ "$REPO" == tbols2721/app-update-center ]]
[[ "$SOURCE" =~ ^[0-9a-f]{40}$ ]]
[[ "$(gh api "repos/$REPO/git/ref/heads/main" --jq .object.sha)" == "$SOURCE" ]] || { echo "Not current protected main"; exit 1; }
run_id="$(gh api "repos/$REPO/actions/workflows/ci.yml/runs?head_sha=$SOURCE&branch=main&event=push&status=success" --jq '.workflow_runs | map(select(.head_sha=="'"$SOURCE"'" and .event=="push" and .head_branch=="main" and .conclusion=="success")) | first | .id // empty')"
[[ "$run_id" =~ ^[0-9]+$ ]] || { echo 'No successful exact main CI'; exit 1; }
gh api "repos/$REPO/actions/runs/$run_id/jobs?per_page=100&filter=latest" | python3 -c '
import json,sys
jobs=json.load(sys.stdin)["jobs"]
expected={"Trust policy, Android build and lint","Android foreground smoke"}
for name in expected:
    found=[j for j in jobs if j["name"]==name]
    assert len(found)==1 and found[0]["status"]=="completed" and found[0]["conclusion"]=="success", name
print("Verified both exact main CI gates")
'

run_live="$(gh api "repos/$REPO/actions/workflows/live-update.yml/runs?head_sha=$SOURCE&branch=main&status=success" --jq '.workflow_runs | map(select(.head_sha=="'"$SOURCE"'" and .head_branch=="main" and .head_repository.full_name=="'"$REPO"'" and (.event=="workflow_dispatch" or .event=="workflow_run") and .conclusion=="success")) | first | .id // empty')"
[[ "$run_live" =~ ^[0-9]+$ ]] || { echo 'No successful exact live acceptance'; exit 1; }
gh api "repos/$REPO/actions/runs/$run_live/jobs?per_page=100&filter=latest" --jq '.jobs | map(select(.name=="Actual signed public APK update and decline" and .status=="completed" and .conclusion=="success")) | length' | grep -qx 1
