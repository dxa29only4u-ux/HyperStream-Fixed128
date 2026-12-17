package com.hyperstream.downloadmanager.core

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.EOFException
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger

/**
 * Local SOCKS5 bridge for multi-network downloads.
 * Each SOCKS CONNECT uses an Android Network-specific SocketFactory, so
 * Wi-Fi and cellular sockets coexist without changing the process-wide route.
 */
internal object DualNetworkProxy {
    private val lock = Any()
    private val workers = Executors.newCachedThreadPool { task ->
        Thread(task, "hyperion-dual-network").apply { isDaemon = true }
    }
    private val nextNetwork = AtomicInteger(0)

    @Volatile private var server: ServerSocket? = null
    @Volatile private var manager: ConnectivityManager? = null
    @Volatile private var cellularCallback: ConnectivityManager.NetworkCallback? = null
    @Volatile private var requestedCellular: Network? = null
    @Volatile private var availableNetworks: List<Network> = emptyList()

    val isRunning: Boolean get() = server?.isClosed == false
    val port: Int get() = server?.localPort ?: 0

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
                val candidates = networkCandidates()
                if (candidates.isEmpty()) {
                    reply(output, 4)
                    return
                }

                var upstream: Socket? = null
                for (network in rotate(candidates)) {
                    try {
                        val address = if (host.contains(':') || host.matches(Regex("[0-9.]+"))) {
                            InetAddress.getByName(host)
                        } else {
                            network.getAllByName(host).first()
                        }
                        val socket = network.socketFactory.createSocket()
                        socket.connect(InetSocketAddress(address, destinationPort), 12_000)
                        upstream = socket
                        break
                    } catch (_: Exception) {
                        // Try the other available physical network.
                    }
                }

                val remote = upstream
                if (remote == null) {
                    reply(output, 4)
                    return
                }
                remote.use {
                    local.soTimeout = 0
                    reply(output, 0)
                    tunnel(local, remote)
                }
            } catch (_: EOFException) {
                // Client closed during SOCKS negotiation.
            } catch (_: Exception) {
                runCatching { client.close() }
            }
        }
    }

    private fun networkCandidates(): List<Network> {
        refreshNetworks()
        return availableNetworks
    }

    private fun rotate(items: List<Network>): List<Network> {
        if (items.size < 2) return items
        val start = Math.floorMod(nextNetwork.getAndIncrement(), items.size)
        return items.indices.map { items[(start + it) % items.size] }
    }

    private fun reply(output: DataOutputStream, status: Int) {
        output.write(byteArrayOf(5, status.toByte(), 0, 1, 0, 0, 0, 0, 0, 0))
        output.flush()
    }

    private fun tunnel(local: Socket, remote: Socket) {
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
                remote.getInputStream().copyTo(local.getOutputStream())
            } catch (_: Exception) {
            } finally {
                runCatching { local.shutdownOutput() }
                done.countDown()
            }
        }
        done.await()
    }
}
