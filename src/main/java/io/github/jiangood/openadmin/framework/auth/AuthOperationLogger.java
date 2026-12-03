package io.github.jiangood.openadmin.framework.auth;

import io.github.jiangood.openadmin.framework.config.security.LoginUser;
import io.github.jiangood.openadmin.modules.system.entity.SysLog;
import io.github.jiangood.openadmin.modules.system.service.SysLogService;
import io.github.jiangood.openadmin.util.BrowserFingerprintTool;
import io.github.jiangood.openadmin.util.IpTool;
import jakarta.servlet.http.HttpServletRequest;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.time.ZoneId;

@Slf4j
@Component
@RequiredArgsConstructor
public class AuthOperationLogger {
    static final String OPERATION_LOGIN = "认证-登录";
    static final String OPERATION_LOGIN_FAILED = "认证-登录失败";
    static final String OPERATION_LOGOUT = "认证-登出";
    static final String OPERATION_LOGIN_SESSION_CLEANUP = "认证-登录页清理会话";

    private static final int OPERATION_MAX_LENGTH = 100;
    private static final int USERNAME_MAX_LENGTH = 50;
    private static final int DETAIL_MAX_LENGTH = 500;

    private final SysLogService sysLogService;

    public void loginSuccess(HttpServletRequest request, String account, LoginUser loginUser, long duration) {
        String name = loginUser != null && loginUser.getName() != null ? loginUser.getName() : account;
        SysLog sysLog = base(request, OPERATION_LOGIN, "账号「" + account + "」登录成功", name, duration);
        sysLog.setSuccess(true);
        if (loginUser != null) {
            sysLog.setUserId(loginUser.getId());
        }
        save(sysLog);
    }

    public void loginFailed(HttpServletRequest request, String account, String reason, long duration) {
        String message = reason == null || reason.isBlank() ? "登录失败" : reason;
        SysLog sysLog = base(request, OPERATION_LOGIN_FAILED,
                "账号「" + account + "」登录失败：" + message, account, duration);
        sysLog.setSuccess(false);
        sysLog.setError(message);
        save(sysLog);
    }

    public void loginSessionCleanup(HttpServletRequest request, String userId, String account,
                                    String targetIp, long duration) {
        SysLog sysLog = base(request, OPERATION_LOGIN_SESSION_CLEANUP,
                "账号「" + account + "」在登录页下线会话（IP " + targetIp + "）", account, duration);
        sysLog.setSuccess(true);
        sysLog.setUserId(userId);
        save(sysLog);
    }

    public void logout(HttpServletRequest request, LoginUser loginUser, long duration) {
        if (loginUser == null) {
            return;
        }
        SysLog sysLog = base(request, OPERATION_LOGOUT,
                "账号「" + loginUser.getUsername() + "」退出登录", loginUser.getName(), duration);
        sysLog.setSuccess(true);
        sysLog.setUserId(loginUser.getId());
        save(sysLog);
    }

    private SysLog base(HttpServletRequest request, String operation, String detail,
                        String username, long duration) {
        SysLog sysLog = new SysLog();
        sysLog.setOperation(truncate(operation, OPERATION_MAX_LENGTH));
        sysLog.setDetail(truncate(detail, DETAIL_MAX_LENGTH));
        sysLog.setUsername(truncate(username, USERNAME_MAX_LENGTH));
        sysLog.setIp(IpTool.getIp(request));
        sysLog.setFingerprint(BrowserFingerprintTool.get(request));
        sysLog.setOperationTime(LocalDateTime.now(ZoneId.systemDefault()));
        sysLog.setDuration((int) duration);
        return sysLog;
    }

    private void save(SysLog sysLog) {
        try {
            sysLogService.saveOperationLogAsync(sysLog);
        } catch (Exception e) {
            // 日志失败不能影响登录/登出本身
            log.warn("保存认证操作日志失败: {}", e.getMessage());
        }
    }

    private static String truncate(String value, int maxLength) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        if (trimmed.isEmpty()) {
            return null;
        }
        return trimmed.length() > maxLength ? trimmed.substring(0, maxLength) : trimmed;
    }
}
