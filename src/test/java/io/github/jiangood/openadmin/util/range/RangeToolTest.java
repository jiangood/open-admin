package io.github.jiangood.openadmin.util.range;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import java.math.BigDecimal;
import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.*;

class RangeToolTest {
    @Test
    void testToStrRangeWithFullRange() {
        Range<String> range = RangeTool.toStrRange("start/end");
        assertNotNull(range);
        assertEquals("start", range.getStart());
        assertEquals("end", range.getEnd());
    }

    @Test
    void testToStrRangeWithOnlyStart() {
        Range<String> range = RangeTool.toStrRange("start/");
        assertNotNull(range);
        assertEquals("start", range.getStart());
        assertNull(range.getEnd());
    }

    @Test
    void testToStrRangeWithOnlyEnd() {
        Range<String> range = RangeTool.toStrRange("/end");
        assertNotNull(range);
        assertNull(range.getStart());
        assertEquals("end", range.getEnd());
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "  /  ", "   "})
    void testToStrRangeWithEmptyInput(String input) {
        Range<String> range = RangeTool.toStrRange(input);
        assertNotNull(range);
        assertNull(range.getStart());
        assertNull(range.getEnd());
    }

    @Test
    void testToStrRangeWithSingleValue() {
        Range<String> range = RangeTool.toStrRange("value");
        assertNotNull(range);
        assertEquals("value", range.getStart());
        assertNull(range.getEnd());
    }

    @Test
    void testToStrRangeWithMultipleSeparators() {
        Range<String> range = RangeTool.toStrRange("start/end/extra");
        assertNotNull(range);
        assertEquals("start", range.getStart());
        assertEquals("end/extra", range.getEnd());
    }

    @Test
    void testToBigDecimalRange() {
        Range<BigDecimal> range = RangeTool.toBigDecimalRange("10.5/20.75");
        assertNotNull(range);
        assertEquals(new BigDecimal("10.5"), range.getStart());
        assertEquals(new BigDecimal("20.75"), range.getEnd());
    }

    @Test
    void testToBigDecimalRangeWithNullValues() {
        Range<BigDecimal> range1 = RangeTool.toBigDecimalRange("10.5/");
        assertNotNull(range1);
        assertEquals(new BigDecimal("10.5"), range1.getStart());
        assertNull(range1.getEnd());

        Range<BigDecimal> range2 = RangeTool.toBigDecimalRange("/20.75");
        assertNotNull(range2);
        assertNull(range2.getStart());
        assertEquals(new BigDecimal("20.75"), range2.getEnd());
    }

    @Test
    void testToLongRange() {
        Range<Long> range = RangeTool.toLongRange("100/200");
        assertNotNull(range);
        assertEquals(100L, range.getStart());
        assertEquals(200L, range.getEnd());
    }

    @Test
    void testToLongRangeWithNullValues() {
        Range<Long> range1 = RangeTool.toLongRange("100/");
        assertNotNull(range1);
        assertEquals(100L, range1.getStart());
        assertNull(range1.getEnd());

        Range<Long> range2 = RangeTool.toLongRange("/200");
        assertNotNull(range2);
        assertNull(range2.getStart());
        assertEquals(200L, range2.getEnd());
    }

    @Test
    void testToIntRange() {
        Range<Integer> range = RangeTool.toIntRange("10/20");
        assertNotNull(range);
        assertEquals(10, range.getStart());
        assertEquals(20, range.getEnd());
    }

    @Test
    void testToIntRangeWithNullValues() {
        Range<Integer> range1 = RangeTool.toIntRange("10/");
        assertNotNull(range1);
        assertEquals(10, range1.getStart());
        assertNull(range1.getEnd());

        Range<Integer> range2 = RangeTool.toIntRange("/20");
        assertNotNull(range2);
        assertNull(range2.getStart());
        assertEquals(20, range2.getEnd());
    }

    @Test
    void testToDateRange() {
        String dateStr = "2023-01-01/2023-01-31";
        Range<LocalDateTime> range = RangeTool.toDateRange(dateStr);
        assertNotNull(range);
        assertNotNull(range.getStart());
        assertNotNull(range.getEnd());
    }

    @Test
    void testToDateRangeWithNullValues() {
        Range<LocalDateTime> range1 = RangeTool.toDateRange("2023-01-01/");
        assertNotNull(range1);
        assertNotNull(range1.getStart());
        assertNull(range1.getEnd());

        Range<LocalDateTime> range2 = RangeTool.toDateRange("/2023-01-31");
        assertNotNull(range2);
        assertNull(range2.getStart());
        assertNotNull(range2.getEnd());
    }

    @Test
    void testToDateRangeWithSingleDate() {
        Range<LocalDateTime> range = RangeTool.toDateRange("2023-01-01");
        assertNotNull(range);
        assertNotNull(range.getStart());
        assertNull(range.getEnd());
    }

    @Test
    void testToDateRangeWithEmptyString() {
        Range<LocalDateTime> range = RangeTool.toDateRange("");
        assertNotNull(range);
        assertNull(range.getStart());
        assertNull(range.getEnd());
    }

    @Test
    void testToIntRangeWithInvalidNumber() {
        assertThrows(NumberFormatException.class, () -> {
            RangeTool.toIntRange("abc/123");
        });

        assertThrows(NumberFormatException.class, () -> {
            RangeTool.toIntRange("123/abc");
        });
    }

    @Test
    void testToLongRangeWithInvalidNumber() {
        assertThrows(NumberFormatException.class, () -> {
            RangeTool.toLongRange("abc/123");
        });
    }

    @Test
    void testToBigDecimalRangeWithInvalidNumber() {
        assertThrows(NumberFormatException.class, () -> {
            RangeTool.toBigDecimalRange("abc/123");
        });
    }

    @Test
    void testToDateRangeWithInvalidDate() {
        assertThrows(Exception.class, () -> {
            RangeTool.toDateRange("invalid-date/2023-01-01");
        });
    }
}
