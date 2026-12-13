# HyperStream Fixed128 (experimental)

This repository builds an Android ARM64 HyperStream variant that requests the full **128-worker** connection ceiling for segmented downloads.

## What Fixed128 changes

- Forces the engine's effective connection setting to 128, regardless of the saved slider value.
- Removes the learned per-host connection cap from the scheduler.
- Removes the file-size-based initial worker cap.
- Lowers the planner split threshold to 1 byte so small files are not held back by the normal split-size setting.
- Sets the Android UI to show 128 as fixed rather than presenting a misleading adjustable value.

## Protocol limits still apply

Fixed128 launches up to 128 worker tasks when a download can be segmented. It cannot guarantee 128 active network connections in every situation:

- A server that ignores HTTP Range requests must use one stream; parallel ranges would duplicate or corrupt the file.
- A stream with unknown total size cannot be safely divided into byte ranges.
- A form POST waits until the server proves range support before starting additional requests.
- A server, proxy, or CDN can reject, throttle, or serialize excess connections. The build does not bypass remote server limits.
- Files smaller than 128 bytes cannot supply 128 non-empty byte ranges.

This patch intentionally keeps HyperStream's range validation and single-stream fallback so the downloaded file remains correct. Forcing 128 requests against a server that refuses them can make a download fail or run slower; it does not create additional bandwidth.

## Build

Open **Actions → HyperStream Fixed128 Android Build → Run workflow**. The workflow checks out upstream HyperStream Android, applies the checked source and UI patches, runs the Rust Android FFI tests, builds the ARM64 native library, assembles the release APK, and uploads it as a workflow artifact.

Upstream project: https://github.com/djsusmith/hyperstream-android
