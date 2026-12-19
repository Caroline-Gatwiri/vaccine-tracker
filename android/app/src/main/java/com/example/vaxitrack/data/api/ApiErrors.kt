package com.example.vaxitrack.data.api

import com.google.gson.JsonParser
import retrofit2.HttpException
import java.io.IOException

fun Throwable.toUserMessage(): String = when (this) {
    is HttpException -> httpMessage(this)
    is IOException -> "Cannot reach the server. Check your connection and try again."
    else -> "Something went wrong. Please try again."
}

private fun httpMessage(e: HttpException): String {
    val body = try {
        e.response()?.errorBody()?.string()
    } catch (_: Exception) {
        null
    }
    val detail = try {
        val element = JsonParser.parseString(body).asJsonObject.get("detail")
        when {
            element == null -> null
            element.isJsonPrimitive -> element.asString
            element.isJsonArray -> element.asJsonArray.firstOrNull()?.asJsonObject?.get("msg")?.asString
            else -> null
        }
    } catch (_: Exception) {
        null
    }
    return detail ?: when (e.code()) {
        401 -> "Wrong email, password or role."
        423 -> "This account is locked. Try again later."
        422 -> "Please check the details you entered."
        else -> "Server error (${e.code()})."
    }
}

fun Throwable.isUnauthorized(): Boolean = this is HttpException && code() == 401