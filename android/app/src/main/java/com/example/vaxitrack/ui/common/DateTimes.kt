package com.example.vaxitrack.ui.common

import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

private val DATE_TIME_FORMAT = DateTimeFormatter.ofPattern("d MMM, HH:mm", Locale.ENGLISH)

/** Shown in the phone's own time zone. */
fun formatDateTime(instant: Instant): String =
    instant.atZone(ZoneId.systemDefault()).format(DATE_TIME_FORMAT)

fun timeLeftText(expires: Instant, now: Instant = Instant.now()): String {
    val minutes = Duration.between(now, expires).toMinutes()
    return when {
        minutes <= 0 -> "Expired"
        minutes < 60 -> "$minutes min"
        else -> "${minutes / 60} h ${minutes % 60} min"
    }
}