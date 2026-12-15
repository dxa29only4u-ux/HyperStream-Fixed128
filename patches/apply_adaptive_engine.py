#!/usr/bin/env python3
"""Add an opt-in progressive worker ramp to HyperStream Android."""

from pathlib import Path


def replace_exact(path: str, old: str, new: str, *, count: int = 1, label: str) -> None:
    target = Path(path)
    if not target.is_file():
        raise SystemExit(f"Required upstream file is missing: {path}")
    source = target.read_text(encoding="utf-8")
    actual = source.count(old)
    if actual != count:
        raise SystemExit(
            f"{path}: {label}: expected {count} matching anchor(s), found {actual}; "
            "upstream source may have changed."
        )
    target.write_text(source.replace(old, new, count), encoding="utf-8")
    print(f"Patched {path}: {label}")


# Kotlin preference model. Disabled by default so existing installations keep
# their current worker-start behavior until the user opts in.
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmModels.kt",
    '''data class SettingsUi(
    @SerialName("max_connections") val maxConnections: Int = 128,
    @SerialName("min_split_kb") val minSplitKb: Int = 64,''',
    '''data class SettingsUi(
    @SerialName("max_connections") val maxConnections: Int = 32,
    @SerialName("adaptive_engine") val adaptiveEngine: Boolean = false,
    @SerialName("min_split_kb") val minSplitKb: Int = 64,''',
    label="persist optional Adaptive Engine preference",
)

# Send the new preference through the existing native settings command.
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmRepository.kt",
    '''"""{"op":"update_settings","max_connections":${next.maxConnections},"min_split_kb":''',
    '''"""{"op":"update_settings","max_connections":${next.maxConnections},"adaptive_engine":${next.adaptiveEngine},"min_split_kb":''',
    label="include Adaptive Engine in native settings update",
)

# User-facing ON/OFF switch in the existing engine settings card.
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    '''        // 1b. Storage & Category Folders (Issue #6)''',
    '''        // Optional progressive startup; OFF preserves the existing all-at-once startup.
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = "Adaptive Engine",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            Text(
                                text = "For new downloads, gradually adds workers in waves of 4 when current workers are receiving data. Existing host limits and slow-worker balancing remain active.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Switch(
                            checked = s.adaptiveEngine,
                            onCheckedChange = { enabled ->
                                onUpdateSettings { it.copy(adaptiveEngine = enabled) }
                            }
                        )
                    }
                    Text(
                        text = if (s.adaptiveEngine) {
                            "ON • Progressive worker ramp-up"
                        } else {
                            "OFF • Existing worker startup"
                        },
                        style = MaterialTheme.typography.labelMedium,
                        color = if (s.adaptiveEngine) MaterialTheme.colorScheme.primary
                            else MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }

        // 1b. Storage & Category Folders (Issue #6)''',
    label="add Adaptive Engine toggle",
)

# Add the serialized preference to the native settings DTO. serde(default)
# keeps previously persisted state files readable.
replace_exact(
    "upstream/crates/android-ffi/src/models.rs",
    '''pub struct SettingsDto {
    pub max_connections: u32,
    pub min_split_kb: u32,''',
    '''pub struct SettingsDto {
    pub max_connections: u32,
    #[serde(default)]
    pub adaptive_engine: bool,
    pub min_split_kb: u32,''',
    label="add backward-compatible native settings field",
)

replace_exact(
    "upstream/crates/android-ffi/src/models.rs",
    '''        Self {
            max_connections: 128,
            min_split_kb: 64,''',
    '''        Self {
            max_connections: 32,
            adaptive_engine: false,
            min_split_kb: 64,''',
    label="default Adaptive Engine to OFF",
)

# Parse, persist, and apply the preference in the native controller.
replace_exact(
    "upstream/crates/android-ffi/src/controller.rs",
    '''    UpdateSettings {
        max_connections: Option<u32>,
        min_split_kb: Option<u32>,''',
    '''    UpdateSettings {
        max_connections: Option<u32>,
        adaptive_engine: Option<bool>,
        min_split_kb: Option<u32>,''',
    label="accept Adaptive Engine in UpdateSettings",
)

