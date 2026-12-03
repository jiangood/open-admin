package io.github.jiangood.openadmin.modules.config.dto;

import io.github.jiangood.openadmin.util.dto.Option;

import java.util.List;

public record ConfigItemView(
        String key,
        String label,
        String hint,
        String type,
        Object defaultValue,
        Object value,
        boolean overridden,
        boolean secret,
        boolean hasValue,
        Double min,
        Double max,
        List<Option> options,
        String source,
        boolean required,
        boolean allowEmpty
) {
}
