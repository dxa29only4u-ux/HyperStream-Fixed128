#!/usr/bin/env python3
"""Apply the experimental Fixed128 policy to HyperStream Android source.

The patch requests 128 workers for every segmented transfer. Protocol safety is retained:
servers without byte ranges, unknown-size streams, and POSTs that have not proven range
support cannot safely be split into 128 independent requests.
"""

from pathlib import Path


def replace_exact(source: str, old: str, new: str, *, count: int, label: str) -> str:
    actual = source.count(old)
    if actual != count:
        raise SystemExit(
            f"{label}: expected {count} matching anchor(s), found {actual}; "
            "upstream source may have changed."
        )
    return source.replace(old, new, count)


def patch_file(path: str, replacements: list[tuple[str, str, int, str]]) -> None:
    target = Path(path)
    if not target.is_file():
        raise SystemExit(f"Required upstream file is missing: {path}")
    source = target.read_text(encoding="utf-8")
    for old, new, count, label in replacements:
        source = replace_exact(source, old, new, count=count, label=f"{path}: {label}")
    target.write_text(source, encoding="utf-8")
    print(f"Patched {path}")


engine = "upstream/crates/engine/src/download.rs"
patch_file(
    engine,
    [
        (
            "        Options {\n            max_connections: 8,\n            min_split: 12 * 1024,",
            "        Options {\n            max_connections: MAX_CONNECTIONS_UNLOCKED,\n            min_split: 1,",
            1,
            "default options",
        ),
        (
            "    pub fn connections(&self) -> u32 {\n"
            "        self.max_connections.clamp(1, MAX_CONNECTIONS_UNLOCKED)\n"
            "    }",
            "    pub fn connections(&self) -> u32 {\n"
            "        MAX_CONNECTIONS_UNLOCKED\n"
            "    }",
            1,
            "force connection count",
        ),
        (
            "Planner::new(size, opts.min_split)",
            "Planner::new(size, 1)",
            2,
            "fresh planner minimum split",
        ),
        (
            "Planner::resume(saved.size, opts.min_split, &saved.segments)",
            "Planner::resume(saved.size, 1, &saved.segments)",
            1,
            "resume planner minimum split",
        ),
        (
            "    // No more connections than the host is known to allow.\n"
            "    let host = ctx.target().url.host_str().unwrap_or(\"\").to_owned();\n"
            "    let learned = ctx.opts.host_limits.as_ref().and_then(|h| h.cap(&host));\n"
            "    let wanted = ctx.opts.connections();\n"
            "    if let Some(cap) = learned.filter(|c| *c < wanted) {\n"
            "        ctx.shared\n"
            "            .event(format!(\"{host} allows {cap} connection(s) (learned)\"));\n"
            "    }\n"
            "    let max = learned.map_or(wanted, |c| c.min(wanted));\n"
            "    // A small file starts with fewer connections (one per INITIAL_PIECE): opened all at once\n"
            "    // they would cut it into slivers and fetch some twice (benchmark 2026-10-30: 256 KiB took\n"
            "    // 13-19 requests; IDM, which ramps up in waves, took 4). Later splits still go down to\n"
            "    // `min_split` as connections free up.\n"
            "    let size = ctx.shared.with_planner(|p| p.size());\n"
            "    let by_size = u32::try_from(size.div_ceil(INITIAL_PIECE)).unwrap_or(u32::MAX);\n"
            "    let max = max.min(by_size.max(1)).max(1);",
            "    // Fixed128: ignore learned host caps and the small-file worker heuristic.\n"
            "    // Range support and the planner still determine whether parallel transfers are valid.\n"
            "    let max = MAX_CONNECTIONS_UNLOCKED;",
            1,
            "force scheduler worker count",
        ),
        (
            "        assert_eq!(with(0).connections(), 1);\n"
            "        assert_eq!(with(100).connections(), 100);\n"
            "        assert_eq!(with(5000).connections(), MAX_CONNECTIONS_UNLOCKED);",
            "        assert_eq!(with(0).connections(), MAX_CONNECTIONS_UNLOCKED);\n"
            "        assert_eq!(with(8).connections(), MAX_CONNECTIONS_UNLOCKED);\n"
            "        assert_eq!(with(32).connections(), MAX_CONNECTIONS_UNLOCKED);\n"
            "        assert_eq!(with(5000).connections(), MAX_CONNECTIONS_UNLOCKED);",
            1,
            "Fixed128 regression test",
        ),
    ],
)

