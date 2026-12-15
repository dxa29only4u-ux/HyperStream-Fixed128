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


# Required icons and layout modifier.
replace_once(
    "import androidx.compose.foundation.layout.fillMaxWidth\n",
    "import androidx.compose.foundation.layout.fillMaxWidth\n"
    "import androidx.compose.foundation.layout.height\n",
    "import height modifier",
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
    ".clickable { selectedTab = 2 }\n                            ) {\n                                Box(contentAlignment = Alignment.Center) {\n                                    Icon(\n                                        Icons.Default.Notifications,",
    ".clickable { selectedTab = 1 }\n                            ) {\n                                Box(contentAlignment = Alignment.Center) {\n                                    Icon(\n                                        Icons.Default.Notifications,",
    "top-bar notification click index",
)
replace_once(
    ".clickable { selectedTab = 1 }\n                            ) {\n                                Box(contentAlignment = Alignment.Center) {\n                                    Icon(\n                                        Icons.Default.Language,",
    ".clickable { selectedTab = 2 }\n                            ) {\n                                Box(contentAlignment = Alignment.Center) {\n                                    Icon(\n                                        Icons.Default.Language,",
    "top-bar grabber click index",
)

# Preserve a local sub-tab for the two previously separate Tools destinations.
replace_once(
    "    var selectedTab by remember { mutableIntStateOf(initialTab) }\n",
    "    var selectedTab by remember { mutableIntStateOf(initialTab) }\n"
    "    var selectedToolsSubTab by remember { mutableIntStateOf(0) }\n",
    "tools sub-tab state",
)

# Replace the old six-item Material NavigationBar with the five-icon floating pill.
bottom_start = source.find("            bottomBar = {\n")
bottom_end = source.find("        ) { innerPadding ->", bottom_start)
if bottom_start < 0 or bottom_end < 0:
    raise SystemExit("Could not locate Scaffold bottomBar boundaries")
old_bottom = source[bottom_start:bottom_end]
if "NavigationBarItem(" not in old_bottom or "PDM-style Floating Pill Bottom Navigation Bar" not in old_bottom:
    raise SystemExit("Scaffold bottomBar did not match the expected upstream structure")

new_bottom = r'''            bottomBar = {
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
                        shape = RoundedCornerShape(38.dp),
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
                            @Composable
                            fun PillItem(
                                selected: Boolean,
                                description: String,
                                onClick: () -> Unit,
                                icon: @Composable () -> Unit
                            ) {
                                Box(
                                    modifier = Modifier
                                        .weight(1f)
                                        .height(68.dp)
                                        .clickable(onClick = onClick),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Surface(
                                        shape = RoundedCornerShape(50),
                                        color = if (selected) {
                                            MaterialTheme.colorScheme.onSurface.copy(alpha = 0.13f)
                                        } else {
                                            Color.Transparent
                                        },
                                        modifier = Modifier.size(56.dp)
                                    ) {
                                        Box(contentAlignment = Alignment.Center) {
                                            icon()
                                        }
                                    }
                                }
                            }

                            PillItem(
                                selected = selectedTab == 0,
                                description = "Home",
                                onClick = { selectedTab = 0 }
                            ) {
                                Icon(
                                    Icons.Default.Home,
                                    contentDescription = "Downloads",
                                    tint = if (selectedTab == 0) MaterialTheme.colorScheme.onSurface
                                    else MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(27.dp)
                                )
                            }

                            PillItem(
                                selected = selectedTab == 1,
                                description = "Notifications",
                                onClick = { selectedTab = 1 }
                            ) {
                                BadgedBox(
                                    badge = {
                                        if (badgeCount > 0) {
                                            Badge(containerColor = Color(0xFFE05A50)) {
                                                Text(
                                                    badgeCount.coerceAtMost(99).toString(),
                                                    color = Color.White,
                                                    fontSize = 10.sp
                                                )
                                            }
                                        }
                                    }
                                ) {
                                    Icon(
                                        Icons.Default.Shield,
                                        contentDescription = "Notifications",
                                        tint = if (selectedTab == 1) MaterialTheme.colorScheme.onSurface
                                        else MaterialTheme.colorScheme.onSurfaceVariant,
                                        modifier = Modifier.size(27.dp)
                                    )
                                }
                            }

                            PillItem(
                                selected = selectedTab == 2,
                                description = "Grabber",
                                onClick = { selectedTab = 2 }
                            ) {
                                Icon(
                                    Icons.Default.Layers,
                                    contentDescription = "Grabber",
                                    tint = if (selectedTab == 2) MaterialTheme.colorScheme.onSurface
                                    else MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(27.dp)
                                )
                            }

                            PillItem(
                                selected = selectedTab == 3,
                                description = "Tools",
                                onClick = { selectedTab = 3 }
                            ) {
                                Icon(
                                    Icons.Default.Science,
                                    contentDescription = "Tools",
                                    tint = if (selectedTab == 3) MaterialTheme.colorScheme.onSurface
                                    else MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(27.dp)
                                )
                            }

                            PillItem(
                                selected = selectedTab == 4,
                                description = "Settings",
                                onClick = { selectedTab = 4 }
                            ) {
                                Icon(
                                    Icons.Default.Settings,
                                    contentDescription = "Settings",
                                    tint = if (selectedTab == 4) MaterialTheme.colorScheme.onSurface
                                    else MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(27.dp)
                                )
                            }
                        }
                    }
                }
            }
'''
source = source[:bottom_start] + new_bottom + source[bottom_end:]

# Reorder the original screen destinations and combine Torrents/RSS + Scheduler.
case_start = source.find("                    1 -> GrabberScreen(")
case_end_marker = "                    6 -> CreditsScreen()"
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
                        onOpenCredits = { selectedTab = 6 }
                    )
                    6 -> CreditsScreen()'''
source = source[:case_start] + new_cases + source[case_end:]

TARGET.write_text(source, encoding="utf-8")
print("Hyperion five-item floating pill navigation applied.")
