package com.example.vaxitrack.data

import android.content.Context
import com.example.vaxitrack.BuildConfig
import com.example.vaxitrack.data.api.ApiService
import com.example.vaxitrack.data.api.AuthInterceptor
import com.example.vaxitrack.data.local.TokenStore
import com.example.vaxitrack.data.repository.AuthRepository
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import com.example.vaxitrack.data.repository.ChildrenRepository
import java.util.concurrent.TimeUnit
import com.example.vaxitrack.data.repository.ScheduleRepository
import com.example.vaxitrack.reminders.ReminderScheduler
import com.example.vaxitrack.data.repository.AccessRepository

class AppContainer(context: Context) {
    private val tokenStore = TokenStore(context)

    private val okHttp = OkHttpClient.Builder()
        .connectTimeout(90, TimeUnit.SECONDS)
        .readTimeout(90, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .addInterceptor(AuthInterceptor(tokenStore))
        .addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC })
        .build()

    private val api: ApiService = Retrofit.Builder()
        .baseUrl(BuildConfig.API_BASE_URL)
        .client(okHttp)
        .addConverterFactory(GsonConverterFactory.create())
        .build()
        .create(ApiService::class.java)

    val authRepository = AuthRepository(api, tokenStore)
    val childrenRepository = ChildrenRepository(api)

    val scheduleRepository = ScheduleRepository(api)

    val reminderScheduler = ReminderScheduler(context.applicationContext)

    val accessRepository = AccessRepository(api)
}