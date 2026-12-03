package io.github.jiangood.openadmin.util.range;

import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.*;

class RangeTest {
    @Test
    void testConstructorWithNoArgs() {
        Range<Integer> range = new Range<>();
        assertNull(range.getStart());
        assertNull(range.getEnd());
    }

    @Test
    void testConstructorWithArgs() {
        Range<Integer> range = new Range<>(1, 10);
        assertEquals(1, range.getStart());
        assertEquals(10, range.getEnd());
    }

    @Test
    void testSetters() {
        Range<Integer> range = new Range<>();
        range.setStart(5);
        range.setEnd(15);
        assertEquals(5, range.getStart());
        assertEquals(15, range.getEnd());
    }

    @Test
    void testIsEmpty() {
        Range<Integer> emptyRange = new Range<>();
        assertTrue(emptyRange.isEmpty());

        Range<Integer> nonEmptyRange = new Range<>(1, 10);
        assertFalse(nonEmptyRange.isEmpty());

        Range<Integer> startOnlyRange = new Range<>();
        startOnlyRange.setStart(1);
        assertFalse(startOnlyRange.isEmpty());

        Range<Integer> endOnlyRange = new Range<>();
        endOnlyRange.setEnd(10);
        assertFalse(endOnlyRange.isEmpty());
    }

    @Test
    void testIsSame() {
        Range<Integer> sameRange = new Range<>(5, 5);
        assertTrue(sameRange.isSame());

        Range<Integer> differentRange = new Range<>(1, 10);
        assertFalse(differentRange.isSame());

        Range<Integer> emptyRange = new Range<>();
        assertTrue(emptyRange.isSame());

        Range<Integer> startOnlyRange = new Range<>();
        startOnlyRange.setStart(5);
        assertFalse(startOnlyRange.isSame());

        Range<Integer> endOnlyRange = new Range<>();
        endOnlyRange.setEnd(5);
        assertFalse(endOnlyRange.isSame());
    }

    @Test
    void testWithDifferentTypes() {
        Range<String> stringRange = new Range<>("a", "z");
        assertEquals("a", stringRange.getStart());
        assertEquals("z", stringRange.getEnd());
        assertFalse(stringRange.isEmpty());
        assertFalse(stringRange.isSame());

        LocalDateTime now = LocalDateTime.now();
        Range<LocalDateTime> dateRange = new Range<>(now, now);
        assertEquals(now, dateRange.getStart());
        assertEquals(now, dateRange.getEnd());
        assertFalse(dateRange.isEmpty());
        assertTrue(dateRange.isSame());
    }
}
