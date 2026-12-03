package io.github.jiangood.openadmin.modules.task.perm;

import io.github.jiangood.openadmin.modules.logviewer.perm.LogKeyPermissionProvider;
import io.github.jiangood.openadmin.modules.task.entity.SysTaskLog;
import io.github.jiangood.openadmin.modules.task.repository.SysTaskLogRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

import static io.github.jiangood.openadmin.framework.MessageConst.MSG_FORBIDDEN;

@Slf4j
@Component
@RequiredArgsConstructor
public class TaskLogKeyPermissionProvider implements LogKeyPermissionProvider {
    public static final String KEY_PREFIX = "task";

    private final SysTaskLogRepository taskLogRepository;

    @Override
    public String requiredPermission(String key) {
        if (key == null) {
            return null;
        }
        String prefix = KEY_PREFIX + "/";
        if (!key.startsWith(prefix)) {
            return null;
        }
        String logId = key.substring(prefix.length());
        if (logId.isBlank() || logId.contains("/")) {
            throw new AccessDeniedException(MSG_FORBIDDEN + "：非法的任务日志标识");
        }

        SysTaskLog task = taskLogRepository.findByLogId(logId).orElse(null);
        if (task == null) {
            log.warn("任务日志访问被拒绝，任务记录不存在: {}", logId);
            throw new AccessDeniedException(MSG_FORBIDDEN + "：任务记录不存在");
        }
        String permission = task.getPermission();
        if (permission == null || permission.isBlank()) {
            return LOGIN_REQUIRED;
        }
        return permission;
    }
}
