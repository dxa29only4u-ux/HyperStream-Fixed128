#!/usr/bin/env python3
"""Give the dedicated Browser screen its own visible entrance animation."""

from pathlib import Path

TARGET = Path("android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/BrowserScreen.kt")
if not TARGET.is_file():
    raise SystemExit(f"Required BrowserScreen source is missing: {TARGET}")

source = TARGET.read_text(encoding="utf-8")


def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one source anchor, found {count}")
    source = source.replace(old, new, 1)
    print(f"Applied {label}")


replace_once(
    "import androidx.compose.foundation.clickable\n",
    "import androidx.compose.animation.AnimatedVisibility\n"
    "import androidx.compose.animation.fadeIn\n"
    "import androidx.compose.animation.scaleIn\n"
    "import androidx.compose.animation.slideInVertically\n"
    "import androidx.compose.animation.core.FastOutSlowInEasing\n"
    "import androidx.compose.animation.core.tween\n"
    "import androidx.compose.foundation.clickable\n",
    "browser entrance animation imports",
)
replace_once(
    "import androidx.compose.foundation.layout.Arrangement\n",
    "import androidx.compose.foundation.layout.Arrangement\n"
    "import androidx.compose.foundation.layout.Box\n",
    "browser loading surface layout import",
)
replace_once(
    "import androidx.compose.material3.AlertDialog\n",
    "import androidx.compose.material3.AlertDialog\n"
    "import androidx.compose.material3.CircularProgressIndicator\n",
    "browser startup indicator import",
)
replace_once(
    "import androidx.compose.runtime.Composable\n",
    "import androidx.compose.runtime.Composable\n"
    "import androidx.compose.runtime.LaunchedEffect\n",
    "browser entrance effect import",
)
replace_once(
    "import java.net.URLDecoder\n",
    "import java.net.URLDecoder\n"
    "import kotlinx.coroutines.delay\n",
    "browser startup delay import",
)

replace_once(
    "    var fileChooserCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }\n",
    "    var fileChooserCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }\n"
    "    var browserEntryVisible by remember { mutableStateOf(false) }\n"
    "    var browserWebViewReady by remember { mutableStateOf(false) }\n"
    "\n"
    "    // Start the screen motion before constructing WebView, which can briefly occupy the UI thread.\n"
    "    LaunchedEffect(Unit) {\n"
    "        browserEntryVisible = true\n"
    "        delay(110)\n"
    "        browserWebViewReady = true\n"
    "    }\n",
    "browser entry state and deferred WebView startup",
)

replace_once(
    "    Column(modifier = modifier.fillMaxSize()) {\n",
    "    AnimatedVisibility(\n"
    "        visible = browserEntryVisible,\n"
    "        modifier = modifier.fillMaxSize(),\n"
    "        enter = slideInVertically(\n"
    "            animationSpec = tween(durationMillis = 420, easing = FastOutSlowInEasing),\n"
    "            initialOffsetY = { fullHeight -> fullHeight / 2 }\n"
    "        ) + fadeIn(\n"
    "            animationSpec = tween(durationMillis = 320, easing = FastOutSlowInEasing)\n"
    "        ) + scaleIn(\n"
    "            initialScale = 0.94f,\n"
    "            animationSpec = tween(durationMillis = 420, easing = FastOutSlowInEasing)\n"
    "        )\n"
    "    ) {\n"
    "    Column(modifier = Modifier.fillMaxSize()) {\n",
    "animate the Browser screen itself on first composition",
)

replace_once(
    "        key(currentTab.id) {\n"
    "            AndroidView(\n",
    "        if (browserWebViewReady) {\n"
    "        key(currentTab.id) {\n"
    "            AndroidView(\n",
    "defer WebView creation until entrance motion has started",
)

replace_once(
    "                }\n"
    "            )\n"
    "        }\n"
    "    }\n"
    "\n"
    "    if (showHistory) {",
    "                }\n"
    "            )\n"
    "        }\n"
    "        } else {\n"
    "            Box(\n"
    "                modifier = Modifier.fillMaxSize(),\n"
    "                contentAlignment = Alignment.Center\n"
    "            ) {\n"
    "                CircularProgressIndicator()\n"
    "            }\n"
    "        }\n"
    "    }\n"
    "    }\n"
    "\n"
    "    if (showHistory) {",
    "show lightweight browser startup surface while WebView initializes",
)

TARGET.write_text(source, encoding="utf-8")
print("Dedicated Browser entrance animation applied.")
