package io.github.jiangood.openadmin.framework.config.security;

import io.github.jiangood.openadmin.framework.auth.online.OnlineUserRegistry;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

@Slf4j
@RequiredArgsConstructor
public class SessionRestoreFilter extends OncePerRequestFilter {
    private final SessionRegistry sessionRegistry;
    private final OnlineUserRegistry onlineUserRegistry;

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain filterChain)
            throws ServletException, IOException {
        restoreIfNeeded(request);
        filterChain.doFilter(request, response);
    }

    private void restoreIfNeeded(HttpServletRequest request) {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null || !authentication.isAuthenticated()
                || !(authentication.getPrincipal() instanceof LoginUser loginUser)) {
            return;
        }

        HttpSession session = request.getSession(false);
        if (session == null) {
            return;
        }

        String sessionId = session.getId();
        boolean sessionMissing = sessionRegistry.getSessionInformation(sessionId) == null;
        boolean onlineMissing = onlineUserRegistry.findBySessionId(sessionId) == null;
        if (!sessionMissing && !onlineMissing) {
            return;
        }

        if (sessionMissing) {
            sessionRegistry.registerNewSession(sessionId, loginUser);
        }
        if (onlineMissing) {
            onlineUserRegistry.restore(request, loginUser);
        }
        log.debug("应用重启后恢复会话登记: {}", sessionId);
    }
}
