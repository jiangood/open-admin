package io.github.jiangood.openadmin.framework.auth.online;

import io.github.jiangood.openadmin.framework.config.security.LoginUser;
import io.github.jiangood.openadmin.util.IdTool;
import io.github.jiangood.openadmin.util.IpTool;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import lombok.extern.slf4j.Slf4j;
import org.springframework.context.event.EventListener;
import org.springframework.security.core.session.SessionDestroyedEvent;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

@Slf4j
@Component
public class OnlineUserRegistry {
    public static final String SESSION_ATTR = OnlineUserRegistry.class.getName() + ".ONLINE_USER";

    private final Map<String, OnlineUser> sessions = new ConcurrentHashMap<>();

    public void record(HttpServletRequest request, LoginUser loginUser) {
        if (request == null || loginUser == null) {
            return;
        }
        HttpSession session = request.getSession(false);
        if (session == null) {
            return;
        }

        OnlineUser onlineUser = new OnlineUser();
        onlineUser.setId(IdTool.uuidV7());
        onlineUser.setSessionId(session.getId());
        onlineUser.setUserId(loginUser.getId());
        onlineUser.setUsername(loginUser.getUsername());
        onlineUser.setName(loginUser.getName());
        onlineUser.setUnitId(loginUser.getUnitId());
        onlineUser.setUnitName(loginUser.getUnitName());
        onlineUser.setOrgId(loginUser.getOrgId());
        onlineUser.setOrgName(loginUser.getOrgName());
        onlineUser.setIp(IpTool.getIp(request));
        onlineUser.setUserAgent(request.getHeader("User-Agent"));
        onlineUser.setLoginTime(LocalDateTime.now());

        sessions.put(session.getId(), onlineUser);
        // 随 session 一起落盘，供应用重启后恢复
        session.setAttribute(SESSION_ATTR, onlineUser);
    }

    public void restore(HttpServletRequest request, LoginUser loginUser) {
        if (request == null || loginUser == null) {
            return;
        }
        HttpSession session = request.getSession(false);
        if (session == null) {
            return;
        }

        String sessionId = session.getId();
        Object saved = session.getAttribute(SESSION_ATTR);
        OnlineUser onlineUser;
        if (saved instanceof OnlineUser value && Objects.equals(value.getUserId(), loginUser.getId())) {
            onlineUser = value;
        } else {
            onlineUser = new OnlineUser();
            onlineUser.setId(IdTool.uuidV7());
            onlineUser.setLoginTime(LocalDateTime.now());
            onlineUser.setIp(IpTool.getIp(request));
            onlineUser.setUserAgent(request.getHeader("User-Agent"));
        }

        onlineUser.setSessionId(sessionId);
        onlineUser.setUserId(loginUser.getId());
        onlineUser.setUsername(loginUser.getUsername());
        onlineUser.setName(loginUser.getName());
        onlineUser.setUnitId(loginUser.getUnitId());
        onlineUser.setUnitName(loginUser.getUnitName());
        onlineUser.setOrgId(loginUser.getOrgId());
        onlineUser.setOrgName(loginUser.getOrgName());

        sessions.put(sessionId, onlineUser);
        session.setAttribute(SESSION_ATTR, onlineUser);
    }

    public void remove(String sessionId) {
        if (sessionId != null) {
            sessions.remove(sessionId);
        }
    }

    public List<OnlineUser> list() {
        List<OnlineUser> list = new ArrayList<>(sessions.values());
        list.sort(Comparator.comparing(OnlineUser::getLoginTime).reversed());
        return list;
    }

    public OnlineUser findById(String id) {
        if (id == null) {
            return null;
        }
        return sessions.values().stream()
                .filter(item -> id.equals(item.getId()))
                .findFirst()
                .orElse(null);
    }

    public OnlineUser findBySessionId(String sessionId) {
        return sessionId == null ? null : sessions.get(sessionId);
    }

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        String sessionId = event.getId();
        if (sessions.remove(sessionId) != null) {
            log.debug("在线会话已移除: {}", sessionId);
        }
    }
}
