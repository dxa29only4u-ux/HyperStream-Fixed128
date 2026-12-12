# Build instructions

The recommended build path is the GitHub Actions workflow in `.github/workflows/android-build.yml`.

## What the workflow does

1. Checks out this repository and the upstream `djsusmith/hyperstream-android` source.
2. Applies `patches/apply_fixed128.py` to the upstream Rust download scheduler.
3. Installs JDK 21 and the Rust nightly toolchain with the Android ARM64 target.
4. Runs the Android FFI Rust tests.
5. Builds the ARM64 native library with cargo-ndk.
6. Assembles the Android release APK and uploads the APK as an Actions artifact.

## Run a build

Open the repository's **Actions** tab, select **HyperStream Fixed128 Android Build**, then choose **Run workflow**. Download the artifact named `HyperStream-Fixed128-arm64` after the run succeeds.

## Important limitations

The patch bypasses the learned per-host connection cap only. It retains the size-based cap and does not guarantee 128 active workers. The remote server may reject or throttle concurrent range requests. More connections can reduce performance or cause failures; test against the same URL and network as the stock build.

The workflow tracks upstream `main`. If upstream changes the scheduler source or Android build layout, the checked patch or build steps may fail rather than silently applying to a different implementation.
