package io.github.jiangood.openadmin.framework.auth.online;

import cn.hutool.core.bean.BeanUtil;
import cn.hutool.core.text.CharSequenceUtil;
import io.github.jiangood.openadmin.framework.auth.AuthErrorCode;
import io.github.jiangood.openadmin.modules.system.service.SysLogService;
import io.github.jiangood.openadmin.modules.system.service.SysLogService.LatestOperation;
import io.github.jiangood.openadmin.util.FriendlyTool;
import io.github.jiangood.openadmin.util.IpTool;
import io.github.jiangood.openadmin.util.RequestTool;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.security.core.session.SessionInformation;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.stereotype.Service;
import org.springframework.util.Assert;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

@Service
@RequiredArgsConstructor
public class OnlineUserService {
    private final OnlineUserRegistry onlineUserRegistry;
    private final SessionRegistry sessionRegistry;
    private final SysLogService sysLogService;

    public Page<OnlineUser> page(String keyword, Pageable pageable) {
        String kw = CharSequenceUtil.trim(keyword);
        String currentSessionId = currentSessionId();

        List<OnlineUser> active = new ArrayList<>();
        for (OnlineUser item : onlineUserRegistry.list()) {
            // 会话已被销毁或已被标记过期（如并发登录被顶下线），惰性清理，避免列表残留在线的“僵尸会话”
            SessionInformation information = activeInformation(item);
            if (information == null) {
                continue;
            }
            if (matches(item, kw)) {
                active.add(toView(item, information, currentSessionId));
            }
        }

        int total = active.size();
        Page<OnlineUser> result;
        if (pageable.isUnpaged()) {
            result = new PageImpl<>(active);
        } else {
            int start = (int) Math.min(pageable.getOffset(), total);
            int end = Math.min(start + pageable.getPageSize(), total);
            result = new PageImpl<>(active.subList(start, end), pageable, total);
        }
        fillLastOperation(result.getContent());
        return result;
    }

    public List<OnlineUser> listByUser(String userId) {
        return listByUser(userId, currentSessionId());
    }

    public List<OnlineUser> listByUserForCleanup(String userId) {
        return listByUser(userId, null);
    }

    private List<OnlineUser> listByUser(String userId, String currentSessionId) {
        if (userId == null) {
            return List.of();
        }

        List<OnlineUser> active = new ArrayList<>();
        for (OnlineUser item : onlineUserRegistry.list()) {
            if (!Objects.equals(userId, item.getUserId())) {
                continue;
            }
            SessionInformation information = activeInformation(item);
            if (information == null) {
                continue;
            }
            active.add(toView(item, information, currentSessionId));
        }
        return active;
    }

    public OnlineUser findById(String id) {
        return onlineUserRegistry.findById(id);
    }

    public void kick(String id) {
        OnlineUser target = onlineUserRegistry.findById(id);
        Assert.notNull(target, "该用户已下线");

        String currentSessionId = currentSessionId();
        Assert.state(!Objects.equals(target.getSessionId(), currentSessionId), "不能强制下线当前登录会话");

        expire(target);
    }

    public void kickOwn(String id, String userId) {
        OnlineUser target = onlineUserRegistry.findById(id);
        Assert.notNull(target, AuthErrorCode.SESSION_ALREADY_OFFLINE.getMessage());
        Assert.state(Objects.equals(target.getUserId(), userId), AuthErrorCode.SESSION_NOT_OWNED.getMessage());

        String currentSessionId = currentSessionId();
        Assert.state(!Objects.equals(target.getSessionId(), currentSessionId), "不能下线当前登录设备");

        expire(target);
    }

    public void kickForUser(String id, String userId) {
        OnlineUser target = onlineUserRegistry.findById(id);
        if (target == null) {
            throw AuthErrorCode.SESSION_ALREADY_OFFLINE.exception();
        }
        if (!Objects.equals(target.getUserId(), userId)) {
            throw AuthErrorCode.SESSION_NOT_OWNED.exception();
        }

        expire(target);
    }

    private void expire(OnlineUser target) {
        SessionInformation information = sessionRegistry.getSessionInformation(target.getSessionId());
        if (information != null) {
            information.expireNow();
        }
        onlineUserRegistry.remove(target.getSessionId());
    }

    private SessionInformation activeInformation(OnlineUser item) {
        SessionInformation information = sessionRegistry.getSessionInformation(item.getSessionId());
        if (information == null || information.isExpired()) {
            onlineUserRegistry.remove(item.getSessionId());
            return null;
        }
        return information;
    }

    private boolean matches(OnlineUser item, String keyword) {
        if (CharSequenceUtil.isBlank(keyword)) {
            return true;
        }
        String kw = keyword.toLowerCase();
        return contains(item.getUsername(), kw)
                || contains(item.getName(), kw)
                || contains(item.getIp(), kw)
                || contains(item.getUnitName(), kw)
                || contains(item.getOrgName(), kw);
    }

    private boolean contains(String value, String keyword) {
        return value != null && value.toLowerCase().contains(keyword);
    }

    private void fillLastOperation(List<OnlineUser> rows) {
        if (rows.isEmpty()) {
            return;
        }
        Set<String> userIds = rows.stream()
                .map(OnlineUser::getUserId)
                .filter(Objects::nonNull)
                .collect(Collectors.toSet());
        if (userIds.isEmpty()) {
            return;
        }

        Map<String, Map<String, LatestOperation>> latestMap = sysLogService.findLatestByUserIds(userIds);
        for (OnlineUser row : rows) {
            Map<String, LatestOperation> byIp = latestMap.get(row.getUserId());
            if (byIp == null) {
                continue;
            }
            LatestOperation latest = byIp.get(row.getIp());
            if (latest == null) {
                continue;
            }
            row.setLastOperation(latest.operation());
            row.setLastOperationTime(latest.operationTime());
            row.setLastOperationTimeText(latest.operationTime() == null
                    ? null
                    : FriendlyTool.getPastTime(latest.operationTime()));
        }
    }

    private OnlineUser toView(OnlineUser source, SessionInformation information, String currentSessionId) {
        OnlineUser view = new OnlineUser();
        BeanUtil.copyProperties(source, view);

        if (information.getLastRequest() != null) {
            view.setLastActiveTime(LocalDateTime.ofInstant(
                    information.getLastRequest().toInstant(), ZoneId.systemDefault()));
        } else {
            view.setLastActiveTime(source.getLoginTime());
        }
        view.setCurrent(Objects.equals(source.getSessionId(), currentSessionId));
        view.setInnerIp(IpTool.isInnerIp(source.getIp()));
        return view;
    }

    private String currentSessionId() {
        HttpServletRequest request = RequestTool.currentRequest();
        if (request == null) {
            return null;
        }
        HttpSession session = request.getSession(false);
        return session == null ? null : session.getId();
    }
}
