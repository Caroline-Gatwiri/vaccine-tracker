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
import com.example.vaxitrack.data.repository.ProviderGrant
import com.example.vaxitrack.data.repository.ProviderRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ProviderHomeState(
    val loading: Boolean = false,
    val grants: List<ProviderGrant> = emptyList(),
    val opening: Boolean = false,
    val error: String? = null,
    val sessionExpired: Boolean = false,
)

class ProviderHomeViewModel(private val repo: ProviderRepository) : ViewModel() {
    private val _state = MutableStateFlow(ProviderHomeState())
    val state: StateFlow<ProviderHomeState> = _state

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true) }
            try {
                val grants = repo.grants()
                _state.update { it.copy(loading = false, grants = grants) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e)
            }
        }
    }

    fun open(code: String, onOpened: (Int) -> Unit) {
        if (code.length != 6 || !code.all { it.isDigit() }) {
            _state.update { it.copy(error = "Enter the 6-digit code.") }
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(opening = true, error = null) }
            try {
                val grant = repo.redeem(code)
                _state.update { it.copy(opening = false) }
                onOpened(grant.child.id)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                fail(e)
            }
        }
    }

    private fun fail(e: Exception) {
        if (e.isUnauthorized()) {
            _state.update { it.copy(loading = false, opening = false, sessionExpired = true) }
        } else {
            _state.update { it.copy(loading = false, opening = false, error = e.toUserMessage()) }
        }
    }

    companion object {
        val Factory: ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                ProviderHomeViewModel(app.container.providerRepository)
            }
        }
    }
}