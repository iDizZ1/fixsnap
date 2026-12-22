package com.example.fixsnap

import android.os.Bundle
import android.os.Build
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.ui.Modifier
import com.example.fixsnap.navigation.AppNavHost
import com.example.fixsnap.core.AppDependencies
import androidx.compose.runtime.remember
import com.example.fixsnap.ui.theme.FixsnapTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            FixsnapTheme {
                Scaffold(modifier = Modifier.fillMaxSize(), contentWindowInsets = WindowInsets.safeDrawing) { innerPadding ->
                    if (BuildConfig.DEBUG && Build.VERSION.SDK_INT >= 37) {
                        val permission = android.Manifest.permission.ACCESS_LOCAL_NETWORK
                        var allowed by remember {
                            mutableStateOf(checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED)
                        }
                        val request = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
                            allowed = it
                        }
                        if (!allowed) {
                            LaunchedEffect(Unit) { request.launch(permission) }
                            Box(Modifier.fillMaxSize().padding(innerPadding), contentAlignment = Alignment.Center) {
                                Button(onClick = { request.launch(permission) }) {
                                    Text("Разрешить доступ к локальному демо-серверу")
                                }
                            }
                            return@Scaffold
                        }
                    }
                    val transport = if (BuildConfig.BUILD_TYPE == "staging") {
                        stagingTransport(Modifier.padding(innerPadding)) ?: return@Scaffold
                    } else remember { okhttp3.OkHttpClient() }
                    val dependencies = remember(transport) {
                        AppDependencies(this@MainActivity, transport)
                    }
                    val start = remember(dependencies) {
                        if (dependencies.hasSession) com.example.fixsnap.navigation.Routes.PROPERTIES
                        else com.example.fixsnap.navigation.Routes.ONBOARDING
                    }
                    AppNavHost(
                        modifier = Modifier.padding(innerPadding).consumeWindowInsets(innerPadding),
                        dependencies = dependencies,
                        startDestination = start,
                    )
                }
            }
        }
    }
}