package io.github.jiangood.openadmin.util.annotation;

import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.lang.reflect.Method;

import static org.junit.jupiter.api.Assertions.*;

class RemarkToolTest {
    @Remark("Test Class")
    static class TestClass {
        @Remark("Test Field")
        private String testField;

        @Remark("Test Method")
        public void testMethod() {
        }
    }

    enum TestEnum {
        @Remark("Enum Value 1")
        VALUE1,
        @Remark("Enum Value 2")
        VALUE2
    }

    @Test
    void testGetRemarkWithField() throws NoSuchFieldException {
        Field field = TestClass.class.getDeclaredField("testField");
        String remark = RemarkTool.getRemark(field);
        assertEquals("Test Field", remark);

        Field nullField = null;
        assertNull(RemarkTool.getRemark(nullField));
    }

    @Test
    void testGetRemarkWithClass() {
        String remark = RemarkTool.getRemark(TestClass.class);
        assertEquals("Test Class", remark);

        Class<?> nullClass = null;
        assertNull(RemarkTool.getRemark(nullClass));
    }

    @Test
    void testGetRemarkWithEnum() {
        String remark1 = RemarkTool.getRemark(TestEnum.VALUE1);
        assertEquals("Enum Value 1", remark1);

        String remark2 = RemarkTool.getRemark(TestEnum.VALUE2);
        assertEquals("Enum Value 2", remark2);

        TestEnum nullEnum = null;
        assertNull(RemarkTool.getRemark(nullEnum));
    }

    @Test
    void testGetRemarkWithMethod() throws NoSuchMethodException {
        Method method = TestClass.class.getDeclaredMethod("testMethod");
        String remark = RemarkTool.getRemark(method);
        assertEquals("Test Method", remark);

        Method nullMethod = null;
        assertNull(RemarkTool.getRemark(nullMethod));
    }
}
