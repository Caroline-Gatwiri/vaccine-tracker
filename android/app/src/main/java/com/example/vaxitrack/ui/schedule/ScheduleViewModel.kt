package com.example.vaxitrack.ui.schedule

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.vaxitrack.VaxiTrackApp
import com.example.vaxitrack.data.api.isUnauthorized
import com.example.vaxitrack.data.api.toUserMessage
import com.example.vaxitrack.data.repository.Child
import com.example.vaxitrack.data.repository.ChildrenRepository
import com.example.vaxitrack.data.repository.Schedule
import com.example.vaxitrack.data.repository.ScheduleRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.LocalDate
import com.example.vaxitrack.reminders.ReminderScheduler

enum class ScheduleTab(val label: String) {
    OVERDUE("Overdue"),
    UPCOMING("Upcoming"),
    GIVEN("Given"),
    NOT_SURE("Not sure"),
}

data class ScheduleUiState(
    val loading: Boolean = true,
    val child: Child? = null,
    val schedule: Schedule? = null,
    val tab: ScheduleTab = ScheduleTab.UPCOMING,
    val busy: Boolean = false,
    val error: String? = null,
    val sessionExpired: Boolean = false,
)

class ScheduleViewModel(
    private val children: ChildrenRepository,
    private val schedules: ScheduleRepository,
    private val reminders: ReminderScheduler,
    private val childId: Int,
) : ViewModel() {
    private val _state = MutableStateFlow(ScheduleUiState())
    val state: StateFlow<ScheduleUiState> = _state
    private var tabChosen = false

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val child = children.get(childId)
                val schedule = schedules.schedule(childId)
                reminders.rescheduleChild(child, schedule)
                _state.update {
                    it.copy(
                        loading = false,
                        child = child,
                        schedule = schedule,
                        tab = if (tabChosen) it.tab else defaultTab(schedule),
                    )
                }
                tabChosen = true
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e)
            }
        }
    }

    fun selectTab(tab: ScheduleTab) {
        tabChosen = true
        _state.update { it.copy(tab = tab) }
    }

    fun markGiven(recordId: Int, date: LocalDate) = change { schedules.markGiven(recordId, date) }

    fun undo(recordId: Int) = change { schedules.undo(recordId) }

    fun markNotGiven(recordId: Int) = change { schedules.markNotGiven(childId, recordId) }

    private fun change(block: suspend () -> Schedule) {
        viewModelScope.launch {
            _state.update { it.copy(busy = true, error = null) }
            try {
                val schedule = block()
                _state.value.child?.let { reminders.rescheduleChild(it, schedule) }
                _state.update { it.copy(busy = false, schedule = schedule) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e)
            }
        }
    }

    private fun fail(e: Exception) {
        if (e.isUnauthorized()) {
            _state.update { it.copy(loading = false, busy = false, sessionExpired = true) }
        } else {
            _state.update { it.copy(loading = false, busy = false, error = e.toUserMessage()) }
        }
    }

    private fun defaultTab(s: Schedule) = when {
        s.overdue.isNotEmpty() -> ScheduleTab.OVERDUE
        s.notSure.isNotEmpty() -> ScheduleTab.NOT_SURE
        else -> ScheduleTab.UPCOMING
    }

    companion object {
        fun factory(childId: Int): ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                ScheduleViewModel(
                    app.container.childrenRepository,
                    app.container.scheduleRepository,
                    app.container.reminderScheduler,
                    childId,
                )
            }
        }
    }
}