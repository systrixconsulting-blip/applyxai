package com.applyxai.careerconnect.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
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
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.outlined.StarOutline
import androidx.compose.material.icons.outlined.WorkOutline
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
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.ApplicationDto
import com.applyxai.careerconnect.data.api.InterviewDto
import com.applyxai.careerconnect.data.api.JobDto
import com.applyxai.careerconnect.data.api.OfferDto
import com.applyxai.careerconnect.data.api.ProfileDto
import com.applyxai.careerconnect.data.api.UserDto
import com.applyxai.careerconnect.ui.components.AvatarCircle
import com.applyxai.careerconnect.ui.components.AwayBanner
import com.applyxai.careerconnect.ui.components.CompanyLogo
import com.applyxai.careerconnect.ui.components.HeroPartnerCard
import com.applyxai.careerconnect.ui.components.MatchBadge
import com.applyxai.careerconnect.ui.components.PillTabs
import com.applyxai.careerconnect.ui.components.PrettyField
import com.applyxai.careerconnect.ui.components.PrimaryButton
import com.applyxai.careerconnect.ui.components.ProgressRing
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SecondaryButton
import com.applyxai.careerconnect.ui.components.SettingsRow
import com.applyxai.careerconnect.ui.components.SkillChip
import com.applyxai.careerconnect.ui.components.SoftCard
import com.applyxai.careerconnect.ui.components.StatCard
import com.applyxai.careerconnect.ui.components.StatusBadge
import com.applyxai.careerconnect.ui.theme.AppliedBlue
import com.applyxai.careerconnect.ui.theme.Canvas
import com.applyxai.careerconnect.ui.theme.CardWhite
import com.applyxai.careerconnect.ui.theme.HeroBrush
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.Ink
import com.applyxai.careerconnect.ui.theme.InterviewGreen
import com.applyxai.careerconnect.ui.theme.OfferPurple
import com.applyxai.careerconnect.ui.theme.SoftInk
import com.applyxai.careerconnect.ui.theme.StatApplied
import com.applyxai.careerconnect.ui.theme.StatInterview
import com.applyxai.careerconnect.ui.theme.StatJobs
import com.applyxai.careerconnect.ui.theme.StatOffer
import com.applyxai.careerconnect.ui.theme.Violet
import kotlin.math.roundToInt

