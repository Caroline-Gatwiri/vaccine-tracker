package com.example.vaxitrack.ui.common

import com.example.vaxitrack.data.repository.Dose

fun doseTitle(dose: Dose): String {
    val label = if (dose.doseNumber == 0) "birth dose" else "dose ${dose.doseNumber}"
    val suffix = if (dose.category == "supplement") " (supplement)" else ""
    return "${dose.vaccineName}, $label$suffix"
}