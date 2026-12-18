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
    val threadUtilization = (activeThreads.coerceAtLeast(0).toFloat() / safeMaxThreads.toFloat()).coerceIn(0f, 1f)
    val animatedThreadUtilization by animateFloatAsState(
        targetValue = threadUtilization,
        animationSpec = tween(durationMillis = 650),
        label = "thread_utilization_progress"
    )
    val progressShimmer by activeDotTransition.animateFloat(
        initialValue = -0.35f,
        targetValue = 1.35f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1700),
            repeatMode = RepeatMode.Restart
        ),
        label = "thread_progress_shimmer"
    )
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
                    // Pause is controlled elsewhere; every tap on the card flips its face.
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
                        modifier = Modifier.size(width = 116.dp, height = 106.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Canvas(modifier = Modifier.fillMaxSize()) {
                            val diameter = size.minDimension * 0.88f
                            val topLeft = Offset(
                                (size.width - diameter) / 2f,
                                (size.height - diameter) / 2f
                            )
                            val arcSize = Size(diameter, diameter)
                            val center = Offset(
                                topLeft.x + diameter / 2f,
                                topLeft.y + diameter / 2f
                            )
                            val stroke = 8.dp.toPx()
                            val startAngle = 135f
                            val sweep = 270f

                            drawArc(
                                color = Color(0xFF343247),
                                startAngle = startAngle,
                                sweepAngle = sweep,
                                useCenter = false,
                                topLeft = topLeft,
                                size = arcSize,
                                style = Stroke(width = stroke, cap = StrokeCap.Butt)
                            )

                            if (animatedFraction > 0.002f) {
                                drawArc(
                                    brush = Brush.sweepGradient(
                                        colors = listOf(
                                            Color(0xFF20E6D2),
                                            Color(0xFF20C9EA),
                                            Color(0xFF168BDF),
                                            Color(0xFF20E6D2)
                                        ),
                                        center = center
                                    ),
                                    startAngle = startAngle,
                                    sweepAngle = sweep * animatedFraction,
                                    useCenter = false,
                                    topLeft = topLeft,
                                    size = arcSize,
                                    style = Stroke(width = stroke, cap = StrokeCap.Butt)
                                )
                            }

                            val needleAngle = (startAngle + sweep * animatedFraction) * PI / 180.0
                            val needleLength = diameter * 0.34f
                            val tip = Offset(
                                center.x + (cos(needleAngle) * needleLength).toFloat(),
                                center.y + (sin(needleAngle) * needleLength).toFloat()
                            )
                            drawLine(
                                color = Color(0xFFBFC5D0),
                                start = center,
                                end = tip,
                                strokeWidth = 4.dp.toPx(),
                                cap = StrokeCap.Round
                            )
                            drawCircle(Color(0xFFE8EDF4), radius = 5.dp.toPx(), center = center)
                            drawCircle(Color(0xFF8D98A8), radius = 2.dp.toPx(), center = center)
                        }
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
                    Surface(
                        modifier = Modifier.size(28.dp).clickable(onClick = onTogglePauseAll),
                        shape = CircleShape,
                        color = Color(0xFF202124)
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Icon(
                                imageVector = if (hasActive) Icons.Default.Pause else Icons.Default.PlayArrow,
                                contentDescription = if (hasActive) "Pause all downloads" else "Resume downloads",
                                tint = Color(0xFFB9C0CA),
                                modifier = Modifier.size(16.dp)
                            )
                        }
                    }
                }

                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            text = "THREAD UTILIZATION",
                            color = Color(0xFF8A929E),
                            fontSize = 10.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            text = "${(threadUtilization * 100f).toInt()}%",
                            color = Color(0xFF9C9BFF),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                    Canvas(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(18.dp)
                    ) {
                        val radius = CornerRadius(size.height / 2f, size.height / 2f)
                        drawRoundRect(
                            color = Color(0xFF25283A),
                            size = size,
                            cornerRadius = radius
                        )
                        val fillWidth = size.width * animatedThreadUtilization
                        if (fillWidth > 0f) {
                            drawRoundRect(
                                brush = Brush.horizontalGradient(
                                    colors = listOf(
                                        Color(0xFF4542A8),
                                        Color(0xFF7774F5),
                                        Color(0xFF38D7D0)
                                    ),
                                    startX = 0f,
                                    endX = maxOf(fillWidth, 1f)
                                ),
                                size = Size(fillWidth, size.height),
                                cornerRadius = radius
                            )
                            val shimmerCenter = size.width * progressShimmer
                            drawRoundRect(
                                brush = Brush.horizontalGradient(
                                    colors = listOf(
                                        Color.Transparent,
                                        Color(0x66FFFFFF),
                                        Color.Transparent
                                    ),
                                    startX = shimmerCenter - 44.dp.toPx(),
                                    endX = shimmerCenter + 44.dp.toPx()
                                ),
                                size = Size(fillWidth, size.height),
                                cornerRadius = radius
                            )
                        }
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "$activeThreads / $safeMaxThreads THREADS ACTIVE",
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

