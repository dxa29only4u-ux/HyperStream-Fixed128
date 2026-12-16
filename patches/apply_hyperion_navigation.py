#!/usr/bin/env python3
"""Apply Hyperion's five-item floating pill bottom navigation."""

from pathlib import Path

TARGET = Path("android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt")
if not TARGET.is_file():
    raise SystemExit(f"Required upstream file is missing: {TARGET}")

source = TARGET.read_text(encoding="utf-8")


def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one source anchor, found {count}")
    source = source.replace(old, new, 1)
    print(f"Applied {label}")


# Compose animation and horizontal-swipe support.
replace_once(
    "import androidx.compose.foundation.background\n",
    "import androidx.compose.animation.AnimatedContent\n"
    "import androidx.compose.animation.AnimatedVisibility\n"
    "import androidx.compose.animation.animateColorAsState\n"
    "import androidx.compose.animation.core.animateFloatAsState\n"
    "import androidx.compose.animation.fadeIn\n"
    "import androidx.compose.animation.fadeOut\n"
    "import androidx.compose.animation.scaleIn\n"
    "import androidx.compose.animation.scaleOut\n"

    "import androidx.compose.animation.slideInHorizontally\n"
    "import androidx.compose.animation.slideOutHorizontally\n"
    "import androidx.compose.animation.slideInVertically\n"
    "import androidx.compose.animation.slideOutVertically\n"
    "import androidx.compose.animation.togetherWith\n"
    "import androidx.compose.animation.core.tween\n"
    "import androidx.compose.animation.core.spring\n"
    "import androidx.compose.animation.core.Spring\n"
    "import androidx.compose.animation.core.FastOutSlowInEasing\n"
    "import androidx.compose.foundation.background\n",
    "animated tab transition imports",
)
replace_once(
    "import androidx.compose.foundation.clickable\n",
    "import androidx.compose.foundation.clickable\n"
    "import androidx.compose.foundation.gestures.detectHorizontalDragGestures\n",
    "horizontal swipe gesture import",
)
replace_once(
    "import androidx.compose.foundation.layout.navigationBarsPadding\n",
    "import androidx.compose.foundation.layout.navigationBarsPadding\n"
    "import androidx.compose.foundation.layout.offset\n",
    "notification badge offset import",
)
replace_once(
    "import androidx.compose.ui.platform.LocalContext\n",
    "import androidx.compose.ui.input.pointer.pointerInput\n"
    "import androidx.compose.ui.platform.LocalContext\n",
    "pointer input imports",
)

# Required layout and icon imports.
replace_once(
    "import androidx.compose.foundation.layout.fillMaxWidth\n",
    "import androidx.compose.foundation.layout.fillMaxWidth\n"
    "import androidx.compose.foundation.layout.height\n",
    "import height modifier",
)
replace_once(
    "import androidx.compose.foundation.shape.RoundedCornerShape\n",
    "import androidx.compose.foundation.shape.CircleShape\n"
    "import androidx.compose.foundation.shape.RoundedCornerShape\n",
    "import circular selection shape",
)
replace_once(
    "import androidx.compose.material.icons.filled.Grain\n",
    "import androidx.compose.material.icons.filled.Grain\n"
    "import androidx.compose.material.icons.filled.Home\n"
    "import androidx.compose.material.icons.filled.Layers\n",
    "home and layers icons",
)
replace_once(
    "import androidx.compose.material.icons.filled.Search\n",
    "import androidx.compose.material.icons.filled.Search\n"
    "import androidx.compose.material.icons.filled.Science\n"
    "import androidx.compose.material.icons.filled.Shield\n",
    "science and shield icons",
)
replace_once(
    "import androidx.compose.ui.graphics.Color\n",
    "import androidx.compose.ui.graphics.Color\n"
    "import androidx.compose.ui.graphics.graphicsLayer\n"
    "import androidx.compose.ui.graphics.vector.ImageVector\n",
    "ImageVector import",
)

