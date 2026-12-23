package com.example.vaxitrack.ui.provider

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.vaxitrack.data.repository.Dose
import com.example.vaxitrack.data.repository.ProviderChildView
import com.example.vaxitrack.ui.common.PickDateDialog
import com.example.vaxitrack.ui.common.ageText
import com.example.vaxitrack.ui.common.doseTitle
import com.example.vaxitrack.ui.common.formatDate
import com.example.vaxitrack.ui.common.formatDateTime
import com.example.vaxitrack.ui.common.timeLeftText
import com.example.vaxitrack.ui.common.todayInKenya
import com.example.vaxitrack.ui.schedule.ScheduleTab
import java.time.LocalDate

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProviderChildScreen(
    childId: Int,
    onBack: () -> Unit,
    onSessionExpired: () -> Unit,
    viewModel: ProviderChildViewModel = viewModel(
        key = "provider_child_$childId",
        factory = ProviderChildViewModel.factory(childId),
    ),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(state.sessionExpired) { if (state.sessionExpired) onSessionExpired() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(state.view?.grant?.child?.name ?: "Child") },
                navigationIcon = { TextButton(onClick = onBack) { Text("Back") } },
                actions = { TextButton(onClick = viewModel::load) { Text("Refresh") } },
            )
        },
    ) { padding ->
        Box(modifier = Modifier.fillMaxSize().padding(padding)) {
            val view = state.view
            when {
                state.accessEnded ->
                    Column(
                        modifier = Modifier.align(Alignment.Center).padding(24.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text("Access to this child has ended. Ask the parent for a new code.")
                        Button(onClick = onBack) { Text("Back") }
                    }

                state.loading && view == null -> CircularProgressIndicator(Modifier.align(Alignment.Center))

                view == null ->
                    Column(
                        modifier = Modifier.align(Alignment.Center).padding(24.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text(state.error ?: "Could not load the child.", color = MaterialTheme.colorScheme.error)
                        Button(onClick = viewModel::load) { Text("Try again") }
                    }

                else -> ProviderChildContent(
                    view = view,
                    tab = state.tab,
                    error = if (state.recordFor == null) state.error else null,
                    onTab = viewModel::selectTab,
                    onRecord = viewModel::openForm,
                )
            }
        }
    }

    val dose = state.recordFor
    val view = state.view
    if (dose != null && view != null) {
        RecordDoseDialog(
            dose = dose,
            dob = view.grant.child.dateOfBirth,
            busy = state.busy,
            warnings = state.warnings?.map { it.message },
            error = state.error,
            onEdited = viewModel::clearWarnings,
            onSave = viewModel::submit,
            onConfirm = viewModel::confirm,
            onDismiss = viewModel::closeForm,
        )
    }
}

@Composable
private fun ProviderChildContent(
    view: ProviderChildView,
    tab: ScheduleTab,
    error: String?,
    onTab: (ScheduleTab) -> Unit,
    onRecord: (Dose) -> Unit,
) {
    val schedule = view.schedule
    fun dosesFor(t: ScheduleTab) = when (t) {
        ScheduleTab.OVERDUE -> schedule.overdue
        ScheduleTab.UPCOMING -> schedule.upcoming
        ScheduleTab.GIVEN -> schedule.given
        ScheduleTab.NOT_SURE -> schedule.notSure
    }
    val doses = dosesFor(tab)

    Column(modifier = Modifier.fillMaxSize()) {
        Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
            Text(ageText(view.grant.child.dateOfBirth))
            Text(
                "Access until ${formatDateTime(view.grant.accessExpiresAt)} " +
                        "(${timeLeftText(view.grant.accessExpiresAt)} left)",
                style = MaterialTheme.typography.bodySmall,
            )
        }
        Row(
            modifier = Modifier
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            ScheduleTab.entries.forEach { t ->
                FilterChip(
                    selected = tab == t,
                    onClick = { onTab(t) },
                    label = { Text("${t.label} ${dosesFor(t).size}") },
                )
            }
        }
        error?.let {
            Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(horizontal = 16.dp))
        }
        LazyColumn(
            modifier = Modifier.weight(1f),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (doses.isEmpty()) item { Text("No doses here.") }
            items(doses, key = { it.recordId }) { dose -> ProviderDoseCard(dose, onRecord) }
        }
        Text(
            "Doses reported by the parent cannot be changed here. Check the child's booklet.",
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.padding(16.dp),
        )
    }
}

@Composable
private fun ProviderDoseCard(dose: Dose, onRecord: (Dose) -> Unit) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(doseTitle(dose), style = MaterialTheme.typography.titleSmall)
            val given = dose.status == "given"
            Text(
                if (given && dose.administeredDate != null) {
                    "Given ${formatDate(dose.administeredDate)}"
                } else {
                    "Due ${formatDate(dose.dueDate)}"
                },
            )
            dose.source?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
            dose.batchNumber?.let { Text("Batch $it", style = MaterialTheme.typography.bodySmall) }
            dose.facilityName?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
            if (!given) {
                Button(onClick = { onRecord(dose) }) { Text("Record dose") }
            }
        }
    }
}

@Composable
private fun RecordDoseDialog(
    dose: Dose,
    dob: LocalDate,
    busy: Boolean,
    warnings: List<String>?,
    error: String?,
    onEdited: () -> Unit,
    onSave: (LocalDate, String, String) -> Unit,
    onConfirm: (LocalDate, String, String) -> Unit,
    onDismiss: () -> Unit,
) {
    val today = todayInKenya()
    val initial = if (dose.dueDate.isAfter(today)) today else dose.dueDate
    var dateIso by rememberSaveable { mutableStateOf(initial.toString()) }
    var batch by rememberSaveable { mutableStateOf("") }
    var notes by rememberSaveable { mutableStateOf("") }
    var showPicker by remember { mutableStateOf(false) }
    val date = LocalDate.parse(dateIso)

    AlertDialog(
        onDismissRequest = { if (!busy) onDismiss() },
        title = { Text("Record dose") },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(doseTitle(dose))
                OutlinedButton(onClick = { showPicker = true }, enabled = !busy) {
                    Text("Date given: ${formatDate(date)}")
                }
                OutlinedTextField(
                    value = batch,
                    onValueChange = { batch = it.take(50); onEdited() },
                    label = { Text("Batch number (optional)") },
                    singleLine = true,
                    enabled = !busy,
                )
                OutlinedTextField(
                    value = notes,
                    onValueChange = { notes = it.take(300); onEdited() },
                    label = { Text("Notes (optional)") },
                    enabled = !busy,
                )
                warnings?.forEach { message ->
                    Text(message, color = MaterialTheme.colorScheme.error)
                }
                if (warnings != null) {
                    Text(
                        "Check the child's booklet. You can still record this dose.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
                error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            }
        },
        confirmButton = {
            TextButton(
                onClick = { if (warnings == null) onSave(date, batch, notes) else onConfirm(date, batch, notes) },
                enabled = !busy,
            ) { Text(if (warnings == null) "Save" else "Record anyway") }
        },
        dismissButton = { TextButton(onClick = onDismiss, enabled = !busy) { Text("Cancel") } },
    )

    if (showPicker) {
        PickDateDialog(
            initial = date,
            min = dob,
            max = today,
            onConfirm = { picked ->
                dateIso = picked.toString()
                showPicker = false
                onEdited()
            },
            onDismiss = { showPicker = false },
        )
    }
}