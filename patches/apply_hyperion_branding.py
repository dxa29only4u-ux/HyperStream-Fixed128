#!/usr/bin/env python3
"""Apply Hyperion branding and launcher resources to checked-out Android source."""

from pathlib import Path
import re


def replace_exact(path: str, old: str, new: str, expected: int = 1) -> None:
    target = Path(path)
    if not target.is_file():
        raise SystemExit(f"Required upstream file is missing: {path}")
    source = target.read_text(encoding="utf-8")
    count = source.count(old)
    if count != expected:
        raise SystemExit(
            f"{path}: expected {expected} occurrence(s) of {old!r}, found {count}; "
            "upstream source may have changed."
        )
    target.write_text(source.replace(old, new), encoding="utf-8")
    print(f"Updated {path}")


def rebrand_visible_strings(path: str) -> None:
    target = Path(path)
    if not target.is_file():
        raise SystemExit(f"Required upstream file is missing: {path}")
    source = target.read_text(encoding="utf-8")
    updated = re.sub(
        r'"(?:\\.|[^"\\])*"',
        lambda match: match.group(0).replace("HyperStream", "Hyperion"),
        source,
    )
    if updated == source:
        raise SystemExit(f"{path}: no HyperStream strings found")
    target.write_text(updated, encoding="utf-8")
    print(f"Rebranded visible strings in {path}")


# Android app name and share-sheet label.
replace_exact(
    "android/app/src/main/AndroidManifest.xml",
    'android:label="HyperStream"',
    'android:label="Hyperion"',
)
replace_exact(
    "android/app/src/main/AndroidManifest.xml",
    'android:label="Download with HyperStream"',
    'android:label="Download with Hyperion"',
)

# Only quoted UI strings are changed. Kotlin package/class identifiers and
# persistent keys remain stable so existing installations keep upgrading cleanly.
for path in [
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/service/HyperStreamDownloadService.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/MainActivity.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/CreditsScreen.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/updater/ApkSelfUpdater.kt",
]:
    rebrand_visible_strings(path)

replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/service/HyperStreamDownloadService.kt",
    '"Hyperion 128-Thread Engine Ready"',
    '"Hyperion Download Service Ready"',
    expected=2,
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/CreditsScreen.kt",
    '"https://github.com/djsusmith/hyperstream-android"',
    '"https://github.com/dxa29only4u-ux/HyperStream-Fixed128"',
)
replace_exact(
    "upstream/crates/android-ffi/src/models.rs",
    '"/storage/emulated/0/Download/HyperStream".to_string()',
    '"/storage/emulated/0/Download/Hyperion".to_string()',
)
replace_exact(
    "android/settings.gradle.kts",
    'rootProject.name = "HyperStream"',
    'rootProject.name = "Hyperion"',
)

# Selected geometric lightning mark: cyan -> electric blue -> restrained violet.
# Flat near-black background, with no glow or extra decoration.
repo_assets = Path("../assets")
res = Path("android/app/src/main/res")
targets = {
    repo_assets / "hyperion-foreground.xml": res / "drawable/ic_launcher_foreground.xml",
    repo_assets / "hyperion-background.xml": res / "drawable/ic_launcher_background.xml",
    repo_assets / "hyperion-adaptive-icon.xml": res / "mipmap-anydpi-v26/ic_launcher.xml",
}
for source, target in targets.items():
    if not source.is_file():
        raise SystemExit(f"Missing Hyperion brand asset: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Installed {target}")

round_icon = res / "mipmap-anydpi-v26/ic_launcher_round.xml"
round_icon.write_text(
    (repo_assets / "hyperion-adaptive-icon.xml").read_text(encoding="utf-8"),
    encoding="utf-8",
)

print("Hyperion app branding and launcher icon applied.")
