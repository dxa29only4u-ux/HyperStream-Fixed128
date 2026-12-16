#!/usr/bin/env python3
"""Keep the Browser WebView alive and animate a stable full-screen overlay."""

from pathlib import Path

APP = Path("android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt")
BROWSER = Path("android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/BrowserScreen.kt")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {count}")
    print(f"Applied {label}")
    return source.replace(old, new, 1)


if not APP.is_file() or not BROWSER.is_file():
    raise SystemExit("Expected generated HyperStreamApp.kt and BrowserScreen.kt")

source = APP.read_text(encoding="utf-8")

# Add stable clipping/z-order for a screen-sized overlay.
source = replace_once(
    source,
    "import androidx.compose.ui.draw.clip\n",
    "import androidx.compose.ui.draw.clip\n"
    "import androidx.compose.ui.draw.clipToBounds\n",
    "overlay clipping import",
)
source = replace_once(
    source,
    "import androidx.compose.ui.graphics.graphicsLayer\n",
    "import androidx.compose.ui.graphics.graphicsLayer\n"
    "import androidx.compose.ui.zIndex\n",
    "overlay z-order import",
)
source = replace_once(
    source,
    "import kotlinx.coroutines.Dispatchers\n",
    "import kotlinx.coroutines.Dispatchers\n"
    "import kotlinx.coroutines.delay\n",
    "browser prewarm delay import",
)

# Keep the WebView mounted after a short idle prewarm. Its progress animation is
# always composed, so the first tap animates from 0 instead of appearing at 1.
source = replace_once(
    source,
    "    var selectedToolsSubTab by remember { mutableIntStateOf(0) }\n",
    "    var selectedToolsSubTab by remember { mutableIntStateOf(0) }\n"
    "    var browserWasOpened by remember { mutableStateOf(false) }\n"
    "    var browserReturnTab by remember { mutableIntStateOf(0) }\n"
    "    val browserProgress by animateFloatAsState(\n"
    "        targetValue = if (selectedTab == 6) 1f else 0f,\n"
    "        animationSpec = tween(durationMillis = 650, easing = FastOutSlowInEasing),\n"
    "        label = \"HyperionBrowserOverlay\"\n"
    "    )\n"
    "    val openBrowser = {\n"
    "        if (selectedTab != 6) browserReturnTab = selectedTab\n"
    "        browserWasOpened = true\n"
    "        selectedTab = 6\n"
    "    }\n",
    "persistent Browser state and transition",
)
source = replace_once(
    source,
    "    LaunchedEffect(pendingOpenNotif) {\n",
    "    LaunchedEffect(Unit) {\n"
    "        delay(500)\n"
    "        browserWasOpened = true\n"
    "    }\n"
    "\n"
    "    LaunchedEffect(pendingOpenNotif) {\n",
    "prewarm Browser while the main screen is idle",
)

# The scaffold's top and bottom slots must keep their measured height. The
# fullscreen Browser now covers them as one overlay, eliminating the bounce
# caused by AnimatedVisibility shrinking both Scaffold slots independently.
top_bar_start = source.find("topBar = {")
top_app_start = source.find("TopAppBar(", top_bar_start)
bottom_bar_start = source.find("bottomBar = {", top_bar_start)
if top_bar_start < 0 or top_app_start < 0 or bottom_bar_start < 0 or top_app_start > bottom_bar_start:
    raise SystemExit("Could not locate Scaffold topBar and bottomBar")

wrapper_start = source.find("AnimatedVisibility(", top_bar_start, top_app_start)
if wrapper_start >= 0:
    source = source[:wrapper_start] + source[top_app_start:]
    bottom_bar_start = source.find("bottomBar = {", top_bar_start)
    wrapper_close = source.rfind("\n                }", top_app_start, bottom_bar_start)
    if wrapper_close < 0:
        raise SystemExit("Could not locate topBar AnimatedVisibility closing brace")
    source = source[:wrapper_close] + source[wrapper_close + len("\n                }"):]
    print("Removed resizing topBar visibility animation")
elif "visible = selectedTab != 6" in source[top_bar_start:top_app_start]:
    raise SystemExit("Unexpected topBar visibility wrapper structure")
else:
    print("topBar already has stable scaffold geometry")

bottom_bar_start = source.find("            bottomBar = {\n")
bottom_bar_end = source.find("        ) { innerPadding ->", bottom_bar_start)
if bottom_bar_start < 0 or bottom_bar_end < 0:
    raise SystemExit("Could not locate bottomBar source range")
bottom = source[bottom_bar_start:bottom_bar_end]
bottom_wrapper = bottom.find("                AnimatedVisibility(")
if bottom_wrapper >= 0:
    body_start = bottom.find("                val activeCount", bottom_wrapper)
    wrapper_close = bottom.rfind("                }\n")
    if body_start < 0 or wrapper_close < body_start:
        raise SystemExit("Could not unwrap bottomBar AnimatedVisibility safely")
    bottom = bottom[:bottom_wrapper] + bottom[body_start:wrapper_close] + bottom[wrapper_close + len("                }\n"):]
    source = source[:bottom_bar_start] + bottom + source[bottom_bar_end:]
    print("Removed resizing bottomBar visibility animation")
elif "visible = selectedTab != 6" in bottom:
    raise SystemExit("Unexpected bottomBar visibility wrapper structure")
