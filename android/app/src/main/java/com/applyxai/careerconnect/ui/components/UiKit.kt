package com.applyxai.careerconnect.ui.components

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.MailOutline
import androidx.compose.material.icons.outlined.SmartToy
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.applyxai.careerconnect.ui.theme.Canvas
import com.applyxai.careerconnect.ui.theme.CardWhite
import com.applyxai.careerconnect.ui.theme.Danger
import com.applyxai.careerconnect.ui.theme.DisabledFill
import com.applyxai.careerconnect.ui.theme.DisabledText
import com.applyxai.careerconnect.ui.theme.HeroBrush
import com.applyxai.careerconnect.ui.theme.IconTint
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.Ink
import com.applyxai.careerconnect.ui.theme.Line
import com.applyxai.careerconnect.ui.theme.LoginHeaderBrush
import com.applyxai.careerconnect.ui.theme.MatchGreen
import com.applyxai.careerconnect.ui.theme.MutedInk
import com.applyxai.careerconnect.ui.theme.SoftInk
import com.applyxai.careerconnect.ui.theme.Violet

val CardShape = RoundedCornerShape(20.dp)
val FieldShape = RoundedCornerShape(16.dp)
val ButtonShape = RoundedCornerShape(999.dp)
val ChipShape = RoundedCornerShape(999.dp)
private val IconBoxShape = RoundedCornerShape(14.dp)

@Composable
fun ScreenCanvas(
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier
            .fillMaxSize()
            .background(Canvas)
            .padding(horizontal = 20.dp, vertical = 16.dp),
        content = content,
    )
}

@Composable
fun BrandMark(large: Boolean = false, onDark: Boolean = false) {
    var visible by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { visible = true }
    val scale by animateFloatAsState(if (visible) 1f else 0.94f, tween(420), label = "brand")
    val alpha by animateFloatAsState(if (visible) 1f else 0f, tween(480), label = "brandA")
    val title = if (onDark) Color.White else Ink
    val subtitle = if (onDark) Color.White.copy(alpha = 0.82f) else SoftInk
    Column(
        Modifier.scale(scale).alpha(alpha),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(
            Modifier
                .size(if (large) 72.dp else 52.dp)
                .clip(RoundedCornerShape(20.dp))
                .background(Color.White.copy(alpha = 0.18f))
                .border(1.dp, Color.White.copy(alpha = 0.30f), RoundedCornerShape(20.dp)),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                "CC",
                color = Color.White,
                style = if (large) MaterialTheme.typography.headlineMedium else MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
            )
        }
        Spacer(Modifier.height(14.dp))
        Text(
            "Career Connect",
            style = if (large) MaterialTheme.typography.headlineLarge else MaterialTheme.typography.headlineMedium,
            color = title,
            fontWeight = FontWeight.Bold,
        )
        Text(
            "AI Powered Career Companion",
            style = MaterialTheme.typography.bodyMedium,
            color = subtitle,
            fontWeight = FontWeight.Medium,
        )
    }
}

@Composable
fun SoftCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val body: @Composable () -> Unit = {
        Column(Modifier.padding(horizontal = 16.dp, vertical = 15.dp), content = content)
    }
    val cardModifier = modifier
        .fillMaxWidth()
        .border(1.dp, Line.copy(alpha = 0.9f), CardShape)
    if (onClick != null) {
        Surface(
            onClick = onClick,
            modifier = cardModifier,
            shape = CardShape,
            color = CardWhite,
            shadowElevation = 2.dp,
            tonalElevation = 0.dp,
            content = body,
        )
    } else {
        Surface(
            modifier = cardModifier,
            shape = CardShape,
            color = CardWhite,
            shadowElevation = 2.dp,
            tonalElevation = 0.dp,
            content = body,
        )
    }
}

@Composable
fun PrimaryButton(
    text: String,
    enabled: Boolean = true,
    loading: Boolean = false,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    val active = enabled && !loading
    Button(
        onClick = onClick,
        enabled = active,
        modifier = modifier.fillMaxWidth().height(52.dp),
        shape = ButtonShape,
        colors = ButtonDefaults.buttonColors(
            containerColor = Indigo,
            contentColor = Color.White,
            disabledContainerColor = DisabledFill,
            disabledContentColor = Color.White,
        ),
        elevation = ButtonDefaults.buttonElevation(defaultElevation = 0.dp, pressedElevation = 0.dp),
    ) {
        Text(
            if (loading) "Please wait…" else text,
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.SemiBold,
            color = if (active) Color.White else DisabledText,
        )
    }
}

