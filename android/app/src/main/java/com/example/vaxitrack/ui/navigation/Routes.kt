package com.example.vaxitrack.ui.navigation

object Routes {
    const val LOGIN = "login"
    const val REGISTER = "register"
    const val PARENT_HOME = "parent_home"
    const val PROVIDER_HOME = "provider_home"
}

fun routeFor(role: String?): String = when (role) {
    "parent" -> Routes.PARENT_HOME
    "provider" -> Routes.PROVIDER_HOME
    else -> Routes.LOGIN
}