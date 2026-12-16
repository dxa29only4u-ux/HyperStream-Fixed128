from pathlib import Path

target = Path("android/app/src/main/java/com/hyperstream/downloadmanager/a2ui/A2uiRenderer.kt")
source = target.read_text(encoding="utf-8")

download_icon_import = "import androidx.compose.material.icons.filled.ArrowDownward" + chr(10)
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
    // The engine reports bytes/second; the dashboard presents network speed in decimal Mbps.
    val speedMbps = speedBps.coerceAtLeast(0L) * 8.0 / 1_000_000.0
    val peakMbps = peakBps.coerceAtLeast(0L) * 8.0 / 1_000_000.0
    val scaleBasis = maxOf(speedMbps, peakMbps)
    val gaugeMaxMbps = when {
        scaleBasis > 800.0 -> 1000.0
        scaleBasis > 400.0 -> 500.0
        scaleBasis > 180.0 -> 250.0
        scaleBasis > 20.0 -> 100.0
        else -> 25.0
    }
    val fraction = (speedMbps / gaugeMaxMbps).toFloat().coerceIn(0f, 1f)
    val animatedFraction by animateFloatAsState(
        targetValue = fraction,
        animationSpec = tween(durationMillis = 420),
        label = "ookla_style_speed_fraction"
    )
    val displayedSpeed = String.format(java.util.Locale.US, "%.2f", speedMbps)
    val displayedPeak = String.format(java.util.Locale.US, "%.2f", peakMbps)

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 14.dp, vertical = 6.dp),
        shape = RoundedCornerShape(22.dp),
        color = Color(0xFF111111),
        border = BorderStroke(1.dp, Color(0xFF202020)),
        tonalElevation = 0.dp,
        shadowElevation = 0.dp
    ) {
        Column(
            modifier = Modifier.padding(start = 14.dp, end = 14.dp, top = 10.dp, bottom = 10.dp),
            verticalArrangement = Arrangement.spacedBy(7.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                if (!collapsed && !showConnectionMap) {
                    Box(
                        modifier = Modifier
                            .size(width = 116.dp, height = 106.dp)
                            .clickable(onClick = onToggleDialMode),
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

                            // Deep violet inactive track, matching the reference dial.
                            drawArc(
                                color = Color(0xFF29263F),
                                startAngle = startAngle,
                                sweepAngle = sweep,
                                useCenter = false,
                                topLeft = topLeft,
                                size = arcSize,
                                style = Stroke(width = stroke, cap = StrokeCap.Butt)
                            )

                            val activeSweep = sweep * animatedFraction
                            if (animatedFraction > 0.002f) {
                                // Layered translucent strokes create a soft neon halo without
                                // blurring the crisp edge of the live speed arc.
                                drawArc(
                                    color = Color(0xFF24DDE7).copy(alpha = 0.075f),
                                    startAngle = startAngle,
                                    sweepAngle = activeSweep,
                                    useCenter = false,
                                    topLeft = topLeft,
                                    size = arcSize,
                                    style = Stroke(width = 26.dp.toPx(), cap = StrokeCap.Butt)
                                )
                                drawArc(
                                    color = Color(0xFF20D9E8).copy(alpha = 0.13f),
                                    startAngle = startAngle,
                                    sweepAngle = activeSweep,
                                    useCenter = false,
                                    topLeft = topLeft,
                                    size = arcSize,
                                    style = Stroke(width = 18.dp.toPx(), cap = StrokeCap.Butt)
                                )
                                drawArc(
                                    color = Color(0xFF20D9E8).copy(alpha = 0.22f),
                                    startAngle = startAngle,
                                    sweepAngle = activeSweep,
                                    useCenter = false,
                                    topLeft = topLeft,
                                    size = arcSize,
                                    style = Stroke(width = 12.dp.toPx(), cap = StrokeCap.Butt)
                                )
                                drawArc(
                                    brush = Brush.linearGradient(
                                        colors = listOf(
                                            Color(0xFF42F0E2),
                                            Color(0xFF19CBE9),
                                            Color(0xFF168FE8)
                                        ),
                                        start = Offset(center.x - diameter * 0.36f, center.y + diameter * 0.36f),
                                        end = Offset(center.x - diameter * 0.36f, center.y - diameter * 0.36f)
                                    ),
                                    startAngle = startAngle,
                                    sweepAngle = activeSweep,
                                    useCenter = false,
                                    topLeft = topLeft,
                                    size = arcSize,
                                    style = Stroke(width = stroke, cap = StrokeCap.Butt)
                                )
                            }

                            // The needle lands on the live arc tip and carries a subtle glow.
                            val needleAngle = (startAngle + activeSweep) * PI / 180.0
                            val needleLength = diameter * 0.34f
                            val tip = Offset(
                                center.x + (cos(needleAngle) * needleLength).toFloat(),
                                center.y + (sin(needleAngle) * needleLength).toFloat()
                            )
                            drawLine(
                                color = Color(0xFFB9F5F4).copy(alpha = 0.12f),
                                start = center,
                                end = tip,
                                strokeWidth = 13.dp.toPx(),
                                cap = StrokeCap.Round
                            )
                            drawLine(
                                color = Color(0xFFBFC5D0).copy(alpha = 0.32f),
                                start = center,
                                end = tip,
                                strokeWidth = 8.dp.toPx(),
                                cap = StrokeCap.Round
                            )
                            drawLine(
                                brush = Brush.linearGradient(
                                    colors = listOf(Color(0xFFDDE5EE), Color(0xFF7D8794), Color(0xFF343B46)),
                                    start = tip,
                                    end = center
                                ),
                                start = center,
                                end = tip,
                                strokeWidth = 4.5.dp.toPx(),
                                cap = StrokeCap.Butt
                            )
                            // Small illuminated hub at the pivot.
                            drawCircle(Color(0xFF20DDE7).copy(alpha = 0.22f), radius = 10.dp.toPx(), center = center)
                            drawCircle(Color(0xFFE8EDF4), radius = 5.dp.toPx(), center = center)
                            drawCircle(Color(0xFF8D98A8), radius = 2.dp.toPx(), center = center)
                        }
                    }
                } else if (showConnectionMap && !collapsed) {
                    Box(
                        modifier = Modifier
                            .size(width = 116.dp, height = 106.dp)
                            .clickable(onClick = onToggleDialMode),
                        contentAlignment = Alignment.Center
                    ) {
                        Canvas(modifier = Modifier.fillMaxSize()) {
                            val center = Offset(size.width / 2f, size.height / 2f)
                            drawCircle(
                                color = Color(0xFF343247),
                                radius = size.minDimension * 0.38f,
                                style = Stroke(width = 8.dp.toPx())
                            )
                            drawArc(
                                brush = Brush.sweepGradient(
                                    listOf(Color(0xFF20E6D2), Color(0xFF168BDF)),
                                    center
                                ),
                                startAngle = -90f,
                                sweepAngle = 360f * (activeThreads / maxThreads.toFloat()).coerceIn(0f, 1f),
                                useCenter = false,
                                style = Stroke(width = 8.dp.toPx(), cap = StrokeCap.Round)
                            )
                        }
                        Text(
                            text = activeThreads.toString(),
                            color = Color.White,
                            fontSize = 24.sp,
                            fontWeight = FontWeight.SemiBold
                        )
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
                            text = if (showConnectionMap) "Active Threads" else "Download Speed",
                            color = Color(0xFFB5B5B8),
                            fontSize = 18.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1
                        )
                        Spacer(Modifier.weight(1f))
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
                        Surface(
                            modifier = Modifier.size(28.dp).clickable(onClick = onToggleCollapse),
                            shape = CircleShape,
                            color = Color(0xFF202124)
                        ) {
                            Box(contentAlignment = Alignment.Center) {
                                Icon(
                                    imageVector = if (collapsed) Icons.Default.KeyboardArrowDown else Icons.Default.KeyboardArrowUp,
                                    contentDescription = if (collapsed) "Expand speed indicator" else "Collapse speed indicator",
                                    tint = Color(0xFFB9C0CA),
                                    modifier = Modifier.size(18.dp)
                                )
                            }
                        }
                    }

                    Text(
                        text = if (showConnectionMap) "$activeThreads / $maxThreads" else displayedSpeed,
                        color = Color(0xFFF5F5F6),
                        fontSize = 42.sp,
                        lineHeight = 48.sp,
                        fontWeight = FontWeight.Light,
                        maxLines = 1
                    )
                    Text(
                        text = if (showConnectionMap) "$maxThreads configured thread slots" else "Peak $displayedPeak Mbps",
                        color = Color(0xFF777A82),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium,
                        maxLines = 1
                    )
                    if (!showConnectionMap) {
                        Text(
                            text = "$activeThreads / $maxThreads active threads",
                            color = Color(0xFF777A82),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1
                        )
                    }
                }
            }

            // 256-cell thread utilization map, normalized to the configured capacity.
            val activeMapCells = (
                (activeThreads.coerceAtLeast(0).toLong() * 256L + maxThreads.toLong() - 1L) /
                    maxThreads.toLong()
            ).toInt().coerceIn(0, 256)
            Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "THREAD MAP",
                        color = Color(0xFF8A929E),
                        fontSize = 9.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(6.dp)
                                .clip(CircleShape)
                                .background(Color(0xFF24D9D0))
                        )
                        Text("Active", color = Color(0xFF8A929E), fontSize = 9.sp)
                        Box(
                            modifier = Modifier
                                .padding(start = 5.dp)
                                .size(6.dp)
                                .clip(CircleShape)
                                .background(Color(0xFF293140))
                        )
                        Text("Idle", color = Color(0xFF8A929E), fontSize = 9.sp)
                    }
                }
                Canvas(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(56.dp)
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

