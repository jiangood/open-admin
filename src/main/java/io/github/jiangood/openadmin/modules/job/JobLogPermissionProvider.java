package io.github.jiangood.openadmin.modules.job;

import io.github.jiangood.openadmin.modules.logviewer.perm.LogKeyPermissionProvider;
import org.springframework.stereotype.Component;

import java.util.Map;

@Component
public class JobLogPermissionProvider implements LogKeyPermissionProvider {
    public static final String KEY_PREFIX = "job";

    @Override
    public Map<String, String> logKeyPermissions() {
        return Map.of(KEY_PREFIX, "job:read");
    }
}
