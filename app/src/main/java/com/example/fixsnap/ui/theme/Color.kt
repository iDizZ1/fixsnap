package com.example.fixsnap.ui.theme

import androidx.compose.ui.graphics.Color

/**
 * Палитра «Слепок». Источник: docs/design/tokens.json (кадр 00 · UI-кит).
 * Значения менять только вместе с макетом.
 */
object Palette {
    val Primary = Color(0xFF2F5BFF)
    val PrimaryLight = Color(0xFFE8EEFF)
    val Ai = Color(0xFF7B4DFF)
    val AiLight = Color(0xFFF1ECFF)
    val Ink = Color(0xFF0E1525)
    val Muted = Color(0xFF6B7385)
    val Success = Color(0xFF12A150)
    val SuccessLight = Color(0xFFE3F5EA)
    val Warning = Color(0xFFD97F00)
    val WarningLight = Color(0xFFFFF3DE)
    val Danger = Color(0xFFE5484D)
    val DangerLight = Color(0xFFFDEBEC)
    val Background = Color(0xFFF4F5F9)
    val Surface = Color(0xFFFFFFFF)
    val Line = Color(0xFFE3E6EE)
    val Detect = Color(0xFF3DDC97)

    // Есть на экранах, но не описаны в UI-ките (добавить в Figma как переменные).
    val Subtle = Color(0xFF9AA3AF)
    val Fill = Color(0xFFF1F3F7)
}
