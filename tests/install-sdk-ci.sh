#!/usr/bin/env bash
# Hosted ephemeral Linux runner only; no owner machine or SDK mutation.
set -euo pipefail
: "${RUNNER_TEMP:?Hosted runner only}" "${GITHUB_ENV:?Hosted runner only}" "${GITHUB_PATH:?Hosted runner only}"
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
if [ -z "$sdk" ]; then sdk="$RUNNER_TEMP/android-sdk"; fi
if [ ! -x "$sdk/build-tools/35.0.0/aapt" ] || [ ! -f "$sdk/platforms/android-35/android.jar" ]; then
  manager="$(find "$sdk/cmdline-tools" -type f -path '*/bin/sdkmanager' 2>/dev/null | sort -V | tail -1 || true)"
  if [ ! -x "$manager" ]; then
    sdk="$RUNNER_TEMP/android-sdk"
    mkdir -p "$sdk/cmdline-tools/latest"
    archive="$RUNNER_TEMP/android-commandline-tools.zip"
    curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location --max-time 180 https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip -o "$archive"
    # Android repository2-1.xml, cmdline-tools;12.0 Linux archive, plus SHA-256 pin.
    echo "d313adb7aedccf6cf0cfca51ec180f0059f5f8f8  $archive" | sha1sum -c -
    echo "2d2d50857e4eb553af5a6dc3ad507a17adf43d115264b1afc116f95c92e5e258  $archive" | sha256sum -c -
    unzip -q "$archive" -d "$RUNNER_TEMP/android-cli-unpack"
    mv "$RUNNER_TEMP/android-cli-unpack/cmdline-tools/"* "$sdk/cmdline-tools/latest/"
    manager="$sdk/cmdline-tools/latest/bin/sdkmanager"
  fi
  # yes commonly receives SIGPIPE after sdkmanager accepted the last license.
  set +o pipefail
  yes | "$manager" --sdk_root="$sdk" --licenses >/dev/null
  result=${PIPESTATUS[1]}
  set -o pipefail
  test "$result" -eq 0
  "$manager" --sdk_root="$sdk" "platforms;android-35" "build-tools;35.0.0" "platform-tools"
fi
test -x "$sdk/build-tools/35.0.0/aapt"
test -f "$sdk/platforms/android-35/android.jar"
printf 'ANDROID_HOME=%s\nANDROID_SDK_ROOT=%s\n' "$sdk" "$sdk" >> "$GITHUB_ENV"
printf '%s\n' "$sdk/platform-tools" >> "$GITHUB_PATH"
