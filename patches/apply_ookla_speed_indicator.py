from pathlib import Path

target = Path("android/app/src/main/java/com/hyperstream/downloadmanager/a2ui/A2uiRenderer.kt")
source = target.read_text(encoding="utf-8")

download_icon_import = "import androidx.compose.material.icons.filled.ArrowDownward" + chr(10)
if download_icon_import not in source:
    bolt_import = "import androidx.compose.material.icons.filled.Bolt" + chr(10)
    if source.count(bolt_import) != 1:
        raise SystemExit("Could not locate the Material icon import anchor.")
    source = source.replace(bolt_import, bolt_import + download_icon_import, 1)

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
                                sweepAngle = 360f * (activeThreads / 256f).coerceIn(0f, 1f),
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
                        text = if (showConnectionMap) "$activeThreads / 256" else displayedSpeed,
                        color = Color(0xFFF5F5F6),
                        fontSize = 42.sp,
                        lineHeight = 48.sp,
                        fontWeight = FontWeight.Light,
                        maxLines = 1
                    )
                    Text(
                        text = if (showConnectionMap) "Up to 256 threads per download" else "Peak $displayedPeak Mbps",
                        color = Color(0xFF777A82),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium,
                        maxLines = 1
                    )
                    if (!showConnectionMap) {
                        Text(
                            text = "$activeThreads active threads · up to 256 per download",
                            color = Color(0xFF777A82),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Medium,
                            maxLines = 1
                        )
                    }
                }
            }

            // Thin cyan speed-level strip, matching the reference indicator.
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(4.dp)
                    .clip(RoundedCornerShape(50))
                    .background(Color(0xFF293140))
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth(if (showConnectionMap) (activeThreads / 256f).coerceIn(0f, 1f) else animatedFraction)
                        .height(4.dp)
                        .background(
                            Brush.horizontalGradient(
                                listOf(Color(0xFF20E6D2), Color(0xFF159BDF))
                            )
                        )
                )
            }
        }
    }
}

'''
target.write_text(source[:start] + replacement + source[end:], encoding="utf-8")
print("Replaced the old vertical blue speedometer card with the horizontal dark Mbps indicator.")
