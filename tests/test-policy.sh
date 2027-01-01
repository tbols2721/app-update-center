#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
src=app/src/main/java/io/github/tbols2721/appupdatecenter
javac --release 17 -d "$tmp" "$src/StrictJson.java" "$src/ReleasePolicy.java" "$src/ReleaseClient.java" "$src/UpdateState.java" "$src/Changelog.java" tests/PolicyTest.java tests/UpdateStateTest.java tests/ChangelogTest.java
java -cp "$tmp" io.github.tbols2721.appupdatecenter.PolicyTest "$@"
java -cp "$tmp" io.github.tbols2721.appupdatecenter.UpdateStateTest
java -cp "$tmp" io.github.tbols2721.appupdatecenter.ChangelogTest
