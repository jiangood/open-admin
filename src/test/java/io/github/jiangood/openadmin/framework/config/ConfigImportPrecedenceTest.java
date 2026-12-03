package io.github.jiangood.openadmin.framework.config;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class ConfigImportPrecedenceTest {
    @Autowired
    private Environment environment;

    @Test
    void importIsEffective() {
        assertTrue(environment.getProperty("spring.config.import", "").contains("application-lib.yml"));
        assertEquals("caffeine", environment.getProperty("spring.cache.type"));
        assertEquals("/data", environment.getProperty("sys.data-dir"));
    }

    @Test
    void laterDocumentOverridesImportedLib() {
        assertEquals("/tmp/test-uploads", environment.getProperty("sys.file.upload-path"));
    }
}
