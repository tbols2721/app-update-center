# Audited public release inventory — 2027-01-01

Owner ID 283428678. All five public repository ID responses checked; latest release API confirmed stable/non-draft. Actual release APKs were downloaded in temporary audit storage outside source. `sha256sum`, public checksum manifest and GitHub API digest agreed; `aapt dump badging` and `apksigner verify --print-certs` confirmed package, version and one reported signer. Four JSON metadata assets also matched actual APK. Waylog has no JSON metadata in its audited stable release; checksum and signature/package/version inspection still mandatory. The updater pins these audited release versionCode floors, not the current executable hashes (later valid releases have new hashes but must use the same independently verified signing identity).

| App / repository ID | Package | Reviewed tag / code | Signer SHA-256 |
|---|---|---|---|
| [MappaVerbi](https://github.com/tbols2721/mappaverbi/releases/tag/android-v1.0.1032) / 1513168547 | io.github.tbols2721.mappaverbi | android-v1.0.1032 / 1032 | adc234bff2d1b09c65b428fc499f96f1010e4ac940717480c847d66a80b82537 |
| [Waylog](https://github.com/tbols2721/Waylog/releases/tag/v2.3.0) / 1513073560 | app.waylog.tracker | v2.3.0 / 11 | cb256f434c3a0d20e9a053472f551ef48c19efabd1e397935ba3a9f9ed772c0f |
| [Call Guard](https://github.com/tbols2721/call-guard-app/releases/tag/v0.9.0) / 1519592624 | dev.joseph.callguard | v0.9.0 / 15 | 05f0e813946e43f041b0a84c193eefa75d7dbf1352af7c2a3af4acbd2d8b2a13 |
| [Buds Local](https://github.com/tbols2721/librepods/releases/tag/android-v1.0.1009) / 1520294361 | io.github.tbols2721.budslocal | android-v1.0.1009 / 1009 | 52b33f77637edce8ab19793cafbc9e66cb150ed9fe3e6c4900729b8103f94110 |
| [Ambient Sounds](https://github.com/tbols2721/ambient-sounds/releases/tag/v0.1.0) / 1520301821 | io.github.tbols2721.ambientsounds | v0.1.0 / 1 | 36a13172d298f819b7e87d942793300a1aed1dec6c4df277b66c0b54df0ac06d |

| APK asset | SHA-256 of audited APK | Actual bytes |
|---|---|---:|
| MappaVerbi.apk | bf01899da6cb64a9229a4eb065d64e0864aaf054da23329e196357ca99aec438 | 20358685 |
| Waylog.apk | 8394a7d857c1f0ed47e8df8b07518b699203c3d6e034af4b8171d1e1bc7fefdd | 6260550 |
| CallGuard.apk | 1060dad21eb667a72ced022232a14b03fc208ca5086448b94ae03ec33c1d94f0 | 579165 |
| BudsLocal.apk | e5177a272ef16c3b503696089058477d3556d32ab27ab39e6d1c753d56cd61cd | 2139632 |
| ambient-sounds-0.1.0.apk | 38fe72191ee2d59abc14ff8fd6e55e2ad1c7ab9a37bc81fefdcb325b0c88a29e | 29176 |

Exact checksum file names are APK name plus `.sha256`, except Ambient `SHA256SUMS`. JSON names are `release-metadata.json`, except Ambient `release.json` and Waylog no JSON. Actual GitHub browser download 302 response verified `https://release-assets.githubusercontent.com/github-production-release-asset/<repo-ID>/<UUID>?...`; no temporary query strings are retained. The fixed URL guard rejects any other host, repo ID or path. Repository identity or certificate change requires explicit independently reviewed code change, not auto-discovery. Updater itself is deliberately not in the five-app catalogue.
