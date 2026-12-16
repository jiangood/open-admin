package io.github.jiangood.openadmin.framework.auth;

import cn.hutool.core.thread.ThreadUtil;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.framework.config.security.SecurityHolder;
import io.github.jiangood.openadmin.framework.ratelimit.RateLimit;
import io.github.jiangood.openadmin.util.PasswordTool;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import io.github.jiangood.openadmin.framework.auth.dto.LoginReq;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserRegistry;
import io.github.jiangood.openadmin.framework.config.security.LoginUser;
import io.github.jiangood.openadmin.modules.system.service.SysUserService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.RememberMeServices;
import org.springframework.security.web.authentication.logout.LogoutHandler;
import org.springframework.security.web.authentication.session.SessionAuthenticationException;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.web.bind.annotation.*;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

@Slf4j
@RestController
@RequestMapping("/admin/auth")
@RequiredArgsConstructor
public class AuthController {
    private final SecurityHolder securityHolder;
    private final LoginAttemptService loginAttemptService;
    private final SystemProperties systemProperties;
    private final OnlineUserRegistry onlineUserRegistry;
    private final SysUserService sysUserService;
    private final AuthOperationLogger authOperationLogger;

    @PostMapping("login")
    @RateLimit(count = 10, duration = 60)
    public AjaxResult login(@RequestBody @Valid LoginReq loginRequest, HttpServletRequest request, HttpServletResponse response) {
        long startTime = System.currentTimeMillis();
        String username = loginRequest.getUsername();
        LoginUser loginUser;
        try {
            String password = this.decodeWebPassword(loginRequest.getPassword());

            checkAttempts(username);

            loginUser = authenticate(username, password, request, response);
        } catch (SessionLimitBlockedException e) {
            authOperationLogger.loginFailed(request, username, e.getMessage(), System.currentTimeMillis() - startTime);
            return AuthErrorCode.SESSION_LIMIT_BLOCKED.result(e.getMessage());
        } catch (RuntimeException e) {
            authOperationLogger.loginFailed(request, username, e.getMessage(), System.currentTimeMillis() - startTime);
            throw e;
        }

        authOperationLogger.loginSuccess(request, username, loginUser, System.currentTimeMillis() - startTime);
        return AjaxResult.ok("登录成功");
    }

    private void checkAttempts(String username) {
        int remainingAttempts = loginAttemptService.getRemainingAttempts(username);
        if (remainingAttempts > 0) {
            int maxAttempts = systemProperties.getLoginLockMaxAttempts();
            int failedAttempts = maxAttempts - remainingAttempts;
            long delayMs = 1000L * (1L << Math.min(failedAttempts, 3));
            ThreadUtil.sleep(delayMs);
        }

        boolean locked = loginAttemptService.isAccountLocked(username);
        if (locked) {
            throw AuthErrorCode.ACCOUNT_LOCKED.exception(systemProperties.getLoginLockMinutes());
        }
    }

    private LoginUser authenticate(String username, String password, HttpServletRequest request, HttpServletResponse response) {
        AuthenticationManager authenticationManager = securityHolder.getSharedObject(AuthenticationManager.class);
        SessionAuthenticationStrategy sessionStrategy = securityHolder.getSharedObject(SessionAuthenticationStrategy.class);
        SecurityContextRepository securityContextRepository = securityHolder.getSharedObject(SecurityContextRepository.class);

        Authentication authentication = null;
        try {
            UsernamePasswordAuthenticationToken token = new UsernamePasswordAuthenticationToken(username, password);
            authentication = authenticationManager.authenticate(token);

            sessionStrategy.onAuthentication(authentication, request, response);

            SecurityContextHolder.getContext().setAuthentication(authentication);
            securityContextRepository.saveContext(SecurityContextHolder.getContext(), request, response);
            RememberMeServices rememberMeServices = securityHolder.getSharedObject(RememberMeServices.class);
            if (rememberMeServices != null) {
                rememberMeServices.loginSuccess(request, response, authentication);
            }
            loginAttemptService.onSuccess(username);

            if (authentication.getPrincipal() instanceof LoginUser loginUser) {
                // 必须在会话固定防护替换 sessionId 之后登记，保证拿到最终 sessionId
                onlineUserRegistry.record(request, loginUser);
                sysUserService.updateLastLoginTime(loginUser.getId());
                return loginUser;
            }
            return null;
        } catch (SessionAuthenticationException e) {
            // 账号密码正确，但会话数已达上限且开启了「阻止新登录」，不能误导成密码错误
            if (systemProperties.isMaxSessionsPreventsLogin()) {
                log.warn("登录被阻止，账号在线会话数已达上限: {}", username);
                throw new SessionLimitBlockedException(systemProperties.getConcurrentLoginBlockedMessage());
            }
            throw AuthErrorCode.BAD_CREDENTIALS.exception();
        } catch (AuthenticationException e) {
            loginAttemptService.onFailed(username);
            log.error("登录失败", e);
            throw AuthErrorCode.BAD_CREDENTIALS.exception();
        }
    }

    private String decodeWebPassword(String password) {
        try {
            byte[] data = Base64.getDecoder().decode(password);
            byte[] result = new byte[data.length];
            for (int k = 0; k < data.length; k++) {
                result[k] = (byte)(data[k] - k - 2);
            }
            password = new String(result, StandardCharsets.UTF_8);
        } catch (Exception e) {
            throw AuthErrorCode.PASSWORD_DECODE_FAILED.exception();
        }
        boolean strengthOk = PasswordTool.isStrengthOk(password);
        if (!strengthOk) {
            throw AuthErrorCode.PASSWORD_STRENGTH_INVALID.exception();
        }
        return password;
    }

    @PostMapping("logout")
    public AjaxResult logout(HttpServletRequest request, HttpServletResponse response) {
        long startTime = System.currentTimeMillis();
        // 清理 SecurityContext 之前取出操作者，否则日志里没有用户
        LoginUser loginUser = LoginTool.getUser();
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();

        SecurityContextHolder.clearContext();

        RememberMeServices rememberMeServices = securityHolder.getSharedObject(RememberMeServices.class);
        if (rememberMeServices instanceof LogoutHandler handler) {
            handler.logout(request, response, authentication);
        }

        HttpSession session = request.getSession(false);
        if (session != null) {
            onlineUserRegistry.remove(session.getId());
            session.invalidate();
        }

        authOperationLogger.logout(request, loginUser, System.currentTimeMillis() - startTime);
        return AjaxResult.ok();
    }

    private static class SessionLimitBlockedException extends RuntimeException {
        SessionLimitBlockedException(String message) {
            super(message);
        }
    }
}
