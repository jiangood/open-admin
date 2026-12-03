package io.github.jiangood.openadmin.util;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class VersionToolTest {
    @Test
    void frameworkVersionShouldResolve() {
        String v = VersionTool.getFrameworkVersion();
        assertFalse(v == null || v.isBlank(), "框架版本应可解析，实际为空");
        assertTrue(v.matches("\\d+\\.\\d+.*"), "框架版本应为数字版本号，实际：" + v);
    }

    @Test
    void frameworkVersionShouldBeCached() {
        assertEquals(VersionTool.getFrameworkVersion(), VersionTool.getFrameworkVersion());
    }

    @Test
    void applicationVersionShouldNotThrow() {
        String v = VersionTool.getApplicationVersion();
        assertTrue(v == null || !v.isBlank());
    }
}
