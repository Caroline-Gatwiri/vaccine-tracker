package com.example.vaxitrack.reminders

import android.content.Context
import androidx.work.Worker
import androidx.work.WorkerParameters

class ReminderWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result {
        val title = inputData.getString(ReminderKeys.TITLE) ?: return Result.failure()
        val text = inputData.getString(ReminderKeys.TEXT) ?: return Result.failure()
        val id = inputData.getInt(ReminderKeys.ID, 0)
        Notifications.show(applicationContext, id, title, text)
        return Result.success()
    }
}