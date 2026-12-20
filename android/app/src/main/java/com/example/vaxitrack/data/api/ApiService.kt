package com.example.vaxitrack.data.api

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path

interface ApiService {
    @POST("auth/register")
    suspend fun register(@Body body: RegisterRequest): UserResponse

    @POST("auth/login")
    suspend fun login(@Body body: LoginRequest): TokenResponse

    @GET("auth/me")
    suspend fun me(): UserResponse

    @GET("children")
    suspend fun children(): List<ChildResponse>

    @POST("children")
    suspend fun addChild(@Body body: AddChildRequest): ChildResponse

    @GET("children/{id}")
    suspend fun child(@Path("id") id: Int): ChildResponse

    @GET("children/{id}/schedule")
    suspend fun schedule(@Path("id") id: Int): ScheduleResponse

    @PUT("children/{id}/history")
    suspend fun setHistory(@Path("id") id: Int, @Body body: HistoryRequest): ScheduleResponse

    @PATCH("records/{id}")
    suspend fun changeRecord(@Path("id") id: Int, @Body body: RecordRequest): ScheduleResponse
}