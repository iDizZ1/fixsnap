package com.example.fixsnap.core.network

sealed interface NetworkResult<out T> {
    data class Success<T>(val value: T) : NetworkResult<T>
    data class Failure(val error: Throwable, val apiError: ApiError? = null) : NetworkResult<Nothing>
}

class ApiException(val statusCode: Int, val body: ApiError? = null) : RuntimeException(
    body?.message ?: "HTTP $statusCode",
)