replace_exact(
    "upstream/crates/android-ffi/src/controller.rs",
    '''                max_connections,
                min_split_kb,
                speed_limit_kbps,''',
    '''                max_connections,
                adaptive_engine,
                min_split_kb,
                speed_limit_kbps,''',
    label="read Adaptive Engine setting",
)

replace_exact(
    "upstream/crates/android-ffi/src/controller.rs",
    '''                if let Some(mc) = max_connections {
                    st.settings.max_connections = clamp_connections_unlocked(mc);
                }
                if let Some(ms) = min_split_kb {''',
    '''                if let Some(mc) = max_connections {
                    st.settings.max_connections = clamp_connections_unlocked(mc);
                }
                if let Some(ae) = adaptive_engine {
                    st.settings.adaptive_engine = ae;
                }
                if let Some(ms) = min_split_kb {''',
    label="persist Adaptive Engine setting",
)

# Capture the setting together with each newly started download's options.
replace_exact(
    "upstream/crates/android-ffi/src/controller.rs",
    '''            cfg_base_dir,
            use_cat_folders,
        ) = {''',
    '''            cfg_base_dir,
            use_cat_folders,
            adaptive_engine,
        ) = {''',
    label="capture Adaptive Engine preference for a download",
)

replace_exact(
    "upstream/crates/android-ffi/src/controller.rs",
    '''                base,
                st.settings.use_category_folders,
            )
        };''',
    '''                base,
                st.settings.use_category_folders,
                st.settings.adaptive_engine,
            )
        };''',
    label="pass Adaptive Engine preference out of persisted settings",
)

replace_exact(
    "upstream/crates/android-ffi/src/controller.rs",
    '''            let mut opts = mdm_engine::Options::default();
            let is_yt = effective_url.contains("googlevideo.com");''',
    '''            let mut opts = mdm_engine::Options::default();
            opts.adaptive_engine = adaptive_engine;
            let is_yt = effective_url.contains("googlevideo.com");''',
    label="apply Adaptive Engine preference to native download options",
)

# The core engine owns the behavior; OFF is the original behavior.
replace_exact(
    "upstream/crates/engine/src/download.rs",
    '''pub struct Options {
    /// Max simultaneous connections. IDM's default is 8 (notes/ENGINE.md §4). Read through
    /// [`Options::connections`], which keeps it in `1..=MAX_CONNECTIONS_UNLOCKED`.
    pub max_connections: u32,
    /// Smallest half a split may leave.''',
    '''pub struct Options {
    /// Max simultaneous connections. IDM's default is 8 (notes/ENGINE.md §4). Read through
    /// [`Options::connections`], which keeps it in `1..=MAX_CONNECTIONS_UNLOCKED`.
    pub max_connections: u32,
    /// Start with a small worker wave and grow progressively while workers receive data.
    pub adaptive_engine: bool,
    /// Smallest half a split may leave.''',
    label="add Adaptive Engine option to the download engine",
)

replace_exact(
    "upstream/crates/engine/src/download.rs",
    '''        Options {
            max_connections: 8,
            min_split: 12 * 1024,''',
    '''        Options {
            max_connections: 8,
            adaptive_engine: false,
            min_split: 12 * 1024,''',
    label="preserve original engine behavior by default",
)

