package com.example.vaxitrack

import com.example.vaxitrack.ui.common.ageText
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.LocalDate

class DatesTest {
    private val today = LocalDate.of(2026, 12, 16)

    @Test fun bornToday() = assertEquals("Born today", ageText(today, today))
    @Test fun days() = assertEquals("3 days", ageText(LocalDate.of(2026, 12, 13), today))
    @Test fun oneWeek() = assertEquals("1 week", ageText(LocalDate.of(2026, 12, 9), today))
    @Test fun weeks() = assertEquals("2 weeks", ageText(LocalDate.of(2026, 12, 2), today))
    @Test fun oneMonth() = assertEquals("1 month", ageText(LocalDate.of(2026, 11, 16), today))
    @Test fun months() = assertEquals("5 months", ageText(LocalDate.of(2026, 7, 16), today))
    @Test fun thirteenMonths() = assertEquals("13 months", ageText(LocalDate.of(2025, 11, 16), today))
    @Test fun twoYears() = assertEquals("2 years", ageText(LocalDate.of(2024, 12, 16), today))
    @Test fun twoYearsOneMonth() = assertEquals("2 years 1 month", ageText(LocalDate.of(2024, 11, 16), today))
}
