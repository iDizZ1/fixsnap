package com.example.fixsnap.feature.acts

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ActStatus
import com.example.fixsnap.domain.model.Role

internal object ActsPreviewData {
    val Home = ActsUiState(
        properties = listOf(R.string.acts_forest, R.string.acts_garden, R.string.acts_mira),
        acts = listOf(
            ActListEntry(
                R.string.acts_return_number, R.string.acts_forest_checkout, R.string.acts_forest,
                ActStatus.AWAITING_SIGNATURE, Role.OWNER, "20.10.2026",
            ),
            ActListEntry(
                R.string.acts_checkin_garden, R.string.acts_garden_checkin, R.string.acts_garden,
                ActStatus.AWAITING_SIGNATURE, Role.TENANT, "19.10.2026", needsYourSignature = true,
            ),
            ActListEntry(
                R.string.acts_inspection, R.string.acts_forest_inspection, R.string.acts_forest,
                ActStatus.SIGNED, Role.OWNER, "14.03.2026",
            ),
            ActListEntry(
                R.string.acts_checkin_forest, R.string.acts_forest_checkin, R.string.acts_forest,
                ActStatus.SIGNED_WITH_DISAGREEMENTS, Role.OWNER, "01.09.2025",
            ),
            ActListEntry(
                R.string.act_checkin, R.string.acts_mira_draft, R.string.acts_mira,
                ActStatus.DRAFT, Role.OWNER,
            ),
        ),
    )
}
