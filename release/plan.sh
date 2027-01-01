#!/usr/bin/env bash
set -euo pipefail
: "${REPO:?}" "${SOURCE:?}"
output="${1:?artifact directory or plan-only}"
expected="${2:-}"
release/verify-main.sh >&2
version="$(sed -n "s/^[[:space:]]*versionName '\([^']*\)'$/\1/p" app/build.gradle)"
code="$(sed -n 's/^[[:space:]]*versionCode \([0-9]*\)$/\1/p' app/build.gradle)"
[[ "$version" =~ ^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ && "$code" =~ ^[1-9][0-9]{0,9}$ ]]
(( code <= 2100000000 ))
tag=v$version
pin="$(cat release/signing-cert.sha256)"; [[ "$pin" =~ ^[0-9a-f]{64}$ ]]
tmp="$(mktemp -d)";trap 'rm -rf "$tmp"' EXIT
# Successful request, no 404/error-as-absence. Inspect exact immutable direct tag refs.
gh api --paginate "repos/$REPO/releases?per_page=100" --jq '.[] | [.tag_name,.draft,.prerelease,.id] | @tsv' >"$tmp/releases"
gh api --paginate "repos/$REPO/git/matching-refs/tags/v?per_page=100" --jq '.[] | [.ref,.object.type,.object.sha] | @tsv' >"$tmp/refs"
python3 - "$tmp" <<'PY'
import pathlib,sys,re
p=pathlib.Path(sys.argv[1]);r=[x.split("\t") for x in (p/"releases").read_text().splitlines()];t=[x.split("\t") for x in (p/"refs").read_text().splitlines()]
assert all(len(x)==4 and x[3].isdigit() and re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)",x[0]) and x[1] in ("true","false") and x[2]=="false" for x in r)
assert all(len(x)==3 and x[0].startswith("refs/tags/") and x[1]=="commit" and re.fullmatch("[0-9a-f]{40}",x[2]) for x in t)
assert len({x[0] for x in r})==len(r) and len({x[0] for x in t})==len(t)
assert {x[0] for x in r}=={x[0].removeprefix("refs/tags/") for x in t}, "Orphan/missing release tag; manual review"
PY
eligible=true; highest=0; predecessor_hash=none
while IFS=$'\t' read -r prior draft pre rid; do
  prev_source="$(awk -F '\t' -v p="refs/tags/$prior" '$1==p {print $3}' "$tmp/refs")"
  [[ "$prev_source" =~ ^[0-9a-f]{40}$ ]]
  if [[ "$draft" == true ]]; then
    [[ "$prior" == "$tag" && "$prev_source" == "$SOURCE" ]] || { echo "Unresolved draft"; exit 1; }
    continue
  fi
  [[ "$(gh api "repos/$REPO/compare/$prev_source...$SOURCE" --jq .status)" =~ ^(ahead|identical)$ ]]
  mkdir "$tmp/prior"
  gh release view "$prior" --repo "$REPO" --json assets --jq '.assets[] | [.name,.size] | @tsv' >"$tmp/prior-assets"
  python3 - "$tmp/prior-assets" "app-update-center-${prior#v}.apk" <<'PYASSET'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);apk=sys.argv[2]
