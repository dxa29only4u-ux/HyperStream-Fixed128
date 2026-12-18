from pathlib import Path

segment_path = Path("android/app/src/main/java/com/hyperstream/downloadmanager/ui/components/SegmentMapBar.kt")
segment_path.write_text("""package com.hyperstream.downloadmanager.ui.components

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import java.util.Locale

@Composable
fun SegmentMapBar(
    progress: Float,
    modifier: Modifier = Modifier
) {
    val targetProgress = progress.coerceIn(0f, 1f)
    val animatedProgress by animateFloatAsState(
        targetValue = targetProgress,
        animationSpec = tween(durationMillis = 550),
        label = "download_progress_fill"
    )
    val shimmerTransition = rememberInfiniteTransition(label = "download_progress_shimmer")
    val shimmerPosition by shimmerTransition.animateFloat(
        initialValue = -0.45f,
        targetValue = 1.45f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1450),
            repeatMode = RepeatMode.Restart
        ),
        label = "download_progress_shimmer_position"
    )

    val trackColor = MaterialTheme.colorScheme.surfaceVariant

    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(5.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(bottom = 1.dp),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = "DOWNLOAD PROGRESS",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = String.format(Locale.US, "%.0f%%", targetProgress * 100f),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.primary
            )
        }
        Canvas(
            modifier = Modifier
                .fillMaxWidth()
                .height(9.dp)
        ) {
            val radius = CornerRadius(size.height / 2f, size.height / 2f)
            drawRoundRect(
                color = trackColor,
                size = size,
                cornerRadius = radius
            )
            val fillWidth = size.width * animatedProgress
            if (fillWidth > 0f) {
                drawRoundRect(
                    brush = Brush.horizontalGradient(
                        colors = listOf(
                            Color(0xFF4945B5),
                            Color(0xFF7774F5),
                            Color(0xFF36D6CE)
                        ),
                        startX = 0f,
                        endX = fillWidth.coerceAtLeast(1f)
                    ),
                    size = Size(fillWidth, size.height),
                    cornerRadius = radius
                )
                val shimmerCenter = size.width * shimmerPosition
                drawRoundRect(
                    brush = Brush.horizontalGradient(
                        colors = listOf(
                            Color.Transparent,
                            Color(0x77FFFFFF),
                            Color.Transparent
                        ),
                        startX = shimmerCenter - 38.dp.toPx(),
                        endX = shimmerCenter + 38.dp.toPx()
                    ),
                    size = Size(fillWidth, size.height),
                    cornerRadius = radius
                )
            }
        }
    }
}
""", encoding="utf-8")

screen_path = Path("android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/DownloadsScreen.kt")
screen = screen_path.read_text(encoding="utf-8")
old_call = """                SegmentMapBar(
                    segments = item.segments,
                    maxConnections = item.maxConnections,
                    activeConnections = item.activeConnections
                )"""
new_call = """                SegmentMapBar(
                    progress = item.progressFraction
                )"""
if screen.count(old_call) != 1:
    raise SystemExit("Could not locate the single download-list Segmented Map call.")
screen_path.write_text(screen.replace(old_call, new_call, 1), encoding="utf-8")
print("Replaced only the per-download list Segmented Map with an animated progress bar.")
