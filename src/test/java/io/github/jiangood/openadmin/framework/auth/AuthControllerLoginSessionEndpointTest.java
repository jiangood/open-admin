package io.github.jiangood.openadmin.framework.auth;

import io.github.jiangood.openadmin.framework.auth.online.OnlineUser;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserRegistry;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserService;
import io.github.jiangood.openadmin.framework.config.GlobalExceptionHandler;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.framework.config.security.LoginUser;
import io.github.jiangood.openadmin.framework.config.security.SecurityHolder;
import io.github.jiangood.openadmin.modules.system.service.SysUserService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.session.SessionAuthenticationException;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.nio.charset.StandardCharsets;
import java.time.LocalDateTime;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * 登录页自助清理会话接口的 HTTP 契约：状态码 10005 的票据、列表字段、错误码。
 */
class AuthControllerLoginSessionEndpointTest {

    private static final String UA = "JUnit Browser";
    private static final String CLIENT_KEY = "127.0.0.1|" + UA;

    private final LoginSessionCleanupTicketService tickets = new LoginSessionCleanupTicketService();
    private final OnlineUserService onlineUserService = mock(OnlineUserService.class);

    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        AuthController controller = new AuthController(mock(SecurityHolder.class), mock(LoginAttemptService.class),
                new SystemProperties(), mock(OnlineUserRegistry.class), onlineUserService, tickets,
                mock(SysUserService.class), mock(AuthOperationLogger.class));

        mockMvc = MockMvcBuilders.standaloneSetup(controller)
                .setControllerAdvice(new GlobalExceptionHandler(new SystemProperties()))
                .build();
    }

    @Test
    void listShouldExposeOnlyDisplayFields() throws Exception {
        when(onlineUserService.listByUserForCleanup("user-1")).thenReturn(List.of(session()));

        mockMvc.perform(post("/admin/auth/login-sessions")
                        .header("User-Agent", UA)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"ticket\":\"" + tickets.create("user-1", "admin", CLIENT_KEY) + "\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].id").value("session-1"))
                .andExpect(jsonPath("$.data[0].ip").value("127.0.0.1"))
                .andExpect(jsonPath("$.data[0].innerIp").value(true))
                .andExpect(jsonPath("$.data[0].userAgent").value(UA))
                .andExpect(jsonPath("$.data[0].loginTime").exists())
                .andExpect(jsonPath("$.data[0].userId").doesNotExist())
                .andExpect(jsonPath("$.data[0].sessionId").doesNotExist());

        verify(onlineUserService).listByUserForCleanup("user-1");
    }

    @Test
    void shouldRejectExpiredTicketWithBusinessCode() throws Exception {
        mockMvc.perform(post("/admin/auth/login-sessions")
                        .header("User-Agent", UA)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"ticket\":\"missing\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value(AuthErrorCode.TICKET_EXPIRED.getCode()));
    }

    @Test
    void kickShouldReturnSuccessMessage() throws Exception {
        when(onlineUserService.findById("session-1")).thenReturn(session());
        String token = tickets.create("user-1", "admin", CLIENT_KEY);

        mockMvc.perform(post("/admin/auth/login-sessions/kick")
                        .header("User-Agent", UA)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"ticket\":\"" + token + "\",\"id\":\"session-1\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.message").value("已下线"));

        verify(onlineUserService).kickForUser("session-1", "user-1");
    }

    @Test
    void blockedLoginShouldReturnBusinessCodeInsteadOfHttpError() throws Exception {
        SystemProperties properties = new SystemProperties();
        properties.setMaxSessionsPreventsLogin(true);

        LoginUser principal = new LoginUser("admin", "n/a", List.of());
        principal.setId("user-1");
        UsernamePasswordAuthenticationToken authentication =
                new UsernamePasswordAuthenticationToken(principal, "n/a", List.of());

        AuthenticationManager authenticationManager = mock(AuthenticationManager.class);
        when(authenticationManager.authenticate(any(Authentication.class))).thenReturn(authentication);

        SessionAuthenticationStrategy sessionStrategy = mock(SessionAuthenticationStrategy.class);
        doThrow(new SessionAuthenticationException("Maximum sessions of 1 for this principal exceeded"))
                .when(sessionStrategy).onAuthentication(any(), any(), any());

        SecurityHolder securityHolder = new SecurityHolder();
        securityHolder.setSharedObjects(new HashMap<>(Map.of(
                AuthenticationManager.class, authenticationManager,
                SessionAuthenticationStrategy.class, sessionStrategy,
                SecurityContextRepository.class, mock(SecurityContextRepository.class))));

        AuthController controller = new AuthController(securityHolder, mock(LoginAttemptService.class), properties,
                mock(OnlineUserRegistry.class), onlineUserService, tickets,
                mock(SysUserService.class), mock(AuthOperationLogger.class));

        MockMvc loginMvc = MockMvcBuilders.standaloneSetup(controller)
                .setControllerAdvice(new GlobalExceptionHandler(properties))
                .build();

        loginMvc.perform(post("/admin/auth/login")
                        .header("User-Agent", UA)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"admin\",\"password\":\"" + encodePassword("Admin@123456") + "\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value(AuthErrorCode.SESSION_LIMIT_BLOCKED.getCode()))
                .andExpect(jsonPath("$.data").isString())
                .andExpect(jsonPath("$.message").value(properties.getConcurrentLoginBlockedMessage()));
    }

    private OnlineUser session() {
        OnlineUser user = new OnlineUser();
        user.setId("session-1");
        user.setUserId("user-1");
        user.setUsername("admin");
        user.setIp("127.0.0.1");
        user.setInnerIp(true);
        user.setUserAgent(UA);
        user.setLoginTime(LocalDateTime.of(2026, 1, 1, 10, 0));
        user.setLastActiveTime(LocalDateTime.of(2026, 1, 1, 10, 5));
        return user;
    }

    /**
     * 与前端 login.jsx 的 encodePassword 保持一致：每个字符加下标和 2 后 Base64。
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