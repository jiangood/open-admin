package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class NumberToolTest {
    @Test
    void testFormatNumber() {
        assertEquals("123.46", NumberTool.formatNumber(123.456, 2));
        assertEquals("123", NumberTool.formatNumber(123.456, 0));
        assertEquals("123.456", NumberTool.formatNumber(123.456, 3));

        assertEquals("-123.46", NumberTool.formatNumber(-123.456, 2));
        assertEquals("-123", NumberTool.formatNumber(-123.456, 0));

        assertEquals("0", NumberTool.formatNumber(0, 2));
        assertEquals("0", NumberTool.formatNumber(0.0, 2));
        assertEquals("0", NumberTool.formatNumber(0.000, 3));

        assertEquals("123", NumberTool.formatNumber(123.000, 2));
        assertEquals("123.5", NumberTool.formatNumber(123.500, 2));

        assertEquals("123", NumberTool.formatNumber(123.456, 0));
        assertEquals("124", NumberTool.formatNumber(123.556, 0));

        assertEquals("123.456789", NumberTool.formatNumber(123.456789, 6));

        assertEquals("123.46", NumberTool.formatNumber(123.455, 2));
        assertEquals("123.45", NumberTool.formatNumber(123.454, 2));

        assertThrows(IllegalArgumentException.class, () -> {
            NumberTool.formatNumber(123.456, -1);
        });
    }

    @Test
    void testTryGetNumber() {
        Number result1 = NumberTool.tryGetNumber("123");
        assertNotNull(result1);
        assertTrue(result1 instanceof Integer);
        assertEquals(123, result1.intValue());

        Number result2 = NumberTool.tryGetNumber("123.45");
        assertNotNull(result2);
        assertTrue(result2 instanceof Float);
        assertEquals(123.45f, result2.floatValue(), 0.001);

        assertNull(NumberTool.tryGetNumber("test"));
        assertNull(NumberTool.tryGetNumber("123a"));
        assertNull(NumberTool.tryGetNumber("a123"));

        assertNull(NumberTool.tryGetNumber(""));

        assertNull(NumberTool.tryGetNumber(null));

        Number result3 = NumberTool.tryGetNumber("-123");
        assertNotNull(result3);
        assertTrue(result3 instanceof Integer);
        assertEquals(-123, result3.intValue());

        Number result4 = NumberTool.tryGetNumber("-123.45");
        assertNotNull(result4);
        assertTrue(result4 instanceof Float);
        assertEquals(-123.45f, result4.floatValue(), 0.001);

        Number result5 = NumberTool.tryGetNumber("0");
        assertNotNull(result5);
        assertTrue(result5 instanceof Integer);
        assertEquals(0, result5.intValue());

        Number result6 = NumberTool.tryGetNumber("0.0");
        assertNotNull(result6);
        assertTrue(result6 instanceof Float);
        assertEquals(0.0f, result6.floatValue(), 0.001);
    }
}
