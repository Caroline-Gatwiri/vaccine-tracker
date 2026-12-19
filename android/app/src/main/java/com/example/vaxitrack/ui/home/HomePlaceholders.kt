package com.example.vaxitrack.ui.home

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun ProviderHomeScreen(onLogout: () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Health care personnel home", style = MaterialTheme.typography.headlineSmall)
        Text("Opening a child with a code comes later.")
        Button(onClick = onLogout) { Text("Log out") }
    }
}