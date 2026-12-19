package com.example.vaxitrack

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Scaffold
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.vaxitrack.ui.navigation.AppNavigation
import com.example.vaxitrack.ui.navigation.SessionViewModel
import com.example.vaxitrack.ui.theme.VaxiTrackTheme
import androidx.compose.foundation.layout.consumeWindowInsets

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            VaxiTrackTheme {
                val sessionVm: SessionViewModel = viewModel(factory = SessionViewModel.Factory)
                val startRoute by sessionVm.startRoute.collectAsStateWithLifecycle()

                Scaffold(modifier = Modifier.fillMaxSize()) { innerPadding ->
                    val route = startRoute
                    if (route == null) {
                        Box(
                            modifier = Modifier.fillMaxSize().padding(innerPadding),
                            contentAlignment = Alignment.Center,
                        ) { CircularProgressIndicator() }
                    } else {
                        AppNavigation(
                            startRoute = route,
                            onLogout = sessionVm::logout,
                            modifier = Modifier.padding(innerPadding).consumeWindowInsets(innerPadding),
                        )
                    }
                }
            }
        }
    }
}