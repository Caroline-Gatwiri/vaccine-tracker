package com.example.vaxitrack

import com.example.vaxitrack.data.repository.Dose
import com.example.vaxitrack.reminders.ReminderPlanner
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.LocalDateTime

class ReminderPlannerTest {
    private val now = LocalDateTime.of(2026, 12, 16, 10, 0)

    private fun dose(id: Int, name: String, number: Int, due: LocalDate) =
        Dose(id, name, "vaccine", number, due, "pending", null, null)

    @Test
    fun twoRemindersPerDueDate() {
        val due = LocalDate.of(2027, 1, 20)
        val plan = ReminderPlanner.plan(
            1, "Amina",
            listOf(dose(1, "Measles-Rubella", 2, due), dose(2, "Vitamin A", 3, due)),
            now,
        )
        assertEquals(2, plan.size)
        assertEquals(LocalDateTime.of(2027, 1, 17, 9, 0), plan[0].triggerAt)
        assertEquals(LocalDateTime.of(2027, 1, 20, 9, 0), plan[1].triggerAt)
        assertTrue(plan[0].title.contains("in 3 days"))
        assertTrue(plan[1].text.contains("Measles-Rubella") && plan[1].text.contains("Vitamin A"))
    }

    @Test
    fun nothingBeyondTheWindow() {
        val plan = ReminderPlanner.plan(1, "Amina", listOf(dose(1, "BCG", 1, LocalDate.of(2027, 12, 1))), now)
        assertTrue(plan.isEmpty())
    }

    @Test
    fun pastTriggersAreSkipped() {
        val plan = ReminderPlanner.plan(1, "Amina", listOf(dose(1, "BCG", 1, LocalDate.of(2026, 12, 17))), now)
        assertEquals(1, plan.size)
        assertEquals(LocalDateTime.of(2026, 12, 17, 9, 0), plan[0].triggerAt)
    }

    @Test
    fun dueTodayAfterNineGetsNothing() {
        val plan = ReminderPlanner.plan(1, "Amina", listOf(dose(1, "BCG", 1, LocalDate.of(2026, 12, 16))), now)
        assertTrue(plan.isEmpty())
    }

    @Test
    fun longListsAreShortened() {
        val due = LocalDate.of(2027, 1, 20)
        val doses = listOf("A", "B", "C", "D", "E").mapIndexed { i, n -> dose(i, n, 1, due) }
        val plan = ReminderPlanner.plan(1, "Amina", doses, now)
        assertTrue(plan[0].text.contains("and 2 more"))
    }
}
