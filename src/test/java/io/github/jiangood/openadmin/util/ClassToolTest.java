package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import java.io.IOException;
import java.util.Set;
import static org.junit.jupiter.api.Assertions.*;

class ClassToolTest {
    static class TestSuperClass {
    }

    static class TestSubClass1 extends TestSuperClass {
    }

    static class TestSubClass2 extends TestSuperClass {
    }

    static class TestNonSubClass {
    }

    @Test
    void testScanPackageBySuper() throws IOException, ClassNotFoundException {
        Set<Class<TestSuperClass>> result = ClassTool.scanPackageBySuper(
                "io.github.jiangood.openadmin.util", TestSuperClass.class
        );

        assertNotNull(result);
        boolean hasSubClass1 = false;
        boolean hasSubClass2 = false;
        for (Class<TestSuperClass> cls : result) {
            if (TestSubClass1.class.isAssignableFrom(cls)) {
                hasSubClass1 = true;
            } else if (TestSubClass2.class.isAssignableFrom(cls)) {
                hasSubClass2 = true;
            }
        }
        assertTrue(hasSubClass1);
        assertTrue(hasSubClass2);
        boolean hasNonSubClass = false;
        for (Class<TestSuperClass> cls : result) {
            if (TestNonSubClass.class.isAssignableFrom(cls)) {
                hasNonSubClass = true;
                break;
            }
        }
        assertFalse(hasNonSubClass);
    }

    @Test
    void testScanPackageBySuperWithNonExistentPackage() throws IOException, ClassNotFoundException {
        Set<Class<TestSuperClass>> result = ClassTool.scanPackageBySuper("non.existent.package", TestSuperClass.class);
        assertNotNull(result);
        assertTrue(result.isEmpty());
    }
}
