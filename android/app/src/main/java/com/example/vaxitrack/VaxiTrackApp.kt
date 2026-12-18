package com.example.vaxitrack

import android.app.Application
import com.example.vaxitrack.data.AppContainer

class VaxiTrackApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}