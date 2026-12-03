package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AssertTest {
    @Test
    void testStateWhenTrue() {
        assertDoesNotThrow(() -> Assert.state(true, 200, "测试成功"));
    }

    @Test
    void testStateWhenFalse() {
        int expectedCode = 400;
        String expectedMsg = "测试失败";

        BusinessException exception = assertThrows(BusinessException.class, () ->
            Assert.state(false, expectedCode, expectedMsg)
        );

        assertEquals(expectedMsg, exception.getMessage());
        assertEquals(expectedCode, exception.getCode());
    }
}
