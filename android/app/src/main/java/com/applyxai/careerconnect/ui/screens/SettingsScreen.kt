package com.applyxai.careerconnect.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.applyxai.careerconnect.CareerConnectApp
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.AvailabilityBody
import com.applyxai.careerconnect.data.api.RefreshBody
import com.applyxai.careerconnect.data.api.UserDto
import com.applyxai.careerconnect.ui.components.GhostButton
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SettingsRow
import com.applyxai.careerconnect.ui.components.SoftCard
import com.applyxai.careerconnect.ui.theme.Danger
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.SoftInk
import kotlinx.coroutines.launch

@Composable
fun SettingsScreen(
    user: UserDto?,
    onUserUpdated: (UserDto) -> Unit,
    onLogout: () -> Unit,
    onBack: (() -> Unit)? = null,
    onOpenPrivacy: () -> Unit = {},
    onOpenCareerPreferences: () -> Unit = {},
    onOpenHelpChat: () -> Unit = {},
) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val session = (context.applicationContext as CareerConnectApp).session
    var away by remember(user?.awayMode) { mutableStateOf(user?.awayMode == true) }
    var message by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }

    ScreenCanvas {
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Settings", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
                    Text("Account & availability", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
                }
                if (onBack != null) GhostButton("Back", onBack)
            }

            SoftCard {
                Text("Account", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(8.dp))
                Text(user?.email.orEmpty(), style = MaterialTheme.typography.bodyLarge)
                Text("Member since ${user?.createdAt.orEmpty()}", style = MaterialTheme.typography.bodySmall, color = SoftInk)
                if (user?.instituteManaged == true) {
                    Spacer(Modifier.height(8.dp))
                    Text("Campus-managed · billing hidden", style = MaterialTheme.typography.bodySmall, color = Indigo)
                }
            }

            SoftCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Away mode", style = MaterialTheme.typography.titleMedium)
                        Text(
                            "Pauses every automatic run until you return. Chat still works.",
                            style = MaterialTheme.typography.bodySmall,
                            color = SoftInk,
                        )
                    }
                    Switch(
                        checked = away,
                        onCheckedChange = { next ->
                            scope.launch {
                                try {
                                    val resp = ApiFactory.api.setAvailability(AvailabilityBody(next))
                                    if (resp.success) {
                                        away = resp.data?.away == true
                                        ApiFactory.api.me().data?.user?.let(onUserUpdated)
                                        message = if (away) "Runs paused" else "Runs can resume"
                                    } else error = resp.error?.message
                                } catch (e: Exception) {
                                    error = e.message
                                }
                            }
                        },
                        colors = SwitchDefaults.colors(checkedTrackColor = Indigo),
                    )
                }
            }

            SettingsRow(
                title = "Privacy & data",
                subtitle = "Password, sessions, your data",
                onClick = onOpenPrivacy,
            )
            SettingsRow(
                title = "Career preferences",
                subtitle = "Roles and locations",
                onClick = onOpenCareerPreferences,
            )
            SettingsRow(
                title = "Help & support",
                subtitle = "Chat with your Internal agent",
                onClick = onOpenHelpChat,
            )
            SoftCard {
                Text("About", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(6.dp))
                Text("Career Connect", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("powered by ApplyXAI", style = MaterialTheme.typography.bodyMedium, color = SoftInk)
            }

            Button(
                onClick = {
                    scope.launch {
                        val refresh = session.refreshToken().orEmpty()
                        runCatching { ApiFactory.api.logout(RefreshBody(refresh)) }
                        session.clear()
                        onLogout()
                    }
                },
                colors = ButtonDefaults.buttonColors(
                    containerColor = Danger.copy(alpha = 0.12f),
                    contentColor = Danger,
                ),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth().height(52.dp),
            ) {
                Text("Sign Out", fontWeight = FontWeight.SemiBold)
            }

            message?.let { Text(it, color = Indigo) }
            error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            Spacer(Modifier.height(24.dp))
        }
    }
}
