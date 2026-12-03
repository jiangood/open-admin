package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FileTypeToolTest {
    @Test
    void testIsImage() {
        assertTrue(FileTypeTool.isImage("test.png"));
        assertTrue(FileTypeTool.isImage("test.jpg"));
        assertTrue(FileTypeTool.isImage("test.gif"));
        assertTrue(FileTypeTool.isImage("test.jpeg"));

        assertTrue(FileTypeTool.isImage("test.PNG"));
        assertTrue(FileTypeTool.isImage("test.JPG"));
        assertTrue(FileTypeTool.isImage("test.GIF"));
        assertTrue(FileTypeTool.isImage("test.JPEG"));

        assertFalse(FileTypeTool.isImage("test.txt"));
        assertFalse(FileTypeTool.isImage("test.doc"));
        assertFalse(FileTypeTool.isImage("test.pdf"));
        assertFalse(FileTypeTool.isImage("test.mp4"));

        assertFalse(FileTypeTool.isImage(null));

        assertFalse(FileTypeTool.isImage(""));
    }

    @Test
    void testIsOffice() {
        assertTrue(FileTypeTool.isOffice("test.doc"));
        assertTrue(FileTypeTool.isOffice("test.docx"));
        assertTrue(FileTypeTool.isOffice("test.xls"));
        assertTrue(FileTypeTool.isOffice("test.xlsx"));
        assertTrue(FileTypeTool.isOffice("test.ppt"));
        assertTrue(FileTypeTool.isOffice("test.pptx"));

        // 测试大小写不敏感
        assertTrue(FileTypeTool.isOffice("test.DOC"));
        assertTrue(FileTypeTool.isOffice("test.DOCX"));
        assertTrue(FileTypeTool.isOffice("test.XLS"));
        assertTrue(FileTypeTool.isOffice("test.XLSX"));
        assertTrue(FileTypeTool.isOffice("test.PPT"));
        assertTrue(FileTypeTool.isOffice("test.PPTX"));

        assertFalse(FileTypeTool.isOffice("test.txt"));
        assertFalse(FileTypeTool.isOffice("test.pdf"));
        assertFalse(FileTypeTool.isOffice("test.png"));
        assertFalse(FileTypeTool.isOffice("test.mp4"));

        assertFalse(FileTypeTool.isOffice(null));

        assertFalse(FileTypeTool.isOffice(""));
    }
}
