package com.applyxai.careerconnect.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.LiveInterviewDto
import com.applyxai.careerconnect.data.api.MockInterviewDetailDto
import com.applyxai.careerconnect.data.api.MockInterviewSummaryDto
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SoftCard
import com.applyxai.careerconnect.ui.components.StatusBadge
import com.applyxai.careerconnect.ui.theme.AppliedBlue
import com.applyxai.careerconnect.ui.theme.Canvas
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.InterviewGreen
import com.applyxai.careerconnect.ui.theme.OfferPurple
import com.applyxai.careerconnect.ui.theme.SoftInk
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull

@Composable
fun MockInterviewListScreen(onBack: () -> Unit, onOpen: (String) -> Unit) {
    var items by remember { mutableStateOf<List<MockInterviewSummaryDto>>(emptyList()) }
    var error by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) {
        runCatching { ApiFactory.api.mockInterviewSessions().data?.items.orEmpty() }
            .onSuccess { items = it }
            .onFailure { error = it.message }
    }
    ListScaffold(title = "Mock interviews", onBack = onBack, error = error) {
        if (items.isEmpty()) {
            SoftCard { Text("No mock interviews yet.", color = SoftInk) }
        }
        items.forEach { session ->
            SoftCard(onClick = { onOpen(session.id) }) {
                val title = snapshotText(session.contextSnapshot, "job_title")
                    ?: snapshotText(session.contextSnapshot, "title")
                    ?: "Mock interview"
                val company = snapshotText(session.contextSnapshot, "company").orEmpty()
                Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                if (company.isNotBlank()) Text(company, style = MaterialTheme.typography.bodySmall, color = SoftInk)
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    StatusBadge(session.status.replaceFirstChar { it.uppercase() }, statusColor(session.status))
                    Spacer(Modifier.width(8.dp))
                    session.overallScore?.let {
                        Text("Score $it", style = MaterialTheme.typography.labelLarge, color = Indigo)
                    }
                }
                session.createdAt?.let {
                    Spacer(Modifier.height(4.dp))
                    Text(it.take(16).replace('T', ' '), style = MaterialTheme.typography.bodySmall, color = SoftInk)
                }
            }
        }
    }
}

