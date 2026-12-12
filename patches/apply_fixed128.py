#!/usr/bin/env python3
"""Apply the experimental configured-connection override to HyperStream's engine."""

from pathlib import Path

target = Path("upstream/crates/engine/src/download.rs")
source = target.read_text(encoding="utf-8")

anchor = "const INITIAL_PIECE: u64 = 64 * 1024;\n"
constant = (
    anchor
    + "/// Experimental: ignore learned per-host connection caps. Servers may reject excess requests.\n"
    + "const FORCE_CONFIGURED_CONNECTIONS: bool = true;\n"
)
old_scheduler = "let max = learned.map_or(wanted, |c| c.min(wanted));"
new_scheduler = """let max = if FORCE_CONFIGURED_CONNECTIONS {
        wanted
    } else {
        learned.map_or(wanted, |c| c.min(wanted))
    };"""

if "const FORCE_CONFIGURED_CONNECTIONS: bool" in source:
    raise SystemExit("Patch already appears to be applied; refusing to modify the source twice.")
if source.count(anchor) != 1:
    raise SystemExit("Expected INITIAL_PIECE anchor exactly once; upstream source may have changed.")
if source.count(old_scheduler) != 1:
    raise SystemExit("Expected scheduler expression exactly once; upstream source may have changed.")

source = source.replace(anchor, constant, 1)
source = source.replace(old_scheduler, new_scheduler, 1)
target.write_text(source, encoding="utf-8")
print(f"Applied Fixed128 scheduler override to {target}")
