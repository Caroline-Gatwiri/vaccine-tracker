package com.example.vaxitrack.ui.navigation

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.vaxitrack.ui.auth.LoginScreen
import com.example.vaxitrack.ui.auth.RegisterScreen
import com.example.vaxitrack.ui.children.AddChildScreen
import com.example.vaxitrack.ui.children.ChildrenListScreen
import androidx.navigation.NavType
import androidx.navigation.navArgument
import com.example.vaxitrack.ui.schedule.ScheduleScreen
import com.example.vaxitrack.ui.history.HistoryScreen
import com.example.vaxitrack.ui.share.ShareScreen
import com.example.vaxitrack.ui.provider.ProviderChildScreen
import com.example.vaxitrack.ui.provider.ProviderHomeScreen

@Composable
fun AppNavigation(
    startRoute: String,
    onLogout: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val nav = rememberNavController()
    val logout = {
        onLogout()
        nav.navigate(Routes.LOGIN) { popUpTo(nav.graph.id) { inclusive = true } }
    }

    NavHost(navController = nav, startDestination = startRoute, modifier = modifier) {
        composable(Routes.LOGIN) {
            LoginScreen(
                onLoggedIn = { role ->
                    nav.navigate(routeFor(role)) { popUpTo(Routes.LOGIN) { inclusive = true } }
                },
                onRegister = { nav.navigate(Routes.REGISTER) },
            )
        }
        composable(Routes.REGISTER) {
            RegisterScreen(
                onRegistered = {
                    nav.navigate(Routes.PARENT_HOME) { popUpTo(Routes.LOGIN) { inclusive = true } }
                },
                onBack = { nav.popBackStack() },
            )
        }
        composable(Routes.PARENT_HOME) {
            ChildrenListScreen(
                onAddChild = { nav.navigate(Routes.ADD_CHILD) },
                onOpenChild = { id -> nav.navigate(Routes.scheduleFor(id)) },
                onLogout = logout,
            )
        }
        composable(Routes.ADD_CHILD) {
            AddChildScreen(
                onDone = { childId ->
                    nav.navigate(Routes.historyFor(childId)) {
                        popUpTo(Routes.ADD_CHILD) { inclusive = true }
                    }
                },
                onBack = { nav.popBackStack() },
                onSessionExpired = logout,
            )
        }
        composable(
            route = Routes.HISTORY,
            arguments = listOf(navArgument("childId") { type = NavType.IntType }),
        ) { entry ->
            val childId = entry.arguments?.getInt("childId") ?: return@composable
            HistoryScreen(
                childId = childId,
                onFinished = {
                    nav.navigate(Routes.scheduleFor(childId)) {
                        popUpTo(Routes.HISTORY) { inclusive = true }
                    }
                },
                onBack = { nav.popBackStack() },
                onSessionExpired = logout,
            )
        }
        composable(
            route = Routes.SCHEDULE,
            arguments = listOf(navArgument("childId") { type = NavType.IntType }),
        ) { entry ->
            val childId = entry.arguments?.getInt("childId") ?: return@composable
            ScheduleScreen(
                childId = childId,
                onShare = { nav.navigate(Routes.shareFor(childId)) },
                onBack = { nav.popBackStack() },
                onSessionExpired = logout,
            )
        }
        composable(
            route = Routes.SHARE,
            arguments = listOf(navArgument("childId") { type = NavType.IntType }),
        ) { entry ->
            val childId = entry.arguments?.getInt("childId") ?: return@composable
            ShareScreen(
                childId = childId,
                onBack = { nav.popBackStack() },
                onSessionExpired = logout,
            )
        }
        composable(Routes.PROVIDER_HOME) {
            ProviderHomeScreen(
                onOpenChild = { id -> nav.navigate(Routes.providerChildFor(id)) },
                onLogout = logout,
            )
        }
        composable(
            route = Routes.PROVIDER_CHILD,
            arguments = listOf(navArgument("childId") { type = NavType.IntType }),
        ) { entry ->
            val childId = entry.arguments?.getInt("childId") ?: return@composable
            ProviderChildScreen(
                childId = childId,
                onBack = { nav.popBackStack() },
                onSessionExpired = logout,
            )
        }
    }
}