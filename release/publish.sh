#!/usr/bin/env bash
set -euo pipefail
: "${REPO:?}" "${SOURCE:?}" "${RUNNER_TEMP:?}"
[[ "$SOURCE" =~ ^[0-9a-f]{40}$ ]]
apk="${1:?signed APK}"
plan="${2:?exact reviewed release plan}"
IFS=$'\t' read -r version code < <(release/inspect-apk.sh "$apk" signed)
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$code" =~ ^[1-9][0-9]{0,9}$ ]]
tag="v$version"
tmp="$(mktemp -d "$RUNNER_TEMP/update-center-publish.XXXXXX")"
trap 'rm -rf "$tmp"' EXIT
pin="$(cat release/signing-cert.sha256)"
python3 release/changelog.py --version "$version" --code "$code" --apk "$apk" --notes "$tmp/notes.md"
cp "$apk" "$tmp/app-update-center-$version.apk"
(
  cd "$tmp"
  sha256sum "app-update-center-$version.apk" > SHA256SUMS
  python3 - "$version" "$code" "$SOURCE" "$pin" <<'PY'
import hashlib,json,pathlib,sys
v,c,s,p=sys.argv[1:]
apk=pathlib.Path(f"app-update-center-{v}.apk")
pathlib.Path("release.json").write_text(json.dumps(dict(schema=1,package="io.github.tbols2721.appupdatecenter",version=v,version_code=int(c),source_commit=s,certificate_sha256=p,apk_sha256=hashlib.sha256(apk.read_bytes()).hexdigest()),indent=2,sort_keys=True)+"\n")
PY
)
# Re-run plan after actual signed emulator test; no production key in this job.
[[ "$(release/plan.sh plan-only "$plan")" == true ]]
release/verify-main.sh
gh api --paginate "repos/$REPO/releases?per_page=100" --jq '.[] | [.tag_name,.draft] | @tsv' >"$tmp/releases.tsv"
existing="$(awk -F '\t' -v t="$tag" '$1==t {print $2}' "$tmp/releases.tsv")"
if [[ -z "$existing" ]]; then
  # API succeeds with empty matching refs when absent; no failure treated as absence.
  refs="$(gh api "repos/$REPO/git/matching-refs/tags/$tag" --jq '.[] | select(.ref=="refs/tags/'"$tag"'") | .ref')"
  [[ -z "$refs" ]] || { echo 'Orphan tag: manual review'; exit 1; }
  release/verify-main.sh
  gh api --method POST "repos/$REPO/git/refs" -f ref="refs/tags/$tag" -f sha="$SOURCE" >/dev/null
  [[ "$(gh api "repos/$REPO/git/ref/tags/$tag" --jq .object.sha)" == "$SOURCE" ]]
  gh release create "$tag" --repo "$REPO" --verify-tag --target "$SOURCE" --draft --title "App Update Center $version" --notes-file "$tmp/notes.md"
else
  [[ "$existing" == true ]] || exit 1
fi
[[ "$(gh api "repos/$REPO/git/ref/tags/$tag" --jq .object.type)" == commit ]]
[[ "$(gh api "repos/$REPO/git/ref/tags/$tag" --jq .object.sha)" == "$SOURCE" ]]
[[ "$(gh release view "$tag" --repo "$REPO" --json isDraft,isPrerelease,tagName --jq '.isDraft and (.isPrerelease|not) and (.tagName=="'"$tag"'")')" == true ]]
gh release view "$tag" --repo "$REPO" --json body | python3 release/changelog.py --verify-body
# Reconcile partial draft only, compare each existing byte; never clobber assets.
gh release view "$tag" --repo "$REPO" --json assets --jq '.assets[].name' >"$tmp/assets.txt"
mapfile -t assets <"$tmp/assets.txt"
for name in "${assets[@]}"; do
   case "$name" in "app-update-center-$version.apk"|SHA256SUMS|release.json) ;; *) echo 'Unexpected asset'; exit 1;; esac
   mkdir -p "$tmp/existing"
   gh release download "$tag" --repo "$REPO" --pattern "$name" --dir "$tmp/existing"
   cmp "$tmp/$name" "$tmp/existing/$name"
done
for name in "app-update-center-$version.apk" SHA256SUMS release.json; do
  if ! printf '%s\n' "${assets[@]}" | grep -Fxq "$name"; then gh release upload "$tag" --repo "$REPO" "$tmp/$name"; fi
done
# Redownload all three exact assets and compare bytes before publication.
printf '%s\n' "app-update-center-$version.apk" SHA256SUMS release.json | sort >"$tmp/expected.txt"
gh release view "$tag" --repo "$REPO" --json assets --jq '.assets[].name' | sort | cmp - "$tmp/expected.txt"
mkdir "$tmp/final"
for name in "app-update-center-$version.apk" SHA256SUMS release.json; do
  gh release download "$tag" --repo "$REPO" --pattern "$name" --dir "$tmp/final"
  cmp "$tmp/$name" "$tmp/final/$name"
done
[[ "$(gh api "repos/$REPO/git/ref/tags/$tag" --jq .object.sha)" == "$SOURCE" ]]
[[ "$(gh release view "$tag" --repo "$REPO" --json isDraft,isPrerelease,tagName --jq '.isDraft and (.isPrerelease|not) and (.tagName=="'"$tag"'")')" == true ]]
[[ "$(release/plan.sh plan-only "$plan")" == true ]]
release/verify-main.sh
gh release view "$tag" --repo "$REPO" --json body | python3 release/changelog.py --verify-body
gh release edit "$tag" --repo "$REPO" --draft=false
gh release view "$tag" --repo "$REPO" --json body | python3 release/changelog.py --verify-body
[[ "$(gh api "repos/$REPO/git/ref/tags/$tag" --jq .object.sha)" == "$SOURCE" ]]
[[ "$(gh release view "$tag" --repo "$REPO" --json isDraft,isPrerelease --jq '(.isDraft|not) and (.isPrerelease|not)')" == true ]]
gh release view "$tag" --repo "$REPO" --json assets --jq '.assets[].name' | sort | cmp - "$tmp/expected.txt"
gh release view "$tag" --repo "$REPO" --json url,isDraft,assets
