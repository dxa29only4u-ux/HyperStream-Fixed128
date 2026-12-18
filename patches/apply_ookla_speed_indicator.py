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
    val waveMotion by activeDotTransition.animateFloat(
        initialValue = 0f,
        targetValue = 6.28318f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 2800),
            repeatMode = RepeatMode.Restart
        ),
        label = "front_speed_wave_motion"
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
                    .padding(horizontal = 18.dp, vertical = 12.dp),
                verticalArrangement = Arrangement.SpaceBetween
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(14.dp)
                ) {
                    Canvas(
                        modifier = Modifier.size(width = 54.dp, height = 58.dp)
                    ) {
                        val lightning = androidx.compose.ui.graphics.Path().apply {
                            moveTo(size.width * 0.62f, size.height * 0.02f)
                            lineTo(size.width * 0.22f, size.height * 0.55f)
                            quadraticTo(
                                size.width * 0.18f, size.height * 0.62f,
                                size.width * 0.29f, size.height * 0.62f
                            )
                            lineTo(size.width * 0.47f, size.height * 0.62f)
                            lineTo(size.width * 0.37f, size.height * 0.98f)
                            lineTo(size.width * 0.80f, size.height * 0.37f)
                            quadraticTo(
                                size.width * 0.84f, size.height * 0.31f,
                                size.width * 0.73f, size.height * 0.31f
                            )
                            lineTo(size.width * 0.54f, size.height * 0.31f)
                            close()
                        }
                        // One restrained halo pass, followed by the crisp violet bolt.
                        drawPath(
                            path = lightning,
                            color = Color(0xFF9A5CFF).copy(alpha = 0.30f),
                            style = Stroke(width = 11.dp.toPx(), cap = StrokeCap.Round)
                        )
                        drawPath(
                            path = lightning,
                            brush = Brush.linearGradient(
                                colors = listOf(
                                    Color(0xFFD4B5FF),
                                    Color(0xFF9A55FF),
                                    Color(0xFF713BFF)
                                ),
                                start = Offset(0f, 0f),
                                end = Offset(size.width, size.height)
                            )
                        )
                    }

                    Column(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy((-2).dp)
                    ) {
                        Text(
                            text = displayedSpeed,
                            color = Color(0xFFE7E5FF),
                            fontSize = 39.sp,
                            lineHeight = 42.sp,
                            fontWeight = FontWeight.SemiBold,
                            maxLines = 1
                        )
                        Text(
                            text = "MB/s",
                            color = Color(0xFFB4AED8),
                            fontSize = 17.sp,
                            lineHeight = 20.sp,
                            fontWeight = FontWeight.Medium
                        )
                    }
                }

                Canvas(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(66.dp)
                ) {
                    val sampleCount = maxOf(speedHistory.size, 36)
                    val normalizedHistory = if (speedHistory.isNotEmpty()) {
                        val peak = (speedHistory.maxOrNull() ?: 1L)
                            .coerceAtLeast(1L)
                            .toFloat()
                        speedHistory.takeLast(sampleCount).map { it.toFloat() / peak }
                    } else {
                        (0 until sampleCount).map { index ->
                            0.42f + 0.28f * kotlin.math.sin(index * 0.34f)
                        }
                    }

                    val leftInset = 1.dp.toPx()
                    val plotWidth = size.width - leftInset * 2f
                    val baseline = size.height * 0.91f
                    val points = normalizedHistory.mapIndexed { index, value ->
                        val x = leftInset + plotWidth * index /
                            (normalizedHistory.size - 1).coerceAtLeast(1)
                        val organicMotion = kotlin.math.sin(index * 0.31f + waveMotion) * 1.4f
                        val y = baseline -
                            value.coerceIn(0.04f, 1f) * size.height * 0.72f +
                            organicMotion
                        Offset(x, y)
                    }

                    if (points.size > 1) {
                        val smoothCurve = androidx.compose.ui.graphics.Path().apply {
                            moveTo(points.first().x, points.first().y)
                            for (index in 0 until points.lastIndex) {
                                val previous = points[(index - 1).coerceAtLeast(0)]
                                val current = points[index]
                                val next = points[index + 1]
                                val afterNext = points[(index + 2).coerceAtMost(points.lastIndex)]
                                val controlOneX = current.x + (next.x - previous.x) / 6f
                                val controlOneY = current.y + (next.y - previous.y) / 6f
                                val controlTwoX = next.x - (afterNext.x - current.x) / 6f
                                val controlTwoY = next.y - (afterNext.y - current.y) / 6f
                                cubicTo(
                                    controlOneX, controlOneY,
                                    controlTwoX, controlTwoY,
                                    next.x, next.y
                                )
                            }
                        }

                        val areaFill = androidx.compose.ui.graphics.Path().apply {
                            moveTo(points.first().x, baseline)
                            lineTo(points.first().x, points.first().y)
                            addPath(smoothCurve)
                            lineTo(points.last().x, baseline)
                            close()
                        }
                        drawPath(
                            path = areaFill,
                            brush = Brush.verticalGradient(
                                colors = listOf(
                                    Color(0x665B35C9),
                                    Color(0x2A48238F),
                                    Color.Transparent
                                ),
                                startY = 0f,
                                endY = size.height
                            )
                        )

                        // A single soft halo keeps the wave luminous without stacked segment strokes.
                        drawPath(
                            path = smoothCurve,
                            color = Color(0xFF8B4DFF).copy(alpha = 0.24f),
                            style = Stroke(width = 9.dp.toPx(), cap = StrokeCap.Round)
                        )
                        drawPath(
                            path = smoothCurve,
                            brush = Brush.horizontalGradient(
                                colors = listOf(
                                    Color(0xFF8B43FF),
                                    Color(0xFF7356FF),
                                    Color(0xFF3F9BFF)
                                ),
                                startX = 0f,
                                endX = size.width
                            ),
                            style = Stroke(width = 2.5.dp.toPx(), cap = StrokeCap.Round)
                        )
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End
                ) {
                    Text(
                        text = "TAP TO VIEW THREAD MAP",
                        color = Color(0xFF626B78),
                        fontSize = 8.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                }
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

