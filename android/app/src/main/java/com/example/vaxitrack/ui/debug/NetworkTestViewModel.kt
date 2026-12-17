package com.example.vaxitrack.ui.debug

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.vaxitrack.data.api.ApiClient
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

data class NetworkTestState(
    val loading: Boolean = false,
    val text: String = "Press a button",
)

class NetworkTestViewModel : ViewModel() {
    private val _state = MutableStateFlow(NetworkTestState())
    val state: StateFlow<NetworkTestState> = _state

    fun callHealth() = load { ApiClient.service.health().string() }

    fun callVaccines() = load { ApiClient.service.vaccines().string() }

    private fun load(block: suspend () -> String) {
        viewModelScope.launch {
            _state.value = NetworkTestState(loading = true, text = "Loading...")
            _state.value = try {
                NetworkTestState(text = block())
            } catch (e: Exception) {
                NetworkTestState(text = "Error: ${e.javaClass.simpleName}: ${e.message}")
            }
        }
    }
}