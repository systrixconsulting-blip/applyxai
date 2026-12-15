package com.applyxai.careerconnect.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.School
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.applyxai.careerconnect.CareerConnectApp
import com.applyxai.careerconnect.data.SessionRepository
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.EmailBody
import com.applyxai.careerconnect.data.api.LoginBody
import com.applyxai.careerconnect.data.api.ResetPasswordBody
import com.applyxai.careerconnect.data.api.UserDto
import com.applyxai.careerconnect.ui.components.BrandMark
import com.applyxai.careerconnect.ui.components.EmailIcon
import com.applyxai.careerconnect.ui.components.GhostButton
import com.applyxai.careerconnect.ui.components.GradientHeader
import com.applyxai.careerconnect.ui.components.LockIcon
import com.applyxai.careerconnect.ui.components.PrettyField
import com.applyxai.careerconnect.ui.components.PrimaryButton
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SoftCard
import com.applyxai.careerconnect.ui.theme.Canvas
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.Ink
import com.applyxai.careerconnect.ui.theme.SoftInk
import com.applyxai.careerconnect.ui.theme.SplashBrush
import kotlinx.coroutines.launch

@Composable
fun SplashScreen(
    session: SessionRepository,
    onAuthed: (UserDto) -> Unit,
    onGuest: () -> Unit,
) {
    LaunchedEffect(Unit) {
        val token = session.accessToken()
        if (token.isNullOrBlank()) {
            onGuest()
            return@LaunchedEffect
        }
        try {
            val me = ApiFactory.api.me()
            val user = me.data?.user
            if (me.success && user != null) onAuthed(user)
            else if (ApiFactory.refreshSession()) {
                ApiFactory.api.me().data?.user?.let(onAuthed) ?: onGuest()
            } else {
                session.clear()
                onGuest()
            }
        } catch (_: Exception) {
            if (ApiFactory.refreshSession()) {
                ApiFactory.api.me().data?.user?.let(onAuthed) ?: onGuest()
            } else {
                session.clear()
                onGuest()
            }
        }
    }
    Box(
        Modifier
            .fillMaxSize()
            .background(SplashBrush),
        contentAlignment = Alignment.Center,
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Box(
                Modifier
                    .size(96.dp)
                    .clip(CircleShape)
                    .background(Color.White.copy(alpha = 0.16f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(Icons.Outlined.School, contentDescription = null, tint = Color.White, modifier = Modifier.size(48.dp))
            }
            Spacer(Modifier.height(20.dp))
            BrandMark(large = true, onDark = true)
            Spacer(Modifier.height(28.dp))
            CircularProgressIndicator(color = Color.White)
        }
    }
}

@Composable
fun LoginScreen(onLoggedIn: (UserDto) -> Unit, onForgot: () -> Unit) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val session = (context.applicationContext as CareerConnectApp).session
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var rememberMe by remember { mutableStateOf(true) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(
        Modifier
            .fillMaxSize()
            .background(Canvas)
            .verticalScroll(rememberScrollState()),
    ) {
        GradientHeader {
            BrandMark(large = true, onDark = true)
        }
        Surface(
            Modifier
                .fillMaxWidth()
                .offset(y = (-22).dp)
                .clip(RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp)),
            color = Canvas,
            shadowElevation = 0.dp,
        ) {
            Column(Modifier.padding(horizontal = 20.dp, vertical = 12.dp)) {
                SoftCard {
                    Text(
                        "Welcome back",
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold,
                        color = Ink,
                    )
                    Spacer(Modifier.height(6.dp))
                    Text(
                        "Sign in to chat with your Internal agent and track your journey.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = SoftInk,
                    )
                    Spacer(Modifier.height(18.dp))
                    PrettyField(email, { email = it }, "Email / Student ID", leadingIcon = EmailIcon)
                    Spacer(Modifier.height(12.dp))
                    PrettyField(
                        password, { password = it }, "Password",
                        leadingIcon = LockIcon,
                        visualTransformation = PasswordVisualTransformation(),
                    )
                    Spacer(Modifier.height(4.dp))
                    Row(
                        Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(
                                checked = rememberMe,
                                onCheckedChange = { rememberMe = it },
                                colors = CheckboxDefaults.colors(
                                    checkedColor = Indigo,
                                    uncheckedColor = SoftInk,
                                ),
                            )
                            Text("Remember me", style = MaterialTheme.typography.bodyMedium, color = Ink)
                        }
                        GhostButton("Forgot password?") { onForgot() }
                    }
                    error?.let {
                        Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                        Spacer(Modifier.height(8.dp))
                    }
                    Spacer(Modifier.height(4.dp))
                    PrimaryButton(
                        text = "Login",
                        enabled = email.isNotBlank() && password.isNotBlank(),
                        loading = loading,
                        onClick = {
                            loading = true
                            error = null
                            scope.launch {
                                try {
                                    val resp = ApiFactory.api.login(LoginBody(email.trim(), password))
                                    val data = resp.data
                                    if (resp.success && data?.accessToken != null && data.refreshToken != null) {
                                        session.saveTokens(data.accessToken, data.refreshToken)
                                        onLoggedIn(data.user)
                                    } else {
                                        error = resp.error?.message ?: "Login failed"
                                    }
                                } catch (e: Exception) {
                                    error = e.message ?: "Login failed"
                                } finally {
                                    loading = false
                                }
                            }
                        },
                    )
                }
                Spacer(Modifier.height(32.dp))
            }
        }
    }
}

