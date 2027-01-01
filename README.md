# App Update Center

A local Android testing utility for five open-source/public-release applications. It makes checking and applying updates easier without replacing Android's package installer. Android 13 or later is required.

## Use

- Open the app. It reads version and signing identity for its five fixed package names on your device. It does not enumerate other apps.
- **Check releases** checks the five public repositories. An internet connection is required; without it, installed versions are still available locally.
- **Update all installed apps** queues the included apps already installed. Uncheck an app to skip it. An absent app is never included in this batch.
- Select an individual app to update; installing an absent app requires an additional explicit confirmation.
- On the first requested install, Android may require permission to install from this source. Enable it only if you trust this updater. Return and select the update again.
- Confirm each Android prompt. A decline or failure stops the active installation queue; cancel stops subsequent work. Leaving the app while downloading cancels the uncommitted operation. Android controls any already-committed transaction, which may finish after cancellation or approval.

Downloads are verified against public release digests, published checksum files, metadata where present, pinned signing identities and the currently installed package. Android independently verifies signatures and compatibility when committing installation. The updater rejects non-increasing versions at its local checks; a concurrent external update can race those checks, and Android applies its own signature and downgrade policy. No uninstall, arbitrary APK URL, account, device-admin, root, accessibility or background process is used.

## Build and test

Requires JDK 17, Android SDK 35, and the pinned Gradle wrapper. The project has no third-party runtime libraries.

```sh
python3 tests/verify-source.py
tests/test-policy.sh
./gradlew --dependency-verification strict --no-daemon :app:assembleDebug :app:lintDebug
```

The initial source candidate was validated on CPU with synthetic hostile metadata and five actual public release archives. Native compilation, emulator install/update/cancellation and a future signed release must pass the hosted gates before the application is suitable for device testing. No claim of untested device behavior is made.

See [security](docs/security.md), [release trust inventory](docs/trust-inventory.md), [pipeline](PIPELINE.md), and [testing](docs/testing.md).
