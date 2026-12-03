package io.github.jiangood.openadmin.util.annotation;

import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;

import static org.junit.jupiter.api.Assertions.*;

class AnnToolTest {
    static class TestClass {
        @Remark("Test Field")
        private String annotatedField;
        private String nonAnnotatedField;
    }

    @Test
    void testHasAnnWithAnnotatedField() throws NoSuchFieldException {
        Field field = TestClass.class.getDeclaredField("annotatedField");
        boolean hasRemark = AnnTool.hasAnn(field, "Remark");
        assertTrue(hasRemark);

        boolean hasNonExistentAnn = AnnTool.hasAnn(field, "NonExistentAnnotation");
        assertFalse(hasNonExistentAnn);
    }

    @Test
    void testHasAnnWithNonAnnotatedField() throws NoSuchFieldException {
        Field field = TestClass.class.getDeclaredField("nonAnnotatedField");
        boolean hasRemark = AnnTool.hasAnn(field, "Remark");
        assertFalse(hasRemark);
    }
}
