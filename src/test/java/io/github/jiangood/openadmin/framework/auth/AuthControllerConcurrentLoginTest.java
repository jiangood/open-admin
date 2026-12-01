package io.github.jiangood.openadmin.framework.auth;

import io.github.jiangood.openadmin.framework.auth.dto.LoginReq;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserRegistry;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserService;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.framework.config.security.LoginUser;
import io.github.jiangood.openadmin.framework.config.security.SecurityHolder;
import io.github.jiangood.openadmin.modules.system.service.SysUserService;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.session.SessionAuthenticationException;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.SecurityContextRepository;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

/**
 * 并发会话超限时 {@link AuthController} 的提示文案。
 * <p>
 * 默认 {@code sys.max-sessions-prevents-login=true}：新登录被拒，必须提示「已在别处登录」，
 * 不能误导成「账号或密码错误」；关闭该开关（踢出旧会话）时才会退回通用错误文案。
 */
class AuthControllerConcurrentLoginTest {

    @Test
    void shouldReturnBlockedMessageAndCleanupTicketWhenPreventLoginEnabled() {
        SystemProperties properties = new SystemProperties();
        properties.setMaxSessionsPreventsLogin(true);

        var result = newController(properties).login(loginReq(), new MockHttpServletRequest(), new MockHttpServletResponse());

        assertFalse(result.isSuccess());
        assertEquals(AuthErrorCode.SESSION_LIMIT_BLOCKED.getCode(), result.getCode());
        assertEquals(properties.getConcurrentLoginBlockedMessage(), result.getMessage());
        assertNotNull(result.getData());
    }

    @Test
    void shouldFallbackToGenericMessageWhenPreventLoginDisabled() {
        SystemProperties properties = new SystemProperties();
        properties.setMaxSessionsPreventsLogin(false);

        IllegalStateException e = assertThrows(IllegalStateException.class,
                () -> newController(properties).login(loginReq(), new MockHttpServletRequest(), new MockHttpServletResponse()));

        assertEquals("账号或密码错误", e.getMessage());
    }

    @Test
    void shouldInvalidateCleanupTicketAfterSuccessfulLogin() {
        LoginSessionCleanupTicketService tickets = new LoginSessionCleanupTicketService();
        String token = tickets.create("user-1", "admin", "127.0.0.1|JUnit Browser");

        AuthController controller = newSuccessController(tickets);
        var result = controller.login(loginReq(), new MockHttpServletRequest(), new MockHttpServletResponse());

        assertTrue(result.isSuccess());
        assertEquals("登录成功", result.getMessage());
        // 登录成功后旧票据立即作废，不能再查看或下线会话
        assertThrows(IllegalStateException.class, () -> tickets.verify(token, "127.0.0.1|JUnit Browser"));
    }

    private AuthController newController(SystemProperties properties) {
        LoginUser principal = new LoginUser("admin", "n/a", List.of());
        principal.setId("user-1");
        Authentication authentication = new UsernamePasswordAuthenticationToken(principal, "n/a", List.of());
        AuthenticationManager authenticationManager = mock(AuthenticationManager.class);
        when(authenticationManager.authenticate(any(Authentication.class))).thenReturn(authentication);

        SessionAuthenticationStrategy sessionStrategy = mock(SessionAuthenticationStrategy.class);
        doThrow(new SessionAuthenticationException("Maximum sessions of 1 for this principal exceeded"))
                .when(sessionStrategy).onAuthentication(any(), any(), any());

        SecurityHolder securityHolder = new SecurityHolder();
        Map<Class<?>, Object> sharedObjects = new HashMap<>();
        sharedObjects.put(AuthenticationManager.class, authenticationManager);
        sharedObjects.put(SessionAuthenticationStrategy.class, sessionStrategy);
        sharedObjects.put(SecurityContextRepository.class, mock(SecurityContextRepository.class));
        securityHolder.setSharedObjects(sharedObjects);

        return new AuthController(securityHolder, mock(LoginAttemptService.class), properties,
                mock(OnlineUserRegistry.class), mock(OnlineUserService.class),
                new LoginSessionCleanupTicketService(),
                mock(SysUserService.class), mock(AuthOperationLogger.class));
    }

    /**
     * 认证与会话策略均放行的控制器，用于验证登录成功后的清理动作。
     */
    private AuthController newSuccessController(LoginSessionCleanupTicketService tickets) {
        LoginUser principal = new LoginUser("admin", "n/a", List.of());
        principal.setId("user-1");
        Authentication authentication = new UsernamePasswordAuthenticationToken(principal, "n/a", List.of());
        AuthenticationManager authenticationManager = mock(AuthenticationManager.class);
        when(authenticationManager.authenticate(any(Authentication.class))).thenReturn(authentication);

        SecurityHolder securityHolder = new SecurityHolder();
        Map<Class<?>, Object> sharedObjects = new HashMap<>();
        sharedObjects.put(AuthenticationManager.class, authenticationManager);
        sharedObjects.put(SessionAuthenticationStrategy.class, mock(SessionAuthenticationStrategy.class));
        sharedObjects.put(SecurityContextRepository.class, mock(SecurityContextRepository.class));
        securityHolder.setSharedObjects(sharedObjects);

        return new AuthController(securityHolder, mock(LoginAttemptService.class), new SystemProperties(),
                mock(OnlineUserRegistry.class), mock(OnlineUserService.class), tickets,
                mock(SysUserService.class), mock(AuthOperationLogger.class));
    }

    private LoginReq loginReq() {
        LoginReq req = new LoginReq();
        req.setUsername("admin");
        req.setPassword(encodePassword("Admin@123456"));
        return req;
    }

    /**
     * 与前端 {@code login.jsx} 的 encodePassword 保持一致：每个字符加下标和 2 后 Base64。
     */
    private String encodePassword(String plain) {
        byte[] source = plain.getBytes(StandardCharsets.UTF_8);
        byte[] encoded = new byte[source.length];
        for (int i = 0; i < source.length; i++) {
            encoded[i] = (byte) (source[i] + i + 2);
        }
        return Base64.getEncoder().encodeToString(encoded);
    }
}
