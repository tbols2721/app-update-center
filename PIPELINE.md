# Pipeline and signing

Public standard GitHub runners only. A push to protected main triggers Android verification (strict pinned build, lint, source and synthetic trust/manifest/release policy, source/history Gitleaks, synthetic signing, actual foreground emulator). A successful exact-main CI triggers the independent public signed MappaVerbi install/decline acceptance using a fixed previously audited APK fixture on a disposable Android emulator. The signed updater release workflow starts only after both actual main gates succeed; dispatch cannot bypass the checks. Every job rechecks current main before sensitive signing/publication. PRs have no release permissions or signing environment access.

## Release eligibility

The checked-in `versionName` and `versionCode` in app/build.gradle define the next version. Increase both for a release (code strictly increasing). Main changes with the already published version are verified, but do not overwrite an existing release. Prior assets are bounded by declared size before download (50 MiB APK, 16 KiB checksum and metadata), with local byte bounds checked before parsing. Unknown prior tags, orphaned tags, altered asset lineage, conflicting draft, nonmonotonic version, or changed current main stop the release. Version tags are protected against deletion/update; publishing creates an exact commit ref atomically and verifies it. A matching interrupted draft can resume only with byte-identical existing assets, never clobber assets. Manual review is required if an orphan tag exists. Public immutable assets are `app-update-center-X.Y.Z.apk`, `SHA256SUMS`, `release.json` (package, version, code, exact source SHA, certificate fingerprint, APK hash).

## Separation and recovery

- Unprivileged build job verifies exact successful CI/live main, plans lineage, builds unsigned APK with strict Gradle checks. No signing secrets. Its manifest binds exact source, workflow run/attempt, stage, exact file names and digests. A single canonical artifact ID is passed to the pinned download action with root extraction; ambiguous IDs or unexpected artifacts fail closed.
- Dedicated `app-update-center-release` environment must restrict deployment to main branch only. Provision a new independent app-specific PKCS12 RSA signing identity, alias `app-update-center-release`, not reused from another app; user-owned protected recovery copy. Environment secrets `UPDATE_CENTER_KEYSTORE_B64` and `UPDATE_CENTER_KEYSTORE_PASSWORD`. Restrict secret access to the exact protected signing job. Maintain recoverable offline backup without secrets in repo or output; never rotate without deliberate owner approval. The public SHA-256 certificate digest belongs in `release/signing-cert.sha256`. `UNPROVISIONED` is a deliberate fail-closed placeholder until the owner's separate signing provisioning approval and independent final review.
- Signer receives only verified same-run unsigned artifact, rechecks plan/package/pin/size/digests, uses temporary restrictive PKCS12 and separate password files; cleanup on exit. Pin verifies actual signer; zip alignment, normal supported-platform signature validation and separate cryptographic v2 verification range with exactly one pinned signer in each report are mandatory. No key or password in uploaded artifacts, output or PR jobs.
- A separate secret-free emulator job validates the signed artifact, tests actual signed updater foreground/clean-device behavior and approved prior MappaVerbi installation decline and confirmed update in disposable emulator; prior signed updater APK, where available, is installed before the current updater to test update compatibility. Publisher verifies artifact and current plan again, exact tag target and downloaded assets before converting draft to public release. Only publisher gets contents:write, never signing secrets.

## What remains to verify

Corrected exact public main `e1dfa238` passed Android verification (source tests, Gradle build/lint, Gitleaks, built manifest, real API35 foreground smoke) and actual MappaVerbi signed update/decline acceptance. Runs 53153253314 and 53153278470 prove ordinary Android Settings permission, real OS decline, unchanged prior version, repeat approval, newer installed signer and first-install-time continuity on the disposable runner. This workflow's synthetic signer/manifest tests and exact new main signed acceptance must fail closed until verified. An actual signed release, final device verification and app-store distribution are not claimed. This project deliberately preserves Android's user-confirmation boundary: the updater cannot silently install, bypass unknown-source permission, or guarantee cancellation once Android commits a transaction; Android applies signature/version policy independent of updater checks. Refer to [Android SessionParams](https://developer.android.com/reference/android/content/pm/PackageInstaller.SessionParams), [GitHub release API](https://docs.github.com/en/rest/releases/releases), and [download-artifact](https://github.com/actions/download-artifact/tree/d3f86a106a0bac45b974a628896c90dbdf5c8093). The updater itself is not in its catalogue; obtain updates from this verified release page manually until a separate self-update trust review.

### Debug artifact handoff for emulator tests

The strict source build creates one debug APK per CI run attempt, after lint,
dependency verification and APK permission checks. The debug manifest binds
its exact checked-out source, run ID, attempt, byte length, SHA-256, package,
version and single verified Android debug certificate. Its fingerprint must
match the public debug variant certificate from the same Gradle signing report;
no debug or production keystore is read or uploaded. Both foreground smoke
and main live-update acceptance consume that exact artifact, not a second
Gradle build. They use a read-only Actions token for the fixed repository's
API; the live gate additionally requires a successful exact protected-main
push workflow and both successful attempt-specific required jobs. The
artifact ID, name, SHA-256 ZIP digest, bounded two-file root schema and APK
identity are checked before installation. A missing, expired, duplicate,
mismatched or stale artifact stops the test. A failed CI attempt that did not
produce a current-attempt artifact requires a full CI rerun, not reuse of a
previous attempt. This APK is a disposable test build: it cannot replace the
separate production unsigned/signed release jobs, and no release signing
secrets are available to these tests. The real OS decline, approval, upgrade,
and first-install-time continuity assertions are unchanged.

### Release history contract

For each new release, increase the Gradle version and code and add its reviewed
plain-language entry at the top of `CHANGELOG.md`. Copy the complete file to
`app/src/main/assets/CHANGELOG.md`. The strict source and APK checks reject
mismatched bytes, missing/current version mismatches, malformed notes, links,
mentions, Markdown markup and non-ASCII text. Both the app and publisher use
this locally bundled history; no runtime fetching or rendering of external
release notes is introduced. The publisher verifies the signed APK's embedded
copy against the source and verifies exact current notes in the draft before
publication and in the published release afterward. Existing immutable releases
remain unchanged (the first release predates this notes-body convention).
The signed emulator gate additionally checks that an available previous signed
updater installs in place and its original installation time remains unchanged.

### Disposable emulator connectivity after offline history

The history smoke deliberately disables both radios and verifies no active
default network before reading the packaged notes. It restores the initial
radio settings in a finally block. Before live release acceptance the test
requires the exact current default network to report INTERNET and VALIDATED
(Android connectivity service dump), plus bounded zero-I/O TCP reachability
to the three already allowlisted public GitHub hostnames on port 443. It
rechecks the same validated default route identity after the probe. This is a test-runner readiness
precondition only, not TLS/HTTP metadata, APK integrity or install proof;
the real app must still fetch and verify the release and complete both actual
Android installation prompts. Unknown state or unreachable endpoint fails
closed. No additional app permissions, application network requests, secrets
or installation trust changes. The test reports only readiness status, not
raw network dumps or endpoint addresses.
