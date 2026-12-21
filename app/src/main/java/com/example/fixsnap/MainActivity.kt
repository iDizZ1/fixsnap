package com.example.fixsnap

import android.os.Bundle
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
                    val dependencies = remember { AppDependencies(this@MainActivity) }
                    AppNavHost(
                        modifier = Modifier.padding(innerPadding).consumeWindowInsets(innerPadding),
                        dependencies = dependencies,
                        startDestination = if (dependencies.hasSession) com.example.fixsnap.navigation.Routes.PROPERTIES else com.example.fixsnap.navigation.Routes.ONBOARDING,
                    )
                }
            }
        }
    }
}