package com.example.fixsnap

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.platform.app.InstrumentationRegistry
import com.example.fixsnap.navigation.AppNavHost
import com.example.fixsnap.navigation.Routes
import com.example.fixsnap.ui.theme.FixsnapTheme
import org.junit.Rule
import org.junit.Test

class NavigationJourneyTest {
    @get:Rule val compose = createComposeRule()

    private fun start(route: String) = compose.setContent {
        FixsnapTheme { AppNavHost(startDestination = route) }
    }

    private fun label(resource: Int, vararg args: Any) =
        InstrumentationRegistry.getInstrumentation().targetContext.getString(resource, *args)

    private fun tap(resource: Int) = compose.onNodeWithText(label(resource)).performClick()

    private fun enter(digits: String) = digits.forEach {
        compose.onNode(hasText(it.toString()) and hasClickAction()).performClick()
    }

    @Test fun existingUserReachesPropertiesAfterSms() {
        start(Routes.ONBOARDING)
        tap(R.string.onboarding_login)
        tap(R.string.onboarding_send_code)
        enter("90")
        compose.onNodeWithText(label(R.string.properties_title)).assertIsDisplayed()
    }

    @Test fun inviteOpensTenantReviewAndRoomCanBeConfirmed() {
        start(Routes.INVITE_CODE)
        enter(label(R.string.onboarding_sample_invite))
        tap(R.string.property_review_inventory)
        tap(R.string.room_confirm_all)
        compose.onNodeWithText(label(R.string.room_confirm_all)).assertIsNotEnabled()
    }

    @Test fun expiredInviteCanBeReplaced() {
        start(Routes.INVITE_CODE)
        enter("482914")
        tap(R.string.onboarding_request_invite)
        compose.onNodeWithText(label(R.string.onboarding_invite_requested)).assertIsNotEnabled()
        tap(R.string.onboarding_other_code)
        enter(label(R.string.onboarding_sample_invite))
        compose.onNodeWithText(label(R.string.properties_garden)).assertIsDisplayed()
    }

    @Test fun inspectionReturnsToTaskUntilEveryAngleIsCaptured() {
        start(Routes.INSPECTION_TASK)
        repeat(6) {
            tap(R.string.inspection_continue)
            compose.onNodeWithContentDescription(label(R.string.camera_shutter)).performClick()
        }
        tap(R.string.inspection_send)
        compose.onNodeWithText(label(R.string.inspection_report_title)).assertIsDisplayed()
    }

    @Test fun afterPhotoOpensRepairResultForTheSiphon() {
        start(Routes.REPAIR_STEP)
        repeat(4) { tap(R.string.onboarding_next) }
        tap(R.string.assistant_repair_take_photo)
        compose.onNodeWithContentDescription(label(R.string.camera_shutter)).performClick()
        compose.onNodeWithText(label(R.string.requests_leak)).assertIsDisplayed()
        compose.onNodeWithText(label(R.string.requests_feedback)).assertExists()
    }

    @Test fun gardenActKeepsItsIdentityDuringSignature() {
        start(Routes.ACTS_HOME)
        tap(R.string.acts_checkin_garden)
        tap(R.string.act_sign_sms)
        tap(R.string.act_sign_request_code)
        compose.onNodeWithText(label(R.string.acts_checkin_garden)).assertIsDisplayed()
        tap(R.string.act_sign_accepted)
        enter("481207")
        compose.onNodeWithText(label(R.string.act_sign_invalid, 2)).assertIsDisplayed()
        enter("123456")
        compose.onNodeWithText(label(R.string.act_status_signed)).assertIsDisplayed()
        compose.onNodeWithText(label(R.string.properties_garden)).assertIsDisplayed()
    }
}