@Composable
fun ForgotPasswordScreen(onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var email by remember { mutableStateOf("") }
    var message by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    Column(Modifier.fillMaxSize().background(Canvas)) {
        GradientHeader { BrandMark(onDark = true) }
        ScreenCanvas {
            SoftCard {
                Text("Reset password", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold, color = Ink)
                Text(
                    "We'll email a secure link to set a new password.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = SoftInk,
                )
                Spacer(Modifier.height(16.dp))
                PrettyField(email, { email = it }, "Email", leadingIcon = EmailIcon)
                message?.let {
                    Spacer(Modifier.height(8.dp))
                    Text(it, color = Indigo, style = MaterialTheme.typography.bodyMedium)
                }
                error?.let {
                    Spacer(Modifier.height(8.dp))
                    Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                }
                Spacer(Modifier.height(16.dp))
                PrimaryButton("Email me a reset link") {
                    scope.launch {
                        try {
                            val resp = ApiFactory.api.forgotPassword(EmailBody(email.trim()))
                            message = resp.data?.message ?: "Check your email for a reset link."
                            error = null
                        } catch (e: Exception) {
                            error = e.message
                        }
                    }
                }
                GhostButton("Back to sign in", onBack)
            }
        }
    }
}

@Composable
fun ResetPasswordScreen(token: String, onDone: () -> Unit) {
    val scope = rememberCoroutineScope()
    var password by remember { mutableStateOf("") }
    var error by remember { mutableStateOf<String?>(null) }
    ScreenCanvas {
        Spacer(Modifier.height(40.dp))
        SoftCard {
            Text("Choose a new password", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold, color = Ink)
            Spacer(Modifier.height(12.dp))
            PrettyField(
                password, { password = it }, "New password",
                leadingIcon = LockIcon,
                visualTransformation = PasswordVisualTransformation(),
            )
            error?.let {
                Spacer(Modifier.height(8.dp))
                Text(it, color = MaterialTheme.colorScheme.error)
            }
            Spacer(Modifier.height(16.dp))
            PrimaryButton("Update password") {
                scope.launch {
                    try {
                        val resp = ApiFactory.api.resetPassword(ResetPasswordBody(token, password))
                        if (resp.success) onDone() else error = resp.error?.message ?: "Failed"
                    } catch (e: Exception) {
                        error = e.message
                    }
                }
            }
        }
    }
}
