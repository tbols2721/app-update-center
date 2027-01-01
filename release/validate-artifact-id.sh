#!/usr/bin/env bash
# The pinned action accepts a list or an empty selector; neither is permitted.
set -euo pipefail
: "${ARTIFACT_ID:?Missing exact artifact ID}"
[[ "$ARTIFACT_ID" =~ ^[1-9][0-9]{0,15}$ ]] || { echo 'Expected one canonical positive artifact ID'; exit 1; }
(( ARTIFACT_ID <= 9007199254740991 )) || { echo 'Artifact ID exceeds safe integer range'; exit 1; }
