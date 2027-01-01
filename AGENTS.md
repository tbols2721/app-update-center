# App Update Center contribution rules

- Never introduce an arbitrary URL/APK picker, package enumeration, auto-install, root, accessibility, device-admin, account token, or background scanning.
- All release repository/account IDs, package names and certificate pins are explicit. Do not update pins without independent proof and deliberate user authorization. A renamed repo, missing digest, wrong identity, ambiguous release, or invalid version fails closed.
- Preserve exact checksum, download hash, archive identity, current installed identity and strict version checks; never request silent install. Recheck before staging and committing, install by official PackageInstaller with required user action.
- Keep source verification read-only on PRs. Never add release secrets to PR checks, debug artifacts, fixtures or logs. No personal data, release binaries or credentials in repository.
- Tests: `python3 tests/verify-source.py`, `tests/test-policy.sh`, strict Gradle Android build/lint and disposable emulator. Real signed update testing only on disposable emulator or user-authorized test phone. No actual owner machine/device installation is implied by unit tests.
- Keep decisions and limitations in docs. Update trust inventory only from verified public sources. No new license claims.

- Keep `CHANGELOG.md` and its bundled asset byte-identical, with descending version/code and reviewed plain ASCII notes. No links, Markdown markup, mentions or hidden text in notes; update both files and Gradle version/code together. Never rewrite prior published releases.
