package com.applyxai.careerconnect.ui.screens

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.AttachFile
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.SupportAgent
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.applyxai.careerconnect.data.api.ApiFactory
import com.applyxai.careerconnect.data.api.ChatMessageDto
import com.applyxai.careerconnect.data.api.MessageBody
import com.applyxai.careerconnect.ui.components.NavTile
import com.applyxai.careerconnect.ui.components.PillTabs
import com.applyxai.careerconnect.ui.components.PrimaryButton
import com.applyxai.careerconnect.ui.components.ScreenCanvas
import com.applyxai.careerconnect.ui.components.SoftCard
import com.applyxai.careerconnect.ui.senderLabel
import com.applyxai.careerconnect.ui.theme.CardWhite
import com.applyxai.careerconnect.ui.theme.Indigo
import com.applyxai.careerconnect.ui.theme.Ink
import com.applyxai.careerconnect.ui.theme.MatchGreen
import com.applyxai.careerconnect.ui.theme.SoftInk
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody

private val ChatBg = Color(0xFFE7EDF7)
private val BubbleOut = Color(0xFFDCF8C6)
private val BubbleIn = Color.White
private val ComposerBg = Color(0xFFF0F2F5)

@Composable
fun ChatHubScreen(
    instituteManaged: Boolean,
    instituteName: String?,
    onOpenAgent: () -> Unit,
    onOpenInstitute: () -> Unit,
) {
    var tab by remember { mutableIntStateOf(0) }
    val tabs = buildList {
        add("Internal")
        add("Team")
        if (instituteManaged) add("Institute")
    }
    val selected = tabs.getOrNull(tab) ?: "Internal"

    ScreenCanvas {
        Text("Chat", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold, color = Ink)
        Text(
            "Message people who move your career forward",
            style = MaterialTheme.typography.bodyMedium,
            color = SoftInk,
        )
        Spacer(Modifier.height(14.dp))
        PillTabs(
            tabs = tabs,
            selected = tab,
            onSelect = { tab = it },
        )
        Spacer(Modifier.height(16.dp))
        when (selected) {
            "Internal" -> {
                NavTile(
                    title = "Internal agent",
                    subtitle = "Your assigned career agent · tap to open",
                    accent = Indigo,
                    icon = Icons.Outlined.SupportAgent,
                    onClick = onOpenAgent,
                )
                Spacer(Modifier.height(12.dp))
                PrimaryButton("Open Internal chat", onClick = onOpenAgent)
            }
            "Team" -> {
                SoftCard(onClick = onOpenAgent) {
                    Text("Team support", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = Ink)
                    Text(
                        "Platform Team replies in the same Internal agent thread.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = SoftInk,
                    )
                }
                Spacer(Modifier.height(12.dp))
                PrimaryButton("Open Team chat", onClick = onOpenAgent)
            }
            "Institute" -> {
                NavTile(
                    title = "Institute",
                    subtitle = instituteName ?: "Your training institute · tap to open",
                    accent = Indigo,
                    icon = Icons.Outlined.Groups,
                    onClick = onOpenInstitute,
                )
                Spacer(Modifier.height(12.dp))
                PrimaryButton("Open Institute chat", onClick = onOpenInstitute)
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChatThreadScreen(channel: String, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    var messages by remember { mutableStateOf<List<ChatMessageDto>>(emptyList()) }
    var draft by remember { mutableStateOf("") }
    var asSecret by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var agents by remember { mutableStateOf("") }
    var sending by remember { mutableStateOf(false) }
    val listState = rememberLazyListState()

    suspend fun reload() {
        val payload = if (channel == "institute") ApiFactory.api.instituteThread() else ApiFactory.api.supportThread()
        messages = payload.data?.messages.orEmpty()
        agents = payload.data?.agents.orEmpty().joinToString { it.name }
    }

    LaunchedEffect(channel) {
        while (true) {
            runCatching { reload() }.onFailure { error = it.message }
            delay(3500)
        }
    }
    LaunchedEffect(messages.size) {
        if (messages.isNotEmpty()) {
            listState.animateScrollToItem(messages.lastIndex)
        }
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri: Uri? ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            try {
                val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() } ?: return@launch
                val name = uri.lastPathSegment ?: "file"
                val mime = context.contentResolver.getType(uri) ?: "application/octet-stream"
                val part = MultipartBody.Part.createFormData(
                    "file", name, bytes.toRequestBody(mime.toMediaTypeOrNull()),
                )
                val caption = "".toRequestBody("text/plain".toMediaTypeOrNull())
                if (channel == "institute") ApiFactory.api.uploadInstitute(part, caption)
                else ApiFactory.api.uploadSupport(part, caption)
                reload()
            } catch (e: Exception) {
                error = e.message
            }
        }
    }

    fun send() {
        val text = draft.trim()
        if (text.isBlank() || sending) return
        draft = ""
        sending = true
        scope.launch {
            try {
                val body = MessageBody(text, secret = asSecret)
                if (channel == "institute") ApiFactory.api.sendInstitute(body)
                else ApiFactory.api.sendSupport(body)
                asSecret = false
                reload()
            } catch (e: Exception) {
                error = e.message
                draft = text
            } finally {
                sending = false
            }
        }
    }

    Scaffold(
        containerColor = ChatBg,
        modifier = Modifier.imePadding(),
        topBar = {
            TopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(
                            Modifier
                                .size(40.dp)
                                .clip(CircleShape)
                                .background(Indigo),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(
                                if (channel == "institute") Icons.Outlined.Groups else Icons.Outlined.SupportAgent,
                                contentDescription = null,
                                tint = Color.White,
                                modifier = Modifier.size(22.dp),
                            )
                        }
                        Spacer(Modifier.width(10.dp))
                        Column {
                            Text(
                                if (channel == "institute") "Institute" else "Internal agent",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 17.sp,
                            )
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Box(Modifier.size(8.dp).clip(CircleShape).background(MatchGreen))
                                Spacer(Modifier.width(5.dp))
                                Text(
                                    if (channel == "institute") "Campus chat" else agents.ifBlank { "online" },
                                    style = MaterialTheme.typography.bodySmall,
                                    color = SoftInk,
                                    fontSize = 12.sp,
                                )
                            }
                        }
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = CardWhite),
            )
        },
        bottomBar = {
            Column(
                Modifier
                    .background(ComposerBg)
                    .navigationBarsPadding()
                    .padding(horizontal = 8.dp, vertical = 8.dp),
            ) {
                error?.let {
                    Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                    Spacer(Modifier.height(4.dp))
                }
                if (asSecret) {
                    Text(
                        "Secret mode · hides after 5 min",
                        style = MaterialTheme.typography.bodySmall,
                        color = Indigo,
                        modifier = Modifier.padding(start = 8.dp, bottom = 4.dp),
                    )
                }
                Row(verticalAlignment = Alignment.Bottom) {
                    IconButton(onClick = { picker.launch("*/*") }) {
                        Icon(Icons.Outlined.AttachFile, contentDescription = "Attach", tint = SoftInk)
                    }
                    IconButton(onClick = { asSecret = !asSecret }) {
                        Icon(
                            Icons.Outlined.Lock,
                            contentDescription = "Secret",
                            tint = if (asSecret) Indigo else SoftInk,
                        )
                    }
                    Surface(
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(24.dp),
                        color = CardWhite,
                    ) {
                        BasicTextField(
                            value = draft,
                            onValueChange = { draft = it },
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(min = 44.dp, max = 120.dp)
                                .padding(horizontal = 14.dp, vertical = 12.dp),
                            textStyle = MaterialTheme.typography.bodyLarge.copy(color = Color(0xFF111827)),
                            cursorBrush = SolidColor(Indigo),
                            decorationBox = { inner ->
                                Box {
                                    if (draft.isEmpty()) {
                                        Text("Message", color = SoftInk)
                                    }
                                    inner()
                                }
                            },
                        )
                    }
                    Spacer(Modifier.width(6.dp))
                    Surface(
                        onClick = { send() },
                        shape = CircleShape,
                        color = if (draft.isNotBlank() && !sending) Indigo else SoftInk.copy(alpha = 0.35f),
                        modifier = Modifier.size(48.dp),
                    ) {
                        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                            Icon(Icons.AutoMirrored.Outlined.Send, contentDescription = "Send", tint = Color.White)
                        }
                    }
                }
            }
        },
    ) { padding ->
        LazyColumn(
            state = listState,
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            items(messages, key = { it.id }) { WaBubble(it) }
        }
    }
}

