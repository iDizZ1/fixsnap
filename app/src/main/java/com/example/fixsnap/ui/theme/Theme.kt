package com.example.fixsnap.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/** Семантические цвета, которых нет в Material3 ColorScheme. Доступ: AppTheme.extra.ai */
@Immutable
data class ExtraColors(
    val ai: Color,
    val aiLight: Color,
    val success: Color,
    val successLight: Color,
    val warning: Color,
    val warningLight: Color,
    val dangerLight: Color,
    val muted: Color,
    val line: Color,
    val detect: Color,
    val subtle: Color,
    val fill: Color,
)

private val LightExtraColors = ExtraColors(
    ai = Palette.Ai,
    aiLight = Palette.AiLight,
    success = Palette.Success,
    successLight = Palette.SuccessLight,
    warning = Palette.Warning,
    warningLight = Palette.WarningLight,
    dangerLight = Palette.DangerLight,
    muted = Palette.Muted,
    line = Palette.Line,
    detect = Palette.Detect,
    subtle = Palette.Subtle,
    fill = Palette.Fill,
)

private val LocalExtraColors = staticCompositionLocalOf { LightExtraColors }

private val LightScheme = lightColorScheme(
    primary = Palette.Primary,
    onPrimary = Color.White,
    primaryContainer = Palette.PrimaryLight,
    onPrimaryContainer = Palette.Primary,
    secondary = Palette.Ai,
    onSecondary = Color.White,
    secondaryContainer = Palette.AiLight,
    onSecondaryContainer = Palette.Ai,
    tertiary = Palette.Success,
    onTertiary = Color.White,
    tertiaryContainer = Palette.SuccessLight,
    onTertiaryContainer = Palette.Success,
    error = Palette.Danger,
    onError = Color.White,
    errorContainer = Palette.DangerLight,
    onErrorContainer = Palette.Danger,
    background = Palette.Background,
    onBackground = Palette.Ink,
    surface = Palette.Surface,
    onSurface = Palette.Ink,
    surfaceVariant = Palette.Fill,
    onSurfaceVariant = Palette.Muted,
    outline = Palette.Line,
    outlineVariant = Palette.Line,
)

object AppTheme {
    val extra: ExtraColors
        @Composable @ReadOnlyComposable get() = LocalExtraColors.current
}

/** Имя совпадает с шаблоном Android Studio, чтобы MainActivity не ломалась. Тема только светлая. */
@Composable
fun FixsnapTheme(content: @Composable () -> Unit) {
    CompositionLocalProvider(LocalExtraColors provides LightExtraColors) {
        MaterialTheme(
            colorScheme = LightScheme,
            typography = AppTypography,
            shapes = AppShapes,
            content = content,
        )
    }
}
