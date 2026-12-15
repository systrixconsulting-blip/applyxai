package com.applyxai.careerconnect.ui

import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.ListAlt
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material.icons.outlined.WorkOutline
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.applyxai.careerconnect.CareerConnectApp
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.EmailBody
import com.applyxai.careerconnect.data.api.JobDto
import com.applyxai.careerconnect.data.api.ResumeDto
import com.applyxai.careerconnect.data.api.UserDto
import com.applyxai.careerconnect.ui.screens.ActivityScreen
import com.applyxai.careerconnect.ui.screens.CampusHubScreen
import com.applyxai.careerconnect.ui.screens.CareerPreferencesScreen
import com.applyxai.careerconnect.ui.screens.ChatHubScreen
import com.applyxai.careerconnect.ui.screens.ChatThreadScreen
import com.applyxai.careerconnect.ui.screens.DiscoverScreen
import com.applyxai.careerconnect.ui.screens.ForgotPasswordScreen
import com.applyxai.careerconnect.ui.screens.HomeScreen
import com.applyxai.careerconnect.ui.screens.JobDetailScreen
import com.applyxai.careerconnect.ui.screens.LiveInterviewListScreen
import com.applyxai.careerconnect.ui.screens.LiveInterviewReportScreen
import com.applyxai.careerconnect.ui.screens.LoginScreen
import com.applyxai.careerconnect.ui.screens.MockInterviewListScreen
import com.applyxai.careerconnect.ui.screens.MockInterviewReportScreen
import com.applyxai.careerconnect.ui.screens.PrivacyDataScreen
import com.applyxai.careerconnect.ui.screens.ProfileScreen
import com.applyxai.careerconnect.ui.screens.ResetPasswordScreen
import com.applyxai.careerconnect.ui.screens.ResumeDetailScreen
import com.applyxai.careerconnect.ui.screens.ResumesScreen
import com.applyxai.careerconnect.ui.screens.SettingsScreen
import com.applyxai.careerconnect.ui.screens.SkillsScreen
import com.applyxai.careerconnect.ui.screens.SplashScreen
import com.applyxai.careerconnect.ui.theme.Canvas
import com.applyxai.careerconnect.ui.theme.CardWhite
import com.applyxai.careerconnect.ui.theme.Indigo
import kotlinx.coroutines.launch

@Composable
fun CareerConnectAppRoot(
    initialResetToken: String? = null,
    initialDeepLink: String? = null,
) {
    val nav = rememberNavController()
    val context = LocalContext.current
    val session = (context.applicationContext as CareerConnectApp).session
    var user by remember { mutableStateOf<UserDto?>(null) }
    var pendingDeepLink by remember { mutableStateOf(initialDeepLink) }

    LaunchedEffect(initialDeepLink) {
        if (!initialDeepLink.isNullOrBlank()) pendingDeepLink = initialDeepLink
    }

    fun onLoggedIn(u: UserDto) {
        user = u
        nav.navigate("tabs") { popUpTo(0) { inclusive = true } }
    }

    fun onLoggedOut() {
        user = null
        pendingDeepLink = null
        nav.navigate("login") { popUpTo(0) { inclusive = true } }
    }

    NavHost(
        navController = nav,
        startDestination = when {
            !initialResetToken.isNullOrBlank() -> "reset"
            else -> "splash"
        },
    ) {
        composable("splash") {
            SplashScreen(
                session = session,
                onAuthed = { onLoggedIn(it) },
                onGuest = { nav.navigate("login") { popUpTo("splash") { inclusive = true } } },
            )
        }
        composable("login") {
            LoginScreen(onLoggedIn = { onLoggedIn(it) }, onForgot = { nav.navigate("forgot") })
        }
        composable("forgot") { ForgotPasswordScreen(onBack = { nav.popBackStack() }) }
        composable("reset") {
            ResetPasswordScreen(
                token = initialResetToken.orEmpty(),
                onDone = { nav.navigate("login") { popUpTo(0) { inclusive = true } } },
            )
        }
        composable("tabs") {
            MainTabs(
                user = user,
                onUserUpdated = { user = it },
                onLogout = { onLoggedOut() },
                pendingDeepLink = pendingDeepLink,
                onDeepLinkConsumed = { pendingDeepLink = null },
            )
        }
    }
}

