package com.example.vaxitrack.data.repository

import com.example.vaxitrack.data.api.AddChildRequest
import com.example.vaxitrack.data.api.ApiService
import com.example.vaxitrack.data.api.ChildResponse
import java.time.LocalDate

data class Child(
    val id: Int,
    val name: String,
    val dateOfBirth: LocalDate,
    val sex: String?,
    val regionalVaccinesEnabled: Boolean,
)

private fun ChildResponse.toChild() = Child(
    id = childId,
    name = name,
    dateOfBirth = LocalDate.parse(dateOfBirth),
    sex = sex,
    regionalVaccinesEnabled = regionalVaccinesEnabled,
)

class ChildrenRepository(private val api: ApiService) {
    suspend fun list(): List<Child> = api.children().map { it.toChild() }

    suspend fun add(name: String, dob: LocalDate, sex: String?, regional: Boolean): Child =
        api.addChild(AddChildRequest(name.trim(), dob.toString(), sex, regional)).toChild()

    suspend fun get(id: Int): Child = api.child(id).toChild()
}