@Composable
fun LiveInterviewListScreen(onBack: () -> Unit, onOpen: (String) -> Unit) {
    var items by remember { mutableStateOf<List<LiveInterviewDto>>(emptyList()) }
    var error by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) {
        runCatching { ApiFactory.api.liveInterviews().data?.sessions.orEmpty() }
            .onSuccess { items = it }
            .onFailure { error = it.message }
    }
    ListScaffold(title = "Live interviews", onBack = onBack, error = error) {
        if (items.isEmpty()) {
            SoftCard { Text("No live interviews yet.", color = SoftInk) }
        }
        items.forEach { session ->
            SoftCard(onClick = { onOpen(session.id) }) {
                Text(
                    session.jobTitle.ifBlank { "Live interview" },
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
                if (session.company.isNotBlank()) {
                    Text(session.company, style = MaterialTheme.typography.bodySmall, color = SoftInk)
                }
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    StatusBadge(session.status.replaceFirstChar { it.uppercase() }, statusColor(session.status))
                    Spacer(Modifier.width(8.dp))
                    feedbackScore(session.feedback)?.let {
                        Text("Score $it", style = MaterialTheme.typography.labelLarge, color = Indigo)
                    }
                }
                (session.endedAt ?: session.startedAt)?.let {
                    Spacer(Modifier.height(4.dp))
                    Text(it.take(16).replace('T', ' '), style = MaterialTheme.typography.bodySmall, color = SoftInk)
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MockInterviewReportScreen(sessionId: String, onBack: () -> Unit) {
    var detail by remember { mutableStateOf<MockInterviewDetailDto?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(sessionId) {
        runCatching { ApiFactory.api.mockInterviewSession(sessionId).data }
            .onSuccess { detail = it }
            .onFailure { error = it.message }
    }
    Scaffold(
        containerColor = Canvas,
        topBar = {
            TopAppBar(
                title = { Text("Mock interview report") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Canvas),
            )
        },
    ) { padding ->
        Column(
            Modifier
                .padding(padding)
                .padding(horizontal = 20.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            val s = detail
            if (s == null && error == null) {
                Text("Loading…", color = SoftInk)
            } else if (s != null) {
                SoftCard {
                    val title = snapshotText(s.contextSnapshot, "job_title") ?: "Mock interview"
                    Text(title, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    Text("Status · ${s.status}", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                    s.overallScore?.let {
                        Spacer(Modifier.height(8.dp))
                        Text("Overall score · $it", style = MaterialTheme.typography.headlineSmall, color = Indigo)
                    }
                }
                FeedbackCard(s.feedback)
                SoftCard {
                    Text("Transcript", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(8.dp))
                    s.messages.forEach { msg ->
                        Text(
                            "${msg.role.replaceFirstChar { it.uppercase() }}: ${msg.content}",
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.padding(bottom = 8.dp),
                        )
                    }
                    if (s.messages.isEmpty()) Text("No turns saved.", color = SoftInk)
                }
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LiveInterviewReportScreen(sessionId: String, onBack: () -> Unit) {
    var detail by remember { mutableStateOf<LiveInterviewDto?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(sessionId) {
        runCatching { ApiFactory.api.liveInterview(sessionId).data }
            .onSuccess { detail = it }
            .onFailure { error = it.message }
    }
    Scaffold(
        containerColor = Canvas,
        topBar = {
            TopAppBar(
                title = { Text("Live interview report") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Canvas),
            )
        },
    ) { padding ->
        Column(
            Modifier
                .padding(padding)
                .padding(horizontal = 20.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            val s = detail
            if (s == null && error == null) {
                Text("Loading…", color = SoftInk)
            } else if (s != null) {
                SoftCard {
                    Text(
                        s.jobTitle.ifBlank { "Live interview" },
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                    )
                    if (s.company.isNotBlank()) Text(s.company, color = SoftInk)
                    Text("Status · ${s.status}", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                    feedbackScore(s.feedback)?.let {
                        Spacer(Modifier.height(8.dp))
                        Text("Overall score · $it", style = MaterialTheme.typography.headlineSmall, color = Indigo)
                    }
                }
                FeedbackCard(s.feedback)
                SoftCard {
                    Text("Transcript", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(8.dp))
                    s.transcript.forEach { turn ->
                        val text = turn.text.ifBlank { turn.content }
                        Text(
                            "${turn.role.replaceFirstChar { it.uppercase() }}: $text",
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.padding(bottom = 8.dp),
                        )
                    }
                    if (s.transcript.isEmpty()) Text("No transcript saved.", color = SoftInk)
                }
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
private fun FeedbackCard(feedback: Map<String, kotlinx.serialization.json.JsonElement>?) {
    if (feedback.isNullOrEmpty()) return
    SoftCard {
        Text("Report", style = MaterialTheme.typography.titleMedium)
        Spacer(Modifier.height(8.dp))
        feedbackString(feedback, "summary")?.let {
            Text(it, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(8.dp))
        }
        feedbackString(feedback, "knowledge_summary")?.let {
            Text("Knowledge", style = MaterialTheme.typography.labelLarge, color = SoftInk)
            Text(it, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(8.dp))
        }
        feedbackList(feedback, "strengths").takeIf { it.isNotEmpty() }?.let { list ->
            Text("Strengths", style = MaterialTheme.typography.labelLarge, color = SoftInk)
            list.forEach { Text("• $it", style = MaterialTheme.typography.bodyMedium) }
            Spacer(Modifier.height(8.dp))
        }
        val improvements = feedbackList(feedback, "improvements").ifEmpty { feedbackList(feedback, "suggestions") }
        if (improvements.isNotEmpty()) {
            Text("Improvements", style = MaterialTheme.typography.labelLarge, color = SoftInk)
            improvements.forEach { Text("• $it", style = MaterialTheme.typography.bodyMedium) }
        }
    }
}

@Composable
private fun ListScaffold(
    title: String,
    onBack: () -> Unit,
    error: String?,
    content: @Composable () -> Unit,
) {
    ScreenCanvas {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
            }
            Text(title, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        }
        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        Spacer(Modifier.height(8.dp))
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(10.dp),
            content = { content() },
        )
    }
}

private fun snapshotText(map: Map<String, kotlinx.serialization.json.JsonElement>?, key: String): String? =
    (map?.get(key) as? JsonPrimitive)?.contentOrNull?.takeIf { it.isNotBlank() }

private fun statusColor(status: String) = when (status.lowercase()) {
    "completed" -> InterviewGreen
    "active" -> AppliedBlue
    else -> OfferPurple
}

private fun feedbackScore(feedback: Map<String, kotlinx.serialization.json.JsonElement>?): Int? {
    if (feedback == null) return null
    return (feedback["overall_score"] as? JsonPrimitive)?.intOrNull
        ?: (feedback["rubric_overall"] as? JsonPrimitive)?.intOrNull
}

private fun feedbackString(feedback: Map<String, kotlinx.serialization.json.JsonElement>, key: String): String? =
    (feedback[key] as? JsonPrimitive)?.contentOrNull?.takeIf { it.isNotBlank() }

private fun feedbackList(feedback: Map<String, kotlinx.serialization.json.JsonElement>, key: String): List<String> {
    val arr = feedback[key] as? JsonArray ?: return emptyList()
    return arr.mapNotNull { (it as? JsonPrimitive)?.contentOrNull?.takeIf { s -> s.isNotBlank() } }
}
