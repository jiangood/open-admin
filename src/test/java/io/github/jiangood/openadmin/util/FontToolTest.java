package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import java.util.Set;
import static org.junit.jupiter.api.Assertions.*;

class FontToolTest {
    @Test
    void testGetDefaultFontPath() {
        assertDoesNotThrow(FontTool::getDefaultFontPath);
    }

    @Test
    void testGetDefaultFontName() {
        assertDoesNotThrow(FontTool::getDefaultFontName);
    }

    @Test
    void testGetAllFontName() {
        Set<String> fontNames = FontTool.getAllFontName();
        assertNotNull(fontNames);
        assertDoesNotThrow(FontTool::getAllFontName);
    }
}
