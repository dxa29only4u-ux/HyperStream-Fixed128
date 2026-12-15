#!/usr/bin/env python3
"""Repair Shizuku Enhanced Mode using the official Shizuku API + UserService."""

from pathlib import Path


def replace_exact(path: str, old: str, new: str, *, count: int = 1, label: str = "") -> None:
    target = Path(path)
    if not target.is_file():
        raise SystemExit(f"Missing required file: {path}")
    content = target.read_text(encoding="utf-8")
    actual = content.count(old)
    if actual != count:
        raise SystemExit(
            f"{path}: {label or 'replacement'} expected {count} anchor(s), found {actual}"
        )
    target.write_text(content.replace(old, new, count), encoding="utf-8")
    print(f"Patched {path}: {label or 'replacement'}")


# Official Shizuku API and provider dependencies.
replace_exact(
    "android/app/build.gradle.kts",
    '    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")',
    '    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")\n'
    '    implementation("dev.rikka.shizuku:api:13.1.5")\n'
    '    implementation("dev.rikka.shizuku:provider:13.1.5")',
    label="add Shizuku 13.1.5 API and provider",
)
replace_exact(
    "android/app/build.gradle.kts",
    "    buildFeatures {\n        compose = true\n        buildConfig = true\n    }",
    "    buildFeatures {\n        compose = true\n        buildConfig = true\n        aidl = true\n    }",
    label="enable AIDL for Shizuku UserService",
)
provider = (
    '        <provider\n'
    '            android:name="rikka.shizuku.ShizukuProvider"\n'
    '            android:authorities="' + chr(36) + '{applicationId}.shizuku"\n'
    '            android:enabled="true"\n'
    '            android:exported="true"\n'
    '            android:multiprocess="false"\n'
    '            android:permission="android.permission.INTERACT_ACROSS_USERS_FULL" />\n'
    '    </application>'
)
replace_exact(
    "android/app/src/main/AndroidManifest.xml",
    "    </application>",
    provider,
    label="register ShizukuProvider",
)

# Binder interface for the privileged command service.
aidl_path = Path("android/app/src/main/aidl/com/hyperstream/downloadmanager/shizuku/IShizukuCommandService.aidl")
aidl_path.parent.mkdir(parents=True, exist_ok=True)
aidl_path.write_text(
    """package com.hyperstream.downloadmanager.shizuku;

interface IShizukuCommandService {
    void destroy() = 16777114;
    String runCommand(String command) = 1;
}
""",
    encoding="utf-8",
)

# This class is instantiated by Shizuku as a shell/root UserService process.
service_path = Path("android/app/src/main/java/com/hyperstream/downloadmanager/shizuku/ShizukuCommandUserService.kt")
service_path.parent.mkdir(parents=True, exist_ok=True)
service_path.write_text(
    r'''package com.hyperstream.downloadmanager.shizuku

import android.util.Log
import java.io.ByteArrayOutputStream
import java.util.concurrent.TimeUnit

class ShizukuCommandUserService : IShizukuCommandService.Stub() {
    override fun runCommand(command: String): String {
        return try {
            val process = ProcessBuilder("sh", "-c", command)
                .redirectErrorStream(true)
                .start()

            val output = ByteArrayOutputStream()
            val reader = Thread {
                try {
                    process.inputStream.use { input -> input.copyTo(output) }
                } catch (error: Throwable) {
                    Log.e("HyperStreamShizuku", "Unable to read command output", error)
                }
            }.apply {
                isDaemon = true
                start()
            }

            val completed = process.waitFor(60, TimeUnit.SECONDS)
            if (!completed) {
                process.destroyForcibly()
                reader.join(2_000)
                return "124\nShizuku command timed out after 60 seconds"
            }

            reader.join(2_000)
            process.exitValue().toString() + "\n" + output.toString("UTF-8")
        } catch (error: Throwable) {
            Log.e("HyperStreamShizuku", "Command execution failed", error)
            "-1\n" + (error.message ?: error.javaClass.simpleName)
        }
    }

    override fun destroy() {
        System.exit(0)
    }
}
''',
    encoding="utf-8",
)

