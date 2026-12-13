# Build instructions

The recommended build path is the GitHub Actions workflow in `.github/workflows/android-build.yml`.

## What the workflow does

1. Checks out this repository and the upstream `djsusmith/hyperstream-android` source.
2. Applies the Fixed128 engine, scheduler, planner, and Android UI patches in `patches/apply_fixed128.py`.
3. Installs JDK 21 and the Rust nightly toolchain with the Android ARM64 target.
4. Runs the Rust Android FFI tests, including the Fixed128 connection-count regression test.
5. Builds the ARM64 native library with cargo-ndk.
6. Assembles the Android release APK and uploads the APK as a workflow artifact.

## Run a build

Open the repository's **Actions** tab, select **HyperStream Fixed128 Android Build**, then choose **Run workflow**. Download the artifact named `HyperStream-Fixed128-arm64` after the run succeeds.

## Important behavior and limitations

The engine requests 128 workers for segmented transfers regardless of the user's saved connection setting, learned per-host caps, or the normal file-size worker heuristic. The planner split threshold is reduced to one byte. The Android UI displays 128 as fixed.

This does not make every URL capable of 128 simultaneous network connections. A server that does not support byte ranges must remain on one stream to avoid corrupting the file. Unknown-size streams cannot be split safely, and a POST waits until range support is confirmed. Servers and intermediaries may reject, throttle, or serialize excess range requests. Such remote behavior cannot be overridden by a client patch.

The workflow tracks upstream `main`. If upstream changes the targeted source anchors or Android build layout, the patch deliberately fails rather than silently modifying a different implementation.
