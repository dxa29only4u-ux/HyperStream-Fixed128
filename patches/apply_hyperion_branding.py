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
    def replace_string_literal(match: re.Match[str]) -> str:
        # Keep Kotlin interpolation expressions and identifiers intact:
        # "Creator: ${HyperStreamCredits.CREATOR_NAME}" must still reference
        # the upstream HyperStreamCredits object.
        return re.sub(
            r'(\$\{[^}]*\}|\$[A-Za-z_][A-Za-z0-9_]*)|HyperStream',
            lambda part: part.group(1) if part.group(1) is not None else "Hyperion",
            match.group(0),
        )

    updated = re.sub(
        r'"(?:\\.|[^"\\])*"',
        replace_string_literal,
        source,
    )
    if updated == source:
        raise SystemExit(f"{path}: no HyperStream strings found")
    target.write_text(updated, encoding="utf-8")
    print(f"Rebranded visible strings in {path}")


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

# Give Hyperion a distinct Android package so it installs alongside HyperStream.
# Keep the Kotlin namespace unchanged for JNI and existing source package references.
replace_exact(
    "android/app/build.gradle.kts",
    'applicationId = "com.hyperstream.downloadmanager"',
    'applicationId = "com.hyperion.downloadmanager"',
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/shizuku/ShizukuManager.kt",
    'private val packageName: String = "com.hyperstream.downloadmanager",',
    'private val packageName: String = "com.hyperion.downloadmanager",',
)

# The service's two notification strings are handled separately to avoid
# changing its Kotlin class name or notification action identifiers.
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/service/HyperStreamDownloadService.kt",
    '"HyperStream 256-Worker Engine Ready"',
    '"Hyperion Download Service Ready"',
    expected=2,
)

for path in [
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/MainActivity.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/CreditsScreen.kt",
    "android/app/src/main/java/com/hyperstream/downloadmanager/updater/ApkSelfUpdater.kt",
]:
    rebrand_visible_strings(path)

replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/CreditsScreen.kt",
    '"https://github.com/djsusmith/hyperstream-android"',
    '"https://github.com/dxa29only4u-ux/Hyperion"',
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

repo_assets = Path("../assets")
res = Path("android/app/src/main/res")

# Use the supplied raster artwork directly. Do not approximate the mark with
# vector paths: the bitmap is the authoritative launcher artwork.
logo_source = repo_assets / "hyperion-logo.webp"
if not logo_source.is_file():
    raise SystemExit(f"Missing supplied Hyperion logo image: {logo_source}")

logo_drawable = res / "drawable-nodpi/hyperion_logo.webp"
logo_drawable.parent.mkdir(parents=True, exist_ok=True)
logo_drawable.write_bytes(logo_source.read_bytes())
print(f"Installed supplied logo bitmap: {logo_drawable}")

# Provide bitmap fallbacks for launchers that do not load adaptive icons.
for icon_name in ("ic_launcher", "ic_launcher_round"):
    fallback = res / f"mipmap-nodpi/{icon_name}.webp"
    fallback.parent.mkdir(parents=True, exist_ok=True)
    fallback.write_bytes(logo_source.read_bytes())
    print(f"Installed {fallback}")

targets = {
    repo_assets / "hyperion-foreground.xml": res / "drawable/ic_launcher_foreground.xml",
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

print("Hyperion branding applied using the supplied launcher image.")
