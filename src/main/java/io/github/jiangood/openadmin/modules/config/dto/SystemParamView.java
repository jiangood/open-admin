package io.github.jiangood.openadmin.modules.config.dto;

public record SystemParamView(
        String key,
        String label,
        String value,
        String group
) {
    public static final String GROUP_RUNTIME = "runtime";

    public static final String GROUP_STARTUP = "startup";

    public static final String GROUP_VERSION = "version";
}
