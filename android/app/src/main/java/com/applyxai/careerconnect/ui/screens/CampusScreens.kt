package com.applyxai.careerconnect.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.CampusItemDto
import com.applyxai.careerconnect.data.api.UserDto
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SoftCard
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

    ScreenCanvas {
        TextButton(onClick = onBack) { Text("← Back") }
        Text("Campus", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        Text(
            user?.instituteName ?: "Your training institute",
            style = MaterialTheme.typography.bodyMedium,
            color = SoftInk,
        )
        Spacer(Modifier.height(12.dp))
        Column(
            Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (modules["certificates"] == true) {
                SoftCard {
                    Text("Certificates", style = MaterialTheme.typography.titleMedium, color = Violet)
                    if (certs.isEmpty()) Text("None yet", color = SoftInk)
                    certs.forEach { c ->
                        Text("${c.courseTitle ?: "Course"} · ${c.publicCode ?: ""}", color = SoftInk)
                    }
                }
            }
            if (modules["fee_plans"] == true) {
                SoftCard {
                    Text("Fees", style = MaterialTheme.typography.titleMedium, color = Violet)
                    if (fees.isEmpty()) Text("No fees", color = SoftInk)
                    fees.forEach { f ->
                        val amt = ((f.amountCents ?: 0) / 100.0)
                        Text("${f.label ?: "Fee"} · ${f.status} · $amt ${f.currency ?: "INR"}", color = SoftInk)
                    }
                }
            }
            if (modules["live_classes"] == true) {
                SoftCard {
                    Text("Live classes", style = MaterialTheme.typography.titleMedium, color = Violet)
                    if (live.isEmpty()) Text("None scheduled", color = SoftInk)
                    live.forEach { c ->
                        Text("${c.title ?: "Class"} · ${c.joinUrl ?: "link pending"}", color = SoftInk)
                    }
                }
            }
            if (modules["assessments"] == true) {
                SoftCard {
                    Text("Tests", style = MaterialTheme.typography.titleMedium, color = Violet)
                    if (tests.isEmpty()) Text("No tests", color = SoftInk)
                    tests.forEach { t ->
                        Text(t.title ?: "Assessment", color = SoftInk)
                        t.instructions?.takeIf { it.isNotBlank() }?.let { Text(it, color = SoftInk) }
                    }
                }
            }
            if (modules.isEmpty() || modules.values.none { it }) {
                SoftCard {
                    Text("Campus modules unlock with your institute plan.", color = SoftInk)
                }
            }
        }
    }
}