# Add a reusable icon-only pill item outside the main screen composable.
helper_marker = "\n@Composable\nfun HyperStreamApp("
helper = r'''

@Composable
private fun HyperionPillNavigationItem(
    modifier: Modifier,
    selected: Boolean,
    icon: ImageVector,
    contentDescription: String,
    badgeCount: Int = 0,
    onClick: () -> Unit
) {
    val selectionProgress by animateFloatAsState(
        targetValue = if (selected) 1f else 0f,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioNoBouncy,
            stiffness = Spring.StiffnessMedium
        ),
        label = "HyperionNavSelection"
    )
    val selectionColor by animateColorAsState(
        targetValue = if (selected) {
            MaterialTheme.colorScheme.onSurface.copy(alpha = 0.13f)
        } else {
            Color.Transparent
        },
        animationSpec = tween(durationMillis = 210, easing = FastOutSlowInEasing),
        label = "HyperionNavSelectionColor"
    )
    val iconTint by animateColorAsState(
        targetValue = if (selected) MaterialTheme.colorScheme.onSurface
        else MaterialTheme.colorScheme.onSurfaceVariant,
        animationSpec = tween(durationMillis = 190, easing = FastOutSlowInEasing),
        label = "HyperionNavIconTint"
    )

    Box(
        modifier = modifier.height(68.dp),
        contentAlignment = Alignment.Center
    ) {
        // Animate the selection surface and icon together, without scaling the touch target.
        Box(
            modifier = Modifier
                .size(56.dp)
                .clip(CircleShape)
                .background(selectionColor)
                .clickable(onClick = onClick),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = icon,
                contentDescription = contentDescription,
                tint = iconTint,
                modifier = Modifier
                    .size(27.dp)
                    .graphicsLayer {
                        val scale = 0.94f + (selectionProgress * 0.06f)
                        scaleX = scale
                        scaleY = scale
                    }
            )
        }

        // Keep the badge outside the clipped circular touch target.
        if (badgeCount > 0) {
            Box(
                modifier = Modifier
                    .align(Alignment.Center)
                    .offset(x = 15.dp, y = (-15).dp)
            ) {
                Badge(containerColor = Color(0xFFE05A50)) {
                    Text(
                        badgeCount.coerceAtMost(99).toString(),
                        color = Color.White,
                        fontSize = 10.sp
                    )
                }
            }
        }
    }
}
'''
if source.count(helper_marker) != 1:
    raise SystemExit("Could not locate HyperStreamApp composable for navigation helper")
source = source.replace(helper_marker, helper + helper_marker, 1)

# The notification shortcut in the top app bar follows its new tab index.
replace_once(
    "            selectedTab = 2\n            repository.setPendingOpenNotificationsTab(false)",
    "            selectedTab = 1\n            repository.setPendingOpenNotificationsTab(false)",
    "notification deep-link tab index",
)
replace_once(
    "color = if (selectedTab == 2) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface,",
    "color = if (selectedTab == 1) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface,",
    "top-bar notification selected state",
)
replace_once(
    "tint = if (selectedTab == 2) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,",
    "tint = if (selectedTab == 1) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,",
    "top-bar notification icon tint",
)
replace_once(
    ".clickable { selectedTab = 2 }\n                            ) {\n                                Box(contentAlignment = Alignment.Center) {\n                                    Icon(\n                                        Icons.Default.Notifications,",
    ".clickable { selectedTab = 1 }\n                            ) {\n                                Box(contentAlignment = Alignment.Center) {\n                                    Icon(\n                                        Icons.Default.Notifications,",
    "top-bar notification click index",
)
# Make the browser take the full available window; animate chrome away with it.
top_bar_start = source.find("topBar = {")
if top_bar_start < 0:
    raise SystemExit("Could not locate Scaffold topBar slot")
top_app_bar_start = source.find("TopAppBar(", top_bar_start)
bottom_bar_start = source.find("bottomBar = {", top_bar_start)
if top_app_bar_start < 0 or bottom_bar_start < 0 or top_app_bar_start > bottom_bar_start:
    raise SystemExit("Could not locate TopAppBar body before bottomBar slot")
