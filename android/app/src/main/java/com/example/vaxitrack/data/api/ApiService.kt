package com.example.vaxitrack.data.api

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST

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
}