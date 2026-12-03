package io.github.jiangood.openadmin.modules.logviewer.perm;

import org.springframework.security.access.AccessDeniedException;

import java.util.Collections;
import java.util.Map;

public interface LogKeyPermissionProvider {
    String LOGIN_REQUIRED = "";

    default Map<String, String> logKeyPermissions() {
        return Collections.emptyMap();
    }

    default String requiredPermission(String key) {
        return null;
    }
}
