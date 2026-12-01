package io.github.jiangood.openadmin.framework.auth;

import io.github.jiangood.openadmin.util.BusinessException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class LoginSessionCleanupTicketServiceTest {

    private static final String CLIENT = "127.0.0.1|JUnit Browser";

    @Test
    void shouldCreateAndVerifyTicketForUser() {
        LoginSessionCleanupTicketService service = new LoginSessionCleanupTicketService();

        String token = service.create("user-1", "admin", CLIENT);
        LoginSessionCleanupTicketService.Ticket ticket = service.verify(token, CLIENT);

        assertEquals("user-1", ticket.userId());
        assertEquals("admin", ticket.username());
    }

    @Test
    void shouldRejectTicketFromAnotherClient() {
        LoginSessionCleanupTicketService service = new LoginSessionCleanupTicketService();

        String token = service.create("user-1", "admin", CLIENT);

        assertThrows(IllegalStateException.class, () -> service.verify(token, "10.0.0.8|Other Browser"));
    }

    @Test
    void shouldRejectUnknownOrInvalidatedTicket() {
        LoginSessionCleanupTicketService service = new LoginSessionCleanupTicketService();

        assertThrows(IllegalStateException.class, () -> service.verify("missing", CLIENT));
        assertThrows(IllegalStateException.class, () -> service.verify(null, CLIENT));

        String token = service.create("user-1", "admin", CLIENT);
        service.invalidate(token);
        assertThrows(IllegalStateException.class, () -> service.verify(token, CLIENT));

        // 空票据直接忽略
        service.invalidate(null);
    }

    @Test
    void shouldRejectCreateWithoutUser() {
        LoginSessionCleanupTicketService service = new LoginSessionCleanupTicketService();

        BusinessException e = assertThrows(BusinessException.class,
                () -> service.create(null, "admin", CLIENT));

        assertEquals(AuthErrorCode.TICKET_CREATE_FAILED.getCode(), e.getCode());
    }

    @Test
    void shouldIssueUniqueTokens() {
        LoginSessionCleanupTicketService service = new LoginSessionCleanupTicketService();

        String first = service.create("user-1", "admin", CLIENT);
        String second = service.create("user-1", "admin", CLIENT);

        assertNotEquals(first, second);
    }

    @Test
    void shouldInvalidateAllTicketsOfUser() {
        LoginSessionCleanupTicketService service = new LoginSessionCleanupTicketService();

        String first = service.create("user-1", "admin", CLIENT);
        String second = service.create("user-1", "admin", CLIENT);
        String otherUser = service.create("user-2", "tom", CLIENT);

        service.invalidateByUser("user-1");

        assertThrows(IllegalStateException.class, () -> service.verify(first, CLIENT));
        assertThrows(IllegalStateException.class, () -> service.verify(second, CLIENT));
        assertEquals("user-2", service.verify(otherUser, CLIENT).userId());
    }
}
