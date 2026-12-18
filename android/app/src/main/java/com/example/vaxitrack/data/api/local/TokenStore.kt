package com.example.vaxitrack.data.local

import android.content.Context

class TokenStore(context: Context) {
    private val prefs = context.getSharedPreferences("vaxitrack_session", Context.MODE_PRIVATE)

    fun token(): String? = prefs.getString("token", null)

    fun role(): String? = prefs.getString("role", null)

    fun save(token: String, role: String) {
        prefs.edit().putString("token", token).putString("role", role).apply()
    }

    fun clear() {
        prefs.edit().clear().apply()
    }
}