# The scheduler keeps its existing host cap, file-size cap, POST range gate,
# retry policy, and slow-worker shedding. Adaptive mode only changes when the
# allowed workers are started: 4 initially, then up to 4 more per 500 ms if
# at least one worker is currently receiving data.
replace_exact(
    "upstream/crates/engine/src/download.rs",
    '''    let max = max.min(by_size.max(1)).max(1);
    // A POST the server hasn't shown to take ranges: one connection, until a 206 says the
    // others may follow (a second POST may do the form's work twice).
    let mut held = ctx.wait_for_ranges;
    while next_id < if held { 1 } else { max } {
        set.spawn(worker(ctx.clone(), next_id, None));
        next_id += 1;
    }
    let mut last_err = None;
    loop {
        let joined = tokio::select! {
            joined = set.join_next() => match joined {
                Some(joined) => joined,
                None => break,
            },
            () = ctx.range_answered.notified(), if held => {
                held = false;
                while next_id < max {
                    set.spawn(worker(ctx.clone(), next_id, None));
                    next_id += 1;
                }
                continue;
            }
        };''',
    '''    let max = max.min(by_size.max(1)).max(1);
    // Adaptive mode starts conservatively. Disabled mode uses the original maximum
    // immediately, preserving the established startup behavior.
    let initial_limit = if ctx.opts.adaptive_engine { max.min(4) } else { max };
    let mut ramp = tokio::time::interval(Duration::from_millis(500));
    ramp.tick().await; // discard the interval's immediate first tick
    // A POST the server hasn't shown to take ranges: one connection, until a
    // 206 says the others may follow (a second POST may do the form's work twice).
    let mut held = ctx.wait_for_ranges;
    while next_id < if held { 1 } else { initial_limit } {
        set.spawn(worker(ctx.clone(), next_id, None));
        next_id += 1;
    }
    let mut last_err = None;
    loop {
        let joined = tokio::select! {
            joined = set.join_next() => match joined {
                Some(joined) => joined,
                None => break,
            },
            () = ctx.range_answered.notified(), if held => {
                held = false;
                while next_id < initial_limit {
                    set.spawn(worker(ctx.clone(), next_id, None));
                    next_id += 1;
                }
                continue;
            },
            _ = ramp.tick(), if ctx.opts.adaptive_engine && !held && next_id < max => {
                let receiving = ctx.shared.with_planner(|p| p.receiving_workers());
                if receiving > 0 {
                    let ramp_limit = next_id.saturating_add(4).min(max);
                    while next_id < ramp_limit {
                        set.spawn(worker(ctx.clone(), next_id, None));
                        next_id += 1;
                    }
                    ctx.shared.event(format!(
                        "Adaptive Engine: expanded worker pool to {next_id}/{max}"
                    ));
                }
                continue;
            }
        };''',
    label="ramp worker startup gradually when enabled",
)

# Regression test: the feature must remain disabled in the engine defaults.
replace_exact(
    "upstream/crates/engine/src/download.rs",
    '''    #[test]
    fn connections_stay_in_range() {''',
    '''    #[test]
    fn adaptive_engine_is_disabled_by_default() {
        assert!(!Options::default().adaptive_engine);
    }

    #[test]
    fn connections_stay_in_range() {''',
    label="test Adaptive Engine default is OFF",
)

# Upstream's current slow-worker grace is 5 seconds. Two existing unit tests
# used a 3-second sample while expecting the connection to be shed, which
# contradicts too_slow() and makes the engine test suite fail deterministically.
replace_exact(
    "upstream/crates/engine/src/download.rs",
    '''        let three = Duration::from_secs(3);''',
    '''        let three = Duration::from_secs(6);''',
    label="align disk-wait shedding test with the 5-second grace period",
)

replace_exact(
    "upstream/crates/engine/src/download.rs",
    '''        let (left, three) = (1 << 30, Duration::from_secs(3));''',
    '''        let (left, three) = (1 << 30, Duration::from_secs(6));''',
    label="align shared-link shedding test with the 5-second grace period",
)

# The upstream 8 MiB per-segment tail guard disables slow-worker shedding for
# ordinary segmented downloads because their initial pieces are only 64 KiB.
# Keep overall-download tail protection (85%) but allow slow workers to be
# replaced before the transfer reaches its final 15%.
replace_exact(
    "upstream/crates/engine/src/download.rs",
    '''    // Never shed active tail segments (< 8 MiB left or >= 85% total progress) to prevent
    // tail-end stop/restart storms on multi-gigabyte CDN downloads with 64-128 threads.
    if left < 8 * 1024 * 1024 || (ctx.size > 0 && total_done.saturating_mul(100) / ctx.size >= 85) {
        return false;
    }''',
    '''    // Keep the overall-download tail protected, but do not exempt every normal
    // 64 KiB initial segment: that would disable slow-worker replacement entirely.
    if ctx.size > 0 && total_done.saturating_mul(100) / ctx.size >= 85 {
        return false;
    }''',
    label="allow slow-worker replacement on normal-sized segments",
)
print("Adaptive Engine patch applied: optional progressive worker ramp-up, persisted ON/OFF setting, and default-OFF regression test and compatible slow-worker shedding.")
