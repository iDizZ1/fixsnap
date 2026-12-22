package com.example.fixsnap

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Dns
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.net.InetAddress
import java.net.UnknownHostException
import java.security.KeyStore
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import javax.net.ssl.KeyManagerFactory
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLException
import javax.net.ssl.TrustManagerFactory
import javax.net.ssl.X509TrustManager

// Emulator only. Keep the DNS name for SNI and normal hostname verification.
private fun emulatorClient(directory: File, password: CharArray): OkHttpClient {
    val keys = KeyStore.getInstance("PKCS12")
    File(directory, "client.p12").inputStream().use { keys.load(it, password) }
    require(keys.aliases().toList().any { keys.isKeyEntry(it) })
    val managers = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm())
    managers.init(keys, password)
    val ca = File(directory, "server-ca.pem").inputStream().use {
        CertificateFactory.getInstance("X.509").generateCertificate(it) as X509Certificate
    }
    ca.checkValidity()
    require(ca.basicConstraints >= 0)
    val trusted = KeyStore.getInstance(KeyStore.getDefaultType()).apply {
        load(null, null)
        setCertificateEntry("staging", ca)
    }
    val trust = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm())
    trust.init(trusted)
    val manager = trust.trustManagers.filterIsInstance<X509TrustManager>().single()
    val tls = SSLContext.getInstance("TLS")
    tls.init(managers.keyManagers, arrayOf(manager), null)
    return OkHttpClient.Builder()
        .dns(object : Dns {
            override fun lookup(hostname: String): List<InetAddress> {
                if (hostname != "fixsnap.staging.test") throw UnknownHostException(hostname)
                return listOf(InetAddress.getByName("10.0.2.2"))
            }
        })
        .sslSocketFactory(tls.socketFactory, manager)
        .followRedirects(false)
        .followSslRedirects(false)
        .build()
}

@Composable
internal fun stagingTransport(modifier: Modifier): OkHttpClient? {
    val context = LocalContext.current.applicationContext
    val scope = rememberCoroutineScope()
    var client by remember { mutableStateOf<OkHttpClient?>(null) }
    var password by remember { mutableStateOf("") }
    var status by remember { mutableStateOf("Нужны client.p12 и server-ca.pem в каталоге files приложения.") }
    var busy by remember { mutableStateOf(false) }
    var proceed by remember { mutableStateOf(false) }
    if (proceed) return client
    Column(modifier.fillMaxSize().padding(24.dp).imePadding(),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically)) {
        Text("FixSnap Staging", style = MaterialTheme.typography.headlineMedium)
        Text(BuildConfig.FIXSNAP_API_BASE_URL)
        Text(status)
        if (client != null) {
            Button(onClick = { proceed = true }) { Text("Открыть приложение") }
        } else {
            OutlinedTextField(password, { password = it }, singleLine = true, enabled = !busy,
                label = { Text("Пароль PKCS#12") }, visualTransformation = PasswordVisualTransformation())
            Button(enabled = !busy && password.isNotEmpty(), onClick = {
                val secret = password.toCharArray()
                password = ""
                busy = true
                status = "Проверяем подключение…"
                scope.launch {
                    try {
                        val (transport, result) = withContext(Dispatchers.IO) {
                            val directory = requireNotNull(context.getExternalFilesDir(null))
                            val transport = emulatorClient(directory, secret)
                            val request = Request.Builder()
                                .url(BuildConfig.FIXSNAP_API_BASE_URL + "api/v1/ready").build()
                            transport.newCall(request).execute().use { response ->
                                val tls = requireNotNull(response.handshake)
                                val ok = response.code == 200 && tls.localCertificates.isNotEmpty()
                                val info = "${tls.tlsVersion.javaName} · HTTP ${response.code}"
                                if (ok) transport to "mTLS подключён · $info"
                                else null to "Доступ не подтверждён · $info"
                            }
                        }
                        client = transport
                        status = result
                    } catch (e: CancellationException) {
                        throw e
                    } catch (_: java.io.FileNotFoundException) {
                        status = "Проверьте наличие client.p12 и server-ca.pem."
                    } catch (_: SSLException) {
                        status = "Ошибка TLS. Проверьте сертификаты и имя сервера."
                    } catch (_: java.net.SocketException) {
                        status = "Сервер недоступен. Проверьте порт и запуск nginx."
                    } catch (e: Exception) {
                        status = "Ошибка подключения: ${e.javaClass.simpleName}. Проверьте пароль и сертификаты."
                        android.util.Log.w("StagingTLS", "Stage failure ${e.javaClass.simpleName} at ${e.stackTrace.firstOrNull()} cause ${e.cause?.javaClass?.simpleName}")
                    } finally {
                        secret.fill('\u0000')
                        busy = false
                    }
                }
            }) { Text("Проверить mTLS") }
        }
    }
    return null
}
