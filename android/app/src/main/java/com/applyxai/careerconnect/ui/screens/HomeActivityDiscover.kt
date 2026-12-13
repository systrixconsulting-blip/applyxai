package com.applyxai.careerconnect.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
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
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material.icons.outlined.WorkOutline
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.TabRowDefaults
import androidx.compose.material3.TabRowDefaults.tabIndicatorOffset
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
import com.applyxai.careerconnect.ui.components.MatchBadge
import com.applyxai.careerconnect.ui.components.NavTile
import com.applyxai.careerconnect.ui.components.PrettyField
import com.applyxai.careerconnect.ui.components.PrimaryButton
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SettingsRow
import com.applyxai.careerconnect.ui.components.SoftCard
import com.applyxai.careerconnect.ui.components.StatCard
import com.applyxai.careerconnect.ui.components.StatusBadge
import com.applyxai.careerconnect.ui.theme.AppliedBlue
import com.applyxai.careerconnect.ui.theme.Canvas
import com.applyxai.careerconnect.ui.theme.CardWhite
import com.applyxai.careerconnect.ui.theme.HeroBrush
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.InterviewGreen
import com.applyxai.careerconnect.ui.theme.MatchGreen
import com.applyxai.careerconnect.ui.theme.OfferPurple
import com.applyxai.careerconnect.ui.theme.SoftInk
import com.applyxai.careerconnect.ui.theme.Violet
import kotlin.math.roundToInt

@Composable
fun HomeScreen(
    user: UserDto?,
    onOpenChat: () -> Unit,
    onOpenDiscover: () -> Unit,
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
        mockCount = runCatching { ApiFactory.api.mockInterviewSessions().data?.total
            ?: ApiFactory.api.mockInterviewSessions().data?.items.orEmpty().size }.getOrDefault(0)
        liveCount = runCatching { ApiFactory.api.liveInterviews().data?.sessions.orEmpty().size }.getOrDefault(0)
    }

    val name = listOfNotNull(user?.firstName, user?.lastName).joinToString(" ").ifBlank { "there" }
    ScreenCanvas {
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Good to see you,", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                    Text(name, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
                }
                AvatarCircle(name)
            }

            AwayBanner(user?.awayMode == true)

            SoftCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Your AI Career Partner", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text(
                            "Chat with your Internal agent for matches, applications, and next steps.",
                            style = MaterialTheme.typography.bodySmall,
                            color = SoftInk,
                        )
                    }
                    Box(
                        Modifier
                            .size(64.dp)
                            .clip(RoundedCornerShape(18.dp))
                            .background(HeroBrush),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("AI", color = Color.White, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                    }
                }
            }

            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                StatCard("$jobsMatched", "Jobs Matched", Indigo, Modifier.weight(1f))
                StatCard("$applied", "Applied", AppliedBlue, Modifier.weight(1f))
            }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                StatCard("$pipelineInterviews", "Interviews", InterviewGreen, Modifier.weight(1f))
                StatCard("$offers", "Job Offers", OfferPurple, Modifier.weight(1f))
            }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                SoftCard(modifier = Modifier.weight(1f), onClick = onOpenMockInterviews) {
                    Text("$mockCount", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                    Text("Mock interviews", style = MaterialTheme.typography.bodySmall, color = SoftInk)
                    Text("View reports ›", style = MaterialTheme.typography.labelLarge, color = Indigo)
                }
                SoftCard(modifier = Modifier.weight(1f), onClick = onOpenLiveInterviews) {
                    Text("$liveCount", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                    Text("Live interviews", style = MaterialTheme.typography.bodySmall, color = SoftInk)
                    Text("View reports ›", style = MaterialTheme.typography.labelLarge, color = Violet)
                }
            }

            if (user?.instituteManaged == true) {
                SoftCard(onClick = onOpenCampus) {
                    Text("Campus partner", style = MaterialTheme.typography.titleMedium)
                    Text(user.instituteName ?: "Your training institute", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                    val tier = user.instituteTier?.takeIf { it.isNotBlank() }
                    if (tier != null) {
                        Text(
                            "Campus plan: $tier",
                            style = MaterialTheme.typography.bodySmall,
                            color = SoftInk,
                        )
                    }
                    val modules = user.instituteModules
                    val extras = listOfNotNull(
                        "courses".takeIf { modules["courses"] == true },
                        "certificates".takeIf { modules["certificates"] == true },
                        "fee_plans".takeIf { modules["fee_plans"] == true },
                        "live_classes".takeIf { modules["live_classes"] == true },
                        "assessments".takeIf { modules["assessments"] == true },
                    )
                    if (extras.isNotEmpty()) {
                        Text(
                            "Unlocked: ${extras.joinToString(", ")} · Open ›",
                            style = MaterialTheme.typography.labelLarge,
                            color = Violet,
                        )
                    } else {
                        Text("Open campus ›", style = MaterialTheme.typography.labelLarge, color = Violet)
                    }
                }
            }

            NavTile(
                title = "Chat with AI",
                subtitle = "Internal agent · Team · Institute",
                accent = Indigo,
                icon = Icons.Outlined.ChatBubbleOutline,
                onClick = onOpenChat,
            )
            NavTile(
                title = "Discover Jobs",
                subtitle = "Browse matches · read-only",
                accent = Violet,
                icon = Icons.Outlined.WorkOutline,
                onClick = onOpenDiscover,
            )
            Spacer(Modifier.height(12.dp))
        }
    }
}

