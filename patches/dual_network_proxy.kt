package com.hyperstream.downloadmanager.core

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.EOFException
import java.io.InputStream
import java.io.OutputStream
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger
import kotlin.math.max
import kotlin.math.min

/**
 * Local SOCKS5 bridge for multi-network downloads.
 *
 * Each SOCKS CONNECT is pinned to one Android Network. New connections are
 * assigned with smooth weighted round-robin using observed download throughput,
 * reported link capacity, connection latency, and recent connection failures.
 */
internal object DualNetworkProxy {
    private val lock = Any()
    private val workers = Executors.newCachedThreadPool { task ->
        Thread(task, "hyperion-dual-network").apply { isDaemon = true }
    }
    private val pathMetrics = ConcurrentHashMap<Network, PathMetrics>()
    private val schedulerLock = Any()
    private val schedulerCredits = HashMap<Network, Double>()

    @Volatile private var server: ServerSocket? = null
    @Volatile private var manager: ConnectivityManager? = null
    @Volatile private var cellularCallback: ConnectivityManager.NetworkCallback? = null
    @Volatile private var requestedCellular: Network? = null
    @Volatile private var availableNetworks: List<Network> = emptyList()

    val isRunning: Boolean get() = server?.isClosed == false
    val port: Int get() = server?.localPort ?: 0

    /**
     * Tracks aggregate bytes delivered through one physical path. The EWMA
     * smooths short bursts so one fast or slow sample does not immediately
     * swing all newly-created download connections to the other interface.
     */
    private class PathMetrics {
        val activeConnections = AtomicInteger(0)

        private var windowStartedAtNs = 0L
        private var windowBytes = 0L
        private var measuredDownstreamBps = 0.0
        private var lastSampleAtNs = 0L
        private var recentFailures = 0
        private var lastFailureAtNs = 0L
        private var connectLatencyMs = 0.0

        @Synchronized
        fun recordDownloaded(bytes: Int, nowNs: Long) {
            if (windowStartedAtNs == 0L) windowStartedAtNs = nowNs
            windowBytes += bytes.toLong()
            updateThroughputSample(nowNs)
        }

        @Synchronized
        fun recordConnectSuccess(latencyMs: Double) {
            connectLatencyMs = if (connectLatencyMs <= 0.0) {
                latencyMs
            } else {
                connectLatencyMs * 0.75 + latencyMs * 0.25
            }
            recentFailures = 0
            lastFailureAtNs = 0L
        }

        @Synchronized
        fun recordConnectFailure(nowNs: Long) {
            recentFailures = min(recentFailures + 1, 4)
            lastFailureAtNs = nowNs
        }

        @Synchronized
        fun selectionWeight(advertisedDownstreamBps: Double, nowNs: Long): Double {
            updateThroughputSample(nowNs)
            val active = max(0, activeConnections.get())
            val hasFreshMeasurement =
                active > 0 &&
                measuredDownstreamBps > 0.0 &&
                lastSampleAtNs > 0L &&
                nowNs - lastSampleAtNs <= 8_000_000_000L

            // Prefer measured throughput when it is available, but retain a floor
            // based on Android's reported link capacity. This prevents a lightly
            // loaded path from being assigned almost no work just because it has
            // not yet accumulated enough download traffic to produce a good sample.
            val advertised = max(advertisedDownstreamBps, 1_000_000.0)
            val capacity = if (hasFreshMeasurement) {
                max(measuredDownstreamBps, advertised * 0.35)
            } else {
                advertised
            }

            val failuresAreRecent =
                lastFailureAtNs > 0L && nowNs - lastFailureAtNs <= 20_000_000_000L
            val failurePenalty = if (failuresAreRecent) {
                1.0 + recentFailures * 0.75
            } else {
                1.0
            }
            val latencyPenalty = 1.0 + min(connectLatencyMs, 1_500.0) / 1_500.0 * 0.2

            // Keep the weight proportional to path capacity; smooth weighted
            // round-robin below distributes independent TCP connections by this ratio.
            return capacity / failurePenalty / latencyPenalty
        }

        private fun updateThroughputSample(nowNs: Long) {
            if (windowStartedAtNs == 0L) return
            val elapsedNs = nowNs - windowStartedAtNs
            if (elapsedNs < 750_000_000L) return

            val sampleBps = windowBytes.toDouble() * 1_000_000_000.0 / elapsedNs.toDouble()
            measuredDownstreamBps = if (measuredDownstreamBps <= 0.0) {
                sampleBps
            } else {
                measuredDownstreamBps * 0.70 + sampleBps * 0.30
            }
            lastSampleAtNs = nowNs
            windowStartedAtNs = nowNs
            windowBytes = 0L
        }
    }

