package com.example.vaxitrack.ui.share

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.vaxitrack.data.repository.AccessCode
import com.example.vaxitrack.data.repository.AccessLogEntry
import com.example.vaxitrack.ui.common.formatDateTime
import com.example.vaxitrack.ui.common.timeLeftText

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ShareScreen(
    childId: Int,
    onBack: () -> Unit,
    onSessionExpired: () -> Unit,
    viewModel: ShareViewModel = viewModel(
        key = "share_$childId",
        factory = ShareViewModel.factory(childId),
    ),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(state.sessionExpired) { if (state.sessionExpired) onSessionExpired() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Share with clinic") },
                navigationIcon = { TextButton(onClick = onBack) { Text("Back") } },
                actions = { TextButton(onClick = viewModel::load) { Text("Refresh") } },
            )
        },
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (state.loading || state.busy) item { LinearProgressIndicator(Modifier.fillMaxWidth()) }
            state.childName?.let { name ->
                item { Text("Child: $name", style = MaterialTheme.typography.titleMedium) }
            }
            item {
                Text(
                    "Give the code to the health worker at the clinic. They enter it in VaxiTrack " +
                            "to open this child's record. A code works for a limited time and you can " +
                            "cancel it at any time.",
                )
            }
            item {
                Button(
                    onClick = viewModel::createCode,
                    enabled = !state.busy && !state.loading,
                    modifier = Modifier.fillMaxWidth(),
                ) { Text("Create access code") }
            }
            state.error?.let { message ->
                item { Text(message, color = MaterialTheme.colorScheme.error) }
            }

            item { Text("Codes", style = MaterialTheme.typography.titleMedium) }
            if (state.codes.isEmpty() && !state.loading) item { Text("No codes yet.") }
            items(state.codes, key = { it.grantId }) { code ->
                CodeCard(code, state.busy) { viewModel.revoke(code.grantId) }
            }

            item { Text("Access log", style = MaterialTheme.typography.titleMedium) }
            if (state.log.isEmpty() && !state.loading) item { Text("No activity yet.") }
            items(state.log, key = { it.id }) { entry -> LogRow(entry) }
        }
    }
}

@Composable
private fun CodeCard(code: AccessCode, busy: Boolean, onRevoke: () -> Unit) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            val value = code.code
            if (code.status == "waiting" && value != null) {
                Text(value.chunked(3).joinToString(" "), style = MaterialTheme.typography.headlineMedium)
            }
            Text(statusText(code.status), style = MaterialTheme.typography.titleSmall)
            when (code.status) {
                "waiting" -> Text(
                    "Expires in ${timeLeftText(code.expiresAt)} (${formatDateTime(code.expiresAt)})",
                )

                "in_use" -> {
                    val who = code.providerName ?: "a health worker"
                    val where = code.facilityName?.let { ", $it" } ?: ""
                    Text("Used by $who$where")
                    Text("Access until ${formatDateTime(code.expiresAt)}")
                }

                "revoked" -> code.revokedAt?.let { Text("Revoked ${formatDateTime(it)}") }
                else -> Text("Expired ${formatDateTime(code.expiresAt)}")
            }
            if (code.status == "waiting" || code.status == "in_use") {
                OutlinedButton(onClick = onRevoke, enabled = !busy) { Text("Revoke") }
            }
        }
    }
}

private fun statusText(status: String) = when (status) {
    "waiting" -> "Waiting for the clinic"
    "in_use" -> "In use"
    "expired" -> "Expired"
    "revoked" -> "Revoked"
    else -> status
}

@Composable
private fun LogRow(entry: AccessLogEntry) {
    val who = if (entry.userRole == "parent") {
        "You"
    } else {
        val name = entry.userName ?: "Unknown"
        entry.facilityName?.let { "$name, $it" } ?: name
    }
    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Text("${actionText(entry.action)} by $who")
        entry.detail?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
        Text(formatDateTime(entry.at), style = MaterialTheme.typography.bodySmall)
    }
}

private fun actionText(action: String) = when (action) {
    "GRANT_CREATED" -> "Code created"
    "GRANT_REDEEMED" -> "Code used"
    "GRANT_REVOKED" -> "Code revoked"
    "RECORD_VIEWED" -> "Record viewed"
    "DOSE_RECORDED" -> "Dose recorded"
    else -> action
}