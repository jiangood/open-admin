package io.github.jiangood.openadmin.framework.config.json;

import org.springframework.boot.jackson.JacksonComponent;

import java.time.LocalDate;
import java.time.LocalDateTime;

@JacksonComponent
public class LocalDateJacksonConverter extends AbstractLocalDateTimeJacksonConverter<LocalDate> {
    @Override
    protected LocalDate convert(LocalDateTime localDateTime) {
        return localDateTime.toLocalDate();
    }
}