limits={apk:50*1024*1024,"SHA256SUMS":16384,"release.json":16384}
rows=[x.split("\t") for x in p.read_text().splitlines()]
assert len(rows)==len(limits) and {x[0] for x in rows}==set(limits)
assert all(len(x)==2 and x[1].isascii() and x[1].isdigit() and len(x[1])<=9 and 0<int(x[1])<=limits[x[0]] for x in rows), "Prior release asset size out of bounds"
PYASSET
  gh release download "$prior" --repo "$REPO" --pattern release.json --pattern SHA256SUMS --pattern "app-update-center-${prior#v}.apk" --dir "$tmp/prior" >&2
  oldcode="$(python3 - "$tmp/prior" "${prior#v}" "$version" "$pin" "$code" "$prev_source" <<'PY'
import hashlib,json,pathlib,sys
p,v,new,pin,code,source=sys.argv[1:];p=pathlib.Path(p)
def unique(pairs):
 out={}
 for k,v in pairs:
  if k in out: raise ValueError("Duplicate JSON key")
  out[k]=v
 return out
assert 0<(p/"release.json").stat().st_size<=16384 and 0<(p/"SHA256SUMS").stat().st_size<=16384
m=json.loads((p/"release.json").read_text(),object_pairs_hook=unique);assert type(m["schema"]) is int
apk=p/f"app-update-center-{v}.apk";assert apk.stat().st_size<=50*1024*1024
digest=hashlib.sha256(apk.read_bytes()).hexdigest()
assert m==dict(schema=1,package="io.github.tbols2721.appupdatecenter",version=v,version_code=m["version_code"],source_commit=source,certificate_sha256=pin,apk_sha256=digest)
old=m["version_code"];assert type(old) is int and 0<old<=2100000000
if v==new:assert old==int(code)
else:assert tuple(map(int,v.split(".")))<tuple(map(int,new.split("."))) and old<int(code)
assert (p/"SHA256SUMS").read_text()==f"{digest}  {apk.name}\n"
print(old)
PY
)"
  release/inspect-apk.sh "$tmp/prior/app-update-center-${prior#v}.apk" prior "${prior#v}" "$oldcode" >&2
  prior_digest="$(sha256sum "$tmp/prior/app-update-center-${prior#v}.apk" | cut -d' ' -f1)"
  printf '%s\t%s\t%s\t%s\n' "${prior#v}" "$oldcode" "$prev_source" "$prior_digest" >>"$tmp/lineage"
  if [[ "$prior" == "$tag" ]]; then eligible=false
  elif (( oldcode > highest )); then
    highest="$oldcode"; predecessor_hash="$prior_digest"
    if [[ "$output" != plan-only ]]; then cp "$tmp/prior/app-update-center-${prior#v}.apk" "$output/previous.apk"; fi
  fi
  rm -rf "$tmp/prior"
done < "$tmp/releases"
if [[ -f "$tmp/lineage" ]]; then
  python3 - "$tmp/lineage" <<'PY2'
import pathlib,sys
rows=[(tuple(map(int,v.split("."))),int(c)) for v,c,_,_ in (x.split("\t") for x in pathlib.Path(sys.argv[1]).read_text().splitlines())]
rows.sort()
assert all(a[0]<b[0] and a[1]<b[1] for a,b in zip(rows,rows[1:])), "Non-monotonic historical release versions"
PY2
fi
python3 - "$tmp" "$version" "$code" "$SOURCE" "$pin" "$predecessor_hash" <<'PY3'
import json,pathlib,sys
d,v,c,source,pin,previous=sys.argv[1:];d=pathlib.Path(d)
rows=[x.split("\t") for x in (d/"lineage").read_text().splitlines()] if (d/"lineage").exists() else []
current_draft=any(x.split("\t")[:2]==["v"+v,"true"] for x in (d/"releases").read_text().splitlines())
releases=[x for x in (d/"releases").read_text().splitlines() if not(current_draft and x.split("\t")[0]=="v"+v)]
refs=[x for x in (d/"refs").read_text().splitlines() if not(current_draft and x.split("\t")[0]=="refs/tags/v"+v)]
snapshot=dict(schema=1,source=source,version=v,version_code=int(c),certificate=pin,previous_sha256=None if previous=="none" else previous,releases=sorted(releases),refs=sorted(refs),lineage=sorted(rows))
(d/"plan.json").write_text(json.dumps(snapshot,sort_keys=True,separators=(",",":"))+"\n")
PY3
if [[ "$output" == plan-only ]]; then
  [[ -n "$expected" ]]
  cmp "$tmp/plan.json" "$expected" >&2
else
  cp "$tmp/plan.json" "$output/plan.json"
fi
printf '%s\n' "$eligible"
