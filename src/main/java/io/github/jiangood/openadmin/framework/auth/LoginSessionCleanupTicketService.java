package io.github.jiangood.openadmin.framework.auth;

import com.google.common.cache.Cache;
import com.google.common.cache.CacheBuilder;
import org.springframework.stereotype.Service;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Objects;

/**
 * 登录页自助清理会话的短时票据。
 * <p>
 * 只有在账号密码已验证通过、但并发会话数超限被阻止登录时才会签发。
 * 票据不能用于登录，也不能访问其它接口，只能查询和下线该账号自己的会话。
 * <p>
 * 使用带过期时间的本地缓存：过期票据不会再被读取，且由缓存自动回收；
 * 与 {@code OnlineUserRegistry} 一样是单实例内存实现，多实例部署需要共享存储方案。
 */
@Service
public class LoginSessionCleanupTicketService {

    private static final int TOKEN_BYTES = 32;
    private static final int TICKET_TTL_MINUTES = 5;
    private static final long MAX_TICKETS = 30;

    private final SecureRandom secureRandom = new SecureRandom();
    private final Cache<String, Ticket> tickets = CacheBuilder.newBuilder()
            .expireAfterWrite(Duration.ofMinutes(TICKET_TTL_MINUTES))
            .maximumSize(MAX_TICKETS)
            .build();

    /**
     * 签发清理票据。
     *
     * @param clientKey 客户端标识（IP + User-Agent），票据只能由同一客户端使用
     */
    public String create(String userId, String username, String clientKey) {
        if (userId == null) {
            throw AuthErrorCode.TICKET_CREATE_FAILED.exception();
        }

        byte[] bytes = new byte[TOKEN_BYTES];
        secureRandom.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        Instant expiresAt = Instant.now().plus(Duration.ofMinutes(TICKET_TTL_MINUTES));
        tickets.put(token, new Ticket(userId, username, clientKey, expiresAt));
        return token;
    }

    /**
     * 校验票据，无效、过期或客户端不一致时抛出统一提示。
     */
    public Ticket verify(String token, String clientKey) {
        Ticket ticket = token == null ? null : tickets.getIfPresent(token);
        if (ticket == null || !ticket.expiresAt().isAfter(Instant.now())
                || !Objects.equals(ticket.clientKey(), clientKey)) {
            if (token != null) {
                tickets.invalidate(token);
            }
            throw AuthErrorCode.TICKET_EXPIRED.exception();
        }
        return ticket;
    }

    public void invalidate(String token) {
        if (token != null) {
            tickets.invalidate(token);
        }
    }

    /**
     * 登录成功后作废该账号所有未使用的清理票据，避免票据在有效期内被重复使用。
     */
    public void invalidateByUser(String userId) {
        if (userId != null) {
            tickets.asMap().entrySet().removeIf(entry -> userId.equals(entry.getValue().userId()));
        }
    }

    public record Ticket(String userId, String username, String clientKey, Instant expiresAt) {
    }
}
