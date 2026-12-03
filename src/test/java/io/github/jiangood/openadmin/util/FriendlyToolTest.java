package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import java.time.LocalDateTime;
import static org.junit.jupiter.api.Assertions.*;

class FriendlyToolTest {
    @Test
    void testGetPercentage() {
        String percentage = FriendlyTool.getPercentage(0.85, 1);
        assertNotNull(percentage);
        assertEquals("85.0%", percentage);

        percentage = FriendlyTool.getPercentage(0.5, 2);
        assertNotNull(percentage);
        assertEquals("50.00%", percentage);

        percentage = FriendlyTool.getPercentage(1.0, 0);
        assertNotNull(percentage);
        assertEquals("100%", percentage);

        percentage = FriendlyTool.getPercentage(0.0, 1);
        assertNotNull(percentage);
        assertEquals("0.0%", percentage);
    }

    @Test
    void testGetBoolean() {
        assertEquals("是", FriendlyTool.getBoolean(true));
        assertEquals("否", FriendlyTool.getBoolean(false));
    }

    @Test
    void testGetIconBoolean() {
        assertEquals("✓", FriendlyTool.getIconBoolean(true));
        assertEquals("✗", FriendlyTool.getIconBoolean(false));
    }

    @Test
    void testGetDataSize() {
        String dataSize = FriendlyTool.getDataSize(1024);
        assertNotNull(dataSize);
        assertTrue(dataSize.contains("1"));

        dataSize = FriendlyTool.getDataSize(1024 * 1024);
        assertNotNull(dataSize);
        assertTrue(dataSize.contains("1"));

        dataSize = FriendlyTool.getDataSize(0);
        assertNotNull(dataSize);
    }

    @Test
    void testGetPastTime() {
        assertThrows(IllegalArgumentException.class, () -> {
            FriendlyTool.getPastTime(null);
        });

        LocalDateTime now = LocalDateTime.now();
        String pastTime = FriendlyTool.getPastTime(now);
        assertNotNull(pastTime);

        LocalDateTime oneMinuteAgo = LocalDateTime.now().minusMinutes(1);
        pastTime = FriendlyTool.getPastTime(oneMinuteAgo);
        assertNotNull(pastTime);

        LocalDateTime oneHourAgo = LocalDateTime.now().minusHours(1);
        pastTime = FriendlyTool.getPastTime(oneHourAgo);
        assertNotNull(pastTime);

        LocalDateTime oneDayAgo = LocalDateTime.now().minusDays(1);
        pastTime = FriendlyTool.getPastTime(oneDayAgo);
        assertNotNull(pastTime);
    }

    @Test
    void testGetTimeDiffWithDates() {
        LocalDateTime startTime = LocalDateTime.now();
        LocalDateTime endTime = startTime.plusSeconds(1);
        String timeDiff = FriendlyTool.getTimeDiff(startTime, endTime);
        assertNotNull(timeDiff);

        timeDiff = FriendlyTool.getTimeDiff(endTime, startTime);
        assertNotNull(timeDiff);
        assertEquals("时间错误", timeDiff);
    }

    @Test
    void testGetTimeDiffWithLongs() {
        long startTime = System.currentTimeMillis();
        long endTime = startTime + 1000;
        String timeDiff = FriendlyTool.getTimeDiff(startTime, endTime);
        assertNotNull(timeDiff);

        timeDiff = FriendlyTool.getTimeDiff(endTime, startTime);
        assertNotNull(timeDiff);
        assertEquals("时间错误", timeDiff);
    }
}
