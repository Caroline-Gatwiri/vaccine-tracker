package com.example.vaxitrack.data.repository

import com.example.vaxitrack.data.api.ApiService
import com.example.vaxitrack.data.api.DoseResponse
import com.example.vaxitrack.data.api.HistoryItemRequest
import com.example.vaxitrack.data.api.HistoryRequest
import com.example.vaxitrack.data.api.RecordRequest
import com.example.vaxitrack.data.api.ScheduleResponse
import java.time.LocalDate

data class Dose(
    val recordId: Int,
    val vaccineName: String,
    val category: String,
    val doseNumber: Int,
    val dueDate: LocalDate,
    val status: String,
    val administeredDate: LocalDate?,
    val source: String?,
    val batchNumber: String? = null,
    val facilityName: String? = null,
)

data class Schedule(
    val overdue: List<Dose>,
    val upcoming: List<Dose>,
    val given: List<Dose>,
    val notSure: List<Dose>,
)

data class HistoryChoice(val recordId: Int, val state: String, val date: LocalDate? = null)

internal fun DoseResponse.toDose() = Dose(
    recordId = recordId,
    vaccineName = vaccineName,
    category = category,
    doseNumber = doseNumber,
    dueDate = LocalDate.parse(dueDate),
    status = status,
    administeredDate = administeredDate?.let { LocalDate.parse(it) },
    source = source,
    batchNumber = batchNumber,
    facilityName = facilityName,
)

internal fun ScheduleResponse.toSchedule() = Schedule(
    overdue = overdue.map { it.toDose() },
    upcoming = upcoming.map { it.toDose() },
    given = given.map { it.toDose() },
    notSure = notSure.map { it.toDose() },
)

class ScheduleRepository(private val api: ApiService) {
    suspend fun schedule(childId: Int): Schedule = api.schedule(childId).toSchedule()

    suspend fun markGiven(recordId: Int, date: LocalDate): Schedule =
        api.changeRecord(recordId, RecordRequest("given", date.toString())).toSchedule()

    suspend fun undo(recordId: Int): Schedule =
        api.changeRecord(recordId, RecordRequest("undo")).toSchedule()

    /** "Not given" goes through the history endpoint, which accepts that state. */
    suspend fun markNotGiven(childId: Int, recordId: Int): Schedule =
        api.setHistory(
            childId,
            HistoryRequest(listOf(HistoryItemRequest(recordId, "not_given"))),
        ).toSchedule()

    suspend fun setHistory(childId: Int, choices: List<HistoryChoice>): Schedule =
        api.setHistory(
            childId,
            HistoryRequest(
                choices.map { HistoryItemRequest(it.recordId, it.state, it.date?.toString()) },
            ),
        ).toSchedule()
}