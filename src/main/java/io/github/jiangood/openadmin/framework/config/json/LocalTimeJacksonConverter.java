package io.github.jiangood.openadmin.framework.config.json;

import org.springframework.boot.jackson.JacksonComponent;

import java.time.LocalDateTime;
import java.time.LocalTime;

@JacksonComponent
public class LocalTimeJacksonConverter extends AbstractLocalDateTimeJacksonConverter<LocalTime> {
    @Override
    protected LocalTime convert(LocalDateTime localDateTime) {
        return localDateTime.toLocalTime();
    }
}
