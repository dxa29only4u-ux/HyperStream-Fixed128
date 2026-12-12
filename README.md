# HyperStream Fixed128 (experimental)

This repository contains a reproducible Android ARM64 build workflow and a small experimental patch for HyperStream.

## What the patch changes

The patch bypasses the engine's learned per-host connection cap and lets the scheduler try the configured connection count.

It does **not** remove the file-size-based worker cap, guarantee 128 active connections, or override server-side limits. Servers may reject, throttle, or serialize excess range requests. Actual throughput depends on the server, file size, network, and device.

## Build

Open **Actions → HyperStream Fixed128 Android Build → Run workflow**. The workflow checks out the upstream HyperStream Android source, applies the checked patch, runs the Rust Android FFI tests, builds the ARM64 native library, assembles the release APK, and uploads it as a workflow artifact.

## Compatibility and safety

This is an experimental performance patch. Compare download stability and throughput against an unmodified build. If a server returns errors or performance gets worse, use the unmodified build.

Upstream project: https://github.com/djsusmith/hyperstream-android
