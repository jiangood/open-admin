package io.github.jiangood.openadmin.framework.config.security;

import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.web.server.servlet.CookieSameSiteSupplier;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties = {
        "sys.allowed-origins=https://tauri.localhost/",
        "server.servlet.session.cookie.same-site=none"
})
class SecurityConfigCorsTest {

    @Autowired
    private CorsConfigurationSource corsConfigurationSource;

    @Autowired
    private CookieSameSiteSupplier rememberMeCookieSameSiteSupplier;

    @Test
    void shouldAllowOnlyConfiguredOriginsWithCredentials() {
        CorsConfiguration config = corsConfigurationSource.getCorsConfiguration(
                new MockHttpServletRequest("GET", "/admin/auth/login"));

        assertNotNull(config);
        assertEquals("https://tauri.localhost", config.checkOrigin("https://tauri.localhost"));
        assertNull(config.checkOrigin("https://evil.example"));
        assertEquals(Boolean.TRUE, config.getAllowCredentials());
        assertTrue(config.getExposedHeaders().contains("Content-Disposition"));
    }

    @Test
    void rememberMeCookieShouldFollowSessionSameSiteSetting() {
        assertEquals(org.springframework.boot.web.server.Cookie.SameSite.NONE,
                rememberMeCookieSameSiteSupplier.getSameSite(new Cookie("JSESSIONID-REMEMBER", "value")));
    }
}