if "AnimatedVisibility(" not in source[top_bar_start:top_app_bar_start]:
    source = (
        source[:top_app_bar_start]
        + """AnimatedVisibility(
                    visible = selectedTab != 6,
                    enter = slideInVertically(
                        animationSpec = tween(durationMillis = 540, easing = FastOutSlowInEasing),
                        initialOffsetY = { height -> -height / 2 }
                    ) + fadeIn(animationSpec = tween(durationMillis = 480)),
                    exit = slideOutVertically(
                        animationSpec = tween(durationMillis = 520, easing = FastOutSlowInEasing),
                        targetOffsetY = { height -> -height }
                    ) + fadeOut(animationSpec = tween(durationMillis = 460))
                ) {
                """
        + source[top_app_bar_start:]
    )
    bottom_bar_start = source.find("bottomBar = {", top_bar_start)
    if bottom_bar_start < 0:
        raise SystemExit("Could not relocate bottomBar after wrapping TopAppBar")
    close_point = source.rfind(")", top_app_bar_start, bottom_bar_start)
    if close_point < 0:
        raise SystemExit("Could not locate end of TopAppBar before bottomBar")
    source = source[:close_point + 1] + "\n                }" + source[close_point + 1:]
    print("Applied fullscreen top-bar exit animation")
else:
    print("Fullscreen top-bar animation already present")

# Preserve a local sub-tab for the two previously separate Tools destinations.
replace_once(
    "    var selectedTab by remember { mutableIntStateOf(initialTab) }\n",
    "    var selectedTab by remember { mutableIntStateOf(initialTab) }\n"
    "    var selectedToolsSubTab by remember { mutableIntStateOf(0) }\n",
    "tools sub-tab state",
)

# Five evenly spaced, icon-only destinations in a floating rounded pill.
bottom_start = source.find("            bottomBar = {\n")
bottom_end = source.find("        ) { innerPadding ->", bottom_start)
if bottom_start < 0 or bottom_end < 0:
    raise SystemExit("Could not locate Scaffold bottomBar boundaries")
old_bottom = source[bottom_start:bottom_end]
if "NavigationBarItem(" not in old_bottom or "PDM-style Floating Pill Bottom Navigation Bar" not in old_bottom:
    raise SystemExit("Scaffold bottomBar did not match the expected upstream structure")

new_bottom = r'''            bottomBar = {
                AnimatedVisibility(
                    visible = selectedTab != 6,
                    enter = slideInVertically(
                        animationSpec = tween(durationMillis = 560, easing = FastOutSlowInEasing),
                        initialOffsetY = { height -> height / 2 }
                    ) + fadeIn(animationSpec = tween(durationMillis = 480)),
                    exit = slideOutVertically(
                        animationSpec = tween(durationMillis = 580, easing = FastOutSlowInEasing),
                        targetOffsetY = { height -> height }
                    ) + fadeOut(animationSpec = tween(durationMillis = 480))
                ) {
                val activeCount = state.downloads.count {
                    it.status == "Downloading" || it.status == "Probing"
                }
                val totalNotifCount = state.downloads.size
                val badgeCount = if (activeCount > 0) activeCount else totalNotifCount

                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .navigationBarsPadding()
                        .padding(horizontal = 18.dp, vertical = 8.dp)
                ) {
                    Surface(
                        shape = RoundedCornerShape(40.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.96f),
                        shadowElevation = 10.dp,
                        border = BorderStroke(
                            1.dp,
                            MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.55f)
                        ),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(76.dp)
                                .padding(horizontal = 7.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            HyperionPillNavigationItem(
                                modifier = Modifier.weight(1f),
                                selected = selectedTab == 0,
                                icon = Icons.Default.Home,
                                contentDescription = "Downloads",
                                onClick = { selectedTab = 0 }
                            )
                            HyperionPillNavigationItem(
                                modifier = Modifier.weight(1f),
                                selected = selectedTab == 1,
                                icon = Icons.Default.Shield,
                                contentDescription = "Notifications",
                                badgeCount = badgeCount,
                                onClick = { selectedTab = 1 }
                            )
                            HyperionPillNavigationItem(
                                modifier = Modifier.weight(1f),
                                selected = selectedTab == 2,
                                icon = Icons.Default.Layers,
                                contentDescription = "Grabber",
                                onClick = { selectedTab = 2 }
                            )
                            HyperionPillNavigationItem(
                                modifier = Modifier.weight(1f),
                                selected = selectedTab == 3,
                                icon = Icons.Default.Science,
                                contentDescription = "Tools",
                                onClick = { selectedTab = 3 }
                            )
                            HyperionPillNavigationItem(
                                modifier = Modifier.weight(1f),
                                selected = selectedTab == 4,
                                icon = Icons.Default.Settings,
                                contentDescription = "Settings",
                                onClick = { selectedTab = 4 }
                            )
                        }
                    }
                }
                }
            }
'''
source = source[:bottom_start] + new_bottom + source[bottom_end:]

