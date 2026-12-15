package com.applyxai.careerconnect.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.MenuBook
import androidx.compose.material.icons.outlined.Payments
import androidx.compose.material.icons.outlined.Quiz
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.Videocam
import androidx.compose.material.icons.outlined.WorkspacePremium
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.CampusItemDto
import com.applyxai.careerconnect.data.api.UserDto
import com.applyxai.careerconnect.ui.components.ModuleTile
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SoftCard
import com.applyxai.careerconnect.ui.theme.AppliedBlue
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.Ink
import com.applyxai.careerconnect.ui.theme.InterviewGreen
import com.applyxai.careerconnect.ui.theme.OfferPurple
import com.applyxai.careerconnect.ui.theme.SoftInk
import com.applyxai.careerconnect.ui.theme.Violet

@Composable
fun CampusHubScreen(
    user: UserDto?,
    onBack: () -> Unit,
) {
    val modules = user?.instituteModules.orEmpty()
    var certs by remember { mutableStateOf<List<CampusItemDto>>(emptyList()) }
    var fees by remember { mutableStateOf<List<CampusItemDto>>(emptyList()) }
    var live by remember { mutableStateOf<List<CampusItemDto>>(emptyList()) }
    var tests by remember { mutableStateOf<List<CampusItemDto>>(emptyList()) }
    var selected by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(user?.id) {
        if (modules["certificates"] == true) {
            certs = runCatching { ApiFactory.api.campusCertificates().data?.items.orEmpty() }.getOrDefault(emptyList())
        }
        if (modules["fee_plans"] == true) {
            fees = runCatching { ApiFactory.api.campusFees().data?.items.orEmpty() }.getOrDefault(emptyList())
        }
        if (modules["live_classes"] == true) {
            live = runCatching { ApiFactory.api.campusLiveClasses().data?.items.orEmpty() }.getOrDefault(emptyList())
        }
        if (modules["assessments"] == true) {
            tests = runCatching { ApiFactory.api.campusAssessments().data?.items.orEmpty() }.getOrDefault(emptyList())
        }
    }

    val tiles = buildList {
        if (modules["courses"] == true) {
            add(CampusTile("courses", "Courses", "Browse programs", Icons.Outlined.MenuBook, Indigo))
        }
        if (modules["fee_plans"] == true) {
            add(CampusTile("fees", "Fees", if (fees.isEmpty()) "No fees" else "${fees.size} items", Icons.Outlined.Payments, AppliedBlue))
        }
        if (modules["certificates"] == true) {
            add(CampusTile("certs", "Certificates", if (certs.isEmpty()) "None yet" else "${certs.size} earned", Icons.Outlined.WorkspacePremium, OfferPurple))
        }
        if (modules["live_classes"] == true) {
            add(CampusTile("live", "Live Classes", if (live.isEmpty()) "None scheduled" else "${live.size} upcoming", Icons.Outlined.Videocam, Violet))
        }
        if (modules["assessments"] == true) {
            add(CampusTile("tests", "Tests", if (tests.isEmpty()) "No tests" else "${tests.size} available", Icons.Outlined.Quiz, InterviewGreen))
        }
        add(CampusTile("docs", "Documents", "Ask institute", Icons.Outlined.Description, SoftInk))
    }

    ScreenCanvas {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
            }
            Column(Modifier.weight(1f)) {
                Text("Campus Hub", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold, color = Ink)
                Text(
                    user?.instituteName ?: "Your training institute",
                    style = MaterialTheme.typography.bodyMedium,
                    color = SoftInk,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        SoftCard {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(
                    Modifier
                        .size(48.dp)
                        .clip(RoundedCornerShape(14.dp))
                        .background(Indigo.copy(alpha = 0.12f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Outlined.School, contentDescription = null, tint = Indigo, modifier = Modifier.size(24.dp))
                }
                Spacer(Modifier.width(14.dp))
                Column {
                    Text("Campus services", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, color = Ink)
                    Text(
                        if (tiles.size <= 1) "Modules unlock with your institute plan."
                        else "${tiles.size} services available",
                        style = MaterialTheme.typography.bodySmall,
                        color = SoftInk,
                    )
                }
            }
        }
        Spacer(Modifier.height(14.dp))
        Column(
            Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            tiles.chunked(2).forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    row.forEach { tile ->
                        ModuleTile(
                            title = tile.title,
                            subtitle = tile.subtitle,
                            icon = tile.icon,
                            accent = tile.accent,
                            modifier = Modifier.weight(1f),
                            onClick = { selected = if (selected == tile.id) null else tile.id },
                        )
                    }
                    if (row.size == 1) Spacer(Modifier.weight(1f))
                }
            }

            when (selected) {
                "certs" -> CampusDetailCard("Certificates") {
                    if (certs.isEmpty()) Text("None yet", color = SoftInk)
                    else certs.forEach { CampusItemLine("${it.courseTitle ?: "Course"} · ${it.publicCode ?: ""}") }
                }
                "fees" -> CampusDetailCard("Fees") {
                    if (fees.isEmpty()) Text("No fees", color = SoftInk)
                    else fees.forEach { f ->
                        val amt = ((f.amountCents ?: 0) / 100.0)
                        CampusItemLine("${f.label ?: "Fee"} · ${f.status} · $amt ${f.currency ?: "INR"}")
                    }
                }
                "live" -> CampusDetailCard("Live classes") {
                    if (live.isEmpty()) Text("None scheduled", color = SoftInk)
                    else live.forEach { CampusItemLine("${it.title ?: "Class"} · ${it.joinUrl ?: "link pending"}") }
                }
                "tests" -> CampusDetailCard("Tests") {
                    if (tests.isEmpty()) Text("No tests", color = SoftInk)
                    else tests.forEach { t ->
                        CampusItemLine(t.title ?: "Assessment")
                        t.instructions?.takeIf { it.isNotBlank() }?.let {
                            Text(it, color = SoftInk, style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
                "courses" -> CampusDetailCard("Courses") {
                    Text("Browse and enroll on the campus web portal.", color = SoftInk)
                }
                "docs" -> CampusDetailCard("Documents") {
                    Text("Request documents from your institute in chat.", color = SoftInk)
                }
            }

            if (modules.isEmpty() || modules.values.none { it }) {
                SoftCard {
                    Text("Campus plan required", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, color = Ink)
                    Text(
                        "Campus modules unlock with your institute plan.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = SoftInk,
                    )
                }
            }
        }
    }
}

private data class CampusTile(
    val id: String,
    val title: String,
    val subtitle: String,
    val icon: ImageVector,
    val accent: Color,
)

@Composable
private fun CampusDetailCard(title: String, content: @Composable () -> Unit) {
    SoftCard {
        Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = Ink)
        Spacer(Modifier.height(10.dp))
        content()
    }
}

@Composable
private fun CampusItemLine(text: String) {
    Text(
        text,
        color = SoftInk,
        style = MaterialTheme.typography.bodyMedium,
        modifier = Modifier.padding(vertical = 2.dp),
    )
}