# Replace the old rish ProcessBuilder shim. App-private Termux paths are not a reliable
# execution route for an ordinary app; use the official API, permission and UserService.
manager_source = r'''package com.hyperstream.downloadmanager.shizuku

import android.content.ComponentName
import android.content.ServiceConnection
import android.content.pm.PackageManager
import android.os.IBinder
import com.hyperstream.downloadmanager.BuildConfig
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import rikka.shizuku.Shizuku

sealed class ShizukuResult {
    data class Success(val output: String) : ShizukuResult()
    data class Failure(val exitCode: Int, val error: String) : ShizukuResult()
    data class Unavailable(val reason: String) : ShizukuResult()
}

class ShizukuManager(
    @Volatile var enabled: Boolean = true,
    private val packageName: String = "com.hyperstream.downloadmanager",
    private val commandRunner: (String) -> Pair<Int, String> = ::defaultShizukuRunner
) {
    fun isReady(): Boolean {
        if (!enabled || !hasPermission()) return false
        val (code, output) = commandRunner("id")
        return code == 0 && (output.contains("uid=2000") || output.contains("uid=0"))
    }

    fun whitelistFromDoze(): ShizukuResult {
        if (!enabled) return ShizukuResult.Unavailable("Shizuku Enhanced Mode is disabled")
        val (code, output) = commandRunner("dumpsys deviceidle whitelist +" + escapeShellArg(packageName))
        return resultFor(code, output)
    }

    fun silentInstallApk(apkPath: String): ShizukuResult {
        if (!enabled) return ShizukuResult.Unavailable("Shizuku Enhanced Mode is disabled")
        val (code, output) = commandRunner("pm install -r " + escapeShellArg(apkPath))
        return if (code == 0 && output.contains("Success", ignoreCase = true)) {
            ShizukuResult.Success(output.trim())
        } else {
            resultFor(code, output)
        }
    }

    fun moveToRestrictedDir(src: String, dest: String): ShizukuResult {
        if (!enabled) return ShizukuResult.Unavailable("Shizuku Enhanced Mode is disabled")
        val (code, output) = commandRunner("cp -f " + escapeShellArg(src) + " " + escapeShellArg(dest))
        return resultFor(code, output)
    }

    fun runHelperBinary(bin: String, args: List<String>): ShizukuResult {
        if (!enabled) return ShizukuResult.Unavailable("Shizuku Enhanced Mode is disabled")
        val command = buildString {
            append(escapeShellArg(bin))
            args.forEach { arg ->
                append(" ")
                append(escapeShellArg(arg))
            }
        }
        val (code, output) = commandRunner(command)
        return resultFor(code, output)
    }

    private fun resultFor(code: Int, output: String): ShizukuResult {
        return when {
            code == 0 -> ShizukuResult.Success(output.trim())
            code < 0 -> ShizukuResult.Unavailable(output.ifBlank { "Shizuku command service is unavailable" })
            else -> ShizukuResult.Failure(code, output.trim())
        }
    }

    private fun hasPermission(): Boolean = try {
        Shizuku.pingBinder() &&
            !Shizuku.isPreV11() &&
            Shizuku.checkSelfPermission() == PackageManager.PERMISSION_GRANTED
    } catch (_: Throwable) {
        false
    }

    private fun escapeShellArg(arg: String): String {
        return "'" + arg.replace("'", "'\\''") + "'"
    }

    companion object {
        private const val PERMISSION_REQUEST_CODE = 4812
        private const val USER_SERVICE_TIMEOUT_SECONDS = 15L
        private val serviceLock = Any()

        @Volatile private var commandService: IShizukuCommandService? = null
        private var pendingBind: CountDownLatch? = null
        private var bindError: String? = null

        @Deprecated("Shizuku commands now use the official API UserService")
        fun candidateRishPaths(): List<String> = listOf(
            "/data/user/0/com.agy/files/usr/bin/rish",
            "/data/data/com.termux/files/usr/bin/rish",
            "rish"
        )

        fun statusMessage(): String {
            return try {
                when {
                    !Shizuku.pingBinder() -> "Shizuku service is not running. Start Shizuku or Sui first."
                    Shizuku.isPreV11() -> "This Shizuku version is too old. API v11 or newer is required."
                    Shizuku.checkSelfPermission() != PackageManager.PERMISSION_GRANTED ->
                        "Shizuku detected; HyperStream permission has not been granted."
                    else -> "Shizuku connected • UID " + Shizuku.getUid()
                }
            } catch (error: Throwable) {
                "Shizuku unavailable: " + (error.message ?: error.javaClass.simpleName)
            }
        }

        fun requestPermissionMessage(): String {
            return try {
                when {
                    !Shizuku.pingBinder() ->
                        "Shizuku is not running. Start the Shizuku service, then try again."
                    Shizuku.isPreV11() ->
                        "Shizuku API v11 or newer is required. Update the Shizuku app."
                    Shizuku.checkSelfPermission() == PackageManager.PERMISSION_GRANTED ->
                        "HyperStream already has Shizuku permission. " + statusMessage()
                    else -> {
                        Shizuku.requestPermission(PERMISSION_REQUEST_CODE)
                        "Permission request sent. Approve HyperStream in the Shizuku prompt."
                    }
                }
            } catch (error: Throwable) {
                "Unable to request Shizuku permission: " + (error.message ?: error.javaClass.simpleName)
            }
        }

        private fun defaultShizukuRunner(command: String): Pair<Int, String> {
            return try {
                if (!Shizuku.pingBinder()) return -1 to "Shizuku service is not running"
                if (Shizuku.isPreV11()) return -1 to "Shizuku API v11 or newer is required"
                if (Shizuku.checkSelfPermission() != PackageManager.PERMISSION_GRANTED) {
                    return -1 to "HyperStream does not have Shizuku permission. Enable the mode and grant access."
                }

                val raw = acquireCommandService().runCommand(command)
                val separator = raw.indexOf('\n')
                if (separator <= 0) {
                    -1 to raw
                } else {
                    val exitCode = raw.substring(0, separator).toIntOrNull() ?: -1
                    exitCode to raw.substring(separator + 1)
                }
            } catch (error: Throwable) {
                -1 to (error.message ?: error.javaClass.simpleName)
            }
        }

        private fun acquireCommandService(): IShizukuCommandService {
            if (!Shizuku.pingBinder()) throw IllegalStateException("Shizuku binder is not available")
            if (Shizuku.checkSelfPermission() != PackageManager.PERMISSION_GRANTED) {
                throw SecurityException("HyperStream Shizuku permission has not been granted")
            }

            var connectionToBind: ServiceConnection? = null
            val latch = synchronized(serviceLock) {
                commandService?.let { existing ->
                    if (existing.asBinder().isBinderAlive) return existing
                    commandService = null
                }

                if (pendingBind == null) {
                    pendingBind = CountDownLatch(1)
                    bindError = null
                    connectionToBind = object : ServiceConnection {
                        override fun onServiceConnected(name: ComponentName, binder: IBinder) {
                            synchronized(serviceLock) {
                                commandService = IShizukuCommandService.Stub.asInterface(binder)
                                bindError = null
                                pendingBind?.countDown()
                                pendingBind = null
                            }
                        }

                        override fun onServiceDisconnected(name: ComponentName) {
                            synchronized(serviceLock) {
                                commandService = null
                                bindError = "Shizuku UserService disconnected"
                                pendingBind?.countDown()
                                pendingBind = null
                            }
                        }
                    }
                }
                pendingBind!!
            }

            connectionToBind?.let { connection ->
                try {
                    val args = Shizuku.UserServiceArgs(
                        ComponentName(BuildConfig.APPLICATION_ID, ShizukuCommandUserService::class.java.name)
                    )
                        .daemon(false)
                        .processNameSuffix("command")
                        .debuggable(BuildConfig.DEBUG)
                        .version(BuildConfig.VERSION_CODE)
                    Shizuku.bindUserService(args, connection)
                } catch (error: Throwable) {
                    synchronized(serviceLock) {
                        bindError = error.message ?: error.javaClass.simpleName
                        pendingBind?.countDown()
                        pendingBind = null
                    }
                }
            }

            if (!latch.await(USER_SERVICE_TIMEOUT_SECONDS, TimeUnit.SECONDS)) {
                synchronized(serviceLock) {
                    if (pendingBind === latch) pendingBind = null
                    bindError = "Timed out while starting Shizuku UserService"
                }
            }

            return synchronized(serviceLock) {
                commandService ?: throw IllegalStateException(
                    bindError ?: "Shizuku UserService did not connect"
                )
            }
        }
    }
}
'''
Path("android/app/src/main/java/com/hyperstream/downloadmanager/shizuku/ShizukuManager.kt").write_text(
    manager_source, encoding="utf-8"
)

