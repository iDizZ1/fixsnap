package com.example.fixsnap.data.invitations

import com.example.fixsnap.core.network.FixsnapApi
import com.example.fixsnap.core.network.InvitationCredentials

class InvitationRepository(private val api: FixsnapApi) {
    suspend fun issue(contractId: String, recipientPhone: String) =
        api.issueInvitation(
            contractId,
            com.example.fixsnap.core.network.InvitationCreateRequest(recipientPhone),
        )

    suspend fun preview(code: String, phone: String) =
        api.previewInvitation(
            InvitationCredentials(code = code),
        )

    suspend fun accept(code: String, phone: String) =
        api.acceptInvitation(
            InvitationCredentials(code = code),
        )
}