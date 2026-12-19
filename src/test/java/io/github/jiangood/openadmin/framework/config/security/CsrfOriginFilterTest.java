package io.github.jiangood.openadmin.framework.config.security;

import io.github.jiangood.openadmin.framework.config.SystemProperties;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CsrfOriginFilterTest {
    private CsrfOriginFilter filter;
    private MockFilterChain chain;

    @BeforeEach
    void setUp() {
        SystemProperties properties = new SystemProperties();
        properties.setAllowedOrigins(List.of("https://tauri.localhost"));
        filter = new CsrfOriginFilter(properties);
        chain = new MockFilterChain();
    }

    @Test
    void crossOriginPostWithEvilOriginShouldReject() throws Exception {
        MockHttpServletRequest request = post("/api/auth/login");
        request.addHeader("Host", "api.example.com");
        request.addHeader("Origin", "https://evil.example");
        MockHttpServletResponse response = new MockHttpServletResponse();

        filter.doFilter(request, response, chain);

        assertNull(chain.getRequest());
        assertEquals(200, response.getStatus());
        assertTrue(response.getContentAsString().contains("\"code\":403"));
        assertTrue(response.getContentAsString().contains("跨站请求被拒绝"));
    }

    @Test
    void postWithSameOriginShouldPass() throws Exception {
        MockHttpServletRequest request = post("/api/auth/login");
        request.addHeader("Host", "api.example.com");
        request.addHeader("Origin", "https://api.example.com");

        filter.doFilter(request, new MockHttpServletResponse(), chain);

        assertNotNull(chain.getRequest());
    }

    @Test
    void postWithWhitelistedOriginShouldPass() throws Exception {
        MockHttpServletRequest request = post("/api/auth/login");
        request.addHeader("Host", "api.example.com");
        request.addHeader("Origin", "https://tauri.localhost");
        request.addHeader("Sec-Fetch-Site", "cross-site");

        filter.doFilter(request, new MockHttpServletResponse(), chain);

        assertNotNull(chain.getRequest());
    }

    @Test
    void postWithoutOriginAndCrossSiteFetchMetadataShouldReject() throws Exception {
        MockHttpServletRequest request = post("/api/auth/login");
        request.addHeader("Sec-Fetch-Site", "cross-site");
        MockHttpServletResponse response = new MockHttpServletResponse();

        filter.doFilter(request, response, chain);

        assertNull(chain.getRequest());
        assertTrue(response.getContentAsString().contains("\"code\":403"));
    }

    @Test
    void postWithoutOriginHeadersShouldPassForNonBrowserClients() throws Exception {
        MockHttpServletRequest request = post("/api/auth/login");

        filter.doFilter(request, new MockHttpServletResponse(), chain);

        assertNotNull(chain.getRequest());
    }

    @Test
    void getWithEvilOriginShouldPass() throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/public/site-info");
        request.addHeader("Origin", "https://evil.example");

        filter.doFilter(request, new MockHttpServletResponse(), chain);

        assertNotNull(chain.getRequest());
    }

    private static MockHttpServletRequest post(String path) {
        return new MockHttpServletRequest("POST", path);
    }
}
