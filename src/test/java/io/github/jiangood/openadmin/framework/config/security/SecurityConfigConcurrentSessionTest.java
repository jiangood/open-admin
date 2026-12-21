package io.github.jiangood.openadmin.framework.config.security;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.session.SessionInformation;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.web.DefaultSecurityFilterChain;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.rememberme.RememberMeAuthenticationFilter;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.session.ConcurrentSessionFilter;
import org.springframework.security.web.session.SessionInformationExpiredEvent;
import org.springframework.security.web.session.SessionInformationExpiredStrategy;

import java.lang.reflect.Field;
import java.util.Date;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class SecurityConfigConcurrentSessionTest {
    @Autowired
    @Qualifier("securityFilterChain")
    private SecurityFilterChain securityFilterChain;

    @Autowired
    private SessionRegistry sessionRegistry;

    @Autowired
    private SecurityHolder securityHolder;

    @Test
    void sessionAuthenticationStrategyShouldNotLimitConcurrentSessions() {
        SessionAuthenticationStrategy strategy = securityHolder.getSharedObject(SessionAuthenticationStrategy.class);
        assertNotNull(strategy, "共享对象中未注册 SessionAuthenticationStrategy");

        String principal = "concurrent-login-test-user";
        int existing = 10;
        MockHttpServletRequest request = new MockHttpServletRequest();
        try {
            for (int i = 0; i < existing; i++) {
                sessionRegistry.registerNewSession("existing-session-" + i, principal);
            }
            request.getSession(true);
            MockHttpServletResponse response = new MockHttpServletResponse();
            Authentication authentication = new UsernamePasswordAuthenticationToken(principal, "n/a");

            assertDoesNotThrow(() -> strategy.onAuthentication(authentication, request, response),
                    "同一账号并发会话数不应受限");
            assertNotNull(sessionRegistry.getSessionInformation(request.getSession().getId()));
        } finally {
            for (int i = 0; i < existing; i++) {
                sessionRegistry.removeSessionInformation("existing-session-" + i);
            }
            if (request.getSession(false) != null) {
                sessionRegistry.removeSessionInformation(request.getSession().getId());
            }
        }
    }

    @Test
    void sessionRegistryShouldBeExposedAsBean() {
        assertNotNull(sessionRegistry, "SessionRegistry 未注册为 Bean，在线用户列表与强制下线将无法工作");

        sessionRegistry.registerNewSession("test-session", "test-principal");
        assertNotNull(sessionRegistry.getSessionInformation("test-session"));

        sessionRegistry.removeSessionInformation("test-session");
        assertNull(sessionRegistry.getSessionInformation("test-session"));
    }

    @Test
    void filterChainShouldContainRememberMeFilter() {
        boolean present = ((DefaultSecurityFilterChain) securityFilterChain).getFilters().stream()
                .anyMatch(RememberMeAuthenticationFilter.class::isInstance);
        assertTrue(present, "过滤链中未注册 RememberMeAuthenticationFilter");
    }

    @Test
    void filterChainShouldUseJson401ExpiredStrategy() throws Exception {
        ConcurrentSessionFilter filter = ((DefaultSecurityFilterChain) securityFilterChain).getFilters().stream()
                .filter(ConcurrentSessionFilter.class::isInstance)
                .map(ConcurrentSessionFilter.class::cast)
                .findFirst()
                .orElseThrow(() -> new AssertionError("过滤链中未注册 ConcurrentSessionFilter"));

        Field field = ConcurrentSessionFilter.class.getDeclaredField("sessionInformationExpiredStrategy");
        field.setAccessible(true);
        SessionInformationExpiredStrategy strategy = (SessionInformationExpiredStrategy) field.get(filter);

        assertEquals(ConcurrentSessionExpiredStrategy.class, strategy.getClass(), "会话失效策略未接线");

        MockHttpServletResponse response = new MockHttpServletResponse();
        SessionInformationExpiredEvent event = new SessionInformationExpiredEvent(
                new SessionInformation("admin", "session-1", new Date()), new MockHttpServletRequest(), response);
        strategy.onExpiredSessionDetected(event);

        assertEquals(401, response.getStatus());
        assertTrue(response.getContentType().startsWith("application/json"));
    }
}