@Composable
fun HomeScreen(
    user: UserDto?,
    onOpenChat: () -> Unit,
    onOpenDiscover: () -> Unit,
    onOpenActivity: (tab: Int) -> Unit = {},
    onOpenMockInterviews: () -> Unit,
    onOpenLiveInterviews: () -> Unit,
    onOpenCampus: () -> Unit = {},
    onRefreshUser: suspend () -> Unit,
) {
    var jobsMatched by remember { mutableIntStateOf(0) }
    var applied by remember { mutableIntStateOf(0) }
    var pipelineInterviews by remember { mutableIntStateOf(0) }
    var offers by remember { mutableIntStateOf(0) }
    var mockCount by remember { mutableIntStateOf(0) }
    var liveCount by remember { mutableIntStateOf(0) }

    LaunchedEffect(Unit) {
        runCatching { onRefreshUser() }
        jobsMatched = runCatching { ApiFactory.api.jobs().data?.items.orEmpty().size }.getOrDefault(0)
        applied = runCatching {
            ApiFactory.api.dashboard().data?.totalApplied
                ?: ApiFactory.api.applications().data?.items.orEmpty().size
        }.getOrDefault(0)
        pipelineInterviews = runCatching { ApiFactory.api.interviews().data?.items.orEmpty().size }.getOrDefault(0)
        offers = runCatching { ApiFactory.api.offers().data?.items.orEmpty().size }.getOrDefault(0)
        mockCount = runCatching {
            ApiFactory.api.mockInterviewSessions().data?.total
                ?: ApiFactory.api.mockInterviewSessions().data?.items.orEmpty().size
        }.getOrDefault(0)
        liveCount = runCatching { ApiFactory.api.liveInterviews().data?.sessions.orEmpty().size }.getOrDefault(0)
    }

    val first = user?.firstName?.takeIf { it.isNotBlank() }
        ?: listOfNotNull(user?.firstName, user?.lastName).joinToString(" ").ifBlank { "there" }
    val fullName = listOfNotNull(user?.firstName, user?.lastName).joinToString(" ").ifBlank { "there" }

    ScreenCanvas {
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(
                        "Hello, $first!",
                        style = MaterialTheme.typography.headlineMedium,
                        fontWeight = FontWeight.Bold,
                        color = Ink,
                    )
                    Text("Ready for your next opportunity?", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                }
                AvatarCircle(fullName)
            }

            AwayBanner(user?.awayMode == true)

            HeroPartnerCard(onClick = onOpenChat)

            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                StatCard(
                    "$jobsMatched", "Jobs Matched", StatJobs, Modifier.weight(1f),
                    Icons.Outlined.WorkOutline, onClick = onOpenDiscover,
                )
                StatCard(
                    "$applied", "Applied", StatApplied, Modifier.weight(1f),
                    Icons.Outlined.Description, onClick = { onOpenActivity(1) },
                )
            }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                StatCard(
                    "$pipelineInterviews", "Interviews", StatInterview, Modifier.weight(1f),
                    Icons.Outlined.StarOutline, onClick = { onOpenActivity(2) },
                )
                StatCard(
                    "$offers", "Offers", StatOffer, Modifier.weight(1f),
                    Icons.Outlined.StarOutline, onClick = { onOpenActivity(3) },
                )
            }

            Text("Interview prep", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = Ink)
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                SoftCard(modifier = Modifier.weight(1f), onClick = onOpenMockInterviews) {
                    Text("$mockCount", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold, color = Ink)
                    Text("Mock interviews", style = MaterialTheme.typography.bodySmall, color = SoftInk)
                    Text("View reports ›", style = MaterialTheme.typography.labelLarge, color = Indigo)
                }
                SoftCard(modifier = Modifier.weight(1f), onClick = onOpenLiveInterviews) {
                    Text("$liveCount", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold, color = Ink)
                    Text("Live interviews", style = MaterialTheme.typography.bodySmall, color = SoftInk)
                    Text("View reports ›", style = MaterialTheme.typography.labelLarge, color = Violet)
                }
            }

            if (user?.instituteManaged == true) {
                SoftCard(onClick = onOpenCampus) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(
                            Modifier
                                .size(48.dp)
                                .clip(RoundedCornerShape(14.dp))
                                .background(Violet.copy(alpha = 0.12f)),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(Icons.Outlined.School, contentDescription = null, tint = Violet, modifier = Modifier.size(24.dp))
                        }
                        Spacer(Modifier.width(14.dp))
                        Column(Modifier.weight(1f)) {
                            Text("Campus Hub", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = Ink)
                            Text(
                                user.instituteName ?: "Your training institute",
                                style = MaterialTheme.typography.bodyMedium,
                                color = SoftInk,
                            )
                            val tier = user.instituteTier?.takeIf { it.isNotBlank() }
                            if (tier != null) {
                                Text("Campus plan: $tier", style = MaterialTheme.typography.bodySmall, color = SoftInk)
                            }
                        }
                        Text("›", color = SoftInk, style = MaterialTheme.typography.headlineSmall)
                    }
                }
            }

            SoftCard(onClick = onOpenDiscover) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        Modifier
                            .size(48.dp)
                            .clip(RoundedCornerShape(14.dp))
                            .background(Indigo.copy(alpha = 0.12f)),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(Icons.Outlined.WorkOutline, contentDescription = null, tint = Indigo, modifier = Modifier.size(22.dp))
                    }
                    Spacer(Modifier.width(14.dp))
                    Column(Modifier.weight(1f)) {
                        Text("Discover Jobs", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = Ink)
                        Text("Browse matches · ask your Internal agent to apply", style = MaterialTheme.typography.bodySmall, color = SoftInk)
                    }
                    Text("›", color = SoftInk, style = MaterialTheme.typography.headlineSmall)
                }
            }
            Spacer(Modifier.height(8.dp))
        }
    }
}

