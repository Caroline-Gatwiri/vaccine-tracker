package com.example.vaxitrack.ui.common

import java.time.LocalDate
import java.time.Period
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

val KENYA_ZONE: ZoneId = ZoneId.of("Africa/Nairobi")

fun todayInKenya(): LocalDate = LocalDate.now(KENYA_ZONE)

private val DATE_FORMAT = DateTimeFormatter.ofPattern("d MMM yyyy", Locale.ENGLISH)

fun formatDate(date: LocalDate): String = date.format(DATE_FORMAT)

private fun plural(n: Long, word: String) = if (n == 1L) word else "${word}s"

fun ageText(dob: LocalDate, today: LocalDate = todayInKenya()): String {
    val period = Period.between(dob, today)
    val totalMonths = (period.years * 12 + period.months).toLong()
    return when {
        totalMonths >= 24 -> {
            val years = totalMonths / 12
            val months = totalMonths % 12
            if (months == 0L) "$years years" else "$years years $months ${plural(months, "month")}"
        }
        totalMonths >= 1 -> "$totalMonths ${plural(totalMonths, "month")}"
        else -> {
            val days = ChronoUnit.DAYS.between(dob, today)
            val weeks = days / 7
            when {
                days <= 0 -> "Born today"
                weeks >= 1 -> "$weeks ${plural(weeks, "week")}"
                else -> "$days ${plural(days, "day")}"
            }
        }
    }
}