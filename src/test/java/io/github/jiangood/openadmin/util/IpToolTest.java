package io.github.jiangood.openadmin.util;

import jakarta.servlet.http.HttpServletRequest;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class IpToolTest {
    private HttpServletRequest mockRequest;

    @BeforeEach
    void setUp() {
        mockRequest = mock(HttpServletRequest.class);
    }

    @Test
    void testGetIpWithNullRequest() {
        String ip = IpTool.getIp(null);
        assertEquals("127.0.0.1", ip);
    }

    @Test
    void testGetIpWithLocalhost() {
        when(mockRequest.getHeader("X-Forwarded-For")).thenReturn(null);
        when(mockRequest.getHeader("Proxy-Client-IP")).thenReturn(null);
        when(mockRequest.getHeader("WL-Proxy-Client-IP")).thenReturn(null);
        when(mockRequest.getHeader("HTTP_CLIENT_IP")).thenReturn(null);
        when(mockRequest.getHeader("HTTP_X_FORWARDED_FOR")).thenReturn(null);
        when(mockRequest.getRemoteAddr()).thenReturn("0:0:0:0:0:0:0:1");

        String ip = IpTool.getIp(mockRequest);
        assertEquals("127.0.0.1", ip);
    }

    @Test
    void testGetIpWithRemoteAddr() {
        when(mockRequest.getHeader("X-Forwarded-For")).thenReturn(null);
        when(mockRequest.getHeader("Proxy-Client-IP")).thenReturn(null);
        when(mockRequest.getHeader("WL-Proxy-Client-IP")).thenReturn(null);
        when(mockRequest.getHeader("HTTP_CLIENT_IP")).thenReturn(null);
        when(mockRequest.getHeader("HTTP_X_FORWARDED_FOR")).thenReturn(null);
        when(mockRequest.getRemoteAddr()).thenReturn("192.168.1.100");

        String ip = IpTool.getIp(mockRequest);
        assertEquals("192.168.1.100", ip);
    }

    @Test
    void testGetIpPrefersRealIpAndUsesLastForwarded() {
        when(mockRequest.getHeader("X-Real-IP")).thenReturn("9.9.9.9");
        when(mockRequest.getHeader("X-Forwarded-For")).thenReturn("1.2.3.4, 5.6.7.8");

        assertEquals("9.9.9.9", IpTool.getIp(mockRequest));
    }

    @Test
    void testGetIpUsesLastForwardedIp() {
        when(mockRequest.getHeader("X-Real-IP")).thenReturn(null);
        when(mockRequest.getHeader("X-Forwarded-For")).thenReturn("1.2.3.4, 5.6.7.8");

        assertEquals("5.6.7.8", IpTool.getIp(mockRequest));
    }

    @Test
    void testGetAddress() {
        when(mockRequest.getHeader("X-Forwarded-For")).thenReturn(null);
        when(mockRequest.getHeader("Proxy-Client-IP")).thenReturn(null);
        when(mockRequest.getHeader("WL-Proxy-Client-IP")).thenReturn(null);
        when(mockRequest.getHeader("HTTP_CLIENT_IP")).thenReturn(null);
        when(mockRequest.getHeader("HTTP_X_FORWARDED_FOR")).thenReturn(null);
        when(mockRequest.getRemoteAddr()).thenReturn("127.0.0.1");

        String address = IpTool.getAddress(mockRequest);
        assertEquals("内网", address);
    }

    @ParameterizedTest
    @NullSource
    @ValueSource(strings = {"127.0.0.1", "192.168.1.1"})
    void testGetLocationWithNonPublicIp(String ip) {
        assertEquals("内网", IpTool.getLocation(ip));
    }

    @Test
    void testIsInnerIp() {
        assertTrue(IpTool.isInnerIp("127.0.0.1"));
        assertTrue(IpTool.isInnerIp("10.0.0.1"));
        assertTrue(IpTool.isInnerIp("172.18.0.1"));
        assertTrue(IpTool.isInnerIp("192.168.1.1"));

        assertFalse(IpTool.isInnerIp("8.8.8.8"));
        assertFalse(IpTool.isInnerIp(null));
        assertFalse(IpTool.isInnerIp(""));
        assertFalse(IpTool.isInnerIp("2408:8207:1234::1"));
    }

    @Test
    void testGetLocationWithPublicIp() {
        String ip = "8.8.8.8";

        String location1 = IpTool.getLocation(ip);
        assertNotNull(location1);

        String location2 = IpTool.getLocation(ip);
        assertEquals(location1, location2);
    }
}
