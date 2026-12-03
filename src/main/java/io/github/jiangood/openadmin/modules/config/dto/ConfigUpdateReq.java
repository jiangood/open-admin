package io.github.jiangood.openadmin.modules.config.dto;

import java.util.List;

public record ConfigUpdateReq(List<Item> values) {
    public record Item(String key, Object value) {
    }
}
