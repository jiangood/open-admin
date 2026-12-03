package io.github.jiangood.openadmin.util;

import cn.hutool.core.util.ArrayUtil;
import io.github.jiangood.openadmin.OpenAdminConfiguration;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ApplicationContext;
import org.springframework.context.ApplicationContextAware;
import org.springframework.context.ApplicationEvent;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.stereotype.Component;

import java.util.*;
import java.util.stream.Collectors;

@Slf4j
@Component
public class SpringTool implements ApplicationContextAware {
    private static final String MSG_CONTEXT_NOT_INIT = "Spring应用上下文未初始化";

    public SpringTool() {
    }

    private static ApplicationContext applicationContext;

    @Override
    public void setApplicationContext(ApplicationContext applicationContext) {
        SpringTool.applicationContext = applicationContext;
    }

    public static String[] getBasePackageNames() {
        return getBasePackageClasses().stream().map(Class::getPackageName).collect(Collectors.toSet()).toArray(String[]::new);
    }

    public static Set<Class<?>> getBasePackageClasses() {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        Set<Class<?>> list = new HashSet<>();
        String[] beanNames = applicationContext.getBeanDefinitionNames();
        for (String beanName : beanNames) {
            Class<?> beanType = applicationContext.getType(beanName);
            if (beanType == null) {
                continue;
            }
            SpringBootApplication springBootAnnotation = beanType.getAnnotation(SpringBootApplication.class);
            if (springBootAnnotation != null) {
                list.add(beanType);
            }
            ComponentScan componentScanAnnotation = beanType.getAnnotation(ComponentScan.class);
            if (componentScanAnnotation != null) {
                Class<?>[] basePackageClasses = componentScanAnnotation.basePackageClasses();
                list.addAll(Arrays.asList(basePackageClasses));
            }
        }
        list.add(OpenAdminConfiguration.class);
        return list;
    }

    @SuppressWarnings("unchecked")
    public static <T> T getBean(String name) {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        return (T) applicationContext.getBean(name);
    }

    public static <T> T getBean(Class<T> clazz) {
        if (applicationContext == null) {
            return null;
        }
        try {
            return applicationContext.getBean(clazz);
        } catch (Exception e) {
            return null;
        }
    }

    public static <T> T getBean(String name, Class<T> clazz) {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        return applicationContext.getBean(name, clazz);
    }

    public static <T> Map<String, T> getBeansOfType(Class<T> type) {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        return applicationContext.getBeansOfType(type);
    }

    public static <T> Collection<String> getBeanNames(Class<T> type) {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        Map<String, T> beansOfType = applicationContext.getBeansOfType(type);
        return beansOfType.keySet();
    }

    public static <T> List<T> getBeans(Class<T> type) {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        Collection<T> values = applicationContext.getBeansOfType(type).values();
        return new ArrayList<>(values);
    }

    public static String[] getBeanNamesForType(Class<?> type) {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        return applicationContext.getBeanNamesForType(type);
    }

    public static String getProperty(String key) {
        if(key == null) throw new NullPointerException("key is null");
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        return applicationContext.getEnvironment().getProperty(key);
    }

    public static String getApplicationName() {
        return getProperty("spring.application.name");
    }

    public static String[] getActiveProfiles() {
        if (null == applicationContext) {
            return new String[0];
        }
        return applicationContext.getEnvironment().getActiveProfiles();
    }

    public static boolean hasProfile(String name) {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        return ArrayUtil.contains(applicationContext.getEnvironment().getActiveProfiles(), name);
    }

    public static void publishEvent(ApplicationEvent event) {
        if (null != applicationContext) {
            applicationContext.publishEvent(event);
        }
    }

    public static void publishEventAsync(ApplicationEvent event) {
        Assert.state(applicationContext != null, 500, MSG_CONTEXT_NOT_INIT);
        ThreadTool.execute(() -> {
            try {
                applicationContext.publishEvent(event);
            } catch (Exception e) {
                log.error("异步发布事件失败: {}", e.getMessage(), e);
            }
        });
    }

    public static void publishEvent(Object event) {
        if (null != applicationContext) {
            applicationContext.publishEvent(event);
        }
    }
}