@Composable
fun ActivityScreen(
    initialTab: Int = 0,
    onOpenJobs: () -> Unit = {},
) {
    var tab by remember { mutableIntStateOf(initialTab.coerceIn(0, 3)) }
    var apps by remember { mutableStateOf<List<ApplicationDto>>(emptyList()) }
    var interviews by remember { mutableStateOf<List<InterviewDto>>(emptyList()) }
    var offers by remember { mutableStateOf<List<OfferDto>>(emptyList()) }

    LaunchedEffect(initialTab) {
        tab = initialTab.coerceIn(0, 3)
    }
    LaunchedEffect(Unit) {
        apps = runCatching { ApiFactory.api.applications().data?.items.orEmpty() }.getOrDefault(emptyList())
        interviews = runCatching { ApiFactory.api.interviews().data?.items.orEmpty() }.getOrDefault(emptyList())
        offers = runCatching { ApiFactory.api.offers().data?.items.orEmpty() }.getOrDefault(emptyList())
    }

    val filters = listOf(
        "All (${apps.size + interviews.size + offers.size})",
        "Applied (${apps.size})",
        "Interview (${interviews.size})",
        "Offer (${offers.size})",
    )

    ScreenCanvas {
        Text("Activity", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold, color = Ink)
        Text("Your pipeline · view only", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
        Spacer(Modifier.height(14.dp))
        PillTabs(tabs = filters, selected = tab, onSelect = { tab = it })
        Spacer(Modifier.height(14.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxSize()) {
            when (tab) {
                0 -> {
                    if (apps.isEmpty() && interviews.isEmpty() && offers.isEmpty()) {
                        item {
                            SoftCard(onClick = onOpenJobs) {
                                Text("No activity yet", style = MaterialTheme.typography.titleMedium, color = Ink)
                                Text("Browse jobs to get started ›", style = MaterialTheme.typography.bodyMedium, color = Indigo)
                            }
                        }
                    }
                    items(apps, key = { "a-${it.id}" }) { ActivityAppRow(it) }
                    items(interviews, key = { "i-${it.id}" }) { ActivityInterviewRow(it) }
                    items(offers, key = { "o-${it.id}" }) { ActivityOfferRow(it) }
                }
                1 -> {
                    if (apps.isEmpty()) {
                        item {
                            SoftCard(onClick = onOpenJobs) {
                                Text("No applications yet", color = SoftInk)
                                Text("Discover jobs ›", color = Indigo, style = MaterialTheme.typography.labelLarge)
                            }
                        }
                    }
                    items(apps, key = { it.id }) { ActivityAppRow(it) }
                }
                2 -> {
                    if (interviews.isEmpty()) {
                        item { SoftCard { Text("No interviews scheduled yet.", color = SoftInk) } }
                    }
                    items(interviews, key = { it.id }) { ActivityInterviewRow(it) }
                }
                else -> {
                    if (offers.isEmpty()) {
                        item { SoftCard { Text("No offers yet.", color = SoftInk) } }
                    }
                    items(offers, key = { it.id }) { ActivityOfferRow(it) }
                }
            }
        }
    }
}

@Composable
private fun ActivityAppRow(item: ApplicationDto) {
    SoftCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            CompanyLogo(item.company.orEmpty())
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(item.jobTitle ?: "Application", style = MaterialTheme.typography.titleMedium, color = Ink)
                Text(item.company.orEmpty(), style = MaterialTheme.typography.bodySmall, color = SoftInk)
            }
            StatusBadge(item.status?.replaceFirstChar { it.uppercase() } ?: "Applied", AppliedBlue)
        }
    }
}

