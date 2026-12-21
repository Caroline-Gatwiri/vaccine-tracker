package com.example.vaxitrack.ui.share

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.example.vaxitrack.VaxiTrackApp
import com.example.vaxitrack.data.api.isUnauthorized
import com.example.vaxitrack.data.api.toUserMessage
import com.example.vaxitrack.data.repository.AccessCode
import com.example.vaxitrack.data.repository.AccessLogEntry
import com.example.vaxitrack.data.repository.AccessRepository
import com.example.vaxitrack.data.repository.ChildrenRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ShareUiState(
    val loading: Boolean = true,
    val childName: String? = null,
    val codes: List<AccessCode> = emptyList(),
    val log: List<AccessLogEntry> = emptyList(),
    val busy: Boolean = false,
    val error: String? = null,
    val sessionExpired: Boolean = false,
)

class ShareViewModel(
    private val children: ChildrenRepository,
    private val access: AccessRepository,
    private val childId: Int,
) : ViewModel() {
    private val _state = MutableStateFlow(ShareUiState())
    val state: StateFlow<ShareUiState> = _state

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            run {
                val child = children.get(childId)
                _state.update { it.copy(childName = child.name) }
                fetch()
            }
        }
    }

    fun createCode() = act { access.createCode(childId) }

    fun revoke(grantId: Int) = act { access.revoke(grantId) }

    private fun act(block: suspend () -> Unit) {
        viewModelScope.launch {
            _state.update { it.copy(busy = true, error = null) }
            run {
                block()
                fetch()
            }
        }
    }

    private suspend fun run(block: suspend () -> Unit) {
        try {
            block()
            _state.update { it.copy(loading = false, busy = false) }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            if (e.isUnauthorized()) {
                _state.update { it.copy(loading = false, busy = false, sessionExpired = true) }
            } else {
                _state.update { it.copy(loading = false, busy = false, error = e.toUserMessage()) }
            }
        }
    }

    private suspend fun fetch() {
        val codes = access.codes(childId)
        val log = access.log(childId)
        _state.update { it.copy(codes = codes, log = log) }
    }

    companion object {
        fun factory(childId: Int): ViewModelProvider.Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as VaxiTrackApp
                ShareViewModel(
                    app.container.childrenRepository,
                    app.container.accessRepository,
                    childId,
                )
            }
        }
    }
}