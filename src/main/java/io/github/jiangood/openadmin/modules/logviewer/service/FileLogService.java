package io.github.jiangood.openadmin.modules.logviewer.service;

import io.github.jiangood.openadmin.modules.logviewer.config.FileLogConfig;
import io.github.jiangood.openadmin.modules.logviewer.dto.LogChunk;
import jakarta.annotation.Resource;
import org.apache.commons.io.IOUtils;
import org.springframework.stereotype.Service;
import org.springframework.util.Assert;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.Map;
import java.util.stream.Stream;

@Service
public class FileLogService {
    public static final int DEFAULT_MAX_LENGTH = 256 * 1024;

    public static final int MAX_LENGTH_LIMIT = 4 * 1024 * 1024;

    @Resource
    private FileLogConfig fileLogConfig;

    public String readLogContent(String key) throws IOException {
        String normalizedKey = normalizeKey(key);
        File file = resolveFile(normalizedKey);

        if (!file.exists()) {
            return "文件不存在:" + file.getAbsolutePath();
        }

        try (FileInputStream is = new FileInputStream(file)) {
            return IOUtils.toString(is, StandardCharsets.UTF_8);
        }
    }

    @Deprecated(since = "3.3.1", forRemoval = false)
    public LogChunk readChunk(String key, long offset, int maxLength) throws IOException {
        String normalizedKey = normalizeKey(key);
        File file = resolveFile(normalizedKey);

        int size = maxLength <= 0 ? DEFAULT_MAX_LENGTH : Math.min(maxLength, MAX_LENGTH_LIMIT);

        LogChunk chunk = new LogChunk();
        if (!file.isFile()) {
            chunk.setNextOffset(0);
            chunk.setEof(true);
            return chunk;
        }

        long length = file.length();
        long from = offset < 0 ? 0 : offset;
        if (length < from) {
            from = 0;
        }

        long remaining = length - from;
        if (remaining <= 0) {
            chunk.setNextOffset(length);
            chunk.setEof(true);
            return chunk;
        }

        int readSize = (int) Math.min(remaining, size);
        byte[] buffer = read(file, from, readSize);
        int end = utf8Boundary(buffer, readSize < remaining);
        if (end <= 0) {
            // 整批原样解码，保证调用方继续前进，避免前端在同一个 offset 上原地重试
            end = buffer.length;
        }

        chunk.setContent(new String(buffer, 0, end, StandardCharsets.UTF_8));
        chunk.setNextOffset(from + end);
        chunk.setEof(from + end >= length);
        return chunk;
    }

    public void deleteLog(String key) throws IOException {
        String normalizedKey = normalizeKey(key);
        Files.deleteIfExists(resolveFile(normalizedKey).toPath());
    }

    protected File resolveFile(String normalizedKey) {
        File file = fileLogConfig.buildLogFile(normalizedKey);
        if (!file.exists() && normalizedKey.startsWith("task/")) {
            String plainKey = normalizedKey.substring("task/".length());
            if (!plainKey.isBlank() && !plainKey.contains("/") && !plainKey.contains("\\")) {
                File plain = fileLogConfig.buildLogFile(plainKey);
                if (plain.exists()) {
                    return plain;
                }
            }
        }
        return file;
    }

    public Map<String, Long> statLogFiles(String dirKey) throws IOException {
        if (dirKey == null || dirKey.isBlank()
                || ".".equals(dirKey) || "..".equals(dirKey)
                || dirKey.contains("/") || dirKey.contains("\\")) {
            throw new IllegalArgumentException("非法的日志目录 key: " + dirKey);
        }

        Map<String, Long> result = new HashMap<>();
        Path dir = Paths.get(fileLogConfig.getLogPath(), dirKey);
        if (!Files.isDirectory(dir)) {
            return result;
        }

        try (Stream<Path> files = Files.list(dir)) {
            files.filter(Files::isRegularFile).forEach(file -> {
                String name = file.getFileName().toString();
                if (!name.endsWith(".log")) {
                    return;
                }
                try {
                    result.put(name.substring(0, name.length() - ".log".length()), Files.size(file));
                } catch (IOException e) {
                }
            });
        }
        return result;
    }

    private static byte[] read(File file, long from, int size) throws IOException {
        byte[] buffer = new byte[size];
        try (RandomAccessFile raf = new RandomAccessFile(file, "r")) {
            raf.seek(from);
            int read = raf.read(buffer);
            if (read <= 0) {
                return new byte[0];
            }
            return read == size ? buffer : java.util.Arrays.copyOf(buffer, read);
        }
    }

    private static int utf8Boundary(byte[] buffer, boolean hasMore) {
        if (!hasMore) {
            return buffer.length;
        }
        int i = buffer.length;
        while (i > 0 && (buffer[i - 1] & 0xC0) == 0x80) {
            i--;
        }
        if (i == 0) {
            return buffer.length;
        }
        int lead = buffer[i - 1] & 0xFF;
        int need = lead < 0x80 ? 1 : lead >= 0xF0 ? 4 : lead >= 0xE0 ? 3 : lead >= 0xC0 ? 2 : 1;
        int start = i - 1;
        return buffer.length - start >= need ? buffer.length : start;
    }

    private String normalizeKey(String key) throws IOException {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException("非法的日志文件 key");
        }

        String normalized = key;
        while (normalized.startsWith("/")) {
            normalized = normalized.substring(1);
        }
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("非法的日志文件 key: " + key);
        }

        for (String segment : normalized.split("/")) {
            if (segment.isEmpty() || ".".equals(segment) || "..".equals(segment)) {
                throw new IllegalArgumentException("非法的日志文件 key: " + key);
            }
        }

        String canonicalPath = fileLogConfig.buildLogFile(normalized).getCanonicalPath();
        String basePath = new File(fileLogConfig.getLogPath()).getCanonicalPath();
        Assert.state(canonicalPath.startsWith(basePath + File.separator),
                "非法的日志文件 key: " + key);
        return normalized;
    }
}
