package io.github.jiangood.openadmin.framework.config.dynamic;

import io.github.jiangood.openadmin.util.dto.Option;

import java.util.List;
import java.util.function.Supplier;

public final class Configs {
    private Configs() {
    }

    public static ConfigGroup group(String code, String label, int seq) {
        return new ConfigGroup(code, label, null, seq);
    }

    public static ConfigSpec bool(String key, String label) {
        return spec(key, label, ConfigType.BOOL);
    }

    public static ConfigSpec integer(String key, String label) {
        return spec(key, label, ConfigType.INT);
    }

    public static ConfigSpec decimal(String key, String label) {
        return spec(key, label, ConfigType.FLOAT);
    }

    public static ConfigSpec string(String key, String label) {
        return spec(key, label, ConfigType.STRING);
    }

    public static ConfigSpec text(String key, String label) {
        return spec(key, label, ConfigType.TEXT);
    }

    public static ConfigSpec time(String key, String label) {
        return spec(key, label, ConfigType.TIME);
    }

    public static ConfigSpec list(String key, String label) {
        return spec(key, label, ConfigType.LIST);
    }

    public static ConfigSpec proxyUrl(String key, String label) {
        return spec(key, label, ConfigType.PROXY);
    }

    public static ConfigSpec select(String key, String label, List<Option> options) {
        return spec(key, label, ConfigType.SELECT).options(options);
    }

    public static ConfigSpec select(String key, String label, Supplier<List<Option>> optionsSupplier) {
        return spec(key, label, ConfigType.SELECT).options(optionsSupplier);
    }

    public static ConfigSpec select(String key, String label, Option... options) {
        return select(key, label, List.of(options));
    }

    private static ConfigSpec spec(String key, String label, ConfigType type) {
        return new ConfigSpec(key, label, type, null, "", null, null, List.of(), false, false, false, false);
    }
}
