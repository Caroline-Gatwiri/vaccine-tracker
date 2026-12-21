package com.example.vaxitrack

import android.app.Application
import com.example.vaxitrack.data.AppContainer
import com.example.vaxitrack.reminders.Notifications

class VaxiTrackApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        Notifications.createChannel(this)
        container = AppContainer(this)
    }
}