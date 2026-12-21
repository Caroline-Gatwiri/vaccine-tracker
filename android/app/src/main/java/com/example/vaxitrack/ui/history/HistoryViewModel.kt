package com.example.vaxitrack.ui.history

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
import com.example.vaxitrack.data.repository.HistoryChoice
import com.example.vaxitrack.data.repository.ScheduleRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class PastChoice { GIVEN, NOT_GIVEN, NOT_SURE }

data class HistoryUiState(
    val loading: Boolean = true,
    val doses: List<Dose> = emptyList(),
    val choices: Map<Int, PastChoice> = emptyMap(),
    val saving: Boolean = false,
    val error: String? = null,
    val sessionExpired: Boolean = false,
    val finished: Boolean = false,
)

class HistoryViewModel(
    private val schedules: ScheduleRepository,
    private val childId: Int,
) : ViewModel() {
    private val _state = MutableStateFlow(HistoryUiState())
    val state: StateFlow<HistoryUiState> = _state

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val doses = schedules.schedule(childId).notSure
                _state.update {
                    it.copy(
                        loading = false,
                        doses = doses,
                        choices = doses.associate { dose -> dose.recordId to PastChoice.NOT_SURE },
                        finished = doses.isEmpty(),
                    )
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e)
            }
        }
    }

    fun setChoice(recordId: Int, choice: PastChoice) {
        _state.update { it.copy(choices = it.choices + (recordId to choice)) }
    }

    fun setAll(choice: PastChoice) {
        _state.update { s -> s.copy(choices = s.doses.associate { it.recordId to choice }) }
    }

    fun skip() {
        _state.update { it.copy(finished = true) }
    }

    fun save() {
        val current = _state.value
        val items = current.doses.mapNotNull { dose ->
            when (current.choices[dose.recordId]) {
                PastChoice.GIVEN -> HistoryChoice(dose.recordId, "given", dose.dueDate)
                PastChoice.NOT_GIVEN -> HistoryChoice(dose.recordId, "not_given")
                else -> null
            }
        }
        if (items.isEmpty()) {
            _state.update { it.copy(finished = true) }
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(saving = true, error = null) }
            try {
                schedules.setHistory(childId, items)
                _state.update { it.copy(saving = false, finished = true) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e)
            }
        }
    }

    private fun fail(e: Exception) {
        if (e.isUnauthorized()) {
            _state.update { it.copy(loading = false, saving = false, sessionExpired = true) }
        } else {
            _state.update { it.copy(loading = false, saving = false, error = e.toUserMessage()) }
        }
    }

    companion object {
        fun factory(childId: Int): ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                HistoryViewModel(app.container.scheduleRepository, childId)
            }
        }
    }
}