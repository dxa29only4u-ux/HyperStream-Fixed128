from pathlib import Path

target = Path("android/app/src/main/java/com/hyperstream/downloadmanager/a2ui/A2uiRenderer.kt")
source = target.read_text(encoding="utf-8")

download_icon_import = "import androidx.compose.material.icons.filled.ArrowDownward" + chr(10)
tap_gesture_import = "import androidx.compose.foundation.gestures.detectTapGestures" + chr(10)
if tap_gesture_import not in source:
    source = source.replace("import androidx.compose.foundation.clickable" + chr(10), "import androidx.compose.foundation.clickable" + chr(10) + tap_gesture_import, 1)
pointer_input_import = "import androidx.compose.ui.input.pointer.pointerInput" + chr(10)
if pointer_input_import not in source:
    source = source.replace("import androidx.compose.ui.Modifier" + chr(10), "import androidx.compose.ui.Modifier" + chr(10) + pointer_input_import, 1)
runtime_imports = [
    "import androidx.compose.runtime.mutableFloatStateOf" + chr(10),
    "import androidx.compose.runtime.remember" + chr(10),
]
for runtime_import in runtime_imports:
    if runtime_import not in source:
        source = source.replace("import androidx.compose.runtime.getValue" + chr(10), "import androidx.compose.runtime.getValue" + chr(10) + runtime_import, 1)
corner_radius_import = "import androidx.compose.ui.geometry.CornerRadius" + chr(10)
if download_icon_import not in source:
    bolt_import = "import androidx.compose.material.icons.filled.Bolt" + chr(10)
    if source.count(bolt_import) != 1:
        raise SystemExit("Could not locate the Material icon import anchor.")
    source = source.replace(bolt_import, bolt_import + download_icon_import, 1)
if corner_radius_import not in source:
    size_import = "import androidx.compose.ui.geometry.Size" + chr(10)
    if source.count(size_import) != 1:
        raise SystemExit("Could not locate the Compose geometry import anchor.")
    source = source.replace(size_import, size_import + corner_radius_import, 1)

graphics_layer_import = "import androidx.compose.ui.graphics.graphicsLayer" + chr(10)
if graphics_layer_import not in source:
    color_import = "import androidx.compose.ui.graphics.Color" + chr(10)
    if source.count(color_import) != 1:
        raise SystemExit("Could not locate the Compose Color import anchor.")
    source = source.replace(color_import, color_import + graphics_layer_import, 1)

pulse_imports = [
    "import androidx.compose.animation.core.RepeatMode" + chr(10),
    "import androidx.compose.animation.core.animateFloat" + chr(10),
    "import androidx.compose.animation.core.infiniteRepeatable" + chr(10),
    "import androidx.compose.animation.core.rememberInfiniteTransition" + chr(10),
]
for pulse_import in pulse_imports:
    if pulse_import not in source:
        source = source.replace(graphics_layer_import, graphics_layer_import + pulse_import, 1)

thread_count_anchor = '                    val activeThreads = (dm["activeThreads"] as? Number)?.toInt() ?: 0\n'
thread_count_patch = (
    thread_count_anchor
    + '                    val maxThreads = (dm["maxThreads"] as? Number)?.toInt()?.coerceAtLeast(1) ?: 256\n'
)
if source.count(thread_count_anchor) != 1:
    raise SystemExit("Could not locate the active thread telemetry binding.")
source = source.replace(thread_count_anchor, thread_count_patch, 1)
call_anchor = '                        activeThreads = activeThreads,\n'
if source.count(call_anchor) != 1:
    raise SystemExit("Could not locate the speedometer active thread argument.")
source = source.replace(call_anchor, call_anchor + '                        maxThreads = maxThreads,\n', 1)

start_marker = "@Composable\nprivate fun PdmSpeedometerHeroCard("
end_marker = "@Composable\nprivate fun HeroStatTile("
if source.count(start_marker) != 1 or source.count(end_marker) != 1:
    raise SystemExit("Speedometer card anchors changed; refusing to patch an unexpected renderer.")

