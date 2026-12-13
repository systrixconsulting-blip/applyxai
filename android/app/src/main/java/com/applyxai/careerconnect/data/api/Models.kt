package com.applyxai.careerconnect.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable
data class ApiEnvelope<T>(
    val success: Boolean = false,
    val data: T? = null,
    val error: ApiErrorBody? = null,
)

@Serializable
data class ApiErrorBody(val code: String? = null, val message: String? = null)

@Serializable
data class LoginBody(val email: String, val password: String)

@Serializable
data class RefreshBody(@SerialName("refresh_token") val refreshToken: String)

@Serializable
data class SessionData(
    val user: UserDto,
    @SerialName("access_token") val accessToken: String? = null,
    @SerialName("refresh_token") val refreshToken: String? = null,
)

@Serializable
data class UserWrapper(val user: UserDto)

@Serializable
data class UserDto(
    val id: String,
    val email: String,
    @SerialName("first_name") val firstName: String = "",
    @SerialName("last_name") val lastName: String = "",
    @SerialName("institute_managed") val instituteManaged: Boolean = false,
    @SerialName("institute_chat_available") val instituteChatAvailable: Boolean = false,
    @SerialName("institute_name") val instituteName: String? = null,
    @SerialName("institute_tier") val instituteTier: String? = null,
    @SerialName("institute_plan_code") val institutePlanCode: String? = null,
    @SerialName("institute_modules") val instituteModules: Map<String, Boolean> = emptyMap(),
    @SerialName("away_mode") val awayMode: Boolean = false,
    @SerialName("created_at") val createdAt: String? = null,
    @SerialName("last_login_at") val lastLoginAt: String? = null,
)

@Serializable
data class AvailabilityBody(val away: Boolean)

@Serializable
data class AvailabilityDto(val away: Boolean = false)

@Serializable
data class MessageBody(val body: String, val secret: Boolean = false)

@Serializable
data class EmailBody(val email: String)

@Serializable
data class ResetPasswordBody(val token: String, @SerialName("new_password") val newPassword: String)

@Serializable
data class SupportThreadPayload(
    val thread: ThreadDto? = null,
    val messages: List<ChatMessageDto> = emptyList(),
    val agents: List<AgentNameDto> = emptyList(),
    val institute: InstituteBriefDto? = null,
)

@Serializable
data class ThreadDto(
    val id: String? = null,
    @SerialName("last_message_at") val lastMessageAt: String? = null,
    @SerialName("institute_name") val instituteName: String? = null,
)

@Serializable
data class AgentNameDto(val name: String = "")

@Serializable
data class InstituteBriefDto(val id: String? = null, val name: String? = null)

@Serializable
data class ChatMessageDto(
    val id: String,
    val sender: String,
    val kind: String = "text",
    val body: String = "",
    val meta: Map<String, JsonElement>? = null,
    @SerialName("created_at") val createdAt: String? = null,
)

@Serializable
data class SendMessageResult(val message: ChatMessageDto? = null)

@Serializable
data class MessageOnly(val message: String? = null)

@Serializable
data class DashboardDto(
    @SerialName("total_applied") val totalApplied: Int = 0,
    @SerialName("applied_today") val appliedToday: Int = 0,
    @SerialName("applications_by_status") val applicationsByStatus: Map<String, Int>? = null,
    @SerialName("success_rate") val successRate: Double? = null,
)

@Serializable
data class ApplicationsPage(
    val items: List<ApplicationDto> = emptyList(),
    val total: Int = 0,
)

@Serializable
data class ApplicationDto(
    val id: String,
    @SerialName("job_title") val jobTitle: String? = null,
    val company: String? = null,
    val status: String? = null,
)

@Serializable
data class JobsPage(val items: List<JobDto> = emptyList())

@Serializable
data class JobDto(
    val id: String,
    val title: String? = null,
    val company: String? = null,
    val location: String? = null,
    val city: String? = null,
    val description: String? = null,
    @SerialName("work_setting") val workSetting: String? = null,
    @SerialName("employment_type") val employmentType: String? = null,
    @SerialName("salary_min") val salaryMin: Int? = null,
    @SerialName("salary_max") val salaryMax: Int? = null,
    @SerialName("salary_currency") val salaryCurrency: String? = null,
    @SerialName("required_skills") val requiredSkills: List<String> = emptyList(),
    @SerialName("match_score") val matchScore: Double? = null,
)

@Serializable
data class PipelineInterviews(val items: List<InterviewDto> = emptyList())

@Serializable
data class InterviewDto(
    val id: String,
    @SerialName("job_title") val jobTitle: String? = null,
    val company: String? = null,
    @SerialName("scheduled_at") val scheduledAt: String? = null,
)

@Serializable
data class PipelineOffers(val items: List<OfferDto> = emptyList())

