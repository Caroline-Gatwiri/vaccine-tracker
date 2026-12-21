package com.example.vaxitrack

import com.example.vaxitrack.ui.common.timeLeftText
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.Duration
import java.time.Instant

class DateTimesTest {
    private val now = Instant.parse("2026-12-20T06:00:00Z")

    @Test fun almostADay() =
        assertEquals("23 h 59 min", timeLeftText(now.plus(Duration.ofHours(23).plusMinutes(59)), now))

    @Test fun exactlyAnHour() = assertEquals("1 h 0 min", timeLeftText(now.plus(Duration.ofHours(1)), now))
    @Test fun minutesOnly() = assertEquals("30 min", timeLeftText(now.plus(Duration.ofMinutes(30)), now))
    @Test fun alreadyPast() = assertEquals("Expired", timeLeftText(now.minus(Duration.ofMinutes(1)), now))
}
