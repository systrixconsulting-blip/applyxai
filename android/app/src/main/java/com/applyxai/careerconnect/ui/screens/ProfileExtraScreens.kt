package com.applyxai.careerconnect.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.CareerSectionBody
import com.applyxai.careerconnect.data.api.CareerSectionDto
import com.applyxai.careerconnect.data.api.ResumeDto
import com.applyxai.careerconnect.data.api.SkillItemDto
import com.applyxai.careerconnect.data.api.SkillsSectionBody
import com.applyxai.careerconnect.ui.components.GhostButton
import com.applyxai.careerconnect.ui.components.PrimaryButton
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SoftCard
import com.applyxai.careerconnect.ui.components.StatusBadge
import com.applyxai.careerconnect.ui.theme.Canvas
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.MatchGreen
import com.applyxai.careerconnect.ui.theme.SoftInk
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull

@Composable
fun ResumesScreen(onBack: () -> Unit, onOpen: (ResumeDto) -> Unit) {
    var resumes by remember { mutableStateOf<List<ResumeDto>>(emptyList()) }
    var builtCount by remember { mutableStateOf(0) }
    var error by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) {
        runCatching { ApiFactory.api.resumes().data }
            .onSuccess {
                resumes = it?.resumes.orEmpty()
                builtCount = it?.builtCount ?: 0
            }
            .onFailure { error = it.message }
    }
    ScreenCanvas {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
            }
            Column {
                Text("Resumes", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                Text("View only · $builtCount built", style = MaterialTheme.typography.bodySmall, color = SoftInk)
            }
        }
        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        Spacer(Modifier.height(8.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxSize()) {
            if (resumes.isEmpty()) {
                item { SoftCard { Text("No resumes yet. Build them on the web app.", color = SoftInk) } }
            }
            items(resumes, key = { it.id }) { resume ->
                SoftCard(onClick = { onOpen(resume) }) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(resume.name.ifBlank { resume.filename }, style = MaterialTheme.typography.titleMedium)
                            Text(
                                "${resume.fileType.uppercase()} · ${(resume.fileSize / 1024).coerceAtLeast(1)} KB",
                                style = MaterialTheme.typography.bodySmall,
                                color = SoftInk,
                            )
                            resume.createdAt?.let {
                                Text(it.take(16).replace('T', ' '), style = MaterialTheme.typography.bodySmall, color = SoftInk)
                            }
                        }
                        if (resume.isDefault) StatusBadge("Default", MatchGreen)
                        if (isBuiltResume(resume)) {
                            Spacer(Modifier.width(6.dp))
                            StatusBadge("Built", Indigo)
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ResumeDetailScreen(resume: ResumeDto, onBack: () -> Unit) {
    Scaffold(
        containerColor = Canvas,
        topBar = {
            TopAppBar(
                title = { Text("Resume") },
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
            SoftCard {
                Text(resume.name.ifBlank { resume.filename }, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text(resume.filename, style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (resume.isDefault) StatusBadge("Default", MatchGreen)
                    if (isBuiltResume(resume)) StatusBadge("Built", Indigo)
                    StatusBadge(resume.fileType.uppercase().ifBlank { "FILE" }, SoftInk)
                }
                Spacer(Modifier.height(8.dp))
                Text("Size · ${(resume.fileSize / 1024).coerceAtLeast(1)} KB", color = SoftInk)
                resume.createdAt?.let { Text("Created · ${it.take(19).replace('T', ' ')}", color = SoftInk) }
            }
            SoftCard {
                Text("Master skills", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(8.dp))
                val skills = resume.masterSkills.orEmpty()
                if (skills.isEmpty()) Text("No master skills on this resume.", color = SoftInk)
                else skills.forEach { Text("• $it", style = MaterialTheme.typography.bodyMedium) }
            }
            SoftCard {
                Text("View only on mobile", style = MaterialTheme.typography.titleMedium)
                Text(
                    "Download and rebuild are available on the web app. Career Connect shows your library here for reference.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = SoftInk,
                )
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun SkillsScreen(onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var skills by remember { mutableStateOf<List<String>>(emptyList()) }
    var draft by remember { mutableStateOf("") }
    var error by remember { mutableStateOf<String?>(null) }
    var message by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(false) }

    fun reload() {
        scope.launch {
            runCatching { ApiFactory.api.profile().data?.skills.orEmpty() }
                .onSuccess { skills = it }
                .onFailure { error = it.message }
        }
    }

    fun save(next: List<String>) {
        loading = true
        error = null
        scope.launch {
            try {
                val body = SkillsSectionBody(next.map { SkillItemDto(it) })
                val resp = ApiFactory.api.updateSkills(body)
                if (resp.success) {
                    skills = resp.data?.skills?.ifEmpty { next } ?: next
                    message = "Skills updated"
                } else {
                    error = resp.error?.message ?: "Could not update skills"
                }
            } catch (e: Exception) {
                error = e.message
            } finally {
                loading = false
            }
        }
    }

    LaunchedEffect(Unit) { reload() }

    ScreenCanvas {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
            }
            Text("Skills", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        }
        Text("Add or remove skills on your profile", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
        Spacer(Modifier.height(12.dp))
        SoftCard {
            OutlinedTextField(
                value = draft,
                onValueChange = { draft = it },
                label = { Text("New skill") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                shape = RoundedCornerShape(14.dp),
            )
            Spacer(Modifier.height(10.dp))
            PrimaryButton(
                text = "Add skill",
                enabled = draft.isNotBlank() && !loading,
                loading = loading,
                onClick = {
                    val name = draft.trim()
                    if (name.isBlank()) return@PrimaryButton
                    if (skills.any { it.equals(name, ignoreCase = true) }) {
                        error = "Skill already added"
                        return@PrimaryButton
                    }
                    draft = ""
                    save(skills + name)
                },
            )
        }
        SoftCard {
            if (skills.isEmpty()) {
                Text("No skills yet.", color = SoftInk)
            } else {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    skills.forEach { skill ->
                        FilterChip(
                            selected = true,
                            onClick = {},
                            label = { Text(skill) },
                            trailingIcon = {
                                IconButton(
                                    onClick = { save(skills.filterNot { it == skill }) },
                                    modifier = Modifier.size(24.dp),
                                ) {
                                    Icon(Icons.Outlined.Close, contentDescription = "Remove", modifier = Modifier.size(16.dp))
                                }
                            },
                        )
                    }
                }
            }
        }
        message?.let { Text(it, color = Indigo) }
        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
    }
}

@Composable
fun CareerPreferencesScreen(onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var roles by remember { mutableStateOf("") }
    var locations by remember { mutableStateOf("") }
    var message by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        runCatching { ApiFactory.api.profile().data }.onSuccess { p ->
            roles = p?.preferredRoles.orEmpty().joinToString(", ")
            locations = p?.preferredLocations.orEmpty().joinToString(", ")
        }.onFailure { error = it.message }
    }

    ScreenCanvas {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
            }
            Text("Career preferences", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.height(12.dp))
        SoftCard {
            Text("Preferred roles", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                value = roles,
                onValueChange = { roles = it },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("Comma-separated roles") },
                shape = RoundedCornerShape(14.dp),
            )
            Spacer(Modifier.height(12.dp))
            Text("Preferred locations", style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                value = locations,
                onValueChange = { locations = it },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("Comma-separated locations") },
                shape = RoundedCornerShape(14.dp),
            )
            Spacer(Modifier.height(14.dp))
            PrimaryButton(
                text = "Save preferences",
                loading = loading,
                onClick = {
                    loading = true
                    error = null
                    scope.launch {
                        try {
                            val body = CareerSectionBody(
                                CareerSectionDto(
                                    preferredRoles = roles.split(",").map { it.trim() }.filter { it.isNotEmpty() },
                                    preferredLocations = locations.split(",").map { it.trim() }.filter { it.isNotEmpty() },
                                ),
                            )
                            val resp = ApiFactory.api.updateCareer(body)
                            if (resp.success) message = "Preferences saved"
                            else error = resp.error?.message ?: "Save failed"
                        } catch (e: Exception) {
                            error = e.message
                        } finally {
                            loading = false
                        }
                    }
                },
            )
            message?.let { Text(it, color = Indigo) }
            error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        }
    }
}

@Composable
fun PrivacyDataScreen(
    email: String?,
    instituteManaged: Boolean,
    onBack: () -> Unit,
    onResetPassword: () -> Unit,
    onLogoutAll: () -> Unit,
) {
    ScreenCanvas {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
            }
            Text("Privacy & data", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.height(12.dp))
        SoftCard {
            Text("Account", style = MaterialTheme.typography.titleMedium)
            Text(email.orEmpty(), style = MaterialTheme.typography.bodyLarge)
            if (instituteManaged) {
                Spacer(Modifier.height(8.dp))
                Text("Campus-managed account · billing is hidden on mobile.", color = SoftInk)
            }
        }
        SoftCard {
            Text("Password", style = MaterialTheme.typography.titleMedium)
            Text("Email a secure reset link to change your password.", color = SoftInk)
            Spacer(Modifier.height(10.dp))
            PrimaryButton("Email reset link", onClick = onResetPassword)
        }
        SoftCard {
            Text("Sessions", style = MaterialTheme.typography.titleMedium)
            Text("Sign out everywhere if you used a shared device.", color = SoftInk)
            Spacer(Modifier.height(10.dp))
            GhostButton("Sign out of all devices", onClick = onLogoutAll)
        }
        SoftCard {
            Text("Your data", style = MaterialTheme.typography.titleMedium)
            Text(
                "Chat, applications, and profile data stay on ApplyXAI. Ask your Internal agent if you need an export or deletion request.",
                style = MaterialTheme.typography.bodyMedium,
                color = SoftInk,
            )
        }
    }
}

private fun isBuiltResume(resume: ResumeDto): Boolean {
    val generated = (resume.aiMetadata?.get("generated_by") as? JsonPrimitive)?.contentOrNull
    return generated in setOf("ai", "automation", "preparation")
}