start = source.index(start_marker)
end = source.index(end_marker, start)
replacement = r'''@Composable
private fun PdmSpeedometerHeroCard(
    title: String,
    speedBps: Long,
    peakBps: Long,
    activeCount: Int,
    queuedCount: Int,
    doneCount: Int,
    activeThreads: Int,
    maxThreads: Int,
    collapsed: Boolean,
    showConnectionMap: Boolean,
    hasActive: Boolean,
    speedHistory: List<Long>,
    onToggleCollapse: () -> Unit,
    onTogglePauseAll: () -> Unit,
    onToggleDialMode: () -> Unit
) {
    // The engine reports bytes/second; display decimal megabytes per second (MB/s).
    val speedMBps = speedBps.coerceAtLeast(0L) / 1_000_000.0
    val peakMBps = peakBps.coerceAtLeast(0L) / 1_000_000.0
    val scaleBasis = maxOf(speedMBps, peakMBps)
    val gaugeMaxMBps = when {
        scaleBasis > 100.0 -> 125.0
        scaleBasis > 50.0 -> 62.5
        scaleBasis > 22.5 -> 31.25
        scaleBasis > 2.5 -> 12.5
        else -> 3.125
    }
    val fraction = (speedMBps / gaugeMaxMBps).toFloat().coerceIn(0f, 1f)
    val animatedFraction by animateFloatAsState(
        targetValue = fraction,
        animationSpec = tween(durationMillis = 420),
        label = "ookla_style_speed_fraction"
    )
    val flipTargetRotation = remember {
        mutableFloatStateOf(if (showConnectionMap) 180f else 0f)
    }
    val flipRotation by animateFloatAsState(
        targetValue = flipTargetRotation.floatValue,
        animationSpec = tween(durationMillis = 520),
        label = "speed_indicator_card_flip"
    )
    val normalizedRotation = ((flipRotation % 360f) + 360f) % 360f
    val isBackFaceVisible = normalizedRotation >= 90f && normalizedRotation <= 270f
    val displayedSpeed = String.format(java.util.Locale.US, "%.2f", speedMBps)
    val displayedPeak = String.format(java.util.Locale.US, "%.2f", peakMBps)
    val activeDotTransition = rememberInfiniteTransition(label = "thread_map_active_dot")
    val activeDotAlpha by activeDotTransition.animateFloat(
        initialValue = 0.25f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 520),
            repeatMode = RepeatMode.Reverse
        ),
        label = "thread_map_active_dot_alpha"
    )
    val activeDotScale by activeDotTransition.animateFloat(
        initialValue = 0.82f,
        targetValue = 1.18f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 520),
            repeatMode = RepeatMode.Reverse
        ),
        label = "thread_map_active_dot_scale"
    )
    val safeMaxThreads = maxThreads.coerceAtLeast(1)
    val activeMapCells = (
        (activeThreads.coerceAtLeast(0).toLong() * 256L + safeMaxThreads.toLong() - 1L) /
            safeMaxThreads.toLong()
    ).toInt().coerceIn(0, 256)

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 14.dp, vertical = 6.dp)
            .height(188.dp)
            .pointerInput(showConnectionMap) {
                detectTapGestures { offset ->
                    val touchesRightHalf = offset.x >= size.width / 2f
                    // Every tap on the indicator flips the card; pause controls live elsewhere.
                    flipTargetRotation.floatValue += if (touchesRightHalf) 180f else -180f
                    onToggleDialMode()
                }
            }
    ) {
        // Front face: the complete card surface rotates, including its background and border.
        Surface(
            modifier = Modifier
                .fillMaxSize()
                .graphicsLayer {
                    rotationY = flipRotation
                    cameraDistance = 24f * density
                    alpha = if (isBackFaceVisible) 0f else 1f
                },
            shape = RoundedCornerShape(22.dp),
            color = Color(0xFF111111),
            border = BorderStroke(1.dp, Color(0xFF202020)),
            tonalElevation = 0.dp,
            shadowElevation = 0.dp
        ) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(horizontal = 14.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Box(
                        modifier = Modifier.size(width = 116.dp, height = 96.dp),
                        contentAlignment = Alignment.CenterStart
                    ) {
                        Canvas(modifier = Modifier.fillMaxSize()) {
                            val samples = maxOf(speedHistory.size, 24)
                            val values = if (speedHistory.isNotEmpty()) {
                                val peak = (speedHistory.maxOrNull() ?: 1L).coerceAtLeast(1L).toFloat()
                                speedHistory.takeLast(samples).map { it.toFloat() / peak }
                            } else {
                                (0 until samples).map { index ->
                                    0.38f + 0.22f * kotlin.math.sin(index * 0.48f)
                                }
                            }
                            val usableWidth = size.width - 4.dp.toPx()
                            val points = values.mapIndexed { index, value ->
                                val x = 2.dp.toPx() + usableWidth * index / (values.size - 1).coerceAtLeast(1)
                                val y = size.height * (0.78f - value.coerceIn(0f, 1f) * 0.48f)
                                Offset(x, y)
                            }
                            points.zipWithNext().forEachIndexed { index, (from, to) ->
                                val hue = index.toFloat() / (points.size - 1).coerceAtLeast(1)
                                val waveColor = androidx.compose.ui.graphics.lerp(
                                    Color(0xFF8A35FF),
                                    Color(0xFF24C8FF),
                                    hue
                                )
                                drawLine(
                                    color = waveColor.copy(alpha = 0.16f),
                                    start = from,
                                    end = to,
                                    strokeWidth = 12.dp.toPx(),
                                    cap = StrokeCap.Round
                                )
                                drawLine(
                                    color = waveColor.copy(alpha = 0.42f),
                                    start = from,
                                    end = to,
                                    strokeWidth = 6.dp.toPx(),
                                    cap = StrokeCap.Round
                                )
                                drawLine(
                                    color = waveColor,
                                    start = from,
                                    end = to,
                                    strokeWidth = 2.4.dp.toPx(),
                                    cap = StrokeCap.Round
                                )
                            }
                            points.lastOrNull()?.let { tip ->
                                drawCircle(
                                    color = Color(0xFF6B5CFF).copy(alpha = 0.28f),
                                    radius = 9.dp.toPx(),
                                    center = tip
                                )
                                drawCircle(
                                    color = Color(0xFF8BDEFF),
                                    radius = 3.dp.toPx(),
                                    center = tip
                                )
                            }
                        }
                        Icon(
                            imageVector = Icons.Default.Bolt,
                            contentDescription = "Live download speed",
                            tint = Color(0xFF9A78FF),
                            modifier = Modifier
                                .align(Alignment.CenterStart)
                                .padding(start = 2.dp)
                                .size(34.dp)
                        )
                    }

                    Column(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(1.dp)
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(7.dp)
                        ) {
                            Surface(
                                modifier = Modifier.size(30.dp),
                                shape = CircleShape,
                                color = Color.Transparent,
                                border = BorderStroke(1.5.dp, Color(0xFF24D9D0))
                            ) {
                                Box(
                                    modifier = Modifier.fillMaxSize(),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.ArrowDownward,
                                        contentDescription = "Download speed",
                                        tint = Color(0xFF24D9D0),
                                        modifier = Modifier.size(17.dp)
                                    )
                                }
                            }
                            Text(
                                text = "Download Speed",
                                color = Color(0xFFB5B5B8),
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Medium,
                                maxLines = 1
                            )
                            Spacer(Modifier.weight(1f))
                        }

                        Text(
                            text = displayedSpeed,
                            color = Color(0xFFF5F5F6),
                            fontSize = 42.sp,
                            lineHeight = 48.sp,
                            fontWeight = FontWeight.Light,
                            maxLines = 1
                        )
                        Text(
                            text = "Peak $displayedPeak MB/s",
                            color = Color(0xFF777A82),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1
                        )
                        Text(
                            text = "$activeThreads / $safeMaxThreads active threads",
                            color = Color(0xFF777A82),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1
                        )
                    }
                }

                Text(
                    text = "TAP CARD TO VIEW THREAD MAP",
                    modifier = Modifier.align(Alignment.End),
                    color = Color(0xFF626B78),
                    fontSize = 9.sp,
                    fontWeight = FontWeight.SemiBold
                )
            }

        }

        // Back face: its own complete card surface rotates with the thread map.
        Surface(
            modifier = Modifier
                .fillMaxSize()
                .graphicsLayer {
                    rotationY = flipRotation + 180f
                    cameraDistance = 24f * density
                    alpha = if (isBackFaceVisible) 1f else 0f
                },
            shape = RoundedCornerShape(22.dp),
            color = Color(0xFF111111),
            border = BorderStroke(1.dp, Color(0xFF202020)),
            tonalElevation = 0.dp,
            shadowElevation = 0.dp
        ) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(horizontal = 14.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "THREAD MAP",
                        color = Color(0xFFB5B5B8),
                        fontSize = 16.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(7.dp)
                                .graphicsLayer {
                                    alpha = activeDotAlpha
                                    scaleX = activeDotScale
                                    scaleY = activeDotScale
                                }
                                .clip(CircleShape)
                                .background(Color(0xFF24D9D0))
                        )
                        Text("Active", color = Color(0xFF8A929E), fontSize = 10.sp)
                        Box(
                            modifier = Modifier
                                .padding(start = 5.dp)
                                .size(7.dp)
                                .clip(CircleShape)
                                .background(Color(0xFF293140))
                        )
                        Text("Idle", color = Color(0xFF8A929E), fontSize = 10.sp)
                    }
                }

                Canvas(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(108.dp)
                ) {
                    val columns = 16
                    val rows = 16
                    val gap = 3.dp.toPx()
                    val cellWidth = (size.width - gap * (columns - 1)) / columns
                    val cellHeight = (size.height - gap * (rows - 1)) / rows
                    repeat(columns * rows) { index ->
                        val column = index % columns
                        val row = index / columns
                        drawRoundRect(
                            color = if (index < activeMapCells) Color(0xFF24D9D0) else Color(0xFF293140),
                            topLeft = Offset(
                                column * (cellWidth + gap),
                                row * (cellHeight + gap)
                            ),
                            size = Size(cellWidth, cellHeight),
                            cornerRadius = CornerRadius(2.dp.toPx(), 2.dp.toPx())
                        )
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "$activeThreads / $safeMaxThreads ACTIVE THREADS",
                        color = Color(0xFF8A929E),
                        fontSize = 10.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "TAP TO RETURN",
                        color = Color(0xFF626B78),
                        fontSize = 9.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }

        }
    }
}

'''
target.write_text(source[:start] + replacement + source[end:], encoding="utf-8")
print("Replaced the old vertical blue speedometer card with the horizontal dark Mbps indicator.")

