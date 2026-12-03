package com.example.fixsnap.feature.compare

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.domain.model.ReviewStatus

object ComparePreviewData {
    const val Before = "01.09.2025"
    const val After = "20.10.2026"

    private val changes = listOf(
        CompareChange(
            1, R.string.property_room_living, R.string.compare_wall_stain, R.string.compare_wall_detail,
            confidence = 94, verdict = ChangeVerdict.DAMAGE, deduction = "3 200",
            estimate = R.string.compare_painter_estimate, response = ReviewStatus.CONFIRMED,
        ),
        CompareChange(
            2, R.string.property_room_living, R.string.compare_sofa_tear, R.string.compare_sofa_detail,
            confidence = 89, verdict = ChangeVerdict.DAMAGE, deduction = "4 200",
            response = ReviewStatus.DISPUTED, proofDate = Before,
        ),
        CompareChange(
            3, R.string.property_room_living, R.string.compare_floor_scratches, R.string.compare_floor_detail,
            confidence = 76, verdict = ChangeVerdict.NATURAL_WEAR,
        ),
        CompareChange(
            4, R.string.property_room_kitchen, R.string.compare_siphon, R.string.compare_siphon_detail,
            confidence = 71, verdict = ChangeVerdict.FIXED_EARLIER,
            relatedRequest = R.string.compare_request_closed,
        ),
        CompareChange(
            5, R.string.property_room_bedroom, R.string.compare_pillow_stain, R.string.compare_pillow_detail, confidence = 68,
        ),
    )

    val Overview = CompareUiState(
        R.string.compare_living,
        CompareContent.Overview(
            Before, After,
            listOf(
                changes[0].copy(detail = R.string.compare_wall_legacy_detail),
                changes[1].copy(detail = R.string.compare_sofa_legacy_detail),
                changes[2].copy(detail = R.string.compare_floor_legacy_detail),
            ),
        ),
    )

    val OwnerContent = CompareContent.Owner(
        changes = changes,
        mismatch = AngleMismatch(6, R.string.property_room_bath, R.string.compare_angle_mismatch),
        possible = listOf(
            CompareChange(7, R.string.property_room_living, R.string.room_walls, confidence = 54),
            CompareChange(8, R.string.property_room_living, R.string.room_window, confidence = 47),
        ),
    )

    @Composable
    fun owner() = CompareUiState(
        R.string.compare_owner_title, OwnerContent, stringResource(R.string.compare_owner_subtitle, After),
    )

    @Composable
    fun tenant() = CompareUiState(
        R.string.compare_tenant_title,
        CompareContent.Tenant(changes.take(4)),
        stringResource(R.string.compare_tenant_subtitle),
    )
}