@Composable
private fun ActivityInterviewRow(item: InterviewDto) {
    SoftCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            CompanyLogo(item.company.orEmpty())
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(item.jobTitle ?: "Interview", style = MaterialTheme.typography.titleMedium, color = Ink)
                Text(
                    item.scheduledAt.orEmpty().ifBlank { item.company.orEmpty() },
                    style = MaterialTheme.typography.bodySmall,
                    color = SoftInk,
                )
            }
            StatusBadge("Interview", InterviewGreen)
        }
    }
}

@Composable
private fun ActivityOfferRow(item: OfferDto) {
    SoftCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            CompanyLogo(item.company.orEmpty())
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(item.jobTitle ?: "Offer", style = MaterialTheme.typography.titleMedium, color = Ink)
                Text(item.company.orEmpty(), style = MaterialTheme.typography.bodySmall, color = SoftInk)
            }
            StatusBadge(item.status?.replaceFirstChar { it.uppercase() } ?: "Offer", OfferPurple)
        }
    }
}

@Composable
fun DiscoverScreen(
    initialTab: Int = 0,
    onOpenJob: (JobDto) -> Unit = {},
    onAskAgent: () -> Unit = {},
) {
    var jobs by remember { mutableStateOf<List<JobDto>>(emptyList()) }
    var apps by remember { mutableStateOf<List<ApplicationDto>>(emptyList()) }
    var query by remember { mutableStateOf("") }
    var tab by remember { mutableIntStateOf(initialTab.coerceIn(0, 2)) }
    val tabs = listOf("All Jobs", "Applied", "Saved")

    LaunchedEffect(initialTab) {
        tab = initialTab.coerceIn(0, 2)
    }
    LaunchedEffect(Unit) {
        jobs = runCatching { ApiFactory.api.jobs(pageSize = 50).data?.items.orEmpty() }.getOrDefault(emptyList())
        apps = runCatching { ApiFactory.api.applications().data?.items.orEmpty() }.getOrDefault(emptyList())
    }

    val appliedTitles = apps.mapNotNull { it.jobTitle?.lowercase() }.toSet()
    val filtered = jobs.filter { job ->
        val q = query.trim()
        val matchesQuery = q.isBlank() ||
            (job.title?.contains(q, true) == true) ||
            (job.company?.contains(q, true) == true) ||
            job.requiredSkills.any { it.contains(q, true) }
        val matchesTab = when (tab) {
            1 -> job.title?.lowercase() in appliedTitles
            2 -> false // Saved is visual-only until a save API exists
            else -> true
        }
        matchesQuery && matchesTab
    }

    ScreenCanvas {
        Text("Jobs", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold, color = Ink)
        Text("Browse matches · ask your Internal agent to apply", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
        Spacer(Modifier.height(12.dp))
        PrettyField(query, { query = it }, "Search jobs, skills, companies", leadingIcon = Icons.Outlined.Search)
        Spacer(Modifier.height(12.dp))
        PillTabs(tabs = tabs, selected = tab, onSelect = { tab = it })
        Spacer(Modifier.height(14.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxSize()) {
            if (filtered.isEmpty()) {
                item {
                    SoftCard(onClick = if (tab == 2) onAskAgent else null) {
                        Text(
                            when (tab) {
                                1 -> "No applied jobs in this list yet."
                                2 -> "Ask your Internal agent to shortlist roles for you ›"
                                else -> "No jobs match your search."
                            },
                            color = if (tab == 2) Indigo else SoftInk,
                            style = MaterialTheme.typography.bodyMedium,
                        )
                    }
                }
            }
            items(filtered, key = { it.id }) { job ->
                SoftCard(onClick = { onOpenJob(job) }) {
                    Row(verticalAlignment = Alignment.Top) {
                        CompanyLogo(job.company.orEmpty())
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Text(job.title ?: "Job", style = MaterialTheme.typography.titleMedium, color = Ink, fontWeight = FontWeight.SemiBold)
                            Text(job.company.orEmpty(), style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                            val place = job.location ?: job.city
                            if (!place.isNullOrBlank()) {
                                Text(place, style = MaterialTheme.typography.bodySmall, color = SoftInk)
                            }
                            Spacer(Modifier.height(8.dp))
                            MatchBadge(job.matchScore?.roundToInt())
                        }
                        Icon(Icons.Outlined.BookmarkBorder, contentDescription = null, tint = SoftInk)
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun JobDetailScreen(job: JobDto, onBack: () -> Unit, onAskAgent: () -> Unit) {
    var tab by remember { mutableIntStateOf(0) }
    val salary = buildSalary(job)
    Scaffold(
        containerColor = Canvas,
        topBar = {
            TopAppBar(
                title = { },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = {}) {
                        Icon(Icons.Outlined.BookmarkBorder, contentDescription = null)
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Canvas),
            )
        },
                bottomBar = {
            Column(
                Modifier
                    .background(CardWhite)
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                PrimaryButton("Ask agent to apply", onClick = onAskAgent)
                SecondaryButton("Message Internal Agent", onClick = onAskAgent)
            }
        },
    ) { padding ->
        Column(
            Modifier
                .padding(padding)
                .padding(horizontal = 20.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Box(
                Modifier
                    .fillMaxWidth()
                    .height(140.dp)
                    .clip(RoundedCornerShape(20.dp))
                    .background(HeroBrush),
                contentAlignment = Alignment.Center,
            ) {
                CompanyLogo(job.company.orEmpty())
            }
            Text(job.title ?: "Job", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold, color = Ink)
            Text(job.company.orEmpty(), style = MaterialTheme.typography.bodyLarge, color = SoftInk)
            val place = job.location ?: job.city
            if (!place.isNullOrBlank() || salary != null) {
                Text(
                    listOfNotNull(place, salary).joinToString(" · "),
                    style = MaterialTheme.typography.bodyMedium,
                    color = SoftInk,
                )
            }
            MatchBadge(job.matchScore?.roundToInt())
            PillTabs(
                tabs = listOf("Overview", "Requirements", "Company"),
                selected = tab,
                onSelect = { tab = it },
            )
            when (tab) {
                0 -> {
                    SoftCard {
                        Text("Job Overview", style = MaterialTheme.typography.titleMedium, color = Ink)
                        Spacer(Modifier.height(8.dp))
                        Text(
                            job.description?.take(900)?.ifBlank { null }
                                ?: "Ask your Internal agent for a full walkthrough of this role.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = SoftInk,
                        )
                    }
                }
                1 -> {
                    SoftCard {
                        Text("Required Skills", style = MaterialTheme.typography.titleMedium, color = Ink)
                        Spacer(Modifier.height(10.dp))
                        if (job.requiredSkills.isEmpty()) {
                            Text("No structured skills listed yet.", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                        } else {
                            FlowRow(
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                job.requiredSkills.forEach { SkillChip(it) }
                            }
                        }
                    }
                }
                else -> {
                    SoftCard {
                        Text("Company", style = MaterialTheme.typography.titleMedium, color = Ink)
                        Spacer(Modifier.height(8.dp))
                        Text(job.company ?: "—", style = MaterialTheme.typography.bodyLarge, color = Ink)
                        Text(
                            "Open chat to learn more from your Internal agent.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = SoftInk,
                        )
                    }
                }
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
fun ProfileScreen(
    user: UserDto?,
    onOpenSettings: () -> Unit,
    onOpenResumes: () -> Unit,
    onOpenSkills: () -> Unit,
    onOpenCareerPreferences: () -> Unit = {},
    onOpenCampus: () -> Unit = {},
    onOpenMockInterviews: () -> Unit = {},
) {
    var profile by remember { mutableStateOf<ProfileDto?>(null) }
    var resumeCount by remember { mutableIntStateOf(0) }
    LaunchedEffect(Unit) {
        profile = runCatching { ApiFactory.api.profile().data }.getOrNull()
        resumeCount = runCatching { ApiFactory.api.resumes().data?.resumes.orEmpty().size }.getOrDefault(0)
    }
    val name = listOfNotNull(user?.firstName, user?.lastName).joinToString(" ").ifBlank { "Candidate" }
    val title = profile?.currentTitle ?: profile?.headline ?: "Career Connect member"
    val location = profile?.location ?: profile?.city
    val skillCount = profile?.skills.orEmpty().size
    val completeness = profile?.completion?.percent
        ?: listOfNotNull(profile?.headline, profile?.currentTitle, location, profile?.currentCompany)
            .size.let { filled -> ((filled / 4f) * 100).roundToInt().coerceIn(20, 95) }

    ScreenCanvas {
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("My Profile", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold, color = Ink)
            SoftCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    AvatarCircle(name, size = 64)
                    Spacer(Modifier.width(14.dp))
                    Column(Modifier.weight(1f)) {
                        Text(name, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold, color = Ink)
                        Text(title, style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                        if (!location.isNullOrBlank()) {
                            Text(location, style = MaterialTheme.typography.bodySmall, color = SoftInk)
                        }
                    }
                    ProgressRing(completeness)
                }
            }

            SettingsRow(
                title = "Resumes",
                subtitle = "$resumeCount in library · view only",
                icon = Icons.Outlined.Description,
                accent = Indigo,
                onClick = onOpenResumes,
            )
            SettingsRow(
                title = "Skills",
                subtitle = if (skillCount == 0) "Add skills" else "$skillCount skills · tap to manage",
                icon = Icons.Outlined.StarOutline,
                accent = Violet,
                onClick = onOpenSkills,
            )
            SettingsRow(
                title = "Career preferences",
                subtitle = "Roles and locations",
                icon = Icons.Outlined.WorkOutline,
                accent = AppliedBlue,
                onClick = onOpenCareerPreferences,
            )
            SettingsRow(
                title = "Experience",
                subtitle = profile?.currentCompany ?: "Update preferences for targeting",
                icon = Icons.Outlined.Description,
                accent = AppliedBlue,
                onClick = onOpenCareerPreferences,
            )
            if (user?.instituteManaged == true) {
                SettingsRow(
                    title = "Campus / Education",
                    subtitle = user.instituteName ?: "Open campus hub",
                    icon = Icons.Outlined.School,
                    accent = InterviewGreen,
                    onClick = onOpenCampus,
                )
            } else {
                SettingsRow(
                    title = "Education",
                    subtitle = "Ask your Internal agent to update education",
                    icon = Icons.Outlined.School,
                    accent = InterviewGreen,
                    onClick = onOpenSettings,
                )
            }
            SettingsRow(
                title = "Mock interviews",
                subtitle = "View practice reports",
                icon = Icons.Outlined.StarOutline,
                accent = Violet,
                onClick = onOpenMockInterviews,
            )
            SettingsRow(
                title = "Settings",
                subtitle = "Away mode, privacy, preferences",
                icon = Icons.Outlined.Settings,
                accent = SoftInk,
                onClick = onOpenSettings,
            )
            Spacer(Modifier.height(16.dp))
        }
    }
}

private fun buildSalary(job: JobDto): String? {
    val min = job.salaryMin
    val max = job.salaryMax
    if (min == null && max == null) return null
    val currency = job.salaryCurrency?.ifBlank { null } ?: "INR"
    return when {
        min != null && max != null -> "$min–$max $currency"
        min != null -> "From $min $currency"
        else -> "Up to $max $currency"
    }
}
