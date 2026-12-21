package com.example.vaxitrack.reminders

import com.example.vaxitrack.data.repository.Dose
import com.example.vaxitrack.ui.common.doseTitle
import com.example.vaxitrack.ui.common.formatDate
import java.time.LocalDateTime

data class PlannedReminder(
    val key: String,
    val title: String,
    val text: String,
    val triggerAt: LocalDateTime,
    val notificationId: Int,
)

object ReminderPlanner {
    const val HOUR = 9
    const val DAYS_BEFORE = 3L
    const val WINDOW_DAYS = 120L

    fun plan(
        childId: Int,
        childName: String,
        upcoming: List<Dose>,
        now: LocalDateTime,
    ): List<PlannedReminder> {
        val limit = now.plusDays(WINDOW_DAYS)
        val result = mutableListOf<PlannedReminder>()
        upcoming.groupBy { it.dueDate }.forEach { (due, doses) ->
            val names = describe(doses)
            val early = due.minusDays(DAYS_BEFORE).atTime(HOUR, 0)
            val onDay = due.atTime(HOUR, 0)
            if (early.isAfter(now) && !early.isAfter(limit)) {
                val key = "reminder-$childId-$due-d3"
                result += PlannedReminder(
                    key,
                    "$childName: vaccination in $DAYS_BEFORE days",
                    "Due ${formatDate(due)}: $names",
                    early,
                    key.hashCode(),
                )
            }
            if (onDay.isAfter(now) && !onDay.isAfter(limit)) {
                val key = "reminder-$childId-$due-d0"
                result += PlannedReminder(
                    key,
                    "$childName: vaccination due today",
                    names,
                    onDay,
                    key.hashCode(),
                )
            }
        }
        return result.sortedBy { it.triggerAt }
    }

    private fun describe(doses: List<Dose>): String {
        val titles = doses.map { doseTitle(it) }
        val shown = titles.take(3).joinToString("; ")
        val extra = titles.size - 3
        return if (extra > 0) "$shown and $extra more" else shown
    }
}