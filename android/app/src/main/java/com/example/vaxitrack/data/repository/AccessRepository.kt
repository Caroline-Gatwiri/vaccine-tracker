package com.example.vaxitrack.data.repository

import com.example.vaxitrack.data.api.AccessCodeResponse
import com.example.vaxitrack.data.api.AccessLogResponse
import com.example.vaxitrack.data.api.ApiService
import java.time.Instant
import java.time.OffsetDateTime

data class AccessCode(
    val grantId: Int,
    val status: String,          // waiting, in_use, expired or revoked
    val code: String?,           // filled only while waiting
    val expiresAt: Instant,
    val redeemedAt: Instant?,
    val revokedAt: Instant?,
    val providerName: String?,
    val facilityName: String?,
)

data class AccessLogEntry(
    val id: Int,
    val action: String,
    val detail: String?,
    val at: Instant,
    val userName: String?,
    val userRole: String?,
    val facilityName: String?,
)

private fun parseInstant(value: String): Instant = OffsetDateTime.parse(value).toInstant()

private fun AccessCodeResponse.toAccessCode() = AccessCode(
    grantId = grantId,
    status = status,
    code = code,
    expiresAt = parseInstant(expiresAt),
    redeemedAt = redeemedAt?.let { parseInstant(it) },
    revokedAt = revokedAt?.let { parseInstant(it) },
    providerName = providerName,
    facilityName = facilityName,
)

private fun AccessLogResponse.toEntry() = AccessLogEntry(
    id = logId,
    action = action,
    detail = detail,
    at = parseInstant(createdAt),
    userName = userName,
    userRole = userRole,
    facilityName = facilityName,
)

class AccessRepository(private val api: ApiService) {
    /** The new code appears in the list afterwards, so the response is not needed. */
    suspend fun createCode(childId: Int) {
        api.createAccessCode(childId)
    }

    suspend fun codes(childId: Int): List<AccessCode> =
        api.accessCodes(childId).map { it.toAccessCode() }

    suspend fun revoke(grantId: Int) {
        api.revokeAccessCode(grantId)
    }

    suspend fun log(childId: Int): List<AccessLogEntry> =
        api.accessLog(childId, 100).map { it.toEntry() }
}