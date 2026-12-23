package com.example.vaxitrack.ui.navigation

object Routes {
    const val LOGIN = "login"
    const val REGISTER = "register"
    const val PARENT_HOME = "parent_home"
    const val PROVIDER_HOME = "provider_home"

    const val ADD_CHILD = "add_child"

    const val SCHEDULE = "schedule/{childId}"
    fun scheduleFor(childId: Int) = "schedule/$childId"

    const val HISTORY = "history/{childId}"

    fun historyFor(childId: Int) = "history/$childId"

    const val SHARE = "share/{childId}"
    fun shareFor(childId: Int) = "share/$childId"

    const val PROVIDER_CHILD = "provider_child/{childId}"
    fun providerChildFor(childId: Int) = "provider_child/$childId"
}

fun routeFor(role: String?): String = when (role) {
    "parent" -> Routes.PARENT_HOME
    "provider" -> Routes.PROVIDER_HOME
    else -> Routes.LOGIN
}