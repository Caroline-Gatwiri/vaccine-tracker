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
data class DoseResponse(
    @SerializedName("record_id") val recordId: Int,
    @SerializedName("vaccine_code") val vaccineCode: String,
    @SerializedName("vaccine_name") val vaccineName: String,
    val category: String,
    @SerializedName("dose_number") val doseNumber: Int,
    @SerializedName("due_date") val dueDate: String,
    val status: String,
    @SerializedName("administered_date") val administeredDate: String?,
    val source: String?,
    @SerializedName("batch_number") val batchNumber: String? = null,
    @SerializedName("facility_name") val facilityName: String? = null,
)

data class ChildSummaryResponse(
    @SerializedName("child_id") val childId: Int,
    val name: String,
    @SerializedName("date_of_birth") val dateOfBirth: String,
    val sex: String?,
    @SerializedName("regional_vaccines_enabled") val regionalVaccinesEnabled: Boolean,
)

data class RedeemRequest(val code: String)

data class GrantResponse(
    val child: ChildSummaryResponse,
    @SerializedName("access_expires_at") val accessExpiresAt: String,
)

data class ProviderChildResponse(
    val child: ChildSummaryResponse,
    @SerializedName("access_expires_at") val accessExpiresAt: String,
    val schedule: ScheduleResponse,
)

data class RecordDoseRequest(
    @SerializedName("record_id") val recordId: Int,
    @SerializedName("administered_date") val administeredDate: String,
    @SerializedName("batch_number") val batchNumber: String? = null,
    val notes: String? = null,
)

data class WarningResponse(val code: String, val message: String)

data class CheckResponse(val warnings: List<WarningResponse>)

data class RecordDoseResponse(val warnings: List<WarningResponse>, val schedule: ScheduleResponse)

data class ScheduleResponse(
    val overdue: List<DoseResponse>,
    val upcoming: List<DoseResponse>,
    val given: List<DoseResponse>,
    @SerializedName("not_sure") val notSure: List<DoseResponse>,
)

data class HistoryItemRequest(
    @SerializedName("record_id") val recordId: Int,
    val state: String,
    @SerializedName("administered_date") val administeredDate: String? = null,
)

data class HistoryRequest(val items: List<HistoryItemRequest>)

data class RecordRequest(
    val state: String,
    @SerializedName("administered_date") val administeredDate: String? = null,
)

data class CreatedCodeResponse(
    @SerializedName("grant_id") val grantId: Int,
    val code: String,
    @SerializedName("expires_at") val expiresAt: String,
)

data class AccessCodeResponse(
    @SerializedName("grant_id") val grantId: Int,
    val status: String,
    val code: String?,
    @SerializedName("expires_at") val expiresAt: String,
    @SerializedName("redeemed_at") val redeemedAt: String?,
    @SerializedName("revoked_at") val revokedAt: String?,
    @SerializedName("provider_name") val providerName: String?,
    @SerializedName("facility_name") val facilityName: String?,
)

data class AccessLogResponse(
    @SerializedName("log_id") val logId: Int,
    val action: String,
    val detail: String?,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("user_name") val userName: String?,
    @SerializedName("user_role") val userRole: String?,
    @SerializedName("facility_name") val facilityName: String?,
)
