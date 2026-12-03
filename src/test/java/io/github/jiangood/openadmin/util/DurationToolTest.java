package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import java.time.Duration;
import static org.junit.jupiter.api.Assertions.*;

class DurationToolTest {
    @Test
    void testFormatWithCompleteDuration() {
        Duration duration = Duration.ofDays(1).plusHours(2).plusMinutes(3).plusSeconds(4);
        String formatted = DurationTool.format(duration);
        assertNotNull(formatted);
        assertEquals("1天2小时3分4秒", formatted);
    }

    @Test
    void testFormatWithOnlyDays() {
        Duration duration = Duration.ofDays(2);
        String formatted = DurationTool.format(duration);
        assertNotNull(formatted);
        assertEquals("2天", formatted);
    }

    @Test
    void testFormatWithOnlyHours() {
        Duration duration = Duration.ofHours(3);
        String formatted = DurationTool.format(duration);
        assertNotNull(formatted);
        assertEquals("3小时", formatted);
    }

    @Test
    void testFormatWithOnlyMinutes() {
        Duration duration = Duration.ofMinutes(4);
        String formatted = DurationTool.format(duration);
        assertNotNull(formatted);
        assertEquals("4分", formatted);
    }

    @Test
    void testFormatWithOnlySeconds() {
        Duration duration = Duration.ofSeconds(5);
        String formatted = DurationTool.format(duration);
        assertNotNull(formatted);
        assertEquals("5秒", formatted);
    }

    @Test
    void testFormatWithHoursAndMinutes() {
        Duration duration = Duration.ofHours(2).plusMinutes(30);
        String formatted = DurationTool.format(duration);
        assertNotNull(formatted);
        assertEquals("2小时30分", formatted);
    }

    @Test
    void testFormatWithMinutesAndSeconds() {
        Duration duration = Duration.ofMinutes(5).plusSeconds(30);
        String formatted = DurationTool.format(duration);
        assertNotNull(formatted);
        assertEquals("5分30秒", formatted);
    }

    @Test
    void testFormatWithZeroDuration() {
        Duration duration = Duration.ZERO;
        String formatted = DurationTool.format(duration);
        assertNotNull(formatted);
        assertEquals("", formatted);
    }

    @Test
    void testFormatWithNull() {
        String formatted = DurationTool.format(null);
        assertNull(formatted);
    }
}
