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
            lambda part: part.group(1) if part.group(1) is not None else "HyprLoad",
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
    'android:label="HyprLoad"',
)
replace_exact(
    "android/app/src/main/AndroidManifest.xml",
    'android:label="Download with HyperStream"',
    'android:label="Download with HyprLoad"',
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
    ' "HyprLoad Download Service Ready" ',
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
    '"/storage/emulated/0/Download/HyprLoad".to_string()',
)
replace_exact(
    "android/settings.gradle.kts",
    'rootProject.name = "HyperStream"',
    'rootProject.name = "HyprLoad"',
)

repo_assets = Path("../assets")
res = Path("android/app/src/main/res")

# Use the newest uploaded HyprLoad icon as the single source of truth.
# The upload is kept untouched; Android square/round resources are generated
# from these original PNG bytes during the build.
source = repo_assets / "branding" / "app-icon" / "20261218_190342.png"
if not source.is_file():
    raise SystemExit(f"Missing latest uploaded HyprLoad icon: {source}")
image = source.read_bytes()

icon_sources = {
    "ic_launcher": image,
    "ic_launcher_round": image,
}
for icon_name, image in icon_sources.items():

    # Legacy launcher bitmap resources.
    for density in ("mipmap-nodpi", "mipmap-xxxhdpi"):
        target = res / density / f"{icon_name}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(image)
        print(f"Installed supplied PNG: {target}")

    # Adaptive-icon background uses the matching square/round source image.
    background_name = (
        "hyperion_launcher_background.png"
        if icon_name == "ic_launcher"
        else "hyperion_launcher_round_background.png"
    )
    background = res / "drawable-nodpi" / background_name
    background.parent.mkdir(parents=True, exist_ok=True)
    background.write_bytes(image)
    print(f"Installed adaptive icon bitmap: {background}")

# Keep the adaptive foreground transparent so Android displays the supplied
# complete PNG unchanged beneath the device's normal adaptive-icon mask.
foreground_source = repo_assets / "hyperion-foreground.xml"
if not foreground_source.is_file():
    raise SystemExit(f"Missing Hyperion adaptive foreground: {foreground_source}")
foreground_target = res / "drawable/ic_launcher_foreground.xml"
foreground_target.parent.mkdir(parents=True, exist_ok=True)
foreground_target.write_text(
    foreground_source.read_text(encoding="utf-8"), encoding="utf-8"
)

adaptive_source = repo_assets / "hyperion-adaptive-icon.xml"
if not adaptive_source.is_file():
    raise SystemExit(f"Missing Hyperion adaptive icon template: {adaptive_source}")
adaptive_template = adaptive_source.read_text(encoding="utf-8")
expected_background = "@drawable/hyperion_launcher_background"
if adaptive_template.count(expected_background) != 1:
    raise SystemExit(
        "Adaptive icon template must reference @drawable/hyperion_launcher_background once."
    )

adaptive_dir = res / "mipmap-anydpi-v26"
adaptive_dir.mkdir(parents=True, exist_ok=True)
(adaptive_dir / "ic_launcher.xml").write_text(
    adaptive_template, encoding="utf-8"
)
round_template = adaptive_template.replace(
    expected_background, "@drawable/hyperion_launcher_round_background", 1
)
(adaptive_dir / "ic_launcher_round.xml").write_text(
    round_template, encoding="utf-8"
)

# Remove the old generated WebP drawable so it cannot be mistaken for the
# active launcher artwork in later maintenance.
old_logo = res / "drawable-nodpi/hyperion_logo.webp"
if old_logo.exists():
    old_logo.unlink()

print("HyprLoad branding applied using the latest uploaded launcher PNG.")
