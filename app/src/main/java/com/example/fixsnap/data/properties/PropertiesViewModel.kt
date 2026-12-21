package com.example.fixsnap.data.properties

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.fixsnap.core.network.NetworkResult
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class PropertiesViewModel(private val repository: PropertyRepository) : ViewModel() {
    private val _state = MutableStateFlow<NetworkResult<List<com.example.fixsnap.core.network.PropertyDto>>>(NetworkResult.Success(emptyList()))
    val state: StateFlow<NetworkResult<List<com.example.fixsnap.core.network.PropertyDto>>> = _state.asStateFlow()

    fun load() {
        _state.value = NetworkResult.Success(emptyList())
        viewModelScope.launch {
            runCatching { repository.list().items }
                .onSuccess { _state.value = NetworkResult.Success(it) }
                .onFailure { _state.value = NetworkResult.Failure(it) }
        }
    }
}
