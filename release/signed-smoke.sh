#!/usr/bin/env bash
set -euo pipefail
if [ -f signed-artifact/previous.apk ]; then adb -s emulator-5554 install -r signed-artifact/previous.apk; fi
python3 tests/smoke-android.py signed-artifact/signed.apk
python3 tests/live-update-android.py signed-artifact/signed.apk
