package io.github.jiangood.openadmin.util.field;

import java.lang.annotation.*;

@Target({ElementType.PARAMETER, ElementType.FIELD, ElementType.ANNOTATION_TYPE})

@Retention(RetentionPolicy.RUNTIME)
@Inherited
@Documented
public @interface FieldDescription {
    String name() default "";

    boolean required() default true;

    String label();

    String placeholder() default "";

    int len() default -1;

    String defaultValue() default "";

    ValueType type() default ValueType.STRING;
}
