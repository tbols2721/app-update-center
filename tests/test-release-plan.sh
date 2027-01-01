#!/usr/bin/env bash
# Pure mock API + previous APK bytes and independent inspect stub; no real GitHub/signer.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)";trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/fixture/"{release,app,out,bin,fixtures}
cp "$root/release/"{plan,verify-main}.sh "$tmp/fixture/release/"
cp "$root/app/build.gradle" "$tmp/fixture/app/"
cd "$tmp/fixture"
sed -i -E "s/versionCode [0-9]+$/versionCode 3/;s/versionName '[^']+'$/versionName '0.1.0'/" app/build.gradle
export REPO=tbols2721/app-update-center SOURCE="$(printf 'a%.0s' {1..40})" FIXTURES="$tmp/fixture/fixtures"
export OLDER="$(printf 'c%.0s' {1..40})" PRIOR="$(printf 'b%.0s' {1..40})"
printf '%064d\n' 1 > release/signing-cert.sha256
export PATH="$tmp/fixture/bin:$PATH"
python3 - <<'PY'
import pathlib,json,hashlib,os
root=pathlib.Path(os.environ["FIXTURES"]);pin=pathlib.Path("release/signing-cert.sha256").read_text().strip()
for v,c,s in [("0.0.8",1,os.environ["OLDER"]),("0.0.9",2,os.environ["PRIOR"]),("0.1.0",3,os.environ["SOURCE"])]:
 p=root/("v"+v);p.mkdir();a=p/("app-update-center-"+v+".apk");a.write_bytes(("synthetic "+v+" "+str(c)).encode());h=hashlib.sha256(a.read_bytes()).hexdigest()
 (p/"SHA256SUMS").write_text(h+"  "+a.name+"\n")
 (p/"release.json").write_text(json.dumps(dict(schema=1,package="io.github.tbols2721.appupdatecenter",version=v,version_code=c,source_commit=s,certificate_sha256=pin,apk_sha256=h)))
PY
cat > release/inspect-apk.sh <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
[[ "$2" == prior && "$(cat "$1")" == "synthetic $3 $4" ]]
printf '%s\t%s\n' "$3" "$4"
MOCK
chmod +x release/inspect-apk.sh
cat > bin/gh <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
mode="${MODE:-none}"
case "$*" in
  *git/ref/heads/main*) printf '%s\n' "$SOURCE";;
  *actions/workflows/ci.yml/runs*) printf '1\n';;
  *actions/workflows/live-update.yml/runs*) [[ "$mode" == no-live ]] || printf '2\n';;
  *actions/runs/2/jobs*) printf '1\n';;
  *actions/runs/1/jobs*) printf '%s\n' '{"jobs":[{"name":"Trust policy, Android build and lint","status":"completed","conclusion":"success"},{"name":"Android foreground smoke","status":"completed","conclusion":"success"}]}';;
  *releases?per_page*)
    case "$mode" in
      malformed) printf 'malformed\n';;
      prior|insert|draft|same|oversize) printf 'v0.0.8\tfalse\tfalse\t1\n';;
    esac
    case "$mode" in
      insert) printf 'v0.0.9\tfalse\tfalse\t2\n';;
      draft) printf 'v0.1.0\ttrue\tfalse\t3\n';;
      same) printf 'v0.1.0\tfalse\tfalse\t3\n';;
    esac;;
  *git/matching-refs/tags/v*)
    case "$mode" in
      prior|insert|draft|same|oversize) printf 'refs/tags/v0.0.8\tcommit\t%s\n' "$OLDER";;
      fail) exit 2;;
    esac
    case "$mode" in
      insert) printf 'refs/tags/v0.0.9\tcommit\t%s\n' "$PRIOR";;
      draft|same|orphan) printf 'refs/tags/v0.1.0\tcommit\t%s\n' "$SOURCE";;
    esac;;
  *compare/*) printf 'ahead\n';;
  "release view "*)
    tag="$3"; for f in SHA256SUMS release.json "app-update-center-${tag#v}.apk"; do size=$(stat -c %s "$FIXTURES/$tag/$f"); if [[ "$mode" == oversize && "$f" == release.json ]]; then size=16385; fi; printf '%s\t%s\n' "$f" "$size"; done;;
  "release download "*)
    tag="$3";shift 3
    while (($#));do
      if [[ "$1" == --dir ]];then dest="$2";shift 2;else shift;fi
    done
    cp "$FIXTURES/$tag/"* "$dest/";;
  *) printf 'Unexpected synthetic route\n' >&2;exit 1;;
esac
MOCK
chmod +x bin/gh
[[ "$(release/plan.sh out)" == true ]]
[[ "$(release/plan.sh plan-only out/plan.json)" == true ]]
for mode in malformed orphan fail no-live oversize; do
  if MODE="$mode" release/plan.sh plan-only out/plan.json; then echo "Accepted invalid plan $mode";exit 1;fi
done
if MODE=prior release/plan.sh plan-only out/plan.json; then echo 'Accepted changed first-release predecessor';exit 1;fi
mkdir prior-out same-out
[[ "$(MODE=prior release/plan.sh prior-out)" == true ]]
cmp prior-out/previous.apk "$FIXTURES/v0.0.8/app-update-center-0.0.8.apk"
[[ "$(MODE=prior release/plan.sh plan-only prior-out/plan.json)" == true ]]
[[ "$(MODE=draft release/plan.sh plan-only prior-out/plan.json)" == true ]]
if MODE=insert release/plan.sh plan-only prior-out/plan.json; then echo 'Accepted lower-prior insertion';exit 1;fi
[[ "$(MODE=same release/plan.sh same-out)" == false ]]
sed -i -E "s/versionCode 3$/versionCode 1/" app/build.gradle
if MODE=prior release/plan.sh plan-only prior-out/plan.json;then echo 'Accepted non-increasing code';exit 1;fi
echo 'Synthetic first release, malformed/orphan/API failure, actual prior fixture, same-version no-op, exact draft, predecessor insertion and non-increasing code all passed'
