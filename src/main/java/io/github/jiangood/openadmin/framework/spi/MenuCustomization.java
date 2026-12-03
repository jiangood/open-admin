package io.github.jiangood.openadmin.framework.spi;

import io.github.jiangood.openadmin.framework.config.MenuDefinition;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class MenuCustomization {
    private final List<MenuDefinition> menus;
    private final Map<String, MenuOverride> overrides = new LinkedHashMap<>();
    private final List<RelativeMove> moves = new ArrayList<>();
    private final Set<String> hidden = new LinkedHashSet<>();

    public MenuCustomization(Collection<MenuDefinition> menus) {
        this.menus = List.copyOf(menus);
    }

    public MenuCustomization rename(String id, String name) {
        return put(id, name, null, null);
    }

    public MenuCustomization moveTo(String id, String pid) {
        return put(id, null, pid, null);
    }

    public MenuCustomization moveToRoot(String id) {
        return put(id, null, "", null);
    }

    public MenuCustomization order(String id, int seq) {
        return put(id, null, null, seq);
    }

    public MenuCustomization moveBefore(String id, String targetId) {
        moves.add(new RelativeMove(requireId(id), requireId(targetId), true));
        return this;
    }

    public MenuCustomization moveAfter(String id, String targetId) {
        moves.add(new RelativeMove(requireId(id), requireId(targetId), false));
        return this;
    }

    public MenuCustomization hide(String id) {
        hidden.add(requireId(id));
        return this;
    }

    public String dump() {
        StringBuilder sb = new StringBuilder("菜单:\n");
        Set<String> visited = new HashSet<>();
        List<MenuDefinition> roots = new ArrayList<>();
        Map<String, List<MenuDefinition>> children = new LinkedHashMap<>();
        Set<String> ids = new HashSet<>();

        for (MenuDefinition menu : menus) {
            ids.add(menu.getId());
        }
        for (MenuDefinition menu : menus) {
            String pid = blankToNull(menu.getPid());
            if (pid == null || !ids.contains(pid)) {
                roots.add(menu);
            } else {
                children.computeIfAbsent(pid, k -> new ArrayList<>()).add(menu);
            }
        }

        for (MenuDefinition root : roots) {
            dumpNode(root, 0, children, visited, sb);
        }
        for (MenuDefinition menu : menus) {
            if (!visited.contains(menu.getId())) {
                sb.append("[孤立/循环]");
                dumpNode(menu, 0, children, visited, sb);
            }
        }

        if (overrides.isEmpty() && moves.isEmpty() && hidden.isEmpty()) {
            return sb.toString();
        }

        sb.append("待应用:\n");
        for (MenuOverride override : overrides.values()) {
            sb.append("  覆盖 ").append(override.id());
            if (override.name() != null) {
                sb.append(" name=").append(override.name());
            }
            if (override.pid() != null) {
                sb.append(" pid=").append(override.pid().isEmpty() ? "<根>" : override.pid());
            }
            if (override.seq() != null) {
                sb.append(" seq=").append(override.seq());
            }
            sb.append('\n');
        }
        for (RelativeMove move : moves) {
            sb.append("  ").append(move.id())
                    .append(" 移动到 ").append(move.targetId())
                    .append(move.before() ? " 之前" : " 之后")
                    .append('\n');
        }
        if (!hidden.isEmpty()) {
            sb.append("  隐藏 ").append(hidden).append('\n');
        }
        return sb.toString();
    }

    private static void dumpNode(MenuDefinition menu, int depth,
                                 Map<String, List<MenuDefinition>> children,
                                 Set<String> visited, StringBuilder sb) {
        sb.append("  ".repeat(depth)).append("- ")
                .append(menu.getName() == null ? "" : menu.getName())
                .append(" [").append(menu.getId()).append("]")
                .append(" seq=").append(menu.getSeq());
        if (menu.isDivider()) {
            sb.append(" [分隔线]");
        }
        if (menu.getPath() != null && !menu.getPath().isBlank()) {
            sb.append(' ').append(menu.getPath());
        }
        sb.append('\n');

        if (!visited.add(menu.getId())) {
            return;
        }
        for (MenuDefinition child : children.getOrDefault(menu.getId(), List.of())) {
            dumpNode(child, depth + 1, children, visited, sb);
        }
    }

    public Collection<MenuOverride> getOverrides() {
        return List.copyOf(overrides.values());
    }

    public List<RelativeMove> getMoves() {
        return List.copyOf(moves);
    }

    public Set<String> getHidden() {
        return Collections.unmodifiableSet(hidden);
    }

    private MenuCustomization put(String id, String name, String pid, Integer seq) {
        requireId(id);
        overrides.merge(id, new MenuOverride(id, name, pid, seq), MenuOverride::merge);
        return this;
    }

    private static String requireId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("菜单 id 不能为空");
        }
        return id;
    }

    private static String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value;
    }

    public record RelativeMove(String id, String targetId, boolean before) {
    }
}