@Serializable
data class OfferDto(
    val id: String,
    @SerialName("job_title") val jobTitle: String? = null,
    val company: String? = null,
    val status: String? = null,
)

@Serializable
data class ProfileDto(
    val headline: String? = null,
    @SerialName("current_title") val currentTitle: String? = null,
    @SerialName("current_company") val currentCompany: String? = null,
    val location: String? = null,
    val city: String? = null,
    val skills: List<String> = emptyList(),
    @SerialName("preferred_roles") val preferredRoles: List<String> = emptyList(),
    @SerialName("preferred_locations") val preferredLocations: List<String> = emptyList(),
    val completion: ProfileCompletionDto? = null,
)

@Serializable
data class ProfileCompletionDto(val percent: Int = 0)

@Serializable
data class SkillsSectionBody(val data: List<SkillItemDto>)

@Serializable
data class SkillItemDto(val name: String)

@Serializable
data class CareerSectionBody(val data: CareerSectionDto)

@Serializable
data class CareerSectionDto(
    @SerialName("preferred_roles") val preferredRoles: List<String> = emptyList(),
    @SerialName("preferred_locations") val preferredLocations: List<String> = emptyList(),
)

@Serializable
data class ResumesPayload(
    val resumes: List<ResumeDto> = emptyList(),
    @SerialName("built_count") val builtCount: Int = 0,
)

@Serializable
data class ResumeDto(
    val id: String,
    val name: String = "",
    val filename: String = "",
    @SerialName("file_type") val fileType: String = "",
    @SerialName("file_size") val fileSize: Int = 0,
    @SerialName("is_default") val isDefault: Boolean = false,
    @SerialName("created_at") val createdAt: String? = null,
    @SerialName("master_skills") val masterSkills: List<String>? = null,
    @SerialName("ai_metadata") val aiMetadata: Map<String, JsonElement>? = null,
)

@Serializable
data class MockSessionsPage(
    val items: List<MockInterviewSummaryDto> = emptyList(),
    val total: Int = 0,
)

@Serializable
data class MockInterviewSummaryDto(
    val id: String,
    val status: String = "",
    @SerialName("turn_count") val turnCount: Int = 0,
    @SerialName("overall_score") val overallScore: Int? = null,
    @SerialName("created_at") val createdAt: String? = null,
    @SerialName("context_snapshot") val contextSnapshot: Map<String, JsonElement>? = null,
    val feedback: Map<String, JsonElement>? = null,
)

@Serializable
data class MockInterviewDetailDto(
    val id: String,
    val status: String = "",
    @SerialName("turn_count") val turnCount: Int = 0,
    @SerialName("overall_score") val overallScore: Int? = null,
    @SerialName("created_at") val createdAt: String? = null,
    @SerialName("context_snapshot") val contextSnapshot: Map<String, JsonElement>? = null,
    val feedback: Map<String, JsonElement>? = null,
    val messages: List<MockInterviewMessageDto> = emptyList(),
)

@Serializable
data class MockInterviewMessageDto(
    val id: String,
    val role: String = "",
    val content: String = "",
    @SerialName("created_at") val createdAt: String? = null,
)

@Serializable
data class LiveSessionsPayload(val sessions: List<LiveInterviewDto> = emptyList())

@Serializable
data class LiveInterviewDto(
    val id: String,
    val status: String = "",
    @SerialName("job_title") val jobTitle: String = "",
    val company: String = "",
    @SerialName("overall_score") val overallScore: Int? = null,
    @SerialName("started_at") val startedAt: String? = null,
    @SerialName("ended_at") val endedAt: String? = null,
    val feedback: Map<String, JsonElement>? = null,
    val transcript: List<LiveInterviewTurnDto> = emptyList(),
)

@Serializable
data class LiveInterviewTurnDto(
    val role: String = "",
    val text: String = "",
    val content: String = "",
)

@Serializable
data class NotificationsPage(val items: List<NotificationDto> = emptyList())

@Serializable
data class NotificationDto(
    val id: String,
    val title: String? = null,
    val body: String? = null,
    val unread: Boolean = false,
)

@Serializable
data class DeviceBody(
    @SerialName("fcm_token") val fcmToken: String,
    val platform: String = "android",
)

@Serializable
data class CampusItemsPage(
    val items: List<CampusItemDto> = emptyList(),
)

@Serializable
data class CampusItemDto(
    val id: String? = null,
    val title: String? = null,
    val label: String? = null,
    val status: String? = null,
    @SerialName("course_title") val courseTitle: String? = null,
    @SerialName("public_code") val publicCode: String? = null,
    @SerialName("join_url") val joinUrl: String? = null,
    @SerialName("amount_cents") val amountCents: Int? = null,
    val currency: String? = null,
    @SerialName("student_name") val studentName: String? = null,
    val instructions: String? = null,
)
