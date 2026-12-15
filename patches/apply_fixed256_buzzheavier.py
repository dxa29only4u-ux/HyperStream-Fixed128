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
            "        Options {\n            max_connections: 128,\n            min_split: 1,",
            1,
            "default options and small split threshold",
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
            "default connection settings",
        ),
    ],
)

print("Variable concurrency base applied: configured values are preserved; the native maximum is raised separately to 256.")


# Fixed256 + Buzzheavier WebView resolver.

# 256 is the ceiling, not a forced connection count. Preserve the user's
# selected value from Settings or the per-download selector all the way to Rust.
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
    "upstream/crates/android-ffi/src/models.rs",
    [
        (
            "            max_connections: 32,",
            "            max_connections: 128,",
            1,
            "set a moderate configurable default",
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
            "allow per-download values through 256",
        ),
        (
            "it.maxConnections.coerceIn(1, 128)",
            "it.maxConnections.coerceIn(1, 256)",
            1,
            "allow saved default values through 256",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    [
        (
            'text = "Engine Concurrency (Unlocked 1..128 Threads)"',
            'text = "Engine Concurrency (Unlocked 1..256 Threads)"',
            1,
            "show selectable 256 maximum",
        ),
        (
            'Text("Default Connections per Download: ${s.maxConnections} / 128")',
            'Text("Default Connections per Download: ${s.maxConnections} / 256")',
            1,
            "show current configured default",
        ),
        (
            "onUpdateSettings { it.copy(maxConnections = v.toInt().coerceIn(1, 128)) }",
            "onUpdateSettings { it.copy(maxConnections = v.toInt().coerceIn(1, 256)) }",
            1,
            "save settings value in 1..256",
        ),
        (
            "valueRange = 1f..128f",
            "valueRange = 1f..256f,\n                        steps = 254",
            1,
            "allow every integer setting from 1 through 256",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/NewDownloadSheet.kt",
    [
        (
            "import androidx.compose.material3.Surface",
            "import androidx.compose.material3.Surface\nimport androidx.compose.material3.Slider",
            1,
            "import per-download connection slider",
        ),
        (
            """    val connectionChoices = listOf(16, 32, 64, 128)
    var selectedConnections by remember {
        mutableIntStateOf(connectionChoices.minByOrNull { kotlin.math.abs(it - defaultConnections) } ?: 128)
    }""",
            """    var selectedConnections by remember(initialRequest?.url, defaultConnections) {
        mutableIntStateOf(defaultConnections.coerceIn(1, 256))
    }""",
            1,
            "initialize per-download count from the saved user preference",
        ),
        (
            """            // Connections segmented selector
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(
                    text = "Connections",
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.SemiBold
                )
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(4.dp),
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        connectionChoices.forEach { count ->
                            val selected = selectedConnections == count
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = if (selected) MaterialTheme.colorScheme.primary else Color.Transparent,
                                modifier = Modifier
                                    .weight(1f)
                                    .clickable { selectedConnections = count }
                            ) {
                                Box(
                                    modifier = Modifier.padding(vertical = 10.dp),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Text(
                                        text = count.toString(),
                                        color = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 14.sp
                                    )
                                }
                            }
                        }
                    }
                }
            }""",
            """            // Exact per-download concurrency selector: every integer from 1 to 256.
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Connections",
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "$selectedConnections / 256",
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold
                    )
                }
                Slider(
                    value = selectedConnections.toFloat(),
                    onValueChange = { selectedConnections = it.toInt().coerceIn(1, 256) },
                    valueRange = 1f..256f,
                    steps = 254
                )
                Text(
                    text = "Choose 1–256 parallel connections. The server and file size may limit the number actually opened.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }""",
            1,
            "replace preset pills with an exact 1..256 slider",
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
            "import androidx.compose.material3.Surface",
            "import androidx.compose.material3.Surface\nimport androidx.compose.material3.Slider",
            1,
            "import smart-format connection slider",
        ),
        (
            """                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                listOf(16, 32, 64, 128).forEach { conns ->
                                    val active = selectedConnections == conns
                                    FilterChip(
                                        selected = active,
                                        onClick = {
                                            selectedConnections = conns
                                            userOverrodeConnections = true
                                            autoThreadReason = "Manual selection (${conns}T)"
                                        },
                                        label = { Text("${conns}T", fontWeight = if (active) FontWeight.Bold else FontWeight.Normal) },
                                        colors = FilterChipDefaults.filterChipColors(
                                            selectedContainerColor = MaterialTheme.colorScheme.primary,
                                            selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                                            containerColor = MaterialTheme.colorScheme.surfaceVariant
                                        ),
                                        border = BorderStroke(
                                            width = if (active) 1.5.dp else 1.dp,
                                            color = if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)
                                        )
                                    )
                                }
                            }""",
            """                            Text(
                                text = "${selectedConnections}T / 256T",
                                color = MaterialTheme.colorScheme.primary,
                                fontWeight = FontWeight.Bold
                            )""",
            1,
            "display exact selected smart-format connection count",
        ),
        (
            """                        Text(
                            text = autoThreadReason,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.primary
                        )""",
            """                        Slider(
                            value = selectedConnections.toFloat(),
                            onValueChange = { value ->
                                selectedConnections = value.toInt().coerceIn(1, 256)
                                userOverrodeConnections = true
                                autoThreadReason = "Manual selection (${selectedConnections}T)"
                            },
                            valueRange = 1f..256f,
                            steps = 254
                        )
                        Text(
                            text = autoThreadReason,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.primary
                        )""",
            1,
            "allow smart-format downloads to select every integer from 1 to 256",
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
    "android/app/src/main/java/com/hyperstream/downloadmanager/service/HyperStreamDownloadService.kt",
    [
        (
            "HyperStream 128-Thread Engine Ready",
            "HyperStream 256-Worker Engine Ready",
            2,
            "256 maximum engine notification title",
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
            "/// Clamps any requested connection count into `1..=MAX_CONNECTIONS_UNLOCKED` (`128`).",
            "/// Clamps any requested connection count into `1..=MAX_CONNECTIONS_UNLOCKED` (`256`).",
            1,
            "update FFI clamp documentation",
        ),
        (
            """    fn clamps_connections_up_to_128_unlocked() {
        assert_eq!(clamp_connections(0), 1);
        assert_eq!(clamp_connections(8), 8);
        assert_eq!(clamp_connections(32), 32);
        assert_eq!(clamp_connections(128), 128);
        assert_eq!(clamp_connections(500), 128);
    }""",
            """    fn clamps_connections_up_to_256_unlocked() {
        assert_eq!(clamp_connections(0), 1);
        assert_eq!(clamp_connections(1), 1);
        assert_eq!(clamp_connections(8), 8);
        assert_eq!(clamp_connections(32), 32);
        assert_eq!(clamp_connections(128), 128);
        assert_eq!(clamp_connections(256), 256);
        assert_eq!(clamp_connections(500), 256);
    }""",
            1,
            "test configurable connection range and upper clamp",
        ),
    ],
)

print("Variable concurrency enabled: Settings and per-download selectors accept 1..=256; engine honors the requested value subject to server and file constraints.")


patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/browser/VideoGrabberWebView.kt",
    [
        (
            "                onClick = { onDownloadDetectedMedia(bestCandidate) },",
            """                onClick = {
                    if (currentPageUrl.contains("buzzheavier.com", ignoreCase = true) ||
                        currentPageUrl.contains("bzzhr.to", ignoreCase = true)
                    ) {
                        val targetWebView = webViewRef
                        if (targetWebView == null) {
                            onDownloadDetectedMedia(bestCandidate)
                        } else {
                            val handler = android.os.Handler(android.os.Looper.getMainLooper())
                            var attempts = 0
                            targetWebView.evaluateJavascript(BUZZHEAVIER_RESOLVE_JS, null)
                            fun pollBuzzheavierResult() {
                                targetWebView.evaluateJavascript(
                                    "window.__hsBuzzheavierResult || '__PENDING__'"
                                ) { raw ->
                                    val result = runCatching {
                                        org.json.JSONTokener(raw).nextValue() as? String
                                    }.getOrNull()
                                    when {
                                        result == null || result == "__PENDING__" -> {
                                            attempts++
                                            if (attempts < 200) {
                                                handler.postDelayed({ pollBuzzheavierResult() }, 100)
                                            } else {
                                                android.widget.Toast.makeText(
                                                    targetWebView.context,
                                                    "Buzzheavier resolver timed out. Complete any browser verification and retry.",
                                                    android.widget.Toast.LENGTH_LONG
                                                ).show()
                                            }
                                        }
                                        result.startsWith("https://") -> onDownloadDetectedMedia(result)
                                        else -> android.widget.Toast.makeText(
                                            targetWebView.context,
                                            result.removePrefix("ERR:"),
                                            android.widget.Toast.LENGTH_LONG
                                        ).show()
                                    }
                                }
                            }
                            pollBuzzheavierResult()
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
(function() {
    window.__hsBuzzheavierResult = '__PENDING__';
    (async function() {
        try {
            const links = Array.from(document.querySelectorAll(
                'a[hx-get*="/download"], button[hx-get*="/download"], [data-hx-get*="/download"]'
            ));
            const link = links.find(el => el.getAttribute('hx-get') || el.getAttribute('data-hx-get'));
            if (!link) {
                window.__hsBuzzheavierResult = 'ERR:Download control not found. Open the actual Buzzheavier file page and retry.';
                return;
            }
            const rawEndpoint = link.getAttribute('hx-get') || link.getAttribute('data-hx-get');
            const endpoint = new URL(rawEndpoint, window.location.href).href;
            const response = await fetch(endpoint, {
                method: 'GET',
                credentials: 'same-origin',
                redirect: 'manual',
                referrer: window.location.href,
                headers: {
                    'HX-Request': 'true',
                    'HX-Current-URL': window.location.href
                }
            });
            const redirect = response.headers.get('HX-Redirect') ||
                response.headers.get('hx-redirect') ||
                response.headers.get('Location') ||
                response.headers.get('location');
            if (redirect) {
                window.__hsBuzzheavierResult = new URL(redirect, endpoint).href;
                return;
            }
            if (response.type === 'opaqueredirect' && response.url) {
                window.__hsBuzzheavierResult = response.url;
                return;
            }
            if (response.status === 403 || response.headers.get('cf-mitigated') === 'challenge') {
                window.__hsBuzzheavierResult = 'ERR:Cloudflare verification is required. Complete the challenge in this browser, then retry.';
                return;
            }
            window.__hsBuzzheavierResult = 'ERR:Buzzheavier returned no HX-Redirect (HTTP ' + response.status + ').';
        } catch (error) {
            window.__hsBuzzheavierResult = 'ERR:' + String(error);
        }
    })();
    return 'started';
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


# Browser-to-engine download handoff (1DM-style session metadata).
# The embedded WebView now forwards the URL together with its browser session
# headers so protected file hosts can authenticate the native engine request.
patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/browser/VideoGrabberWebView.kt",
    [
        (
            "fun VideoGrabberWebView(\n    initialUrl: String,\n    onDownloadDetectedMedia: (String) -> Unit,\n    modifier: Modifier = Modifier",
            "fun VideoGrabberWebView(\n    initialUrl: String,\n    onDownloadDetectedMedia: (String) -> Unit,\n    onDownloadRequest: (ExternalDownloadRequest) -> Unit,\n    modifier: Modifier = Modifier",
            1,
            "expose browser download request callback",
        ),
        (
            "                    onDownloadDetectedMedia = { url ->\n                        isFullscreen = false\n                        onDownloadDetectedMedia(url)\n                    },\n                    modifier = Modifier.fillMaxSize()",
            "                    onDownloadDetectedMedia = { url ->\n                        isFullscreen = false\n                        onDownloadDetectedMedia(url)\n                    },\n                    onDownloadRequest = { request ->\n                        isFullscreen = false\n                        onDownloadRequest(request)\n                    },\n                    modifier = Modifier.fillMaxSize()",
            1,
            "forward download request from fullscreen browser",
        ),
        (
            "            onDownloadDetectedMedia = onDownloadDetectedMedia,\n            modifier = modifier",
            "            onDownloadDetectedMedia = onDownloadDetectedMedia,\n            onDownloadRequest = onDownloadRequest,\n            modifier = modifier",
            1,
            "forward download request from embedded browser",
        ),
        (
            "    onDownloadDetectedMedia: (String) -> Unit,\n    modifier: Modifier = Modifier\n) {\n    val detectedMediaUrls",
            "    onDownloadDetectedMedia: (String) -> Unit,\n    onDownloadRequest: (ExternalDownloadRequest) -> Unit,\n    modifier: Modifier = Modifier\n) {\n    val detectedMediaUrls",
            1,
            "accept browser session download callback",
        ),
        (
            "                        setDownloadListener { url, _, _, _, _ ->\n                            onDownloadDetectedMedia(url)\n                        }",
            "                        setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->\n                            val fileName = Regex(\"filename\\\\*=UTF-8''([^;]+)|filename=[\\\\\\\"']?([^;\\\\\\\"']+)[\\\\\\\"']?\", RegexOption.IGNORE_CASE)\n                                .find(contentDisposition.orEmpty())?.let { match ->\n                                    (match.groups[1]?.value ?: match.groups[2]?.value)?.let { raw ->\n                                        runCatching { java.net.URLDecoder.decode(raw.trim(), \"UTF-8\") }.getOrDefault(raw.trim())\n                                    }\n                                }\n                            val cookie = CookieManager.getInstance().getCookie(url)\n                            onDownloadRequest(\n                                ExternalDownloadRequest(\n                                    url = url,\n                                    kind = LinkKind.DIRECT_FILE,\n                                    fileName = fileName,\n                                    mimeType = mimeType,\n                                    userAgent = userAgent ?: settings.userAgentString,\n                                    referer = currentPageUrl,\n                                    cookie = cookie,\n                                    isExternalBrowserHandoff = true\n                                )\n                            )\n                        }",
            1,
            "capture browser download URL and session headers",
        ),
        (
            "                    } else {\n                        onDownloadDetectedMedia(bestCandidate)\n                    }\n                },",
            """                    } else {
                        val target = bestCandidate
                        onDownloadRequest(
                            ExternalDownloadRequest(
                                url = target,
                                kind = LinkParser.extractDownloadableTarget(target)?.kind ?: LinkKind.GENERIC_URL,
                                userAgent = webViewRef?.settings?.userAgentString,
                                referer = currentPageUrl,
                                cookie = CookieManager.getInstance().getCookie(target),
                                isExternalBrowserHandoff = true
                            )
                        )
                    }
                },""",
            1,
            "send browser session metadata for manual download action",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/GrabberScreen.kt",
    [
        (
            "                            onDownloadDetectedMedia = { url -> onOpenFormatPicker(url) },\n                            modifier = Modifier",
            "                            onDownloadDetectedMedia = { url -> onOpenFormatPicker(url) },\n                            onDownloadRequest = { request -> repository.setPendingExternalDownload(request) },\n                            modifier = Modifier",
            1,
            "route browser downloads to header-aware download sheet",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/ProgressInspectorSheet.kt",
    [
        (
            """                                    onRefreshLink?.invoke(caughtUrl)
                                    showRefreshLinkDialog = false
                                    onDismiss()
                                }
                            )""",
            """                                    onRefreshLink?.invoke(caughtUrl)
                                    showRefreshLinkDialog = false
                                    onDismiss()
                                },
                                onDownloadRequest = { request ->
                                    refreshUrlInput = request.url
                                    showBrowserCatcher = false
                                    onRefreshLink?.invoke(request.url)
                                    showRefreshLinkDialog = false
                                    onDismiss()
                                }
                            )""",
            1,
            "pass browser download request in progress inspector",
        ),
    ],
)

print("Browser session handoff installed: URL + User-Agent + Referer + Cookie + filename/MIME metadata.")


# Dedicated full Browser tab (separate from the media Grabber).
browser_screen = r'''package com.hyperstream.downloadmanager.ui.screens

import android.annotation.SuppressLint
import android.net.Uri
import android.webkit.CookieManager
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.view.ViewGroup
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.hyperstream.downloadmanager.browser.ExternalDownloadRequest
import com.hyperstream.downloadmanager.browser.LinkKind
import com.hyperstream.downloadmanager.browser.LinkParser
import org.json.JSONArray
import java.net.URLDecoder

private data class HyperStreamBrowserTab(val id: Int, val url: String, val title: String)
private const val BROWSER_HOME = "https://www.google.com"

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun BrowserScreen(
    onDownloadRequest: (ExternalDownloadRequest) -> Unit,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val prefs = remember(context) {
        context.getSharedPreferences("hyperstream_browser", android.content.Context.MODE_PRIVATE)
    }
    val tabs = remember { mutableStateListOf(HyperStreamBrowserTab(1, BROWSER_HOME, "New tab")) }
    var nextTabId by remember { mutableIntStateOf(2) }
    var selectedTabId by remember { mutableIntStateOf(1) }
    val currentTab = tabs.firstOrNull { it.id == selectedTabId } ?: tabs.first()
    var address by remember(currentTab.id) { mutableStateOf(currentTab.url) }
    var pageProgress by remember { mutableIntStateOf(100) }
    var webViewRef by remember(currentTab.id) { mutableStateOf<WebView?>(null) }
    var menuExpanded by remember { mutableStateOf(false) }
    var showHistory by remember { mutableStateOf(false) }
    var showBookmarks by remember { mutableStateOf(false) }
    var desktopMode by remember { mutableStateOf(false) }
    var fileChooserCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }

    val history = remember {
        mutableStateListOf<String>().apply {
            val data = runCatching { JSONArray(prefs.getString("history", "[]")) }.getOrNull()
            if (data != null) for (i in 0 until data.length()) {
                data.optString(i).takeIf { it.startsWith("http") }?.let { add(it) }
            }
        }
    }
    val bookmarks = remember {
        mutableStateListOf<String>().apply {
            addAll(prefs.getStringSet("bookmarks", emptySet()).orEmpty().toList())
        }
    }
    val filePicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        fileChooserCallback?.onReceiveValue(uris.toTypedArray())
        fileChooserCallback = null
    }

    fun saveHistory(url: String) {
        history.remove(url)
        history.add(0, url)
        while (history.size > 100) history.removeAt(history.lastIndex)
        val json = JSONArray()
        history.forEach { json.put(it) }
        prefs.edit().putString("history", json.toString()).apply()
    }

    fun openTab(url: String = BROWSER_HOME) {
        val id = nextTabId++
        tabs.add(HyperStreamBrowserTab(id, url, "New tab"))
        selectedTabId = id
        address = url
    }

    fun closeTab(id: Int) {
        if (tabs.size == 1) {
            tabs[0] = HyperStreamBrowserTab(tabs[0].id, BROWSER_HOME, "New tab")
            selectedTabId = tabs[0].id
            address = BROWSER_HOME
            webViewRef?.loadUrl(BROWSER_HOME)
        } else {
            val oldIndex = tabs.indexOfFirst { it.id == id }
            tabs.removeAll { it.id == id }
            if (selectedTabId == id) {
                val next = tabs[(oldIndex - 1).coerceAtLeast(0).coerceAtMost(tabs.lastIndex)]
                selectedTabId = next.id
                address = next.url
            }
        }
    }

    fun navigate(raw: String) {
        val value = raw.trim()
        if (value.isBlank()) return
        val target = when {
            value.startsWith("https://", true) || value.startsWith("http://", true) -> value
            value.contains('.') && !value.contains(' ') -> "https://" + value
            else -> "https://www.google.com/search?q=" + Uri.encode(value)
        }
        address = target
        webViewRef?.loadUrl(target)
    }

    fun sendDownload(url: String, userAgent: String?, disposition: String?, mimeType: String?, referer: String?) {
        val nameMatch = Regex("""filename\*=UTF-8''([^;]+)|filename=["']?([^;"']+)""", RegexOption.IGNORE_CASE)
            .find(disposition.orEmpty())
        val rawName = nameMatch?.groups?.get(1)?.value ?: nameMatch?.groups?.get(2)?.value
        val fileName = rawName?.let {
            runCatching { URLDecoder.decode(it.trim().trim('"', '\''), "UTF-8") }.getOrDefault(it.trim())
        }
        val kind = LinkParser.extractDownloadableTarget(url)?.kind
            ?.takeIf { it == LinkKind.TORRENT_FILE || it == LinkKind.MAGNET }
            ?: LinkKind.DIRECT_FILE
        CookieManager.getInstance().flush()
        onDownloadRequest(
            ExternalDownloadRequest(
                url = url,
                kind = kind,
                fileName = fileName,
                mimeType = mimeType,
                userAgent = userAgent ?: webViewRef?.settings?.userAgentString,
                referer = referer,
                cookie = CookieManager.getInstance().getCookie(url),
                isExternalBrowserHandoff = true
            )
        )
    }

    Column(modifier = modifier.fillMaxSize()) {
        Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 6.dp, vertical = 5.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            tabs.forEach { tab ->
                Surface(
                    color = if (tab.id == selectedTabId) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.clickable {
                        selectedTabId = tab.id
                        address = tab.url
                    }
                ) {
                    Row(
                        modifier = Modifier.padding(start = 10.dp, end = 3.dp, top = 5.dp, bottom = 5.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text(tab.title.take(17), style = MaterialTheme.typography.labelMedium, maxLines = 1)
                        IconButton(onClick = { closeTab(tab.id) }, modifier = Modifier.size(22.dp)) {
                            Icon(Icons.Default.Close, contentDescription = "Close tab", modifier = Modifier.size(14.dp))
                        }
                    }
                }
            }
            IconButton(onClick = { openTab() }, modifier = Modifier.size(34.dp)) {
                Icon(Icons.Default.Add, contentDescription = "New tab")
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 5.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            IconButton(onClick = { if (webViewRef?.canGoBack() == true) webViewRef?.goBack() }, modifier = Modifier.size(36.dp)) {
                Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
            }
            IconButton(onClick = { if (webViewRef?.canGoForward() == true) webViewRef?.goForward() }, modifier = Modifier.size(36.dp)) {
                Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = "Forward")
            }
            IconButton(onClick = { webViewRef?.reload() }, modifier = Modifier.size(36.dp)) {
                Icon(Icons.Default.Refresh, contentDescription = "Reload")
            }
            OutlinedTextField(
                value = address,
                onValueChange = { address = it },
                singleLine = true,
                textStyle = MaterialTheme.typography.bodySmall,
                placeholder = { Text("Search or enter address") },
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Go),
                keyboardActions = KeyboardActions(onGo = { navigate(address) }),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.weight(1f).height(50.dp)
            )
            IconButton(onClick = { navigate(address) }, modifier = Modifier.size(36.dp)) {
                Icon(Icons.Default.Search, contentDescription = "Go")
            }
            IconButton(onClick = { menuExpanded = true }, modifier = Modifier.size(36.dp)) {
                Icon(Icons.Default.MoreVert, contentDescription = "Browser menu")
            }
            DropdownMenu(expanded = menuExpanded, onDismissRequest = { menuExpanded = false }) {
                DropdownMenuItem(text = { Text("New tab") }, onClick = { openTab(); menuExpanded = false })
                DropdownMenuItem(text = { Text("Add bookmark") }, onClick = {
                    if (currentTab.url !in bookmarks) bookmarks.add(0, currentTab.url)
                    prefs.edit().putStringSet("bookmarks", bookmarks.toSet()).apply()
                    menuExpanded = false
                })
                DropdownMenuItem(text = { Text("Bookmarks (" + bookmarks.size + ")") }, onClick = {
                    showBookmarks = true
                    menuExpanded = false
                })
                DropdownMenuItem(text = { Text("History (" + history.size + ")") }, onClick = {
                    showHistory = true
                    menuExpanded = false
                })
                DropdownMenuItem(text = { Text(if (desktopMode) "Use mobile site" else "Request desktop site") }, onClick = {
                    desktopMode = !desktopMode
                    webViewRef?.settings?.userAgentString = if (desktopMode) {
                        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    } else WebSettings.getDefaultUserAgent(context)
                    webViewRef?.reload()
                    menuExpanded = false
                })
                DropdownMenuItem(text = { Text("Close current tab") }, onClick = {
                    closeTab(selectedTabId)
                    menuExpanded = false
                })
            }
        }

        if (pageProgress in 1..99) {
            LinearProgressIndicator(progress = { pageProgress / 100f }, modifier = Modifier.fillMaxWidth())
        }

        key(currentTab.id) {
            AndroidView(
                modifier = Modifier.fillMaxSize(),
                factory = { viewContext ->
                    WebView(viewContext).apply {
                        layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
                        CookieManager.getInstance().setAcceptCookie(true)
                        CookieManager.getInstance().setAcceptThirdPartyCookies(this, true)
                        settings.apply {
                            javaScriptEnabled = true
                            domStorageEnabled = true
                            databaseEnabled = true
                            javaScriptCanOpenWindowsAutomatically = true
                            setSupportMultipleWindows(false)
                            useWideViewPort = true
                            loadWithOverviewMode = true
                            builtInZoomControls = true
                            displayZoomControls = false
                            setSupportZoom(true)
                            mediaPlaybackRequiresUserGesture = true
                            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
                        }
                        webChromeClient = object : WebChromeClient() {
                            override fun onProgressChanged(view: WebView?, newProgress: Int) {
                                pageProgress = newProgress
                            }
                            override fun onReceivedTitle(view: WebView?, title: String?) {
                                if (!title.isNullOrBlank()) {
                                    val index = tabs.indexOfFirst { it.id == currentTab.id }
                                    if (index >= 0) tabs[index] = tabs[index].copy(title = title)
                                }
                            }
                            override fun onShowFileChooser(
                                webView: WebView?,
                                callback: ValueCallback<Array<Uri>>?,
                                params: FileChooserParams?
                            ): Boolean {
                                fileChooserCallback?.onReceiveValue(null)
                                fileChooserCallback = callback
                                filePicker.launch(arrayOf("*/*"))
                                return true
                            }
                        }
                        webViewClient = object : WebViewClient() {
                            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                                val scheme = request?.url?.scheme?.lowercase() ?: return false
                                return scheme != "http" && scheme != "https" && scheme != "about" && scheme != "blob"
                            }
                            override fun onPageFinished(view: WebView?, url: String?) {
                                super.onPageFinished(view, url)
                                if (!url.isNullOrBlank()) {
                                    address = url
                                    val index = tabs.indexOfFirst { it.id == currentTab.id }
                                    if (index >= 0) {
                                        tabs[index] = tabs[index].copy(
                                            url = url,
                                            title = view?.title?.takeIf { it.isNotBlank() }
                                                ?: url.substringAfter("://").substringBefore("/")
                                        )
                                    }
                                    saveHistory(url)
                                }
                            }
                        }
                        setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
                            sendDownload(url, userAgent, contentDisposition, mimeType, this.url)
                        }
                        webViewRef = this
                        loadUrl(currentTab.url)
                    }
                },
                update = { view ->
                    if (view.url != currentTab.url && currentTab.url.startsWith("http")) view.loadUrl(currentTab.url)
                    webViewRef = view
                }
            )
        }
    }

    if (showHistory) {
        AlertDialog(
            onDismissRequest = { showHistory = false },
            title = { Text("Browser history") },
            text = {
                Column {
                    history.take(20).forEach { item ->
                        TextButton(onClick = {
                            address = item
                            webViewRef?.loadUrl(item)
                            showHistory = false
                        }) { Text(item.take(55), maxLines = 1) }
                    }
                    if (history.isEmpty()) Text("No history yet")
                }
            },
            confirmButton = { TextButton(onClick = { showHistory = false }) { Text("Close") } }
        )
    }
    if (showBookmarks) {
        AlertDialog(
            onDismissRequest = { showBookmarks = false },
            title = { Text("Bookmarks") },
            text = {
                Column {
                    bookmarks.forEach { item ->
                        TextButton(onClick = {
                            address = item
                            webViewRef?.loadUrl(item)
                            showBookmarks = false
                        }) { Text(item.take(55), maxLines = 1) }
                    }
                    if (bookmarks.isEmpty()) Text("No bookmarks yet")
                }
            },
            confirmButton = { TextButton(onClick = { showBookmarks = false }) { Text("Close") } }
        )
    }
}
'''
browser_path = Path("android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/BrowserScreen.kt")
browser_path.parent.mkdir(parents=True, exist_ok=True)
browser_path.write_text(browser_screen, encoding="utf-8")
print("Created BrowserScreen.kt.")

app = "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt"
patch_file(
    app,
    [
        (
            "import com.hyperstream.downloadmanager.ui.screens.GrabberScreen",
            "import com.hyperstream.downloadmanager.ui.screens.GrabberScreen\nimport com.hyperstream.downloadmanager.ui.screens.BrowserScreen",
            1,
            "import dedicated browser screen",
        ),
        (
            'text = "128-Thread Download Manager"',
            'text = "256-Worker Download Manager"',
            1,
            "update engine label",
        ),
        (
            '''                            NavigationBarItem(
                                selected = selectedTab == 5,
                                onClick = { selectedTab = 5 },
                                colors = itemColors,
                                icon = { Icon(Icons.Default.Settings, contentDescription = null) },
                                label = { Text("Settings", maxLines = 1, fontSize = 10.sp) }
                            )''',
            '''                            NavigationBarItem(
                                selected = selectedTab == 5,
                                onClick = { selectedTab = 5 },
                                colors = itemColors,
                                icon = { Icon(Icons.Default.Settings, contentDescription = null) },
                                label = { Text("Settings", maxLines = 1, fontSize = 10.sp) }
                            )
                            NavigationBarItem(
                                selected = selectedTab == 6,
                                onClick = { selectedTab = 6 },
                                colors = itemColors,
                                icon = { Icon(Icons.Default.Language, contentDescription = null) },
                                label = { Text("Browser", maxLines = 1, fontSize = 10.sp) }
                            )''',
            1,
            "add Browser bottom navigation tab",
        ),
        (
            "onOpenCredits = { selectedTab = 6 }",
            "onOpenCredits = { selectedTab = 7 }",
            1,
            "move Credits behind Browser tab",
        ),
        (
            "                    6 -> CreditsScreen()",
            '''                    6 -> BrowserScreen(
                        onDownloadRequest = { request ->
                            repository.setPendingExternalDownload(request)
                        }
                    )
                    7 -> CreditsScreen()''',
            1,
            "route Browser tab downloads into native download sheet",
        ),
    ],
)
print("Connected Browser tab to navigation and native download sheet.")


# Fix Browser navigation: do not let AndroidView.update restore the previous
# tab URL (usually Google) while a newly requested page is loading.
patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/BrowserScreen.kt",
    [
        (
            """        address = target
        webViewRef?.loadUrl(target)
    }""",
            """        address = target
        val tabIndex = tabs.indexOfFirst { it.id == selectedTabId }
        if (tabIndex >= 0) {
            tabs[tabIndex] = tabs[tabIndex].copy(
                url = target,
                title = target.substringAfter("://").substringBefore("/")
            )
        }
        webViewRef?.loadUrl(target)
    }""",
            1,
            "update active tab URL before starting navigation",
        ),
        (
            """                update = { view ->
                    if (view.url != currentTab.url && currentTab.url.startsWith("http")) view.loadUrl(currentTab.url)
                    webViewRef = view
                }""",
            """                update = { view ->
                    // Navigation is owned by navigate()/WebViewClient. Re-loading
                    // currentTab.url here races the first load and sends every page
                    // back to the previously stored URL.
                    webViewRef = view
                }""",
            1,
            "remove stale URL reload from AndroidView update",
        ),
    ],
)
print("Browser navigation race fixed: requested URLs are stored per tab and are no longer overwritten by AndroidView recomposition.")


# Browser fullscreen layout + native Android Back handling.
patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/BrowserScreen.kt",
    [
        (
            "import androidx.activity.compose.rememberLauncherForActivityResult",
            "import androidx.activity.compose.BackHandler\nimport androidx.activity.compose.rememberLauncherForActivityResult",
            1,
            "import Android back handler",
        ),
        (
            """fun BrowserScreen(
    onDownloadRequest: (ExternalDownloadRequest) -> Unit,
    modifier: Modifier = Modifier
) {""",
            """fun BrowserScreen(
    onDownloadRequest: (ExternalDownloadRequest) -> Unit,
    onExitBrowser: () -> Unit,
    modifier: Modifier = Modifier
) {""",
            1,
            "add browser exit callback",
        ),
        (
            """    Column(modifier = modifier.fillMaxSize()) {""",
            """    BackHandler(enabled = true) {
        val activeWebView = webViewRef
        when {
            activeWebView?.canGoBack() == true -> activeWebView.goBack()
            tabs.size > 1 -> closeTab(selectedTabId)
            else -> onExitBrowser()
        }
    }

    Column(modifier = modifier.fillMaxSize()) {""",
            1,
            "route phone back button through browser history",
        ),
    ],
)
print("Android Back now navigates WebView history, then closes extra tabs, then exits Browser.")

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt",
    [
        (
            """            topBar = {
                TopAppBar(""",
            """            topBar = {
                if (selectedTab != 6) {
                TopAppBar(""",
            1,
            "hide app top bar in Browser",
        ),
        (
            """                )
            },
            bottomBar = {
                // PDM-style Floating Pill Bottom Navigation Bar""",
            """                )
                }
            },
            bottomBar = {
                if (selectedTab != 6) {
                // PDM-style Floating Pill Bottom Navigation Bar""",
            1,
            "close top bar conditional and hide bottom navigation in Browser",
        ),
        (
            """                }
            }
        ) { innerPadding ->""",
            """                }
                }
            }
        ) { innerPadding ->""",
            1,
            "close bottom navigation fullscreen conditional",
        ),
        (
            """                    6 -> BrowserScreen(
                        onDownloadRequest = { request ->
                            repository.setPendingExternalDownload(request)
                        }
                    )""",
            """                    6 -> BrowserScreen(
                        onDownloadRequest = { request ->
                            repository.setPendingExternalDownload(request)
                        },
                        onExitBrowser = { selectedTab = 0 }
                    )""",
            1,
            "return to Downloads when Android Back exits Browser root",
        ),
    ],
)
print("Browser now occupies the full app content area without the app header or bottom tab bar.")


# Expose actual engine connection telemetry to Android instead of presenting
# planner segments as live network workers.
patch_file(
    "upstream/crates/android-ffi/src/models.rs",
    [
        (
            """#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct DownloadItemDto {""",
            """#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct WorkerDto {
    pub id: u32,
    pub downloaded_bytes: u64,
    pub status: String,
    pub active: bool,
    pub speed_bps: u64,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct DownloadItemDto {""",
            1,
            "add actual worker telemetry DTO",
        ),
        (
            """    pub segments: Vec<SegmentDto>,
    #[serde(default)]
    pub user_agent: Option<String>,""",
            """    pub segments: Vec<SegmentDto>,
    #[serde(default)]
    pub workers: Vec<WorkerDto>,
    #[serde(default)]
    pub user_agent: Option<String>,""",
            1,
            "add backward-compatible worker list to download DTO",
        ),
    ],
)

patch_file(
    "upstream/crates/android-ffi/src/controller.rs",
    [
        (
            """    AppSnapshotDto, DebridAccountDto, DownloadItemDto, QueueDto, RssFeedRuleDto, SegmentDto,
    SettingsDto, TorrentItemDto,""",
            """    AppSnapshotDto, DebridAccountDto, DownloadItemDto, QueueDto, RssFeedRuleDto, SegmentDto,
    SettingsDto, TorrentItemDto, WorkerDto,""",
            1,
            "import worker DTO",
        ),
        (
            """                    error_message: None,
                    segments,
                    user_agent,""",
            """                    error_message: None,
                    segments,
                    workers: Vec::new(),
                    user_agent,""",
            1,
            "initialize worker telemetry for new downloads",
        ),
        (
            """                        let receiving_count = snap
                            .connections
                            .iter()""",
            """                        d.workers = snap
                            .connections
                            .iter()
                            .map(|worker| {
                                let (status, active) = match &worker.status {
                                    mdm_engine::download::ConnStatus::Connecting => ("Connecting", true),
                                    mdm_engine::download::ConnStatus::Receiving => ("Receiving", true),
                                    mdm_engine::download::ConnStatus::Retrying(_) => ("Retrying", false),
                                    mdm_engine::download::ConnStatus::Finished => ("Finished", false),
                                    mdm_engine::download::ConnStatus::Failed(_) => ("Failed", false),
                                    mdm_engine::download::ConnStatus::Retired { .. } => ("Retired", false),
                                };
                                WorkerDto {
                                    id: worker.id,
                                    downloaded_bytes: worker.downloaded,
                                    status: status.to_string(),
                                    active,
                                    speed_bps: worker.speed,
                                }
                            })
                            .collect();
                        let receiving_count = snap
                            .connections
                            .iter()""",
            1,
            "capture real connection IDs statuses byte counts and speeds",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmModels.kt",
    [
        (
            """@Serializable
data class DownloadItemUi(""",
            """@Serializable
data class WorkerUi(
    val id: Int = 0,
    @SerialName("downloaded_bytes") val downloadedBytes: Long = 0L,
    val status: String = "Connecting",
    val active: Boolean = false,
    @SerialName("speed_bps") val speedBps: Long = 0L
)

@Serializable
data class DownloadItemUi(""",
            1,
            "add Kotlin live worker model",
        ),
        (
            """    val segments: List<SegmentUi> = emptyList()
) {""",
            """    val segments: List<SegmentUi> = emptyList(),
    val workers: List<WorkerUi> = emptyList()
) {""",
            1,
            "decode worker telemetry in Android state",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/ProgressInspectorSheet.kt",
    [
        (
            "import androidx.compose.foundation.BorderStroke",
            "import androidx.compose.foundation.BorderStroke\nimport androidx.compose.foundation.Canvas",
            1,
            "import connection map Canvas",
        ),
        (
            "import androidx.compose.ui.geometry.Offset",
            "import androidx.compose.ui.geometry.Offset\nimport androidx.compose.ui.geometry.Size",
            1,
            "import connection map drawing size",
        ),
        (
            """                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        val displaySegs = item.segments.take(16)
                        if (displaySegs.isEmpty()) {
                            val blocks = item.maxConnections.coerceIn(4, 16)
                            for (i in 0 until blocks) {
                                Box(
                                    modifier = Modifier
                                        .weight(1f)
                                        .height(22.dp)
                                        .clip(RoundedCornerShape(6.dp))
                                        .background(
                                            if (item.status == "Completed") MaterialTheme.colorScheme.primary
                                            else MaterialTheme.colorScheme.outlineVariant
                                        )
                                )
                            }
                        } else {
                            displaySegs.forEach { seg ->
                                val segDone = seg.end > 0 && seg.pos >= seg.end
                                Box(
                                    modifier = Modifier
                                        .weight(1f)
                                        .height(22.dp)
                                        .clip(RoundedCornerShape(6.dp))
                                        .background(
                                            when {
                                                segDone -> MaterialTheme.colorScheme.primary
                                                seg.active -> Color(0xFF38BDF8)
                                                else -> MaterialTheme.colorScheme.outlineVariant
                                            }
                                        )
                                )
                            }
                        }
                    }""",
            """                    val workerMap = item.workers.associateBy { it.id }
                    val mapCells = maxOf(item.maxConnections, item.segments.size, item.workers.size)
                        .coerceIn(1, 256)
                    Canvas(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(22.dp)
                            .clip(RoundedCornerShape(6.dp))
                    ) {
                        val cellWidth = size.width / mapCells.toFloat()
                        val gap = if (mapCells > 64) 0.8f else 1.5f
                        for (index in 0 until mapCells) {
                            val worker = workerMap[index]
                            val segment = item.segments.getOrNull(index)
                            val color = when {
                                worker?.active == true -> Color(0xFF38BDF8)
                                worker?.status == "Finished" -> MaterialTheme.colorScheme.primary
                                worker != null -> MaterialTheme.colorScheme.outlineVariant
                                segment != null && segment.end > 0 && segment.pos >= segment.end ->
                                    MaterialTheme.colorScheme.primary
                                segment?.active == true -> Color(0xFF38BDF8)
                                item.status == "Completed" -> MaterialTheme.colorScheme.primary
                                else -> MaterialTheme.colorScheme.outlineVariant
                            }
                            drawRect(
                                color = color,
                                topLeft = Offset(index * cellWidth, 0f),
                                size = Size((cellWidth - gap).coerceAtLeast(0.5f), size.height)
                            )
                        }
                    }""",
            1,
            "render every worker in the connection map",
        ),
        (
            """            // Per-Connection Workers (up to 32 shown)
            Text(
                text = "Worker Connections (${item.activeConnections} Active / ${item.maxConnections} Max)",
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold
            )

            LazyColumn(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 160.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                items(item.segments.take(32), key = { it.index }) { seg ->
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        val rangeText = if (seg.end > 0) {
                            "Conn #${seg.index + 1} [${formatBytes(seg.pos)} → ${formatBytes(seg.end)}]"
                        } else {
                            "Conn #${seg.index + 1} [Awaiting range probe]"
                        }
                        Text(
                            text = rangeText,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        val statusText = when {
                            seg.active -> formatSpeed(seg.speedBps)
                            seg.end > 0 && seg.pos >= seg.end -> "Finished"
                            item.status == "Downloading" -> "Connecting..."
                            else -> item.status
                        }
                        Text(
                            text = statusText,
                            style = MaterialTheme.typography.bodySmall,
                            color = if (seg.active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline,
                            fontWeight = if (seg.active) FontWeight.Bold else FontWeight.Normal
                        )
                    }
                }
            }""",
            """            // Live engine workers. This list is scrollable and is not capped at 32.
            Text(
                text = "Worker Connections (${item.activeConnections} Active / ${item.maxConnections} Max)",
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold
            )

            val orderedWorkers = item.workers.sortedBy { it.id }
            LazyColumn(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 300.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                if (orderedWorkers.isEmpty()) {
                    item {
                        Text(
                            text = "Waiting for live worker telemetry…",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                } else {
                    items(orderedWorkers, key = { "worker-" + it.id }) { worker ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = "Conn #" + (worker.id + 1) + " · " + worker.status,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = if (worker.active) MaterialTheme.colorScheme.onSurface
                                        else MaterialTheme.colorScheme.onSurfaceVariant,
                                    fontWeight = if (worker.active) FontWeight.SemiBold else FontWeight.Normal
                                )
                                Text(
                                    text = "Received " + formatBytes(worker.downloadedBytes),
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.outline
                                )
                            }
                            Text(
                                text = formatSpeed(worker.speedBps),
                                style = MaterialTheme.typography.bodySmall,
                                color = if (worker.active) MaterialTheme.colorScheme.primary
                                    else MaterialTheme.colorScheme.outline,
                                fontWeight = if (worker.active) FontWeight.Bold else FontWeight.Normal
                            )
                        }
                    }
                }
            }""",
            1,
            "show every actual engine worker with its state bytes and speed",
        ),
    ],
)
print("Added full 256-cell connection map and uncapped scrollable live worker list backed by engine connection telemetry.")


# MaterialTheme is @Composable; resolve its colors before entering Canvas draw scope.
patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/ProgressInspectorSheet.kt",
    [
        (
            """                    val workerMap = item.workers.associateBy { it.id }
                    val mapCells = maxOf(item.maxConnections, item.segments.size, item.workers.size)
                        .coerceIn(1, 256)
                    Canvas(""",
            """                    val workerMap = item.workers.associateBy { it.id }
                    val mapCells = maxOf(item.maxConnections, item.segments.size, item.workers.size)
                        .coerceIn(1, 256)
                    val workerActiveColor = Color(0xFF38BDF8)
                    val workerFinishedColor = MaterialTheme.colorScheme.primary
                    val workerIdleColor = MaterialTheme.colorScheme.outlineVariant
                    val downloadCompleted = item.status == "Completed"
                    Canvas(""",
            1,
            "resolve Compose colors before Canvas drawing",
        ),
        (
            """                                worker?.active == true -> Color(0xFF38BDF8)
                                worker?.status == "Finished" -> MaterialTheme.colorScheme.primary
                                worker != null -> MaterialTheme.colorScheme.outlineVariant
                                segment != null && segment.end > 0 && segment.pos >= segment.end ->
                                    MaterialTheme.colorScheme.primary
                                segment?.active == true -> Color(0xFF38BDF8)
                                item.status == "Completed" -> MaterialTheme.colorScheme.primary
                                else -> MaterialTheme.colorScheme.outlineVariant""",
            """                                worker?.active == true -> workerActiveColor
                                worker?.status == "Finished" -> workerFinishedColor
                                worker != null -> workerIdleColor
                                segment != null && segment.end > 0 && segment.pos >= segment.end ->
                                    workerFinishedColor
                                segment?.active == true -> workerActiveColor
                                downloadCompleted -> workerFinishedColor
                                else -> workerIdleColor""",
            1,
            "remove composable theme calls from Canvas draw lambda",
        ),
    ],
)
print("Fixed Canvas compile error by resolving all MaterialTheme colors in the composable scope.");


# Harden the dedicated Browser tab for Buzzheavier's same-window HTMX download flow.
# Do not let known pop-up/ad redirects replace the Buzzheavier file page; resolve
# the site's own /download HX-Redirect in the same WebView session and hand the
# signed HTTPS URL to the native downloader with browser headers.
patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/BrowserScreen.kt",
    [
        (
            """private const val BROWSER_HOME = "https://www.google.com" """.rstrip(),
            """private const val BROWSER_HOME = "https://www.google.com"

private const val BUZZHEAVIER_DOWNLOAD_INTERCEPTOR = \"\"\"
(function() {
    if (!/(^|\\\\.)(buzzheavier\\\\.com|bzzhr\\\\.to)$/i.test(location.hostname)) return;
    if (window.__hsBuzzheavierClickHookInstalled) return;
    window.__hsBuzzheavierClickHookInstalled = true;

    document.addEventListener('click', function(event) {
        const target = event.target instanceof Element
            ? event.target.closest('a[hx-get*="/download"],button[hx-get*="/download"],[data-hx-get*="/download"]')
            : null;
        if (!target) return;

        const rawEndpoint = target.getAttribute('hx-get') || target.getAttribute('data-hx-get');
        if (!rawEndpoint) return;
        const endpoint = new URL(rawEndpoint, location.href);
        if (endpoint.origin !== location.origin) return;

        event.preventDefault();
        event.stopImmediatePropagation();
        window.HyperStreamBridge?.status('Resolving Buzzheavier download…');

        fetch(endpoint.href, {
            method: 'GET',
            credentials: 'same-origin',
            redirect: 'manual',
            headers: {
                'HX-Request': 'true',
                'HX-Current-URL': location.href
            }
        }).then(function(response) {
            const redirect = response.headers.get('HX-Redirect') ||
                response.headers.get('hx-redirect') ||
                response.headers.get('Location') ||
                response.headers.get('location');

            if (redirect) {
                const directUrl = new URL(redirect, endpoint.href);
                if (directUrl.protocol !== 'https:') {
                    window.HyperStreamBridge?.status('Blocked an unsafe non-HTTPS download redirect.');
                    return;
                }
                window.HyperStreamBridge?.startDownload(directUrl.href, location.href);
                return;
            }

            if (response.status === 403 || response.headers.get('cf-mitigated') === 'challenge') {
                window.HyperStreamBridge?.status('Buzzheavier verification is required. Complete it on the file page, then tap Download File again.');
                return;
            }

            window.HyperStreamBridge?.status('Buzzheavier did not return a direct file redirect (HTTP ' + response.status + '). Refresh the file page and retry.');
        }).catch(function(error) {
            window.HyperStreamBridge?.status('Buzzheavier request failed: ' + String(error));
        });
    }, true);
})();
\"\"\"
""",
            1,
            "install same-session Buzzheavier HX-Redirect click interceptor",
        ),
        (
            """                            javaScriptCanOpenWindowsAutomatically = true
                            setSupportMultipleWindows(false)""",
            """                            javaScriptCanOpenWindowsAutomatically = false
                            setSupportMultipleWindows(true)""",
            1,
            "disable automatic popups and route new-window requests to popup policy",
        ),
        (
            """                        webChromeClient = object : WebChromeClient() {
                            override fun onProgressChanged(view: WebView?, newProgress: Int) {""",
            """                        val browserWebView = this
                        browserWebView.addJavascriptInterface(object {
                            @android.webkit.JavascriptInterface
                            fun startDownload(url: String, referer: String?) {
                                val parsedUrl = Uri.parse(url)
                                if (!parsedUrl.scheme.equals("https", ignoreCase = true)) {
                                    browserWebView.post {
                                        android.widget.Toast.makeText(
                                            context,
                                            "Blocked an unsafe download URL.",
                                            android.widget.Toast.LENGTH_LONG
                                        ).show()
                                    }
                                    return
                                }
                                browserWebView.post {
                                    sendDownload(
                                        url,
                                        browserWebView.settings.userAgentString,
                                        null,
                                        null,
                                        referer
                                    )
                                }
                            }

                            @android.webkit.JavascriptInterface
                            fun status(message: String) {
                                browserWebView.post {
                                    android.widget.Toast.makeText(
                                        context,
                                        message,
                                        android.widget.Toast.LENGTH_LONG
                                    ).show()
                                }
                            }
                        }, "HyperStreamBridge")

                        webChromeClient = object : WebChromeClient() {
                            override fun onCreateWindow(
                                view: WebView?,
                                isDialog: Boolean,
                                isUserGesture: Boolean,
                                resultMsg: android.os.Message?
                            ): Boolean {
                                android.widget.Toast.makeText(
                                    context,
                                    "Popup blocked. The Browser keeps the current download page open.",
                                    android.widget.Toast.LENGTH_SHORT
                                ).show()
                                return false
                            }

                            override fun onProgressChanged(view: WebView?, newProgress: Int) {""",
            1,
            "add same-session download bridge and block popup windows",
        ),
        (
            """                            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                                val scheme = request?.url?.scheme?.lowercase() ?: return false
                                return scheme != "http" && scheme != "https" && scheme != "about" && scheme != "blob"
                            }""",
            """                            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                                val targetUri = request?.url ?: return false
                                val targetHost = targetUri.host?.lowercase().orEmpty()
                                val blockedAdHost = targetHost == "geeksquad-subscription.vercel.app" ||
                                    targetHost == "flashlinkzone.click" ||
                                    targetHost.endsWith(".flashlinkzone.click")
                                if (blockedAdHost) {
                                    android.widget.Toast.makeText(
                                        context,
                                        "Blocked a misleading ad redirect. The Buzzheavier page remains open.",
                                        android.widget.Toast.LENGTH_LONG
                                    ).show()
                                    return true
                                }
                                val scheme = targetUri.scheme?.lowercase() ?: return false
                                return scheme != "http" && scheme != "https" && scheme != "about" && scheme != "blob"
                            }""",
            1,
            "block known fake download advertising redirect domains",
        ),
        (
            """                            override fun onPageFinished(view: WebView?, url: String?) {
                                super.onPageFinished(view, url)
                                if (!url.isNullOrBlank()) {""",
            """                            override fun onPageFinished(view: WebView?, url: String?) {
                                super.onPageFinished(view, url)
                                view?.evaluateJavascript(BUZZHEAVIER_DOWNLOAD_INTERCEPTOR, null)
                                if (!url.isNullOrBlank()) {""",
            1,
            "install Buzzheavier click resolver after each page load",
        ),
    ],
)
print("Browser now blocks the identified ad redirect/popup and resolves Buzzheavier's same-origin HTMX download header into the native download flow.")


# Use suffix comparisons rather than a JS escaped regex inside Kotlin raw strings.
patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/BrowserScreen.kt",
    [
        (
            """    if (!/(^|\\\\.)(buzzheavier\\\\.com|bzzhr\\\\.to)$/i.test(location.hostname)) return;""",
            """    const bhHost = location.hostname.toLowerCase();
    if (!(bhHost === 'buzzheavier.com' || bhHost.endsWith('.buzzheavier.com') ||
          bhHost === 'bzzhr.to' || bhHost.endsWith('.bzzhr.to'))) return;""",
            1,
            "match supported Buzzheavier domains without regex escape ambiguity",
        ),
    ],
)


# Move Browser shortcut to the top-right globe action; keep Grabber in bottom nav.
patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt",
    [
        (
            """                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = MaterialTheme.colorScheme.surface,
                                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                modifier = Modifier
                                    .size(36.dp)
                                    .clickable { selectedTab = 1 }
                            ) {
                                Box(contentAlignment = Alignment.Center) {
                                    Icon(
                                        Icons.Default.Language,
                                        contentDescription = "Media Grabber",
                                        tint = MaterialTheme.colorScheme.onSurface,
                                        modifier = Modifier.size(18.dp)
                                    )
                                }
                            }""",
            """                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = if (selectedTab == 6) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface,
                                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                modifier = Modifier
                                    .size(36.dp)
                                    .clickable { selectedTab = 6 }
                            ) {
                                Box(contentAlignment = Alignment.Center) {
                                    Icon(
                                        Icons.Default.Language,
                                        contentDescription = "Browser",
                                        tint = if (selectedTab == 6) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
                                        modifier = Modifier.size(18.dp)
                                    )
                                }
                            }""",
            1,
            "make top-right globe open dedicated Browser tab",
        ),
        (
            """                            NavigationBarItem(
                                selected = selectedTab == 5,
                                onClick = { selectedTab = 5 },
                                colors = itemColors,
                                icon = { Icon(Icons.Default.Settings, contentDescription = null) },
                                label = { Text("Settings", maxLines = 1, fontSize = 10.sp) }
                            )
                            NavigationBarItem(
                                selected = selectedTab == 6,
                                onClick = { selectedTab = 6 },
                                colors = itemColors,
                                icon = { Icon(Icons.Default.Language, contentDescription = null) },
                                label = { Text("Browser", maxLines = 1, fontSize = 10.sp) }
                            )""",
            """                            NavigationBarItem(
                                selected = selectedTab == 5,
                                onClick = { selectedTab = 5 },
                                colors = itemColors,
                                icon = { Icon(Icons.Default.Settings, contentDescription = null) },
                                label = { Text("Settings", maxLines = 1, fontSize = 10.sp) }
                            )""",
            1,
            "remove duplicate Browser item from bottom navigation",
        ),
    ],
)
print("Top-right globe now opens fullscreen Browser; bottom navigation retains Downloads, Grabber, Notify, Torrents, Schedule and Settings only.")


# Make 256 a selectable ceiling, not a forced connection count.
# The requested count is carried by Options.max_connections and remains subject
# to protocol safety, file-size planning, and learned per-host concurrency caps.
patch_file(
    "upstream/crates/engine/src/download.rs",
    [
        (
            """        Options {
            max_connections: MAX_CONNECTIONS_UNLOCKED,
            min_split: 1,""",
            """        Options {
            max_connections: 8,
            min_split: 12 * 1024,""",
            1,
            "restore sane engine library defaults",
        ),
        (
            """    pub fn connections(&self) -> u32 {
        MAX_CONNECTIONS_UNLOCKED
    }""",
            """    pub fn connections(&self) -> u32 {
        self.max_connections.clamp(1, MAX_CONNECTIONS_UNLOCKED)
    }""",
            1,
            "honor the selected per-download connection count",
        ),
        (
            "Planner::new(size, 1)",
            "Planner::new(size, opts.min_split)",
            2,
            "respect configured minimum split size",
        ),
        (
            "Planner::resume(saved.size, 1, &saved.segments)",
            "Planner::resume(saved.size, opts.min_split, &saved.segments)",
            1,
            "respect configured split size when resuming",
        ),
        (
            """    // Fixed128: ignore learned host caps and the small-file worker heuristic.
    // Range support and the planner still determine whether parallel transfers are valid.
    let max = MAX_CONNECTIONS_UNLOCKED;""",
            """    // Treat the user's selection as the requested cap, then retain the engine's
    // learned host limit and small-file heuristic to avoid wasteful or rejected requests.
    let host = ctx.target().url.host_str().unwrap_or("").to_owned();
    let learned = ctx.opts.host_limits.as_ref().and_then(|h| h.cap(&host));
    let wanted = ctx.opts.connections();
    if let Some(cap) = learned.filter(|c| *c < wanted) {
        ctx.shared
            .event(format!("{host} allows {cap} connection(s) (learned)"));
    }
    let max = learned.map_or(wanted, |c| c.min(wanted));
    let size = ctx.shared.with_planner(|p| p.size());
    let by_size = u32::try_from(size.div_ceil(INITIAL_PIECE)).unwrap_or(u32::MAX);
    let max = max.min(by_size.max(1)).max(1);""",
            1,
            "use selected worker ceiling while retaining host and file-size safety",
        ),
        (
            """        assert_eq!(with(0).connections(), MAX_CONNECTIONS_UNLOCKED);
        assert_eq!(with(8).connections(), MAX_CONNECTIONS_UNLOCKED);
        assert_eq!(with(32).connections(), MAX_CONNECTIONS_UNLOCKED);
        assert_eq!(with(5000).connections(), MAX_CONNECTIONS_UNLOCKED);""",
            """        assert_eq!(with(0).connections(), 1);
        assert_eq!(with(1).connections(), 1);
        assert_eq!(with(8).connections(), 8);
        assert_eq!(with(32).connections(), 32);
        assert_eq!(with(128).connections(), 128);
        assert_eq!(with(256).connections(), 256);
        assert_eq!(with(5000).connections(), MAX_CONNECTIONS_UNLOCKED);""",
            1,
            "test selected connection counts through 256",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmModels.kt",
    [
        (
            '@SerialName("max_connections") val maxConnections: Int = 256,',
            '@SerialName("max_connections") val maxConnections: Int = 32,',
            2,
            "use 32 as the non-forced new-install default",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmRepository.kt",
    [
        (
            """            _uiState.value = parsed.copy(settings = effectiveSettings.copy(maxConnections = 256))""",
            """            _uiState.value = parsed.copy(
                settings = effectiveSettings.copy(
                    maxConnections = effectiveSettings.maxConnections.coerceIn(1, 256)
                )
            )""",
            1,
            "preserve persisted selectable concurrency on refresh",
        ),
        (
            """                it.copy(maxConnections = 256)""",
            """                it.copy(maxConnections = it.maxConnections.coerceIn(1, 256))""",
            1,
            "save the user's selected global concurrency",
        ),
        (
            """        connections: Int = 128,""",
            """        connections: Int = 32,""",
            1,
            "use sensible default for direct repository calls",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    [
        (
            'text = "Engine Concurrency (Unlocked 1..256 Threads)"',
            'text = "Engine Concurrency (1..256 Connections)"',
            1,
            "update concurrency setting heading",
        ),
        (
            """                    Text("Connections per Download: 256 (forced)")
                    Slider(
                        value = 256f,
                        onValueChange = {},
                        valueRange = 1f..256f,
                        enabled = false
                    )""",
            """                    Text("Default Connections per Download: ${s.maxConnections} / 256")
                    Slider(
                        value = s.maxConnections.toFloat(),
                        onValueChange = { v ->
                            onUpdateSettings {
                                it.copy(maxConnections = v.toInt().coerceIn(1, 256))
                            }
                        },
                        valueRange = 1f..256f,
                        steps = 254
                    )""",
            1,
            "enable user-selectable global range 1 to 256",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/NewDownloadSheet.kt",
    [
        (
            "import androidx.compose.material3.Surface",
            "import androidx.compose.material3.Surface\nimport androidx.compose.material3.Slider",
            1,
            "import per-download connection slider",
        ),
        (
            "import java.net.URLDecoder",
            "import java.net.URLDecoder\nimport kotlin.math.roundToInt",
            1,
            "import integer slider conversion",
        ),
        (
            """    val connectionChoices = listOf(256)
    var selectedConnections by remember {
        mutableIntStateOf(connectionChoices.minByOrNull { kotlin.math.abs(it - defaultConnections) } ?: 128)
    }""",
            """    var selectedConnections by remember {
        mutableIntStateOf(defaultConnections.coerceIn(1, 256))
    }""",
            1,
            "initialize per-download choice from the saved default",
        ),
        (
            """                    text = "Connections (fixed at 256)",""",
            """                    text = "Connections: ${selectedConnections} / 256",""",
            1,
            "show selected per-download connection count",
        ),
        (
            """                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(4.dp),
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        connectionChoices.forEach { count ->
                            val selected = selectedConnections == count
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                color = if (selected) MaterialTheme.colorScheme.primary else Color.Transparent,
                                modifier = Modifier
                                    .weight(1f)
                                    .clickable { selectedConnections = count }
                            ) {
                                Box(
                                    modifier = Modifier.padding(vertical = 10.dp),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Text(
                                        text = count.toString(),
                                        color = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 14.sp
                                    )
                                }
                            }
                        }
                    }""",
            """                    Slider(
                        value = selectedConnections.toFloat(),
                        onValueChange = { value ->
                            selectedConnections = value.roundToInt().coerceIn(1, 256)
                        },
                        valueRange = 1f..256f,
                        steps = 254
                    )""",
            1,
            "replace fixed connection chips with a 1 to 256 slider",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/components/SmartFormatPickerSheet.kt",
    [
        (
            "import androidx.compose.material3.Surface",
            "import androidx.compose.material3.Surface\nimport androidx.compose.material3.Slider",
            1,
            "import smart-format connection slider",
        ),
        (
            "import kotlinx.coroutines.launch",
            "import kotlinx.coroutines.launch\nimport kotlin.math.roundToInt",
            1,
            "import smart-format integer slider conversion",
        ),
        (
            """                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                listOf(16, 32, 64, 128, 256).forEach { conns ->
                                    val active = selectedConnections == conns
                                    FilterChip(
                                        selected = active,
                                        onClick = {
                                            selectedConnections = conns
                                            userOverrodeConnections = true
                                            autoThreadReason = "Manual selection (${conns}T)"
                                        },
                                        label = { Text("${conns}T", fontWeight = if (active) FontWeight.Bold else FontWeight.Normal) },
                                        colors = FilterChipDefaults.filterChipColors(
                                            selectedContainerColor = MaterialTheme.colorScheme.primary,
                                            selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                                            containerColor = MaterialTheme.colorScheme.surfaceVariant
                                        ),
                                        border = BorderStroke(
                                            width = if (active) 1.5.dp else 1.dp,
                                            color = if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)
                                        )
                                    )
                                }
                            }""",
            """                            Text(
                                text = "${selectedConnections} / 256 connections",
                                style = MaterialTheme.typography.labelLarge,
                                fontWeight = FontWeight.Bold
                            )
                            Slider(
                                value = selectedConnections.toFloat(),
                                onValueChange = { value ->
                                    selectedConnections = value.roundToInt().coerceIn(1, 256)
                                    userOverrodeConnections = true
                                    autoThreadReason = "Manual selection (${selectedConnections} connections)"
                                },
                                valueRange = 1f..256f,
                                steps = 254
                            )""",
            1,
            "allow any connection count from 1 to 256 for extracted media",
        ),
    ],
)

patch_file(
    "upstream/crates/android-ffi/src/lib.rs",
    [
        (
            """    fn clamps_connections_up_to_256_unlocked() {
        assert_eq!(clamp_connections(0), 1);
        assert_eq!(clamp_connections(8), 8);
        assert_eq!(clamp_connections(32), 32);
        assert_eq!(clamp_connections(128), 128);
        assert_eq!(clamp_connections(256), 256);
        assert_eq!(clamp_connections(500), 256);
    }""",
            """    fn clamps_requested_connections_to_the_1_to_256_range() {
        assert_eq!(clamp_connections(0), 1);
        assert_eq!(clamp_connections(1), 1);
        assert_eq!(clamp_connections(8), 8);
        assert_eq!(clamp_connections(32), 32);
        assert_eq!(clamp_connections(128), 128);
        assert_eq!(clamp_connections(256), 256);
        assert_eq!(clamp_connections(500), 256);
    }""",
            1,
            "test the complete 1 to 256 FFI range",
        ),
    ],
)

print("Selectable connection policy applied: global default and per-download controls accept 1..=256; engine uses the requested count as its maximum and retains protocol/host safeguards.")
