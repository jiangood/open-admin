package io.github.jiangood.openadmin.util;

import cn.hutool.core.io.FileUtil;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

public class FileTool {
    private FileTool() {
    }

    public static File findParentByName(File file, String parentName) {
        while (file != null) {
            if (file.getName().equals(parentName)) {
                return file;
            }
            file = file.getParentFile();
        }
        return null;
    }

    public static boolean existByMainName(File directory, String targetFileName) {
        File file = findByMainName(directory, targetFileName);
        return file != null;
    }

    public static boolean existByMainName(String directory, String targetFileName) {
        final File file = new File(directory);
        return existByMainName(file, targetFileName);
    }

    public static File findByMainName(File directory, String targetFileName) {
        if (directory == null || !directory.exists()) {
            return null;
        }

        final String[] fileList = directory.list();
        if (fileList == null) {
            return null;
        }

        for (String fileName : fileList) {
            if (FileUtil.mainName(fileName).equals(targetFileName)) {
                return new File(directory, fileName);
            }
        }
        return null;
    }

    public static Path resolveUnder(Path root, String name) {
        if (root == null || name == null || name.isBlank()) {
            return null;
        }
        Path candidate;
        try {
            candidate = Path.of(name);
        } catch (InvalidPathException e) {
            return null;
        }
        if (candidate.isAbsolute()) {
            return null;
        }
        Path base = root.toAbsolutePath().normalize();
        Path target = base.resolve(candidate).normalize();
        return target.startsWith(base) ? target : null;
    }

    public static Path existingFile(Path root, String name) {
        Path path = resolveUnder(root, name);
        return path != null && Files.isRegularFile(path) ? path : null;
    }
}
