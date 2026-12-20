package com.example.vaxitrack.ui.children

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
import com.example.vaxitrack.data.repository.Dose
import com.example.vaxitrack.data.repository.Schedule
import com.example.vaxitrack.data.repository.ScheduleRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ChildSummary(val overdue: Int, val notSure: Int, val next: Dose?)

private fun Schedule.toSummary() = ChildSummary(overdue.size, notSure.size, upcoming.firstOrNull())

data class ChildrenUiState(
    val loading: Boolean = false,
    val children: List<Child> = emptyList(),
    val summaries: Map<Int, ChildSummary> = emptyMap(),
    val error: String? = null,
    val sessionExpired: Boolean = false,
)

class ChildrenListViewModel(
    private val repo: ChildrenRepository,
    private val schedules: ScheduleRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(ChildrenUiState())
    val state: StateFlow<ChildrenUiState> = _state

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val list = repo.list()
                _state.update { it.copy(loading = false, children = list) }
                val summaries = loadSummaries(list)
                _state.update { it.copy(summaries = summaries) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (e.isUnauthorized()) {
                    _state.update { it.copy(loading = false, sessionExpired = true) }
                } else {
                    _state.update { it.copy(loading = false, error = e.toUserMessage()) }
                }
            }
        }
    }

    private suspend fun loadSummaries(list: List<Child>): Map<Int, ChildSummary> = coroutineScope {
        list.map { child -> async { child.id to summaryFor(child.id) } }
            .awaitAll()
            .mapNotNull { (id, summary) -> summary?.let { id to it } }
            .toMap()
    }

    // A failed summary is skipped: the card still shows without it
    private suspend fun summaryFor(childId: Int): ChildSummary? = try {
        schedules.schedule(childId).toSummary()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        null
    }

    companion object {
        val Factory: ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                ChildrenListViewModel(
                    app.container.childrenRepository,
                    app.container.scheduleRepository,
                )
            }
        }
    }
}