package io.github.jiangood.openadmin.util;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class HttpServletToolTest {
    private MockedStatic<RequestContextHolder> requestContextHolderMock;
    private ServletRequestAttributes requestAttributes;
    private HttpServletRequest request;
    private HttpServletResponse response;

    @BeforeEach
    void setUp() {
        requestContextHolderMock = mockStatic(RequestContextHolder.class);
        requestAttributes = mock(ServletRequestAttributes.class);
        request = mock(HttpServletRequest.class);
        response = mock(HttpServletResponse.class);
    }

    @AfterEach
    void tearDown() {
        if (requestContextHolderMock != null) {
            requestContextHolderMock.close();
        }
    }

    @Test
    void testGetRequestWithNullAttributes() {
        requestContextHolderMock.when(RequestContextHolder::getRequestAttributes).thenReturn(null);
        assertThrows(IllegalStateException.class, HttpServletTool::getRequest);
    }

    @Test
    void testGetRequestWithValidAttributes() {
        requestContextHolderMock.when(RequestContextHolder::getRequestAttributes).thenReturn(requestAttributes);
        when(requestAttributes.getRequest()).thenReturn(request);
        HttpServletRequest result = HttpServletTool.getRequest();
        assertNotNull(result);
        assertEquals(request, result);
    }

    @Test
    void testGetResponseWithNullAttributes() {
        requestContextHolderMock.when(RequestContextHolder::getRequestAttributes).thenReturn(null);
        assertThrows(IllegalStateException.class, HttpServletTool::getResponse);
    }

    @Test
    void testGetResponseWithValidAttributes() {
        requestContextHolderMock.when(RequestContextHolder::getRequestAttributes).thenReturn(requestAttributes);
        when(requestAttributes.getResponse()).thenReturn(response);
        HttpServletResponse result = HttpServletTool.getResponse();
        assertNotNull(result);
        assertEquals(response, result);
    }
}
