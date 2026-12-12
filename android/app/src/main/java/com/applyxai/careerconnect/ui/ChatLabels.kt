package com.applyxai.careerconnect.ui

import com.applyxai.careerconnect.data.api.ChatMessageDto
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull

fun senderLabel(message: ChatMessageDto, mine: Boolean): String {
    if (mine || message.sender == "user") return "You"
    return when (message.sender) {
        "agent" -> {
            val name = message.meta?.get("staff_name").let {
                (it as? JsonPrimitive)?.contentOrNull
            }
            if (!name.isNullOrBlank()) "Internal agent · $name" else "Internal agent"
        }
        "institute" -> {
            val name = message.meta?.get("staff_name").let {
                (it as? JsonPrimitive)?.contentOrNull
            }
            if (!name.isNullOrBlank()) "Institute · $name" else "Institute"
        }
        "system", "admin" -> "Team"
        else -> "Team"
    }
}
