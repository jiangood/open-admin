package io.github.jiangood.openadmin.framework.config.security;

import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.web.server.servlet.CookieSameSiteSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(properties = {
        "server.servlet.session.cookie.same-site=none"
})
class SecurityConfigCookieTest {

    @Autowired
    private CookieSameSiteSupplier rememberMeCookieSameSiteSupplier;

    @Test
    void rememberMeCookieShouldFollowSessionSameSiteSetting() {
        assertEquals(org.springframework.boot.web.server.Cookie.SameSite.NONE,
                rememberMeCookieSameSiteSupplier.getSameSite(new Cookie("JSESSIONID-REMEMBER", "value")));
    }
}