models = "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmModels.kt"
patch_file(
    models,
    [
        (
            '@SerialName("max_connections") val maxConnections: Int = 32,',
            '@SerialName("max_connections") val maxConnections: Int = 128,',
            2,
            "model defaults",
        ),
    ],
)

repository = "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmRepository.kt"
patch_file(
    repository,
    [
        (
            "            _uiState.value = parsed.copy(settings = effectiveSettings)",
            "            _uiState.value = parsed.copy(settings = effectiveSettings.copy(maxConnections = 128))",
            1,
            "force displayed setting",
        ),
        (
            "                it.copy(maxConnections = it.maxConnections.coerceIn(1, 128))",
            "                it.copy(maxConnections = 128)",
            1,
            "force saved setting",
        ),
    ],
)

settings_screen = "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt"
patch_file(
    settings_screen,
    [
        (
            '                    Text("Default Connections per Download: ${s.maxConnections} / 128")\n'
            "                    Slider(\n"
            "                        value = s.maxConnections.toFloat(),\n"
            "                        onValueChange = { v -> onUpdateSettings { it.copy(maxConnections = v.toInt().coerceIn(1, 128)) } },\n"
            "                        valueRange = 1f..128f\n"
            "                    )",
            '                    Text("Connections per Download: 128 (forced)")\n'
            "                    Slider(\n"
            "                        value = 128f,\n"
            "                        onValueChange = {},\n"
            "                        valueRange = 1f..128f,\n"
            "                        enabled = false\n"
            "                    )",
            1,
            "fixed connection UI",
        ),
        (
            'text = "Min Split Size: ${s.minSplitKb} KB • Global Speed Cap: ${if (s.speedLimitKbps == 0L) "Unlimited" else "${s.speedLimitKbps} KB/s"}",',
            'text = "Split threshold: 1 byte (forced) • Global Speed Cap: ${if (s.speedLimitKbps == 0L) "Unlimited" else "${s.speedLimitKbps} KB/s"}",',
            1,
            "fixed split UI",
        ),
    ],
)

new_download = "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/NewDownloadSheet.kt"
patch_file(
    new_download,
    [
        (
            "    val connectionChoices = listOf(16, 32, 64, 128)",
            "    val connectionChoices = listOf(128)",
            1,
            "new download selector",
        ),
        (
            '                    text = "Connections",',
            '                    text = "Connections (fixed at 128)",',
            1,
            "new download label",
        ),
    ],
)

print("Fixed256 policy applied: 256 requested workers; protocol-correct single-stream fallbacks remain enabled.")


