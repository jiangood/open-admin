package io.github.jiangood.openadmin.framework.dict;

import io.github.jiangood.openadmin.OpenAdminConfiguration;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.AnnotatedBeanDefinition;
import org.springframework.boot.autoconfigure.AutoConfigurationPackages;
import org.springframework.context.annotation.ClassPathScanningCandidateComponentProvider;
import org.springframework.core.type.filter.AnnotationTypeFilter;
import org.springframework.stereotype.Component;
import org.springframework.util.ClassUtils;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

@Slf4j
@Component
public class DictRegistry {
    private final ObjectProvider<BeanFactory> beanFactoryProvider;

    private volatile List<DictItemVO> items;

    public DictRegistry(ObjectProvider<BeanFactory> beanFactoryProvider) {
        this.beanFactoryProvider = beanFactoryProvider;
    }

    public List<DictItemVO> getAllItems() {
        List<DictItemVO> cached = items;
        if (cached == null) {
            synchronized (this) {
                cached = items;
                if (cached == null) {
                    cached = List.copyOf(loadItems());
                    items = cached;
                }
            }
        }
        return cached;
    }

    private List<DictItemVO> loadItems() {
        List<DictItemVO> result = new ArrayList<>();
        for (Class<? extends Enum<?>> enumClass : scan()) {
            DictType dictType = enumClass.getAnnotation(DictType.class);
            if (dictType == null) {
                continue;
            }
            Object[] constants = enumClass.getEnumConstants();
            for (int seq = 0; seq < constants.length; seq++) {
                Enum<?> constant = (Enum<?>) constants[seq];
                DictItemVO vo = new DictItemVO();
                String code = constant.name();
                vo.setId(dictType.code() + "-" + code);
                vo.setTypeCode(dictType.code());
                vo.setCode(code);
                vo.setLabel(getLabel(constant));
                vo.setColor(getColor(constant));
                vo.setSeq(seq);
                vo.setUid(dictType.code() + "-" + code);
                result.add(vo);
            }
        }
        return result;
    }

    List<Class<? extends Enum<?>>> scan() {
        ClassPathScanningCandidateComponentProvider provider =
                new ClassPathScanningCandidateComponentProvider(false) {
                    @Override
                    protected boolean isCandidateComponent(AnnotatedBeanDefinition beanDefinition) {
                        return true;
                    }
                };
        provider.addIncludeFilter(new AnnotationTypeFilter(DictType.class));

        Set<String> classNames = new LinkedHashSet<>();
        for (String basePackage : basePackages()) {
            provider.findCandidateComponents(basePackage)
                    .forEach(bd -> {
                        if (bd.getBeanClassName() != null) {
                            classNames.add(bd.getBeanClassName());
                        }
                    });
        }

        List<Class<? extends Enum<?>>> result = new ArrayList<>();
        for (String className : classNames) {
            try {
                Class<?> clazz = ClassUtils.forName(className, ClassUtils.getDefaultClassLoader());
                if (clazz.isEnum() && clazz.getEnclosingClass() == null) {
                    result.add((Class<? extends Enum<?>>) clazz);
                } else {
                    log.warn("{} 标注了 @DictType 但不是顶层枚举，忽略", className);
                }
            } catch (ClassNotFoundException | LinkageError e) {
                log.warn("扫描 @DictType 枚举失败：{}", className, e);
            }
        }
        result.sort(Comparator.comparing(Class::getName));
        return result;
    }

    private List<String> basePackages() {
        Set<String> packages = new LinkedHashSet<>();
        packages.add(OpenAdminConfiguration.PKG);
        try {
            packages.addAll(AutoConfigurationPackages.get(beanFactoryProvider.getObject()));
        } catch (IllegalStateException e) {
            log.warn("AutoConfigurationPackages 不可用，仅扫描框架基础包 {}", OpenAdminConfiguration.PKG);
        }
        return List.copyOf(packages);
    }

    public static String getLabel(Enum<?> constant) {
        return dictItemOf(constant).label();
    }

    public static String getColor(Enum<?> constant) {
        String color = dictItemOf(constant).color();
        return color.isEmpty() ? null : color;
    }

    private static DictItem dictItemOf(Enum<?> constant) {
        try {
            Field field = constant.getDeclaringClass().getDeclaredField(constant.name());
            DictItem item = field.getAnnotation(DictItem.class);
            if (item == null) {
                throw new IllegalArgumentException(constant.getDeclaringClass().getSimpleName()
                        + "." + constant.name() + " 缺少 @DictItem 注解");
            }
            return item;
        } catch (NoSuchFieldException e) {
            throw new IllegalStateException("读取枚举 @DictItem 失败", e);
        }
    }
}
