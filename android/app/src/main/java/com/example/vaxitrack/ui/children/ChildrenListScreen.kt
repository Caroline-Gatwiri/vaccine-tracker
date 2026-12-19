package com.example.vaxitrack.ui.children

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.vaxitrack.data.repository.Child
import com.example.vaxitrack.ui.common.ageText
import com.example.vaxitrack.ui.common.formatDate

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChildrenListScreen(
    onAddChild: () -> Unit,
    onLogout: () -> Unit,
    viewModel: ChildrenListViewModel = viewModel(factory = ChildrenListViewModel.Factory),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    // Runs again whenever this screen comes back (for example after adding a child)
    LaunchedEffect(Unit) { viewModel.load() }
    LaunchedEffect(state.sessionExpired) { if (state.sessionExpired) onLogout() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("My children") },
                actions = { TextButton(onClick = onLogout) { Text("Log out") } },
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
                    state.error?.let { message ->
                        item { Text(message, color = MaterialTheme.colorScheme.error) }
                    }
                    items(state.children, key = { it.id }) { child -> ChildCard(child) }
                }
            }
        }
    }
}

@Composable
private fun ChildCard(child: Child) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(child.name, style = MaterialTheme.typography.titleMedium)
            Text(ageText(child.dateOfBirth))
            Text("Born ${formatDate(child.dateOfBirth)}", style = MaterialTheme.typography.bodySmall)
            if (child.regionalVaccinesEnabled) {
                Text("Regional vaccines on", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}