package io.github.jiangood.openadmin.framework.config;

import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Properties;
import java.util.function.Supplier;

@Slf4j
@Component
public class GeneratedValueStore {
    private static final String DIR_NAME = "config";
    private static final String FILE_NAME = "generated.properties";
    private static final String FILE_COMMENT = "open-admin generated values, do not edit manually";

    private final Path file;
    private final Properties values = new Properties();
    private boolean loaded;

    public GeneratedValueStore(SystemProperties systemProperties) {
        this.file = Path.of(systemProperties.getDataDir(), DIR_NAME, FILE_NAME).toAbsolutePath();
    }

    public synchronized String get(String key) {
        ensureLoaded();
        return values.getProperty(key);
    }

    public synchronized String getOrCreate(String key, Supplier<String> generator) {
        ensureLoaded();
        String existing = values.getProperty(key);
        if (existing != null && !existing.isBlank()) {
            return existing;
        }

        String value = generator.get();
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("生成配置项失败: " + key);
        }
        values.setProperty(key, value);
        if (persist()) {
            log.info("已生成配置项 {} 并写入 {}", key, file);
        } else {
            log.warn("已生成配置项 {}，但无法写入 {}，仅在当前进程内生效", key, file);
        }
        return value;
    }

    public synchronized void put(String key, String value) {
        ensureLoaded();
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("配置值不能为空: " + key);
        }
        values.setProperty(key, value);
        persist();
    }

    public synchronized void remove(String key) {
        ensureLoaded();
        if (values.remove(key) != null) {
            persist();
        }
    }

    public Path getFile() {
        return file;
    }

    private void ensureLoaded() {
        if (loaded) {
            return;
        }
        if (Files.exists(file)) {
            try (Reader reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                values.load(reader);
            } catch (IOException | RuntimeException e) {
                throw new IllegalStateException("读取生成配置文件失败: " + file, e);
            }
            securePermissions(file);
        }
        loaded = true;
    }

    /**
     * 数据目录可能不可写（例如容器只读挂载），此时保留内存中的值，避免拖垮应用启动。
     */
    private boolean persist() {
        Path parent = file.getParent();
        try {
            Files.createDirectories(parent);
            Path temp = Files.createTempFile(parent, FILE_NAME + ".", ".tmp");
            // 使用 Writer 而非 OutputStream，中文按 UTF-8 原样写入，不会转义成 unicode 编码
            try (Writer writer = Files.newBufferedWriter(temp, StandardCharsets.UTF_8)) {
                values.store(writer, FILE_COMMENT);
            }
            securePermissions(temp);
            try {
                Files.move(temp, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException e) {
                Files.move(temp, file, StandardCopyOption.REPLACE_EXISTING);
            }
            return true;
        } catch (IOException | RuntimeException e) {
            log.debug("写入生成配置文件失败: {}", file, e);
            return false;
        }
    }

    private void securePermissions(Path path) {
        try {
            Files.setPosixFilePermissions(path, PosixFilePermissions.fromString("rw-------"));
        } catch (UnsupportedOperationException | IOException e) {
            log.debug("无法设置生成配置文件权限: {}", path, e);
        }
    }
}
