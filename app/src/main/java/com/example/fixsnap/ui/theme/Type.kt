package com.example.fixsnap.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import com.example.fixsnap.R

val Inter = FontFamily(
    Font(R.font.inter_regular, FontWeight.Normal),
    Font(R.font.inter_medium, FontWeight.Medium),
    Font(R.font.inter_semibold, FontWeight.SemiBold),
    Font(R.font.inter_bold, FontWeight.Bold),
    Font(R.font.inter_extrabold, FontWeight.ExtraBold),
)

private fun style(size: Int, weight: FontWeight, line: Int) = TextStyle(
    fontFamily = Inter,
    fontSize = size.sp,
    fontWeight = weight,
    lineHeight = line.sp,
)

/**
 * Соответствие макету (docs/design/tokens.json):
 * headlineLarge = H1 28/ExtraBold, headlineMedium = H2 22/ExtraBold, titleLarge = H3 17/SemiBold,
 * bodyLarge = Body 15/Regular, bodySmall = Caption 12/Medium,
 * labelLarge = текст кнопок 16/SemiBold, labelMedium = чипы 12/SemiBold.
 */
val AppTypography = Typography(
    headlineLarge = style(28, FontWeight.ExtraBold, 34),
    headlineMedium = style(22, FontWeight.ExtraBold, 28),
    titleLarge = style(17, FontWeight.SemiBold, 22),
    titleMedium = style(15, FontWeight.SemiBold, 20),
    titleSmall = style(14, FontWeight.SemiBold, 18),
    bodyLarge = style(15, FontWeight.Normal, 22),
    bodyMedium = style(14, FontWeight.Normal, 20),
    bodySmall = style(12, FontWeight.Medium, 16),
    labelLarge = style(16, FontWeight.SemiBold, 20),
    labelMedium = style(12, FontWeight.SemiBold, 16),
    labelSmall = style(11, FontWeight.SemiBold, 14),
)

/** Стили, которых нет в M3-ролях, но они часто встречаются в макете. */
object AppText {
    val Text13 = style(13, FontWeight.Medium, 18)
    val Text13Strong = style(13, FontWeight.SemiBold, 18)
    val Overline = style(11, FontWeight.Bold, 14).copy(letterSpacing = 1.sp)
}
