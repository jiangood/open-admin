package io.github.jiangood.openadmin.framework.config.dynamic;

import io.github.jiangood.openadmin.util.dto.Option;

import java.util.List;
import java.util.function.Supplier;

public record ConfigSpec(
        String key,
        String label,
        ConfigType type,
        Object defaultValue,
        String hint,
        Double min,
        Double max,
        List<Option> options,
        boolean secret,
        boolean publicVisible,
        boolean required,
        boolean hidden,
        Supplier<List<Option>> optionsSupplier,
        boolean allowEmptyValue
) {
    public ConfigSpec {
        type = type == null ? ConfigType.STRING : type;
        hint = hint == null ? "" : hint;
        options = options == null ? List.of() : List.copyOf(options);
    }

    public ConfigSpec(String key, String label, ConfigType type, Object defaultValue, String hint,
                      Double min, Double max, List<Option> options, boolean secret,
                      boolean publicVisible, boolean required) {
        this(key, label, type, defaultValue, hint, min, max, options, secret, publicVisible, required,
                false, null, false);
    }

    public ConfigSpec(String key, String label, ConfigType type, Object defaultValue, String hint,
                      Double min, Double max, List<Option> options, boolean secret,
                      boolean publicVisible, boolean required, boolean hidden) {
        this(key, label, type, defaultValue, hint, min, max, options, secret, publicVisible, required,
                hidden, null, false);
    }

    public ConfigSpec defaultValue(Object value) {
        return new ConfigSpec(key, label, type, value, hint, min, max, options, secret, publicVisible, required, hidden,
                optionsSupplier, allowEmptyValue);
    }

    public ConfigSpec hint(String value) {
        return new ConfigSpec(key, label, type, defaultValue, value, min, max, options, secret, publicVisible, required,
                hidden, optionsSupplier, allowEmptyValue);
    }

    public ConfigSpec min(double value) {
        return new ConfigSpec(key, label, type, defaultValue, hint, value, max, options, secret, publicVisible, required,
                hidden, optionsSupplier, allowEmptyValue);
    }

    public ConfigSpec max(double value) {
        return new ConfigSpec(key, label, type, defaultValue, hint, min, value, options, secret, publicVisible, required,
                hidden, optionsSupplier, allowEmptyValue);
    }

    public ConfigSpec options(List<Option> value) {
        return new ConfigSpec(key, label, type, defaultValue, hint, min, max, value, secret, publicVisible, required,
                hidden, null, allowEmptyValue);
    }

    public ConfigSpec options(Supplier<List<Option>> value) {
        return new ConfigSpec(key, label, type, defaultValue, hint, min, max, List.of(), secret, publicVisible,
                required, hidden, value, allowEmptyValue);
    }

    public ConfigSpec allowEmpty() {
        return new ConfigSpec(key, label, type, defaultValue, hint, min, max, options, secret, publicVisible, required,
                hidden, optionsSupplier, true);
    }

    public ConfigSpec asSecret() {
        return new ConfigSpec(key, label, type, defaultValue, hint, min, max, options, true, publicVisible, required,
                hidden, optionsSupplier, allowEmptyValue);
    }

    public ConfigSpec asPublic() {
        return new ConfigSpec(key, label, type, defaultValue, hint, min, max, options, secret, true, required,
                hidden, optionsSupplier, allowEmptyValue);
    }

    public ConfigSpec asRequired() {
        return new ConfigSpec(key, label, type, defaultValue, hint, min, max, options, secret, publicVisible, true,
                hidden, optionsSupplier, allowEmptyValue);
    }

    public ConfigSpec asHidden() {
        return new ConfigSpec(key, label, type, defaultValue, hint, min, max, options, secret, publicVisible, required,
                true, optionsSupplier, allowEmptyValue);
    }

    public boolean dynamicOptions() {
        return optionsSupplier != null;
    }
}