@Composable
private fun WaBubble(message: ChatMessageDto) {
    val mine = message.sender == "user"
    val until = (message.meta?.get("reveal_until") as? JsonPrimitive)?.contentOrNull
    val wiped = message.body == "*********"
    val bg = when {
        mine -> BubbleOut
        message.sender == "system" || message.sender == "admin" -> Color(0xFFFFF4CC)
        message.sender == "institute" -> Color(0xFFE8EEFF)
        else -> BubbleIn
    }
    val shape = if (mine) {
        RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp, bottomStart = 16.dp, bottomEnd = 4.dp)
    } else {
        RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp, bottomStart = 4.dp, bottomEnd = 16.dp)
    }
    Box(
        Modifier.fillMaxWidth(),
        contentAlignment = if (mine) Alignment.CenterEnd else Alignment.CenterStart,
    ) {
        Column(
            Modifier
                .widthIn(max = 300.dp)
                .clip(shape)
                .background(bg)
                .padding(horizontal = 10.dp, vertical = 7.dp),
        ) {
            if (!mine) {
                Text(
                    senderLabel(message, false),
                    style = MaterialTheme.typography.labelLarge,
                    color = Indigo,
                    fontSize = 12.sp,
                )
                Spacer(Modifier.height(2.dp))
            }
            Text(
                message.body,
                style = MaterialTheme.typography.bodyLarge,
                color = Color(0xFF111827),
                fontSize = 15.sp,
            )
            if (message.kind == "secret" && !wiped && until != null) {
                Text("Visible until $until", style = MaterialTheme.typography.bodySmall, color = SoftInk, fontSize = 11.sp)
            }
            if (message.kind == "attachment") {
                Spacer(Modifier.height(4.dp))
                Text("📎 Attachment", style = MaterialTheme.typography.labelLarge, color = Indigo, fontSize = 12.sp)
            }
            val time = message.createdAt?.takeLast(8)?.take(5).orEmpty()
            if (time.isNotBlank()) {
                Text(
                    time,
                    modifier = Modifier.align(Alignment.End),
                    style = MaterialTheme.typography.bodySmall,
                    color = SoftInk,
                    fontSize = 10.sp,
                )
            }
        }
    }
}
