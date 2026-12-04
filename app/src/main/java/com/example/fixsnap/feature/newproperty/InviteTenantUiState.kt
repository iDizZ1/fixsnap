package com.example.fixsnap.feature.newproperty

data class InviteTenantUiState(val code: String, val link: String, val expiresAt: String)

enum class InviteTenantAction { CLOSE, SHARE, COPY, RESEND, START_INVENTORY }
