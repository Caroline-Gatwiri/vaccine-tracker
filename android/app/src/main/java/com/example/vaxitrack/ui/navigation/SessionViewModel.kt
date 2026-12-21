package com.example.vaxitrack.ui.navigation

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.vaxitrack.VaxiTrackApp
import com.example.vaxitrack.data.repository.AuthRepository
import com.example.vaxitrack.reminders.ReminderScheduler
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

class SessionViewModel(
    private val repo: AuthRepository,
    private val reminders: ReminderScheduler,
) : ViewModel() {
    private val _startRoute = MutableStateFlow<String?>(null)
    val startRoute: StateFlow<String?> = _startRoute

    init {
        viewModelScope.launch { _startRoute.value = routeFor(repo.restoreSession()) }
    }

    fun logout() {
        repo.logout()
        reminders.cancelAll()
    }

    companion object {
        val Factory: ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                SessionViewModel(app.container.authRepository, app.container.reminderScheduler)
            }
        }
    }
}