@Composable
fun SecondaryButton(
    text: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    onClick: () -> Unit,
) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.fillMaxWidth().height(52.dp),
        shape = ButtonShape,
        colors = ButtonDefaults.outlinedButtonColors(contentColor = Indigo),
        border = androidx.compose.foundation.BorderStroke(1.5.dp, Indigo),
    ) {
        Text(text, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold, color = Indigo)
    }
}

@Composable
fun GhostButton(text: String, onClick: () -> Unit) {
    TextButton(onClick = onClick) {
        Text(
            text,
            color = Indigo,
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Composable
fun PrettyField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    leadingIcon: ImageVector? = null,
    visualTransformation: VisualTransformation = VisualTransformation.None,
    singleLine: Boolean = true,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = {
            Text(label, style = MaterialTheme.typography.bodyMedium, color = SoftInk)
        },
        leadingIcon = leadingIcon?.let {
            {
                Icon(it, contentDescription = null, tint = IconTint, modifier = Modifier.size(20.dp))
            }
        },
        modifier = Modifier.fillMaxWidth(),
        singleLine = singleLine,
        visualTransformation = visualTransformation,
        shape = FieldShape,
        textStyle = MaterialTheme.typography.bodyLarge.copy(color = Ink),
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = Indigo,
            unfocusedBorderColor = Line,
            focusedLabelColor = Indigo,
            unfocusedLabelColor = SoftInk,
            cursorColor = Indigo,
            focusedContainerColor = CardWhite,
            unfocusedContainerColor = CardWhite,
            focusedTextColor = Ink,
            unfocusedTextColor = Ink,
        ),
    )
}

@Composable
fun AwayBanner(away: Boolean) {
    if (!away) return
    SoftCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(10.dp).clip(CircleShape).background(Danger))
            Spacer(Modifier.width(10.dp))
            Column {
                Text("You're Away", style = MaterialTheme.typography.titleMedium, color = Danger)
                Text(
                    "Automatic runs are paused. Chat still works.",
                    style = MaterialTheme.typography.bodySmall,
                    color = SoftInk,
                )
            }
        }
    }
}

@Composable
fun SectionLabel(text: String) {
    Text(
        text.uppercase(),
        style = MaterialTheme.typography.labelMedium,
        color = MutedInk,
        fontWeight = FontWeight.SemiBold,
        modifier = Modifier.padding(top = 4.dp, bottom = 2.dp),
    )
}

@Composable
fun PillTabs(
    tabs: List<String>,
    selected: Int,
    onSelect: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState())
            .clip(ChipShape)
            .background(Color(0xFFEEF2FF))
            .padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        tabs.forEachIndexed { index, label ->
            val active = selected == index
            Box(
                Modifier
                    .clip(ChipShape)
                    .background(if (active) Indigo else Color.Transparent)
                    .clickable { onSelect(index) }
                    .padding(horizontal = 16.dp, vertical = 10.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    label,
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = if (active) FontWeight.SemiBold else FontWeight.Medium,
                    color = if (active) Color.White else SoftInk,
                )
            }
        }
    }
}

@Composable
fun HeroPartnerCard(
    title: String = "Your Career Partner",
    subtitle: String = "Ask me anything about jobs, interviews & career growth",
    cta: String = "Chat now",
    onClick: () -> Unit,
) {
    Surface(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(24.dp),
        color = Color.Transparent,
        shadowElevation = 0.dp,
    ) {
        Row(
            Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(24.dp))
                .background(HeroBrush)
                .padding(horizontal = 18.dp, vertical = 18.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.weight(1f)) {
                Text(title, color = Color.White, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(4.dp))
                Text(subtitle, color = Color.White.copy(alpha = 0.88f), style = MaterialTheme.typography.bodySmall)
                Spacer(Modifier.height(12.dp))
                Box(
                    Modifier
                        .clip(ChipShape)
                        .background(Color.White)
                        .padding(horizontal = 14.dp, vertical = 8.dp),
                ) {
                    Text(cta, color = Indigo, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Bold)
                }
            }
            Spacer(Modifier.width(12.dp))
            Box(
                Modifier
                    .size(72.dp)
                    .clip(RoundedCornerShape(22.dp))
                    .background(Color.White.copy(alpha = 0.18f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    Icons.Outlined.SmartToy,
                    contentDescription = null,
                    tint = Color.White,
                    modifier = Modifier.size(36.dp),
                )
            }
        }
    }
}

