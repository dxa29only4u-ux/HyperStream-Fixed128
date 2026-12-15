# HyperStream 256-Ceiling + Buzzheavier + Adaptive Engine

This repository builds an experimental Android ARM64 HyperStream variant based on upstream HyperStream Android.

## Download engine

- The connection selector supports **1–256 connections**. 256 is the maximum ceiling, not a promise that every download will open 256 network connections.
- Server range support, file size, known per-host limits, and remote throttling still constrain the number of workers.
- The browser integration resolves Buzzheavier's own download redirect using the in-app browser session. It does not bypass site or Cloudflare verification.

## Adaptive Engine (optional)

Adaptive Engine is available as an ON/OFF switch in Settings and is **OFF by default**.

When ON, each new download starts with up to 4 workers. Every 500 ms, the engine may add up to 4 more workers if existing workers are actively receiving data, until it reaches the allowed limit. This gradual ramp-up avoids immediately opening the full requested worker pool.

The existing scheduler protections remain active: learned host caps, file-size limits, HTTP Range validation, the POST range-confirmation gate, retry/resume behavior, and slow-worker shedding. The feature does not combine Wi-Fi and mobile data or bypass a server's limits.

When OFF, the engine uses its previous startup behavior and opens the allowed worker pool immediately. Changing the switch applies to **new downloads**; downloads already running keep the options they started with.

## Shizuku

The build also includes the optional Shizuku Enhanced Mode integration. Its system-level actions require Shizuku to be running and HyperStream to have permission.

## Build

Open **Actions → HyperStream 256-Ceiling + Buzzheavier + Adaptive Engine Android Build → Run workflow**. The workflow checks out upstream HyperStream Android, applies the connection/Buzzheavier, Shizuku, and Adaptive Engine patches, runs Rust tests, builds the ARM64 native library, assembles the release APK, and uploads it as a workflow artifact.

Upstream project: https://github.com/djsusmith/hyperstream-android
