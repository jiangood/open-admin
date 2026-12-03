package io.github.jiangood.openadmin.framework.config;

import lombok.Data;

import java.util.ArrayList;
import java.util.List;

@Data
public class MenuDefinition {
    public static final String TYPE_DIVIDER = "divider";

    private String id;

    private String pid;

    private String name;

    private String icon;

    private String path;

    private int seq;

    private List<PermDefinition> perms = new ArrayList<>();

    private String messageCountUrl;

    private String type;

    public boolean isDivider() {
        return TYPE_DIVIDER.equals(type);
    }

    @Data
    public static class PermDefinition {
        private String name;
        private String code;
    }

    public List<String> getPermNames() {
        return perms.stream().map(PermDefinition::getName).toList();
    }

    public List<String> getPermCodes() {
        String prefix = resolvedPermPrefix();
        return perms.stream().map(p -> {
            if (prefix == null) return p.getCode();
            if (p.getCode() != null && p.getCode().contains(":")) return p.getCode();
            return prefix + ":" + p.getCode();
        }).toList();
    }

    private String resolvedPermPrefix() {
        return id;
    }
}
