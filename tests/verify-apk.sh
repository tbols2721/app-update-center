#!/usr/bin/env bash
set -euo pipefail
apk="${1:?apk}"; tools="${ANDROID_HOME:?}/build-tools/35.0.0"
badging=$("$tools/aapt" dump badging "$apk")
grep -Fq "package: name='io.github.tbols2721.appupdatecenter'" <<<"$badging"
grep -qx "sdkVersion:'33'" <<<"$badging"
grep -qx "targetSdkVersion:'35'" <<<"$badging"
perms=$("$tools/aapt" dump permissions "$apk")
grep -Fq "uses-permission: name='android.permission.INTERNET'" <<<"$perms"
grep -Fq "uses-permission: name='android.permission.REQUEST_INSTALL_PACKAGES'" <<<"$perms"
[[ $(grep -c '^uses-permission:' <<<"$perms") == 2 ]]
