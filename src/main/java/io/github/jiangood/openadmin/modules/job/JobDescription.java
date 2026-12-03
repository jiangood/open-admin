package io.github.jiangood.openadmin.modules.job;

import io.github.jiangood.openadmin.util.field.FieldDescription;

import java.lang.annotation.*;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE})
public @interface JobDescription {
    String key() default "";

    String label();

    FieldDescription[] params() default {};

    Class<? extends JobParamFieldProvider> paramsProvider() default JobParamFieldProvider.class;

    String defaultCron() default "";

    boolean defaultEnabled() default false;

    boolean autoRegister() default true;
}
