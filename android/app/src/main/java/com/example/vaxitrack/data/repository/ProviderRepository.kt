package com.example.vaxitrack.data.repository

package com.example.vaxitrack.data.repository

import com.example.vaxitrack.data.api.ApiService
import com.example.vaxitrack.data.api.ChildSummaryResponse
import com.example.vaxitrack.data.api.GrantResponse
import com.example.vaxitrack.data.api.RecordDoseRequest
import com.example.vaxitrack.data.api.RedeemRequest
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime

data class ProviderChild(
    val id: Int,
    val name: String,
    val dateOfBirth: LocalDate,
    val sex: String?,
    val regionalVaccinesEnabled: Boolean,
)

data class ProviderGrant(val child: ProviderChild, val accessExpiresAt: Instant)

data class ProviderChildView(val grant: ProviderGrant, val schedule: Schedule)

data class DoseWarning(val code: String, val message: String)

private fun ChildSummaryResponse.toChild() =
    ProviderChild(childId, name, LocalDate.parse(dateOfBirth), sex, regionalVaccinesEnabled)

private fun GrantResponse.toGrant() =
    ProviderGrant(child.toChild(), OffsetDateTime.parse(accessExpiresAt).toInstant())

class ProviderRepository(private val api: ApiService) {
    suspend fun redeem(code: String): ProviderGrant = api.redeem(RedeemRequest(code)).toGrant()

    suspend fun grants(): List<ProviderGrant> = api.providerGrants().map { it.toGrant() }

    suspend fun child(id: Int): ProviderChildView {
        val response = api.providerChild(id)
        val grant = ProviderGrant(
            response.child.toChild(),
            OffsetDateTime.parse(response.accessExpiresAt).toInstant(),
        )
        return ProviderChildView(grant, response.schedule.toSchedule())
    }

    /** Nothing is saved. Returns the warnings, which may be empty. */
    suspend fun check(
        childId: Int,
        recordId: Int,
        date: LocalDate,
        batch: String?,
        notes: String?,
    ): List<DoseWarning> =
        api.checkDose(childId, request(recordId, date, batch, notes))
            .warnings.map { DoseWarning(it.code, it.message) }

    suspend fun record(
        childId: Int,
        recordId: Int,
        date: LocalDate,
        batch: String?,
        notes: String?,
    ): Schedule = api.recordDose(childId, request(recordId, date, batch, notes)).schedule.toSchedule()

    // Blank optional fields are sent as missing: the server rejects empty strings
    private fun request(recordId: Int, date: LocalDate, batch: String?, notes: String?) =
        RecordDoseRequest(
            recordId = recordId,
            administeredDate = date.toString(),
            batchNumber = batch?.trim()?.takeIf { it.isNotEmpty() },
            notes = notes?.trim()?.takeIf { it.isNotEmpty() },
        )
}