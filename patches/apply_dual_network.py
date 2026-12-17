from pathlib import Path

def patch(path, replacements):
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"Required file missing: {path}")
    value = p.read_text(encoding="utf-8")
    for old, new, label in replacements:
        count = value.count(old)
        if count != 1:
            raise SystemExit(f"{path}: {label}: expected one anchor, found {count}")
        value = value.replace(old, new, 1)
        print(f"{path}: {label}")
    p.write_text(value, encoding="utf-8")


# Install the Android-local SOCKS5 bridge. Each remote socket is created by the
# selected android.net.Network SocketFactory, so it is bound before connect().
proxy_source = Path("../patches/dual_network_proxy.kt")
proxy_target = Path("android/app/src/main/java/com/hyperstream/downloadmanager/core/DualNetworkProxy.kt")
if not proxy_source.is_file():
    raise SystemExit("Missing patches/dual_network_proxy.kt")
proxy_target.parent.mkdir(parents=True, exist_ok=True)
proxy_target.write_text(proxy_source.read_text(encoding="utf-8"), encoding="utf-8")


# Route reqwest HTTP(S) requests through the local SOCKS5 bridge when opted in.
patch(
    "upstream/crates/engine/src/download.rs",
    [
        (
            '''            let with_login = |p: reqwest::Proxy| match login {
                Some((user, pass)) => p.basic_auth(user, pass),
                None => p,
            };
            if *http || *https {
                check_proxy(proxy, *http && *https)?;
            }
            proxied = if url.scheme() == "https" {
                *https
            } else {
                *http
            };
            let mut b = builder.no_proxy();
            if *http {
                b = b.proxy(with_login(reqwest::Proxy::http(proxy.as_str())?));
            }
            if *https {
                b = b.proxy(with_login(reqwest::Proxy::https(proxy.as_str())?));
            }
            b
''',
            '''            if proxy.starts_with("socks5h://") || proxy.starts_with("socks5://") {
                check_proxy(proxy, true)?;
                proxied = true;
                builder.no_proxy().proxy(reqwest::Proxy::all(proxy.as_str())?)
            } else {
                let with_login = |p: reqwest::Proxy| match login {
                    Some((user, pass)) => p.basic_auth(user, pass),
                    None => p,
                };
                if *http || *https {
                    check_proxy(proxy, *http && *https)?;
                }
                proxied = if url.scheme() == "https" {
                    *https
                } else {
                    *http
                };
                let mut b = builder.no_proxy();
                if *http {
                    b = b.proxy(with_login(reqwest::Proxy::http(proxy.as_str())?));
                }
                if *https {
                    b = b.proxy(with_login(reqwest::Proxy::https(proxy.as_str())?));
                }
                b
            }
''',
            "support SOCKS5 dual-network proxy",
        ),
    ],
)


# A shared reqwest client otherwise pools idle keep-alive sockets. That lets several
# download workers reuse one already-selected network path. In Dual Network mode, close
# idle pooled sockets so each parallel segment opens a fresh SOCKS CONNECT; the bridge
# can then distribute those independent connections across Wi-Fi and cellular.
patch(
    "upstream/crates/engine/src/download.rs",
    [
        (
            '''        .pool_max_idle_per_host(opts.connections() as usize)''',
            '''        .pool_max_idle_per_host(
            if matches!(
                &opts.proxy,
                Proxy::Manual { url, .. } if url.starts_with("socks5h://127.0.0.1:")
            ) {
                0
            } else {
                opts.connections() as usize
            },
        )''',
            "disable idle connection reuse in Dual Network mode",
        ),
    ],
)


