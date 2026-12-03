package io.github.jiangood.openadmin.util.range;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class StrRangeTest {
    @Test
    void testConstructorWithNoArgs() {
        StrRange range = new StrRange();
        assertNull(range.getStart());
        assertNull(range.getEnd());
    }

    @Test
    void testConstructorWithValidString() {
        String rangeStr = "a/z";
        StrRange range = new StrRange(rangeStr);
        assertEquals("a", range.getStart());
        assertEquals("z", range.getEnd());
    }

    @Test
    void testConstructorWithEmptyString() {
        String emptyStr = "";
        StrRange range = new StrRange(emptyStr);
        assertNull(range.getStart());
        assertNull(range.getEnd());
    }

    @Test
    void testSetters() {
        StrRange range = new StrRange();
        range.setStart("apple");
        range.setEnd("banana");
        assertEquals("apple", range.getStart());
        assertEquals("banana", range.getEnd());
    }

    @Test
    void testInheritedMethods() {
        StrRange emptyRange = new StrRange();
        assertTrue(emptyRange.isEmpty());

        StrRange sameRange = new StrRange();
        sameRange.setStart("test");
        sameRange.setEnd("test");
        assertTrue(sameRange.isSame());

        StrRange differentRange = new StrRange("a/z");
        assertFalse(differentRange.isSame());
        assertFalse(differentRange.isEmpty());
    }
}
