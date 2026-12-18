package com.example.vaxitrack.ui.home

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun ParentHomeScreen(onLogout: () -> Unit) {
    PlaceholderHome("Parent home", "The children list comes next.", onLogout)
}

@Composable
fun ProviderHomeScreen(onLogout: () -> Unit) {
    PlaceholderHome("Health care personnel home", "Opening a child with a code comes later.", onLogout)
}

@Composable
private fun PlaceholderHome(title: String, note: String, onLogout: () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(title, style = MaterialTheme.typography.headlineSmall)
        Text(note)
        Button(onClick = onLogout) { Text("Log out") }
    }
}