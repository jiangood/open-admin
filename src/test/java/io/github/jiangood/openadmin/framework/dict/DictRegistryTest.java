package io.github.jiangood.openadmin.framework.dict;

import io.github.jiangood.openadmin.framework.enums.ApproveStatus;
import io.github.jiangood.openadmin.framework.enums.FileStatus;
import io.github.jiangood.openadmin.framework.enums.Sex;
import io.github.jiangood.openadmin.framework.enums.YesNo;
import io.github.jiangood.openadmin.modules.system.entity.DataPermType;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.beans.factory.ObjectProvider;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DictRegistryTest {
    @DictType(code = "testStatus", label = "测试状态")
    enum TestStatus {
        @DictItem(label = "待处理", color = "WARNING")
        PENDING,
        @DictItem(label = "已完成")
        DONE
    }

    @DictType(code = "testStatus", label = "测试状态")
    enum NoRemark {
        FOO
    }

    static class TestableDictRegistry extends DictRegistry {
        private final List<Class<? extends Enum<?>>> enums;
        private final AtomicInteger scans;

        TestableDictRegistry(List<Class<? extends Enum<?>>> enums, AtomicInteger scans) {
            super(org.mockito.Mockito.mock(ObjectProvider.class));
            this.enums = enums;
            this.scans = scans;
        }

        @Override
        List<Class<? extends Enum<?>>> scan() {
            scans.incrementAndGet();
            return enums;
        }
    }

    private static ObjectProvider<BeanFactory> failingBeanFactoryProvider() {
        ObjectProvider<BeanFactory> provider = mock(ObjectProvider.class);
        when(provider.getObject()).thenThrow(new IllegalStateException("no AutoConfigurationPackages in unit test"));
        return provider;
    }

    @Test
    void lazyScanLoadsItemsOnceAndCaches() {
        AtomicInteger scans = new AtomicInteger();
        TestableDictRegistry registry = new TestableDictRegistry(List.of(TestStatus.class), scans);

        assertEquals(0, scans.get(), "未调用前不应扫描");
        List<DictItemVO> first = registry.getAllItems();
        List<DictItemVO> second = registry.getAllItems();

        assertSame(first, second);
        assertEquals(1, scans.get());
        assertEquals(2, first.size());
        DictItemVO pending = first.get(0);
        assertEquals("testStatus", pending.getTypeCode());
        assertEquals("PENDING", pending.getCode());
        assertEquals("待处理", pending.getLabel());
        assertEquals("WARNING", pending.getColor());
        assertEquals(0, pending.getSeq());
        assertEquals("testStatus-PENDING", pending.getUid());
        DictItemVO done = first.get(1);
        assertEquals("DONE", done.getCode());
        assertEquals("已完成", done.getLabel());
        assertNull(done.getColor());
        assertEquals(1, done.getSeq());
    }

    @Test
    void lazyScanFailsFastWhenDictItemMissing() {
        TestableDictRegistry registry = new TestableDictRegistry(List.of(NoRemark.class), new AtomicInteger());
        assertThrows(IllegalArgumentException.class, registry::getAllItems);
    }

    @Test
    void scanFindsAllFrameworkEnums() {
        DictRegistry real = new DictRegistry(failingBeanFactoryProvider());
        List<Class<? extends Enum<?>>> result = real.scan();
        assertTrue(result.contains(ApproveStatus.class));
        assertTrue(result.contains(Sex.class));
        assertTrue(result.contains(YesNo.class));
        assertTrue(result.contains(DataPermType.class));
        assertTrue(result.contains(FileStatus.class));
        assertTrue(result.stream().allMatch(Class::isEnum));
    }

    @Test
    void scanExcludesNonEnumDictTypeClasses() {
        DictRegistry real = new DictRegistry(failingBeanFactoryProvider());
        List<Class<? extends Enum<?>>> result = real.scan();
        assertTrue(result.stream().noneMatch(c -> c.getName().contains("NotAnEnumDictType")));
    }

    @Test
    void scanExcludesNestedEnums() {
        DictRegistry real = new DictRegistry(failingBeanFactoryProvider());
        List<Class<? extends Enum<?>>> result = real.scan();
        assertTrue(result.stream().noneMatch(c -> c.getName().contains("$")),
                "嵌套枚举不应被当作字典枚举");
    }
}