# Native controller command and state for the runtime SOCKS endpoint.
patch(
    "upstream/crates/android-ffi/src/controller.rs",
    [
        (
            '''        update_channel: Option<String>,
    },
}

#[derive(Debug, Default, Serialize, Deserialize)]''',
            '''        update_channel: Option<String>,
    },
    SetDualNetworkProxy {
        proxy_url: Option<String>,
    },
}

#[derive(Debug, Default, Serialize, Deserialize)]''',
            "add dual-network command",
        ),
        (
            '''    limiter: Arc<mdm_engine::limiter::Limiter>,
    hosts: Arc<mdm_engine::hosts::HostLimits>,
}''',
            '''    limiter: Arc<mdm_engine::limiter::Limiter>,
    hosts: Arc<mdm_engine::hosts::HostLimits>,
    dual_network_proxy: Arc<Mutex<Option<String>>>,
}''',
            "store dual-network proxy endpoint",
        ),
        (
            '''            limiter,
            hosts: Arc::new(mdm_engine::hosts::HostLimits::default()),
        })''',
            '''            limiter,
            hosts: Arc::new(mdm_engine::hosts::HostLimits::default()),
            dual_network_proxy: Arc::new(Mutex::new(None)),
        })''',
            "initialize dual-network state",
        ),
        (
            '''            }
        }
    }

    fn spawn_engine_download(&self, id: u64) {''',
            '''            }
            ControllerCommand::SetDualNetworkProxy { proxy_url } => {
                if let Some(url) = proxy_url.as_deref() {
                    let port = url
                        .strip_prefix("socks5h://127.0.0.1:")
                        .and_then(|value| value.parse::<u16>().ok())
                        .filter(|value| *value > 0)
                        .ok_or_else(|| "invalid local dual-network SOCKS endpoint".to_string())?;
                    let st = self.state.lock().unwrap();
                    if !st.settings.proxy_url.trim().is_empty() {
                        return Err("Disable the configured proxy before enabling Dual Network mode.".to_string());
                    }
                    let _ = port;
                }
                *self.dual_network_proxy.lock().unwrap() = proxy_url.clone();
                Ok(serde_json::json!({
                    "ok": true,
                    "dual_network": proxy_url.is_some()
                }).to_string())
            }
        }
    }

    fn spawn_engine_download(&self, id: u64) {''',
            "handle dual-network proxy command",
        ),
        (
            '''        let hosts = self.hosts.clone();
        let storage_dir = self.storage_dir.clone();
        let downloads_dir = cfg_base_dir;

        self.runtime.spawn(async move {''',
            '''        let hosts = self.hosts.clone();
        let dual_network_proxy = self.dual_network_proxy.clone();
        let storage_dir = self.storage_dir.clone();
        let downloads_dir = cfg_base_dir;

        self.runtime.spawn(async move {''',
            "capture dual-network proxy configuration",
        ),
        (
            '''            let mut opts = mdm_engine::Options::default();
            let is_yt = effective_url.contains("googlevideo.com");''',
            '''            let mut opts = mdm_engine::Options::default();
            if let Some(proxy_url) = dual_network_proxy.lock().unwrap().clone() {
                opts.proxy = mdm_engine::Proxy::Manual {
                    url: proxy_url,
                    login: None,
                    http: true,
                    https: true,
                };
                // The Wi-Fi and cellular paths naturally have different per-connection
                // rates. Do not let the engine shed slower-but-healthy workers simply
                // because they are assigned to the lower-capacity network.
                opts.shed_slow = false;
            }
            let is_yt = effective_url.contains("googlevideo.com");''',
            "apply dual-network route to HTTP downloads",
        ),
    ],
)


# Keep a retrying worker in the active slot count: it is still a live download
# worker reconnecting after a transient failure, not a retired thread.
patch(
    "upstream/crates/android-ffi/src/controller.rs",
    [
        (
            '''                                    mdm_engine::download::ConnStatus::Receiving
                                        | mdm_engine::download::ConnStatus::Connecting
                                )''',
            '''                                    mdm_engine::download::ConnStatus::Receiving
                                        | mdm_engine::download::ConnStatus::Connecting
                                        | mdm_engine::download::ConnStatus::Retrying(_)
                                )''',
            "count retrying workers as active slots",
        ),
    ],
)


# Expose an opt-in switch in Android settings and preserve it across native snapshots.
patch(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmModels.kt",
    [
        (
            '''    @SerialName("proxy_url") val proxyUrl: String = "",
    @SerialName("proxy_pac_url") val proxyPacUrl: String = "",''',
            '''    @SerialName("proxy_url") val proxyUrl: String = "",
    @SerialName("dual_network_enabled") val dualNetworkEnabled: Boolean = false,
    @SerialName("proxy_pac_url") val proxyPacUrl: String = "",''',
            "add Dual Network preference",
        ),
    ],
)

