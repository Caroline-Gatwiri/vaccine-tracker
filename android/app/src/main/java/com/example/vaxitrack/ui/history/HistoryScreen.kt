package com.example.vaxitrack.ui.history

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
import com.example.vaxitrack.data.repository.Dose
import com.example.vaxitrack.ui.common.doseTitle
import com.example.vaxitrack.ui.common.formatDate

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HistoryScreen(
    childId: Int,
    onFinished: () -> Unit,
    onBack: () -> Unit,
    onSessionExpired: () -> Unit,
    viewModel: HistoryViewModel = viewModel(
        key = "history_$childId",
        factory = HistoryViewModel.factory(childId),
    ),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(state.finished) { if (state.finished) onFinished() }
    LaunchedEffect(state.sessionExpired) { if (state.sessionExpired) onSessionExpired() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Past doses") },
                navigationIcon = { TextButton(onClick = onBack) { Text("Back") } },
            )
        },
    ) { padding ->
        Box(modifier = Modifier.fillMaxSize().padding(padding)) {
            when {
                state.loading -> CircularProgressIndicator(Modifier.align(Alignment.Center))

                state.error != null && state.doses.isEmpty() ->
                    Column(
                        modifier = Modifier.align(Alignment.Center).padding(24.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text(state.error ?: "", color = MaterialTheme.colorScheme.error)
                        Button(onClick = viewModel::load) { Text("Try again") }
                    }

                // No past-due doses: the screen is already moving on to the schedule
                state.doses.isEmpty() -> CircularProgressIndicator(Modifier.align(Alignment.Center))

                else -> Column(modifier = Modifier.fillMaxSize()) {
                    LazyColumn(
                        modifier = Modifier.weight(1f),
                        contentPadding = PaddingValues(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        item {
                            val n = state.doses.size
                            Text(
                                if (n == 1) "1 dose was due before today. Was it given?"
                                else "$n doses were due before today. Was each one given?",
                            )
                        }
                        item {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = { viewModel.setAll(PastChoice.GIVEN) }) {
                                    Text("All given")
                                }
                                OutlinedButton(onClick = { viewModel.setAll(PastChoice.NOT_SURE) }) {
                                    Text("All not sure")
                                }
                            }
                        }
                        items(state.doses, key = { it.recordId }) { dose ->
                            PastDoseCard(
                                dose = dose,
                                choice = state.choices[dose.recordId] ?: PastChoice.NOT_SURE,
                                onChoice = { viewModel.setChoice(dose.recordId, it) },
                            )
                        }
                        item {
                            Text(
                                "Doses marked Given get their due date as the date given. To change one later, " +
                                        "open the schedule, tap Undo, then Mark given with the right date.",
                                style = MaterialTheme.typography.bodySmall,
                            )
                        }
                    }
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                        Button(
                            onClick = viewModel::save,
                            enabled = !state.saving,
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            if (state.saving) {
                                CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                            } else {
                                Text("Save")
                            }
                        }
                        TextButton(
                            onClick = viewModel::skip,
                            enabled = !state.saving,
                            modifier = Modifier.fillMaxWidth(),
                        ) { Text("Skip for now") }
                    }
                }
            }
        }
    }
}

@Composable
private fun PastDoseCard(dose: Dose, choice: PastChoice, onChoice: (PastChoice) -> Unit) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(doseTitle(dose), style = MaterialTheme.typography.titleSmall)
            Text("Due ${formatDate(dose.dueDate)}", style = MaterialTheme.typography.bodySmall)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = choice == PastChoice.GIVEN,
                    onClick = { onChoice(PastChoice.GIVEN) },
                    label = { Text("Given") },
                )
                FilterChip(
                    selected = choice == PastChoice.NOT_GIVEN,
                    onClick = { onChoice(PastChoice.NOT_GIVEN) },
                    label = { Text("Not given") },
                )
                FilterChip(
                    selected = choice == PastChoice.NOT_SURE,
                    onClick = { onChoice(PastChoice.NOT_SURE) },
                    label = { Text("Not sure") },
                )
            }
        }
    }
}