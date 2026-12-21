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
import com.example.vaxitrack.data.repository.ChildrenRepository
import com.example.vaxitrack.ui.common.todayInKenya
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import java.time.LocalDate

data class AddChildUiState(
    val loading: Boolean = false,
    val error: String? = null,
    val sessionExpired: Boolean = false,
)

class AddChildViewModel(private val repo: ChildrenRepository) : ViewModel() {
    private val _state = MutableStateFlow(AddChildUiState())
    val state: StateFlow<AddChildUiState> = _state

    fun save(
        name: String,
        dob: LocalDate?,
        sex: String?,
        regional: Boolean,
        onSuccess: (Int) -> Unit
    ) {
        val trimmed = name.trim()
        val error = when {
            trimmed.isEmpty() -> "Enter the child's name."
            trimmed.length > 100 -> "The name is too long."
            dob == null -> "Choose the date of birth."
            dob.isAfter(todayInKenya()) -> "Date of birth cannot be in the future."
            else -> null
        }
        if (error != null || dob == null) {
            _state.value = AddChildUiState(error = error)
            return
        }
        viewModelScope.launch {
            _state.value = AddChildUiState(loading = true)
            try {
                val child = repo.add(trimmed, dob, sex, regional)
                _state.value = AddChildUiState()
                onSuccess(child.id)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.value = if (e.isUnauthorized()) {
                    AddChildUiState(sessionExpired = true)
                } else {
                    AddChildUiState(error = e.toUserMessage())
                }
            }
        }
    }

    companion object {
        val Factory: ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                AddChildViewModel(app.container.childrenRepository)
            }
        }
    }
}