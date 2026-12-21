package com.example.vaxitrack.ui.children

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.vaxitrack.BuildConfig
import com.example.vaxitrack.data.repository.Child
import com.example.vaxitrack.ui.common.ageText
import com.example.vaxitrack.ui.common.doseTitle
import com.example.vaxitrack.ui.common.formatDate

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChildrenListScreen(
    onAddChild: () -> Unit,
    onOpenChild: (Int) -> Unit,
    onLogout: () -> Unit,
    viewModel: ChildrenListViewModel = viewModel(factory = ChildrenListViewModel.Factory),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    var askNotifications by remember { mutableStateOf(false) }
    val permissionLauncher =
        rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { }
    val notificationsEnabled = NotificationManagerCompat.from(context).areNotificationsEnabled()

    // Runs again whenever this screen comes back (after adding a child or marking doses)
    LaunchedEffect(Unit) { viewModel.load() }
    LaunchedEffect(state.sessionExpired) { if (state.sessionExpired) onLogout() }
    LaunchedEffect(Unit) {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED &&
            !viewModel.notificationsAsked()
        ) {
            askNotifications = true
        }
    }

    if (askNotifications) {
        AlertDialog(
            onDismissRequest = {
                askNotifications = false
                viewModel.markNotificationsAsked()
            },
            title = { Text("Allow reminders?") },
            text = {
                Text(
                    "VaxiTrack can remind you three days before a vaccination is due and on the day. " +
                            "This needs notifications to be allowed.",
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    askNotifications = false
                    viewModel.markNotificationsAsked()
                    permissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                }) { Text("Allow") }
            },
            dismissButton = {
                TextButton(onClick = {
                    askNotifications = false
                    viewModel.markNotificationsAsked()
                }) { Text("Not now") }
            },
        )
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("My children") },
                actions = {
                    if (BuildConfig.DEBUG) {
                        TextButton(onClick = viewModel::testReminder) { Text("Test") }
                    }
                    TextButton(onClick = onLogout) { Text("Log out") }
                },
            )
        },
        floatingActionButton = {
            ExtendedFloatingActionButton(onClick = onAddChild) { Text("Add child") }
        },
    ) { padding ->
        Box(modifier = Modifier.fillMaxSize().padding(padding)) {
            when {
                state.loading && state.children.isEmpty() ->
                    CircularProgressIndicator(Modifier.align(Alignment.Center))

                state.error != null && state.children.isEmpty() ->
                    Column(
                        modifier = Modifier.align(Alignment.Center).padding(24.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text(state.error ?: "", color = MaterialTheme.colorScheme.error)
                        Button(onClick = viewModel::load) { Text("Try again") }
                    }

                state.children.isEmpty() ->
                    Text(
                        "No children yet. Tap Add child to start.",
                        modifier = Modifier.align(Alignment.Center).padding(24.dp),
                    )

                else -> LazyColumn(
                    contentPadding = PaddingValues(start = 16.dp, top = 16.dp, end = 16.dp, bottom = 88.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    if (!notificationsEnabled) {
                        item {
                            NotificationsOffCard {
                                context.startActivity(
                                    Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                                        .putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName),
                                )
                            }
                        }
                    }
                    state.error?.let { message ->
                        item { Text(message, color = MaterialTheme.colorScheme.error) }
                    }
                    items(state.children, key = { it.id }) { child ->
                        ChildCard(child, state.summaries[child.id]) { onOpenChild(child.id) }
                    }
                }
            }
        }
    }
}

@Composable
private fun NotificationsOffCard(onOpenSettings: () -> Unit) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Notifications are off, so reminders cannot be shown.")
            OutlinedButton(onClick = onOpenSettings) { Text("Open settings") }
        }
    }
}

@Composable
private fun ChildCard(child: Child, summary: ChildSummary?, onClick: () -> Unit) {
    ElevatedCard(modifier = Modifier.fillMaxWidth().clickable(onClick = onClick)) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(child.name, style = MaterialTheme.typography.titleMedium)
            Text(ageText(child.dateOfBirth))
            Text("Born ${formatDate(child.dateOfBirth)}", style = MaterialTheme.typography.bodySmall)
            if (child.regionalVaccinesEnabled) {
                Text("Regional vaccines on", style = MaterialTheme.typography.bodySmall)
            }
            summary?.let { s ->
                if (s.overdue > 0) {
                    Text("${s.overdue} overdue", color = MaterialTheme.colorScheme.error)
                }
                if (s.notSure > 0) {
                    Text("${s.notSure} not sure", color = MaterialTheme.colorScheme.tertiary)
                }
                s.next?.let { Text("Next: ${doseTitle(it)}, ${formatDate(it.dueDate)}") }
            }
        }
    }
}