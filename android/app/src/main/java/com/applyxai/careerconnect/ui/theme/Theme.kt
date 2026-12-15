package com.applyxai.careerconnect.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// Career Connect — mockup palette (indigo / violet / soft canvas)
val Indigo = Color(0xFF4F46E5)
val IndigoDeep = Color(0xFF3730A3)
val IndigoMid = Color(0xFF6366F1)
val Violet = Color(0xFF7C3AED)
val VioletSoft = Color(0xFF8B5CF6)
val Sky = Color(0xFF3B82F6)
val Canvas = Color(0xFFF4F6FB)
val CardWhite = Color(0xFFFFFFFF)
val Ink = Color(0xFF0F172A)
val SoftInk = Color(0xFF64748B)
val MutedInk = Color(0xFF94A3B8)
val Line = Color(0xFFE8EDF5)
val IconTint = Color(0xFF64748B)
val MatchGreen = Color(0xFF10B981)
val OfferPurple = Color(0xFF7C3AED)
val AppliedBlue = Color(0xFF3B82F6)
val InterviewGreen = Color(0xFF059669)
val Danger = Color(0xFFDC2626)
val DisabledFill = Color(0xFFC7D2FE)
val DisabledText = Color(0xFFEEF2FF)
val StatJobs = Color(0xFF4F46E5)
val StatApplied = Color(0xFF3B82F6)
val StatInterview = Color(0xFF10B981)
val StatOffer = Color(0xFFA855F7)

val BubbleMine = Indigo
val BubbleAgent = Color(0xFFF8FAFC)
val BubbleTeam = Color(0xFFEEF2FF)
val BubbleInstitute = Color(0xFFE0E7FF)

val Ocean = Indigo
val OceanDeep = IndigoDeep
val Coral = Violet
val Sand = Canvas
val Mist = Color(0xFFEEF2FF)

val ScreenBrush = Brush.verticalGradient(listOf(Canvas, Color(0xFFF8FAFF), Canvas))
val HeroBrush = Brush.linearGradient(listOf(Color(0xFF4338CA), Indigo, VioletSoft))
val LoginHeaderBrush = Brush.verticalGradient(listOf(Color(0xFF312E81), IndigoDeep, IndigoMid))
val SplashBrush = Brush.verticalGradient(listOf(Color(0xFF312E81), Indigo, VioletSoft))

private val LightColors = lightColorScheme(
    primary = Indigo,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFEEF2FF),
    onPrimaryContainer = IndigoDeep,
    secondary = Violet,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFF5F3FF),
    onSecondaryContainer = Color(0xFF4C1D95),
    background = Canvas,
    onBackground = Ink,
    surface = CardWhite,
    onSurface = Ink,
    surfaceVariant = Color(0xFFF1F5F9),
    onSurfaceVariant = SoftInk,
    outline = Line,
    error = Danger,
)

private val DarkColors = darkColorScheme(
    primary = VioletSoft,
    onPrimary = IndigoDeep,
    background = Color(0xFF0B1020),
    onBackground = Color(0xFFE5E7EB),
    surface = Color(0xFF111827),
    onSurface = Color(0xFFE5E7EB),
)

private val Type = Typography(
    displayLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 32.sp,
        lineHeight = 38.sp,
        letterSpacing = (-0.3).sp,
        color = Ink,
    ),
    headlineLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 26.sp,
        lineHeight = 32.sp,
        color = Ink,
    ),
    headlineMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 22.sp,
        lineHeight = 28.sp,
        color = Ink,
    ),
    headlineSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 19.sp,
        lineHeight = 26.sp,
        color = Ink,
    ),
    titleLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 17.sp,
        lineHeight = 24.sp,
        color = Ink,
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 15.sp,
        lineHeight = 22.sp,
        color = Ink,
    ),
    bodyLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 15.sp,
        lineHeight = 22.sp,
        color = Ink,
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp,
        color = SoftInk,
    ),
    bodySmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 12.sp,
        lineHeight = 16.sp,
        color = SoftInk,
    ),
    labelLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 14.sp,
        letterSpacing = 0.1.sp,
        color = Ink,
    ),
    labelMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        color = SoftInk,
    ),
)

@Composable
fun CareerConnectTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = Type,
        content = content,
    )
}
