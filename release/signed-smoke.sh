#!/usr/bin/env bash
set -euo pipefail
pkg=io.github.tbols2721.appupdatecenter
if [ -f signed-artifact/previous.apk ]; then
  adb -s emulator-5554 install -r signed-artifact/previous.apk
  first_installed="$(adb -s emulator-5554 shell dumpsys package "$pkg" | sed -n 's/^[[:space:]]*firstInstallTime=//p')"
  [[ -n "$first_installed" && "$first_installed" != *$'\n'* ]]
else
  first_installed=
fi
python3 tests/smoke-android.py signed-artifact/signed.apk
if [[ -n "$first_installed" ]]; then
  [[ "$(adb -s emulator-5554 shell dumpsys package "$pkg" | sed -n 's/^[[:space:]]*firstInstallTime=//p')" == "$first_installed" ]]
  echo 'Previous signed updater upgraded in place; original installation time retained'
fi
python3 tests/live-update-android.py signed-artifact/signed.apk
