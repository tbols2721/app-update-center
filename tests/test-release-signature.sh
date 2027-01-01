#!/usr/bin/env bash
# Synthetic key in a temporary directory only; never a release identity.
set -euo pipefail
umask 077
apk="$(realpath "${1:?unsigned APK}")"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/test/release" "$tmp/test/tests" "$tmp/test/app"
cp release/{inspect-apk,sign}.sh "$tmp/test/release/"
cp tests/verify-apk.sh "$tmp/test/tests/"
cp app/build.gradle "$tmp/test/app/"
cd "$tmp/test"
export RUNNER_TEMP="$tmp"
UPDATE_CENTER_KEYSTORE_PASSWORD="$(openssl rand -hex 24)"
export UPDATE_CENTER_KEYSTORE_PASSWORD
keytool -genkeypair -storetype PKCS12 -keystore "$tmp/synthetic.p12" -alias app-update-center-release -dname 'CN=Disposable test only' -keyalg RSA -keysize 2048 -validity 2 -storepass:env UPDATE_CENTER_KEYSTORE_PASSWORD -keypass:env UPDATE_CENTER_KEYSTORE_PASSWORD >/dev/null 2>&1
keytool -exportcert -storetype PKCS12 -keystore "$tmp/synthetic.p12" -alias app-update-center-release -storepass:env UPDATE_CENTER_KEYSTORE_PASSWORD -file "$tmp/synthetic.der" >/dev/null 2>&1
pin="$(sha256sum "$tmp/synthetic.der"|cut -d' ' -f1)"
printf '%s\n' "$pin" > release/signing-cert.sha256
export UPDATE_CENTER_KEYSTORE_B64="$(base64 -w0 "$tmp/synthetic.p12")"
release/sign.sh "$apk" signed.apk
release/inspect-apk.sh signed.apk signed
if release/inspect-apk.sh signed.apk unsigned; then echo 'Accepted signed as unsigned';exit 1;fi
if release/inspect-apk.sh "$apk" signed; then echo 'Accepted unsigned as signed';exit 1;fi
wrong="$(printf '%064d' 0)"; [[ "$wrong" != "$pin" ]]
printf '%s\n' "$wrong" > release/signing-cert.sha256
if release/sign.sh "$apk" wrong.apk; then echo 'Accepted wrong certificate';exit 1;fi
[[ ! -e wrong.apk ]]
if release/inspect-apk.sh signed.apk signed; then echo 'Accepted wrong certificate';exit 1;fi
printf '%s\n' "$pin" > release/signing-cert.sha256
code="$(sed -n 's/^[[:space:]]*versionCode \([0-9]*\)$/\1/p' app/build.gradle)"
[[ "$code" =~ ^[1-9][0-9]{0,9}$ ]]
sed -i -E "s/versionCode [0-9]+$/versionCode $((code+1))/" app/build.gradle
if release/inspect-apk.sh signed.apk signed; then echo 'Accepted wrong APK version';exit 1;fi
unset UPDATE_CENTER_KEYSTORE_B64 UPDATE_CENTER_KEYSTORE_PASSWORD
echo 'Synthetic signer, unsigned rejection, wrong signer and version rejection passed'