    private fun metricsFor(network: Network): PathMetrics =
        pathMetrics.computeIfAbsent(network) { PathMetrics() }

    fun start(context: Context): Int = synchronized(lock) {
        server?.takeIf { !it.isClosed }?.let { return@synchronized it.localPort }

        val cm = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE)
            as? ConnectivityManager ?: error("Connectivity service is unavailable")

        if (cm.allNetworks.any { network ->
                cm.getNetworkCapabilities(network)?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == true
            }
        ) {
            error("Turn off VPN before enabling Wi-Fi + Mobile Data mode.")
        }

        val listener = ServerSocket(0, 64, InetAddress.getByName("127.0.0.1"))
        manager = cm
        server = listener
        refreshNetworks()

        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                requestedCellular = network
                refreshNetworks()
            }

            override fun onCapabilitiesChanged(network: Network, capabilities: NetworkCapabilities) {
                if (capabilities.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) {
                    requestedCellular = network
                }
                refreshNetworks()
            }

            override fun onLost(network: Network) {
                if (requestedCellular == network) requestedCellular = null
                refreshNetworks()
            }

            override fun onUnavailable() {
                requestedCellular = null
                refreshNetworks()
            }
        }
        cellularCallback = callback

        try {
            val request = NetworkRequest.Builder()
                .addTransportType(NetworkCapabilities.TRANSPORT_CELLULAR)
                .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .build()
            cm.requestNetwork(request, callback)
        } catch (failure: Throwable) {
            runCatching { listener.close() }
            server = null
            manager = null
            cellularCallback = null
            throw IllegalStateException("Could not request a cellular network: " + failure.message, failure)
        }

        Thread({
            while (!listener.isClosed) {
                try {
                    val client = listener.accept()
                    workers.execute { handleSocksClient(client) }
                } catch (_: Exception) {
                    if (!listener.isClosed) Thread.sleep(100)
                }
            }
        }, "hyperion-dual-network-listener").apply {
            isDaemon = true
            start()
        }

        listener.localPort
    }

    fun stop() = synchronized(lock) {
        val cm = manager
        val callback = cellularCallback
        if (cm != null && callback != null) runCatching { cm.unregisterNetworkCallback(callback) }
        cellularCallback = null
        requestedCellular = null
        availableNetworks = emptyList()
        pathMetrics.clear()
        synchronized(schedulerLock) { schedulerCredits.clear() }
        manager = null
        runCatching { server?.close() }
        server = null
    }

    private fun refreshNetworks() {
        val cm = manager ?: return
        val all = runCatching { cm.allNetworks.toList() }.getOrDefault(emptyList())
        if (all.any { n ->
                cm.getNetworkCapabilities(n)?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == true
            }
        ) {
            availableNetworks = emptyList()
            return
        }
        val wifi = all.firstOrNull { n ->
            val caps = cm.getNetworkCapabilities(n)
            caps != null &&
                caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
                caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
        }
        val cellular = all.firstOrNull { n ->
            val caps = cm.getNetworkCapabilities(n)
            caps != null &&
                caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
                caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)
        } ?: requestedCellular?.takeIf { n ->
            cm.getNetworkCapabilities(n)?.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) == true
        }
        availableNetworks = listOfNotNull(wifi, cellular).distinct()
    }

    private fun handleSocksClient(client: Socket) {
        client.use { local ->
            try {
                local.soTimeout = 20_000
                val input = DataInputStream(local.getInputStream())
                val output = DataOutputStream(local.getOutputStream())

                val version = input.readUnsignedByte()
                val methodCount = input.readUnsignedByte()
                val methods = ByteArray(methodCount)
                input.readFully(methods)
                if (version != 5 || methods.none { it.toInt() == 0 }) {
                    output.write(byteArrayOf(5, 0xFF.toByte()))
                    output.flush()
                    return
                }
                output.write(byteArrayOf(5, 0))
                output.flush()

                val request = ByteArray(4)
                input.readFully(request)
                if (request[0].toInt() != 5 || request[1].toInt() != 1) {
                    reply(output, 7)
                    return
                }

                val host = when (request[3].toInt() and 0xFF) {
                    1 -> InetAddress.getByAddress(ByteArray(4).also(input::readFully)).hostAddress
                    4 -> InetAddress.getByAddress(ByteArray(16).also(input::readFully)).hostAddress
                    3 -> {
                        val size = input.readUnsignedByte()
                        ByteArray(size).also(input::readFully).toString(Charsets.UTF_8)
                    }
                    else -> {
                        reply(output, 8)
                        return
                    }
                }
                val destinationPort = (input.readUnsignedByte() shl 8) or input.readUnsignedByte()
                val candidates = prioritizeNetworks(networkCandidates())
                if (candidates.isEmpty()) {
                    reply(output, 4)
                    return
                }

                var upstream: Socket? = null
                var selectedMetrics: PathMetrics? = null
                for (network in candidates) {
                    val metrics = metricsFor(network)
                    val startedAtNs = System.nanoTime()
                    var socket: Socket? = null
                    try {
                        val address = if (host.contains(':') || host.matches(Regex("[0-9.]+"))) {
                            InetAddress.getByName(host)
                        } else {
                            network.getAllByName(host).first()
                        }
                        socket = network.socketFactory.createSocket()
                        socket.connect(InetSocketAddress(address, destinationPort), 12_000)
                        metrics.recordConnectSuccess((System.nanoTime() - startedAtNs) / 1_000_000.0)
                        metrics.activeConnections.incrementAndGet()
                        selectedMetrics = metrics
                        upstream = socket
                        break
                    } catch (_: Exception) {
                        runCatching { socket?.close() }
                        metrics.recordConnectFailure(System.nanoTime())
                        // Try the next-best available path.
                    }
                }

                val remote = upstream
                val path = selectedMetrics
                if (remote == null || path == null) {
                    reply(output, 4)
                    return
                }

                try {
                    remote.use {
                        local.soTimeout = 0
                        reply(output, 0)
                        tunnel(local, remote, path)
                    }
                } finally {
                    path.activeConnections.decrementAndGet()
                }
            } catch (_: EOFException) {
                // Client closed during SOCKS negotiation.
            } catch (_: Exception) {
                runCatching { client.close() }
            }
        }
    }

    /**
     * Smooth weighted round-robin assigns successive TCP connections in proportion
     * to each network's estimated capacity. For example, weights 3:8 produce
     * approximately three Wi-Fi connections for every eight cellular connections,
     * instead of sending every new connection to whichever path currently scores
     * highest. Remaining paths are retained as fallbacks if the selected path fails.
     */
    private fun prioritizeNetworks(candidates: List<Network>): List<Network> {
        if (candidates.size < 2) return candidates
        val cm = manager
        val nowNs = System.nanoTime()
        val weights = candidates.associateWith { network ->
            val caps = cm?.getNetworkCapabilities(network)
            val advertisedBps = (caps?.linkDownstreamBandwidthKbps ?: 0).toDouble() * 125.0
            metricsFor(network).selectionWeight(advertisedBps, nowNs).coerceAtLeast(1.0)
        }

        val selected = synchronized(schedulerLock) {
            val candidateSet = candidates.toSet()
            schedulerCredits.keys.retainAll(candidateSet)

            var totalWeight = 0.0
            var bestNetwork: Network? = null
            var bestCredit = Double.NEGATIVE_INFINITY
            for (network in candidates) {
                val weight = weights[network] ?: 1.0
                val credit = (schedulerCredits[network] ?: 0.0) + weight
                schedulerCredits[network] = credit
                totalWeight += weight
                if (credit > bestCredit) {
                    bestCredit = credit
                    bestNetwork = network
                }
            }

            val winner = bestNetwork ?: candidates.first()
            schedulerCredits[winner] = (schedulerCredits[winner] ?: 0.0) - totalWeight
            winner
        }

        return listOf(selected) + candidates
            .filter { it != selected }
            .sortedByDescending { weights[it] ?: 0.0 }
    }

    private fun networkCandidates(): List<Network> {
        refreshNetworks()
        return availableNetworks
    }

    private fun reply(output: DataOutputStream, status: Int) {
        output.write(byteArrayOf(5, status.toByte(), 0, 1, 0, 0, 0, 0, 0, 0))
        output.flush()
    }

    private fun tunnel(local: Socket, remote: Socket, path: PathMetrics) {
        val done = CountDownLatch(2)
        workers.execute {
            try {
                local.getInputStream().copyTo(remote.getOutputStream())
            } catch (_: Exception) {
            } finally {
                runCatching { remote.shutdownOutput() }
                done.countDown()
            }
        }
        workers.execute {
            try {
                copyDownloaded(remote.getInputStream(), local.getOutputStream(), path)
            } catch (_: Exception) {
            } finally {
                runCatching { local.shutdownOutput() }
                done.countDown()
            }
        }
        done.await()
    }

    private fun copyDownloaded(input: InputStream, output: OutputStream, path: PathMetrics) {
        val buffer = ByteArray(32 * 1024)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) return
            output.write(buffer, 0, count)
            path.recordDownloaded(count, System.nanoTime())
        }
    }
}
