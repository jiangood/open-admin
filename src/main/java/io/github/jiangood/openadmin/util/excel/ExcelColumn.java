package io.github.jiangood.openadmin.util.excel;

import java.lang.annotation.*;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.FIELD})
public @interface ExcelColumn {
    String value();

    int seq() default Integer.MAX_VALUE;
}