# Reorder the existing tab destinations and combine Torrents/RSS + Scheduler.
case_start = source.find("                    1 -> GrabberScreen(")
case_end_marker = "                    7 -> CreditsScreen()"
case_end_pos = source.find(case_end_marker, case_start)
if case_start < 0 or case_end_pos < 0:
    raise SystemExit("Could not locate the original tab destination cases")
case_end = case_end_pos + len(case_end_marker)

new_cases = r'''                    1 -> NotificationsScreen(
                        state = state,
                        onTogglePauseResume = onTogglePauseResume,
                        onRetryDownload = onRetryDownload,
                        onCancelDownload = onCancelDownload,
                        onInspectDownload = { item ->
                            inspectedDownloadId = item.id
                        }
                    )
                    2 -> GrabberScreen(
                        repository = repository,
                        onOpenFormatPicker = { url ->
                            activePickerUrl = url
                        },
                        onQueueUrls = { urls ->
                            urls.forEach { u -> onAddDownload(u, null, 128, "Video") }
                            selectedTab = 0
                        }
                    )
                    3 -> Column(modifier = Modifier.fillMaxSize()) {
                        Surface(
                            shape = RoundedCornerShape(22.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant,
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 12.dp, vertical = 8.dp)
                        ) {
                            Row(
                                modifier = Modifier.padding(4.dp),
                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                listOf("Torrents & RSS", "Scheduler").forEachIndexed { index, title ->
                                    Surface(
                                        shape = RoundedCornerShape(18.dp),
                                        color = if (selectedToolsSubTab == index) {
                                            MaterialTheme.colorScheme.primaryContainer
                                        } else {
                                            Color.Transparent
                                        },
                                        modifier = Modifier
                                            .weight(1f)
                                            .clickable { selectedToolsSubTab = index }
                                    ) {
                                        Box(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .height(42.dp),
                                            contentAlignment = Alignment.Center
                                        ) {
                                            Text(
                                                text = title,
                                                color = if (selectedToolsSubTab == index) {
                                                    MaterialTheme.colorScheme.onPrimaryContainer
                                                } else {
                                                    MaterialTheme.colorScheme.onSurfaceVariant
                                                },
                                                fontWeight = if (selectedToolsSubTab == index) FontWeight.SemiBold
                                                else FontWeight.Medium
                                            )
                                        }
                                    }
                                }
                            }
                        }
                        Box(modifier = Modifier.weight(1f)) {
                            if (selectedToolsSubTab == 0) {
                                TorrentsAndRssScreen(
                                    state = state,
                                    onAddMagnet = onAddMagnet
                                )
                            } else {
                                QueuesAndSchedulerScreen(
                                    state = state,
                                    onToggleQueue = onToggleQueue
                                )
                            }
                        }
                    }
                    4 -> SettingsAndUpdaterScreen(
                        state = state,
                        onUpdateSettings = onUpdateSettings,
                        onWhitelistDoze = onWhitelistDoze,
                        onSilentSelfUpdate = onSilentSelfUpdate,
                        onOpenCredits = { selectedTab = 7 }
                    )
                    6 -> BrowserScreen(
                        onDownloadRequest = { request ->
                            repository.setPendingExternalDownload(request)
                        },
                        onExitBrowser = { selectedTab = 0 }
                    )
                    7 -> CreditsScreen()'''
