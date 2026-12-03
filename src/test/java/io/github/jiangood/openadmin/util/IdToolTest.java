package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class IdToolTest {
    @Test
    void testUuidV7() {
        String uuid1 = IdTool.uuidV7();
        assertNotNull(uuid1);
        assertFalse(uuid1.isEmpty());

        assertFalse(uuid1.contains("-"));

        assertEquals(32, uuid1.length());

        String uuid2 = IdTool.uuidV7();
        String uuid3 = IdTool.uuidV7();

        assertNotNull(uuid2);
        assertNotNull(uuid3);
        assertNotEquals(uuid1, uuid2, "多次生成的UUID应该不同");
        assertNotEquals(uuid2, uuid3, "多次生成的UUID应该不同");
        assertNotEquals(uuid1, uuid3, "多次生成的UUID应该不同");

        assertTrue(uuid1.matches("[0-9a-fA-F]{32}"), "UUID应该由32个十六进制字符组成");
        assertTrue(uuid2.matches("[0-9a-fA-F]{32}"), "UUID应该由32个十六进制字符组成");
        assertTrue(uuid3.matches("[0-9a-fA-F]{32}"), "UUID应该由32个十六进制字符组成");
    }

    @Test
    void testUuidV7Performance() {
        int count = 100;
        String[] uuids = new String[count];

        long startTime = System.currentTimeMillis();
        for (int i = 0; i < count; i++) {
            uuids[i] = IdTool.uuidV7();
        }
        long endTime = System.currentTimeMillis();

        for (int i = 0; i < count; i++) {
            assertNotNull(uuids[i], "生成的UUID不应为null");
            assertFalse(uuids[i].isEmpty(), "生成的UUID不应为空");
            assertEquals(32, uuids[i].length(), "UUID长度应为32位");
        }

        for (int i = 0; i < count; i++) {
            for (int j = i + 1; j < count; j++) {
                assertNotEquals(uuids[i], uuids[j], "UUID应该是唯一的");
            }
        }

        long duration = endTime - startTime;
        assertTrue(duration < 1000, "生成100个UUID应该在1秒内完成，实际耗时: " + duration + "ms");
    }
}
