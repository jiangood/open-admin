package io.github.jiangood.openadmin.util;

import io.github.jiangood.openadmin.util.dto.AjaxResult;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.*;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ResponseToolTest {
    private HttpServletResponse mockResponse;
    private HttpServletRequest mockRequest;
    private StringWriter responseWriter;

    @BeforeEach
    void setUp() throws IOException {
        mockResponse = mock(HttpServletResponse.class);
        mockRequest = mock(HttpServletRequest.class);
        responseWriter = new StringWriter();
        when(mockResponse.getWriter()).thenReturn(new PrintWriter(responseWriter));
    }

    @Test
    void testSetDownloadHeader() {
        String filename = "test.txt";
        String contentType = "text/plain";

        ResponseTool.setDownloadHeader(filename, contentType, mockResponse);

        verify(mockResponse).setContentType(contentType);
        verify(mockResponse).setHeader("Content-Disposition", "attachment;filename=test.txt");
        verify(mockResponse).setHeader("Access-Control-Expose-Headers", "content-disposition");
    }

    @Test
    void testSetDownloadExcelHeader() {
        String filename = "test.xlsx";

        ResponseTool.setDownloadExcelHeader(filename, mockResponse);

        verify(mockResponse).setContentType(ResponseTool.CONTENT_TYPE_EXCEL);
        verify(mockResponse).setHeader("Content-Disposition", "attachment;filename=test.xlsx");
        verify(mockResponse).setHeader("Access-Control-Expose-Headers", "content-disposition");
    }

    @Test
    void testSetCrossDomain() {
        String origin = "http://example.com";
        when(mockRequest.getHeader("Origin")).thenReturn(origin);

        ResponseTool.setCrossDomain(mockRequest, mockResponse);

        verify(mockResponse).setHeader("Access-Control-Allow-Origin", origin);
        verify(mockResponse).setHeader("Access-Control-Allow-Credentials", "true");
        verify(mockResponse).setHeader("Access-Control-Allow-Methods", "POST, GET, OPTIONS, PUT, DELETE");
        verify(mockResponse).setHeader("Access-Control-Allow-Headers", "X-Requested-With,Content-Type,jwt,Authorization");
        verify(mockResponse).addHeader("Access-Control-Max-Age", "3600");
    }

    @Test
    void testResponseJson() {
        AjaxResult result = AjaxResult.ok().msg("Success");

        ResponseTool.responseJson(mockResponse, result);

        verify(mockResponse).setCharacterEncoding("UTF-8");
        verify(mockResponse).setContentType("application/json;charset=utf-8");

        String responseContent = responseWriter.toString();
        assertNotNull(responseContent);
        assertTrue(responseContent.contains("Success"));
    }

    @Test
    void testResponseExceptionError() {
        Integer code = 500;
        String message = "Internal Server Error";

        ResponseTool.responseExceptionError(mockResponse, code, message);

        verify(mockResponse).setCharacterEncoding("UTF-8");
        verify(mockResponse).setContentType("application/json;charset=utf-8");
        verify(mockResponse).setStatus(code);

        String responseContent = responseWriter.toString();
        assertNotNull(responseContent);
        assertTrue(responseContent.contains(message));
    }

    @Test
    void testResponseHtml() throws IOException {
        String html = "<html><body><h1>Test</h1></body></html>";

        ResponseTool.responseHtml(mockResponse, html);

        verify(mockResponse).setContentType("text/html;charset=UTF-8");

        String responseContent = responseWriter.toString();
        assertEquals(html, responseContent);
    }

    @Test
    void testResponse() throws IOException {
        AjaxResult result = AjaxResult.ok().msg("Success");

        ResponseTool.response(mockResponse, result);

        verify(mockResponse).setContentType("application/json;charset=UTF-8");

        String responseContent = responseWriter.toString();
        assertNotNull(responseContent);
        assertTrue(responseContent.contains("Success"));
    }

    @Test
    void testResponseJsonWithNullData() {
        ResponseTool.responseJson(mockResponse, null);

        verify(mockResponse).setCharacterEncoding("UTF-8");
        verify(mockResponse).setContentType("application/json;charset=utf-8");

        String responseContent = responseWriter.toString();
        assertNotNull(responseContent);
        assertEquals("null", responseContent);
    }

    @Test
    void testSetDownloadHeaderWithSpecialCharacters() {
        String filename = "测试文件.txt";
        String contentType = "text/plain";

        ResponseTool.setDownloadHeader(filename, contentType, mockResponse);

        verify(mockResponse).setContentType(contentType);
        verify(mockResponse).setHeader("Content-Disposition", "attachment;filename=%E6%B5%8B%E8%AF%95%E6%96%87%E4%BB%B6.txt");
        verify(mockResponse).setHeader("Access-Control-Expose-Headers", "content-disposition");
    }

    @Test
    void testSetDownloadExcelHeaderWithSpecialCharacters() {
        String filename = "测试表格.xlsx";

        ResponseTool.setDownloadExcelHeader(filename, mockResponse);

        verify(mockResponse).setContentType(ResponseTool.CONTENT_TYPE_EXCEL);
        verify(mockResponse).setHeader("Content-Disposition", "attachment;filename=%E6%B5%8B%E8%AF%95%E8%A1%A8%E6%A0%BC.xlsx");
        verify(mockResponse).setHeader("Access-Control-Expose-Headers", "content-disposition");
    }
}