# Show real binder/permission state in Settings and run privileged commands off the UI thread.
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "import com.hyperstream.downloadmanager.core.SettingsUi\n",
    "import com.hyperstream.downloadmanager.core.SettingsUi\n"
    "import com.hyperstream.downloadmanager.shizuku.ShizukuManager\n",
    label="import Shizuku status helper",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "import kotlinx.coroutines.launch\n",
    "import kotlinx.coroutines.Dispatchers\n"
    "import kotlinx.coroutines.launch\n"
    "import kotlinx.coroutines.withContext\n",
    label="add IO dispatcher",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    '    onSilentSelfUpdate: () -> String = { "Silent APK update triggered via Shizuku" },\n'
    "    onOpenCredits: () -> Unit = {},",
    '    onSilentSelfUpdate: () -> String = { "Silent APK update triggered via Shizuku" },\n'
    '    onRequestShizukuPermission: () -> String = { ShizukuManager.statusMessage() },\n'
    "    onOpenCredits: () -> Unit = {},",
    label="add permission request callback",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "    var shizukuStatusMessage by remember { mutableStateOf<String?>(null) }",
    "    var shizukuStatusMessage by remember { mutableStateOf<String?>(ShizukuManager.statusMessage()) }",
    label="initialize actual Shizuku status",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "                batteryUnrestricted = isBatteryOptimizationIgnored(context)\n"
    "                allFilesAccessGranted = isAllFilesAccessGranted(context)",
    "                batteryUnrestricted = isBatteryOptimizationIgnored(context)\n"
    "                allFilesAccessGranted = isAllFilesAccessGranted(context)\n"
    "                shizukuStatusMessage = ShizukuManager.statusMessage()",
    label="refresh Shizuku status on resume",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "                        Switch(\n"
    "                            checked = s.shizukuEnabled,\n"
    "                            onCheckedChange = { enabled -> onUpdateSettings { it.copy(shizukuEnabled = enabled) } }\n"
    "                        )",
    "                        Switch(\n"
    "                            checked = s.shizukuEnabled,\n"
    "                            onCheckedChange = { enabled ->\n"
    "                                onUpdateSettings { it.copy(shizukuEnabled = enabled) }\n"
    "                                shizukuStatusMessage = if (enabled) onRequestShizukuPermission() else \"Shizuku Enhanced Mode disabled\"\n"
    "                            }\n"
    "                        )",
    label="request permission when Enhanced Mode is enabled",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {\n"
    "                        Button(\n"
    "                            onClick = { shizukuStatusMessage = onWhitelistDoze() },",
    "                    Text(\n"
    "                        text = shizukuStatusMessage ?: ShizukuManager.statusMessage(),\n"
    "                        style = MaterialTheme.typography.labelSmall,\n"
    "                        color = MaterialTheme.colorScheme.primary\n"
    "                    )\n"
    "                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {\n"
    "                        OutlinedButton(\n"
    "                            onClick = { shizukuStatusMessage = onRequestShizukuPermission() },\n"
    "                            enabled = s.shizukuEnabled\n"
    "                        ) {\n"
    "                            Text(\"Connect / Grant Access\")\n"
    "                        }\n"
    "                    }\n"
    "                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {\n"
    "                        Button(\n"
    "                            onClick = {\n"
    "                                scope.launch {\n"
    "                                    shizukuStatusMessage = withContext(Dispatchers.IO) { onWhitelistDoze() }\n"
    "                                }\n"
    "                            },",
    label="add connect action and run Doze command on IO",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    "                        Button(\n"
    "                            onClick = { shizukuStatusMessage = onSilentSelfUpdate() },\n"
    "                            enabled = s.shizukuEnabled\n"
    "                        ) {",
    "                        Button(\n"
    "                            onClick = {\n"
    "                                scope.launch {\n"
    "                                    shizukuStatusMessage = withContext(Dispatchers.IO) { onSilentSelfUpdate() }\n"
    "                                }\n"
    "                            },\n"
    "                            enabled = s.shizukuEnabled\n"
    "                        ) {",
    label="run APK install on IO",
)

