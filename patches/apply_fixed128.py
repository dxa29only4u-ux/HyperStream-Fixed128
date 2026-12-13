#!/usr/bin/env python3
"""Apply the experimental Fixed128 policy to HyperStream Android source.

The patch requests 128 workers for every segmented transfer. Protocol safety is retained:
servers without byte ranges, unknown-size streams, and POSTs that have not proven range
support cannot safely be split into 128 independent requests.
"""

from pathlib import Path


def replace_exact(source: str, old: str, new: str, *, count: int, label: str) -> str:
    actual = source.count(old)
    if actual != count:
        raise SystemExit(
            f"{label}: expected {count} matching anchor(s), found {actual}; "
            "upstream source may have changed."
        )
    return source.replace(old, new, count)


def patch_file(path: str, replacements: list[tuple[str, str, int, str]]) -> None:
    target = Path(path)
    if not target.is_file():
        raise SystemExit(f"Required upstream file is missing: {path}")
    source = target.read_text(encoding="utf-8")
    for old, new, count, label in replacements:
        source = replace_exact(source, old, new, count=count, label=f"{path}: {label}")
    target.write_text(source, encoding="utf-8")
    print(f"Patched {path}")


engine = "upstream/crates/engine/src/download.rs"
patch_file(
    engine,
    [
        (
            "        Options {\n            max_connections: 8,\n            min_split: 12 * 1024,",
            "        Options {\n            max_connections: MAX_CONNECTIONS_UNLOCKED,\n            min_split: 1,",
            1,
            "default options",
        ),
        (
            "    pub fn connections(&self) -> u32 {\n"
            "        self.max_connections.clamp(1, MAX_CONNECTIONS_UNLOCKED)\n"
            "    }",
            "    pub fn connections(&self) -> u32 {\n"
            "        MAX_CONNECTIONS_UNLOCKED\n"
            "    }",
            1,
            "force connection count",
        ),
        (
            "Planner::new(size, opts.min_split)",
            "Planner::new(size, 1)",
            2,
            "fresh planner minimum split",
        ),
        (
            "Planner::resume(saved.size, opts.min_split, &saved.segments)",
            "Planner::resume(saved.size, 1, &saved.segments)",
            1,
            "resume planner minimum split",
        ),
        (
            "    // No more connections than the host is known to allow.\n"
            "    let host = ctx.target().url.host_str().unwrap_or(\"\").to_owned();\n"
            "    let learned = ctx.opts.host_limits.as_ref().and_then(|h| h.cap(&host));\n"
            "    let wanted = ctx.opts.connections();\n"
            "    if let Some(cap) = learned.filter(|c| *c < wanted) {\n"
            "        ctx.shared\n"
            "            .event(format!(\"{host} allows {cap} connection(s) (learned)\"));\n"
            "    }\n"
            "    let max = learned.map_or(wanted, |c| c.min(wanted));\n"
            "    // A small file starts with fewer connections (one per INITIAL_PIECE): opened all at once\n"
            "    // they would cut it into slivers and fetch some twice (benchmark 2026-10-30: 256 KiB took\n"
            "    // 13-19 requests; IDM, which ramps up in waves, took 4). Later splits still go down to\n"
            "    // `min_split` as connections free up.\n"
            "    let size = ctx.shared.with_planner(|p| p.size());\n"
            "    let by_size = u32::try_from(size.div_ceil(INITIAL_PIECE)).unwrap_or(u32::MAX);\n"
            "    let max = max.min(by_size.max(1)).max(1);",
            "    // Fixed128: ignore learned host caps and the small-file worker heuristic.\n"
            "    // Range support and the planner still determine whether parallel transfers are valid.\n"
            "    let max = MAX_CONNECTIONS_UNLOCKED;",
            1,
            "force scheduler worker count",
        ),
        (
            "        assert_eq!(with(0).connections(), 1);\n"
            "        assert_eq!(with(100).connections(), 100);\n"
            "        assert_eq!(with(5000).connections(), MAX_CONNECTIONS_UNLOCKED);",
            "        assert_eq!(with(0).connections(), MAX_CONNECTIONS_UNLOCKED);\n"
            "        assert_eq!(with(8).connections(), MAX_CONNECTIONS_UNLOCKED);\n"
            "        assert_eq!(with(32).connections(), MAX_CONNECTIONS_UNLOCKED);\n"
            "        assert_eq!(with(5000).connections(), MAX_CONNECTIONS_UNLOCKED);",
            1,
            "Fixed128 regression test",
        ),
    ],
)

models = "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmModels.kt"
patch_file(
    models,
    [
        (
            '@SerialName("max_connections") val maxConnections: Int = 32,',
            '@SerialName("max_connections") val maxConnections: Int = 128,',
            2,
            "model defaults",
        ),
    ],
)

repository = "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmRepository.kt"
patch_file(
    repository,
    [
        (
            "            _uiState.value = parsed.copy(settings = effectiveSettings)",
            "            _uiState.value = parsed.copy(settings = effectiveSettings.copy(maxConnections = 128))",
            1,
            "force displayed setting",
        ),
        (
            "                it.copy(maxConnections = it.maxConnections.coerceIn(1, 128))",
            "                it.copy(maxConnections = 128)",
            1,
            "force saved setting",
        ),
    ],
)

settings_screen = "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt"
patch_file(
    settings_screen,
    [
        (
            '                    Text("Default Connections per Download: ${s.maxConnections} / 128")\n'
            "                    Slider(\n"
            "                        value = s.maxConnections.toFloat(),\n"
            "                        onValueChange = { v -> onUpdateSettings { it.copy(maxConnections = v.toInt().coerceIn(1, 128)) } },\n"
            "                        valueRange = 1f..128f\n"
            "                    )",
            '                    Text("Connections per Download: 128 (forced)")\n'
            "                    Slider(\n"
            "                        value = 128f,\n"
            "                        onValueChange = {},\n"
            "                        valueRange = 1f..128f,\n"
            "                        enabled = false\n"
            "                    )",
            1,
            "fixed connection UI",
        ),
        (
            'text = "Min Split Size: ${s.minSplitKb} KB • Global Speed Cap: ${if (s.speedLimitKbps == 0L) "Unlimited" else "${s.speedLimitKbps} KB/s"}",',
            'text = "Split threshold: 1 byte (forced) • Global Speed Cap: ${if (s.speedLimitKbps == 0L) "Unlimited" else "${s.speedLimitKbps} KB/s"}",',
            1,
            "fixed split UI",
        ),
    ],
)

new_download = "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/NewDownloadSheet.kt"
patch_file(
    new_download,
    [
        (
            "    val connectionChoices = listOf(16, 32, 64, 128)",
            "    val connectionChoices = listOf(128)",
            1,
            "new download selector",
        ),
        (
            '                        text = "Connections",',
            '                        text = "Connections (fixed at 128)",',
            1,
            "new download label",
        ),
    ],
)

print("Fixed128 policy applied: 128 requested workers; protocol-correct single-stream fallbacks remain enabled.")
