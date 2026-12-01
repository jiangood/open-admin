package io.github.jiangood.openadmin.framework.config.security;

import io.github.jiangood.openadmin.framework.auth.AuthErrorCode;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.util.ResponseTool;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.session.SessionInformationExpiredEvent;
import org.springframework.security.web.session.SessionInformationExpiredStrategy;

import java.io.IOException;

/**
 * 会话被并发登录顶下线时的响应策略。
 * <p>
 * Spring Security 默认策略（{@code ConcurrentSessionFilter$ResponseBodySessionInformationExpiredStrategy}）
 * 不设置状态码，直接以 HTTP 200 + 纯文本返回，前端 {@code HttpClient} 无法识别为登录失效，导致静默失败。
 * 这里改为与框架其它 401 一致：HTTP 401 + {@link AjaxResult} JSON，
 * 前端据此广播 {@code loginExpired} 并直接展示响应 message（由 {@code sys.concurrent-login-message} 配置）。
 */
@RequiredArgsConstructor
public class ConcurrentSessionExpiredStrategy implements SessionInformationExpiredStrategy {

    private final SystemProperties systemProperties;

    @Override
    public void onExpiredSessionDetected(SessionInformationExpiredEvent event) throws IOException {
        HttpServletResponse response = event.getResponse();

        // 被顶下线的会话立即销毁：避免应用重启时 Tomcat 把已失效会话落盘、随后又被恢复
        HttpSession session = event.getRequest().getSession(false);
        if (session != null) {
            session.invalidate();
        }

        // ResponseTool 只写 body 与 Content-Type，状态码必须在此显式设置
        response.setStatus(HttpStatus.UNAUTHORIZED.value());

        AjaxResult result = AuthErrorCode.kickedOut(systemProperties);
        ResponseTool.response(response, result);
    }
}
