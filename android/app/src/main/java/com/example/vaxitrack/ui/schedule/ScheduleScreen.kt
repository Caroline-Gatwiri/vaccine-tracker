package com.example.vaxitrack.ui.schedule

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.vaxitrack.data.repository.Dose
import com.example.vaxitrack.data.repository.Schedule
import com.example.vaxitrack.ui.common.doseTitle
import com.example.vaxitrack.ui.common.formatDate
import com.example.vaxitrack.ui.common.todayInKenya
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ScheduleScreen(
    childId: Int,
    onBack: () -> Unit,
    onShare: () -> Unit,
    onSessionExpired: () -> Unit,
    viewModel: ScheduleViewModel = viewModel(
        key = "schedule_$childId",
        factory = ScheduleViewModel.factory(childId),
    ),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var givenFor by remember { mutableStateOf<Dose?>(null) }

    LaunchedEffect(state.sessionExpired) { if (state.sessionExpired) onSessionExpired() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(state.child?.name ?: "Schedule") },
                navigationIcon = { TextButton(onClick = onBack) { Text("Back") } },
                actions = { TextButton(onClick = onShare) { Text("Share") } },
            )
        },
    ) { padding ->
        Box(modifier = Modifier.fillMaxSize().padding(padding)) {
            val schedule = state.schedule
            when {
                state.loading && schedule == null ->
                    CircularProgressIndicator(Modifier.align(Alignment.Center))

                schedule == null ->
                    Column(
                        modifier = Modifier.align(Alignment.Center).padding(24.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text(
                            state.error ?: "Could not load the schedule.",
                            color = MaterialTheme.colorScheme.error,
                        )
                        Button(onClick = viewModel::load) { Text("Try again") }
                    }

                else -> ScheduleContent(
                    state = state,
                    schedule = schedule,
                    onTab = viewModel::selectTab,
                    onGiven = { givenFor = it },
                    onUndo = { viewModel.undo(it.recordId) },
                    onNotGiven = { viewModel.markNotGiven(it.recordId) },
                )
            }
        }
    }

    val dose = givenFor
    val child = state.child
    if (dose != null && child != null) {
        GivenDateDialog(
            dose = dose,
            dob = child.dateOfBirth,
            onConfirm = { date ->
                givenFor = null
                viewModel.markGiven(dose.recordId, date)
            },
            onDismiss = { givenFor = null },
        )
    }
}

@Composable
private fun ScheduleContent(
    state: ScheduleUiState,
    schedule: Schedule,
    onTab: (ScheduleTab) -> Unit,
    onGiven: (Dose) -> Unit,
    onUndo: (Dose) -> Unit,
    onNotGiven: (Dose) -> Unit,
) {
    fun dosesFor(tab: ScheduleTab) = when (tab) {
        ScheduleTab.OVERDUE -> schedule.overdue
        ScheduleTab.UPCOMING -> schedule.upcoming
        ScheduleTab.GIVEN -> schedule.given
        ScheduleTab.NOT_SURE -> schedule.notSure
    }

    val doses = dosesFor(state.tab)

    Column(modifier = Modifier.fillMaxSize()) {
        Row(
            modifier = Modifier
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            ScheduleTab.entries.forEach { tab ->
                FilterChip(
                    selected = state.tab == tab,
                    onClick = { onTab(tab) },
                    label = { Text("${tab.label} ${dosesFor(tab).size}") },
                )
            }
        }
        if (state.busy) LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
        state.error?.let {
            Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(horizontal = 16.dp))
        }
        LazyColumn(
            modifier = Modifier.weight(1f),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (doses.isEmpty()) item { Text(emptyText(state.tab)) }
            items(doses, key = { it.recordId }) { dose ->
                DoseCard(dose, state.tab, state.busy, onGiven, onUndo, onNotGiven)
            }
        }
        Text(
            "This app does not replace your child's booklet or a health worker's advice.",
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.padding(16.dp),
        )
    }
}

private fun emptyText(tab: ScheduleTab) = when (tab) {
    ScheduleTab.OVERDUE -> "Nothing is overdue."
    ScheduleTab.UPCOMING -> "No doses coming up."
    ScheduleTab.GIVEN -> "No doses marked as given yet."
    ScheduleTab.NOT_SURE -> "No doses to check."
}

@Composable
private fun DoseCard(
    dose: Dose,
    tab: ScheduleTab,
    busy: Boolean,
    onGiven: (Dose) -> Unit,
    onUndo: (Dose) -> Unit,
    onNotGiven: (Dose) -> Unit,
) {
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
            if (tab == ScheduleTab.NOT_SURE) {
                Text(
                    "Check your child's booklet or ask your clinic.",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
            when {
                given && dose.source == "parent-reported" ->
                    OutlinedButton(onClick = { onUndo(dose) }, enabled = !busy) { Text("Undo") }

                given ->
                    Text(
                        "Recorded by health care personnel. It cannot be changed here.",
                        style = MaterialTheme.typography.bodySmall,
                    )

                else -> Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { onGiven(dose) }, enabled = !busy) { Text("Mark given") }
                    if (tab == ScheduleTab.NOT_SURE) {
                        OutlinedButton(onClick = { onNotGiven(dose) }, enabled = !busy) { Text("Not given") }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GivenDateDialog(
    dose: Dose,
    dob: LocalDate,
    onConfirm: (LocalDate) -> Unit,
    onDismiss: () -> Unit,
) {
    val today = todayInKenya()
    val initial = if (dose.dueDate.isAfter(today)) today else dose.dueDate
    val dobMillis = dob.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
    val todayMillis = today.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
    val pickerState = rememberDatePickerState(
        initialSelectedDateMillis = initial.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli(),
        yearRange = dob.year..today.year,
        selectableDates = object : SelectableDates {
            override fun isSelectableDate(utcTimeMillis: Long): Boolean =
                utcTimeMillis in dobMillis..todayMillis
        },
    )
    DatePickerDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            TextButton(onClick = {
                pickerState.selectedDateMillis?.let { millis ->
                    onConfirm(Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate())
                }
            }) { Text("Save") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } },
    ) {
        DatePicker(state = pickerState)
    }
}