@Composable
private fun MainTabs(
    user: UserDto?,
    onUserUpdated: (UserDto) -> Unit,
    onLogout: () -> Unit,
    pendingDeepLink: String? = null,
    onDeepLinkConsumed: () -> Unit = {},
) {
    val tabNav = rememberNavController()
    val backStack by tabNav.currentBackStackEntryAsState()
    val route = backStack?.destination?.route ?: "home"
    var selectedJob by remember { mutableStateOf<JobDto?>(null) }
    var selectedResume by remember { mutableStateOf<ResumeDto?>(null) }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val session = (context.applicationContext as CareerConnectApp).session
    val tabs = listOf(
        Triple("home", "Home", Icons.Outlined.Home),
        Triple("chat", "Chat", Icons.Outlined.ChatBubbleOutline),
        Triple("jobs", "Jobs", Icons.Outlined.WorkOutline),
        Triple("activity", "Activity", Icons.Outlined.ListAlt),
        Triple("profile", "Profile", Icons.Outlined.Person),
    )

    fun goTab(r: String) {
        tabNav.navigate(r) {
            popUpTo(tabNav.graph.findStartDestination().id) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }

    fun openActivity(tab: Int) {
        tabNav.navigate("activity?tab=$tab") {
            popUpTo(tabNav.graph.findStartDestination().id) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }

    fun openJobs(tab: Int = 0) {
        tabNav.navigate("jobs?tab=$tab") {
            popUpTo(tabNav.graph.findStartDestination().id) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }

    LaunchedEffect(pendingDeepLink) {
        val link = pendingDeepLink ?: return@LaunchedEffect
        when (link) {
            "chat/agent" -> tabNav.navigate("chat/agent")
            "chat/institute" -> tabNav.navigate("chat/institute")
            "campus" -> tabNav.navigate("campus")
        }
        onDeepLinkConsumed()
    }

    val hideBar = route.startsWith("chat/") ||
        route == "jobDetail" ||
        route == "settings" ||
        route == "campus" ||
        route.startsWith("mock") ||
        route.startsWith("live") ||
        route.startsWith("resumes") ||
        route == "skills" ||
        route == "privacy" ||
        route == "careerPrefs"

    val selectedTab = when {
        route == "home" || route == "campus" || route.startsWith("mock") || route.startsWith("live") -> "home"
        route.startsWith("chat") -> "chat"
        route.startsWith("jobs") || route == "jobDetail" -> "jobs"
        route.startsWith("activity") -> "activity"
        route == "profile" || route == "settings" || route.startsWith("resumes") ||
            route == "skills" || route == "privacy" || route == "careerPrefs" -> "profile"
        else -> null
    }

    Scaffold(
        containerColor = Canvas,
        bottomBar = {
            if (!hideBar) {
                NavigationBar(
                    containerColor = CardWhite,
                    tonalElevation = 3.dp,
                ) {
                    tabs.forEach { (r, label, icon) ->
                        val selected = selectedTab == r
                        NavigationBarItem(
                            selected = selected,
                            onClick = {
                                when (r) {
                                    "activity" -> openActivity(0)
                                    "jobs" -> openJobs(0)
                                    else -> goTab(r)
                                }
                            },
                            icon = { Icon(icon, contentDescription = label) },
                            label = {
                                Text(
                                    label,
                                    style = MaterialTheme.typography.labelMedium,
                                    fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                                )
                            },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = Indigo,
                                selectedTextColor = Indigo,
                                indicatorColor = Indigo.copy(alpha = 0.12f),
                                unselectedIconColor = Color(0xFF94A3B8),
                                unselectedTextColor = Color(0xFF94A3B8),
                            ),
                        )
                    }
                }
            }
        },
    ) { padding ->
        NavHost(navController = tabNav, startDestination = "home", modifier = Modifier.padding(padding)) {
            composable("home") {
                HomeScreen(
                    user = user,
                    onOpenChat = { goTab("chat") },
                    onOpenDiscover = { openJobs(0) },
                    onOpenActivity = { openActivity(it) },
                    onOpenMockInterviews = { tabNav.navigate("mockList") },
                    onOpenLiveInterviews = { tabNav.navigate("liveList") },
                    onOpenCampus = { tabNav.navigate("campus") },
                    onRefreshUser = {
                        runCatching {
                            ApiFactory.api.me().data?.user?.let(onUserUpdated)
                        }
                    },
                )
            }
            composable("campus") {
                CampusHubScreen(user = user, onBack = { tabNav.popBackStack() })
            }
            composable("chat") {
                ChatHubScreen(
                    instituteManaged = user?.instituteManaged == true || user?.instituteChatAvailable == true,
                    instituteName = user?.instituteName,
                    onOpenAgent = { tabNav.navigate("chat/agent") },
                    onOpenInstitute = { tabNav.navigate("chat/institute") },
                )
            }
            composable("chat/agent") { ChatThreadScreen(channel = "agent", onBack = { tabNav.popBackStack() }) }
            composable("chat/institute") { ChatThreadScreen(channel = "institute", onBack = { tabNav.popBackStack() }) }
            composable(
                route = "jobs?tab={tab}",
                arguments = listOf(navArgument("tab") {
                    type = NavType.IntType
                    defaultValue = 0
                }),
            ) { entry ->
                DiscoverScreen(
                    initialTab = entry.arguments?.getInt("tab") ?: 0,
                    onOpenJob = {
                        selectedJob = it
                        tabNav.navigate("jobDetail")
                    },
                    onAskAgent = { tabNav.navigate("chat/agent") },
                )
            }
            composable("jobDetail") {
                val job = selectedJob
                LaunchedEffect(job) {
                    if (job == null) tabNav.popBackStack()
                }
                if (job != null) {
                    JobDetailScreen(
                        job = job,
                        onBack = { tabNav.popBackStack() },
                        onAskAgent = { tabNav.navigate("chat/agent") },
                    )
                }
            }
            composable(
                route = "activity?tab={tab}",
                arguments = listOf(navArgument("tab") {
                    type = NavType.IntType
                    defaultValue = 0
                }),
            ) { entry ->
                ActivityScreen(
                    initialTab = entry.arguments?.getInt("tab") ?: 0,
                    onOpenJobs = { openJobs(0) },
                )
            }
            composable("profile") {
                ProfileScreen(
                    user = user,
                    onOpenSettings = { tabNav.navigate("settings") },
                    onOpenResumes = { tabNav.navigate("resumes") },
                    onOpenSkills = { tabNav.navigate("skills") },
                    onOpenCareerPreferences = { tabNav.navigate("careerPrefs") },
                    onOpenCampus = { tabNav.navigate("campus") },
                    onOpenMockInterviews = { tabNav.navigate("mockList") },
                )
            }
            composable("settings") {
                SettingsScreen(
                    user = user,
                    onUserUpdated = onUserUpdated,
                    onLogout = onLogout,
                    onBack = { tabNav.popBackStack() },
                    onOpenPrivacy = { tabNav.navigate("privacy") },
                    onOpenCareerPreferences = { tabNav.navigate("careerPrefs") },
                    onOpenHelpChat = { tabNav.navigate("chat/agent") },
                )
            }
            composable("privacy") {
                PrivacyDataScreen(
                    email = user?.email,
                    instituteManaged = user?.instituteManaged == true || user?.instituteChatAvailable == true,
                    onBack = { tabNav.popBackStack() },
                    onResetPassword = {
                        val email = user?.email ?: return@PrivacyDataScreen
                        scope.launch {
                            runCatching { ApiFactory.api.forgotPassword(EmailBody(email)) }
                        }
                    },
                    onLogoutAll = {
                        scope.launch {
                            runCatching { ApiFactory.api.logoutAll() }
                            session.clear()
                            onLogout()
                        }
                    },
                )
            }
            composable("careerPrefs") {
                CareerPreferencesScreen(onBack = { tabNav.popBackStack() })
            }
            composable("resumes") {
                ResumesScreen(
                    onBack = { tabNav.popBackStack() },
                    onOpen = {
                        selectedResume = it
                        tabNav.navigate("resumes/detail")
                    },
                )
            }
            composable("resumes/detail") {
                val resume = selectedResume
                LaunchedEffect(resume) {
                    if (resume == null) tabNav.popBackStack()
                }
                if (resume != null) {
                    ResumeDetailScreen(resume = resume, onBack = { tabNav.popBackStack() })
                }
            }
            composable("skills") { SkillsScreen(onBack = { tabNav.popBackStack() }) }
            composable("mockList") {
                MockInterviewListScreen(
                    onBack = { tabNav.popBackStack() },
                    onOpen = { tabNav.navigate("mockReport/$it") },
                )
            }
            composable(
                route = "mockReport/{id}",
                arguments = listOf(navArgument("id") { type = NavType.StringType }),
            ) { entry ->
                MockInterviewReportScreen(
                    sessionId = entry.arguments?.getString("id").orEmpty(),
                    onBack = { tabNav.popBackStack() },
                )
            }
            composable("liveList") {
                LiveInterviewListScreen(
                    onBack = { tabNav.popBackStack() },
                    onOpen = { tabNav.navigate("liveReport/$it") },
                )
            }
            composable(
                route = "liveReport/{id}",
                arguments = listOf(navArgument("id") { type = NavType.StringType }),
            ) { entry ->
                LiveInterviewReportScreen(
                    sessionId = entry.arguments?.getString("id").orEmpty(),
                    onBack = { tabNav.popBackStack() },
                )
            }
        }
    }
}
