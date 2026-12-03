package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import jakarta.servlet.http.HttpServletResponse;
import java.io.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.eq;

class DownloadToolTest {
    @Test
    void testSetDownloadParam() {
        String fileName = "test.txt";
        long contentLength = 1024;

        HttpServletResponse response = mock(HttpServletResponse.class);

        DownloadTool.setDownloadParam(fileName, contentLength, response);

        verify(response).reset();
        verify(response).setHeader("Content-Disposition", "attachment; filename=\"test.txt\"");
        verify(response).setHeader("Access-Control-Expose-Headers", "Content-Disposition");
        verify(response).setContentType("application/octet-stream;charset=UTF-8");
        verify(response).addHeader("Content-Length", String.valueOf(contentLength));
    }

    @Test
    void testSetDownloadParamWithZeroContentLength() {
        String fileName = "test.txt";
        long contentLength = 0;

        HttpServletResponse response = mock(HttpServletResponse.class);

        DownloadTool.setDownloadParam(fileName, contentLength, response);

        verify(response).reset();
        verify(response).setHeader("Content-Disposition", "attachment; filename=\"test.txt\"");
        verify(response).setHeader("Access-Control-Expose-Headers", "Content-Disposition");
        verify(response).setContentType("application/octet-stream;charset=UTF-8");
        verify(response, never()).addHeader(eq("Content-Length"), anyString());
    }

    @Test
    void testSetDownloadParamWithNegativeContentLength() {
        String fileName = "test.txt";
        long contentLength = -1;

        HttpServletResponse response = mock(HttpServletResponse.class);

        DownloadTool.setDownloadParam(fileName, contentLength, response);

        verify(response).reset();
        verify(response).setHeader("Content-Disposition", "attachment; filename=\"test.txt\"");
        verify(response).setHeader("Access-Control-Expose-Headers", "Content-Disposition");
        verify(response).setContentType("application/octet-stream;charset=UTF-8");
        verify(response, never()).addHeader(eq("Content-Length"), anyString());
    }

    @Test
    void testDownloadWithByteArrayThrowsException() throws Exception {
        String fileName = "test.txt";
        byte[] fileBytes = "Hello".getBytes();

        HttpServletResponse response = mock(HttpServletResponse.class);
        when(response.getOutputStream()).thenThrow(new IOException("Output stream error"));

        assertThrows(IllegalStateException.class, () -> {
            DownloadTool.download(fileName, fileBytes, response);
        });
    }

    @Test
    void testDownloadWithInputStreamThrowsException() throws Exception {
        String fileName = "test.txt";
        InputStream inputStream = new ByteArrayInputStream("Hello".getBytes());
        long fileSize = 5;

        HttpServletResponse response = mock(HttpServletResponse.class);
        when(response.getOutputStream()).thenThrow(new IOException("Output stream error"));

        assertThrows(IllegalStateException.class, () -> {
            DownloadTool.download(fileName, inputStream, fileSize, response);
        });
    }
}
