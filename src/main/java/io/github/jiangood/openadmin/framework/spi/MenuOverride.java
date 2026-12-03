package io.github.jiangood.openadmin.framework.spi;

import java.util.Objects;

public record MenuOverride(String id, String name, String pid, Integer seq) {
    public MenuOverride {
        Objects.requireNonNull(id, "菜单 id 不能为空");
    }

    MenuOverride merge(MenuOverride other) {
        return new MenuOverride(id,
                other.name != null ? other.name : name,
                other.pid != null ? other.pid : pid,
                other.seq != null ? other.seq : seq);
    }
}
