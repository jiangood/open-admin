package io.github.jiangood.openadmin.util.range;

import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.*;

class DateRangeTest {
    @Test
    void testConstructorWithValidString() {
        String dateRangeStr = "2023-01-01/2023-12-31";
        DateRange dateRange = new DateRange(dateRangeStr);
        assertNotNull(dateRange.getStart());
        assertNotNull(dateRange.getEnd());
        assertTrue(dateRange.getStart().isBefore(dateRange.getEnd()));
    }

    @Test
    void testConstructorWithEmptyString() {
        String emptyStr = "";
        DateRange dateRange = new DateRange(emptyStr);
        assertNull(dateRange.getStart());
        assertNull(dateRange.getEnd());
    }

    @Test
    void testInheritedMethods() {
        String dateRangeStr = "2023-01-01/2023-12-31";
        DateRange dateRange = new DateRange(dateRangeStr);

        assertFalse(dateRange.isEmpty());

        assertFalse(dateRange.isSame());

        LocalDateTime newStart = LocalDateTime.now();
        LocalDateTime newEnd = LocalDateTime.now();
        dateRange.setStart(newStart);
        dateRange.setEnd(newEnd);
        assertEquals(newStart, dateRange.getStart());
        assertEquals(newEnd, dateRange.getEnd());
    }
}
