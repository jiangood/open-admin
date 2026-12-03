package io.github.jiangood.openadmin.framework.spi;

import io.github.jiangood.openadmin.framework.config.dynamic.ConfigGroup;

import java.util.List;

public interface ConfigProvider {
    List<ConfigGroup> define();

    default List<String> deprecatedKeys() {
        return List.of();
    }
}
