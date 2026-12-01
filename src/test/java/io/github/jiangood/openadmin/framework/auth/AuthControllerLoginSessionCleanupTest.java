package io.github.jiangood.openadmin.framework.auth;

import io.github.jiangood.openadmin.framework.auth.dto.LoginSessionKickReq;
import io.github.jiangood.openadmin.framework.auth.dto.LoginSessionTicketReq;
import io.github.jiangood.openadmin.framework.auth.dto.LoginSessionVO;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUser;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserRegistry;
import io.github.jiangood.openadmin.framework.auth.online.OnlineUserService;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.framework.config.security.SecurityHolder;
import io.github.jiangood.openadmin.modules.system.service.SysUserService;
import io.github.jiangood.openadmin.util.BusinessException;
import io.github.jiangood.openadmin.util.IpTool;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

import java.time.LocalDateTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * 登录页自助清理会话接口：票据校验与账号归属校验。
 */
class AuthControllerLoginSessionCleanupTest {

    private static final String UA = "JUnit Browser";
    private static final String OTHER_UA = "Other Browser";

    private final LoginSessionCleanupTicketService tickets = new LoginSessionCleanupTicketService();
    private final OnlineUserService onlineUserService = mock(OnlineUserService.class);
    private final AuthOperationLogger authOperationLogger = mock(AuthOperationLogger.class);

    @Test
    void shouldListSessionsForTicketOwner() {
        OnlineUser session = session("session-1", "user-1", "127.0.0.1");
        when(onlineUserService.listByUserForCleanup("user-1")).thenReturn(List.of(session));

        MockHttpServletRequest request = request(UA);
        AjaxResult result = controller().loginSessions(ticketReq(ticketFor("user-1", request)), request);

        assertTrue(result.isSuccess());
        List<LoginSessionVO> sessions = sessionsOf(result);
        assertEquals(1, sessions.size());
        LoginSessionVO vo = sessions.get(0);
        assertEquals("session-1", vo.getId());
        assertEquals("127.0.0.1", vo.getIp());
        assertTrue(vo.isInnerIp());
        assertEquals(UA, vo.getUserAgent());
        assertEquals(session.getLoginTime(), vo.getLoginTime());
        assertEquals(session.getLastActiveTime(), vo.getLastActiveTime());
    }

    @Test
    void shouldRejectTicketUsedFromAnotherBrowser() {
        MockHttpServletRequest request = request(UA);
        String token = ticketFor("user-1", request);

        MockHttpServletRequest other = request(OTHER_UA);
        BusinessException e = assertThrows(BusinessException.class,
                () -> controller().loginSessions(ticketReq(token), other));

        assertEquals(AuthErrorCode.TICKET_EXPIRED.getCode(), e.getCode());
        verify(onlineUserService, never()).listByUserForCleanup("user-1");
    }

    @Test
    void shouldRejectUnknownTicket() {
        MockHttpServletRequest request = request(UA);

        BusinessException e = assertThrows(BusinessException.class,
                () -> controller().loginSessions(ticketReq("missing"), request));

        assertEquals(AuthErrorCode.TICKET_EXPIRED.getCode(), e.getCode());
        verify(onlineUserService, never()).listByUserForCleanup("user-1");
    }

    @Test
    void shouldKickTargetSessionAndWriteCleanupLog() {
        OnlineUser target = session("session-1", "user-1", "127.0.0.1");
        when(onlineUserService.findById("session-1")).thenReturn(target);

        MockHttpServletRequest request = request(UA);
        AjaxResult result = controller().kickLoginSession(kickReq(ticketFor("user-1", request), "session-1"), request);

        assertTrue(result.isSuccess());
        assertEquals("已下线", result.getMessage());
        verify(onlineUserService).kickForUser("session-1", "user-1");
        verify(authOperationLogger).loginSessionCleanup(eq(request), eq("user-1"), eq("admin"),
                eq("127.0.0.1"), anyLong());
    }

    @Test
    void shouldRejectKickWhenSessionAlreadyOffline() {
        when(onlineUserService.findById("session-1")).thenReturn(null);

        MockHttpServletRequest request = request(UA);
        BusinessException e = assertThrows(BusinessException.class,
                () -> controller().kickLoginSession(kickReq(ticketFor("user-1", request), "session-1"), request));

        assertEquals(AuthErrorCode.SESSION_ALREADY_OFFLINE.getCode(), e.getCode());
        verify(onlineUserService, never()).kickForUser("session-1", "user-1");
        verify(authOperationLogger, never()).loginSessionCleanup(eq(request), eq("user-1"), eq("admin"),
                eq("127.0.0.1"), anyLong());
    }

    @Test
    void shouldRejectKickForAnotherUsersSession() {
        OnlineUser stranger = session("session-1", "user-2", "127.0.0.1");
        stranger.setUsername("other");
        when(onlineUserService.findById("session-1")).thenReturn(stranger);

        MockHttpServletRequest request = request(UA);
        BusinessException e = assertThrows(BusinessException.class,
                () -> controller().kickLoginSession(kickReq(ticketFor("user-1", request), "session-1"), request));

        assertEquals(AuthErrorCode.SESSION_NOT_OWNED.getCode(), e.getCode());
        verify(onlineUserService, never()).kickForUser("session-1", "user-1");
        verify(authOperationLogger, never()).loginSessionCleanup(eq(request), eq("user-1"), eq("admin"),
                eq("127.0.0.1"), anyLong());
    }

    private AuthController controller() {
        return new AuthController(mock(SecurityHolder.class), mock(LoginAttemptService.class),
                new SystemProperties(), mock(OnlineUserRegistry.class), onlineUserService, tickets,
                mock(SysUserService.class), authOperationLogger);
    }

    private MockHttpServletRequest request(String userAgent) {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.addHeader("User-Agent", userAgent);
        return request;
    }

    /**
     * 票据与客户端绑定，这里按接口同样的规则计算 clientKey。
     */
    private String ticketFor(String userId, MockHttpServletRequest request) {
        String clientKey = IpTool.getIp(request) + "|" + request.getHeader("User-Agent");
        return tickets.create(userId, "admin", clientKey);
    }

    private LoginSessionTicketReq ticketReq(String token) {
        LoginSessionTicketReq req = new LoginSessionTicketReq();
        req.setTicket(token);
        return req;
    }

    private LoginSessionKickReq kickReq(String token, String id) {
        LoginSessionKickReq req = new LoginSessionKickReq();
        req.setTicket(token);
        req.setId(id);
        return req;
    }

    private OnlineUser session(String id, String userId, String ip) {
        OnlineUser user = new OnlineUser();
        user.setId(id);
        user.setUserId(userId);
        user.setUsername("admin");
        user.setName("管理员");
        user.setIp(ip);
        user.setInnerIp(IpTool.isInnerIp(ip));
        user.setUserAgent(UA);
        user.setLoginTime(LocalDateTime.of(2026, 1, 1, 10, 0));
        user.setLastActiveTime(LocalDateTime.of(2026, 1, 1, 10, 5));
        user.setCurrent(false);
        return user;
    }

    @SuppressWarnings("unchecked")
    private List<LoginSessionVO> sessionsOf(AjaxResult result) {
        return (List<LoginSessionVO>) result.getData();
    }
}
