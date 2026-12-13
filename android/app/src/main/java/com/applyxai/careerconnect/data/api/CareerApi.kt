package com.applyxai.careerconnect.data.api

import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.Path
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Query

interface CareerApi {
    @POST("auth/login")
    suspend fun login(@Body body: LoginBody): ApiEnvelope<SessionData>

    @POST("auth/refresh")
    suspend fun refresh(@Body body: RefreshBody): ApiEnvelope<SessionData>

    @POST("auth/logout")
    suspend fun logout(@Body body: RefreshBody): ApiEnvelope<MessageOnly>

    @POST("auth/logout-all")
    suspend fun logoutAll(): ApiEnvelope<MessageOnly>

    @GET("auth/me")
    suspend fun me(): ApiEnvelope<UserWrapper>

    @POST("auth/forgot-password")
    suspend fun forgotPassword(@Body body: EmailBody): ApiEnvelope<MessageOnly>

    @POST("auth/reset-password")
    suspend fun resetPassword(@Body body: ResetPasswordBody): ApiEnvelope<MessageOnly>

    @GET("me/availability")
    suspend fun availability(): ApiEnvelope<AvailabilityDto>

    @PATCH("me/availability")
    suspend fun setAvailability(@Body body: AvailabilityBody): ApiEnvelope<AvailabilityDto>

    @POST("me/devices")
    suspend fun registerDevice(@Body body: DeviceBody): ApiEnvelope<Map<String, String>>

    @GET("support/thread")
    suspend fun supportThread(): ApiEnvelope<SupportThreadPayload>

    @POST("support/messages")
    suspend fun sendSupport(@Body body: MessageBody): ApiEnvelope<SendMessageResult>

    @Multipart
    @POST("support/messages/upload")
    suspend fun uploadSupport(
        @Part file: MultipartBody.Part,
        @Part("caption") caption: RequestBody,
    ): ApiEnvelope<SendMessageResult>

    @GET("institute-chat/thread")
    suspend fun instituteThread(): ApiEnvelope<SupportThreadPayload>

    @POST("institute-chat/messages")
    suspend fun sendInstitute(@Body body: MessageBody): ApiEnvelope<SendMessageResult>

    @Multipart
    @POST("institute-chat/messages/upload")
    suspend fun uploadInstitute(
        @Part file: MultipartBody.Part,
        @Part("caption") caption: RequestBody,
    ): ApiEnvelope<SendMessageResult>

    @GET("dashboard/stats")
    suspend fun dashboard(): ApiEnvelope<DashboardDto>

    @GET("profile")
    suspend fun profile(): ApiEnvelope<ProfileDto>

    @GET("applications")
    suspend fun applications(@Query("page") page: Int = 1, @Query("page_size") pageSize: Int = 50): ApiEnvelope<ApplicationsPage>

    @GET("jobs")
    suspend fun jobs(@Query("page") page: Int = 1, @Query("page_size") pageSize: Int = 50): ApiEnvelope<JobsPage>

    @GET("pipeline/interviews")
    suspend fun interviews(): ApiEnvelope<PipelineInterviews>

    @GET("pipeline/offers")
    suspend fun offers(): ApiEnvelope<PipelineOffers>

    @GET("notifications")
    suspend fun notifications(@Query("page") page: Int = 1): ApiEnvelope<NotificationsPage>

    @GET("resumes")
    suspend fun resumes(): ApiEnvelope<ResumesPayload>

    @PATCH("profile/sections/skills")
    suspend fun updateSkills(@Body body: SkillsSectionBody): ApiEnvelope<ProfileDto>

    @PATCH("profile/sections/career")
    suspend fun updateCareer(@Body body: CareerSectionBody): ApiEnvelope<ProfileDto>

    @GET("mock-interviews/sessions")
    suspend fun mockInterviewSessions(
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 50,
    ): ApiEnvelope<MockSessionsPage>

    @GET("mock-interviews/sessions/{id}")
    suspend fun mockInterviewSession(@Path("id") id: String): ApiEnvelope<MockInterviewDetailDto>

    @GET("live-interviews")
    suspend fun liveInterviews(): ApiEnvelope<LiveSessionsPayload>

    @GET("live-interviews/{id}")
    suspend fun liveInterview(@Path("id") id: String): ApiEnvelope<LiveInterviewDto>

    @GET("me/campus/certificates")
    suspend fun campusCertificates(): ApiEnvelope<CampusItemsPage>

    @GET("me/campus/fees")
    suspend fun campusFees(): ApiEnvelope<CampusItemsPage>

    @GET("me/campus/live-classes")
    suspend fun campusLiveClasses(): ApiEnvelope<CampusItemsPage>

    @GET("me/campus/assessments")
    suspend fun campusAssessments(): ApiEnvelope<CampusItemsPage>
}
