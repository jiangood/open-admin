package io.github.jiangood.openadmin.framework.auth;

import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.util.BusinessException;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import lombok.Getter;

@Getter
public enum AuthErrorCode {
    UNAUTHORIZED(401, "登录已过期，请重新登录"),

    BAD_CREDENTIALS(10001, "账号或密码错误"),

    ACCOUNT_LOCKED(10002, "账户已被锁定，请%d分钟后再试"),

    PASSWORD_DECODE_FAILED(10003, "密码解析失败"),

    PASSWORD_STRENGTH_INVALID(10004, "密码强度不够，请联系管理员重置"),

    SESSION_LIMIT_BLOCKED(10005, null),

    TICKET_EXPIRED(10006, "登录验证已过期，请重新输入密码"),

    TICKET_CREATE_FAILED(10007, "无法签发登录清理票据"),

    SESSION_ALREADY_OFFLINE(10008, "该登录设备已下线"),

    SESSION_NOT_OWNED(10009, "无权操作该登录设备");

    private final int code;

    private final String message;

    AuthErrorCode(int code, String message) {
        this.code = code;
        this.message = message;
    }

    public BusinessException exception(Object... args) {
        if (message == null) {
            throw new IllegalStateException(name() + " 的提示文案由配置提供，不能直接构造业务异常");
        }
        return new BusinessException(code, args.length == 0 ? message : String.format(message, args));
    }

    public AjaxResult result() {
        return AjaxResult.err(code, message);
    }

    public AjaxResult result(String message) {
        return AjaxResult.err(code, message);
    }

    public static AjaxResult kickedOut(SystemProperties properties) {
        return UNAUTHORIZED.result(properties.getConcurrentLoginMessage());
    }
}
