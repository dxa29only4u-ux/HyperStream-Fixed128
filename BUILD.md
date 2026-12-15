# Build instructions

The recommended build path is the GitHub Actions workflow in `.github/workflows/android-build.yml`.

## What the workflow does

1. Checks out this repository and the upstream `djsusmith/hyperstream-android` source.
2. Applies the configurable 1–256 connection ceiling and Buzzheavier browser integration.
3. Applies the official Shizuku API / UserService integration.
4. Adds the optional Adaptive Engine setting to the Android UI, persisted settings, native controller, and Rust download scheduler.
5. Runs the Rust tests for `mdm-engine` and `mdm-android-ffi`.
6. Builds the ARM64 native library with `cargo-ndk`.
7. Assembles the Android release APK and uploads the APK as a workflow artifact.

## Run a build

Open the repository's **Actions** tab, select **HyperStream 256-Ceiling + Buzzheavier + Adaptive Engine Android Build**, then choose **Run workflow**. Download the artifact named `HyperStream-AdaptiveEngine-arm64` after the run succeeds.

## Adaptive Engine behavior

Adaptive Engine is OFF by default. When enabled, new downloads start with up to 4 workers and may add up to 4 workers every 500 ms while existing workers are receiving data. It stops ramping at the effective limit established by the configured connection count, file size, and learned host cap.

When disabled, the original worker startup behavior is retained. The switch affects newly started downloads; active downloads keep the options captured when they started.

The engine continues to validate HTTP Range support, waits for POST range confirmation, and uses its existing retry/resume and slow-worker balancing behavior. It cannot override remote server or CDN connection limits.

## Upstream tracking

The workflow tracks upstream `main`. If upstream changes a source anchor or Android build layout used by a patch, the patch deliberately fails rather than silently modifying a different implementation.