# Fixed256 + Buzzheavier WebView resolver.
# Keep this as a second-stage patch so the existing, already-validated Fixed128
# anchors remain useful while the unlocked ceiling is raised end-to-end.
patch_file(
    "upstream/crates/engine/src/download.rs",
    [
        (
            "pub const MAX_CONNECTIONS_UNLOCKED: u32 = 128;",
            "pub const MAX_CONNECTIONS_UNLOCKED: u32 = 256;",
            1,
            "raise native engine ceiling to 256",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmModels.kt",
    [
        (
            '@SerialName("max_connections") val maxConnections: Int = 128,',
            '@SerialName("max_connections") val maxConnections: Int = 256,',
            2,
            "256 model defaults",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmRepository.kt",
    [
        (
            "connections.coerceIn(1, 128)",
            "connections.coerceIn(1, 256)",
            1,
            "allow 256 per-download connections",
        ),
        (
            "maxConnections = 128",
            "maxConnections = 256",
            5,
            "force 256 setting and restore state",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    [
        (
            'Text("Connections per Download: 128 (forced)")',
            'Text("Connections per Download: 256 (forced)")',
            1,
            "256 fixed connection label",
        ),
        (
            "value = 128f,",
            "value = 256f,",
            1,
            "256 fixed slider value",
        ),
        (
            "valueRange = 1f..128f,",
            "valueRange = 1f..256f,",
            1,
            "256 slider range",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/NewDownloadSheet.kt",
    [
        (
            "val connectionChoices = listOf(128)",
            "val connectionChoices = listOf(256)",
            1,
            "force 256 new-download choice",
        ),
        (
            'text = "Connections (fixed at 128)",',
            'text = "Connections (fixed at 256)",',
            1,
            "256 new-download label",
        ),
        (
            "meta.sizeBytes >= 200L * mb -> 128",
            "meta.sizeBytes >= 200L * mb -> 256",
            1,
            "select 256 for large files",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/components/SegmentMapBar.kt",
    [
        (
            "maxConnections.coerceIn(1, 128)",
            "maxConnections.coerceIn(1, 256)",
            2,
            "render up to 256 connection slots",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/components/SmartFormatPickerSheet.kt",
    [
        (
            "listOf(16, 32, 64, 128)",
            "listOf(16, 32, 64, 128, 256)",
            1,
            "expose 256 in format picker",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/a2ui/A2uiRenderer.kt",
    [
        (
            " / 128 Threads • Peak ",
            " / 256 Threads • Peak ",
            1,
            "256 thread status label",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/browser/VideoGrabberWebView.kt",
    [
        (
            "                onClick = { onDownloadDetectedMedia(bestCandidate) },",
            """                onClick = {
                    if (currentPageUrl.contains("buzzheavier.com", ignoreCase = true)) {
                        webViewRef?.evaluateJavascript(BUZZHEAVIER_RESOLVE_JS) { raw ->
                            val resolved = runCatching {
                                org.json.JSONTokener(raw).nextValue() as? String
                            }.getOrNull()
                            if (!resolved.isNullOrBlank() && resolved.startsWith("https://")) {
                                // Keep the complete signed URL, including its v= token.
                                onDownloadDetectedMedia(resolved)
                            } else {
                                val message = resolved?.removePrefix("ERR:")
                                    ?: "Buzzheavier link extraction failed"
                                webViewRef?.context?.let { context ->
                                    android.widget.Toast.makeText(
                                        context,
                                        message,
                                        android.widget.Toast.LENGTH_LONG
                                    ).show()
                                }
                            }
                        }
                    } else {
                        onDownloadDetectedMedia(bestCandidate)
                    }
                },""",
            1,
            "route Buzzheavier through its in-session resolver",
        ),
        (
            "private const val VIDEO_DOM_SNIFFER_JS =",
            """private const val BUZZHEAVIER_RESOLVE_JS = \"\"\"
(async function() {
    try {
        const link = document.querySelector('a[hx-get*=\"/download\"], button[hx-get*=\"/download\"]');
        if (!link) return 'ERR:Download control not found on this Buzzheavier page';
        const rawEndpoint = link.getAttribute('hx-get');
        const endpoint = new URL(rawEndpoint, window.location.href).href;
        const response = await fetch(endpoint, {
            method: 'GET',
            credentials: 'include',
            headers: {
                'HX-Request': 'true',
                'HX-Current-URL': window.location.href
            }
        });
        const redirect = response.headers.get('HX-Redirect');
        if (redirect) return new URL(redirect, window.location.href).href;
        if (response.redirected && response.url) return response.url;
        if (response.status === 403 || response.headers.get('cf-mitigated') === 'challenge') {
            return 'ERR:Cloudflare challenge: complete it in this browser, then retry';
        }
        return 'ERR:Buzzheavier did not return HX-Redirect (HTTP ' + response.status + ')';
    } catch (error) {
        return 'ERR:' + String(error);
    }
})();
\"\"\"

private const val VIDEO_DOM_SNIFFER_JS =""",
            1,
            "install same-session Buzzheavier HX-Redirect resolver",
        ),
    ],
)

print("Fixed256 + Buzzheavier patch applied. The engine still respects server Range support and Cloudflare challenges.")


patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    [
        (
            'text = "Engine Concurrency (Unlocked 1..128 Threads)"',
            'text = "Engine Concurrency (Unlocked 1..256 Threads)"',
            1,
            "256 engine concurrency heading",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/service/HyperStreamDownloadService.kt",
    [
        (
            "HyperStream 128-Thread Engine Ready",
            "HyperStream 256-Thread Engine Ready",
            2,
            "256 engine notification title",
        ),
    ],
)



patch_file(
    "upstream/crates/android-ffi/src/controller.rs",
    [
        (
            "/// Maximum connections unlocked on Android (`1..=128`).",
            "/// Maximum connections unlocked on Android (`1..=256`).",
            1,
            "update Android FFI concurrency documentation",
        ),
    ],
)


patch_file(
    "upstream/crates/android-ffi/src/lib.rs",
    [
        (
            "fn clamps_connections_up_to_128_unlocked() {",
            "fn clamps_connections_up_to_256_unlocked() {",
            1,
            "rename concurrency ceiling regression test",
        ),
        (
            "        assert_eq!(clamp_connections(500), 128);",
            "        assert_eq!(clamp_connections(256), 256);\n        assert_eq!(clamp_connections(500), 256);",
            1,
            "expect 256 connection clamp",
        ),
    ],
)
