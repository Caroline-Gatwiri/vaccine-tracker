package com.example.vaxitrack.data.api

import com.google.gson.annotations.SerializedName

data class RegisterRequest(
    @SerializedName("full_name") val fullName: String,
    val email: String,
    val password: String,
)

data class LoginRequest(val email: String, val password: String, val role: String)

data class TokenResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String,
    val role: String,
)

data class UserResponse(
    @SerializedName("user_id") val userId: Int,
    @SerializedName("full_name") val fullName: String,
    val email: String,
    val role: String,
    @SerializedName("facility_id") val facilityId: Int?,
)

data class ChildResponse(
    @SerializedName("child_id") val childId: Int,
    val name: String,
    @SerializedName("date_of_birth") val dateOfBirth: String,
    val sex: String?,
    @SerializedName("country_code") val countryCode: String,
    @SerializedName("regional_vaccines_enabled") val regionalVaccinesEnabled: Boolean,
    @SerializedName("created_at") val createdAt: String,
)

data class AddChildRequest(
    val name: String,
    @SerializedName("date_of_birth") val dateOfBirth: String,
    val sex: String?,
    @SerializedName("regional_vaccines_enabled") val regionalVaccinesEnabled: Boolean,
)