@Composable
fun ActivityScreen() {
    var tab by remember { mutableIntStateOf(0) }
    var apps by remember { mutableStateOf<List<ApplicationDto>>(emptyList()) }
    var interviews by remember { mutableStateOf<List<InterviewDto>>(emptyList()) }
    var offers by remember { mutableStateOf<List<OfferDto>>(emptyList()) }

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
        Text("Activity", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        Text("Your pipeline · view only", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
        Spacer(Modifier.height(12.dp))
        Row(
            Modifier.horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            filters.forEachIndexed { i, label ->
                FilterChip(
                    selected = tab == i,
                    onClick = { tab = i },
                    label = { Text(label) },
                    colors = FilterChipDefaults.filterChipColors(
                        selectedContainerColor = Indigo,
                        selectedLabelColor = Color.White,
                    ),
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxSize()) {
            when (tab) {
                0 -> {
                    items(apps, key = { "a-${it.id}" }) { ActivityAppRow(it) }
                    items(interviews, key = { "i-${it.id}" }) { ActivityInterviewRow(it) }
                    items(offers, key = { "o-${it.id}" }) { ActivityOfferRow(it) }
                }
                1 -> items(apps, key = { it.id }) { ActivityAppRow(it) }
                2 -> items(interviews, key = { it.id }) { ActivityInterviewRow(it) }
                else -> items(offers, key = { it.id }) { ActivityOfferRow(it) }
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
                Text(item.jobTitle ?: "Application", style = MaterialTheme.typography.titleMedium)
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
                Text(item.jobTitle ?: "Interview", style = MaterialTheme.typography.titleMedium)
                Text(item.scheduledAt.orEmpty().ifBlank { item.company.orEmpty() }, style = MaterialTheme.typography.bodySmall, color = SoftInk)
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
                Text(item.jobTitle ?: "Offer", style = MaterialTheme.typography.titleMedium)
                Text(item.company.orEmpty(), style = MaterialTheme.typography.bodySmall, color = SoftInk)
            }
            StatusBadge(item.status?.replaceFirstChar { it.uppercase() } ?: "Offer", OfferPurple)
        }
    }
}

@Composable
fun DiscoverScreen(
    onOpenJob: (JobDto) -> Unit = {},
) {
    var jobs by remember { mutableStateOf<List<JobDto>>(emptyList()) }
    var query by remember { mutableStateOf("") }
    var chip by remember { mutableStateOf("All") }
    val chips = listOf("All", "Remote", "Full-time", "Contract")

    LaunchedEffect(Unit) {
        jobs = runCatching { ApiFactory.api.jobs(pageSize = 50).data?.items.orEmpty() }.getOrDefault(emptyList())
    }

    val filtered = jobs.filter { job ->
        val q = query.trim()
        val matchesQuery = q.isBlank() ||
            (job.title?.contains(q, true) == true) ||
            (job.company?.contains(q, true) == true) ||
            job.requiredSkills.any { it.contains(q, true) }
        val matchesChip = when (chip) {
            "Remote" -> job.workSetting?.contains("remote", true) == true ||
                job.location?.contains("remote", true) == true
            "Full-time" -> job.employmentType?.contains("full", true) == true
            "Contract" -> job.employmentType?.contains("contract", true) == true
            else -> true
        }
        matchesQuery && matchesChip
    }

    ScreenCanvas {
        Text("Discover Jobs", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        Text("Browse matches · ask your Internal agent to apply", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
        Spacer(Modifier.height(12.dp))
        SoftCard {
            PrettyField(query, { query = it }, "Search by role, skill or company", leadingIcon = Icons.Outlined.Search)
        }
        Spacer(Modifier.height(10.dp))
        Row(
            Modifier.horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Outlined.Tune, contentDescription = null, tint = SoftInk, modifier = Modifier.size(20.dp))
            chips.forEach { label ->
                FilterChip(
                    selected = chip == label,
                    onClick = { chip = label },
                    label = { Text(label) },
                    colors = FilterChipDefaults.filterChipColors(
                        selectedContainerColor = Indigo,
                        selectedLabelColor = Color.White,
                    ),
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxSize()) {
            items(filtered, key = { it.id }) { job ->
                SoftCard(onClick = { onOpenJob(job) }) {
                    Row(verticalAlignment = Alignment.Top) {
                        CompanyLogo(job.company.orEmpty())
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Text(job.title ?: "Job", style = MaterialTheme.typography.titleMedium)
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

@OptIn(ExperimentalMaterial3Api::class)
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
            Box(Modifier.background(CardWhite).padding(16.dp)) {
                PrimaryButton("Ask agent to apply", onClick = onAskAgent)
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
            CompanyLogo(job.company.orEmpty())
            Text(job.title ?: "Job", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
            Text(job.company.orEmpty(), style = MaterialTheme.typography.bodyLarge, color = SoftInk)
            val place = job.location ?: job.city
            if (!place.isNullOrBlank() || salary != null) {
                Text(listOfNotNull(place, salary).joinToString(" · "), style = MaterialTheme.typography.bodyMedium, color = SoftInk)
            }
            MatchBadge(job.matchScore?.roundToInt())
            TabRow(
                selectedTabIndex = tab,
                containerColor = Color.Transparent,
                contentColor = Indigo,
                indicator = { positions ->
                    TabRowDefaults.SecondaryIndicator(
                        Modifier.tabIndicatorOffset(positions[tab]),
                        color = Indigo,
                    )
                },
            ) {
                listOf("Overview", "Requirements", "Company").forEachIndexed { i, label ->
                    Tab(selected = tab == i, onClick = { tab = i }, text = { Text(label) })
                }
            }
            when (tab) {
                0 -> {
                    Text("Job Overview", style = MaterialTheme.typography.titleMedium)
                    Text(
                        job.description?.take(900)?.ifBlank { null }
                            ?: "Ask your Internal agent for a full walkthrough of this role.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = SoftInk,
                    )
                }
                1 -> {
                    Text("Key requirements", style = MaterialTheme.typography.titleMedium)
                    if (job.requiredSkills.isEmpty()) {
                        Text("No structured skills listed yet.", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                    } else {
                        job.requiredSkills.forEach { Text("• $it", style = MaterialTheme.typography.bodyMedium) }
                    }
                }
                else -> {
                    Text("Company", style = MaterialTheme.typography.titleMedium)
                    Text(job.company ?: "—", style = MaterialTheme.typography.bodyLarge)
                    Text("Open chat to learn more from your Internal agent.", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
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
            Text("My Profile", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
            SoftCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    AvatarCircle(name, size = 64)
                    Spacer(Modifier.width(14.dp))
                    Column(Modifier.weight(1f)) {
                        Text(name, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text(title, style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                        if (!location.isNullOrBlank()) {
                            Text(location, style = MaterialTheme.typography.bodySmall, color = SoftInk)
                        }
                    }
                }
                Spacer(Modifier.height(16.dp))
                Text("Profile Completeness", style = MaterialTheme.typography.labelLarge)
                Spacer(Modifier.height(6.dp))
                LinearProgressIndicator(
                    progress = { completeness / 100f },
                    modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(999.dp)),
                    color = MatchGreen,
                    trackColor = Color(0xFFE5E7EB),
                )
                Spacer(Modifier.height(4.dp))
                Text("$completeness%", style = MaterialTheme.typography.bodySmall, color = SoftInk)
            }

            SettingsRow("Resumes", "$resumeCount in library · view only", onClick = onOpenResumes)
            SettingsRow("Skills", if (skillCount == 0) "Add skills" else "$skillCount skills · tap to manage", onClick = onOpenSkills)
            SettingsRow("Experience", profile?.currentCompany ?: "Managed on web")
            SettingsRow("Education", "Managed on web")
            SettingsRow("Settings", "Away mode, privacy, preferences", onClick = onOpenSettings)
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
