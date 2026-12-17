<p align="center">
  <img src="assets/ic_launcher.png" alt="Hyperion launcher icon" width="220">
</p>

<h1 align="center">Hyperion</h1>
<p align="center">Android Download Manager · ARM64</p>

Hyperion is a customized Android download manager build focused on configurable parallel downloads, browser handoff, and Shizuku integration.

## Features

- **1–256 connections:** choose a connection count for the default setting and individual downloads. The actual number of active connections depends on range support, file size, and server/CDN limits.
- **Buzzheavier browser handoff:** the in-app browser resolves the page's own download endpoint and passes the resulting signed URL to the native downloader. Complete any site or Cloudflare challenge in the browser before retrying.
- **Shizuku Enhanced Mode:** optional integration for supported Shizuku-backed operations.
- **Dual Network (opt-in):** routes parallel HTTP/HTTPS download connections across Android Wi-Fi and cellular networks through a local SOCKS5 bridge. Mobile data may incur carrier charges; VPN and custom proxy configurations are not supported while this mode is enabled.
- **ARM64 build:** the current workflow assembles the Android ARM64 release APK.

## Build

Open **Actions → Hyperion Android Build → Run workflow**. After a successful run, download the **Hyperion-arm64** artifact.

The workflow checks out the Android source, applies the project patches, runs the native Android FFI tests, builds the ARM64 library, and assembles the APK.

## Compatibility

The displayed app name and launcher icon are branded as **Hyperion**. Hyperion uses the distinct Android application ID `com.hyperion.downloadmanager`, so it installs alongside the upstream HyperStream app instead of replacing it. The internal Kotlin namespace remains `com.hyperstream.downloadmanager` for native/JNI compatibility.

## Upstream and attribution

Hyperion's Android application layer is built on the open-source project [djsusmith/hyperstream-android](https://github.com/djsusmith/hyperstream-android), which in turn incorporates [Mister Download Manager](https://github.com/anefzaoui/misterdownloadmanager). Retain and follow the upstream license and attribution requirements when redistributing builds.

The Adaptive Engine experiment is not included.
