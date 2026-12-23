package com.example.vaxitrack.data.api

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query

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

    @POST("children/{id}/access-codes")
    suspend fun createAccessCode(@Path("id") id: Int): CreatedCodeResponse

    @GET("children/{id}/access-codes")
    suspend fun accessCodes(@Path("id") id: Int): List<AccessCodeResponse>

    @POST("access-codes/{id}/revoke")
    suspend fun revokeAccessCode(@Path("id") id: Int)

    @GET("children/{id}/access-log")
    suspend fun accessLog(@Path("id") id: Int, @Query("limit") limit: Int): List<AccessLogResponse>

    @POST("access/redeem")
    suspend fun redeem(@Body body: RedeemRequest): GrantResponse

    @GET("provider/grants")
    suspend fun providerGrants(): List<GrantResponse>

    @GET("provider/children/{id}")
    suspend fun providerChild(@Path("id") id: Int): ProviderChildResponse

    @POST("provider/children/{id}/doses/check")
    suspend fun checkDose(@Path("id") id: Int, @Body body: RecordDoseRequest): CheckResponse

    @POST("provider/children/{id}/doses")
    suspend fun recordDose(@Path("id") id: Int, @Body body: RecordDoseRequest): RecordDoseResponse
}