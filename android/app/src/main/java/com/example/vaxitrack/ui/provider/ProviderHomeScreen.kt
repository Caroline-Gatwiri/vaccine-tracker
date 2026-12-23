package com.example.vaxitrack.ui.provider

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.vaxitrack.data.repository.ProviderGrant
import com.example.vaxitrack.ui.common.ageText
import com.example.vaxitrack.ui.common.formatDateTime
import com.example.vaxitrack.ui.common.timeLeftText

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProviderHomeScreen(
    onOpenChild: (Int) -> Unit,
    onLogout: () -> Unit,
    viewModel: ProviderHomeViewModel = viewModel(factory = ProviderHomeViewModel.Factory),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var code by rememberSaveable { mutableStateOf("") }

    // Reloads whenever the screen comes back
    LaunchedEffect(Unit) { viewModel.load() }
    LaunchedEffect(state.sessionExpired) { if (state.sessionExpired) onLogout() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Health care personnel") },
                actions = { TextButton(onClick = onLogout) { Text("Log out") } },
            )
        },
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item { Text("Enter the code the parent gives you to open one child's record.") }
            item {
                OutlinedTextField(
                    value = code,
                    onValueChange = { value -> code = value.filter { it.isDigit() }.take(6) },
                    label = { Text("Parent's code (6 digits)") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            item {
                Button(
                    onClick = { viewModel.open(code) { childId -> code = ""; onOpenChild(childId) } },
                    enabled = !state.opening && code.length == 6,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    if (state.opening) {
                        CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                    } else {
                        Text("Open")
                    }
                }
            }
            state.error?.let { message ->
                item { Text(message, color = MaterialTheme.colorScheme.error) }
            }

            item { Text("Children I can open now", style = MaterialTheme.typography.titleMedium) }
            if (state.loading && state.grants.isEmpty()) item { LinearProgressIndicator(Modifier.fillMaxWidth()) }
            if (!state.loading && state.grants.isEmpty()) item { Text("None yet.") }
            items(state.grants, key = { it.child.id }) { grant ->
                GrantCard(grant) { onOpenChild(grant.child.id) }
            }
        }
    }
}

@Composable
private fun GrantCard(grant: ProviderGrant, onClick: () -> Unit) {
    ElevatedCard(modifier = Modifier.fillMaxWidth().clickable(onClick = onClick)) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(grant.child.name, style = MaterialTheme.typography.titleMedium)
            Text(ageText(grant.child.dateOfBirth))
            Text(
                "Access until ${formatDateTime(grant.accessExpiresAt)} " +
                        "(${timeLeftText(grant.accessExpiresAt)} left)",
                style = MaterialTheme.typography.bodySmall,
            )
        }
    }
}