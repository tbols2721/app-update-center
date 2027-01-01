#!/usr/bin/env bash
# Synthetic apksigner reports exercise the exact production inspector, no credentials or actual signing.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/release" "$tmp/tests" "$tmp/app" "$tmp/sdk/build-tools/35.0.0"
cp "$root/release/inspect-apk.sh" "$tmp/release/"
cp "$root/tests/verify-apk.sh" "$tmp/tests/"
cp "$root/app/build.gradle" "$tmp/app/"
cd "$tmp"; export ANDROID_HOME="$tmp/sdk"; export PIN=$(printf '%064d' 1)
printf '%s\n' "$PIN" > release/signing-cert.sha256
cat > sdk/build-tools/35.0.0/aapt <<'MOCK'
#!/usr/bin/env bash
if [[ "$2" == badging ]]; then
 code=$(sed -n 's/^[[:space:]]*versionCode \([0-9]*\)$/\1/p' app/build.gradle)
 version=$(sed -n "s/^[[:space:]]*versionName '\([^']*\)'$/\1/p" app/build.gradle)
 printf "%s\n" "package: name='io.github.tbols2721.appupdatecenter' versionCode='$code' versionName='$version'" "sdkVersion:'33'" "targetSdkVersion:'35'"
elif [[ "$2" == permissions ]]; then
 printf "%s\n" "uses-permission: name='android.permission.INTERNET'" "uses-permission: name='android.permission.REQUEST_INSTALL_PACKAGES'"
else exit 1; fi
MOCK
cat > sdk/build-tools/35.0.0/apksigner <<'MOCK'
#!/usr/bin/env bash
printf 'Signer #1 certificate SHA-256 digest: %s\n' "$PIN"
if [[ "$*" == *--min-sdk-version* ]]; then
 printf '%s\n' 'Verified using v2 scheme (APK Signature Scheme v2): true'
 if [[ "${MODE:-}" == extra-v2 ]]; then printf 'Signer #2 certificate SHA-256 digest: %064d\n' 2; fi
else
 printf '%s\n' 'Verified using v3 scheme (APK Signature Scheme v3): true'
 if [[ "${MODE:-}" == extra-v3 ]]; then printf 'Signer #2 certificate SHA-256 digest: %064d\n' 2; fi
fi
MOCK
chmod +x sdk/build-tools/35.0.0/{aapt,apksigner}
touch synthetic.apk
release/inspect-apk.sh synthetic.apk signed
for m in extra-v2 extra-v3; do
 if MODE="$m" release/inspect-apk.sh synthetic.apk signed; then echo "Accepted extra signer: $m"; exit 1; fi
done
echo 'Single signer report accepted; extra v2 and v3 signer reports rejected'
