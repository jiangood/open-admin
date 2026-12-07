package io.github.jiangood.openadmin.framework.config;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GeneratedValueStoreTest {
    @TempDir
    Path tempDir;

    @Test
    void shouldGenerateOnlyOnceAndReloadFromFile() throws Exception {
        GeneratedValueStore store = store();

        assertEquals("value-1", store.getOrCreate("sys.remember-me-key", () -> "value-1"));
        Path file = tempDir.resolve("config/generated.properties");
        assertTrue(Files.exists(file));
        assertTrue(Files.readString(file).contains("sys.remember-me-key=value-1"));

        AtomicBoolean regenerated = new AtomicBoolean();
        GeneratedValueStore reloaded = store();
        assertEquals("value-1", reloaded.getOrCreate("sys.remember-me-key", () -> {
            regenerated.set(true);
            return "value-2";
        }));
        assertFalse(regenerated.get());
    }

    @Test
    void shouldRemoveValueAndPersist() {
        GeneratedValueStore store = store();
        store.put("sys.remember-me-key", "value-1");

        store.remove("sys.remember-me-key");

        assertNull(store.get("sys.remember-me-key"));
        assertNull(store().get("sys.remember-me-key"));
    }

    @Test
    void shouldPreserveChineseValue() throws Exception {
        GeneratedValueStore store = store();
        store.put("test.chinese", "中文值，测试编码");

        assertEquals("中文值，测试编码", store().get("test.chinese"));
        assertTrue(Files.readString(tempDir.resolve("config/generated.properties")).contains("中文值，测试编码"));
    }

    @Test
    void shouldWriteOwnerOnlyFile() throws Exception {
        GeneratedValueStore store = store();
        store.put("sys.remember-me-key", "value-1");

        Path file = tempDir.resolve("config/generated.properties");
        if (Files.getFileStore(file).supportsFileAttributeView(PosixFileAttributeView.class)) {
            assertEquals("rw-------", PosixFilePermissions.toString(Files.getPosixFilePermissions(file)));
        }
    }

    @Test
    void shouldKeepValueInMemoryWhenDirectoryNotWritable() throws Exception {
        Path blocked = tempDir.resolve("blocked");
        Files.writeString(blocked, "not a directory");
        SystemProperties properties = new SystemProperties();
        properties.setDataDir(blocked.toString());

        GeneratedValueStore store = new GeneratedValueStore(properties);

        assertEquals("value-1", store.getOrCreate("sys.remember-me-key", () -> "value-1"));
        assertEquals("value-1", store.get("sys.remember-me-key"));
        assertFalse(Files.exists(blocked.resolve("config/generated.properties")));
    }

    private GeneratedValueStore store() {
        SystemProperties properties = new SystemProperties();
        properties.setDataDir(tempDir.toString());
        return new GeneratedValueStore(properties);
    }
}