def patch_file(path, replacements):
    target = Path(path)
    if not target.is_file():
        raise SystemExit(f"Required Android source file is missing: {path}")
    text = target.read_text(encoding="utf-8")
    for old, new, label in replacements:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: {label}: expected one anchor, found {count}")
        text = text.replace(old, new, 1)
        print(f"Applied {label}")
    target.write_text(text, encoding="utf-8")


# Aggregate the configured thread slots for all downloads currently running.
patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/DownloadsScreen.kt",
    [
        (
            "        state.activeThreadsTotal,\n        heroCollapsed,",
            "        state.activeThreadsTotal,\n"
            "        activeDownloads.sumOf { it.maxConnections.coerceAtLeast(1) },\n"
            "        heroCollapsed,",
            "recompose hero when thread capacity changes",
        ),
        (
            "            activeThreads = state.activeThreadsTotal,\n            collapsed = heroCollapsed,",
            "            activeThreads = state.activeThreadsTotal,\n"
            "            maxThreads = activeDownloads.sumOf { it.maxConnections.coerceAtLeast(1) }\n"
            "                .coerceAtLeast(state.settings.maxConnections.coerceAtLeast(1)),\n"
            "            collapsed = heroCollapsed,",
            "pass total configured capacity of active downloads",
        ),
    ],
)

patch_file(
    "android/app/src/main/java/com/hyperstream/downloadmanager/a2ui/A2uiProtocol.kt",
    [
        (
            "        activeThreads: Int,\n        collapsed: Boolean,",
            "        activeThreads: Int,\n        maxThreads: Int,\n        collapsed: Boolean,",
            "accept maximum thread capacity",
        ),
        (
            '                "activeThreads" to activeThreads,\n                "collapsed" to collapsed,',
            '                "activeThreads" to activeThreads,\n'
            '                "maxThreads" to maxThreads,\n'
            '                "collapsed" to collapsed,',
            "publish max thread capacity to renderer",
        ),
    ],
)

