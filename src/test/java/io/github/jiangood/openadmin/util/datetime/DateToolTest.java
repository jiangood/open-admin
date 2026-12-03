package io.github.jiangood.openadmin.util.datetime;

import io.github.jiangood.openadmin.util.range.Range;
import org.junit.jupiter.api.Test;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class DateToolTest {
    @Test
    void testIsIsoDateRange() {
        assertTrue(DateTool.isIsoDateRange("2023-01-01-00:00-2023"));

        assertFalse(DateTool.isIsoDateRange("2023-01-01T00:00:00"));

        assertFalse(DateTool.isIsoDateRange("2023-01-01/2023-01-31"));

        assertFalse(DateTool.isIsoDateRange("2023-01-01T00:00:00"));
    }

    @Test
    void testIsBetween() {
        assertTrue(DateTool.isBetween("2023-01-15", "2023-01-01", "2023-01-31"));

        assertTrue(DateTool.isBetween("2023-01-01", "2023-01-01", "2023-01-31"));
        assertTrue(DateTool.isBetween("2023-01-31", "2023-01-01", "2023-01-31"));

        assertFalse(DateTool.isBetween("2023-02-01", "2023-01-01", "2023-01-31"));

        assertThrows(IllegalStateException.class, () -> {
            DateTool.isBetween("2023-01-15", "2023-01", "2023-01-31");
        });
    }

    @Test
    void testAllDaysOfMonth() {
        LocalDate date = LocalDate.parse("2023-01-01");
        List<String> days = DateTool.allDaysOfMonth(date);
        assertNotNull(days);
        assertEquals(31, days.size());
        assertEquals("2023-01-01", days.get(0));
        assertEquals("2023-01-31", days.get(30));
    }

    @Test
    void testCountWithRange() {
        Range<String> range = new Range<>("2023-01-01", "2023-01-03");
        assertEquals(3, DateTool.count(range));
    }

    @Test
    void testCountWithStrings() {
        assertEquals(3, DateTool.count("2021", "2023"));

        assertEquals(3, DateTool.count("2023-01", "2023-03"));

        assertEquals(3, DateTool.count("2023-01-01", "2023-01-03"));

        assertEquals(3, DateTool.count("2023-Q1", "2023-Q3"));

        assertEquals(1, DateTool.count("2023-01-01", "2023-01-01"));

        assertThrows(IllegalStateException.class, () -> {
            DateTool.count("2023-01-03", "2023-01-01");
        });
    }

    @Test
    void testDaysWithLocalDateTime() {
        LocalDateTime a = LocalDateTime.of(2023, 1, 1, 0, 0, 0);
        LocalDateTime b = LocalDateTime.of(2023, 1, 3, 0, 0, 0);
        assertEquals(2, DateTool.days(a, b));
    }

    @Test
    void testDaysWithLocalDateTimeCrossMonthYear() {
        LocalDateTime a = LocalDateTime.of(2024, 1, 31, 0, 0, 0);
        LocalDateTime b = LocalDateTime.of(2024, 3, 1, 0, 0, 0);
        assertEquals(30, DateTool.days(a, b));

        LocalDateTime c = LocalDateTime.of(2023, 12, 31, 0, 0, 0);
        LocalDateTime d = LocalDateTime.of(2024, 1, 1, 0, 0, 0);
        assertEquals(1, DateTool.days(c, d));
    }

    @Test
    void testDaysWithDate() {
        LocalDate a = LocalDate.parse("2023-01-01");
        LocalDate b = LocalDate.parse("2023-01-03");
        assertEquals(2, DateTool.days(a, b));
    }

    @Test
    void testGetYearByYearMonthStr() {
        assertEquals(2023, DateTool.getYearByYearMonthStr("2023-01"));
    }

    @Test
    void testGetYear() {
        LocalDate date = LocalDate.parse("2023-01-01");
        assertEquals(2023, DateTool.getYear(date));
    }

    @Test
    void testGetMonth() {
        LocalDate date = LocalDate.parse("2023-01-01");
        assertEquals(1, DateTool.getMonth(date));

        LocalDate date2 = LocalDate.parse("2023-12-01");
        assertEquals(12, DateTool.getMonth(date2));
    }

    @Test
    void testGetLastMonthOfTheSameYear() {
        assertEquals("2023-01", DateTool.getLastMonthOfTheSameYear("2023-02"));

        assertNull(DateTool.getLastMonthOfTheSameYear("2023-01"));
    }
}