# Reuse a single manager so the UserService connection is not discarded on each toggle update.
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt",
    "    val shizukuManager = remember(state.settings.shizukuEnabled) {\n"
    "        ShizukuManager(enabled = state.settings.shizukuEnabled)\n"
    "    }",
    "    val shizukuManager = remember { ShizukuManager(enabled = state.settings.shizukuEnabled) }\n"
    "    shizukuManager.enabled = state.settings.shizukuEnabled",
    label="retain Shizuku manager instance",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt",
    "        onUpdateSettings = { repository.updateSettings(it) },\n"
    "        onWhitelistDoze = {",
    "        onUpdateSettings = { repository.updateSettings(it) },\n"
    "        onRequestShizukuPermission = { ShizukuManager.requestPermissionMessage() },\n"
    "        onWhitelistDoze = {",
    label="wire Shizuku permission request",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt",
    "    onUpdateSettings: ((SettingsUi) -> SettingsUi) -> Unit = {},\n"
    '    onWhitelistDoze: () -> String = { "Doze whitelist requested via Shizuku" },',
    "    onUpdateSettings: ((SettingsUi) -> SettingsUi) -> Unit = {},\n"
    "    onRequestShizukuPermission: () -> String = { ShizukuManager.statusMessage() },\n"
    '    onWhitelistDoze: () -> String = { "Doze whitelist requested via Shizuku" },',
    label="expose permission request in app content",
)
replace_exact(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/HyperStreamApp.kt",
    "                        onUpdateSettings = onUpdateSettings,\n"
    "                        onWhitelistDoze = onWhitelistDoze,",
    "                        onUpdateSettings = onUpdateSettings,\n"
    "                        onRequestShizukuPermission = onRequestShizukuPermission,\n"
    "                        onWhitelistDoze = onWhitelistDoze,",
    label="pass permission request into Settings",
)

print("Shizuku Enhanced Mode now uses API 13.1.5 + UserService, explicit permission flow, live status, and background command execution.")
