#!/usr/bin/env bash
set -euo pipefail
apk="${1:?APK}"; mode="${2:?unsigned or signed}"
tools="${ANDROID_HOME:?}/build-tools/35.0.0"
./tests/verify-apk.sh "$apk" >&2
badging="$("$tools/aapt" dump badging "$apk")"
version="$(sed -n "s/^package: .*versionName='\([^']*\)'.*/\1/p" <<<"$badging")"
code="$(sed -n "s/^package: .*versionCode='\([^']*\)'.*/\1/p" <<<"$badging")"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$code" =~ ^[1-9][0-9]{0,9}$ ]]
(( code <= 2100000000 ))
if [[ "$mode" == prior ]]; then
  [[ "$version" == "${3:?expected prior version}" && "$code" == "${4:?expected prior code}" ]]
else
[[ "$version" == "$(sed -n "s/^[[:space:]]*versionName '\([^']*\)'$/\1/p" app/build.gradle)" ]]
[[ "$code" == "$(sed -n 's/^[[:space:]]*versionCode \([0-9]*\)$/\1/p' app/build.gradle)" ]]
fi
[[ "$(sed -n "s/^sdkVersion:'\([^']*\)'$/\1/p" <<<"$badging")" == 33 ]]
[[ "$(sed -n "s/^targetSdkVersion:'\([^']*\)'$/\1/p" <<<"$badging")" == 35 ]]
if [[ "$mode" == unsigned ]]; then
  python3 - "$apk" <<'PY2'
import os,sys,zipfile
p=sys.argv[1]
assert 0<os.stat(p).st_size<=50*1024*1024
with zipfile.ZipFile(p) as z:
    names=z.namelist()
    assert len(names)==len(set(names)) and "AndroidManifest.xml" in names and "classes.dex" in names
    assert not any(n.upper().startswith("META-INF/") and n.upper().endswith((".RSA",".DSA",".EC",".SF")) for n in names)
    assert z.testzip() is None
    with open(p,"rb") as f:
        assert z.start_dir>=16
        f.seek(z.start_dir-16)
        assert f.read(16)!=b"APK Sig Block 42"
PY2
  set +e
  report="$("$tools/apksigner" verify "$apk" 2>&1)"; result=$?
  set -e
  [[ "$result" == 1 ]] && grep -qx "DOES NOT VERIFY" <<<"$report" && grep -qx "ERROR: Missing META-INF/MANIFEST.MF" <<<"$report" || { echo "Unexpected unsigned validation result"; exit 1; }
elif [[ "$mode" == signed || "$mode" == prior ]]; then
  pin="$(cat release/signing-cert.sha256)"
  [[ "$pin" =~ ^[0-9a-f]{64}$ ]]
  actual="$("$tools/apksigner" verify --verbose --print-certs "$apk")"
  [[ "$(grep -c '^Signer #[0-9]* certificate SHA-256 digest:' <<<"$actual")" == 1 ]]
  grep -qx "Signer #1 certificate SHA-256 digest: $pin" <<<"$actual"
  v2="$("$tools/apksigner" verify --min-sdk-version 24 --max-sdk-version 27 --verbose --print-certs "$apk")"
  [[ "$(grep -c '^Signer #[0-9]* certificate SHA-256 digest:' <<<"$v2")" == 1 ]]
  grep -qx 'Verified using v2 scheme (APK Signature Scheme v2): true' <<<"$v2"
  grep -qx "Signer #1 certificate SHA-256 digest: $pin" <<<"$v2"
  grep -qx 'Verified using v3 scheme (APK Signature Scheme v3): true' <<<"$actual"
else exit 1; fi
printf '%s\t%s\n' "$version" "$code"
