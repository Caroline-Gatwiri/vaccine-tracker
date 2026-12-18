package com.example.vaxitrack.data.repository

import com.example.vaxitrack.data.api.ApiService
import com.example.vaxitrack.data.api.LoginRequest
import com.example.vaxitrack.data.api.RegisterRequest
import com.example.vaxitrack.data.local.TokenStore
import retrofit2.HttpException
import java.io.IOException

class AuthRepository(
    private val api: ApiService,
    private val tokens: TokenStore,
) {
    /** Logs in, saves the token, and returns the role. */
    suspend fun login(email: String, password: String, role: String): String {
        val response = api.login(LoginRequest(email.trim().lowercase(), password, role))
        tokens.save(response.accessToken, response.role)
        return response.role
    }

    /** Registers a parent, then logs in. */
    suspend fun register(fullName: String, email: String, password: String): String {
        api.register(RegisterRequest(fullName.trim(), email.trim().lowercase(), password))
        return login(email, password, "parent")
    }

    /** Role if the saved session is still valid, or null if the user must log in. */
    suspend fun restoreSession(): String? {
        val token = tokens.token() ?: return null
        return try {
            val me = api.me()
            tokens.save(token, me.role)
            me.role
        } catch (e: HttpException) {
            if (e.code() == 401 || e.code() == 403 || e.code() == 423) {
                tokens.clear()
                null
            } else {
                tokens.role()
            }
        } catch (e: IOException) {
            tokens.role() // no connection: keep the saved session
        }
    }

    fun logout() = tokens.clear()
}