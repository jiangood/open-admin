package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import org.springframework.core.io.Resource;

import java.io.IOException;

import static org.junit.jupiter.api.Assertions.*;

class ResourceToolTest {
    @Test
    void testFindAll() {
        Resource[] resources = ResourceTool.findAll("*.txt");
        assertNotNull(resources);
        // 这里不断言具体数量，因为不同环境下可能有不同的文件
    }

    @Test
    void testReadAllUtf8() {
        String[] contents = ResourceTool.readAllUtf8("*.txt");
        assertNotNull(contents);
    }

    @Test
    void testReadUtf8WithExistingFile() {
        String content = ResourceTool.readUtf8("application.yml");
        assertNotNull(content);
        assertFalse(content.isEmpty());
    }

    @Test
    void testReadUtf8WithNonExistingFile() {
        String content = ResourceTool.readUtf8("non-existent-file.txt");
        assertNull(content);
    }

    @Test
    void testFindOne() {
        // 注意：这里假设项目中有 application.yml 文件
        Resource resource = ResourceTool.findOne("application.yml");
        assertNotNull(resource);
        assertTrue(resource.exists());
    }

    @Test
    void testSort() throws IOException {
        Resource[] resources = ResourceTool.findAll("*.yml");
        if (resources.length > 1) {
            Resource[] sortedResources = ResourceTool.sort(resources);
            assertNotNull(sortedResources);
            assertEquals(resources.length, sortedResources.length);
        }
    }
}