else:
    print("bottomBar already has stable scaffold geometry")

# Open the dedicated Browser through the overlay. Preserve the last main tab
# underneath instead of transitioning the Scaffold's content to an empty page.
source = replace_once(
    source,
    ".clickable { selectedTab = 6 }\n                            ) {\n                                Box(contentAlignment = Alignment.Center) {\n                                    Icon(\n                                        Icons.Default.Language,\n                                        contentDescription = \"Browser\",",
    ".clickable { openBrowser() }\n                            ) {\n                                Box(contentAlignment = Alignment.Center) {\n                                    Icon(\n                                        Icons.Default.Language,\n                                        contentDescription = \"Browser\",",
    "route globe shortcut through stable Browser transition",
)
source = replace_once(
    source,
    "                    targetState = selectedTab,\n",
    "                    targetState = if (selectedTab == 6) browserReturnTab else selectedTab,\n",
    "keep underlying main tab stable while Browser is open",
)
source = replace_once(
    source,
    "                    6 -> BrowserScreen(\n"
    "                        onDownloadRequest = { request ->\n"
    "                            repository.setPendingExternalDownload(request)\n"
    "                        },\n"
    "                        onExitBrowser = { selectedTab = 0 }\n"
    "                    )\n",
    "",
    "remove Browser from AnimatedContent",
)

# Wrap Scaffold with a fixed-size clipping Box, then draw one Browser overlay
# over the status-bar content area and navigation pill. The same BrowserScreen
# instance stays composed while hidden below the bottom edge.
source = replace_once(
    source,
    "    HyperStreamTheme(\n"
    "        themeId = state.settings.themeId,\n"
    "        darkModePref = state.settings.darkMode\n"
    "    ) {\n"
    "        Scaffold(\n",
    "    HyperStreamTheme(\n"
    "        themeId = state.settings.themeId,\n"
    "        darkModePref = state.settings.darkMode\n"
    "    ) {\n"
    "        Box(modifier = Modifier.fillMaxSize().clipToBounds()) {\n"
    "        Scaffold(\n",
    "wrap Scaffold in a stable fullscreen overlay host",
)

overlay = """
        if (browserWasOpened) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .zIndex(10f)
                    .graphicsLayer {
                        translationY = size.height * (1f - browserProgress)
                    }
            ) {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background
                ) {
                    BrowserScreen(
                        onDownloadRequest = { request ->
                            repository.setPendingExternalDownload(request)
                        },
                        onExitBrowser = { selectedTab = browserReturnTab },
                        isVisible = selectedTab == 6,
                        modifier = Modifier.fillMaxSize()
                    )
                }
            }
        }
"""
tail_anchor = "\n        }\n    }\n}\n"
tail_index = source.rfind(tail_anchor)
if tail_index < 0:
    raise SystemExit("Could not locate the final Scaffold/Theme closing sequence")
source = (
    source[:tail_index]
    + "\n        }\n"
    + overlay
    + "        }\n    }\n}\n"
    + source[tail_index + len(tail_anchor):]
)
print("Applied install persistent animated Browser overlay")

APP.write_text(source, encoding="utf-8")
print("Browser now animates as a single overlay without changing Scaffold measurements.")


# Remove the artificial startup delay from AndroidView creation. The WebView is
# prewarmed once and remains attached across Browser open/close transitions.
browser_source = BROWSER.read_text(encoding="utf-8")
browser_source = replace_once(
    browser_source,
    "    onExitBrowser: () -> Unit,\n"
    "    modifier: Modifier = Modifier\n",
    "    onExitBrowser: () -> Unit,\n"
    "    isVisible: Boolean = true,\n"
    "    modifier: Modifier = Modifier\n",
    "add Browser visibility state for back handling",
)
browser_source = replace_once(
    browser_source,
    "    BackHandler(enabled = true) {\n",
    "    BackHandler(enabled = isVisible) {\n",
    "disable Browser back interception while its overlay is hidden",
)
browser_source = replace_once(
    browser_source,
    "    var fileChooserCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }\n"
    "    var browserWebViewReady by remember { mutableStateOf(false) }\n"
    "    LaunchedEffect(Unit) {\n"
    "        delay(850)\n"
    "        browserWebViewReady = true\n"
    "    }\n",
    "    var fileChooserCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }\n",
    "remove artificial Browser startup delay",
)
browser_source = replace_once(
    browser_source,
    "        if (browserWebViewReady) {\n"
    "            key(currentTab.id) {\n"
    "                AndroidView(\n",
    "        key(currentTab.id) {\n"
    "            AndroidView(\n",
    "create WebView immediately during idle prewarm",
)
browser_source = replace_once(
    browser_source,
    "                )\n"
    "            }\n"
    "        } else {\n"
    "            Box(\n"
    "                modifier = Modifier.fillMaxSize(),\n"
    "                contentAlignment = Alignment.Center\n"
    "            ) {\n"
    "                CircularProgressIndicator()\n"
    "            }\n"
    "        }\n"
    "    }\n"
    "\n"
    "    if (showHistory) {",
    "            )\n"
    "        }\n"
    "    }\n"
    "\n"
    "    if (showHistory) {",
    "remove artificial Browser loading placeholder",
)

BROWSER.write_text(browser_source, encoding="utf-8")
print("Browser WebView now preloads once and is retained between opens.")
