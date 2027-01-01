#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
src=app/src/main/java/io/github/tbols2721/appupdatecenter
javac --release 17 -d "$tmp" "$src/StrictJson.java" "$src/ReleasePolicy.java" "$src/ReleaseClient.java" tests/PolicyTest.java
java -cp "$tmp" io.github.tbols2721.appupdatecenter.PolicyTest "$@"
