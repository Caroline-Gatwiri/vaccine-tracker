package com.example.vaxitrack.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.vaxitrack.VaxiTrackApp
import com.example.vaxitrack.data.api.toUserMessage
import com.example.vaxitrack.data.repository.AuthRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

data class AuthUiState(val loading: Boolean = false, val error: String? = null)

class AuthViewModel(private val repo: AuthRepository) : ViewModel() {
    private val _state = MutableStateFlow(AuthUiState())
    val state: StateFlow<AuthUiState> = _state

    fun login(email: String, password: String, role: String, onSuccess: (String) -> Unit) {
        if (!email.contains("@") || password.isEmpty()) {
            _state.value = AuthUiState(error = "Enter your email and password.")
            return
        }
        launchAuth(onSuccess) { repo.login(email, password, role) }
    }

    fun register(
        fullName: String,
        email: String,
        password: String,
        confirm: String,
        onSuccess: (String) -> Unit,
    ) {
        val error = when {
            fullName.isBlank() -> "Enter your full name."
            !email.contains("@") -> "Enter a valid email."
            password.length < 8 -> "Password must be at least 8 characters."
            password != confirm -> "Passwords do not match."
            else -> null
        }
        if (error != null) {
            _state.value = AuthUiState(error = error)
            return
        }
        launchAuth(onSuccess) { repo.register(fullName, email, password) }
    }

    private fun launchAuth(onSuccess: (String) -> Unit, block: suspend () -> String) {
        viewModelScope.launch {
            _state.value = AuthUiState(loading = true)
            try {
                val role = block()
                _state.value = AuthUiState()
                onSuccess(role)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _state.value = AuthUiState(error = e.toUserMessage())
            }
        }
    }

    companion object {
        val Factory: ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                AuthViewModel(app.container.authRepository)
            }
        }
    }
}