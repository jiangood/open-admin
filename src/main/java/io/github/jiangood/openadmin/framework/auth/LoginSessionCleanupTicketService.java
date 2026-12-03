package io.github.jiangood.openadmin.framework.auth;

import com.google.common.cache.Cache;
import com.google.common.cache.CacheBuilder;
import org.springframework.stereotype.Service;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Objects;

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

    public void invalidateByUser(String userId) {
        if (userId != null) {
            tickets.asMap().entrySet().removeIf(entry -> userId.equals(entry.getValue().userId()));
        }
    }

    public record Ticket(String userId, String username, String clientKey, Instant expiresAt) {
    }
}