@Composable
fun NavTile(
    title: String,
    subtitle: String,
    accent: Color,
    icon: ImageVector? = null,
    onClick: () -> Unit,
) {
    SoftCard(onClick = onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier
                    .size(48.dp)
                    .clip(IconBoxShape)
                    .background(accent.copy(alpha = 0.12f)),
                contentAlignment = Alignment.Center,
            ) {
                if (icon != null) {
                    Icon(icon, contentDescription = null, tint = accent, modifier = Modifier.size(22.dp))
                } else {
                    Box(Modifier.size(10.dp).clip(CircleShape).background(accent))
                }
            }
            Spacer(Modifier.width(14.dp))
            Column(Modifier.weight(1f)) {
                Text(title, style = MaterialTheme.typography.titleMedium, color = Ink)
                Text(subtitle, style = MaterialTheme.typography.bodySmall, color = SoftInk)
            }
            Text("›", color = MutedInk, style = MaterialTheme.typography.headlineSmall)
        }
    }
}

@Composable
fun StatCard(
    value: String,
    label: String,
    accent: Color,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null,
    onClick: (() -> Unit)? = null,
) {
    val body: @Composable () -> Unit = {
        Column(Modifier.padding(14.dp)) {
            Box(
                Modifier
                    .size(34.dp)
                    .clip(RoundedCornerShape(11.dp))
                    .background(accent.copy(alpha = 0.12f)),
                contentAlignment = Alignment.Center,
            ) {
                if (icon != null) {
                    Icon(icon, contentDescription = null, tint = accent, modifier = Modifier.size(18.dp))
                } else {
                    Box(Modifier.size(8.dp).clip(CircleShape).background(accent))
                }
            }
            Spacer(Modifier.height(10.dp))
            Text(value, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold, color = Ink)
            Text(label, style = MaterialTheme.typography.bodySmall, color = SoftInk)
        }
    }
    val cardModifier = modifier.border(1.dp, Line.copy(alpha = 0.9f), CardShape)
    if (onClick != null) {
        Surface(
            onClick = onClick,
            modifier = cardModifier,
            shape = CardShape,
            color = CardWhite,
            shadowElevation = 1.dp,
            content = body,
        )
    } else {
        Surface(
            modifier = cardModifier,
            shape = CardShape,
            color = CardWhite,
            shadowElevation = 1.dp,
            content = body,
        )
    }
}

