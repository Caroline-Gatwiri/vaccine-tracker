package com.example.vaxitrack.ui.provider

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.vaxitrack.VaxiTrackApp
import com.example.vaxitrack.data.api.isUnauthorized
import com.example.vaxitrack.data.api.toUserMessage
import com.example.vaxitrack.data.repository.Dose
import com.example.vaxitrack.data.repository.DoseWarning
import com.example.vaxitrack.data.repository.ProviderChildView
import com.example.vaxitrack.data.repository.ProviderRepository
import com.example.vaxitrack.ui.schedule.ScheduleTab
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException
import java.time.LocalDate

data class ProviderChildState(
    val loading: Boolean = true,
    val view: ProviderChildView? = null,
    val tab: ScheduleTab = ScheduleTab.UPCOMING,
    val busy: Boolean = false,
    val error: String? = null,
    val accessEnded: Boolean = false,
    val sessionExpired: Boolean = false,
    val recordFor: Dose? = null,
    val warnings: List<DoseWarning>? = null,
)

class ProviderChildViewModel(
    private val repo: ProviderRepository,
    private val childId: Int,
) : ViewModel() {
    private val _state = MutableStateFlow(ProviderChildState())
    val state: StateFlow<ProviderChildState> = _state
    private var tabChosen = false

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null, accessEnded = false) }
            try {
                val view = repo.child(childId)
                _state.update {
                    it.copy(
                        loading = false,
                        view = view,
                        tab = if (tabChosen) it.tab else defaultTab(view),
                    )
                }
                tabChosen = true
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (e is HttpException && e.code() == 404) {
                    _state.update { it.copy(loading = false, accessEnded = true) }
                } else {
                    fail(e)
                }
            }
        }
    }

    fun selectTab(tab: ScheduleTab) {
        tabChosen = true
        _state.update { it.copy(tab = tab) }
    }

    fun openForm(dose: Dose) = _state.update { it.copy(recordFor = dose, warnings = null, error = null) }

    fun closeForm() = _state.update { it.copy(recordFor = null, warnings = null, error = null) }

    fun clearWarnings() = _state.update { if (it.warnings == null) it else it.copy(warnings = null) }

    /** Checks the dose first. With no warnings it is recorded at once. */
    fun submit(date: LocalDate, batch: String, notes: String) {
        val dose = _state.value.recordFor ?: return
        viewModelScope.launch {
            _state.update { it.copy(busy = true, error = null) }
            try {
                val warnings = repo.check(childId, dose.recordId, date, batch, notes)
                if (warnings.isEmpty()) {
                    recordNow(dose, date, batch, notes)
                } else {
                    _state.update { it.copy(busy = false, warnings = warnings) }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e)
            }
        }
    }

    /** Records the dose after the provider has seen the warnings. */
    fun confirm(date: LocalDate, batch: String, notes: String) {
        val dose = _state.value.recordFor ?: return
        viewModelScope.launch {
            _state.update { it.copy(busy = true, error = null) }
            try {
                recordNow(dose, date, batch, notes)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e)
            }
        }
    }

    private suspend fun recordNow(dose: Dose, date: LocalDate, batch: String, notes: String) {
        val schedule = repo.record(childId, dose.recordId, date, batch, notes)
        _state.update { s ->
            s.copy(
                busy = false,
                view = s.view?.copy(schedule = schedule),
                recordFor = null,
                warnings = null,
            )
        }
    }

    private fun fail(e: Exception) {
        if (e.isUnauthorized()) {
            _state.update { it.copy(loading = false, busy = false, sessionExpired = true) }
        } else {
            _state.update { it.copy(loading = false, busy = false, error = e.toUserMessage()) }
        }
    }

    private fun defaultTab(view: ProviderChildView) = with(view.schedule) {
        when {
            overdue.isNotEmpty() -> ScheduleTab.OVERDUE
            notSure.isNotEmpty() -> ScheduleTab.NOT_SURE
            else -> ScheduleTab.UPCOMING
        }
    }

    companion object {
        fun factory(childId: Int): ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                ProviderChildViewModel(app.container.providerRepository, childId)
            }
        }
    }
}