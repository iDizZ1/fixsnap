package com.example.fixsnap.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Shapes
import androidx.compose.ui.unit.dp

val AppShapes = Shapes(
    extraSmall = RoundedCornerShape(8.dp),
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(16.dp),   // карточки
    large = RoundedCornerShape(20.dp),    // крупные карточки
    extraLarge = RoundedCornerShape(28.dp), // bottom sheet
)

val ButtonShape = RoundedCornerShape(14.dp)
val PillShape = RoundedCornerShape(percent = 50) // чипы, бейджи
