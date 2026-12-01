package io.github.jiangood.openadmin.framework.auth;

import cn.hutool.core.thread.ThreadUtil;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.framework.config.security.SecurityHolder;
import io.github.jiangood.openadmin.framework.ratelimit.RateLimit;
import io.github.jiangood.openadmin.util.IpTool;
import io.github.jiangood.openadmin.util.PasswordTool;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import io.github.jiangood.openadmin.framework.auth.dto.LoginReq;
import io.github.jiangood.openadmin.framework.auth.dto.LoginSessionKickReq;
import io.github.jiangood.openadmin.framework.auth.dto.LoginSessionTicketReq;
import io.github.jiangood.openadmin.framework.auth.dto.LoginSessionVO;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUser;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserRegistry;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserService;
import io.github.jiangood.openadmin.framework.config.security.LoginUser;
import io.github.jiangood.openadmin.modules.system.service.SysUserService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import jakarta.validation.Valid;
import lombok.Getter;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.session.SessionAuthenticationException;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.web.bind.annotation.*;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.List;
import java.util.Objects;

@Slf4j
@RestController
@RequestMapping("/admin/auth")
@RequiredArgsConstructor
public class AuthController {

    private final SecurityHolder securityHolder;
    private final LoginAttemptService loginAttemptService;
    private final SystemProperties systemProperties;
    private final OnlineUserRegistry onlineUserRegistry;
    private final OnlineUserService onlineUserService;
    private final LoginSessionCleanupTicketService loginSessionCleanupTicketService;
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
            // 密码已验证通过，data 为清理票据，登录页据此打开「清理登录设备」弹窗
            return AuthErrorCode.SESSION_LIMIT_BLOCKED.result(e.getMessage()).data(e.getTicket());
        } catch (RuntimeException e) {
            authOperationLogger.loginFailed(request, username, e.getMessage(), System.currentTimeMillis() - startTime);
            throw e;
        }

        if (loginUser != null) {
            loginSessionCleanupTicketService.invalidateByUser(loginUser.getId());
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
            loginAttemptService.onSuccess(username);

            if (authentication.getPrincipal() instanceof LoginUser loginUser) {
                // 必须在会话固定防护替换 sessionId 之后登记，保证拿到最终 sessionId
                onlineUserRegistry.record(request, loginUser);
                // 登录成功后刷新库里的“上次登录时间”，会话中的 LoginUser 仍保留本次登录前的旧值
                sysUserService.updateLastLoginTime(loginUser.getId());
                return loginUser;
            }
            return null;
        } catch (SessionAuthenticationException e) {
            // 账号密码正确，但会话数已达上限且开启了「阻止新登录」，不能误导成密码错误
            if (systemProperties.isMaxSessionsPreventsLogin()) {
                log.warn("登录被阻止，账号在线会话数已达上限: {}", username);
                LoginUser loginUser = authentication != null && authentication.getPrincipal() instanceof LoginUser value
                        ? value : null;
                String ticket = loginUser == null ? null
                        : loginSessionCleanupTicketService.create(loginUser.getId(), loginUser.getUsername(),
                        clientKey(request));
                throw new SessionLimitBlockedException(systemProperties.getConcurrentLoginBlockedMessage(), ticket);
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

    /**
     * 登录页自助清理会话：查询该账号当前的活动会话。
     * <p>
     * 必须携带登录被阻止时签发的短时票据，不能用于未验证身份的会话枚举。
     */
    @PostMapping("login-sessions")
    @RateLimit(count = 20, duration = 60)
    public AjaxResult loginSessions(@RequestBody @Valid LoginSessionTicketReq req, HttpServletRequest request) {
        LoginSessionCleanupTicketService.Ticket ticket = loginSessionCleanupTicketService.verify(req.getTicket(),
                clientKey(request));
        List<LoginSessionVO> sessions = onlineUserService.listByUserForCleanup(ticket.userId())
                .stream()
                .map(this::toLoginSessionVo)
                .toList();
        return AjaxResult.ok().data(sessions);
    }

    /**
     * 登录页自助清理会话：只允许下线票据所属账号自己的会话。
     */
    @PostMapping("login-sessions/kick")
    @RateLimit(count = 20, duration = 60)
    public AjaxResult kickLoginSession(@RequestBody @Valid LoginSessionKickReq req, HttpServletRequest request) {
        long startTime = System.currentTimeMillis();
        LoginSessionCleanupTicketService.Ticket ticket = loginSessionCleanupTicketService.verify(req.getTicket(),
                clientKey(request));

        OnlineUser target = onlineUserService.findById(req.getId());
        if (target == null) {
            throw AuthErrorCode.SESSION_ALREADY_OFFLINE.exception();
        }
        if (!Objects.equals(target.getUserId(), ticket.userId())) {
            throw AuthErrorCode.SESSION_NOT_OWNED.exception();
        }

        onlineUserService.kickForUser(req.getId(), ticket.userId());
        authOperationLogger.loginSessionCleanup(request, ticket.userId(), ticket.username(),
                target.getIp(), System.currentTimeMillis() - startTime);
        return AjaxResult.ok("已下线");
    }

    /**
     * 清理票据绑定到发起登录的客户端，降低票据被转发后滥用的风险。
     * 更换浏览器或网络后票据失效，重新输入密码即可获取新票据。
     */
    private String clientKey(HttpServletRequest request) {
        if (request == null) {
            return "";
        }
        return IpTool.getIp(request) + "|" + String.valueOf(request.getHeader("User-Agent"));
    }

    private LoginSessionVO toLoginSessionVo(OnlineUser source) {
        LoginSessionVO vo = new LoginSessionVO();
        vo.setId(source.getId());
        vo.setIp(source.getIp());
        vo.setInnerIp(source.isInnerIp());
        vo.setUserAgent(source.getUserAgent());
        vo.setLoginTime(source.getLoginTime());
        vo.setLastActiveTime(source.getLastActiveTime());
        return vo;
    }

    @PostMapping("logout")
    public AjaxResult logout(HttpServletRequest request) {
        long startTime = System.currentTimeMillis();
        // 清理 SecurityContext 之前取出操作者，否则日志里没有用户
        LoginUser loginUser = LoginTool.getUser();

        SecurityContextHolder.clearContext();

        HttpSession session = request.getSession(false);
        if (session != null) {
            onlineUserRegistry.remove(session.getId());
            session.invalidate();
        }

        authOperationLogger.logout(request, loginUser, System.currentTimeMillis() - startTime);
        return AjaxResult.ok();
    }

    /**
     * 登录被并发会话上限阻止。携带可选的短时清理票据。
     */
    @Getter
    private static class SessionLimitBlockedException extends RuntimeException {

        private final String ticket;

        SessionLimitBlockedException(String message, String ticket) {
            super(message);
            this.ticket = ticket;
        }
    }

}