@Composable
fun StatusBadge(text: String, color: Color) {
    Box(
        Modifier
            .clip(ChipShape)
            .background(color.copy(alpha = 0.12f))
            .padding(horizontal = 10.dp, vertical = 4.dp),
    ) {
        Text(text, color = color, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
fun MatchBadge(score: Int?) {
    val label = if (score != null) "$score% Match" else "Match"
    StatusBadge(label, MatchGreen)
}

@Composable
fun SkillChip(text: String, onRemove: (() -> Unit)? = null) {
    Box(
        Modifier
            .clip(ChipShape)
            .background(Indigo.copy(alpha = 0.10f))
            .padding(horizontal = 12.dp, vertical = 7.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(text, color = Indigo, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Medium)
            if (onRemove != null) {
                Spacer(Modifier.width(6.dp))
                Text("×", color = Indigo, modifier = Modifier.clickable(onClick = onRemove))
            }
        }
    }
}

@Composable
fun AvatarCircle(name: String, size: Int = 48) {
    val initials = name.trim()
        .split(" ")
        .filter { it.isNotBlank() }
        .take(2)
        .joinToString("") { it.first().uppercase() }
        .ifBlank { "CC" }
    Box(
        Modifier
            .size(size.dp)
            .clip(CircleShape)
            .background(HeroBrush),
        contentAlignment = Alignment.Center,
    ) {
        Text(initials, color = Color.White, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleMedium)
    }
}

@Composable
fun ProgressRing(
    percent: Int,
    modifier: Modifier = Modifier,
    size: Dp = 72.dp,
    stroke: Dp = 7.dp,
) {
    val progress = (percent.coerceIn(0, 100) / 100f)
    Box(modifier.size(size), contentAlignment = Alignment.Center) {
        Canvas(Modifier.fillMaxSize()) {
            val strokePx = stroke.toPx()
            val diameter = this.size.minDimension - strokePx
            val topLeft = Offset(strokePx / 2f, strokePx / 2f)
            val arcSize = Size(diameter, diameter)
            drawArc(
                color = Color(0xFFE5E7EB),
                startAngle = -90f,
                sweepAngle = 360f,
                useCenter = false,
                topLeft = topLeft,
                size = arcSize,
                style = Stroke(width = strokePx, cap = StrokeCap.Round),
            )
            drawArc(
                color = MatchGreen,
                startAngle = -90f,
                sweepAngle = 360f * progress,
                useCenter = false,
                topLeft = topLeft,
                size = arcSize,
                style = Stroke(width = strokePx, cap = StrokeCap.Round),
            )
        }
        Text(
            "$percent%",
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.Bold,
            color = Ink,
            fontSize = 13.sp,
        )
    }
}

@Composable
fun GradientHeader(content: @Composable ColumnScope.() -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .background(LoginHeaderBrush)
            .padding(horizontal = 24.dp, vertical = 36.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        content = content,
    )
}

@Composable
fun SettingsRow(
    title: String,
    subtitle: String? = null,
    icon: ImageVector? = null,
    accent: Color = Indigo,
    onClick: (() -> Unit)? = null,
    trailing: @Composable (() -> Unit)? = null,
) {
    SoftCard(onClick = onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (icon != null) {
                Box(
                    Modifier
                        .size(42.dp)
                        .clip(IconBoxShape)
                        .background(accent.copy(alpha = 0.12f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(icon, contentDescription = null, tint = accent, modifier = Modifier.size(20.dp))
                }
                Spacer(Modifier.width(12.dp))
            }
            Column(Modifier.weight(1f)) {
                Text(title, style = MaterialTheme.typography.titleMedium, color = Ink)
                if (!subtitle.isNullOrBlank()) {
                    Text(subtitle, style = MaterialTheme.typography.bodySmall, color = SoftInk)
                }
            }
            if (trailing != null) trailing()
            else if (onClick != null) Text("›", color = MutedInk, style = MaterialTheme.typography.headlineSmall)
        }
    }
}

@Composable
fun ModuleTile(
    title: String,
    subtitle: String,
    icon: ImageVector,
    accent: Color,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
) {
    Surface(
        modifier = modifier
            .then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier)
            .border(1.dp, Line.copy(alpha = 0.9f), CardShape),
        shape = CardShape,
        color = CardWhite,
        shadowElevation = 1.dp,
    ) {
        Column(
            Modifier.padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(
                Modifier
                    .size(48.dp)
                    .clip(RoundedCornerShape(16.dp))
                    .background(accent.copy(alpha = 0.12f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(icon, contentDescription = null, tint = accent, modifier = Modifier.size(24.dp))
            }
            Spacer(Modifier.height(10.dp))
            Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, color = Ink)
            Text(subtitle, style = MaterialTheme.typography.bodySmall, color = SoftInk)
        }
    }
}

@Composable
fun CompanyLogo(name: String) {
    val letter = name.trim().firstOrNull()?.uppercaseChar()?.toString() ?: "J"
    Box(
        Modifier
            .size(48.dp)
            .clip(IconBoxShape)
            .background(Brush.linearGradient(listOf(Indigo.copy(alpha = 0.95f), Violet.copy(alpha = 0.88f)))),
        contentAlignment = Alignment.Center,
    ) {
        Text(letter, color = Color.White, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleMedium)
    }
}

val EmailIcon = Icons.Outlined.MailOutline
val LockIcon = Icons.Outlined.Lock
