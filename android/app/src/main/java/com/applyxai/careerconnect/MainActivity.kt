package com.applyxai.careerconnect

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.applyxai.careerconnect.ui.CareerConnectAppRoot
import com.applyxai.careerconnect.ui.theme.CareerConnectTheme

class MainActivity : ComponentActivity() {
    private var resetToken by mutableStateOf<String?>(null)
    private var deepLink by mutableStateOf<String?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        runCatching { enableEdgeToEdge() }
        applyIntent(intent)
        setContent {
            CareerConnectTheme {
                CareerConnectAppRoot(
                    initialResetToken = resetToken,
                    initialDeepLink = deepLink,
                )
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        applyIntent(intent)
    }

    private fun applyIntent(intent: Intent?) {
        val data = intent?.data ?: return
        if (data.scheme != "careerconnect") return
        when (data.host) {
            "reset" -> resetToken = data.getQueryParameter("token")
            "chat" -> deepLink = chatDeepLink(data)
            "campus" -> deepLink = "campus"
        }
    }

    private fun chatDeepLink(data: Uri): String {
        val path = data.path?.trim('/')?.ifBlank { null }
        return when (path) {
            "institute" -> "chat/institute"
            else -> "chat/agent"
        }
    }
}
