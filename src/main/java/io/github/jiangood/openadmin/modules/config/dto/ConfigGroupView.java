package io.github.jiangood.openadmin.modules.config.dto;

import java.util.List;

public record ConfigGroupView(
        String code,
        String label,
        String description,
        List<ConfigItemView> items
) {
}
