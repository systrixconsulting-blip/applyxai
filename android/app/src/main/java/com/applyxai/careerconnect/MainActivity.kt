package com.applyxai.careerconnect

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.applyxai.careerconnect.ui.CareerConnectAppRoot
import com.applyxai.careerconnect.ui.theme.CareerConnectTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        runCatching { enableEdgeToEdge() }
        val resetToken = intent?.data?.takeIf { it.scheme == "careerconnect" && it.host == "reset" }
            ?.getQueryParameter("token")
        setContent {
            CareerConnectTheme {
                CareerConnectAppRoot(initialResetToken = resetToken)
            }
        }
    }
}