source = source[:case_start] + new_cases + source[case_end:]

# Add horizontal swipe navigation and slide/fade transitions between the five main tabs.
replace_once(
    "            Box(\n"
    "                modifier = Modifier\n"
    "                    .fillMaxSize()\n"
    "                    .padding(innerPadding)\n"
    "            ) {\n"
    "                when (selectedTab) {",
    "            Box(\n"
    "                modifier = Modifier\n"
    "                    .fillMaxSize()\n"
    "                    .padding(innerPadding)\n"
    "                    .pointerInput(selectedTab) {\n"
    "                        if (selectedTab in 0..4) {\n"
    "                            var dragDistance = 0f\n"
    "                            detectHorizontalDragGestures(\n"
    "                                onHorizontalDrag = { change, dragAmount ->\n"
    "                                    dragDistance += dragAmount\n"
    "                                    change.consume()\n"
    "                                },\n"
    "                                onDragEnd = {\n"
    "                                    val threshold = size.width * 0.075f\n"
    "                                    when {\n"
    "                                        dragDistance <= -threshold -> selectedTab = (selectedTab + 1).coerceAtMost(4)\n"
    "                                        dragDistance >= threshold -> selectedTab = (selectedTab - 1).coerceAtLeast(0)\n"
    "                                    }\n"
    "                                    dragDistance = 0f\n"
    "                                },\n"
    "                                onDragCancel = { dragDistance = 0f }\n"
    "                            )\n"
    "                        }\n"
    "                    }\n"
    "            ) {\n"
    "                AnimatedContent(\n"
    "                    targetState = selectedTab,\n"
    "                    modifier = Modifier.fillMaxSize(),\n"
    "                    transitionSpec = {\n"
    "                        when {\n"
    ""                            targetState == 6 && initialState != 6 -> {\n"
"                                (\n"
"                                    slideInVertically(\n"
"                                        animationSpec = tween(durationMillis = 650, easing = FastOutSlowInEasing),\n"
"                                        initialOffsetY = { fullHeight -> fullHeight }\n"
"                                    ) +\n"
"                                    fadeIn(\n"
"                                        animationSpec = tween(durationMillis = 500, easing = FastOutSlowInEasing)\n"
"                                    )\n"
"                                ) togetherWith fadeOut(\n"
"                                    animationSpec = tween(durationMillis = 420, easing = FastOutSlowInEasing)\n"
"                                )\n"
"                            }\n"
"                            initialState == 6 && targetState != 6 -> {\n"
"                                fadeIn(\n"
"                                    animationSpec = tween(durationMillis = 480, easing = FastOutSlowInEasing)\n"
"                                ) togetherWith (\n"
"                                    slideOutVertically(\n"
"                                        animationSpec = tween(durationMillis = 600, easing = FastOutSlowInEasing),\n"
"                                        targetOffsetY = { fullHeight -> fullHeight }\n"
"                                    ) +\n"
"                                    fadeOut(\n"
"                                        animationSpec = tween(durationMillis = 440, easing = FastOutSlowInEasing)\n"
"                                    )\n"
"                                )\n"
"                            }\n"
"                            else -> {\n"
    "                                val direction = if (targetState >= initialState) 1 else -1\n"
    "                                (\n"
    "                                    slideInHorizontally(\n"
    "                                        animationSpec = tween(durationMillis = 230, easing = FastOutSlowInEasing),\n"
    "                                        initialOffsetX = { fullWidth -> direction * fullWidth / 7 }\n"
    "                                    ) +\n"
    "                                    fadeIn(\n"
    "                                        animationSpec = tween(durationMillis = 190, easing = FastOutSlowInEasing)\n"
    "                                    ) +\n"
    "                                    scaleIn(\n"
    "                                        initialScale = 0.985f,\n"
    "                                        animationSpec = tween(durationMillis = 230, easing = FastOutSlowInEasing)\n"
    "                                    )\n"
    "                                ) togetherWith (\n"
    "                                    slideOutHorizontally(\n"
    "                                        animationSpec = tween(durationMillis = 190, easing = FastOutSlowInEasing),\n"
    "                                        targetOffsetX = { fullWidth -> -direction * fullWidth / 10 }\n"
    "                                    ) +\n"
    "                                    fadeOut(\n"
    "                                        animationSpec = tween(durationMillis = 150, easing = FastOutSlowInEasing)\n"
    "                                    ) +\n"
    "                                    scaleOut(\n"
    "                                        targetScale = 0.995f,\n"
    "                                        animationSpec = tween(durationMillis = 190, easing = FastOutSlowInEasing)\n"
    "                                    )\n"
    "                                )\n"
    "                            }\n"
    "                        }\n"
    "                    },\n"
    "                    label = \"HyperionTabTransition\"\n"
    "                ) { page ->\n"
    "                    when (page) {",
    "install horizontal swipe and animated tab transitions",
)
replace_once(
    "                    7 -> CreditsScreen()\n"
    "                }\n\n"
    "                // ModalBottomSheet for 128-Thread Segment Inspector",
    "                    7 -> CreditsScreen()\n"
    "                    }\n"
    "                }\n\n"
    "                // ModalBottomSheet for 128-Thread Segment Inspector",
    "close AnimatedContent tab content",
)


# Keep the heavy Android WebView constructor out of the fullscreen transition.
BROWSER_TARGET = Path("android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/BrowserScreen.kt")
if not BROWSER_TARGET.is_file():
    raise SystemExit(f"Required BrowserScreen source is missing: {BROWSER_TARGET}")

browser_source = BROWSER_TARGET.read_text(encoding="utf-8")


def browser_replace_once(old: str, new: str, label: str) -> None:
    global browser_source
    count = browser_source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one BrowserScreen anchor, found {count}")
    browser_source = browser_source.replace(old, new, 1)
    print(f"Applied {label}")


browser_replace_once(
    "import androidx.compose.foundation.layout.Arrangement\n",
    "import androidx.compose.foundation.layout.Arrangement\n"
    "import androidx.compose.foundation.layout.Box\n",
    "Browser startup placeholder layout import",
)
browser_replace_once(
    "import androidx.compose.material3.AlertDialog\n",
    "import androidx.compose.material3.AlertDialog\n"
    "import androidx.compose.material3.CircularProgressIndicator\n",
    "Browser startup progress indicator import",
)
browser_replace_once(
    "import androidx.compose.runtime.Composable\n",
    "import androidx.compose.runtime.Composable\n"
    "import androidx.compose.runtime.LaunchedEffect\n",
    "deferred Browser WebView effect import",
)
browser_replace_once(
    "import java.net.URLDecoder\n",
    "import java.net.URLDecoder\n"
    "import kotlinx.coroutines.delay\n",
    "Browser WebView startup delay import",
)
browser_replace_once(
    "    var fileChooserCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }\n",
    "    var fileChooserCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }\n"
    "    var browserWebViewReady by remember { mutableStateOf(false) }\n"
    "    LaunchedEffect(Unit) {\n"
    "        delay(620)\n"
    "        browserWebViewReady = true\n"
    "    }\n",
    "defer WebView initialization until fullscreen entrance completes",
)
browser_replace_once(
    "        key(currentTab.id) {\n"
    "            AndroidView(\n",
    "        if (browserWebViewReady) {\n"
    "            key(currentTab.id) {\n"
    "                AndroidView(\n",
    "gate AndroidView creation behind Browser entrance delay",
)
browser_replace_once(
    "            )\n"
    "        }\n"
    "    }\n"
    "\n"
    "    if (showHistory) {",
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
    "show light placeholder while Browser WebView initializes",
)

BROWSER_TARGET.write_text(browser_source, encoding="utf-8")
print("Browser WebView initialization deferred until after the fullscreen transition.")
 
TARGET.write_text(source, encoding="utf-8")
print("Hyperion five-item floating pill navigation applied.")
