package com.applyxai.careerconnect.data.api

import com.applyxai.careerconnect.BuildConfig
import com.applyxai.careerconnect.data.SessionRepository
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import java.util.concurrent.TimeUnit

object ApiFactory {
    private lateinit var session: SessionRepository
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    fun init(sessionRepository: SessionRepository) {
        session = sessionRepository
    }

    private val authInterceptor = Interceptor { chain ->
        val token = runBlocking { session.accessToken() }
        val req = chain.request().newBuilder()
            .header("Accept", "application/json")
            .header("X-Client", "career-connect")
        if (!token.isNullOrBlank()) {
            req.header("Authorization", "Bearer $token")
        }
        chain.proceed(req.build())
    }

    private val client: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .addInterceptor(authInterceptor)
            .addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC })
            .build()
    }

    val api: CareerApi by lazy {
        Retrofit.Builder()
            .baseUrl(BuildConfig.API_BASE_URL)
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(CareerApi::class.java)
    }

    suspend fun refreshSession(): Boolean {
        val refresh = session.refreshToken() ?: return false
        return try {
            val resp = api.refresh(RefreshBody(refresh))
            val data = resp.data
            if (resp.success && data?.accessToken != null && data.refreshToken != null) {
                session.saveTokens(data.accessToken, data.refreshToken)
                true
            } else false
        } catch (_: Exception) {
            false
        }
    }
}
