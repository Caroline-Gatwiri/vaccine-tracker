package com.example.vaxitrack.reminders

import android.content.Context
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import com.example.vaxitrack.data.repository.Child
import com.example.vaxitrack.data.repository.Schedule
import java.time.Duration
import java.time.LocalDateTime
import java.util.concurrent.TimeUnit

object ReminderKeys {
    const val TITLE = "title"
    const val TEXT = "text"
    const val ID = "id"
}

class ReminderScheduler(context: Context) {
    private val work = WorkManager.getInstance(context)
    private val prefs = context.getSharedPreferences("vaxitrack_reminders", Context.MODE_PRIVATE)

    /** Replaces one child's reminders with a fresh plan from their schedule. */
    fun rescheduleChild(child: Child, schedule: Schedule) {
        work.cancelAllWorkByTag(childTag(child.id))
        val now = LocalDateTime.now()
        ReminderPlanner.plan(child.id, child.name, schedule.upcoming, now).forEach { enqueue(child.id, it, now) }
    }

    /** Replaces every reminder (used when all children loaded, so deleted children's reminders go too). */
    fun replaceAll(children: List<Pair<Child, Schedule>>) {
        cancelAll()
        children.forEach { (child, schedule) -> rescheduleChild(child, schedule) }
    }

    fun cancelAll() {
        work.cancelAllWorkByTag(TAG_ALL)
    }

    /** Development only: shows a test reminder about a minute from now. */
    fun scheduleTest() {
        val now = LocalDateTime.now()
        enqueue(
            0,
            PlannedReminder(
                key = "reminder-test",
                title = "Test reminder",
                text = "This is a test notification from VaxiTrack.",
                triggerAt = now.plusMinutes(1),
                notificationId = 999,
            ),
            now,
        )
    }

    fun permissionAsked(): Boolean = prefs.getBoolean("permission_asked", false)

    fun markPermissionAsked() {
        prefs.edit().putBoolean("permission_asked", true).apply()
    }

    private fun enqueue(childId: Int, reminder: PlannedReminder, now: LocalDateTime) {
        val delayMillis = Duration.between(now, reminder.triggerAt).toMillis().coerceAtLeast(0)
        val request = OneTimeWorkRequestBuilder<ReminderWorker>()
            .setInitialDelay(delayMillis, TimeUnit.MILLISECONDS)
            .setInputData(
                workDataOf(
                    ReminderKeys.TITLE to reminder.title,
                    ReminderKeys.TEXT to reminder.text,
                    ReminderKeys.ID to reminder.notificationId,
                ),
            )
            .addTag(TAG_ALL)
            .addTag(childTag(childId))
            .build()
        work.enqueueUniqueWork(reminder.key, ExistingWorkPolicy.REPLACE, request)
    }

    private fun childTag(childId: Int) = "child-$childId"

    private companion object {
        const val TAG_ALL = "vaxitrack-reminders"
    }
}