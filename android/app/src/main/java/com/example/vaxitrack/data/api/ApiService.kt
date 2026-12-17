package com.example.vaxitrack.data.api

import okhttp3.ResponseBody
import retrofit2.http.GET

interface ApiService {
    @GET("health")
    suspend fun health(): ResponseBody

    @GET("vaccines")
    suspend fun vaccines(): ResponseBody
}