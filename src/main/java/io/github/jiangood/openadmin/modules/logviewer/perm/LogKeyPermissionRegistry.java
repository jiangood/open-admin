package io.github.jiangood.openadmin.modules.logviewer.perm;

import io.github.jiangood.openadmin.framework.auth.LoginTool;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static io.github.jiangood.openadmin.framework.MessageConst.MSG_FORBIDDEN;

@Slf4j
@Component
public class LogKeyPermissionRegistry {
    private final Map<String, String> prefixPermissions = new HashMap<>();

    private final List<LogKeyPermissionProvider> providers;

    public LogKeyPermissionRegistry(List<LogKeyPermissionProvider> providers) {
        this.providers = providers;
        for (LogKeyPermissionProvider provider : providers) {
            Map<String, String> entries = provider.logKeyPermissions();
            if (entries == null) {
                continue;
            }
            entries.forEach(this::register);
        }
        log.info("日志 key 权限映射已加载: {}", prefixPermissions);
    }

    public void register(String prefix, String permission) {
        if (prefix == null || prefix.isBlank() || permission == null || permission.isBlank()) {
            return;
        }
        prefixPermissions.put(stripSlash(prefix), permission);
    }

    public String resolvePermission(String key) {
        String normalized = stripSlash(key);
        if (normalized == null) {
            return null;
        }
        String matched = null;
        int matchedLength = -1;
        for (Map.Entry<String, String> entry : prefixPermissions.entrySet()) {
            String prefix = entry.getKey();
            if (normalized.equals(prefix) || normalized.startsWith(prefix + "/")) {
                if (prefix.length() > matchedLength) {
                    matched = entry.getValue();
                    matchedLength = prefix.length();
                }
            }
        }
        return matched;
    }

    public void checkPermission(String key) {
        String normalized = stripSlash(key);
        if (normalized == null) {
            throw new AccessDeniedException(MSG_FORBIDDEN + "：未配置该日志的查看权限");
        }

        for (LogKeyPermissionProvider provider : providers) {
            String dynamic = provider.requiredPermission(normalized);
            if (dynamic != null) {
                if (LogKeyPermissionProvider.LOGIN_REQUIRED.equals(dynamic)) {
                    assertAuthenticated();
                } else {
                    assertHasPermission(dynamic);
                }
                return;
            }
        }

        String permission = resolvePermission(normalized);
        if (permission == null) {
            log.warn("日志 key 未注册权限，拒绝访问: {}", key);
            throw new AccessDeniedException(MSG_FORBIDDEN + "：未配置该日志的查看权限");
        }
        assertHasPermission(permission);
    }

    private void assertAuthenticated() {
        if (LoginTool.getPermissions() == null) {
            throw new AccessDeniedException(MSG_FORBIDDEN);
        }
    }

    private void assertHasPermission(String permission) {
        if (permission == null || permission.isBlank()) {
            throw new AccessDeniedException(MSG_FORBIDDEN);
        }
        List<String> permissions = LoginTool.getPermissions();
        if (permissions == null) {
            throw new AccessDeniedException(MSG_FORBIDDEN + "：" + permission);
        }
        if (permissions.contains("*") || permissions.contains(permission)) {
            return;
        }
        throw new AccessDeniedException(MSG_FORBIDDEN + "：" + permission);
    }

    private static String stripSlash(String value) {
        if (value == null) {
            return null;
        }
        String result = value.trim();
        while (result.startsWith("/")) {
            result = result.substring(1);
        }
        return result;
    }
}