patch(
    "android/app/src/main/java/com/hyperstream/downloadmanager/core/MdmRepository.kt",
    [
        (
            '''                parsed.settings.copy(
                    themeId = currentSettings.themeId,
                    darkMode = currentSettings.darkMode
                )''',
            '''                parsed.settings.copy(
                    themeId = currentSettings.themeId,
                    darkMode = currentSettings.darkMode,
                    dualNetworkEnabled = currentSettings.dualNetworkEnabled
                )''',
            "preserve Dual Network preference with custom theme",
        ),
        (
            '''                parsed.settings.copy(
                    themeId = "obsidian",
                    darkMode = "dark"
                )''',
            '''                parsed.settings.copy(
                    themeId = "obsidian",
                    darkMode = "dark",
                    dualNetworkEnabled = currentSettings.dualNetworkEnabled
                )''',
            "preserve Dual Network preference with default theme",
        ),
        (
            '''    fun updateSettings(transform: (SettingsUi) -> SettingsUi) {''',
            '''    fun setDualNetworkEnabled(context: android.content.Context, enabled: Boolean): String? {
        val appContext = context.applicationContext
        val settings = _uiState.value.settings
        if (enabled && settings.proxyUrl.isNotBlank()) {
            return "Disable the configured proxy before enabling Dual Network mode."
        }
        if (enabled && (settings.vpnInterfaceLock.isNotBlank() || settings.vpnKillSwitch)) {
            return "Disable VPN interface lock and VPN kill switch before enabling Dual Network mode."
        }

        if (enabled) {
            val port = runCatching { DualNetworkProxy.start(appContext) }
                .getOrElse { return it.message ?: "Could not start the dual-network bridge." }
            val response = MdmNative.safeExecuteCommand(
                """{"op":"set_dual_network_proxy","proxy_url":"socks5h://127.0.0.1:$port"}"""
            )
            if (!response.contains("\\"ok\\":true")) {
                DualNetworkProxy.stop()
                return response
            }
        } else {
            MdmNative.safeExecuteCommand("""{"op":"set_dual_network_proxy","proxy_url":null}""")
            DualNetworkProxy.stop()
        }

        appContext.getSharedPreferences("hyperion_network", android.content.Context.MODE_PRIVATE)
            .edit().putBoolean("dual_network_enabled", enabled).apply()
        _uiState.update { state ->
            state.copy(settings = state.settings.copy(dualNetworkEnabled = enabled))
        }
        return null
    }

    fun updateSettings(transform: (SettingsUi) -> SettingsUi) {''',
            "add Dual Network preference handler",
        ),
        (
            '''        fun forContext(context: android.content.Context): MdmRepository =
            getOrCreate(context.filesDir.resolve("hyperstream_data").absolutePath)''',
            '''        fun forContext(context: android.content.Context): MdmRepository {
            val repository = getOrCreate(context.filesDir.resolve("hyperstream_data").absolutePath)
            val enabled = context.applicationContext
                .getSharedPreferences("hyperion_network", android.content.Context.MODE_PRIVATE)
                .getBoolean("dual_network_enabled", false)
            if (enabled && !DualNetworkProxy.isRunning) {
                repository.setDualNetworkEnabled(context, true)
            }
            return repository
        }''',
            "restore Dual Network preference on app startup",
        ),
    ],
)


# Add the settings control. The user explicitly opts in because cellular data may be charged.
patch(
    "android/app/src/main/java/com/hyperstream/downloadmanager/ui/screens/SettingsAndUpdaterScreen.kt",
    [
        (
            '''import com.hyperstream.downloadmanager.core.MdmUiState
import com.hyperstream.downloadmanager.core.SettingsUi''',
            '''import com.hyperstream.downloadmanager.core.MdmRepository
import com.hyperstream.downloadmanager.core.MdmUiState
import com.hyperstream.downloadmanager.core.SettingsUi''',
            "import repository for network toggle",
        ),
        (
            '''        // 1b. Storage & Category Folders (Issue #6)
        item {''',
            '''        // Dual Network: explicitly opt in to cellular data use.
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = "Dual Network (Wi-Fi + Mobile Data)",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            Text(
                                text = "Distributes parallel HTTP/HTTPS connections across Wi-Fi and cellular networks when both are available.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Switch(
                            checked = s.dualNetworkEnabled,
                            onCheckedChange = { enabled ->
                                val error = MdmRepository.forContext(context)
                                    .setDualNetworkEnabled(context, enabled)
                                if (error != null) {
                                    Toast.makeText(context, error, Toast.LENGTH_LONG).show()
                                } else {
                                    Toast.makeText(
                                        context,
                                        if (enabled) "Dual Network enabled. Mobile data may be used." else "Dual Network disabled for new downloads.",
                                        Toast.LENGTH_SHORT
                                    ).show()
                                }
                            }
                        )
                    }
                    Text(
                        text = "Uses mobile data and may incur carrier charges. VPN and custom proxy modes are not supported together with Dual Network. Changing the mode can interrupt active downloads; their partial data remains resumable.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }

        // 1b. Storage & Category Folders (Issue #6)
        item {''',
            "add Dual Network settings card",
        ),
    ],
)


# The Android bridge requests a non-default cellular network after explicit opt-in.
patch(
    "android/app/src/main/AndroidManifest.xml",
    [
        (
            '''    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />''',
            '''    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.CHANGE_NETWORK_STATE" />''',
            "allow explicit cellular network requests",
        ),
    ],
)

print("Dual Network patch applied.")
